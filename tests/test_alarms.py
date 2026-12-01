"""Alarms: the ready-made checks, the for-X-minutes timing, pop-up data, notifications and the websocket."""
import importlib.util
import pathlib
from datetime import timedelta

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import async_mock_service

from .test_integration import DOMAIN, _water_entry

_spec = importlib.util.spec_from_file_location("hh_alarms", pathlib.Path(__file__).parents[1] / "custom_components/hamlet_home/alarms.py")
al = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(al)


def rule(t, **kw):
    r = al.new_rule(t)
    r.update(kw)
    return al.validate_rule(r)


def test_checks():
    ctx = {"battery_current": -180.0, "battery": -6500, "load": 8200, "soc": 18, "grid_available": False,
           "geysers": [{"entry_id": "g1", "name": "Geyser 1", "temp": 41}, {"entry_id": "g2", "name": "Geyser 2", "temp": 60}],
           "pump_tripped": True, "inverter_state": "Fault", "minutes_now": 18 * 60, "states": {"sensor.x": ("31", "°C")}}
    assert al.check(rule("battery_current", value=150), ctx)[0] is True
    assert "180 A discharging" in al.check(rule("battery_current", value=150), ctx)[1]
    assert al.check(rule("load_high", value=7000), ctx)[0] is True
    assert al.check(rule("soc_low", value=20), ctx)[0] is True
    assert al.check(rule("grid_down"), ctx)[0] is True
    hit, text = al.check(rule("geyser_cold", value=50, time="17:00"), ctx)
    assert hit and "Geyser 1 41°C" in text and "Geyser 2" not in text
    assert al.check(rule("geyser_cold", value=50, time="19:00"), ctx)[0] is False      # not that late yet
    assert al.check(rule("pump_trip"), ctx)[0] is True
    assert al.check(rule("inverter_fault"), ctx)[0] is True
    assert al.check(rule("sensor", entity="sensor.x", op="above", value=30), ctx)[0] is True
    assert al.check(rule("sensor", entity="sensor.missing", op="above", value=30), ctx)[0] is None
    assert al.check(rule("battery_current", value=150), {"battery_current": None})[0] is None


def test_validation():
    try:
        al.validate_rule({"type": "sensor", "entity": "", "op": "above", "value": 1})
        raise AssertionError
    except ValueError:
        pass
    try:
        al.validate_rule({"type": "load_high", "value": "lots"})
        raise AssertionError
    except ValueError:
        pass


async def test_alarm_fires_pops_up_and_clears(enable_custom_integrations, hass: HomeAssistant, hass_ws_client, hass_admin_user):
    entry, *_ = await _water_entry(hass)
    a = hass.data[DOMAIN]["alarms"]
    pushes = async_mock_service(hass, "notify", "mobile_app_test")
    assert {r["type"] for r in a.rules} >= {"load_high", "soc_low", "grid_down", "device_alarm"}
    # only the inverter / battery's own alarms are on from the start
    assert [r["type"] for r in a.rules if r["enabled"]] == ["device_alarm"]
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/alarms"})
    full = (await ws.receive_json())["result"]
    assert full["available"]["load_high"] and "mobile_app_test" in full["notify_options"]
    rules = [{**r, "enabled": r["type"] == "load_high", "value": 300, "minutes": 0} for r in full["rules"]]
    await ws.send_json({"id": 2, "type": f"{DOMAIN}/alarms_save", "rules": rules, "targets": ["mobile_app_test", "nope"]})
    res = await ws.receive_json()
    assert res["success"], res
    # load is 500 W (> 300): fires straight away (minutes 0)
    assert [x["name"] for x in a.snapshot()["active"]] == ["Too much load"]
    assert pushes and pushes[-1].data["title"] == "Too much load" and a.targets == ["mobile_app_test"]
    await ws.send_json({"id": 3, "type": f"{DOMAIN}/alarms_ack"})
    assert (await ws.receive_json())["success"] and a.snapshot()["active"][0]["acked"]
    # load drops: clears
    hass.states.async_set("sensor.load", "100", {"unit_of_measurement": "W"})
    await hass.async_block_till_done()
    await a.async_evaluate()
    assert a.snapshot()["active"] == [] and a.history[-1]["cleared"]
    # for-X-minutes: a 5 min rule doesn't fire on the first look
    hass.states.async_set("sensor.load", "500", {"unit_of_measurement": "W"})
    await hass.async_block_till_done()
    rules = [{**r, "enabled": r["type"] == "load_high", "value": 300, "minutes": 5} for r in a.rules]
    await a.async_save(rules, None)
    assert a.snapshot()["active"] == []
    st = a.state[[r for r in a.rules if r["type"] == "load_high"][0]["id"]]
    st["since"] -= timedelta(minutes=6)
    await a.async_evaluate()
    assert [x["name"] for x in a.snapshot()["active"]] == ["Too much load"]


def test_device_alarm_states():
    from custom_components.hamlet_home import device_alarms as da
    assert [da.status(v) for v in ("ok", "OK", "0", "No alarm", "No error", "unavailable", "Normal")] == [None] * 7
    assert [da.status(v) for v in ("1", "Warning", "2", "Alarm", "Overload")] == ["warning", "warning", "alarm", "alarm", "alarm"]
    # Victron through HA sends enum names: no_alarm / warning / alarm
    assert [da.status(v) for v in ("no_alarm", "No_Error", "no-warning", "ok", "inverting", "bulk")] == [None] * 6
    assert [da.status(v) for v in ("warning", "alarm", "high_temperature", "Battery voltage too high")] == ["warning", "alarm", "alarm", "alarm"]
    assert da.status("on", "binary_sensor") == "alarm" and da.status("off", "binary_sensor") is None
    assert da._is_alarm_entity("sensor.vebus_overload_alarm", "Overload alarm", None, "sensor")
    assert not da._is_alarm_entity("sensor.vebus_grid_lost_alarm", "Grid lost alarm", None, "sensor")     # Grid power off covers that
    for eid, name in (("sensor.vebus_alarm_raw_state", "Raw state"), ("sensor.vebus_alarm_state", "State"), ("sensor.vebus_alarm_type", "Type"),
                      ("sensor.system_dynamic_ess_error", "Dynamic ESS error")):
        assert not da._is_alarm_entity(eid, name, None, "sensor"), eid
    assert da._is_alarm_entity("sensor.battery_low_state_of_charge_alarm", "Low state-of-charge alarm", None, "sensor")
    assert da._is_alarm_entity("sensor.vebus_ripple_alarm", "Ripple alarm", None, "sensor")
    assert not da._is_alarm_entity("sensor.low_battery_alarm_voltage", "Low battery alarm voltage", "V", "sensor")
    assert da.kind("Pylontech battery low voltage") == "battery" and da.kind("SmartSolar MPPT error") == "charger" and da.kind("MultiPlus overload") == "inverter"


async def test_inverter_and_battery_alarms_pop_up(enable_custom_integrations, hass: HomeAssistant, hass_ws_client, hass_admin_user):
    from homeassistant.helpers import device_registry as dr
    from homeassistant.helpers import entity_registry as er
    from pytest_homeassistant_custom_component.common import MockConfigEntry
    gx = MockConfigEntry(domain="victron", title="GX")
    gx.add_to_hass(hass)
    dev_reg, ent_reg = dr.async_get(hass), er.async_get(hass)
    batt_dev = dev_reg.async_get_or_create(config_entry_id=gx.entry_id, identifiers={("victron", "bms")}, name="Pylontech Battery")
    inv_dev = dev_reg.async_get_or_create(config_entry_id=gx.entry_id, identifiers={("victron", "vebus")}, name="MultiPlus-II")

    def reg(eid, dev, state, attrs=None):
        dom, obj = eid.split(".")
        ent_reg.async_get_or_create(dom, "victron", obj, config_entry=gx, device_id=dev.id if dev else None, suggested_object_id=obj)
        hass.states.async_set(eid, state, attrs or {})

    reg("sensor.load", inv_dev, "500", {"unit_of_measurement": "W"})      # the power-flow load sensor comes from the GX
    entry, *_ = await _water_entry(hass)
    reg("sensor.pylontech_battery_low_voltage_alarm", batt_dev, "ok", {"friendly_name": "Pylontech Battery Low voltage alarm"})
    reg("sensor.pylontech_battery_low_voltage_alarm_level", batt_dev, "46", {"unit_of_measurement": "V"})   # a setting – not watched
    reg("sensor.multiplus_ii_overload_alarm", inv_dev, "no_alarm", {"friendly_name": "MultiPlus-II Overload alarm"})
    reg("sensor.multiplus_ii_alarm_raw_state", inv_dev, "inverting", {"friendly_name": "MultiPlus-II Raw state"})    # not an alarm
    reg("binary_sensor.multiplus_ii_high_temperature_alarm", inv_dev, "off", {"friendly_name": "MultiPlus-II High temperature alarm"})
    hass.states.async_set("sensor.someone_elses_alarm", "on")                # not on the GX: ignored
    await hass.async_block_till_done()
    ctl, a = hass.data[DOMAIN]["controller"], hass.data[DOMAIN]["alarms"]
    da = ctl.device_alarms()
    assert da["watched"] == 3 and da["active"] == [] and "sensor.multiplus_ii_alarm_raw_state" not in da["ids"]
    pushes = async_mock_service(hass, "notify", "mobile_app_test")
    a.targets = ["mobile_app_test"]
    await a.async_evaluate()
    assert a.snapshot()["active"] == []

    # the battery warns: amber pop-up, and the power flow shows it on the battery
    hass.states.async_set("sensor.pylontech_battery_low_voltage_alarm", "1", {"friendly_name": "Pylontech Battery Low voltage alarm"})
    await hass.async_block_till_done()
    await a.async_evaluate()
    act = a.snapshot()["active"]
    assert len(act) == 1 and act[0]["name"] == "Inverter / battery alarm" and act[0]["level"] == "warning"
    assert act[0]["text"] == "Pylontech Battery: Low voltage alarm – warning"
    snap = ctl.snapshot()["device_alarms"]["active"]
    since = snap[0].pop("since")
    assert since == hass.states.get("sensor.pylontech_battery_low_voltage_alarm").last_changed.isoformat()
    assert snap == [{"entity_id": "sensor.pylontech_battery_low_voltage_alarm", "name": "Low voltage alarm", "device": "Pylontech Battery",
                     "kind": "battery", "level": "warning", "state": "1"}]
    a.acknowledge(None)

    # the inverter overheats as well: pops up again, now red
    hass.states.async_set("binary_sensor.multiplus_ii_high_temperature_alarm", "on", {"friendly_name": "MultiPlus-II High temperature alarm"})
    await hass.async_block_till_done()
    await a.async_evaluate()
    act = a.snapshot()["active"][0]
    assert not act["acked"] and act["level"] == "critical" and "MultiPlus-II: High temperature alarm – alarm" in act["text"]
    assert len(pushes) == 2 and pushes[-1].data["title"].startswith("⚠️")
    assert {x["kind"] for x in ctl.device_alarms()["active"]} == {"battery", "inverter"}

    # all clear
    hass.states.async_set("sensor.pylontech_battery_low_voltage_alarm", "ok")
    hass.states.async_set("binary_sensor.multiplus_ii_high_temperature_alarm", "off")
    await hass.async_block_till_done()
    await a.async_evaluate()
    assert a.snapshot()["active"] == [] and ctl.device_alarms()["active"] == []

    # Recent: one line for the whole episode, cleared; the log: each alarm on its own line with start and end
    recent = [h for h in a.history if h["name"] == "Inverter / battery alarm"]
    assert len(recent) == 1 and recent[0]["cleared"] and recent[0]["level"] == "critical"
    log = a.dev_log
    assert [(e["device"], e["name"], e["level"], e["kind"]) for e in log] == [
        ("Pylontech Battery", "Low voltage alarm", "warning", "battery"), ("MultiPlus-II", "High temperature alarm", "alarm", "inverter")]
    assert all(e["start"] and e["end"] for e in log)
    # the battery warning turns into an alarm: same line, now red
    hass.states.async_set("sensor.pylontech_battery_low_voltage_alarm", "1")
    await hass.async_block_till_done()
    await a.async_evaluate()
    hass.states.async_set("sensor.pylontech_battery_low_voltage_alarm", "2")
    await hass.async_block_till_done()
    await a.async_evaluate()
    assert len(a.dev_log) == 3 and a.dev_log[-1]["level"] == "alarm" and a.dev_log[-1]["end"] is None
    # "since" stays when it first came on, not when the warning turned into an alarm
    first = hass.states.get("sensor.pylontech_battery_low_voltage_alarm")
    assert [x["since"] for x in ctl.device_alarms()["active"]] == [ctl._dev_alarms._since["sensor.pylontech_battery_low_voltage_alarm"]]
    assert ctl._dev_alarms._since["sensor.pylontech_battery_low_voltage_alarm"] != first.last_changed.isoformat()
    # the log is kept over a restart and sent to the Alarms page
    assert a._data()["dev_log"] == a.dev_log
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/alarms"})
    full = (await ws.receive_json())["result"]
    assert full["dev_watched"] == 3 and full["dev_log"][0]["end"] is None and len(full["dev_log"]) == 3
