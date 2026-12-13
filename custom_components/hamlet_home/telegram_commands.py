"""Telegram: ask Hamlet Home for the status and give it commands.

Home Assistant's own Telegram bot integration does the talking to Telegram (and only lets through chats that were
allowed there). Hamlet Home listens for its `telegram_command` / `telegram_text` events and answers in the same chat.
Alarms reach Telegram through the bot's notify entities, ticked under the bell like a phone.

Two switches under the bell: answer status questions, and allow control (pool, geyser, watering).
"""
from __future__ import annotations

import logging
import re
from typing import Any

from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

KEYBOARD = ["/status, /alarms", "/pool, /geyser", "/water, /stop"]
HELP = (
    "Hamlet Home – what you can send:\n"
    "/status – solar, battery, grid, geyser, pool, tank\n"
    "/alarms – alarms that are on, and the last inverter / battery alarms\n"
    "/ok – mark the alarms as seen\n"
    "/pool – pool pump; /pool on · off · auto · solar\n"
    "/geyser – geysers; /geyser boost · on · off · auto (add the name if there are more)\n"
    "/water – valves; /water lawn 10 = water the lawn valve for 10 min\n"
    "/stop – stop all watering"
)
CONTROL = {"pool", "geyser", "water", "stop"}


def _kw(w: float | None) -> str:
    if w is None:
        return "–"
    return f"{w / 1000:.1f} kW" if abs(w) >= 1000 else f"{w:.0f} W"


def _dur(h: float) -> str:
    m = round(h * 60)
    if m < 60:
        return f"{max(m, 1)} min"
    if h >= 48:
        return f"{h / 24:.1f} days"
    return f"{m // 60} h" + (f" {m % 60} min" if m % 60 else "")


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(s).lower()).strip()


def parse(event_type: str, data: dict) -> tuple[str, list[str]] | None:
    """('status', []) from a /status@MyBot command or a plain 'status' text."""
    if event_type == "telegram_command":
        cmd = str(data.get("command") or "")
        args = [str(a) for a in (data.get("args") or [])]
    else:
        parts = str(data.get("text") or "").split()
        if not parts:
            return None
        cmd, args = parts[0], parts[1:]
    cmd = cmd.lstrip("/").split("@")[0].lower()
    if cmd in ("start", "help", "?"):
        cmd = "help"
    if cmd in ("ack", "seen"):
        cmd = "ok"
    known = {"help", "status", "alarms", "ok", "pool", "geyser", "geysers", "water", "stop", "battery"}
    if cmd not in known:
        return None if event_type == "telegram_text" else ("unknown", [cmd])
    return ("geyser" if cmd == "geysers" else "status" if cmd == "battery" else cmd), args


class TelegramCommands:
    def __init__(self, hass: HomeAssistant, alarms) -> None:
        self.hass, self.alarms = hass, alarms
        self._unsub: list[CALLBACK_TYPE] = []

    def start(self) -> None:
        for ev in ("telegram_command", "telegram_text"):
            self._unsub.append(self.hass.bus.async_listen(ev, self._on_event))

    def stop(self) -> None:
        for u in self._unsub:
            u()
        self._unsub = []

    # ------------------------------------------------------------- incoming
    async def _on_event(self, event: Event) -> None:
        tg = self.alarms.telegram
        if not tg.get("status") and not tg.get("control"):
            return
        parsed = parse(event.event_type, event.data)
        if parsed is None:
            return
        cmd, args = parsed
        try:
            if cmd in CONTROL and args and not tg.get("control") or cmd == "stop" and not tg.get("control"):
                text = "Control from Telegram is switched off. Switch it on in Hamlet Home → bell → Telegram."
            elif cmd not in CONTROL and not tg.get("status"):
                return
            else:
                text = await self.answer(cmd, args)
        except ValueError as err:
            text = f"⚠️ {err}"
        except Exception:  # noqa: BLE001 - never let one message break the bot
            _LOGGER.exception("Hamlet Home Telegram: %s failed", cmd)
            text = "⚠️ Something went wrong – see the Home Assistant log."
        await self.reply(event.data, text)

    async def reply(self, data: dict, text: str) -> None:
        msg: dict[str, Any] = {"message": text, "chat_id": data.get("chat_id"), "keyboard": KEYBOARD, "parse_mode": "plain_text"}
        bot = data.get("bot") or {}
        if bot.get("config_entry_id"):
            msg["config_entry_id"] = bot["config_entry_id"]
        for drop in ((), ("keyboard",), ("keyboard", "parse_mode")):
            try:
                await self.hass.services.async_call("telegram_bot", "send_message", {k: v for k, v in msg.items() if k not in drop}, blocking=True)
                return
            except Exception as err:  # noqa: BLE001 - older bots know fewer options: try with fewer
                last = err
        _LOGGER.warning("Hamlet Home Telegram: could not answer: %s", last)

    # -------------------------------------------------------------- answers
    async def answer(self, cmd: str, args: list[str]) -> str:
        if cmd == "help":
            return HELP
        if cmd == "unknown":
            return f"I don't know /{args[0]}.\n\n{HELP}"
        if cmd == "status":
            return self.status()
        if cmd == "alarms":
            return self.alarm_text()
        if cmd == "ok":
            self.alarms.acknowledge(None)
            return "👍 Alarms marked as seen."
        if cmd == "pool":
            return await self.pool(args)
        if cmd == "geyser":
            return await self.geyser(args)
        if cmd == "water":
            return await self.water(args)
        if cmd == "stop":
            irr = self._data.get("irrigation")
            if irr is None:
                raise ValueError("No irrigation set up")
            await irr.async_action("stop", {})
            if irr.hose_info():
                await irr.async_action("hose_stop", {})
            return "⏹ All watering stopped."
        raise ValueError("Unknown command")

    @property
    def _data(self) -> dict:
        return self.hass.data.get(DOMAIN, {})

    def _geysers(self) -> list:
        return [c for c in self.hass.data.get("hamlet_geyser", {}).values() if hasattr(c, "async_set_mode") and hasattr(c, "snapshot")]

    def status(self) -> str:
        lines = []
        ctl = self._data.get("controller")
        if ctl is not None:
            snap = ctl.snapshot()
            lv, f, b = snap.get("live") or {}, snap.get("features") or {}, snap.get("battery") or {}
            lines.append(f"☀️ Solar {_kw(lv.get('solar'))} · 🏠 House {_kw(lv.get('load'))}")
            if f.get("battery") or lv.get("soc") is not None:
                bw, soc = lv.get("battery"), lv.get("soc")
                st = b.get("state")
                part = f"🔋 Battery {soc:.0f}%" if soc is not None else "🔋 Battery"
                if st == "full":
                    part += " · full"
                elif st == "charging" and bw is not None:
                    part += f" · charging {_kw(bw)}" + (f" · full in {_dur(b['full_h'])}" if b.get("full_h") is not None else "")
                elif bw is not None and bw < -50:
                    part += f" · giving {_kw(-bw)}" + (f" · {_dur(b['backup_h'])} left" if b.get("backup_h") is not None else "")
                lines.append(part)
            if f.get("grid"):
                if lv.get("grid_available") is False:
                    lines.append("⚡ Grid DOWN")
                else:
                    g = lv.get("grid")
                    lines.append("⚡ Grid on" + (f" · using {_kw(g)}" if g and g > 50 else f" · sending back {_kw(-g)}" if g and g < -50 else ""))
        for g in self._geysers():
            s = g.snapshot()
            t = (s.get("live") or {}).get("temp")
            d = s.get("decision") or {}
            lines.append(f"🔥 {s.get('name') or 'Geyser'}: " + (f"{t:.0f}°C · " if isinstance(t, (int, float)) else "")
                         + f"{d.get('status') or ''} ({s.get('mode')})".strip())
        water = self._data.get("water")
        if water is not None and water.conf.get("pool_switch"):
            on = water.live.get("pool_switch")
            lines.append(f"🏊 Pool pump {'on' if on else 'off'} · {water.settings.get('pool_mode')} – {water.pool_reason}")
        tank = water.tank_info() if water is not None and hasattr(water, "tank_info") else None
        if tank and tank.get("level_l") is not None and tank.get("size_l"):
            lines.append(f"💧 Tank {100 * tank['level_l'] / tank['size_l']:.0f}% · {tank['level_l']:.0f} L")
        irr = self._data.get("irrigation")
        if irr is not None and irr.run is not None:
            z = irr._zone(irr.run["current"]) or {}
            lines.append(f"🌱 Watering {z.get('name', '')}")
        act = self.alarms.snapshot()["active"]
        lines.append(f"⚠️ {len(act)} alarm{'s' if len(act) != 1 else ''} on – send /alarms" if act else "✅ No alarms")
        return "\n".join(lines) or "Nothing set up yet."

    def alarm_text(self) -> str:
        act = self.alarms.snapshot()["active"]
        out = []
        if act:
            out.append("⚠️ Alarms on:")
            for a in act:
                out.append(f"• {a['name']}: {a['text']}" + (" (seen)" if a.get("acked") else ""))
            out.append("Send /ok to mark them as seen.")
        else:
            out.append("✅ No alarms on.")
        log = [e for e in reversed(self.alarms.dev_log)][:5]
        if log:
            from homeassistant.util import dt as dt_util  # noqa: PLC0415
            out.append("\nLast inverter / battery alarms:")
            for e in log:
                start = dt_util.as_local(dt_util.parse_datetime(e["start"])).strftime("%a %d %b %H:%M")
                end = dt_util.as_local(dt_util.parse_datetime(e["end"])).strftime("%H:%M") if e.get("end") else "still on"
                out.append(f"• {start}–{end} {e['device'] or e['kind']}: {e['name']} ({e['level']})")
        return "\n".join(out)

    async def pool(self, args: list[str]) -> str:
        water = self._data.get("water")
        if water is None or not water.conf.get("pool_switch"):
            raise ValueError("No pool pump set up")
        if args:
            mode = args[0].lower()
            if mode not in ("on", "off", "auto", "solar"):
                raise ValueError("Send /pool on, /pool off, /pool auto or /pool solar")
            await water.async_action("pool_mode", mode)
        on = water.live.get("pool_switch")
        return f"🏊 Pool pump: {water.settings.get('pool_mode')} · {'running' if on else 'off'}\n{water.pool_reason}"

    async def geyser(self, args: list[str]) -> str:
        gs = self._geysers()
        if not gs:
            raise ValueError("No geyser set up")
        modes = {"boost", "on", "off", "auto"}
        mode = next((a.lower() for a in args if a.lower() in modes), None)
        name = _norm(" ".join(a for a in args if a.lower() not in modes))
        pick = [g for g in gs if not name or name in _norm(g.snapshot().get("name") or "")]
        if mode:
            if not pick:
                raise ValueError(f"No geyser called {name}")
            if len(pick) > 1 and name:
                raise ValueError("More than one geyser matches – give more of the name")
            for g in pick:
                await g.async_set_mode(mode)
        lines = []
        for g in pick or gs:
            s = g.snapshot()
            t = (s.get("live") or {}).get("temp")
            d = s.get("decision") or {}
            lines.append(f"🔥 {s.get('name') or 'Geyser'}: mode {s.get('mode')}" + (f" · {t:.0f}°C" if isinstance(t, (int, float)) else "")
                         + (f"\n   {d.get('reason')}" if d.get("reason") else ""))
        return "\n".join(lines)

    async def water(self, args: list[str]) -> str:
        irr = self._data.get("irrigation")
        if irr is None or not irr.zones:
            raise ValueError("No irrigation valves set up")
        if not args:
            names = "\n".join(f"• {z['name']}" for z in irr.zones)
            now = ""
            if irr.run is not None:
                now = f"\nNow watering: {(irr._zone(irr.run['current']) or {}).get('name', '')}\n"
            return f"🌱 Valves:{now}\n{names}\n\nSend /water <name> <minutes>, e.g. /water {irr.zones[0]['name'].split()[0].lower()} 10"
        minutes = None
        if re.fullmatch(r"\d+(\.\d+)?", args[-1]):
            minutes = float(args[-1])
            args = args[:-1]
        name = _norm(" ".join(args))
        zones = [z for z in irr.zones if _norm(z["name"]) == name] or [z for z in irr.zones if name and name in _norm(z["name"])]
        if not zones:
            raise ValueError(f"No valve called {' '.join(args)} – send /water to see them")
        if len(zones) > 1:
            raise ValueError("More than one valve matches: " + ", ".join(z["name"] for z in zones))
        z = zones[0]
        from .irrigation import is_hose  # noqa: PLC0415
        if is_hose(z):
            await irr.async_action("hose_start", {"zone": z["id"], "minutes": minutes or 15})
        else:
            await irr.async_action("run_zone", {"zone": z["id"], "minutes": minutes})
        return f"💧 Watering {z['name']} for {minutes or z.get('minutes') or 5:g} min. Send /stop to stop."
