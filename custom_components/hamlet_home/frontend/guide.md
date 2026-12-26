## Welcome

Hamlet Home runs your solar, battery, geyser, pumps and devices from one page in Home Assistant, and shows what it all costs and saves. Most of it works by itself; this guide shows what each screen means and what you can change.

**Where to find it**

- **On a computer:** open Home Assistant and click **Hamlet Home** in the menu on the left.
- **On your phone:** open the Home Assistant app, tap the menu (☰) and choose **Hamlet Home**.

**The tabs along the top**

| Tab | What it's for |
| --- | --- |
| Energy | Live power flow, today's totals, battery time left |
| Costs | What the house used and what solar saved, in kWh and rand |
| Weather | Weather and the solar forecast |
| Irrigation | Booster pump and garden irrigation |
| Pool | Pool pump, pool temperature and pool devices (heat pump, lights …) |
| Geyser | Heating times, solar heating, temperature |
| Devices | Heat pumps, heaters and other devices on a timer or solar |
| Controls | Lights, gates, garage doors, aircons and plugs by room |
| 🔔 Alarms | The bell at the top: pop-up and phone alarms you set up yourself |

You only see the tabs your installer has set up. On a phone the tabs show icons only – tap one to open it.

**What you can change, and what your installer sets**

You can change modes, times and temperatures. Things that protect equipment – sensors, safety limits, battery settings – are set by your installer and are hidden from you.

## Energy tab

The Energy tab shows where your power comes from right now, and how long the battery will last.

**Power flow**

Tap **Blocks** or **Circles** at the top right of the card to choose the look; your phone or computer remembers it.

- **Blocks** (like the Victron dashboard): a box for the grid, your loads, the battery and the solar, each with a small chart of the last 3 hours, joined to the blue inverter block by moving dots. The inverter block says what it's doing, for example *Inverting*, *Charging* or *Passthru*.
- **Circles:** the circles are your solar panels, the grid, the house, the battery and the inverter. Extra circles on the right are single loads such as a fridge or pump.
- **Scene** (third style) draws your home as a picture: solar panels on the roof, the grid pylon, inverter, battery, geyser and house loads. Dots run along the wires in the colour of the source (amber solar, green battery, pink grid), the sky follows day and night, At the top it also shows the battery: *9 h 24 min left · until 21:43* when the battery carries the house (worked out down to your reserve %), *Full in 2 h 36 min · at 14:55* while charging, *Battery full*, or *… backup · if the grid goes*. It turns red under 2 hours. The Property tab shows the same chip. Switch it off under Battery settings → Battery times on the Property picture (it needs the battery size). The pylon gets a red cross when the grid is down.
- The inverter block shows what the inverter is doing (e.g. Inverting, Bulk) and its **Mode** (On, Off, Charger only, Inverter only). Your installer can tap the inverter block to change the mode.
- Loads that are wired on the grid side, such as geysers, show under **AC Loads**. They switch off when the grid is down, because the inverter does not back them up.
- Moving dots show which way power flows. Faster dots mean more power.
- The dots take the colour of where the power comes from: **amber** = solar, **green** = battery, **pink** = grid. When the house runs on a mix, the dots alternate colours, and the loads box shows the split, e.g. *Solar 60% · Battery 40%*.
- The grid circle says **Down** when there's no grid power (load-shedding or an outage).
- The battery circle shows its charge in %. "+" means charging, "−" means the battery is feeding the house.

**Info tiles under the power flow**

Your installer can add tiles such as *Forecast SOC* or *Current DOD*. A tile with a pencil can be changed: tap it, move the slider or use − and +, then tap **Save**.

**Today card**

- **If the power goes off:** how long the battery would carry the house at what you're using now, and the time it would run out. It stops at the reserve level your installer set (for example 20%), so the battery is never fully emptied. During the day it may say *Solar covers it*.
- **Full in:** how long until the battery is full at the current charging rate. The last few percent charge slower, so it can take a bit longer.
- **Grid cost today** and **Saved by solar** in rand, and today's kWh: solar produced, house used, bought and sold, battery charged and used.
- **Where the house's power came from:** the share from solar and battery against the grid.

**Solar forecast**

Today's expected solar in kWh, how much you've made so far, what's still to come, and tomorrow's forecast. The chart shows the forecast as a grey dashed line with its likely range, and your real solar as an orange line.

**Solar priority**

This card decides which device gets spare solar first. See *Devices and Solar priority* below.

**Charts lower down**

- **Power:** today's or yesterday's solar, house, grid and battery through the day. Hover or tap the chart to read the values.
- **History:** kWh per day for the last 7 or 30 days.
- **Electricity price:** what you pay per kWh. Change it here when your tariff goes up, so the rand figures stay right.

## Property tab

The whole property on one live picture: the grid, roof solar, inverter and battery, the geyser (and solar collector), the water tank and booster pump, the garden sprinklers, the pool with its pump, filter and heat pump, and the aircon. Power wires show where the power comes from (amber solar, green battery, pink grid); pipes show water moving (blue, or orange when heated). Sprinklers spray while their valve is open, pumps and fans spin while running, and the pool glows when its lights are on. The sky shows the real weather from your weather entity – sun, partly cloudy, cloudy, rain, heavy rain, thunderstorm with lightning, fog, wind and snow – with the condition and temperature top right, and turns to night (moon, stars, house lights) after sunset. The Scene style on the Energy tab does the same. If your home has its own anemometer, the Weather tab shows a **Wind at home** card (speed, gusts, direction and how strong it is), and a little anemometer on the chimney spins at the measured speed in the pictures. With two geysers, each gets its own tank (the second is marked 2), its own label with temperature and element, and its own tile. Only the parts your home has are drawn. Tiles under the picture sum up Energy, Geyser, Pool and Water.

## Costs tab

The Costs tab shows what your electricity cost and what the solar system saved – today, this month, this year and since your system was installed.

**The four cards at the top**

Each card shows the **Grid cost** (what you paid the municipality or Eskom) and what was **Saved**. Below that, every line shows kWh and the same amount in rand:

| Line | Means |
| --- | --- |
| House used | Everything the house used, and what it would cost if it all came from the grid |
| Solar | What the panels made, valued at the grid price |
| Bought | What you bought from the grid |
| Sold | What you sold back (only if you feed in) |
| Battery used | What the battery gave the house, valued at the grid price |
| Battery charged | What went into the battery |

"Rand" always means kWh times your grid price. Older months use the price that applied then, if your installer entered your earlier prices.

**Where the power went**

The bar splits today's or this month's use into your big loads – pool, geysers, heat pumps – and the rest of the house. The arrows compare with yesterday, or with the same days last month: ▲ means more, ▼ means less. Tap **Today** or **This month** to switch.

**Daily and Monthly charts**

Bars for bought from grid, house used and solar, per day for the last two weeks and per month for the last year. Tap **kWh** or **Rand** to switch. Tap or hover a bar for the exact numbers.

**Battery cost & life**

If your installer entered the battery's price and lifetime, this card shows how much of its life is used, what's left in kWh and rand, about how many years it has left at your current use, and what each kWh from the battery costs in wear.

## Weather tab

The Weather tab shows the weather now, the coming days, and how much solar to expect.

- **Now:** the condition and temperature, today's high and low, how it feels, cloud cover, wind with its direction, humidity, rain today, UV and pressure.
- **Solar forecast:** the same card as on the Energy tab – today, still to come, and tomorrow. A cloudy tomorrow is a good reason to run the pool or washing machine today.
- **Forecast:** tap **Days** for the next week (orange line = high, blue dashed line = low, blue bars = rain with the chance underneath) or **Hours** for the next 24 hours.

Rain in mm or inches and wind in km/h or m/s are set by your installer under *Weather settings*.

## Irrigation tab

The **Irrigation** tab waters the garden (the valves). The **Pump** tab has the booster pump, the tank and borehole, the pressure chart, water use and their settings.

**Booster pump**

- Shows whether the pump is running, the water pressure, and (if fitted) its speed, Hz and power.
- The picture under it shows the water moving live: from the tank or supply, through the pump (the blades turn while it runs), to the house and to each irrigation valve. An open valve lights up blue and sprays. When the pump runs with no valve open, the water goes to **House**, meaning a tap or shower is open.
- **Dry-run protection:** if the pump runs without building pressure (for example the tank is empty), the app switches it off to protect it and sends you a message. Fix the water supply first, then tap **Reset** to switch it back on.
- You may also get a message if the pump runs non-stop for a long time – check for a leak or a tap left open.

- **Garden view** (Irrigation tab, *Garden* / *Classic*): your valves grouped in areas with a picture – Lawn, Beds & garden, Trees … (guessed from the valve names; change a valve's area on its page, or make a new one). All valves are on the first page, under their area. At the top, **▶ Run 05:00 program** starts a watering program now (one button per program; without programs: *Water all valves*). While it runs that card shows which valve is on, with **Pause**, **Next valve** and **Stop**. Each valve has a round **▶** button: tap it to water that valve for its normal minutes. While it waters the button shows **❚❚ Pause** – tap once to pause (the valve closes and keeps its time left), tap **▶ Resume** to carry on, and **double tap** to stop. A pause that isn't resumed ends by itself after 2 hours. If the booster pump trips (no water), the watering valve is paused by itself and no new watering starts; when you **Reset** the pump on the Pump tab, the paused valve carries on. Tap the valve's name to open it. The valve has three screens at the bottom: **Now** (weather, wind direction, rain, pressure, water today, last watered – and Stop while it waters), **History** (its litres over the last 7 days, the pressure during its last run against its set point, and the lowest / average / highest pressure per day) and **Settings** (3-day forecast, watering time, minutes, pressure, area, and **Manual control** with Start / Stop). Programs and valves themselves are set up under *Classic* (Edit valves → change the names, switches and minutes → **Save valves**). An admin can also rename a valve on its Garden *Settings* screen.
- **Tap a valve on the pump drawing** to water it: choose the minutes (− / + or 5–30) and tap **Water for … min**. Tap a valve that is watering to stop it.

**Pump card** (installer)

- Any dashboard card can be shown next to the booster pump – e.g. the Delta CP2000 VFD keypad card. On the Pump tab, **Pump card**: paste the card's YAML (from a dashboard: edit the card → ⋮ → *Edit in YAML*, copy it) and Save. The card must be installed through HACS.

**Tank & borehole** (no level sensor needed)

- The installer sets the tank size, the borehole pump's switch (or power sensor) and the level where the float switches the borehole on (1/3 down from the top = 67 %).
- When the borehole switches on, the tank is at that level; when it switches off, the tank is full. In between the app takes off the water the house and garden use and adds what the borehole pumps – it learns the borehole's L/min from each fill.
- **Float switch:** if the tank's float is wired to an input (e.g. a Shelly input), pick it as **Float switch input** – the level is then set exactly when the float drops (switch-on level) and lifts (full). Check **When the input is ON** against the real float.
- **The app starts and stops the borehole:** switch this on and pick the **Borehole relay** (the Shelly output) to let the app run the borehole from the float. Leave it off when the Shelly already does it itself. If the float input goes offline, the app switches the borehole off.
- **Borehole starts today** counts every time the borehole pump starts (a sensor too).
- **Water from the borehole:** each fill counts the water to bring the tank from the switch-on level to full, plus what the house and garden used meanwhile. It is booked when the tank is full; while it fills you see *this fill so far*. Today, this month, this year and total are on the Tank & borehole card; today and this month on the pump card.
- Know the level? On the Tank & borehole card tap **Tank is full now**, or type the % and tap **Set level**. The float switch also corrects it every time the borehole switches on or off.
- The tank on the pump drawing shows the % and litres, and the borehole pipe runs while it fills. The first level shows after the borehole has switched on or off once.
- Alarms: **Water tank low** and **Borehole running too long** (it may be running dry).

**Water use**

- With **Count the water** switched on (installer, Water use card), the pump card shows the flow now and the water used today – for the house and for irrigation – this month and in total.
- Each valve shows its water today, this month and on its last run. While a valve waters you see the litres so far.
- Water used while no valve is open counts as **house**. When two valves overlap for a moment, their water is shared.
- The litres are worked out from the pump's speed and pressure on its datasheet curve, or from a real flow meter if one is fitted. To make it more exact, do the **bucket test**: fill a bucket of known size, time it, and tap **Work out the factor**.

**Irrigation**

- The valves water one after another; the next one opens just before the previous one closes.
- **Adding a valve (admin):** tap **Edit valves → + Add valve**, then type a few letters of the valve's switch – its name, room or entity id – and tap it in the list. Arrow keys and Enter work too.
- Run all valves, one valve, or a program by hand, and tap **Stop** to end it.
- **Rain delay** skips watering for the hours you choose. If a rain sensor is fitted, watering is skipped after rain by itself.
- A valve you open by hand closes again by itself after its set time, so it can't be left running.
- **Hose tap** (e.g. *Kraan*): a valve for a hose pipe – to fill the pool or water by hand. It gets its own card at the top of the Garden page: choose **Time** (5 min … 2 h, or your own), **Litres** (50 L … 2 kL, or your own) or **Until I stop**, then **Open**. While it's open you see the litres so far, the flow and the time or litres left, and **Close**. It closes by itself when the time or litres are reached (never later than 12 hours) and runs next to the irrigation without stopping it. A valve named Kraan, Tap, Hose or Slang is a hose tap by itself; change it on the valve's Settings screen (*Hose tap*). Hose taps are left out of *Run all* and of programs that water all valves.
- **Litres per valve:** give a valve a number of litres (Garden → valve → Settings → *Stop after (litres)*, or Classic → Edit valves → **L**). It closes as soon as it has given that much water, even if its minutes aren't up yet – in a program the next valve then starts. Leave it empty to water by time only. Needs **Count the water** (Pump tab → Water use).
- **Pressure per valve:** give a valve its own pressure (bar). While that valve waters, the booster pump runs at that pressure; afterwards it goes back to the normal pressure. Leave it empty to use the normal pressure. This column only shows when the pump's pressure set point can be changed from Home Assistant.

## Pool tab

Everything for the swimming pool: the pool pump, the water temperature and any other pool devices.

At the top, a live picture shows the pool and its equipment: water flows from the pool through the pump and filter and back in while the pump runs. The water after a running heat pump turns orange. A running salt cell bubbles, pool lights make the pool glow, and the cleaner drives along the bottom. The temperature is shown in the water.

**Pool pump – the four modes**

| Mode | What it does |
| --- | --- |
| Timer | Runs during the run times you set |
| Solar | Runs only on spare solar, inside the solar hours, until the daily run hours are done |
| On | Runs until you choose another mode |
| Off | Stays off |

**Solar mode settings**

- **Start when spare solar is above** – how much spare solar is needed before the pump starts (for example 1000 W).
- **Keep running while above** – it keeps running until spare solar drops below this (for example 500 W).
- **Run hours per day** – it stops once it has run this long today. 0 = no limit.
- **Stop when solar is below the house load for** – if the panels give less than the whole house uses for this many minutes, the pump stops. A passing cloud doesn't count, and neither does a small top-up from the battery (under the *battery giving more than* watts). If it has to stop for lack of sun, it waits 10 min before trying again, then 20, 40, up to 2 hours – so on a day without enough sun it doesn't switch on and off all day.
- **Stop when the battery gives more than … W for … min** – stops the pump if the battery starts feeding the house.
- After one of these stops it waits the same time before trying again. Tap **Save** after changing a number.
- **Solar hours:** the pump only runs on solar inside these times.

The line next to the status always says why the pump is on or off, for example *Waiting for solar – needs 0.9 kW more solar · 3.6/6 h*.

**Run times (Timer mode)**

Tap **+ Add run time**, set the start and end, tap the days, then tap **Save**. Switch a run time off with its slider without deleting it.

**Pool devices**

The pool heat pump, pool lights, a chlorinator or a pool cleaner on a smart switch get their own card on this tab, with the same four modes – **Timer, Solar, On, Off**. Your installer adds them with **+ Add a pool device**; *Show on* moves a device between the Pool and Devices tabs.

## Geyser tab

The Geyser tab heats your water at the times you choose, uses spare solar first, and protects the battery.

**Modes**

| Mode | What it does |
| --- | --- |
| Auto | Heats during your heating times and on spare solar (normal setting) |
| Boost | Heats now for 30 min, 1 h or 2 h, then goes back to Auto |
| On | Heats until you choose another mode (the safety limit still applies) |
| Off | No heating |

Use the app's modes rather than the geyser's own switch: in Auto the app switches the geyser back to what it should be.

**Heating times**

Add a time, choose the days and the temperature you want, then **Save**. For example 05:00–06:00 at 55 °C on weekdays. If the water is already hot enough, it won't heat.

**Solar heating**

When there's spare solar, the geyser heats to a higher temperature for free. If there are several geysers, a pool or heat pumps, the order is set under **Solar priority**.

**Battery protection**

The geyser won't heat from the battery when it's low (your installer sets the level). During load-shedding, heating times only run if the battery is full enough. Heating from solar still works.

**Solar collector (if you have one)**

Shows the collector and tank temperatures and whether the pump is running. If the app runs the collector pump, it has its own Auto / On / Off. In Auto the pump runs when the collector is hotter than the tank, and it protects against overheating and frost.

## Devices and Solar priority

Heat pumps, heaters, aircons and other devices on a smart switch work just like the pool pump, and share spare solar in the order you choose.

**Devices tab**

Each device has its own card with the same four modes as the pool pump – **Timer, Solar, On, Off** – and the same solar settings, run times and stop rules (see *Pool tab*). The card also shows its power, run time today and how many times it started.

Heat pumps and aircons wait a few minutes between switching on and off to protect the compressor. If the card says *waiting a few minutes to protect it*, that's normal.

Your installer adds and removes devices.

**Solar priority (on the Energy tab)**

When there isn't enough sun for everything, the device at the top gets solar first. When the sun drops, the one at the **bottom switches off first**.

1. Open the **Energy** tab and find **Solar priority**.
2. Use the ↑ and ↓ arrows to put the devices in the order you want, for example geyser, then pool heat pump, then pool pump.
3. Each line says what it's doing now, for example *Running on solar* or *Needs 0.6 kW more solar*.

Only devices in **Solar** mode (and geysers with solar heating on) take part. Devices in Timer, On or Off are not affected.

## Controls tab

The Controls tab lets you switch lights, gates, aircons and plugs, grouped by room.

- **Quick buttons at the top:** your scenes such as *Night* or *Away*, and **All lights off**.
- **Favourites:** the devices you use most, at the top.
- **Gates & doors:** tap **Open / close**, then tap again within 4 seconds to confirm – so a gate never opens from a tap in your pocket. A garage door that reports its position has **Open, Stop** and **Close**.
- **Rooms:** tap a tile to switch it on or off. Dimmable lights have a slider. Plugs show how much power is being used.
- **Aircons:** tap the tile to switch on or off, use **−** and **+** for the temperature, and tap a mode such as Cool or Heat.
- **Lights off** in each room switches off that room's lights only; fridges and other plugs stay on.

**Setting up (installer):**

- **+ Add**: search for a switch, light, gate or anything else and tap **Add**. It goes into its room straight away; then give it a shorter name, pick its type (for example turn a switch into a gate) and star it as a favourite.
- **Edit**: the controls get a dashed outline. Tap any of them to rename it, change its type, star it or **Remove** it from the page. Tap **Done** when finished.
- **All devices & rooms…** (under Edit): the full list, to show or hide many at once, set the room order and names, and the gate pulse length.

Rooms come from Home Assistant's Areas (**Settings → Areas**). A room appears once it has a control in it. When you add or edit a control you can pick its **Room** from all your areas, even one that has nothing in it yet.

During a power outage, devices without power show **No power**. The pool pump, booster pump, irrigation valves, geyser and devices on the Devices tab are not on this tab, because the app runs them.

## Alarms

Tap the **bell** at the top right to set up alarms. When an alarm goes off, a red pop-up appears on whatever page you have open, the bell rings and shows a red dot, Home Assistant shows a notification, and the phones you tick get a push message.

- **Switch on** the alarms you want and set the limit and for how long, for example *Too much load – above 7000 W for 2 min*.
- **Inverter / battery alarm** is on from the start: anything the inverter, battery (BMS) or solar chargers report themselves – low battery, overload, high temperature, BMS errors. It also shows as a red (alarm) or amber (warning) strip at the top of the Power flow, and the inverter or battery block glows in that colour until it clears. The strip and the pop-up show the date and time it came on. If another alarm comes on while one is showing, it pops up again.
- **Wind at home** (Weather tab, when your own wind sensor is picked under Configure → Weather & solar forecast): a little yard that moves with the wind – the tree sways, the windsock lifts, chimney smoke leans (straight up when calm) and streaks fly past; it faces the way the wind blows. Next to it: km/h and m/s, the **Beaufort force** (0–8+) with its name and what it feels like, gusts and direction, and the Beaufort scale as steps with the current level lit and the gust marked. Tap *What the levels mean* for the whole table. **Wind history** underneath: 24 h, 7 days or 30 days of the average wind and the strongest gusts over the Beaufort levels, with the strongest gust (date, time, force), the average and the windiest day; touch the chart for any moment. It uses Home Assistant's own history – 30 days needs a wind sensor with a state class (ESPHome sensors have it). On a dashboard: add the Hamlet Home card and pick **Wind**.
- **Telegram**: alarms in Telegram, and ask or tell the house from anywhere. Set up Home Assistant's *Telegram bot* integration once (BotFather token, Polling, add your chat ID as an allowed chat), then on the bell page tick the ✈️ chat under *Send to phones & Telegram*. Send your bot **/status** (solar, battery with time left, grid, geyser, pool, tank), **/alarms**, **/ok**, and – once an admin switches on *Allow control* – **/pool on · off · auto · solar**, **/geyser boost · on · off · auto**, **/water lawn 10** and **/stop**. Only chats allowed in the Telegram bot integration can talk to it.
- **Inverter & battery log** (bell → bottom of the page, or tap the alarm strip on the Power flow): every alarm the inverter, battery and chargers reported, each on its own line by day with its date and time – when it came on, when it cleared and how long it lasted. Pick 24 h, 7 days, 30 days or All, and one device. An admin can clear the log (tap Clear log twice). It counts how many there were and which alarm came most often. Kept for a year, also over restarts.
- Other ready-made alarms: battery current or power too high, too much load, battery low, grid power off, geyser not hot enough by a certain time, booster pump tripped, inverter fault.
- **+ Add an alarm** adds another one, or **Own alarm** for any sensor or switch (above, below, on, off or equals), for example *fridge temperature above 8 °C for 15 min*.
- **Send to phones:** tick the phones (they appear once the Home Assistant app is installed and logged in), then **Send a test**.
- Tap **OK, seen** to close the pop-up. The alarm stays on the bell until the problem clears by itself.
- **Recent** shows the last alarms and when they cleared.

Alarms greyed out need a sensor your installer hasn't set up yet.

## During load-shedding or a power outage

When the grid goes off, the app keeps running on the battery and saves it for what matters.

- The grid circle on the Energy tab shows **Down**.
- The battery box on the Today card turns red and says **Power is off – battery lasts**, with the time left at your current use. Switching off big loads makes this number go up straight away.
- The geyser only heats from the battery if it's full enough. Solar heating still works.
- Pool pump and devices in Solar mode stop if the battery starts feeding the house (see the stop rules under *Pool tab*).
- Devices that lost power show **No power** on the Controls tab. They come back by themselves when the grid returns.

**Tip:** before a long outage, check *If the power goes off* on the Energy tab, and switch the pool and heat pumps to **Off** if the battery time looks short.

## Troubleshooting and help

Most problems are fixed by refreshing the page or checking the device's own switch; for anything else, contact your installer.

| What you see | What to do |
| --- | --- |
| The page looks old or a new tab is missing after an update | Refresh: Ctrl+F5 on a computer. On the phone app: Settings → Companion app → Debugging → Reset frontend cache |
| A device shows **Offline** | Its smart switch lost Wi-Fi or power. Check the breaker and the Wi-Fi, then wait a minute |
| The pool pump or a device won't start in Solar mode | Read the line next to the status: it says why, e.g. not enough spare solar, outside the solar hours, or run hours done for today |
| It stopped and says *may start again in … min* | A stop rule switched it off (low solar or the battery feeding the house). It tries again after that time |
| I switched something by hand and the app switched it back | In Auto, Timer or Solar mode the app is in charge. Use **On** or **Off** instead |
| The booster pump is off and says dry run | Check the water supply or tank, then tap **Reset** on the Pump tab |
| The geyser isn't heating | Check the mode (Auto?), the heating times and the temperature. With a low battery or during load-shedding it may wait |
| The battery time looks wrong | It uses the last minute's usage. A kettle or geyser makes it jump; it settles again within a minute |
| Rand figures look wrong | Check the electricity price on the Energy tab |

If an update is available, Home Assistant shows it under **Settings → Updates**. Your installer usually installs it for you.

When you call your installer, say which tab and what the status line says, or send a screenshot.

## Hamlet Home on a dashboard

Every part of the app can also be a card on a normal Home Assistant dashboard – next to your other cards.

1. Open a dashboard → ✏️ **Edit** → **+ Add card** → search **Hamlet Home**.
2. Choose **What to show**: Property, Power flow, Today, Energy, Costs, Weather, Garden watering, Irrigation, Booster pump, Pump, Pool, Geyser, Devices, Controls or Alarms.
3. Save. Add as many Hamlet Home cards as you like.

In YAML: `type: custom:hamlet-home-card` with `view: property` (or flow, today, energy, costs, weather, garden, irrigation, booster, pump, pool, geyser, devices, controls, alarms).

Tip: make a dashboard with the cards you use most, then set it as your default (your profile → *Dashboard*), so it opens first.

