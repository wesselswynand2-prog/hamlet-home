"""Hamlet Home inside a real Home Assistant (with recorder)."""
from datetime import timedelta

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import CLIENT_ID, MockConfigEntry
from pytest_homeassistant_custom_component.components.recorder.common import async_wait_recording_done

DOMAIN = "hamlet_home"


def _states(hass, pv_kw, load, grid, batt, soc):
    hass.states.async_set("sensor.pv", str(pv_kw), {"unit_of_measurement": "kW"})
    hass.states.async_set("sensor.load", str(load), {"unit_of_measurement": "W"})
    hass.states.async_set("sensor.grid", str(grid), {"unit_of_measurement": "W"})
    hass.states.async_set("sensor.batt", str(batt), {"unit_of_measurement": "W"})
    hass.states.async_set("sensor.soc", str(soc), {"unit_of_measurement": "%"})
    hass.states.async_set("sensor.aircon", "1200", {"unit_of_measurement": "W", "friendly_name": "Kantoor Aircon"})
    hass.states.async_set("sensor.ac_in_voltage", "230", {"unit_of_measurement": "V"})


async def _flow(hass):
    for mod in ("http", "frontend"):
        assert await async_setup_component(hass, mod, {})
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["step_id"] == "user"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {
        "name": "Wynand Huis", "preset": "victron", "solar_power": ["sensor.pv"], "load_power": ["sensor.load"],
        "grid_power": ["sensor.grid"], "grid_status": "sensor.ac_in_voltage", "battery_power": "sensor.batt", "battery_soc": "sensor.soc"})
    assert result["step_id"] == "extras"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {
        "extra_loads": ["sensor.aircon"], "battery_invert": False, "grid_invert": False})
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    return result["result"]


async def test_backfill_from_history_and_live(recorder_mock, enable_custom_integrations, hass: HomeAssistant, hass_ws_client, hass_admin_user, freezer):
    start = dt_util.start_of_local_day() + timedelta(hours=9)
    freezer.move_to(start)
    _states(hass, 4.0, 1000, -1000, 2000, 60)       # 4 kW solar, exporting 1 kW
    await hass.async_block_till_done()
    freezer.move_to(start + timedelta(hours=1))
    _states(hass, 0.0, 2000, 2000, 0, 80)           # night-ish: importing 2 kW
    await hass.async_block_till_done()
    freezer.move_to(start + timedelta(hours=2))
    await async_wait_recording_done(hass)

    entry = await _flow(hass)
    c = hass.data[DOMAIN]["controller"]
    for _ in range(20):
        if c.ready:
            break
        await async_wait_recording_done(hass)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert c.ready

    today = c.today()
    assert abs(today["solar"] - 4.0) < 0.05, today
    assert abs(today["load"] - 3.0) < 0.05, today
    assert abs(today["export"] - 1.0) < 0.05 and abs(today["import"] - 2.0) < 0.05
    assert today["cost"] == pytest.approx(2.0 * 3.5, abs=0.2)
    assert today["self_sufficiency"] == pytest.approx(33, abs=2)

    # live values + extras + grid status
    assert c.live["solar"] == 0 and c.live["grid"] == 2000 and c.live["grid_available"] is True
    assert c.extras[0]["name"] == "Kantoor Aircon" and c.extras[0]["w"] == 1200
    assert c.extras[0]["side"] == "ess"
    hass.states.async_set("sensor.geyser_1", "3420", {"unit_of_measurement": "W", "friendly_name": "Geyser 1"})
    real = c.entry
    c.entry = type("E", (), {"data": real.data, "options": {**real.options, "extra_loads_nonessential": ["sensor.geyser_1"]}})()
    c._read_live()   # a geyser on the grid side (AC Loads)
    c.entry = real
    assert [(e["name"], e["side"], e["w"]) for e in c.extras] == [("Kantoor Aircon", "ess", 1200), ("Geyser 1", "noness", 3420)]
    c._read_live()

    # panel + sensors
    assert "hamlet-home" in hass.data["frontend_panels"]
    assert float(hass.states.get("sensor.wynand_huis_solar_today").state) == pytest.approx(4.0, abs=0.05)
    assert hass.states.get("sensor.wynand_huis_grid_cost_today").attributes["unit_of_measurement"] == "ZAR"

    # websocket: state with chart rows, tariff change recalculates money
    refresh = await hass.auth.async_create_refresh_token(hass_admin_user, CLIENT_ID)
    client = await hass_ws_client(hass, access_token=hass.auth.async_create_access_token(refresh))
    await client.send_json({"id": 1, "type": f"{DOMAIN}/state"})
    msg = await client.receive_json()
    assert msg["success"]
    rows = msg["result"]["rows"]["today"]
    assert len(rows) >= 24 and rows[0][1] == 4000
    assert len(msg["result"]["days"]) == 30
    await client.send_json({"id": 2, "type": f"{DOMAIN}/set_tariff", "tariff": {"import": 4.0, "export": 1.0}})
    msg = await client.receive_json()
    assert msg["success"] and msg["result"]["today"]["cost"] == pytest.approx(2.0 * 4 - 1.0, abs=0.2)
    await client.send_json({"id": 3, "type": f"{DOMAIN}/set_tariff", "tariff": {"import": -1}})
    msg = await client.receive_json()
    assert not msg["success"]

    # live integration continues after backfill
    before = c.today()["load"]
    freezer.move_to(start + timedelta(hours=2, minutes=6))
    _states(hass, 3.0, 1000, 0, 2000, 85)
    await hass.async_block_till_done()
    assert c.today()["load"] - before == pytest.approx(2.0 * 6 / 60, abs=0.01)  # 6 min at 2 kW
    # a long gap (HA down) is not counted
    freezer.move_to(start + timedelta(hours=4))
    _states(hass, 3.0, 1500, 0, 2000, 85)
    await hass.async_block_till_done()
    assert c.today()["load"] - before == pytest.approx(0.2, abs=0.01)

    # subscribe throttles but delivers
    await client.send_json({"id": 4, "type": f"{DOMAIN}/subscribe"})
    assert (await client.receive_json())["success"]
    ev = await client.receive_json()
    assert ev["type"] == "event" and ev["event"]["live"]["solar"] == 3000

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert "hamlet-home" not in hass.data["frontend_panels"]


async def test_prefill_from_geyser_and_single_instance(enable_custom_integrations, hass: HomeAssistant):
    for mod in ("http", "frontend"):
        assert await async_setup_component(hass, mod, {})
    MockConfigEntry(domain="hamlet_geyser", data={"name": "G", "geyser_switch": "switch.g", "preset": "sunsynk",
                                                  "solar_power": ["sensor.pv"], "battery_invert": True}).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    keys = {str(k): k for k in result["data_schema"].schema}
    assert keys["solar_power"].description["suggested_value"] == ["sensor.pv"]
    assert keys["preset"].description["suggested_value"] == "sunsynk"


async def test_works_without_recorder(enable_custom_integrations, hass: HomeAssistant):
    _states(hass, 2.0, 500, 0, 1500, 50)
    await _flow(hass)
    c = hass.data[DOMAIN]["controller"]
    await hass.async_block_till_done(wait_background_tasks=True)
    assert c.ready and "Recorder is off" in (c.backfill_note or "")
    assert c.live["solar"] == 2000
    # info tiles under the power flow
    hass.config_entries.async_update_entry(c.entry, options={**c.entry.options, "flow_info": ["sensor.soc", "number.dod"], "flow_info_clients_edit": True})
    await hass.async_block_till_done(wait_background_tasks=True)
    snap = hass.data[DOMAIN]["controller"].snapshot()
    assert snap["flow_info"] == ["sensor.soc", "number.dod"] and snap["flow_info_edit"] is True
    assert snap["flow_entities"]["solar"] == ["sensor.pv"] and snap["flow_entities"]["battery_voltage"] is None


async def _water_entry(hass):
    from pytest_homeassistant_custom_component.common import async_mock_service
    for mod in ("http", "frontend"):
        assert await async_setup_component(hass, mod, {})
    on = async_mock_service(hass, "homeassistant", "turn_on")
    off = async_mock_service(hass, "homeassistant", "turn_off")
    notes = async_mock_service(hass, "persistent_notification", "create")
    async_mock_service(hass, "persistent_notification", "dismiss")
    _states(hass, 2.0, 500, 0, 1500, 50)
    hass.states.async_set("switch.druk_pomp", "on")
    hass.states.async_set("sensor.druk_power", "850", {"unit_of_measurement": "W"})
    hass.states.async_set("sensor.druk_hz", "48", {"unit_of_measurement": "Hz"})
    hass.states.async_set("sensor.water_druk", "20", {"unit_of_measurement": "kPa"})  # 0.2 bar
    hass.states.async_set("switch.swembad", "off")
    hass.states.async_set("sensor.pool_float", "24.6", {"unit_of_measurement": "°C"})
    entry = MockConfigEntry(domain=DOMAIN, title="Huis", data={
        "name": "Huis", "preset": "victron", "solar_power": ["sensor.pv"], "load_power": ["sensor.load"]},
        options={"pump_switch": "switch.druk_pomp", "pump_power": "sensor.druk_power", "pump_hz": "sensor.druk_hz",
                 "water_pressure": "sensor.water_druk", "pool_switch": "switch.swembad", "pool_temp": "sensor.pool_float"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    return entry, on, off, notes


async def test_water_dry_run_pool_and_ws(enable_custom_integrations, hass: HomeAssistant, hass_ws_client, hass_admin_user, freezer):
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=9))
    entry, on, off, notes = await _water_entry(hass)
    w = hass.data[DOMAIN]["water"]
    assert w.enabled and w.live["pressure"] == pytest.approx(0.2) and w.live["pump_running"] is True

    refresh = await hass.auth.async_create_refresh_token(hass_admin_user, CLIENT_ID)
    client = await hass_ws_client(hass, access_token=hass.auth.async_create_access_token(refresh))
    # enable dry-run protection + pool schedule that covers now (09:00-11:00 every day)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/water_settings", "settings": {
        "dry_run_enabled": True, "dry_run_bar": 0.5, "dry_run_seconds": 60,
        "pool_schedules": [{"enabled": True, "days": [0, 1, 2, 3, 4, 5, 6], "start": "09:00", "end": "11:00"}]}})
    msg = await client.receive_json()
    assert msg["success"], msg
    assert any(c.data["entity_id"] == "switch.swembad" for c in on)  # pool timer started

    # 70 s of running dry -> pump switched off + notification
    freezer.tick(timedelta(seconds=70))
    hass.states.async_set("sensor.water_druk", "19", {"unit_of_measurement": "kPa"})
    await hass.async_block_till_done()
    assert w.guard.tripped
    assert any(c.data["entity_id"] == "switch.druk_pomp" for c in off)
    assert any("no water" in c.data["title"] for c in notes)

    # state includes water section and pump run stats
    await client.send_json({"id": 2, "type": f"{DOMAIN}/state"})
    msg = await client.receive_json()
    ws = msg["result"]["water"]
    assert ws["tripped"] is True and ws["features"]["pool_switch"] and ws["pump_today"]["seconds"] >= 60
    assert ws["features"]["pool_temp"] and ws["live"]["pool_temp"] == 24.6
    assert ws["rows"]["today"]

    # reset turns the pump back on
    on.clear()
    await client.send_json({"id": 3, "type": f"{DOMAIN}/water_action", "action": "reset"})
    msg = await client.receive_json()
    assert msg["success"] and msg["result"]["tripped"] is False
    assert any(c.data["entity_id"] == "switch.druk_pomp" for c in on)

    # pool mode off from the UI
    off.clear()
    hass.states.async_set("switch.swembad", "on")
    await client.send_json({"id": 4, "type": f"{DOMAIN}/water_action", "action": "pool_mode", "value": "off"})
    assert (await client.receive_json())["success"]
    assert any(c.data["entity_id"] == "switch.swembad" for c in off)

    # sensors
    assert float(hass.states.get("sensor.huis_booster_pump_run_time_today").state) > 0
    assert hass.states.get("sensor.huis_booster_pump_starts_today") is not None
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_pool_respects_manual_switching(enable_custom_integrations, hass: HomeAssistant, freezer):
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=12))
    entry, on, off, _ = await _water_entry(hass)
    w = hass.data[DOMAIN]["water"]
    # default schedule 10:00-14:00 -> turned on at startup
    assert any(c.data["entity_id"] == "switch.swembad" for c in on)
    hass.states.async_set("switch.swembad", "on")
    await hass.async_block_till_done()
    # owner switches it off by hand at 12:30 -> app leaves it alone
    off.clear()
    freezer.tick(timedelta(minutes=30))
    hass.states.async_set("switch.swembad", "off")
    await hass.async_block_till_done()
    await w.async_evaluate()
    on.clear()
    await w.async_evaluate()
    assert not any(c.data["entity_id"] == "switch.swembad" for c in on)
    # at 14:00 the window ends; at the next window start it turns on again
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_options_menu_water_keeps_energy(enable_custom_integrations, hass: HomeAssistant):
    entry, *_ = await _water_entry(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] == "menu" and set(result["menu_options"]) == {"energy", "water", "weather", "costs", "details", "app"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "water"})
    assert result["step_id"] == "water"
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"water_pressure": "sensor.water_druk"})
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    merged = {**entry.data, **entry.options}
    assert merged["solar_power"] == ["sensor.pv"] and merged["water_pressure"] == "sensor.water_druk"
    assert merged["pump_switch"] is None  # cleared because it was left empty


async def test_solar_priority_pool_and_geyser(enable_custom_integrations, hass: HomeAssistant, hass_ws_client, hass_admin_user, freezer):
    from pytest_homeassistant_custom_component.common import async_mock_service
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=12))
    for mod in ("http", "frontend"):
        assert await async_setup_component(hass, mod, {})
    on = async_mock_service(hass, "homeassistant", "turn_on")
    off = async_mock_service(hass, "homeassistant", "turn_off")
    async_mock_service(hass, "persistent_notification", "create")
    hass.states.async_set("sensor.pv", "3000", {"unit_of_measurement": "W"})
    hass.states.async_set("sensor.load", "500", {"unit_of_measurement": "W"})
    hass.states.async_set("sensor.soc", "60", {"unit_of_measurement": "%"})
    hass.states.async_set("switch.geyser", "off")
    hass.states.async_set("sensor.geyser_temp", "45", {"unit_of_measurement": "°C"})
    hass.states.async_set("switch.swembad", "off")
    g_entry = MockConfigEntry(domain="hamlet_geyser", title="Geyser", data={
        "name": "Geyser", "geyser_switch": "switch.geyser", "geyser_temp": "sensor.geyser_temp",
        "preset": "victron", "solar_power": ["sensor.pv"], "load_power": ["sensor.load"], "battery_soc": "sensor.soc",
        "collector_mode": "none"})
    g_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(g_entry.entry_id)
    h_entry = MockConfigEntry(domain=DOMAIN, title="Huis", data={
        "name": "Huis", "preset": "victron", "solar_power": ["sensor.pv"], "load_power": ["sensor.load"], "battery_soc": "sensor.soc"},
        options={"pool_switch": "switch.swembad"})
    h_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(h_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    water, solar = hass.data[DOMAIN]["water"], hass.data[DOMAIN]["solar"]
    geyser = hass.data["hamlet_geyser"][g_entry.entry_id]
    # geyser without a meter: the Costs breakdown uses Hamlet Geyser's estimated "Geyser power"
    assert "sensor.geyser_geyser_power" in hass.data[DOMAIN]["controller"].cost_loads
    # with the essential / non-essential split set up, the geyser lands under AC Loads by itself, named after it
    ctl = hass.data[DOMAIN]["controller"]
    gi = ctl.snapshot()["geysers"]
    assert len(gi) == 1 and gi[0]["name"] == "Geyser" and gi[0]["power"] == "sensor.geyser_geyser_power"
    real = ctl.entry
    ctl.entry = type("E", (), {"data": real.data, "options": {**real.options, "load_nonessential": ["sensor.grid"]}})()
    ctl._read_live()
    assert [(e["entity_id"], e["name"], e["side"]) for e in ctl.extras if "geyser" in e["entity_id"]] == [("sensor.geyser_geyser_power", "Geyser", "noness")]
    ctl.entry = real
    ctl._read_live()
    assert all(e["side"] == "ess" for e in ctl.extras)
    gid = f"geyser:{g_entry.entry_id}"
    await water.async_save_settings({"pool_mode": "solar", "pool_hours": 6,
                                     "pool_schedules": [{"enabled": True, "days": [0, 1, 2, 3, 4, 5, 6], "start": "08:00", "end": "17:00"}]}, admin=True)
    on.clear(); off.clear()
    freezer.tick(timedelta(minutes=3))  # past the geyser's relay-protection time after start-up

    # 2.5 kW spare, geyser first (default order): geyser starts, nothing left for the pool
    await solar.async_save_settings({"order": [gid, "pool"]})
    assert any(c.data["entity_id"] == "switch.geyser" for c in on)
    assert not any(c.data["entity_id"] == "switch.swembad" for c in on)
    assert geyser.decision.source == "solar" and "priority 1" in geyser.decision.reason
    assert "Waiting for solar" in water.pool_reason

    # geyser now running 3 kW; solar drops to 2 kW -> spare without managed loads = 1.5 kW: geyser keeps, pool waits
    hass.states.async_set("switch.geyser", "on")
    hass.states.async_set("sensor.pv", "2000", {"unit_of_measurement": "W"})
    hass.states.async_set("sensor.load", "3500", {"unit_of_measurement": "W"})
    await hass.async_block_till_done()
    freezer.tick(timedelta(minutes=3))
    await solar.async_run()
    st = {l["id"]: l for l in solar.snapshot()["loads"]}
    assert st[gid]["grant"] and not st["pool"]["grant"]

    # user moves the pool to the top: pool starts on 1.5 kW, geyser (needs 0.8 kW keep, only 0.75 left) is switched off first
    on.clear(); off.clear()
    refresh = await hass.auth.async_create_refresh_token(hass_admin_user, CLIENT_ID)
    client = await hass_ws_client(hass, access_token=hass.auth.async_create_access_token(refresh))
    await client.send_json({"id": 1, "type": f"{DOMAIN}/solar_settings", "settings": {"order": ["pool", gid]}})
    msg = await client.receive_json()
    assert msg["success"], msg
    assert [l["id"] for l in msg["result"]["loads"]] == ["pool", gid]
    await hass.async_block_till_done()
    assert any(c.data["entity_id"] == "switch.swembad" for c in on)
    assert any(c.data["entity_id"] == "switch.geyser" for c in off)

    # sharing off: geyser goes back to its own rules
    await solar.async_save_settings({"enabled": False})
    assert geyser.solar_grant is None

    await hass.config_entries.async_unload(h_entry.entry_id)
    await hass.config_entries.async_unload(g_entry.entry_id)
    await hass.async_block_till_done()


async def test_irrigation(enable_custom_integrations, hass: HomeAssistant, hass_ws_client, hass_admin_user, freezer):
    from pytest_homeassistant_custom_component.common import async_mock_service
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=5, minutes=29, seconds=50))
    for mod in ("http", "frontend"):
        assert await async_setup_component(hass, mod, {})
    on = async_mock_service(hass, "homeassistant", "turn_on")
    off = async_mock_service(hass, "homeassistant", "turn_off")
    hass.states.async_set("sensor.pv", "0", {"unit_of_measurement": "W"})
    for v in ("buite_gras", "binne_tuin", "binne_gras"):
        hass.states.async_set(f"switch.{v}", "off", {"friendly_name": v.replace("_", " ").title()})
    hass.states.async_set("switch.borehole", "off")
    hass.states.async_set("weather.home", "sunny")
    entry = MockConfigEntry(domain=DOMAIN, title="Huis", data={"name": "Huis", "preset": "victron", "solar_power": ["sensor.pv"]})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    irr = hass.data[DOMAIN]["irrigation"]

    refresh = await hass.auth.async_create_refresh_token(hass_admin_user, CLIENT_ID)
    client = await hass_ws_client(hass, access_token=hass.auth.async_create_access_token(refresh))
    await client.send_json({"id": 1, "type": f"{DOMAIN}/irrigation_entities"})
    opts = (await client.receive_json())["result"]
    assert any(o["id"] == "switch.binne_tuin" for o in opts["valves"]) and any(o["id"] == "weather.home" for o in opts["rain"])

    today = dt_util.now().weekday()
    await client.send_json({"id": 2, "type": f"{DOMAIN}/irrigation_settings", "settings": {
        "zones": [{"name": "Buite Gras", "entity": "switch.buite_gras", "minutes": 10},
                  {"name": "Binne Tuin", "entity": "switch.binne_tuin", "minutes": 5},
                  {"name": "Binne Gras", "entity": "switch.binne_gras", "minutes": 0}],
        "programs": [{"enabled": True, "days": [today], "start": "05:30", "zones": []}],
        "pump_entity": "switch.borehole", "rain_entity": "weather.home", "amount": 100}})
    msg = await client.receive_json()
    assert msg["success"], msg
    await hass.async_block_till_done()
    irr = hass.data[DOMAIN]["irrigation"]   # entry reloaded after the first valves were added
    assert len(irr.zones) == 3
    assert hass.states.get("sensor.huis_irrigation").state == "Idle"
    z = {x["name"]: x["id"] for x in irr.zones}

    # 05:30 program starts: first valve + pump on
    on.clear(); off.clear()
    freezer.tick(timedelta(seconds=15))
    await irr._tick()
    assert [c.data["entity_id"] for c in on] == ["switch.buite_gras", "switch.borehole"]
    hass.states.async_set("switch.buite_gras", "on"); hass.states.async_set("switch.borehole", "on")
    await hass.async_block_till_done()
    snap = irr.snapshot()
    assert snap["run"]["name"] == "Buite Gras" and snap["run"]["total"] == 2   # 0-minute valve skipped

    # after 10 min: next valve opens BEFORE the previous one closes
    on.clear(); off.clear()
    freezer.tick(timedelta(minutes=10, seconds=1))
    await irr._tick()
    assert [c.data["entity_id"] for c in on] == ["switch.binne_tuin"]
    assert [c.data["entity_id"] for c in off] == ["switch.buite_gras"]
    hass.states.async_set("switch.buite_gras", "off"); hass.states.async_set("switch.binne_tuin", "on")
    await hass.async_block_till_done()

    # after 5 more min: pump off first, then the last valve; run logged
    on.clear(); off.clear()
    freezer.tick(timedelta(minutes=5, seconds=1))
    await irr._tick()
    assert [c.data["entity_id"] for c in off] == ["switch.borehole", "switch.binne_tuin"]
    assert irr.run is None and len(irr.snapshot()["today"]) == 2 and irr.snapshot()["today_minutes"] == 15
    hass.states.async_set("switch.binne_tuin", "off"); hass.states.async_set("switch.borehole", "off")
    await hass.async_block_till_done()

    # valve opened by hand closes itself after its time
    off.clear()
    hass.states.async_set("switch.binne_tuin", "on")
    await hass.async_block_till_done()
    assert "switch.binne_tuin" in irr.manual_off
    freezer.tick(timedelta(minutes=5, seconds=6))
    await irr._tick()
    assert [c.data["entity_id"] for c in off] == ["switch.binne_tuin"]
    hass.states.async_set("switch.binne_tuin", "off")
    await hass.async_block_till_done()

    # rain: tomorrow's program is skipped
    hass.states.async_set("weather.home", "rainy")
    assert irr.skip_reason(dt_util.now()) == "Raining (weather)"
    # rain delay + run a single zone by hand + stop (new connection: the clock jumps above outlast the websocket heartbeat)
    refresh = await hass.auth.async_create_refresh_token(hass_admin_user, CLIENT_ID)
    client = await hass_ws_client(hass, access_token=hass.auth.async_create_access_token(refresh))
    await client.send_json({"id": 3, "type": f"{DOMAIN}/irrigation_action", "action": "rain_delay", "hours": 48})
    assert "Rain delay" in (await client.receive_json())["result"]["skip"]
    on.clear(); off.clear()
    await client.send_json({"id": 4, "type": f"{DOMAIN}/irrigation_action", "action": "run_zone", "zone": z["Binne Gras"], "minutes": 3})
    msg = await client.receive_json()
    assert msg["success"] and msg["result"]["run"]["name"] == "Binne Gras"
    await client.send_json({"id": 5, "type": f"{DOMAIN}/irrigation_action", "action": "stop"})
    assert (await client.receive_json())["result"]["run"] is None
    assert "switch.binne_gras" in [c.data["entity_id"] for c in off]

    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_battery_backup_and_full_times(enable_custom_integrations, hass: HomeAssistant, hass_ws_client, hass_admin_user):
    _states(hass, 0.5, 2000, 0, -1500, 70)
    await _flow(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    c = hass.data[DOMAIN]["controller"]
    snap = c.snapshot()
    assert snap["battery"]["drain_w"] == 1500 and snap["battery"]["backup_h"] is None   # size not known yet
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/battery_settings", "settings": {"capacity_kwh": 10, "reserve": 20}})
    r = await ws.receive_json()
    assert r["success"], r
    assert abs(r["result"]["battery"]["backup_h"] - 3.33) < 0.01 and r["result"]["battery"]["capacity_source"] == "set"
    assert r["result"]["battery"]["scene_times"] is True        # battery times on the Property picture: on by default
    await ws.send_json({"id": 2, "type": f"{DOMAIN}/battery_settings", "settings": {"capacity_kwh": 5000}})
    assert not (await ws.receive_json())["success"]
    await ws.send_json({"id": 3, "type": f"{DOMAIN}/battery_settings", "settings": {"scene_times": False}})
    r = await ws.receive_json()
    assert r["result"]["battery"]["scene_times"] is False and r["result"]["battery"]["capacity_kwh"] == 10
    c._notify(force=True)
    await hass.async_block_till_done()
    st = hass.states.get("sensor.wynand_huis_battery_backup_time")
    assert st is not None and abs(float(st.state) - 3.33) < 0.01, st
    # sun comes up: charging 3 kW from 70 % -> 1 h to full
    _states(hass, 4.0, 1000, 0, 3000, 70)
    await hass.async_block_till_done()
    c._smooth.clear()
    c._read_live()
    o = c.outlook()
    assert o["state"] == "charging" and o["full_h"] == 1 and o["backup_h"] is None
    await hass.config_entries.async_unload(c.entry.entry_id)


async def test_irrigation_station_setpoint(enable_custom_integrations, hass: HomeAssistant, hass_ws_client, hass_admin_user):
    """Each station can run the booster at its own pressure; afterwards the normal set point comes back."""
    from pytest_homeassistant_custom_component.common import async_mock_service
    for mod in ("http", "frontend"):
        assert await async_setup_component(hass, mod, {})
    async_mock_service(hass, "homeassistant", "turn_on")
    async_mock_service(hass, "homeassistant", "turn_off")
    sets = async_mock_service(hass, "number", "set_value")
    hass.states.async_set("sensor.pv", "0", {"unit_of_measurement": "W"})
    for v in ("roses", "lawn"):
        hass.states.async_set(f"switch.{v}", "off")
    hass.states.async_set("number.booster_sp", "350", {"unit_of_measurement": "kPa"})   # 3.5 bar
    entry = MockConfigEntry(domain=DOMAIN, title="Huis", data={"name": "Huis", "preset": "victron", "solar_power": ["sensor.pv"]},
                            options={"water_setpoint": "number.booster_sp"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/irrigation_settings", "settings": {
        "zones": [{"name": "Roses", "entity": "switch.roses", "minutes": 5, "setpoint": 2.5},
                  {"name": "Lawn", "entity": "switch.lawn", "minutes": 5, "setpoint": None}]}})
    assert (await ws.receive_json())["success"]
    await hass.async_block_till_done()
    irr = hass.data[DOMAIN]["irrigation"]
    assert irr.snapshot()["setpoint_ok"] and irr.zones[0]["setpoint"] == 2.5 and irr.zones[1]["setpoint"] is None
    roses = irr.zones[0]["id"]
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 2, "type": f"{DOMAIN}/irrigation_action", "action": "run_zone", "zone": roses, "minutes": 3})
    assert (await ws.receive_json())["success"]
    assert sets[-1].data == {"entity_id": "number.booster_sp", "value": 250.0} and irr.settings["sp_restore"] == 3.5
    hass.states.async_set("number.booster_sp", "250", {"unit_of_measurement": "kPa"})
    await ws.send_json({"id": 3, "type": f"{DOMAIN}/irrigation_action", "action": "stop"})
    assert (await ws.receive_json())["success"]
    assert sets[-1].data == {"entity_id": "number.booster_sp", "value": 350.0} and irr.settings["sp_restore"] is None
    # a station set point out of range is refused
    await ws.send_json({"id": 4, "type": f"{DOMAIN}/irrigation_settings", "settings": {"zones": [{"id": roses, "name": "Roses", "entity": "switch.roses", "minutes": 5, "setpoint": 40}]}})
    assert not (await ws.receive_json())["success"]
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_water_use_house_and_valves(enable_custom_integrations, hass: HomeAssistant, hass_ws_client, hass_admin_user, freezer):
    """Water use from the pump curve: litres per day, per irrigation valve and for the house, plus the sensors."""
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=9))
    entry, on, off, _ = await _water_entry(hass)
    w = hass.data[DOMAIN]["water"]
    hass.states.async_set("sensor.druk_hz", "50", {"unit_of_measurement": "Hz"})
    hass.states.async_set("sensor.water_druk", "350", {"unit_of_measurement": "kPa"})   # 3.5 bar -> 2.95 m³/h ≈ 49 L/min
    hass.states.async_set("switch.roses", "off")
    refresh = await hass.auth.async_create_refresh_token(hass_admin_user, CLIENT_ID)
    client = await hass_ws_client(hass, access_token=hass.auth.async_create_access_token(refresh))
    await client.send_json({"id": 1, "type": f"{DOMAIN}/water_settings", "settings": {"flow_enabled": True}})
    assert (await client.receive_json())["success"]
    await client.send_json({"id": 2, "type": f"{DOMAIN}/irrigation_settings", "settings": {
        "zones": [{"name": "Roses", "entity": "switch.roses", "minutes": 5}]}})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done(wait_background_tasks=True)
    w = hass.data[DOMAIN]["water"]                       # the first valve reloads the app
    assert w.live["flow_lpm"] == pytest.approx(49.2, abs=0.1)
    roses = hass.data[DOMAIN]["irrigation"].zones[0]["id"]

    freezer.tick(timedelta(minutes=2))                  # 2 min of house use
    hass.states.async_set("switch.roses", "on")         # valve opens -> house water booked up to now
    await hass.async_block_till_done()
    freezer.tick(timedelta(minutes=3))                  # 3 min of roses
    hass.states.async_set("switch.roses", "off")
    await hass.async_block_till_done()
    u = w.usage()
    assert u["house_today"] == pytest.approx(98.5, abs=1) and u["zones"][roses]["today"] == pytest.approx(147.7, abs=1)
    assert u["zones"][roses]["last"] == pytest.approx(147.7, abs=1) and u["today"] == pytest.approx(246.2, abs=1)
    assert len(u["zones"][roses]["week"]) == 7 and u["zones"][roses]["week"][-1] == pytest.approx(147.7, abs=1)

    await client.send_json({"id": 3, "type": f"{DOMAIN}/state"})
    ws = (await client.receive_json())["result"]["water"]
    assert ws["usage"]["zones"][roses]["month"] == pytest.approx(147.7, abs=1)
    await hass.config_entries.async_reload(entry.entry_id)     # sensors are made when a pressure sensor is set
    await hass.async_block_till_done(wait_background_tasks=True)
    assert float(hass.states.get("sensor.huis_water_used_today").state) == pytest.approx(246.2, abs=1)
    assert float(hass.states.get("sensor.huis_water_used_total").state) == pytest.approx(0.246, abs=0.002)
    assert hass.states.get("sensor.huis_water_flow").attributes["unit_of_measurement"] == "L/min"
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_tank_estimate_and_borehole_alarm(enable_custom_integrations, hass: HomeAssistant, hass_ws_client, hass_admin_user, freezer):
    """No level sensor: the borehole float switch + the water used give the tank level; a long fill raises an alarm."""
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=9))
    entry, on, off, _ = await _water_entry(hass)
    w = hass.data[DOMAIN]["water"]
    hass.states.async_set("sensor.druk_hz", "50", {"unit_of_measurement": "Hz"})
    hass.states.async_set("sensor.water_druk", "350", {"unit_of_measurement": "kPa"})   # ≈ 49 L/min to the house
    hass.states.async_set("switch.borehole", "off")
    refresh = await hass.auth.async_create_refresh_token(hass_admin_user, CLIENT_ID)
    client = await hass_ws_client(hass, access_token=hass.auth.async_create_access_token(refresh))
    await client.send_json({"id": 1, "type": f"{DOMAIN}/water_settings", "settings": {
        "flow_enabled": True, "tank_size_l": 2500, "borehole_entity": "switch.borehole", "tank_refill_pct": 67, "borehole_long_min": 30}})
    assert (await client.receive_json())["success"]
    await w.async_evaluate()
    assert w.snapshot()["tank"]["level_l"] is None and w.live["tank_est"]
    hass.states.async_set("switch.borehole", "on")
    await w.async_evaluate()
    assert w.live["tank_l"] == 1675 and w.live["tank"] == 67.0 and w.live["borehole"] is True
    freezer.tick(timedelta(minutes=2))
    await w.async_evaluate()
    assert w.live["tank_l"] == pytest.approx(1675 - 98, abs=2)        # 2 min of house water out
    al = hass.data[DOMAIN]["alarms"]
    await al.async_save([{"type": "borehole_long", "enabled": True}, {"type": "tank_low", "enabled": True, "value": 30, "minutes": 0}], None)
    freezer.tick(timedelta(minutes=31))
    await w.async_evaluate(); await al.async_evaluate()
    assert w.live["borehole_long"] and [a["name"] for a in al.snapshot()["active"]] == ["Borehole running too long"]
    hass.states.async_set("switch.borehole", "off")                     # float lifts: full
    await w.async_evaluate(); await al.async_evaluate()
    assert w.live["tank_l"] == 2500 and not al.snapshot()["active"]
    assert w.tank_info()["inflow_lpm"] > 0 and len(w.tank_info()["fills"]) == 1
    await client.send_json({"id": 9, "type": f"{DOMAIN}/water_action", "action": "tank_level", "value": "80"})   # set by hand
    res = await client.receive_json()
    assert res["success"] and res["result"]["tank"]["level_l"] == 2000 and w.live["tank"] == 80.0
    await client.send_json({"id": 10, "type": f"{DOMAIN}/water_action", "action": "tank_level", "value": "120"})
    assert not (await client.receive_json())["success"]
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_float_switch_calibrates_and_controls_borehole(enable_custom_integrations, hass: HomeAssistant, hass_ws_client, hass_admin_user, freezer):
    """The Shelly input wired to the float: exact tank levels, and (optionally) the app switches the borehole relay."""
    from pytest_homeassistant_custom_component.common import async_mock_service
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=9))
    entry, on, off, _ = await _water_entry(hass)
    w = hass.data[DOMAIN]["water"]
    hass.states.async_set("binary_sensor.shelly_input", "off")      # off = full (input on means: needs water)
    hass.states.async_set("switch.shelly_borehole", "off")
    ons, offs = async_mock_service(hass, "homeassistant", "turn_on"), async_mock_service(hass, "homeassistant", "turn_off")
    refresh = await hass.auth.async_create_refresh_token(hass_admin_user, CLIENT_ID)
    client = await hass_ws_client(hass, access_token=hass.auth.async_create_access_token(refresh))
    await client.send_json({"id": 1, "type": f"{DOMAIN}/water_settings", "settings": {
        "flow_enabled": True, "tank_size_l": 2500, "tank_refill_pct": 67, "float_entity": "binary_sensor.shelly_input",
        "float_on_means": "low", "borehole_switch": "switch.shelly_borehole", "borehole_control": True}})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    hass.states.async_set("binary_sensor.shelly_input", "on")       # float drops -> needs water
    await hass.async_block_till_done()                               # reacts at once (no 20 s wait)
    assert w.live["float_low"] is True and w.live["tank_l"] == 1675
    assert ons and ons[-1].data["entity_id"] == "switch.shelly_borehole"
    hass.states.async_set("switch.shelly_borehole", "on")
    freezer.tick(timedelta(minutes=30))
    hass.states.async_set("binary_sensor.shelly_input", "off")      # float lifts -> full
    await hass.async_block_till_done()
    assert w.live["tank_l"] == 2500 and offs and offs[-1].data["entity_id"] == "switch.shelly_borehole"
    assert w.tank_info()["fills"][0]["minutes"] == pytest.approx(30, abs=0.5)
    p = w.tank_info()["pumped"]
    used = w.tank_info()["fills"][0]["in_l"] - 825                       # what the house used during the fill
    assert used >= 0 and p["today"] == 825 + used and p["total_m3"] == pytest.approx((825 + used) / 1000, abs=0.002)
    assert p["now"] is None and p["week"][-1]["l"] == p["today"]
    assert p["starts_today"] == 1                                        # the relay went off -> on once
    hass.states.async_set("switch.shelly_borehole", "off"); await hass.async_block_till_done()
    hass.states.async_set("switch.shelly_borehole", "on"); await hass.async_block_till_done()
    hass.states.async_set("switch.shelly_borehole", "unavailable"); await hass.async_block_till_done()
    hass.states.async_set("switch.shelly_borehole", "on"); await hass.async_block_till_done()   # a dropout is not a start
    assert w.tank_info()["pumped"]["starts_today"] == 2
    await client.send_json({"id": 2, "type": f"{DOMAIN}/water_settings", "settings": {"float_entity": "sensor.x_power", "borehole_switch": "sensor.y"}})
    assert not (await client.receive_json())["success"]
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_valve_closes_after_its_litres(enable_custom_integrations, hass: HomeAssistant, hass_ws_client, hass_admin_user, freezer):
    """A valve with a litre limit closes when the water counter says it has given that much."""
    from pytest_homeassistant_custom_component.common import async_mock_service
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=9))
    entry, on, off, _ = await _water_entry(hass)
    hass.states.async_set("sensor.druk_hz", "50", {"unit_of_measurement": "Hz"})
    hass.states.async_set("sensor.water_druk", "350", {"unit_of_measurement": "kPa"})   # ≈ 49 L/min
    hass.states.async_set("switch.roses", "off")
    refresh = await hass.auth.async_create_refresh_token(hass_admin_user, CLIENT_ID)
    client = await hass_ws_client(hass, access_token=hass.auth.async_create_access_token(refresh))
    await client.send_json({"id": 1, "type": f"{DOMAIN}/water_settings", "settings": {"flow_enabled": True}})
    assert (await client.receive_json())["success"]
    await client.send_json({"id": 2, "type": f"{DOMAIN}/irrigation_settings", "settings": {
        "zones": [{"name": "Roses", "entity": "switch.roses", "minutes": 30, "litres": 100}]}})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done(wait_background_tasks=True)
    irrc = hass.data[DOMAIN]["irrigation"]
    roses = irrc.zones[0]["id"]
    assert irrc.zones[0]["litres"] == 100
    ons, offs = async_mock_service(hass, "homeassistant", "turn_on"), async_mock_service(hass, "homeassistant", "turn_off")
    client = await hass_ws_client(hass, access_token=hass.auth.async_create_access_token(refresh))
    await client.send_json({"id": 3, "type": f"{DOMAIN}/irrigation_action", "action": "run_zone", "zone": roses, "minutes": 30})
    assert (await client.receive_json())["success"]
    hass.states.async_set("switch.roses", "on"); await hass.async_block_till_done()
    freezer.tick(timedelta(minutes=1)); await hass.data[DOMAIN]["water"].async_evaluate(); await irrc._tick()
    assert irrc.run is not None and irrc.snapshot()["run"]["litres"] == pytest.approx(49, abs=2) and irrc.snapshot()["run"]["litres_limit"] == 100
    freezer.tick(timedelta(minutes=1, seconds=10)); await hass.data[DOMAIN]["water"].async_evaluate(); await irrc._tick()
    assert irrc.run is None and any(c.data["entity_id"] == "switch.roses" for c in offs)    # closed at ~105 L, long before 30 min
    assert "after" in irrc.last_note or "Finished" in irrc.last_note
    await client.send_json({"id": 4, "type": f"{DOMAIN}/irrigation_settings", "settings": {"zones": [{"id": roses, "name": "Roses", "entity": "switch.roses", "minutes": 30, "litres": 0.5}]}})
    assert not (await client.receive_json())["success"]
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_irrigation_pause_and_resume(enable_custom_integrations, hass: HomeAssistant, hass_ws_client, hass_admin_user, freezer):
    """Pause closes the valve and keeps the time left; Resume opens it again for that time; a forgotten pause ends."""
    from pytest_homeassistant_custom_component.common import async_mock_service
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=9))
    for mod in ("http", "frontend"):
        assert await async_setup_component(hass, mod, {})
    ons, offs = async_mock_service(hass, "homeassistant", "turn_on"), async_mock_service(hass, "homeassistant", "turn_off")
    hass.states.async_set("sensor.pv", "0", {"unit_of_measurement": "W"})
    hass.states.async_set("switch.roses", "off")
    entry = MockConfigEntry(domain=DOMAIN, title="Huis", data={"name": "Huis", "preset": "victron", "solar_power": ["sensor.pv"]})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    refresh = await hass.auth.async_create_refresh_token(hass_admin_user, CLIENT_ID)
    tok = hass.auth.async_create_access_token(refresh)
    ws = await hass_ws_client(hass, access_token=tok)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/irrigation_settings", "settings": {"zones": [{"name": "Roses", "entity": "switch.roses", "minutes": 10}]}})
    assert (await ws.receive_json())["success"]
    await hass.async_block_till_done(wait_background_tasks=True)
    irrc = hass.data[DOMAIN]["irrigation"]
    zid = irrc.zones[0]["id"]
    ws = await hass_ws_client(hass, access_token=tok)
    act = lambda i, a, **kw: ws.send_json({"id": i, "type": f"{DOMAIN}/irrigation_action", "action": a, **kw})  # noqa: E731
    await act(2, "run_zone", zone=zid, minutes=10); assert (await ws.receive_json())["success"]
    freezer.tick(timedelta(minutes=4))
    await act(3, "pause"); res = await ws.receive_json()
    assert res["success"] and res["result"]["run"]["paused"] and res["result"]["run"]["remaining"] == 360
    assert offs[-1].data["entity_id"] == "switch.roses"
    freezer.tick(timedelta(minutes=30)); await irrc._tick()
    assert irrc.run is not None and irrc.snapshot()["run"]["remaining"] == 360          # time stands still while paused
    await act(4, "resume"); res = await ws.receive_json()
    assert res["success"] and not res["result"]["run"]["paused"] and ons[-1].data["entity_id"] == "switch.roses"
    freezer.tick(timedelta(minutes=6, seconds=5)); await irrc._tick()
    assert irrc.run is None                                                              # finished after the 6 min left
    await act(5, "run_zone", zone=zid, minutes=10); assert (await ws.receive_json())["success"]
    await act(6, "pause"); assert (await ws.receive_json())["success"]
    freezer.tick(timedelta(hours=2, minutes=1)); await irrc._tick()
    assert irrc.run is None                                                              # forgotten pause ends the run
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_pump_trip_pauses_watering(enable_custom_integrations, hass: HomeAssistant, hass_ws_client, hass_admin_user, freezer):
    """A dry-run trip pauses the watering valve; new watering is refused; Reset carries on with the paused valve."""
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=9))
    entry, on, off, notes = await _water_entry(hass)
    hass.states.async_set("switch.roses", "off")
    refresh = await hass.auth.async_create_refresh_token(hass_admin_user, CLIENT_ID)
    tok = hass.auth.async_create_access_token(refresh)
    client = await hass_ws_client(hass, access_token=tok)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/irrigation_settings", "settings": {"zones": [{"name": "Roses", "entity": "switch.roses", "minutes": 20}]}})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done(wait_background_tasks=True)       # first valve reloads the app
    client = await hass_ws_client(hass, access_token=tok)
    await client.send_json({"id": 2, "type": f"{DOMAIN}/water_settings", "settings": {"dry_run_enabled": True, "dry_run_bar": 0.5, "dry_run_seconds": 60}})
    assert (await client.receive_json())["success"]
    w, irrc = hass.data[DOMAIN]["water"], hass.data[DOMAIN]["irrigation"]
    zid = irrc.zones[0]["id"]
    hass.states.async_set("sensor.water_druk", "300", {"unit_of_measurement": "kPa"}); await hass.async_block_till_done()
    await client.send_json({"id": 3, "type": f"{DOMAIN}/irrigation_action", "action": "run_zone", "zone": zid, "minutes": 20})
    assert (await client.receive_json())["success"]
    hass.states.async_set("switch.roses", "on"); await hass.async_block_till_done()
    freezer.tick(timedelta(minutes=5))
    hass.states.async_set("sensor.water_druk", "19", {"unit_of_measurement": "kPa"}); await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=70))
    hass.states.async_set("sensor.water_druk", "18", {"unit_of_measurement": "kPa"}); await hass.async_block_till_done()
    assert w.guard.tripped
    snap = irrc.snapshot()["run"]
    assert snap["paused"] and snap["by_trip"] and snap["remaining"] == pytest.approx(15 * 60, abs=80)
    assert any(c.data["entity_id"] == "switch.roses" for c in off)
    assert irrc.skip_reason(dt_util.now()).startswith("the booster pump is tripped")
    await client.send_json({"id": 4, "type": f"{DOMAIN}/irrigation_action", "action": "run_all"})
    assert not (await client.receive_json())["success"]                 # no new watering while tripped
    on.clear()
    hass.states.async_set("sensor.water_druk", "300", {"unit_of_measurement": "kPa"})
    await client.send_json({"id": 5, "type": f"{DOMAIN}/water_action", "action": "reset"})
    assert (await client.receive_json())["success"]
    assert any(c.data["entity_id"] == "switch.roses" for c in on) and not irrc.snapshot()["run"]["paused"]
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_hose_tap_time_and_litres(enable_custom_integrations, hass: HomeAssistant, hass_ws_client, hass_admin_user, freezer):
    """The hose tap opens on its own and closes after its litres or its time; programs leave it out."""
    from pytest_homeassistant_custom_component.common import async_mock_service
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=9))
    entry, on, off, _ = await _water_entry(hass)
    hass.states.async_set("sensor.druk_hz", "50", {"unit_of_measurement": "Hz"})
    hass.states.async_set("sensor.water_druk", "350", {"unit_of_measurement": "kPa"})   # ≈ 49 L/min
    for v in ("kraan", "roses"):
        hass.states.async_set(f"switch.{v}", "off")
    refresh = await hass.auth.async_create_refresh_token(hass_admin_user, CLIENT_ID)
    tok = hass.auth.async_create_access_token(refresh)
    client = await hass_ws_client(hass, access_token=tok)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/water_settings", "settings": {"flow_enabled": True}})
    assert (await client.receive_json())["success"]
    await client.send_json({"id": 2, "type": f"{DOMAIN}/irrigation_settings", "settings": {"zones": [
        {"name": "Roses", "entity": "switch.roses", "minutes": 10}, {"name": "Kraan", "entity": "switch.kraan", "minutes": 10}]}})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done(wait_background_tasks=True)
    irrc = hass.data[DOMAIN]["irrigation"]
    kraan = next(z["id"] for z in irrc.zones if z["name"] == "Kraan")
    assert [z["is_hose"] for z in irrc.snapshot()["zones"]] == [False, True]
    offs = async_mock_service(hass, "homeassistant", "turn_off"); async_mock_service(hass, "homeassistant", "turn_on")
    client = await hass_ws_client(hass, access_token=tok)
    await client.send_json({"id": 3, "type": f"{DOMAIN}/irrigation_action", "action": "hose_start", "zone": kraan, "litres": 100})
    res = await client.receive_json()
    assert res["success"] and res["result"]["hose"]["litres_limit"] == 100 and res["result"]["run"] is None
    hass.states.async_set("switch.kraan", "on"); await hass.async_block_till_done()
    freezer.tick(timedelta(minutes=1)); await hass.data[DOMAIN]["water"].async_evaluate(); await irrc._tick()
    assert irrc.hose is not None and irrc.hose_info()["litres"] == pytest.approx(49, abs=2)
    freezer.tick(timedelta(minutes=1, seconds=10)); await hass.data[DOMAIN]["water"].async_evaluate(); await irrc._tick()
    assert irrc.hose is None and any(c.data["entity_id"] == "switch.kraan" for c in offs) and "100 L reached" in irrc.last_note
    hass.states.async_set("switch.kraan", "off"); await hass.async_block_till_done()
    await client.send_json({"id": 4, "type": f"{DOMAIN}/irrigation_action", "action": "hose_start", "zone": kraan, "minutes": 5})
    assert (await client.receive_json())["success"]
    freezer.tick(timedelta(minutes=5, seconds=5)); await irrc._tick()
    assert irrc.hose is None and "time up" in irrc.last_note
    await client.send_json({"id": 5, "type": f"{DOMAIN}/irrigation_action", "action": "run_all"})
    res = await client.receive_json()
    assert res["success"] and res["result"]["run"]["total"] == 1                  # Run all leaves the hose tap out
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_dashboard_card_is_loaded_everywhere(enable_custom_integrations, hass: HomeAssistant):
    """The Hamlet Home dashboard card is added to the dashboard resources (and kept at the current version)."""
    from homeassistant.components.lovelace.const import LOVELACE_DATA
    for mod in ("http", "frontend", "lovelace"):
        assert await async_setup_component(hass, mod, {})
    res = hass.data[LOVELACE_DATA].resources
    await res.async_load(); res.loaded = True
    await res.async_create_item({"res_type": "module", "url": "/hamlet_home_static/hamlet-home-card.js?v=0.0.1"})   # an old one
    hass.states.async_set("sensor.pv", "0", {"unit_of_measurement": "W"})
    entry = MockConfigEntry(domain=DOMAIN, title="Huis", data={"name": "Huis", "preset": "victron", "solar_power": ["sensor.pv"]})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    from custom_components.hamlet_home.const import VERSION
    urls = [r["url"] for r in res.async_items() if "hamlet-home-card" in r["url"]]
    assert urls == [f"/hamlet_home_static/hamlet-home-card.js?v={VERSION}"]
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
