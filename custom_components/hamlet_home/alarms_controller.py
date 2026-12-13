"""Runs the client's alarms: checks every 15 s, pops up in the app, posts a Home Assistant notification
and (optionally) pushes to phones through notify services. Acknowledging silences the pop-up until it clears."""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any, Callable

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import alarms as al
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)
TICK = timedelta(seconds=15)
DEFAULT_TYPES = ("device_alarm", "battery_current", "battery_power", "load_high", "soc_low", "grid_down", "geyser_cold", "pump_trip", "inverter_fault")
# alarms added in a later version: put in once for existing installs, switched on (the client can switch them off)
ADDED_ON = ("device_alarm",)
DEV_LOG_MAX = 1000            # inverter / battery alarm log: at most this many, and at most DEV_LOG_DAYS old
DEV_LOG_DAYS = 365


class AlarmsController:
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, notify: Callable[[], None]) -> None:
        self.hass, self.entry, self._notify = hass, entry, notify
        self.store: Store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}.alarms")
        self.rules: list[dict] = []
        self.targets: list[str] = []          # notify services, e.g. "mobile_app_wynand"
        self.history: list[dict] = []
        self.dev_log: list[dict] = []
        self.telegram: dict = {"status": True, "control": False}   # answer /status etc.; allow /pool on, /water … from Telegram          # every inverter / battery alarm on its own: start, end, worst level
        self.state: dict[str, dict] = {}      # rule id -> {since, active, acked, text, at}
        self._unsub: CALLBACK_TYPE | None = None

    # ------------------------------------------------------------ lifecycle
    async def async_start(self) -> None:
        data = await self.store.async_load() or {}
        if "rules" in data:
            self.rules = [r for r in data["rules"] if r.get("type") in al.PRESETS]
        else:   # first time: the usual alarms, switched off – the client switches on what they want
            self.rules = []
            for t in DEFAULT_TYPES:
                r = al.new_rule(t)
                r["enabled"] = t in ADDED_ON
                self.rules.append(r)
        added = set(data.get("added", []))
        for t in ADDED_ON:
            if t not in added and not any(r["type"] == t for r in self.rules):
                self.rules.insert(0, al.new_rule(t))
        if set(ADDED_ON) - added:
            self._added = sorted(set(ADDED_ON) | added)
            self.store.async_delay_save(self._data, 2)
        self._added = sorted(set(ADDED_ON) | added)
        self.targets = list(data.get("targets", []))
        self.history = list(data.get("history", []))[-50:]
        from .device_alarms import status as _st  # noqa: PLC0415
        # drop lines older versions logged for states that mean "fine" (e.g. Victron's "no_alarm")
        self.dev_log = [e for e in data.get("dev_log", []) if _st(e.get("state"))][-DEV_LOG_MAX:]
        self._log_checked = False
        self.telegram = {**self.telegram, **(data.get("telegram") or {})}
        self._unsub = async_track_time_interval(self.hass, self._tick, TICK)

    async def async_stop(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None
        await self.store.async_save(self._data())

    def _data(self) -> dict:
        return {"rules": self.rules, "targets": self.targets, "history": self.history[-50:], "dev_log": self.dev_log[-DEV_LOG_MAX:], "telegram": self.telegram, "added": getattr(self, "_added", list(ADDED_ON))}

    def _save(self) -> None:
        self.store.async_delay_save(self._data, 2)

    # ------------------------------------------------------------- reading
    def _num_state(self, eid: str | None) -> float | None:
        st = self.hass.states.get(eid) if eid else None
        if st is None:
            return None
        try:
            return float(st.state)
        except ValueError:
            return None

    def context(self) -> dict:
        d = self.hass.data.get(DOMAIN, {})
        ctl, water = d.get("controller"), d.get("water")
        live = getattr(ctl, "live", {}) or {}
        conf = getattr(ctl, "conf", {}) or {}
        geys = []
        if ctl is not None:
            for g in ctl.geyser_info():
                geys.append({"entry_id": g["entry_id"], "name": g["name"], "temp": self._num_state(g.get("temp"))})
        inv = self.hass.states.get(conf.get("inverter_state")) if conf.get("inverter_state") else None
        ids = {r.get("entity") for r in self.rules if r["type"] == "sensor" and r.get("entity")}
        states = {}
        for eid in ids:
            st = self.hass.states.get(eid)
            if st is not None:
                states[eid] = (st.state, st.attributes.get("unit_of_measurement") or "")
        now = dt_util.now()
        has_pump = water is not None and any(water.conf.get(k) for k in ("pump_switch", "pump_power", "pump_hz", "water_pressure")) if hasattr(water, "conf") else False
        return {
            "battery_current": self._num_state(conf.get("battery_current")),
            "battery": live.get("battery"), "load": live.get("load"), "soc": live.get("soc"),
            "grid_available": live.get("grid_available"),
            "geysers": geys,
            "pump_tripped": bool(water.guard.tripped) if has_pump and hasattr(water, "guard") else None,
            "inverter_state": inv.state if inv is not None and inv.state not in ("unavailable", "unknown") else None,
            "tank": (water.live.get("tank") if hasattr(water, "live") else None),
            "borehole_long": (water.live.get("borehole_long") if hasattr(water, "live") and (water.settings.get("borehole_entity") or water.settings.get("borehole_switch")) and water.settings.get("tank_size_l") else None),
            "borehole_min": (water.live.get("borehole_min") if hasattr(water, "live") else None),
            "device_alarms": self._device_alarms(ctl),
            "minutes_now": now.hour * 60 + now.minute,
            "states": states,
        }

    @staticmethod
    def _device_alarms(ctl) -> dict | None:
        if ctl is None or not hasattr(ctl, "device_alarms"):
            return None
        return ctl.device_alarms()

    def available(self, ctx: dict) -> dict[str, bool]:
        return {
            "battery_current": ctx["battery_current"] is not None, "battery_power": ctx["battery"] is not None,
            "load_high": ctx["load"] is not None, "soc_low": ctx["soc"] is not None,
            "grid_down": ctx["grid_available"] is not None, "geyser_cold": any(g["temp"] is not None for g in ctx["geysers"]),
            "pump_trip": ctx["pump_tripped"] is not None, "inverter_fault": ctx["inverter_state"] is not None, "sensor": True,
            "tank_low": ctx["tank"] is not None,
            "device_alarm": bool((ctx.get("device_alarms") or {}).get("watched")), "borehole_long": ctx["borehole_long"] is not None,
        }

    # ------------------------------------------------------------ checking
    async def _tick(self, _now=None) -> None:
        await self.async_evaluate()

    async def async_evaluate(self) -> None:
        ctx = self.context()
        now = dt_util.now()
        changed = self._log_devices(ctx.get("device_alarms"), now)
        for r in self.rules:
            st = self.state.setdefault(r["id"], {"since": None, "active": False, "acked": False, "text": "", "at": None})
            if not r["enabled"]:
                if st["active"]:
                    await self._clear(r, st, now)
                    changed = True
                st["since"] = None
                continue
            try:
                hit, text = al.check(r, ctx)
            except Exception as err:  # noqa: BLE001 - one bad rule must never stop the others
                _LOGGER.debug("alarm %s: %s", r["name"], err)
                hit, text = None, ""
            if hit:
                st["since"] = st["since"] or now
                grew = r["type"] == "device_alarm" and st["active"] and self._new_parts(st.get("text", ""), text)
                st["text"] = text
                st["level"] = al.level(r, ctx)
                if grew:   # another alarm came on while this one was showing: pop up again
                    st.update(acked=False, at=now)
                    await self._fire(r, st)
                    changed = True
                elif not st["active"] and (now - st["since"]).total_seconds() >= r["minutes"] * 60:
                    st.update(active=True, acked=False, at=now)
                    await self._fire(r, st)
                    changed = True
            else:
                st["since"] = None
                if st["active"] and hit is False:
                    await self._clear(r, st, now)
                    changed = True
        if changed:
            self._save()
            self._notify()

    def _log_devices(self, da: dict | None, now) -> bool:
        """Keep a line per inverter / battery alarm: when it came on, when it cleared, the worst it got."""
        if da is None:
            return False
        active = {a["entity_id"]: a for a in da.get("active", [])}
        if not self._log_checked and da.get("watched"):
            # once after a start: forget lines of sensors that are not watched any more (they were never alarms)
            self._log_checked = True
            ids = set(da.get("ids", []))
            before = len(self.dev_log)
            self.dev_log = [e for e in self.dev_log if e["entity_id"] in ids]
            if len(self.dev_log) != before:
                self.store.async_delay_save(self._data, 2)
        open_ = {e["entity_id"]: e for e in self.dev_log if not e.get("end")}
        changed = False
        for eid, e in open_.items():
            a = active.get(eid)
            if a is None:
                e["end"] = now.isoformat()
                changed = True
            elif a["level"] == "alarm" and e["level"] != "alarm":
                e.update(level="alarm", state=a["state"])
                changed = True
        for eid, a in active.items():
            if eid not in open_:
                self.dev_log.append({"entity_id": eid, "device": a["device"], "name": a["name"], "kind": a["kind"],
                                     "level": a["level"], "state": a["state"], "start": now.isoformat(), "end": None})
                changed = True
        if changed:
            cut = (now - timedelta(days=DEV_LOG_DAYS)).isoformat()
            self.dev_log = [e for e in self.dev_log if not e.get("end") or e["start"] >= cut][-DEV_LOG_MAX:]
        return changed

    def clear_log(self) -> None:
        self.dev_log = [e for e in self.dev_log if not e.get("end")]
        self.store.async_delay_save(self._data, 2)

    @staticmethod
    def _new_parts(old: str, new: str) -> bool:
        return bool(set(new.split(" · ")) - set(old.split(" · ")))

    async def _fire(self, r: dict, st: dict) -> None:
        level = st.get("level") or al.PRESETS[r["type"]]["level"]
        title = f"⚠️ {r['name']}" if level == "critical" else r["name"]
        msg = st["text"] or r["name"]
        prev = next((h for h in reversed(self.history) if h["id"] == r["id"] and not h.get("cleared")), None)
        if prev:   # it popped up again while still on (another inverter / battery alarm came on): one line, updated
            prev.update(text=msg, level=level)
        else:
            self.history.append({"id": r["id"], "name": r["name"], "text": msg, "level": level, "at": st["at"].isoformat(), "cleared": None})
            self.history = self.history[-50:]
        persistent_notification.async_create(self.hass, msg, title=f"Hamlet Home: {title}", notification_id=f"hamlet_alarm_{r['id']}")
        await self._push(title, msg, level)

    async def _clear(self, r: dict, st: dict, now) -> None:
        st.update(active=False, acked=False)
        for h in reversed(self.history):
            if h["id"] == r["id"] and not h.get("cleared"):
                h["cleared"] = now.isoformat()
                break
        persistent_notification.async_dismiss(self.hass, f"hamlet_alarm_{r['id']}")

    async def _push(self, title: str, msg: str, level: str) -> None:
        for svc in self.targets:
            data: dict[str, Any] = {"title": title, "message": msg}
            if level == "critical":   # louder on phones (iOS critical / Android high priority)
                data["data"] = {"push": {"sound": {"name": "default", "critical": 1, "volume": 1.0}}, "ttl": 0, "priority": "high"}
            try:
                if svc.startswith("notify."):   # a notify entity, e.g. a Telegram chat
                    await self.hass.services.async_call("notify", "send_message", {"entity_id": svc, "title": title, "message": msg}, blocking=False)
                    continue
                await self.hass.services.async_call("notify", svc, data, blocking=False)
            except Exception as err:  # noqa: BLE001
                _LOGGER.warning("Hamlet Home alarm: could not notify %s: %s", svc, err)

    # ------------------------------------------------------------- changes
    async def async_save(self, rules: list, targets: list | None) -> None:
        self.rules = al.validate_rules(rules)
        if targets is not None:
            ok = set(self.notify_options())
            self.targets = [t for t in targets if t in ok]
        keep = {r["id"] for r in self.rules}
        for rid in [k for k in self.state if k not in keep]:
            persistent_notification.async_dismiss(self.hass, f"hamlet_alarm_{rid}")
            self.state.pop(rid)
        self._save()
        await self.async_evaluate()
        self._notify()

    def acknowledge(self, rid: str | None) -> None:
        for k, st in self.state.items():
            if st["active"] and (rid is None or k == rid):
                st["acked"] = True
        self._notify()

    async def async_test(self) -> None:
        await self._push("Hamlet Home test alarm", "This is how alarms will reach this phone.", "warning")

    def notify_options(self) -> list[str]:
        """Phones (notify services) and notify entities such as Telegram chats."""
        svcs = self.hass.services.async_services().get("notify", {})
        ents = [st.entity_id for st in self.hass.states.async_all("notify")]
        return sorted(s for s in svcs if s not in ("persistent_notification", "send_message", "notify")) + sorted(ents)

    def notify_names(self) -> dict[str, str]:
        return {st.entity_id: st.attributes.get("friendly_name") or st.entity_id for st in self.hass.states.async_all("notify")}

    def save_telegram(self, new: dict, admin: bool) -> None:
        for k in ("status", "control"):
            if k in new:
                if k == "control" and not admin:
                    raise ValueError("Only an admin can allow control from Telegram")
                self.telegram[k] = bool(new[k])
        self.store.async_delay_save(self._data, 1)

    # ------------------------------------------------------------ snapshot
    def snapshot(self, full: bool = False) -> dict:
        active = []
        for r in self.rules:
            st = self.state.get(r["id"])
            if st and st["active"]:
                active.append({"id": r["id"], "name": r["name"], "text": st["text"], "level": st.get("level") or al.PRESETS[r["type"]]["level"],
                               "since": st["at"].isoformat() if st["at"] else None, "acked": st["acked"]})
        out: dict[str, Any] = {"active": active}
        if full:
            ctx = self.context()
            out.update(rules=self.rules, targets=self.targets, history=list(reversed(self.history))[:20],
                       dev_log=list(reversed(self.dev_log)), dev_watched=(ctx.get("device_alarms") or {}).get("watched", 0),
                       presets={k: {kk: vv for kk, vv in v.items()} for k, v in al.PRESETS.items()},
                       available=self.available(ctx), notify_options=self.notify_options(), notify_names=self.notify_names(),
                       telegram={**self.telegram, "bot": "telegram_bot" in self.hass.config.components},
                       geysers=[{"entry_id": g["entry_id"], "name": g["name"]} for g in ctx["geysers"]])
        return out
