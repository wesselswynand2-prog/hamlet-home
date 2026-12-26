// Hamlet Home – Weather tab: now, daily / hourly forecast, solar forecast vs actual.
import { WIND_CSS, anemoSvg, windState, applyWind, windWord, TO_KMH } from "./hamlet-home-sky.js";
const DOMAIN = "hamlet_home";
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const num = (v) => (v === null || v === undefined || v === "" || Number.isNaN(Number(v)) ? null : Number(v));
const hhmm = (m) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(Math.round(m % 60)).padStart(2, "0")}`;

const COND = {
  "clear-night": ["mdi:weather-night", "Clear"], cloudy: ["mdi:weather-cloudy", "Cloudy"], exceptional: ["mdi:alert-circle-outline", "Warning"],
  fog: ["mdi:weather-fog", "Fog"], hail: ["mdi:weather-hail", "Hail"], lightning: ["mdi:weather-lightning", "Thunder"],
  "lightning-rainy": ["mdi:weather-lightning-rainy", "Thunderstorms"], partlycloudy: ["mdi:weather-partly-cloudy", "Partly cloudy"],
  pouring: ["mdi:weather-pouring", "Heavy rain"], rainy: ["mdi:weather-rainy", "Rain"], snowy: ["mdi:weather-snowy", "Snow"],
  "snowy-rainy": ["mdi:weather-snowy-rainy", "Sleet"], sunny: ["mdi:weather-sunny", "Sunny"], windy: ["mdi:weather-windy", "Windy"],
  "windy-variant": ["mdi:weather-windy-variant", "Windy"],
};
const condColor = (c) => (c === "sunny" ? "var(--c-solar)" : c === "partlycloudy" ? "var(--c-solar)" : ["rainy", "pouring", "lightning-rainy", "hail"].includes(c) ? "var(--c-rain)" : "var(--muted)");
const DIRS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"];
const compass = (b) => (num(b) === null ? (typeof b === "string" ? b : "") : DIRS[Math.round(((Number(b) % 360) + 360) % 360 / 22.5) % 16]);

// unit conversion
const RAIN = { mm: 1, in: 25.4, cm: 10 };
const WIND = { "km/h": 1, "m/s": 3.6, mph: 1.609344, kn: 1.852, "ft/s": 1.09728 };
function rainConv(v, from, to) { if (num(v) === null) return null; if (to === "auto" || !RAIN[from] || !RAIN[to]) return Number(v); return (Number(v) * RAIN[from]) / RAIN[to]; }
function windConv(v, from, to) { if (num(v) === null) return null; if (to === "auto" || !WIND[from] || !WIND[to]) return Number(v); return (Number(v) * WIND[from]) / WIND[to]; }
const fmt = (v, d = 0) => (num(v) === null ? "–" : Number(v).toFixed(d));

// Beaufort scale (km/h): upper limit, name, what it feels like, colour
const BFT = [
  [1, "Calm", "Smoke rises straight up", "#9aa5b1"],
  [6, "Light air", "Smoke drifts; wind vanes barely move", "#7cc4e8"],
  [12, "Light breeze", "Felt on the face; leaves rustle", "#4fb3d9"],
  [20, "Gentle breeze", "Leaves and twigs move; light flags stand out", "#3fb68b"],
  [29, "Moderate breeze", "Raises dust and paper; small branches move", "#8cc63f"],
  [39, "Fresh breeze", "Small leafy trees sway", "#e3c13b"],
  [50, "Strong breeze", "Large branches move; umbrellas struggle", "#f39c32"],
  [62, "Near gale", "Whole trees move; walking against it is awkward", "#e8622c"],
  [1e9, "Gale or stronger", "Twigs snap; damage to trees and roofs starts", "#c8324a"],
];
const BFT_RANGE = ["< 1", "1–5", "6–11", "12–19", "20–28", "29–38", "39–49", "50–61", "62+"];
const bftOf = (kmh) => (kmh === null || kmh === undefined ? null : BFT.findIndex(([m]) => kmh < m));

// a little yard: tree, windsock, chimney smoke, streaks and the anemometer – all moved by CSS variables
function windScene() {
  const streak = (i) => `<line class="ws-streak" x1="0" y1="${30 + i * 17}" x2="${26 + (i % 3) * 10}" y2="${30 + i * 17}" style="--i:${i}"/>`;
  return `<svg class="wscene" id="wscene" viewBox="0 0 300 170" role="img" aria-label="Wind picture">
    <g id="wflip" class="ws-flip">
      <g class="ws-streaks">${[0, 1, 2, 3, 4, 5].map(streak).join("")}</g>
      <rect x="0" y="150" width="300" height="20" rx="4" class="ws-ground"/>
      <g class="ws-house"><rect x="214" y="112" width="58" height="38" class="ws-wall"/><path d="M208 114 L243 88 L278 114 Z" class="ws-roof"/>
        <rect x="258" y="90" width="9" height="18" class="ws-chim"/><rect x="236" y="128" width="12" height="22" class="ws-door"/>
        <g class="ws-smoke">${[0, 1, 2, 3].map((i) => `<circle cx="262" cy="86" r="${4 + i}" style="--i:${i}"/>`).join("")}</g></g>
      <g class="ws-tree"><rect x="113" y="104" width="8" height="46" rx="3" class="ws-trunk"/>
        <g class="ws-crown"><circle cx="117" cy="82" r="24"/><circle cx="100" cy="96" r="16"/><circle cx="134" cy="96" r="16"/><circle cx="117" cy="62" r="15"/></g></g>
      <g class="ws-sock"><line x1="178" y1="150" x2="178" y2="78" class="ws-pole"/>
        <g class="ws-sockbody"><path d="M178 78 L192 80 L192 92 L178 94 Z" fill="#e34948"/><path d="M192 80 L205 82 L205 90 L192 92 Z" fill="#f4f4f4"/>
          <path d="M205 82 L217 84 L217 88 L205 90 Z" fill="#e34948"/><path d="M217 84 L228 85.5 L228 86.5 L217 88 Z" fill="#f4f4f4"/></g></g>
      <g transform="translate(-8 0)">${anemoSvg(40, 150, 1.05, "wanemo")}</g>
    </g>
  </svg>`;
}

const STYLE = WIND_CSS + `
.windgrid { display: grid; grid-template-columns: 150px minmax(0, 1fr); gap: 16px; align-items: center; }
@media (max-width: 520px) { .windgrid { grid-template-columns: 110px minmax(0, 1fr); } }
.windgrid svg { width: 100%; height: auto; display: block; }
.wbig { font-size: 40px; font-weight: 300; font-variant-numeric: tabular-nums; line-height: 1; }
.wbig small { font-size: 16px; color: var(--muted); margin-left: 4px; }
.wrow { display: flex; flex-wrap: wrap; gap: 6px 16px; margin-top: 8px; font-size: 14px; }
.wrow b { font-weight: 600; }
.rose { width: 64px; height: 64px; }
/* wind card */
.wtop { display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr); gap: 18px; align-items: center; }
@media (max-width: 640px) { .wtop { grid-template-columns: 1fr; } }
.wscene { width: 100%; height: auto; display: block; max-height: 220px; }
.ws-flip { transform-box: view-box; transform-origin: 150px 85px; transition: transform .8s ease; }
.ws-ground { fill: color-mix(in srgb, #5aa64a 70%, var(--card)); }
.ws-wall { fill: color-mix(in srgb, #e9dcc6 85%, var(--card)); } .ws-roof { fill: #a0492f; } .ws-chim { fill: #8a3c27; } .ws-door { fill: #6b4a33; }
.ws-trunk { fill: #7a5536; } .ws-crown circle { fill: #3f9a4a; } .ws-crown circle:nth-child(2n) { fill: #4cab55; }
.ws-pole { stroke: #6b7280; stroke-width: 3; stroke-linecap: round; }
.ws-tree { transform-box: view-box; transform-origin: 117px 150px; animation: wsway var(--swd, 3s) ease-in-out infinite alternate; }
@keyframes wsway { from { transform: rotate(calc(var(--sw, 0deg) * .25)); } to { transform: rotate(var(--sw, 0deg)); } }
.ws-crown { transform-box: view-box; transform-origin: 117px 104px; animation: wleaf calc(var(--swd, 3s) * .45) ease-in-out infinite alternate; }
@keyframes wleaf { to { transform: skewX(calc(var(--sw, 0deg) * -.6)); } }
.ws-sockbody { transform-box: view-box; transform-origin: 178px 86px; transform: rotate(var(--droop, 80deg)); transition: transform 1.2s ease; }
.ws-sockbody path { transform-box: view-box; transform-origin: 178px 86px; animation: wflut var(--flut, 1s) ease-in-out infinite alternate; }
@keyframes wflut { to { transform: rotate(var(--flutA, 0deg)); } }
.ws-smoke circle { fill: color-mix(in srgb, #9ca3af 60%, var(--card)); opacity: 0; animation: wsmoke 4s ease-out infinite; animation-delay: calc(var(--i) * 1s); }
@keyframes wsmoke { 0% { opacity: .75; transform: translate(0, 0) scale(.6); } 100% { opacity: 0; transform: translate(var(--drift, 0px), var(--rise, -60px)) scale(1.8); } }
.ws-streak { stroke: color-mix(in srgb, var(--primary-text-color) 35%, transparent); stroke-width: 2; stroke-linecap: round; opacity: 0;
  animation: wstreak var(--std, 2s) linear infinite; animation-delay: calc(var(--i) * -.37s); }
@keyframes wstreak { 0% { transform: translateX(-40px); opacity: 0; } 15% { opacity: .9; } 85% { opacity: .9; } 100% { transform: translateX(300px); opacity: 0; } }
@media (prefers-reduced-motion: reduce) { .ws-tree, .ws-crown, .ws-sockbody path, .ws-streak { animation: none; } .ws-smoke circle { animation-duration: 0s; opacity: .5; } }
.wnum { display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; }
.wnum .big { font-size: 46px; font-weight: 300; line-height: 1; font-variant-numeric: tabular-nums; }
.wnum .big small { font-size: 17px; color: var(--muted); margin-left: 4px; }
.wnum .alt { color: var(--muted); font-size: 14px; font-variant-numeric: tabular-nums; }
.wforce { display: flex; align-items: center; gap: 10px; margin-top: 10px; }
.wforce .fb { flex: none; min-width: 44px; height: 44px; border-radius: 12px; display: grid; place-items: center; color: #fff; font-weight: 700; font-size: 20px;
  background: var(--fc, #9aa5b1); text-shadow: 0 1px 2px rgba(0,0,0,.35); }
.wforce .fn { font-size: 18px; font-weight: 500; } .wforce .ff { font-size: 13px; color: var(--muted); }
.wrow { display: flex; flex-wrap: wrap; gap: 6px 16px; margin-top: 10px; font-size: 14px; }
.bsteps { display: grid; grid-template-columns: repeat(9, minmax(0, 1fr)); gap: 4px; align-items: end; margin-top: 16px; }
.bsteps .st { display: flex; flex-direction: column; align-items: center; gap: 3px; position: relative; }
.bsteps .bar { width: 100%; border-radius: 4px 4px 2px 2px; background: var(--c); opacity: .28; transition: opacity .4s, transform .4s; }
.bsteps .st.on .bar { opacity: 1; transform: scaleY(1.08); transform-origin: bottom; box-shadow: 0 0 0 2px var(--card), 0 0 0 4px var(--c); }
.bsteps .st.past .bar { opacity: .6; }
.bsteps .n { font-size: 13px; font-weight: 600; } .bsteps .st:not(.on) .n { color: var(--muted); font-weight: 400; }
.bsteps .r { font-size: 11px; color: var(--muted); white-space: nowrap; }
.bsteps .g { position: absolute; top: -16px; font-size: 11px; color: var(--muted); }
@media (max-width: 520px) { .bsteps .r { display: none; } }
.whist { margin-top: 18px; border-top: 1px solid var(--line); padding-top: 14px; }
.whist h3 { font-size: 14px; font-weight: 500; margin: 0 0 10px; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.whist h3 .seg { margin-left: auto; }
.wsum { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 10px; }
.wsum div { flex: 1 1 150px; border: 1px solid var(--line); border-radius: 10px; padding: 7px 10px; min-width: 0; }
.wsum b { display: block; font-size: 18px; font-weight: 500; font-variant-numeric: tabular-nums; }
.wsum span { font-size: 12px; color: var(--muted); }
.wchart { position: relative; } .wchart svg { width: 100%; height: auto; display: block; overflow: visible; }
.wchart .ax { font-size: 10px; fill: var(--muted); }
.wchart .wtip { position: absolute; z-index: 2; top: 0; pointer-events: none; background: var(--card); border: 1px solid var(--line); border-radius: 8px; padding: 4px 8px; font-size: 12px;
  white-space: nowrap; box-shadow: 0 2px 8px rgba(0,0,0,.12); transform: translateX(-50%); }
.wkey { display: flex; gap: 14px; flex-wrap: wrap; font-size: 12px; color: var(--muted); margin-top: 6px; }
.wkey i { display: inline-block; width: 14px; height: 3px; border-radius: 2px; vertical-align: middle; margin-right: 5px; }
details.btable { margin-top: 12px; font-size: 13px; } details.btable summary { cursor: pointer; color: var(--muted); }
.btable .row { display: grid; grid-template-columns: 26px 1fr 70px; gap: 4px 10px; padding: 6px 4px; border-top: 1px solid var(--line); align-items: baseline; }
.btable .row.on { background: color-mix(in srgb, var(--c) 18%, transparent); border-radius: 6px; }
.btable .row b { font-weight: 600; } .btable .row .k { text-align: right; color: var(--muted); font-variant-numeric: tabular-nums; }
.btable .row .f { grid-column: 2 / -1; color: var(--muted); }

:host { display: contents; --c-hot: #d9531e; --c-cold: #2a78d6; --c-rain: #3d93d8; }
:host([dark]) { --c-hot: #e8743b; --c-cold: #3987e5; --c-rain: #4fa3e6; }
* { box-sizing: border-box; }
[hidden] { display: none !important; }
.card { background: var(--card); border-radius: var(--radius); border: 1px solid var(--ha-card-border-color, var(--line));
  box-shadow: var(--ha-card-box-shadow, none); padding: 16px; min-width: 0; grid-column: span 12; position: relative; }
@media (min-width: 980px) { .s6 { grid-column: span 6; } .s5 { grid-column: span 5; } .s7 { grid-column: span 7; } }
h2 { font-size: 16px; font-weight: 500; margin: 0 0 12px; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
h2 ha-icon { --mdc-icon-size: 20px; color: var(--muted); }
h2 .sub { margin-left: auto; font-size: 13px; font-weight: 400; color: var(--muted); display: flex; align-items: center; gap: 8px; }
.muted { color: var(--muted); } .small { font-size: 13px; }
.seg { display: inline-flex; border: 1px solid var(--line); border-radius: 8px; overflow: hidden; }
.seg button { font: inherit; font-size: 13px; padding: 4px 12px; border: 0; background: transparent; color: var(--primary-text-color); cursor: pointer; }
.seg button[aria-pressed="true"] { background: var(--accent); color: var(--text-primary-color, #fff); }
button:focus-visible, select:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.empty { padding: 32px 0; text-align: center; color: var(--muted); font-size: 14px; }
/* now */
.now { display: grid; grid-template-columns: auto 1fr auto; gap: 4px 16px; align-items: center; }
.now > ha-icon { --mdc-icon-size: 64px; grid-row: span 2; }
.now .cond { font-size: 22px; }
.now .where { font-size: 13px; color: var(--muted); }
.now .t { font-size: 34px; text-align: right; font-variant-numeric: tabular-nums; line-height: 1.1; }
.now .hl { font-size: 13px; color: var(--muted); text-align: right; font-variant-numeric: tabular-nums; }
.now .hl b { color: var(--c-hot); font-weight: 500; } .now .hl i { color: var(--c-cold); font-style: normal; }
.stats { display: grid; grid-template-columns: repeat(2, 1fr); gap: 0 18px; margin-top: 14px; }
@media (max-width: 520px) { .stats { grid-template-columns: 1fr; } .now > ha-icon { --mdc-icon-size: 48px; } .now .t { font-size: 28px; } .now .cond { font-size: 18px; } }
.stat { display: flex; align-items: center; gap: 8px; padding: 9px 0; border-bottom: 1px solid var(--line); font-size: 14px; min-width: 0; }
.stat ha-icon { --mdc-icon-size: 18px; color: var(--muted); flex: none; }
.stat .l { color: var(--muted); flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.stat .v { font-variant-numeric: tabular-nums; white-space: nowrap; }
/* solar */
.money { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; margin-bottom: 12px; }
@media (max-width: 520px) { .money { grid-template-columns: 1fr 1fr; } .money > div:first-child { grid-column: span 2; } }
.money > div { border-radius: 10px; min-width: 0; padding: 10px 12px; border: 1px solid var(--line); }
.money .k { font-size: 13px; color: var(--muted); }
.money .v { font-size: clamp(18px, 5vw, 24px); white-space: nowrap; font-variant-numeric: tabular-nums; margin-top: 2px; }
.money .s { font-size: 12px; color: var(--muted); }
.solgrid { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 7fr); gap: 18px; align-items: start; }
@media (max-width: 860px) { .solgrid { grid-template-columns: 1fr; } }
.bar { height: 8px; border-radius: 4px; background: var(--line); overflow: hidden; margin-top: 6px; }
.bar i { display: block; height: 100%; background: var(--c-solar); border-radius: 4px; }
.legend { display: flex; flex-wrap: wrap; gap: 4px 16px; font-size: 12px; color: var(--muted); margin: 0 0 6px; }
.key { display: inline-flex; align-items: center; gap: 6px; }
.key i { width: 14px; height: 0; border-top: 2px solid; display: inline-block; }
.key i.dash { border-top-style: dashed; }
.key i.box { height: 10px; width: 10px; border: 0; border-radius: 3px; }
/* charts */
.chartwrap { position: relative; }
.chartwrap svg { display: block; width: 100%; overflow: visible; touch-action: pan-y; }
.axis text { fill: var(--muted); font-size: 11px; }
.grid line { stroke: var(--line); }
.tip { position: absolute; pointer-events: none; background: var(--card); border: 1px solid var(--line); border-radius: 8px; padding: 8px 10px; font-size: 12px;
  box-shadow: 0 4px 16px rgba(0,0,0,.18); white-space: nowrap; display: none; z-index: 2; top: 0; }
.tip .row { display: flex; gap: 14px; justify-content: space-between; }
.tip .row span:last-child { font-variant-numeric: tabular-nums; }
/* forecast */
.fc { overflow-x: auto; scrollbar-width: thin; }
.fcin { min-width: 100%; }
.cols { display: grid; text-align: center; }
.cols .d { font-size: 14px; white-space: nowrap; } .cols .dt { font-size: 12px; color: var(--muted); min-height: 16px; }
.cols ha-icon { --mdc-icon-size: 30px; margin: 4px 0 0; }
.fc svg text { font-size: 12px; fill: var(--primary-text-color); font-variant-numeric: tabular-nums; }
.fc svg text.m { fill: var(--muted); font-size: 11px; }
.fc svg .hot { stroke: var(--c-hot); fill: none; stroke-width: 2.5; }
.fc svg .cold { stroke: var(--c-cold); fill: none; stroke-width: 2; stroke-dasharray: 5 4; }
.fc svg .rain { fill: var(--c-rain); opacity: .45; }
.fc svg .sep { stroke: var(--line); stroke-dasharray: 3 3; }
select { font: inherit; font-size: 14px; padding: 6px 8px; border-radius: 8px; border: 1px solid var(--line); background: var(--secondary-background-color, transparent); color: var(--primary-text-color); }
.field { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 9px 0; border-bottom: 1px solid var(--line); font-size: 14px; }
details summary { cursor: pointer; font-size: 14px; color: var(--muted); }
.msg { font-size: 13px; } .msg.ok { color: var(--c-ok); } .msg.err { color: var(--c-bad); }
`;

class HamletHomeWeather extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._mode = "daily";
    this._daily = null;
    this._hourly = null;
    this._html = {};
  }
  set hass(h) {
    const first = !this._hass;
    this._hass = h;
    this.toggleAttribute("dark", !!h.themes?.darkMode);
    if (first) this._load();
    else this._queue();
  }
  connectedCallback() { this._timer = setInterval(() => this._load(true), 5 * 60 * 1000); }
  disconnectedCallback() {
    clearInterval(this._timer);
    clearInterval(this._wrTimer); this._wrTimer = null;
    this._wro?.disconnect();
    this._unsubs?.forEach((u) => u.then?.((f) => f && f()).catch?.(() => {}));
    this._unsubs = null;
    this._ro?.disconnect();
  }
  _queue() { if (!this._raf) this._raf = requestAnimationFrame(() => { this._raf = null; if (!this._windOnly) { this._renderNow(); this._renderExtras(); } this._renderWind(); }); }

  // the client's own anemometer: speed, gust, direction, spinning cups
  _renderWind() {
    const card = this.shadowRoot.getElementById("cwind"); if (!card || !this._w) return;
    const c = this._w.conf || {};
    const ws = windState(this._hass, { wind_speed: c.wind_speed, wind_gust: c.wind_gust, wind_direction: c.wind_direction });
    card.hidden = !ws;
    applyWind(this.shadowRoot, ws, "wanemo");
    if (!ws) return;
    const kmh = ws.kmh ?? ws.gust, f = bftOf(kmh), gf = bftOf(ws.gust), b = BFT[f ?? 0];
    const one = (v) => (v === null ? "–" : v.toFixed(v < 10 ? 1 : 0));
    this._set("wspeed", `${one(kmh)}<small>km/h</small>`);
    this._set("walt", kmh === null ? "" : `${(kmh / 3.6).toFixed(1)} m/s${ws.unit && !/km|m\/s/i.test(ws.unit) && ws.value !== null ? ` · ${one(ws.value)} ${esc(ws.unit)}` : ""}`);
    const fb = this.shadowRoot.getElementById("wfb");
    if (fb) { fb.textContent = f === 8 ? "8+" : String(f ?? "–"); fb.style.setProperty("--fc", b[3]); fb.title = `Beaufort force ${f}`; }
    this._set("wword", esc(f === 8 ? windWord(kmh) : b[1]));
    this._set("wfeel", esc(b[2]));
    const dir = ws.deg !== null ? `<span>From <b>${compass(ws.deg)}</b> (${Math.round(ws.deg)}°)</span>` : "";
    const gust = ws.gust !== null ? `<span>Gusts <b>${one(ws.gust)} km/h</b>${gf !== null ? ` · force ${gf === 8 ? "8+" : gf}` : ""}</span>` : "";
    this._set("wrow", dir + gust);
    this._set("windsub", esc(ws.name));
    // the steps: current lit, lower ones half, gust marked
    this.shadowRoot.querySelectorAll("#bsteps .st").forEach((st) => {
      const i = Number(st.dataset.b);
      st.classList.toggle("on", i === f); st.classList.toggle("past", f !== null && i < f);
      st.querySelector(".g").textContent = gf !== null && gf !== f && i === gf ? "gust ▲" : "";
    });
    this._set("btable", BFT.map((x, i) => `<div class="row ${i === f ? "on" : ""}" style="--c:${x[3]}"><b>${i === 8 ? "8+" : i}</b><span>${esc(x[1])}</span><span class="k">${BFT_RANGE[i]}</span><span class="f">${esc(x[2])}</span></div>`).join(""));
    // the picture: tree sway, windsock, smoke and streaks follow the wind; it faces the way the wind blows
    const sc = this.shadowRoot.getElementById("wscene"); if (!sc) return;
    const k = kmh ?? 0, F = f ?? 0;
    const set = (n, v) => sc.style.setProperty(n, v);
    set("--sw", `${[0, 1, 2, 3.5, 5, 7, 9, 12, 15][F]}deg`);
    set("--swd", `${Math.max(0.7, 3.4 - F * 0.32).toFixed(2)}s`);
    set("--droop", `${Math.max(0, 82 - k * 3).toFixed(0)}deg`);
    set("--flut", `${Math.max(0.18, 1.2 - k / 40).toFixed(2)}s`);
    set("--flutA", `${Math.min(6, 1 + k / 10).toFixed(1)}deg`);
    set("--drift", `${Math.min(70, k * 2.6).toFixed(0)}px`);
    set("--rise", `${-Math.max(18, 60 - k * 1.2).toFixed(0)}px`);
    set("--std", `${Math.max(0.45, 3 - k / 22).toFixed(2)}s`);
    sc.querySelectorAll(".ws-streak").forEach((l, i) => { l.style.visibility = i < Math.min(6, F) ? "visible" : "hidden"; });
    const flip = this.shadowRoot.getElementById("wflip");
    if (flip) flip.style.transform = ws.deg !== null && Math.sin(ws.deg * Math.PI / 180) > 0.05 ? "scaleX(-1)" : "";
    const vane = this.shadowRoot.getElementById("wanemo-vane");
    if (vane && ws.deg !== null) vane.style.transform = "";   // the whole picture turns with the wind, so the vane must not turn again
  }
  // ---------- wind history: Home Assistant's long-term statistics (mean + max), or its history when there are none
  _hookWindHistory() {
    this._wrDays = this._wrDays || 1;
    this.shadowRoot.addEventListener("click", (ev) => {
      const b = ev.target.closest("[data-wr]"); if (!b) return;
      this._wrDays = Number(b.dataset.wr);
      this.shadowRoot.querySelectorAll("#wrange button").forEach((x) => x.setAttribute("aria-pressed", String(Number(x.dataset.wr) === this._wrDays)));
      this._loadWindHistory();
    });
    const ch = this.shadowRoot.getElementById("wchart");
    if (ch) {
      ch.addEventListener("pointermove", (ev) => this._windTip(ev));
      ch.addEventListener("pointerleave", () => { const t = ch.querySelector(".wtip"); if (t) t.hidden = true; const c = ch.querySelector("#wcur"); if (c) c.setAttribute("visibility", "hidden"); });
    }
    if (window.ResizeObserver && ch) { this._wro = new ResizeObserver(() => this._drawWindHistory()); this._wro.observe(ch); }
  }

  async _loadWindHistory() {
    const c = this._w?.conf || {}, sp = c.wind_speed, gu = c.wind_gust;
    if (!sp && !gu) return;
    if (this._wrBusy) return;
    this._wrBusy = true;
    const days = this._wrDays || 1, end = new Date(), start = new Date(end - days * 86400e3);
    const period = days <= 1 ? "5minute" : "hour";
    const factor = (eid) => { const u = (this._hass.states[eid]?.attributes?.unit_of_measurement || "km/h").trim(); return TO_KMH[u] ?? TO_KMH[u.toLowerCase()] ?? 1; };
    const ids = [sp, gu].filter(Boolean);
    let pts = [];
    try {
      const st = await this._hass.callWS({ type: "recorder/statistics_during_period", start_time: start.toISOString(), end_time: end.toISOString(),
        statistic_ids: ids, period, types: ["mean", "max"] });
      const a = (st[sp] || []), g = (gu && st[gu]) || [];
      if (a.length || g.length) {
        const map = new Map();
        const t0 = (x) => (typeof x.start === "number" ? x.start : Date.parse(x.start));
        a.forEach((x) => map.set(t0(x), { t: t0(x), avg: x.mean == null ? null : x.mean * factor(sp), gust: x.max == null ? null : x.max * factor(sp) }));
        g.forEach((x) => { const k = t0(x), o = map.get(k) || { t: k, avg: null, gust: null }; if (x.max != null) o.gust = Math.max(o.gust ?? 0, x.max * factor(gu)); map.set(k, o); });
        pts = [...map.values()].sort((p, q) => p.t - q.t);
      }
    } catch (e) { /* no statistics: fall back to history */ }
    if (!pts.length && days <= 10) {
      try {
        const h = await this._hass.callWS({ type: "history/history_during_period", start_time: start.toISOString(), end_time: end.toISOString(),
          entity_ids: ids, minimal_response: true, no_attributes: true, significant_changes_only: false });
        const step = days <= 1 ? 300e3 : 3600e3, buckets = new Map();
        const add = (eid, key) => (h[eid] || []).forEach((r) => {
          const v = parseFloat(r.s); if (!isFinite(v)) return;
          const t = (r.lu ?? r.last_updated ?? 0) * (r.lu ? 1000 : 1), k = Math.floor((typeof t === "number" ? t : Date.parse(t)) / step) * step;
          const b = buckets.get(k) || { t: k, sum: 0, n: 0, gust: null };
          const kv = v * factor(eid);
          if (key === "avg") { b.sum += kv; b.n += 1; }
          b.gust = Math.max(b.gust ?? 0, kv);
          buckets.set(k, b);
        });
        add(sp, "avg"); if (gu) add(gu, "gust");
        pts = [...buckets.values()].sort((p, q) => p.t - q.t).map((b) => ({ t: b.t, avg: b.n ? b.sum / b.n : null, gust: b.gust }));
      } catch (e) { /* nothing */ }
    }
    this._wrBusy = false;
    this._wrPts = pts; this._wrStart = +start; this._wrEnd = +end;
    this._drawWindHistory();
  }

  _drawWindHistory() {
    const box = this.shadowRoot.getElementById("wchart"), sum = this.shadowRoot.getElementById("wsum");
    if (!box || !this._wrPts) return;
    const pts = this._wrPts, days = this._wrDays || 1;
    if (!pts.length) {
      box.innerHTML = `<div class="empty">No wind history yet${days > 10 ? " for 30 days – Home Assistant keeps the long history only for sensors with a state class (yours will build up from now)" : ""}.</div>`;
      if (sum) sum.innerHTML = ""; return;
    }
    const W = Math.max(300, box.clientWidth || 600), H = 190, L = 34, R = 8, T = 8, B = 22;
    const maxV = Math.max(12, ...pts.map((p) => Math.max(p.avg ?? 0, p.gust ?? 0))) * 1.1;
    const x = (t) => L + (t - this._wrStart) / (this._wrEnd - this._wrStart) * (W - L - R), y = (v) => T + (1 - v / maxV) * (H - T - B);
    // Beaufort bands
    let bands = "", lo = 0;
    BFT.forEach((b, i) => { const hi = Math.min(b[0], maxV); if (lo < maxV) bands += `<rect x="${L}" y="${y(hi)}" width="${W - L - R}" height="${y(lo) - y(hi)}" fill="${b[3]}" opacity="${i % 2 ? 0.16 : 0.1}"/>${hi - lo > maxV * 0.07 ? `<text class="ax" x="${W - R - 2}" y="${y(hi) + 11}" text-anchor="end">${i === 8 ? "8+" : i}</text>` : ""}`; lo = b[0]; });
    const line = (key) => { let d = "", pen = false; pts.forEach((p) => { const v = p[key]; if (v == null) { pen = false; return; } d += `${pen ? "L" : "M"}${x(p.t).toFixed(1)} ${y(v).toFixed(1)} `; pen = true; }); return d; };
    const areaD = (() => { const a = pts.filter((p) => p.avg != null); if (!a.length) return ""; return `M${x(a[0].t)} ${y(0)} ` + a.map((p) => `L${x(p.t).toFixed(1)} ${y(p.avg).toFixed(1)}`).join(" ") + ` L${x(a[a.length - 1].t)} ${y(0)} Z`; })();
    // axes
    let ticks = "";
    const ystep = maxV > 60 ? 20 : maxV > 30 ? 10 : 5;
    for (let v = 0; v <= maxV; v += ystep) ticks += `<text class="ax" x="${L - 5}" y="${y(v) + 3}" text-anchor="end">${v}</text><line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="var(--line)" stroke-width=".6"/>`;
    const narrow = W < 520;
    const tstep = days <= 1 ? (narrow ? 6 : 3) * 3600e3 : 86400e3 * (days > 10 ? (narrow ? 10 : 5) : (narrow ? 2 : 1));
    const first = new Date(this._wrStart); if (days <= 1) first.setMinutes(0, 0, 0); else first.setHours(0, 0, 0, 0);
    const hstep = narrow ? 6 : 3;
    for (let t = +first + (days <= 1 ? 3600e3 * (hstep - (first.getHours() % hstep)) : 86400e3); t < this._wrEnd; t += tstep) {
      const d = new Date(t);
      if (x(t) < L + 14 || x(t) > W - R - 14) continue;
      const lab = days <= 1 ? d.toLocaleTimeString([], { hour: "numeric" }) : d.toLocaleDateString([], days > 10 ? { day: "numeric", month: "short" } : { weekday: "short" });
      ticks += `<text class="ax" x="${x(t)}" y="${H - 6}" text-anchor="middle">${esc(lab)}</text>`;
    }
    box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="Wind history">${bands}${ticks}
      <path d="${areaD}" fill="#2a78d6" opacity=".14"/><path d="${line("gust")}" fill="none" stroke="#e8622c" stroke-width="1.3" stroke-linejoin="round" opacity=".9"/>
      <path d="${line("avg")}" fill="none" stroke="#2a78d6" stroke-width="2" stroke-linejoin="round"/><line id="wcur" y1="${T}" y2="${H - B}" stroke="var(--muted)" stroke-dasharray="3 3" visibility="hidden"/></svg><div class="wtip" hidden></div>`;
    this._wrGeom = { x, W, L, R };
    // summary
    const peak = pts.reduce((m, p) => ((p.gust ?? -1) > (m?.gust ?? -1) ? p : m), null);
    const avgs = pts.map((p) => p.avg).filter((v) => v != null), avg = avgs.length ? avgs.reduce((a, b) => a + b, 0) / avgs.length : null;
    const byDay = {}; pts.forEach((p) => { if (p.avg == null) return; const k = new Date(p.t).toDateString(); (byDay[k] = byDay[k] || []).push(p.avg); });
    const windiest = Object.entries(byDay).map(([k, v]) => [k, v.reduce((a, b) => a + b, 0) / v.length]).sort((a, b) => b[1] - a[1])[0];
    const when = (t) => new Date(t).toLocaleString([], { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
    const f = (v) => (v == null ? "–" : v.toFixed(v < 10 ? 1 : 0));
    if (sum) sum.innerHTML = `
      <div><b>${f(peak?.gust)} km/h</b><span>strongest gust${peak ? ` · ${esc(when(peak.t))} · force ${bftOf(peak.gust) === 8 ? "8+" : bftOf(peak.gust)}` : ""}</span></div>
      <div><b>${f(avg)} km/h</b><span>average · ${esc(avg == null ? "" : BFT[bftOf(avg)][1].toLowerCase())}</span></div>
      ${days > 1 && windiest ? `<div><b>${esc(new Date(windiest[0]).toLocaleDateString([], { weekday: "short", day: "numeric", month: "short" }))}</b><span>windiest day · average ${f(windiest[1])} km/h</span></div>` : ""}`;
  }

  _windTip(ev) {
    const box = this.shadowRoot.getElementById("wchart"), g = this._wrGeom, pts = this._wrPts;
    if (!box || !g || !pts?.length) return;
    const r = box.getBoundingClientRect(), px = (ev.clientX - r.left) / r.width * g.W;
    let best = null, bd = 1e9; pts.forEach((p) => { const d = Math.abs(g.x(p.t) - px); if (d < bd) { bd = d; best = p; } });
    const tip = box.querySelector(".wtip"), cur = box.querySelector("#wcur"); if (!tip || !best) return;
    const f = (v) => (v == null ? "–" : v.toFixed(v < 10 ? 1 : 0));
    const d = new Date(best.t);
    tip.innerHTML = `<b>${esc(d.toLocaleString([], (this._wrDays || 1) <= 1 ? { hour: "2-digit", minute: "2-digit" } : { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }))}</b> · wind ${f(best.avg)} · gust ${f(best.gust)} km/h`;
    tip.hidden = false; tip.style.left = `${Math.min(Math.max(g.x(best.t) / g.W * r.width, 90), r.width - 90)}px`;
    if (cur) { cur.setAttribute("x1", g.x(best.t)); cur.setAttribute("x2", g.x(best.t)); cur.setAttribute("visibility", "visible"); }
  }

  _set(id, html) { const el = this.shadowRoot.getElementById(id); if (el && this._html[id] !== html) { this._html[id] = html; el.innerHTML = html; } }

  async _load(refresh = false) {
    try { this._w = await this._hass.callWS({ type: `${DOMAIN}/weather` }); }
    catch (e) { this.shadowRoot.innerHTML = `<style>${STYLE}</style><div class="card empty">Weather couldn't load: ${esc(e.message || e)}</div>`; return; }
    if (!refresh || !this._built) this._build();
    if (!this._wrTimer) { this._loadWindHistory(); this._wrTimer = setInterval(() => this._loadWindHistory(), 10 * 60e3); }
    if (this._windOnly) return this._renderWind();
    this._renderNow(); this._renderSolar(); this._renderExtras(); this._renderSettings(); this._renderWind();
    if (!this._unsubs && !this._solarOnly) this._subscribe();
  }

  _subscribe() {
    const eid = this._w.conf.weather_entity;
    this._unsubs = [];
    if (!eid) return;
    const feats = this._hass.states[eid]?.attributes?.supported_features ?? 0;
    const sub = (type, key) => this._unsubs.push(this._hass.connection.subscribeMessage((ev) => {
      this[key] = ev.forecast || [];
      if (key === "_daily" || this._mode === "hourly") this._renderForecast();
      this._renderNow();
    }, { type: "weather/subscribe_forecast", forecast_type: type, entity_id: eid }).catch(() => null));
    if (feats & 1) sub("daily", "_daily");
    else if (feats & 4) sub("twice_daily", "_daily");
    if (feats & 2) sub("hourly", "_hourly");
    this._hasHourly = !!(feats & 2);
    this._hasDaily = !!(feats & 5);
  }

  get _solarOnly() { return this.getAttribute("section") === "solar"; }
  get _windOnly() { return this.getAttribute("section") === "wind"; }

  _build() {
    this._built = true;
    const solarCard = `<section class="card ${this._solarOnly ? "" : "s5"}" id="csolar"><h2><ha-icon icon="mdi:solar-power-variant"></ha-icon>Solar forecast <span class="sub" id="solsub"></span></h2>
        <div class="${this._solarOnly ? "solgrid" : ""}"><div><div id="solar"></div><div id="extras" class="stats"></div></div><div>
        <div class="legend" id="sollegend"><span class="key"><i style="border-color:var(--c-solar)"></i>Your solar</span><span class="key"><i class="dash" style="border-color:var(--muted)"></i>Forecast</span><span class="key"><i class="box" style="background:color-mix(in srgb, var(--muted) 22%, transparent)"></i>Likely range</span></div>
        <div class="chartwrap" id="solchart"></div></div></div></section>`;
    const windCard = `<section class="card" id="cwind" hidden><h2><ha-icon icon="mdi:weather-windy"></ha-icon>Wind at home <span class="sub" id="windsub"></span></h2>
        <div class="wtop"><div>${windScene()}</div>
          <div><div class="wnum"><span class="big" id="wspeed">–</span><span class="alt" id="walt"></span></div>
            <div class="wforce"><span class="fb" id="wfb">–</span><div><div class="fn" id="wword"></div><div class="ff" id="wfeel"></div></div></div>
            <div class="wrow" id="wrow"></div></div></div>
        <div class="bsteps" id="bsteps">${BFT.map((b, i) => `<div class="st" data-b="${i}" style="--c:${b[3]}"><span class="g"></span><span class="bar" style="height:${8 + i * 6}px"></span><span class="n">${i === 8 ? "8+" : i}</span><span class="r">${BFT_RANGE[i]}</span></div>`).join("")}</div>
        <details class="btable"><summary>What the levels mean (Beaufort scale, km/h)</summary><div id="btable"></div></details>
        <div class="whist"><h3><ha-icon icon="mdi:chart-line" style="--mdc-icon-size:18px;color:var(--muted)"></ha-icon>Wind history
          <span class="seg" id="wrange">${[[1, "24 h"], [7, "7 days"], [30, "30 days"]].map(([d, t]) => `<button data-wr="${d}" aria-pressed="${d === 1}">${t}</button>`).join("")}</span></h3>
          <div class="wsum" id="wsum"></div><div class="wchart" id="wchart"><div class="empty">Loading…</div></div>
          <div class="wkey"><span><i style="background:#2a78d6"></i>Wind (average)</span><span><i style="background:#e8622c"></i>Strongest gust</span><span>Bands: Beaufort levels</span></div></div></section>`;
    if (this.getAttribute("section") === "wind") {
      this.shadowRoot.innerHTML = `<style>${STYLE}</style>${windCard}`;
      this._hookWindHistory();
      this._renderWind();
      return;
    }
    if (this._solarOnly) {
      this.shadowRoot.innerHTML = `<style>${STYLE}</style>${solarCard}`;
      this._ro = new ResizeObserver(() => this._renderSolarChart());
      this._ro.observe(this.shadowRoot.getElementById("csolar"));
      return;
    }
    this.shadowRoot.innerHTML = `<style>${STYLE}</style>
      <section class="card s7" id="cnow"><div id="now"></div><div id="nowstats" class="stats"></div></section>
      ${solarCard}
      ${windCard}
      <section class="card" id="cfc"><h2><ha-icon icon="mdi:calendar-week"></ha-icon>Forecast <span class="sub"><span class="seg" id="fcseg"></span></span></h2>
        <div class="fc" id="fc"><div class="empty">Loading forecast…</div></div>
        <div id="settings"></div></section>`;
    const root = this.shadowRoot;
    this._hookWindHistory();
    root.addEventListener("click", (ev) => {
      const b = ev.target.closest("[data-mode]");
      if (b) { this._mode = b.dataset.mode; this._renderForecast(); }
    });
    root.addEventListener("change", (ev) => { if (ev.target.dataset.pref) this._savePref(ev.target.dataset.pref, ev.target.value); });
    this._ro = new ResizeObserver(() => { this._renderForecast(); this._renderSolarChart(); });
    this._ro.observe(root.getElementById("cfc"));
  }

  /* ---------------------------------------------------------------- now */
  _units() {
    const a = this._hass.states[this._w.conf.weather_entity]?.attributes || {};
    const p = this._w.prefs || {};
    return { temp: a.temperature_unit || this._hass.config?.unit_system?.temperature || "°C",
      rainFrom: a.precipitation_unit || "mm", rain: p.rain_unit === "auto" ? (a.precipitation_unit || "mm") : p.rain_unit,
      windFrom: a.wind_speed_unit || "km/h", wind: p.wind_unit === "auto" ? (a.wind_speed_unit || "km/h") : p.wind_unit,
      rainTo: p.rain_unit, windTo: p.wind_unit, pressure: a.pressure_unit || "hPa", vis: a.visibility_unit || "km" };
  }

  _renderNow() {
    if (!this._w) return;
    const card = this.shadowRoot.getElementById("cnow");
    const eid = this._w.conf.weather_entity, st = eid ? this._hass.states[eid] : null;
    if (card) card.hidden = !st;
    if (!st) return;
    const a = st.attributes, u = this._units();
    const [icon, label] = COND[st.state] || ["mdi:weather-cloudy", st.state];
    const today = (this._daily || [])[0];
    const deg = (v) => (num(v) === null ? "–" : `${Number(v).toFixed(Math.abs(v) < 10 && v % 1 ? 1 : v % 1 ? 1 : 0)}°`);
    this._set("now", `<div class="now"><ha-icon icon="${icon}" style="color:${condColor(st.state)}"></ha-icon>
      <div class="cond">${esc(label)}</div><div class="t">${num(a.temperature) === null ? "–" : `${Number(a.temperature).toFixed(1)}${esc(u.temp)}`}</div>
      <div class="where">${esc(a.friendly_name || "")}${num(a.apparent_temperature) !== null ? ` · feels like ${deg(a.apparent_temperature)}` : ""}</div>
      <div class="hl">${today ? `<b>${deg(today.temperature)}</b> / <i>${deg(today.templow)}</i>` : ""}</div></div>`);
    const wind = windConv(a.wind_speed, u.windFrom, u.windTo), gust = windConv(a.wind_gust_speed, u.windFrom, u.windTo);
    const stats = [];
    if (num(a.cloud_coverage) !== null) stats.push(["mdi:weather-cloudy", "Cloud cover", `${fmt(a.cloud_coverage)}%`]);
    if (wind !== null) stats.push(["mdi:weather-windy", "Wind", `${fmt(wind, wind < 10 ? 1 : 0)} ${esc(u.wind)}${a.wind_bearing != null ? ` ${compass(a.wind_bearing)}` : ""}${gust !== null ? ` · gusts ${fmt(gust, gust < 10 ? 1 : 0)}` : ""}`]);
    if (num(a.humidity) !== null) stats.push(["mdi:water-percent", "Humidity", `${fmt(a.humidity)}%`]);
    if (today && num(today.precipitation) !== null) stats.push(["mdi:weather-rainy", "Rain today", `${fmt(rainConv(today.precipitation, u.rainFrom, u.rainTo), u.rain === "in" ? 2 : 1)} ${esc(u.rain)}${num(today.precipitation_probability) !== null ? ` · ${today.precipitation_probability}%` : ""}`]);
    if (num(a.uv_index) !== null) stats.push(["mdi:sun-wireless", "UV index", fmt(a.uv_index, 1)]);
    if (num(a.pressure) !== null) stats.push(["mdi:gauge", "Pressure", `${fmt(a.pressure)} ${esc(u.pressure)}`]);
    if (num(a.dew_point) !== null) stats.push(["mdi:thermometer-water", "Dew point", deg(a.dew_point)]);
    this._set("nowstats", stats.map(([i, l, v]) => `<div class="stat"><ha-icon icon="${i}"></ha-icon><span class="l">${l}</span><span class="v">${v}</span></div>`).join(""));
  }

  _renderExtras() {
    if (!this._w) return;
    const rows = (this._w.conf.weather_extras || []).map((eid) => {
      const st = this._hass.states[eid];
      if (!st) return "";
      const u = st.attributes.unit_of_measurement;
      const v = num(st.state) !== null ? `${Number(st.state).toFixed(Number(st.state) % 1 ? (Math.abs(st.state) < 10 ? 2 : 1) : 0)}${u ? (u === "%" ? "%" : ` ${u}`) : ""}` : st.state;
      return `<div class="stat"><ha-icon icon="${esc(st.attributes.icon || "mdi:information-outline")}"></ha-icon><span class="l">${esc(st.attributes.friendly_name || eid)}</span><span class="v">${esc(v)}</span></div>`;
    }).join("");
    this._set("extras", rows);
  }

  /* -------------------------------------------------------------- solar */
  _renderSolar() {
    const pv = this._w.pv || {}, card = this.shadowRoot.getElementById("csolar");
    const hasPv = pv.today !== null || pv.tomorrow !== null;
    if (card) card.hidden = !hasPv && !(this._w.conf.weather_extras || []).length;
    const done = this._w.solar_today_kwh;
    const pct = pv.today && done !== null ? Math.min(100, Math.round((done / pv.today) * 100)) : null;
    let tomNote = "";
    if (pv.today && pv.tomorrow !== null) {
      const d = Math.round(((pv.tomorrow - pv.today) / pv.today) * 100);
      tomNote = Math.abs(d) < 5 ? "about the same as today" : `${Math.abs(d)}% ${d > 0 ? "more" : "less"} than today`;
    }
    this._set("solar", hasPv ? `<div class="money">
      <div><div class="k">Today</div><div class="v">${fmt(pv.today, 1)} kWh</div>
        <div class="s">${done !== null ? `${fmt(done, 1)} kWh made so far${pct !== null ? ` · ${pct}%` : ""}` : "forecast"}</div>${pct !== null ? `<div class="bar"><i style="width:${pct}%"></i></div>` : ""}</div>
      <div><div class="k">Still to come</div><div class="v">${fmt(pv.remaining, 1)} kWh</div><div class="s">rest of today</div></div>
      <div><div class="k">Tomorrow</div><div class="v">${fmt(pv.tomorrow, 1)} kWh</div><div class="s">${tomNote || "forecast"}</div></div></div>`
      : `<p class="muted small">No solar forecast sensor found. Add Solcast or Forecast.Solar, then pick it under Configure → Weather &amp; solar forecast.</p>`);
    this._set("solsub", pv.series_today?.length ? "kW through the day" : "");
    this.shadowRoot.getElementById("sollegend").hidden = !pv.series_today?.length;
    this._renderSolarChart();
  }

  _renderSolarChart() {
    const wrap = this.shadowRoot.getElementById("solchart"); if (!wrap || !this._w) return;
    const fc = this._w.pv?.series_today || [];
    const act = (this._w.solar_rows || []).map(([m, w]) => [m, w / 1000]);
    if (fc.length < 2) { wrap.innerHTML = ""; return; }
    const W = Math.max(wrap.clientWidth, 260), H = 170, m = { l: 34, r: 8, t: 8, b: 20 };
    const iw = W - m.l - m.r, ih = H - m.t - m.b;
    const lit = fc.filter((r) => r[3] > 0.01 || r[1] > 0.01);
    const t0 = Math.max(0, Math.min((lit[0] || fc[0])[0], act.length ? act[0][0] : 1440) - 30);
    const t1 = Math.min(1440, Math.max((lit[lit.length - 1] || fc[fc.length - 1])[0] + 60, act.length ? act[act.length - 1][0] + 5 : 0) + 30);
    const ymax = Math.max(1, ...fc.map((r) => r[3]), ...act.map((r) => r[1])) * 1.08;
    const step = ymax > 8 ? 2 : ymax > 4 ? 1 : 0.5;
    const x = (t) => m.l + ((t - t0) / (t1 - t0)) * iw, y = (v) => m.t + ih - (v / ymax) * ih;
    const mid = (r) => r[0] + 15;   // Solcast periods are 30 min; draw at the middle
    const band = fc.map((r) => `${x(mid(r))},${y(r[3])}`).join(" ") + " " + [...fc].reverse().map((r) => `${x(mid(r))},${y(r[2])}`).join(" ");
    const line = fc.map((r, i) => `${i ? "L" : "M"}${x(mid(r))},${y(r[1])}`).join("");
    const aline = act.filter((r) => r[0] >= t0).map((r, i) => `${i ? "L" : "M"}${x(r[0] + 2.5)},${y(r[1])}`).join("");
    const grid = []; for (let v = 0; v <= ymax; v += step) grid.push(v);
    const ticks = []; for (let t = Math.ceil(t0 / 180) * 180; t <= t1; t += 180) ticks.push(t);
    const now = new Date(), nm = now.getHours() * 60 + now.getMinutes();
    wrap.innerHTML = `<svg viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="Solar forecast and actual production today">
      <g class="grid">${grid.map((v) => `<line x1="${m.l}" x2="${W - m.r}" y1="${y(v)}" y2="${y(v)}"/>`).join("")}</g>
      <g class="axis">${grid.map((v) => `<text x="${m.l - 6}" y="${y(v) + 4}" text-anchor="end">${v}</text>`).join("")}
        ${ticks.map((t) => `<text x="${x(t)}" y="${H - 4}" text-anchor="middle">${hhmm(t)}</text>`).join("")}</g>
      <polygon points="${band}" fill="var(--muted)" opacity=".18"/>
      <path d="${line}" fill="none" stroke="var(--muted)" stroke-width="2" stroke-dasharray="5 4"/>
      ${aline ? `<path d="${aline}" fill="none" stroke="var(--c-solar)" stroke-width="2.5" stroke-linejoin="round"/>` : ""}
      ${nm > t0 && nm < t1 ? `<line x1="${x(nm)}" x2="${x(nm)}" y1="${m.t}" y2="${m.t + ih}" stroke="var(--muted)" stroke-width="1" opacity=".6"/>` : ""}
      <line id="hl" x1="0" x2="0" y1="${m.t}" y2="${m.t + ih}" stroke="var(--primary-text-color)" opacity="0"/>
      <rect id="hit" x="${m.l}" y="${m.t}" width="${iw}" height="${ih}" fill="transparent"/></svg><div class="tip" id="soltip"></div>`;
    const hit = wrap.querySelector("#hit"), tip = wrap.querySelector("#soltip"), hl = wrap.querySelector("#hl");
    const show = (ev) => {
      const r = hit.getBoundingClientRect(), t = t0 + ((ev.clientX - r.left) / r.width) * (t1 - t0);
      const f = fc.reduce((b, row) => (Math.abs(mid(row) - t) < Math.abs(mid(b) - t) ? row : b), fc[0]);
      const aRow = act.length ? act.reduce((b, row) => (Math.abs(row[0] - t) < Math.abs(b[0] - t) ? row : b), act[0]) : null;
      const xx = x(t);
      hl.setAttribute("x1", xx); hl.setAttribute("x2", xx); hl.setAttribute("opacity", ".35");
      tip.innerHTML = `<b>${hhmm(Math.round(t / 5) * 5)}</b><div class="row"><span>Forecast</span><span>${f[1].toFixed(1)} kW</span></div>
        <div class="row"><span>Likely</span><span>${f[2].toFixed(1)}–${f[3].toFixed(1)} kW</span></div>
        ${aRow && Math.abs(aRow[0] - t) < 15 ? `<div class="row"><span>Your solar</span><span>${aRow[1].toFixed(1)} kW</span></div>` : ""}`;
      tip.style.display = "block";
      const left = (xx / W) * wrap.clientWidth;
      tip.style.left = `${Math.min(Math.max(left - tip.offsetWidth / 2, 0), wrap.clientWidth - tip.offsetWidth)}px`;
    };
    hit.addEventListener("pointermove", show); hit.addEventListener("pointerdown", show);
    hit.addEventListener("pointerleave", () => { tip.style.display = "none"; hl.setAttribute("opacity", "0"); });
  }

  /* ----------------------------------------------------------- forecast */
  _renderForecast() {
    const box = this.shadowRoot.getElementById("fc"); if (!box || !this._w) return;
    const seg = this.shadowRoot.getElementById("fcseg");
    const card = this.shadowRoot.getElementById("cfc");
    if (!this._w.conf.weather_entity) { card.hidden = !this._w.is_admin; box.innerHTML = `<div class="empty">No weather entity – add one (Met.no, OpenWeatherMap…) and pick it under Configure → Weather &amp; solar forecast.</div>`; return; }
    if (this._mode === "hourly" && !this._hasHourly) this._mode = "daily";
    seg.innerHTML = this._hasHourly && this._hasDaily ? `<button data-mode="daily" aria-pressed="${this._mode === "daily"}">Days</button><button data-mode="hourly" aria-pressed="${this._mode === "hourly"}">Hours</button>` : "";
    const list = this._mode === "hourly" ? (this._hourly || []).slice(0, 24) : (this._daily || []).slice(0, 7);
    if (!list.length) { box.innerHTML = `<div class="empty">${this._daily === null && this._hourly === null ? "Loading forecast…" : "No forecast from this weather service."}</div>`; return; }
    const u = this._units(), hourly = this._mode === "hourly";
    const width = box.clientWidth || 600;
    const colW = hourly ? Math.max(54, width / list.length) : Math.max(46, width / list.length);
    const W = colW * list.length, n = list.length;
    const hi = list.map((f) => num(f.temperature)), lo = hourly ? [] : list.map((f) => num(f.templow));
    const rain = list.map((f) => rainConv(f.precipitation, u.rainFrom, u.rainTo));
    const temps = [...hi, ...lo].filter((v) => v !== null);
    const tmin = Math.min(...temps), tmax = Math.max(...temps), span = Math.max(tmax - tmin, 4);
    const top = 22, tempH = hourly ? 70 : 90, rainTop = top + tempH + 30, rainH = 46, H = rainTop + rainH + (hourly ? 46 : 32);
    const cx = (i) => (i + 0.5) * colW;
    const ty = (v) => top + (1 - (v - tmin) / span) * tempH;
    const rmax = Math.max(u.rain === "in" ? 0.4 : 10, ...rain.map((v) => v || 0));
    const path = (arr) => arr.map((v, i) => (v === null ? "" : `${i && arr[i - 1] !== null ? "L" : "M"}${cx(i)},${ty(v)}`)).join("");
    const deg = (v) => (v === null ? "" : `${Math.round(v)}°`);
    const rd = u.rain === "in" ? 2 : 1;
    const label = (f) => {
      const d = new Date(f.datetime);
      if (hourly) return [d.toLocaleTimeString([], { hour: "numeric" }).replace(/\s+/g, " "), d.getHours() === 0 ? d.toLocaleDateString([], { weekday: "short" }) : ""];
      if (f.is_daytime === false) return [d.toLocaleDateString([], { weekday: "short" }), "night"];
      return [d.toLocaleDateString([], { weekday: "short" }), d.getDate()];
    };
    const wind = list.map((f) => windConv(f.wind_speed, u.windFrom, u.windTo));
    const svg = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${hourly ? "Hourly" : "Daily"} temperature and rain forecast">
      ${list.map((_, i) => (i ? `<line class="sep" x1="${i * colW}" x2="${i * colW}" y1="0" y2="${rainTop + rainH}"/>` : "")).join("")}
      <path class="hot" d="${path(hi)}"/>${hourly ? "" : `<path class="cold" d="${path(lo)}"/>`}
      ${hi.map((v, i) => (v === null ? "" : `<circle cx="${cx(i)}" cy="${ty(v)}" r="3.5" fill="var(--c-hot)"/><text x="${cx(i)}" y="${ty(v) - 9}" text-anchor="middle">${deg(v)}</text>`)).join("")}
      ${lo.map((v, i) => (v === null ? "" : `<circle cx="${cx(i)}" cy="${ty(v)}" r="3" fill="var(--c-cold)"/><text class="m" x="${cx(i)}" y="${ty(v) + 17}" text-anchor="middle">${deg(v)}</text>`)).join("")}
      ${rain.map((v, i) => {
        const h = v ? Math.max(2, (v / rmax) * rainH) : 0, p = num(list[i].precipitation_probability);
        return `${h ? `<rect class="rain" x="${cx(i) - colW * 0.3}" y="${rainTop + rainH - h}" width="${colW * 0.6}" height="${h}" rx="2"/>` : ""}
          <text x="${cx(i)}" y="${rainTop + rainH + 14}" text-anchor="middle" style="font-size:11px">${v ? `${v.toFixed(rd)}${u.rain === "in" ? '"' : ""}` : "–"}</text>
          ${p ? `<text class="m" x="${cx(i)}" y="${rainTop + rainH + 27}" text-anchor="middle">${p}%</text>` : ""}`;
      }).join("")}
      <line class="sep" x1="0" x2="${W}" y1="${rainTop + rainH}" y2="${rainTop + rainH}" style="stroke-dasharray:none"/>
      ${hourly ? wind.map((v, i) => (v === null ? "" : `<text class="m" x="${cx(i)}" y="${H - 6}" text-anchor="middle">${v.toFixed(v < 10 ? 1 : 0)}</text>`)).join("") : ""}
    </svg>`;
    const cols = `<div class="cols" style="grid-template-columns:repeat(${n}, ${colW}px)">${list.map((f) => {
      const [a, b] = label(f), [icon] = COND[f.condition] || ["mdi:weather-cloudy"];
      return `<div><div class="d">${esc(a)}</div><div class="dt">${esc(b)}</div><ha-icon icon="${icon}" style="color:${condColor(f.condition)}"></ha-icon></div>`;
    }).join("")}</div>`;
    box.innerHTML = `<div class="fcin" style="width:${W}px">${cols}${svg}</div>
      <div class="legend" style="margin-top:8px"><span class="key"><i style="border-color:var(--c-hot)"></i>${hourly ? "Temperature" : "High"}</span>
      ${hourly ? "" : `<span class="key"><i class="dash" style="border-color:var(--c-cold)"></i>Low</span>`}
      <span class="key"><i class="box" style="background:var(--c-rain);opacity:.6"></i>Rain (${esc(u.rain)}), chance below</span>
      ${hourly ? `<span class="key">Bottom row: wind ${esc(u.wind)}</span>` : ""}</div>`;
  }

  /* ----------------------------------------------------------- settings */
  _renderSettings() {
    const el = this.shadowRoot.getElementById("settings"); if (!el) return;
    if (!this._w.is_admin) { el.innerHTML = ""; return; }
    const p = this._w.prefs || {};
    const opt = (list, cur) => list.map(([v, l]) => `<option value="${v}" ${v === cur ? "selected" : ""}>${l}</option>`).join("");
    const open = el.querySelector("details")?.open;
    el.innerHTML = `<details style="margin-top:14px" ${open ? "open" : ""}><summary>Weather settings</summary>
      <div class="field"><span>Rain in</span><select data-pref="rain_unit">${opt([["auto", "As the weather service"], ["mm", "mm"], ["in", "inches"]], p.rain_unit)}</select></div>
      <div class="field"><span>Wind in</span><select data-pref="wind_unit">${opt([["auto", "As the weather service"], ["km/h", "km/h"], ["m/s", "m/s"], ["mph", "mph"], ["kn", "knots"]], p.wind_unit)}</select></div>
      <p class="muted small" style="margin:8px 0 0">Weather entity, Solcast sensors and the extra sensors (e.g. Forecast SOC, DOD): Settings → Devices &amp; services → Hamlet Home → Configure → Weather &amp; solar forecast. <span class="msg" id="pmsg"></span></p></details>`;
  }

  async _savePref(key, value) {
    try {
      this._w.prefs = await this._hass.callWS({ type: `${DOMAIN}/weather_settings`, settings: { [key]: value } });
      this._html = {};
      this._renderNow(); this._renderForecast();
      const m = this.shadowRoot.getElementById("pmsg"); if (m) { m.textContent = "Saved"; m.className = "msg ok"; }
    } catch (e) { const m = this.shadowRoot.getElementById("pmsg"); if (m) { m.textContent = e.message || "Could not save"; m.className = "msg err"; } }
  }
}

if (!customElements.get("hamlet-home-weather")) customElements.define("hamlet-home-weather", HamletHomeWeather);
