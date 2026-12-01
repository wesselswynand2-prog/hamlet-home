"""Alarms the inverter, battery and chargers report themselves (e.g. Victron "Low battery alarm", "Overload alarm",
"High temperature alarm", or an "Error code" on a solar charger).

They are found automatically: every alarm / warning / fault / error sensor from the same integration (GX, Solarman, …)
as the power-flow sensors. The installer may add more by hand. `status()` turns a state into ok / warning / alarm.
"""
from __future__ import annotations

import re
import time
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

NAME = re.compile(r"alarm|warning|fault|error", re.I)
# settings and helpers with "alarm" in the name that are not alarms themselves; grid lost has its own alarm (Grid power off)
SKIP = re.compile(r"\braw\b|\bstate\b(?! of)|\bstatus\b|\btype\b|\bmode\b|dynamic ess|\bess\b|grid|mains|relay|threshold|limit|level|delay|setting|enable|mute|count|history|clear|reset|test|ignore|config", re.I)
OK = {"ok", "0", "0.0", "no", "none", "no alarm", "no error", "no warning", "no fault", "normal", "off", "false", "inactive",
      "clear", "cleared", "fine", "good", "-", ""}
WARN = {"1", "1.0", "warning", "warn", "pre-alarm", "pre alarm"}
# a text state only counts as an alarm when it says something is wrong ("Overload", "Battery voltage too high")
BAD = re.compile(r"alarm|fault|error|fail|over|high|low|trip|shut ?down|short|lost|too |protect|disconnect", re.I)
BATTERY = re.compile(r"batter|bms|lynx|shunt|bmv|pylon|freedom", re.I)
CHARGER = re.compile(r"mppt|solar ?charger|pv ?charger|charge ?controller", re.I)
SKIP_STATES = ("unavailable", "unknown")
RESCAN = 300  # s


def status(state: str | None, domain: str = "sensor") -> str | None:
    """None = fine (or can't tell), "warning" or "alarm"."""
    if state is None:
        return None
    s = re.sub(r"[\s_\-]+", " ", str(state)).strip().lower()     # "no_alarm" = "no alarm"
    if s in SKIP_STATES:
        return None
    if domain == "binary_sensor":
        return "alarm" if s == "on" else None
    if s in OK or s.startswith(("no ", "not ", "ok")):
        return None
    if s in WARN or "warning" in s:
        return "warning"
    try:
        n = float(s)
    except ValueError:
        return "alarm" if BAD.search(s) else None
    return None if n == 0 else "warning" if n == 1 else "alarm"


def kind(text: str) -> str:
    """Which box on the power flow the alarm belongs to."""
    if BATTERY.search(text):
        return "battery"
    if CHARGER.search(text):
        return "charger"
    return "inverter"


def _is_alarm_entity(entity_id: str, name: str, unit: Any, domain: str) -> bool:
    if domain not in ("sensor", "binary_sensor"):
        return False
    text = re.sub(r"[_.\-]+", " ", f"{entity_id} {name}")
    if not NAME.search(text) or SKIP.search(text):
        return False
    return not unit        # an alarm has no unit; "Low battery alarm voltage 46 V" is a setting


class DeviceAlarms:
    """Keeps the list of alarm sensors and reads them."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._ents: list[dict] = []
        self._key: tuple = ()
        self._t = 0.0
        self._since: dict[str, str] = {}   # entity -> when it came on (stays the same when a warning turns into an alarm)

    def entities(self, source_entities: list[str], extra: list[str] | None = None) -> list[dict]:
        key = (tuple(sorted(source_entities)), tuple(extra or ()))
        if key != self._key or time.monotonic() - self._t > RESCAN:
            self._ents = self._scan(source_entities, extra or [])
            self._key, self._t = key, time.monotonic()
        return self._ents

    def _scan(self, source_entities: list[str], extra: list[str]) -> list[dict]:
        ent_reg, dev_reg = er.async_get(self.hass), dr.async_get(self.hass)
        entries = {e.config_entry_id for eid in source_entities if (e := ent_reg.async_get(eid)) and e.config_entry_id}
        found: dict[str, dict] = {}

        def add(entry: er.RegistryEntry | None, entity_id: str, forced: bool) -> None:
            st = self.hass.states.get(entity_id)
            domain = entity_id.split(".")[0]
            name = (st.attributes.get("friendly_name") if st else None) or (entry and (entry.name or entry.original_name)) or entity_id.split(".")[-1].replace("_", " ")
            unit = st.attributes.get("unit_of_measurement") if st else (entry.unit_of_measurement if entry else None)
            if not forced and not _is_alarm_entity(entity_id, name, unit, domain):
                return
            dev = dev_reg.async_get(entry.device_id) if entry and entry.device_id else None
            dname = (dev.name_by_user or dev.name) if dev else ""
            short = name[len(dname):].strip(" -–:") if dname and name.lower().startswith(dname.lower()) else name
            if not forced and (not short or SKIP.search(re.sub(r"[_\-]+", " ", short))):
                return
            found[entity_id] = {"entity_id": entity_id, "name": short or name, "device": dname or "",
                                "kind": kind(f"{dname} {entity_id} {name}"), "domain": domain}

        for ce in entries:
            for entry in er.async_entries_for_config_entry(ent_reg, ce):
                if entry.disabled_by is None:
                    add(entry, entry.entity_id, False)
        for eid in extra:
            if "." in eid:
                add(ent_reg.async_get(eid), eid, True)
        return sorted(found.values(), key=lambda a: (a["kind"], a["device"], a["name"]))

    def read(self, source_entities: list[str], extra: list[str] | None = None) -> dict:
        """{"watched": n, "active": [{entity_id, name, device, kind, level, state}]}"""
        ents = self.entities(source_entities, extra)
        active = []
        for a in ents:
            eid = a["entity_id"]
            st = self.hass.states.get(eid)
            lvl = status(st.state if st else None, a["domain"])
            if lvl:
                since = self._since.setdefault(eid, st.last_changed.isoformat())
                active.append({**{k: a[k] for k in ("entity_id", "name", "device", "kind")}, "level": lvl, "state": st.state, "since": since})
            else:
                self._since.pop(eid, None)
        return {"watched": len(ents), "active": active, "ids": [a["entity_id"] for a in ents]}


def describe(active: list[dict]) -> str:
    parts = []
    for a in active:
        where = a["device"] or a["kind"].title()
        state = a["state"] if a["state"].lower() not in ("on", "1", "2", "alarm", "warning") else a["level"]
        parts.append(f"{where}: {a['name']} – {state}")
    return " · ".join(parts)
