"""Telegram: status questions and commands through Home Assistant's Telegram bot events."""
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import async_mock_service

from .test_integration import DOMAIN, _water_entry


def test_parse():
    import importlib.util
    import pathlib
    import re as _re
    src = pathlib.Path(__file__).parents[1] / "custom_components/hamlet_home/telegram_commands.py"
    code = _re.sub(r"^from \.const import DOMAIN$", 'DOMAIN = "hamlet_home"', src.read_text(), flags=_re.M)
    tc = importlib.util.module_from_spec(importlib.util.spec_from_loader("tc", loader=None))
    exec(compile(code, str(src), "exec"), tc.__dict__)
    assert tc.parse("telegram_command", {"command": "/status@HamletBot", "args": []}) == ("status", [])
    assert tc.parse("telegram_command", {"command": "/pool", "args": ["on"]}) == ("pool", ["on"])
    assert tc.parse("telegram_command", {"command": "/start"}) == ("help", [])
    assert tc.parse("telegram_command", {"command": "/frogs"}) == ("unknown", ["frogs"])
    assert tc.parse("telegram_text", {"text": "Status"}) == ("status", [])
    assert tc.parse("telegram_text", {"text": "hello there"}) is None      # ordinary chat is left alone
    assert tc.parse("telegram_text", {"text": "water lawn 10"}) == ("water", ["lawn", "10"])


async def _say(hass, sent, text, chat=123):
    parts = text.split()
    hass.bus.async_fire("telegram_command", {"command": parts[0], "args": parts[1:], "chat_id": chat, "user_id": chat,
                                             "bot": {"config_entry_id": "bot1"}})
    await hass.async_block_till_done()
    return sent[-1].data


async def test_telegram_status_and_control(enable_custom_integrations, hass: HomeAssistant):
    entry, on, off, *_ = await _water_entry(hass)
    sent = async_mock_service(hass, "telegram_bot", "send_message")
    a = hass.data[DOMAIN]["alarms"]
    assert a.telegram == {"status": True, "control": False}

    r = await _say(hass, sent, "/status")
    assert r["chat_id"] == 123 and r["config_entry_id"] == "bot1" and r["keyboard"]
    assert "☀️ Solar" in r["message"] and "🏠 House" in r["message"] and "No alarms" in r["message"]
    assert "/pool" in (await _say(hass, sent, "/help"))["message"]
    assert "/frogs" in (await _say(hass, sent, "/frogs"))["message"]

    # control is off until an admin allows it
    calls = len(on)
    r = await _say(hass, sent, "/pool on")
    assert "switched off" in r["message"] and len(on) == calls
    a.save_telegram({"control": True}, admin=True)
    r = await _say(hass, sent, "/pool on")
    water = hass.data[DOMAIN]["water"]
    assert water.settings["pool_mode"] == "on" and "Pool pump: on" in r["message"]
    assert on[-1].data["entity_id"] == "switch.swembad"
    assert "Send /pool on" in (await _say(hass, sent, "/pool sideways"))["message"]
    assert "No irrigation" in (await _say(hass, sent, "/water lawn 5"))["message"]

    # nobody but an admin may allow control
    import pytest
    with pytest.raises(ValueError):
        a.save_telegram({"control": True}, admin=False)
    # switched off entirely: the bot stays quiet
    a.save_telegram({"status": False, "control": False}, admin=True)
    n = len(sent)
    hass.bus.async_fire("telegram_command", {"command": "/status", "args": [], "chat_id": 123})
    await hass.async_block_till_done()
    assert len(sent) == n


async def test_alarms_reach_telegram_chat(enable_custom_integrations, hass: HomeAssistant):
    await _water_entry(hass)
    hass.states.async_set("notify.telegram_bot_123_wynand", "unknown", {"friendly_name": "Telegram Wynand"})
    a = hass.data[DOMAIN]["alarms"]
    assert "notify.telegram_bot_123_wynand" in a.notify_options()
    assert a.snapshot(full=True)["notify_names"]["notify.telegram_bot_123_wynand"] == "Telegram Wynand"
    sends = async_mock_service(hass, "notify", "send_message")
    await a.async_save(a.rules, ["notify.telegram_bot_123_wynand"])
    await a.async_test()
    await hass.async_block_till_done()
    assert sends[-1].data["entity_id"] == "notify.telegram_bot_123_wynand" and "test alarm" in sends[-1].data["title"]


async def test_geyser_commands(enable_custom_integrations, hass: HomeAssistant):
    await _water_entry(hass)

    class FakeGeyser:
        def __init__(self, name):
            self.name, self.mode = name, "auto"

        def snapshot(self):
            return {"name": self.name, "mode": self.mode, "live": {"temp": 52.0}, "decision": {"status": "Idle", "reason": "Warm enough"}}

        async def async_set_mode(self, mode, minutes=None):
            self.mode = mode

    main, flat = FakeGeyser("Main geyser"), FakeGeyser("Flat geyser")
    hass.data["hamlet_geyser"] = {"a": main, "b": flat}
    t = hass.data[DOMAIN]["telegram"]
    assert "Main geyser" in await t.geyser([]) and "Flat geyser" in await t.geyser([])
    out = await t.geyser(["boost", "flat"])
    assert flat.mode == "boost" and main.mode == "auto" and "Flat geyser: mode boost" in out
    await t.geyser(["off"])                      # no name: all of them
    assert main.mode == flat.mode == "off"
    assert "🔥 Main geyser: 52°C" in t.status()
