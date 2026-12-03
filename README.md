# shellyDirect – Indigo plugin for Shelly devices

Controls and monitors Shelly Wi-Fi devices directly over your local network.
No Shelly cloud, no external MQTT broker and no extra Python modules are needed.

## What it does

- **Finds Shelly devices** on your network and creates the matching Indigo devices, with one child device per extra channel, phase or sensor.
- **Reads their status**: on/off, brightness, position, power, voltage, current, energy, temperature, humidity, battery, Wi-Fi signal, firmware and update status.
- **Switches and controls them** from Indigo: on, off, toggle, dim, position covers, set colors and thermostat values.
- **Gets changes right away** instead of only by polling:
  - **Gen1:** the device calls the plugin's built-in HTTP listener ("action URLs") whenever it switches or a button is pressed. It can also send its full status over MQTT.
  - **Gen2/3/4:** the plugin keeps a websocket open to each device. Alternatively, the device can send its updates to the plugin's built-in MQTT broker. The Presence Gen4 also gets actions (URL calls to the plugin) for enter / leave, number of persons and illumination.
- **Polls as a backup:** when a device reports changes itself, polling slows down to at most every 5 minutes.
- **Marks devices as expired** when they stop answering.
- **Keeps SQL Logger working:** every state is written with its declared type, and new devices start with typed values instead of blanks.

## Supported devices

### Gen1

| Indigo device type | Shelly models |
|---|---|
| shelly1, shelly1pm, shelly1l | Shelly 1, 1PM, 1L |
| shellyswitch25 (+ child), shellyswitch25-roller | Shelly 2.5 (relay and roller mode), Shelly 2, UNI |
| shelly4pro (+ child) | Shelly 4Pro |
| shellyplug, shellyplug-s | Plug, Plug E, Plug S, Plug US |
| shellyix3 (+ child) | i3 |
| shellybutton1 | Button 1, Button 2 |
| shellydimmer, shellydimmer2 | Dimmer 1, Dimmer 2 |
| shellyrgbw2, shellybulb, ShellyBulbDuo, ShellyVintage | RGBW2, Bulb / Color Bulb, Duo, Vintage |
| shellyem (+ child), shellyem3 (+ child) | EM, 3EM |
| shellyht (+ child) | H&T |
| shellyflood, shellysmoke, shellygas | Flood, Smoke, Gas |
| shellymotionsensor | Motion, Motion 2 |
| shellydw | Door/Window 1 and 2 |
| shellytrv (+ child) | TRV thermostat |
| ext_temperature, ext_humidity | sensors on the add-on of a Shelly 1 / 1PM |

### Gen2 / Gen3 / Gen4

The device type is chosen from the parts (components) the device reports, not from its model name. A new model made of the same parts is supported automatically.

| Indigo device type | Shelly models | Shown in Indigo as |
|---|---|---|
| shellygen2switch (+ child) | Plus 1 / 1PM / 2PM, Plus Plug S, 1 / 1PM / 2PM Gen3, Pro 1 / 2 / 3 / 4PM, Mini, Wall Display, Plus UNI | relay, with power meter where available |
| shellygen2cover (+ child) | Plus 2PM in cover mode, 2PM Gen3, Pro Dual Cover | dimmer: brightness = position (0 closed … 100 open), on = open, off = close |
| shellygen2light (+ child) | Plus Wall Dimmer, Dimmer Gen3, Pro Dimmer, Plus RGBW PM in light mode | dimmer |
| shellygen2rgbw | Plus RGBW PM in RGB / RGBW mode | color dimmer |
| shellygen2input (+ child) | Plus i4, i4 Gen3 | sensor: on/off in switch mode; `lastEvent` (single_push, double_push, long_push …) in button mode |
| shellygen2pm | Plus PM Mini, PM Mini Gen3 | power meter |
| shellypro3em (+ child) | Pro 3EM (incl. 3×120 A), 3EM-63 Gen3, EM Gen3, Pro EM-50 | totals on the parent; phases A/B/C, or channels 1–3 in single-phase mode, on the children |
| shellyplusht (+ child) | Plus H&T, H&T Gen3 | temperature on the parent, humidity on the child |
| shellygen2alarm | Plus Smoke, Flood Gen4 | sensor: on = alarm, plus mute and battery |
| shellyevcharger | TopAC 22kW EV wall charger | relay: on = charging; charger state, max current, session energy / duration, power per phase; see [EV wall charger](#ev-wall-charger-topac-22kw) |
| shellygen2presence | Presence Gen4 (mmWave) | sensor: on = someone in the main zone; `numObjects`, `zones` (all zones: id:present/absent(persons)), `illumination` dark / twilight / bright. Uses `Shelly.GetComponents`, because the zones are not in `Shelly.GetStatus`. Positions of persons: see below |

Plus one device type that is not a Shelly:

| Device type | What it does |
|---|---|
| shellySumMeters | **Sum of meters**: adds up power, current and energy states of up to 8 other devices each; see [Sum of meters](#sum-of-meters) |

Shelly BLU (Bluetooth) devices are supported in the plugin piBeacon. Not supported: the light sensor and voltmeter of the Wall Display and Plus UNI.

## Setup

1. **Install:** double-click `shellyDirect.indigoPlugin`. Indigo copies it to its plugin folder and enables it.
2. **Open the plugin config** (Plugins → shellyDirect → Configure…). It has sections: Indigo server / plugin, Shelly devices (login, port, connection), Gen2/3/4 websocket, MQTT broker, other parameters, logging and debug. Set:
   - **IP number of the Indigo server.** The devices use it to reach the plugin, for both action URLs and MQTT.
   - **IP port of the HTTP listener**, default 7980. Use a free port above 5000; the Gen1 action URLs point here.
   - **User ID / password / port of the Shelly devices:** leave empty with port 80 if you did not set a login on the devices. Gen2+ devices always use the user `admin` with this password.
   - **Shelly gen1 devices api version:** choose **2021**. All current Gen1 firmware needs it; with 2020 the action URLs are silently ignored.
   - **Folder** for new devices (optional).
   - **Curl or Python requests:** Python requests is the default; on the first start after the upgrade, installs set to curl are switched to it once (the Indigo log says so). Picking curl again afterwards is kept. Gen1 action URL pushes always go through `/usr/bin/curl`, because Python requests encodes the `[ ]` in those URLs and the Gen1 firmware then ignores them.
3. **Gen2/3/4 options:**
   - **Subscribe via websocket:** on by default. You get instant updates from mains-powered Gen2+ devices with nothing to set up on the device.
     While a device is connected to the plugin's MQTT broker, its websocket is closed (`wsSubscription` = "off, using MQTT") so updates do not arrive twice; if MQTT drops, the websocket opens again.
   - **Update at most every … seconds:** limits how often fast changes, like power, are written to Indigo.
4. **Built-in MQTT broker (optional):** turn it on and set its port (default 1883) and, if you want, a user and password. Use it for:
   - battery devices that sleep (Plus H&T, Plus Smoke, Flood), which can't keep a websocket open;
   - Gen1 devices, if you want their full status every 30 seconds without polling.
   The broker only receives messages, and only from Shelly devices; it does not pass anything on.
5. **Other options:** temperature unit, number of digits shown, writing state changes to the Indigo log, SQL Logger handling, and debug areas.

## Device tags (Indigo 2026.1)

On Indigo **2026.1 (API 3.9) or newer**, the plugin config has a **== Device tags ==** section that can tag every device this plugin owns, so they are easy to find and filter in Indigo.

- **Add a tag to all devices of this plugin** (`tagsEnabled`) — when on, each device gets the tag at device start, and all devices get it when you save the config dialog.
- **Name of the tag** (`tagName`) — default `shelly`.
- **Color of the tag** (`tagColor`) — default **purple**; the plugin sets the tag to this color in the Indigo tag library and keeps it there.

The tag is created in the Indigo tag library if it does not exist. The plugin only ever *adds* its tag and sets the color — it never removes a tag, so after a rename the old tag stays on the devices until you delete it in Indigo. On older Indigo versions the feature is silently inactive. (Shared `deviceTags.py` module, common to the author's plugins.)

## Connecting devices

### Find devices automatically

- **Plugins → shellyDirect → Start Shelly device discovery Process**: enter a range, or only the first IP number for one device.
- The plugin asks each IP number for its type, creates the device and its children, and pushes its action URLs and settings (Gen1). With the MQTT broker on, it also sets the device's MQTT to the plugin; see [MQTT](#mqtt-point-devices-at-the-plugin).
- A log line `created new device: name, type, ip#` confirms each one.
- **Battery devices only answer while awake.** Press their button during the scan, or let them connect over MQTT (below).
- **A device that changed its IP number** is recognized by its MAC address and moved to the new IP.

### Give the devices a fixed IP number

Use a DHCP reservation in your router, or a static IP in the device's own web page. The action URLs and polling use the IP number.

### Gen1: action URLs (instant updates)

- After creating a Gen1 device, the plugin writes the action URLs into it, e.g. `out_on_url`, `out_off_url`, `btn_on_url` → `http://<indigo-ip>:7980/?…`.
- **To push them again:** Plugins → shellyDirect → **Set on device: action URLs + settings (gen1), actions (presence)**.
- **To check them:** open `http://<device-ip>/settings/actions`; the `urls` must point to your Indigo IP and port.
- **If the device does not accept them,** the log shows a warning. Check the "Shelly gen1 devices api version" setting first.

### MQTT: point devices at the plugin

- **Plugins → shellyDirect → Set on device: MQTT server = plugin broker (gen1 + gen2):** pick one device, all Gen2 devices, or all devices.
- **What it sets:** MQTT on, the server set to the Indigo IP and broker port, and the broker user and password.
  - **Gen2:** also turns on "RPC status notifications".
  - **Gen1:** also sets a status message every 30 seconds.
- **Restart:** the device restarts if needed. Devices that are already set up are left alone.
- **Sleeping devices** are retried for 15 minutes; press their button to wake them.
- **Gen1: the Shelly cloud is switched off while MQTT is on.** The Shelly app then only works on your home Wi-Fi. Gen2+ devices keep the cloud.
- **Not needed:** "Enable RPC over MQTT". The plugin sends commands over HTTP.
- **New devices get it automatically:** when the scan creates a device and the broker is on (and the Indigo IP is set), the plugin pushes the MQTT settings. Plugin config *new devices from scan: set their MQTT to this broker* picks which: **gen2/3/4 only** (default), **gen1 + gen2/3/4**, or **off**. Gen2+ devices get it right away; gen1 devices first get their action URLs, then MQTT 90 seconds later (and their Shelly cloud goes off). Sleeping devices are retried for 15 minutes.
- **Unknown devices:** a device that connects to the broker but has no Indigo device yet is probed and created like a scan would.

### Add a device by hand

Create a new Indigo device, choose type *shellyDirect* and the model, then enter the IP number and save. Child devices are created with the first status message.

## Configuring devices

Every device has an edit dialog (double-click the device in Indigo):

- **IP number / MAC:** change the MAC only when you swap the hardware.
- **Polling frequency:** fixed, or *automatic adaptive*, the default. While the device reports changes itself over websocket, MQTT or action URLs, polling slows down.
- **Expiration:** how long without contact before the device is marked `expired`. Battery devices default to 14 hours.
- **Device-specific settings** (Gen1), such as button type, default state and LED. These are pushed to the device when you save.
- **PRINT button:** writes all properties and states of the device, each with its value type, to the Indigo log. Useful for checking a device or a SQL Logger problem.

Device features that are not in the edit dialog (gas sensor, TRV, roller) are in the plugin menu; see [Menu items](#menu-items).

### Child devices on / off

The device edit of every parent device lists its child devices (phases, channels, humidity, external sensors ...), all ticked by default. Untick one you don't need: if the child exists it is ignored and gets no more state updates; if it is deleted (or does not exist yet) it is not created. Tick it again and save to use it again: a deleted child is created when you save the parent (external sensors when the device next reports them). Saving a parent also recreates any child that is ticked but was deleted.

### Change a state or property by hand

Menu *Set a state of any shellyDirect device to ..* and *Set a property of any shellyDirect device to ..* (like piBeacon): pick the device and the state / property, the current value and its type are shown, enter the new value and press OVERWRITE. The new value gets the same type (number, true / false, text). For a state you can also give the display (ui) value. After a state change the daily statistics and energy totals continue from the new values. Use with care: the plugin uses some of these values.

### Reset energy counters (EM devices)

In the device edit of Shelly EM, 3EM and Pro 3EM devices (parent or child), tick *reset energy + returned energy on the shelly* and press **RESET**. It sets both counters to 0 on the Shelly, for all channels of that meter, and can't be undone. `energyToday` keeps what was counted so far today.

### Sum of meters

Adds up power, current (amps) and energy from other devices, for example all phases and channels of several energy meters.

1. Create a new Indigo device, type *shellyDirect*, model *Sum of meters*.
2. For power, current and energy, choose how many sources to add (0–8, default 1) and the unit of the sum. The device, state and unit menus appear for that many slots; a slot left without a device is skipped.
3. For each source, choose a device, one of its states and the unit that state is in. Any Indigo device with numeric states works, including devices of other plugins. The state menu shows each state's current value. When you pick a device, a state with a matching name (power, current/amp, energy) is preselected.
4. Choose which sum the device list shows, then save.

Units: power mW, W, kW; current mA, A; energy Ws (J), Wh, kWh, MWh. The defaults are the Shelly units: W, A and Wh. Each source value is converted to the unit of its sum. If a state name ends in a unit, such as `energy_kWh`, that unit is preselected.

States: `power1`…`power8`, `current1`…`current8` and `energy1`…`energy8` hold the source values, converted to the unit of the sum. `powerSum`, `currentSum` and `energySum` hold the totals. `source_Power`, `source_Current` and `source_Energy` list the source device ids in slot order, for example `1378652208, 51092918`, and `lastSumUpdate` is the time of the last change. The plugin creates these states only for the kinds and slots in use: a sum of 3 power sources has `power1`…`power3`, `powerSum`, its statistics and `source_Power`, and no current or energy states. Change the sources and save, and the states follow.

For each sum (`powerSum`, `currentSum`, `energySum`) there are daily statistics, for example for power:

| State | Meaning |
|---|---|
| `powerSumMinToday`, `powerSumMinTodayAt` | lowest value today and when |
| `powerSumMaxToday`, `powerSumMaxTodayAt` | highest value today and when |
| `powerSumAveToday` | time-weighted average since midnight: each value counts for as long as it lasted |
| `…Yesterday`, `…YesterdayAt` | the same for yesterday, moved over at midnight |

After a plugin restart, today's values continue from the states.

Each kind has a checkbox *power sum: daily min / max / ave* (and the same for current and energy) under its unit, on by default. Unticked, that kind gets no statistics states; the sum, the slot values and `source_…` stay.

**Sum of sums:** a sum device can be a source of another sum device, for example phases → floor → building → site. Picking a sum device as a source preselects its `powerSum`, `currentSum` or `energySum` and its unit. A change goes up through all levels within moments. Saving refuses a loop, such as A adding up B while B adds up A, and the message shows the loop. Don't add the same meter both directly and through a lower-level sum, or it is counted twice.

The sums update as soon as a source state changes. If nothing has changed for 5 minutes, the device rereads all sources and writes its states anyway, including `lastSumUpdate`. A source that is missing or not a number counts as 0, and the plugin logs a warning once.

## EV wall charger (TopAC 22kW)

Discovery finds it like the other Shellys (device type `shellyevcharger`).

- **ON / OFF** in Indigo = start / stop charging. The device shows ON while start is set or the car is charging.
- **States:** `chargerState` (free, car plugged in, waiting, charging, paused, charging ended, FAULT; usable in triggers), `currentLimit` (A), `sessionEnergy` (kWh), `sessionDuration` (min), total `power`, `current`, `energy` (with today / week / month … statistics), per phase `voltageA..C`, `currentA..C`, `powerA..C`, `errors`.
- **Action and menu "EV charger: start / stop / max current / limits":** everything on one page, each item "unchanged" by default: start / stop, max current 6–32 A (16 A ≈ 11 kW, 32 A ≈ 22 kW on 3 phases), energy limit per charge (off, 1–120 kWh), time limit per charge (off, 10 min – 20 h), auto start, load balancing and its mode. Settings are sent first, then max current, start / stop last.
- **Action and menu "EV charger: one setting / daily time window":** a daily charging window in 24 hour time (e.g. start 07:00, stop 10:00; every day, weekdays or weekend), or one charger setting (also house current, buffer, energy meter IP). Values can be variables (`%%v:12345%%`).
- **Device edit, "CHARGER SETTINGS":** read from the charger when you open the edit; only changed values are sent when you save. If the charger can't be reached when the edit opens, nothing is sent.
- **Max current after a restart:** the charger does not store its max current, so a restart (power cut, update) may reset it to its default. Device edit option: set it back to the value before the restart (default), to a fixed value, or leave it. Done once, within 10 minutes after the restart.
- The time window is run by the plugin (Indigo must be running), not stored on the charger.

## Device states and actions

### States all devices have

| State | Meaning |
|---|---|
| `lastMessageFromDevice` | time of the last message or answer from the device |
| `expired` | `yes` when the device has not answered within its expiration time |
| `upFor` | time since the device last started |
| `lastStatusChange`, `lastOnOffChange` | time of the last change, and of the last on/off change |
| `action_from_device` | last event or action URL the device sent |
| `MAC`, `created`, `WiFi_rssi`, `cloud`, `software_update_available` | device info (shown on the parent device) |
| `model`, `firmware`, `wsSubscription`, `mqttConnection` | Gen2+ only: model, firmware version, websocket and MQTT connection status |

### States per kind of device

| Kind | States |
|---|---|
| Relays and plugs | `onOffState`, `power`, `energy`, `input`, `Temperature_internal`, `overtemperature` (Gen1), `overPower` (Gen1); Gen2+ also `voltage`, `current`, `powerFactor`, `frequency` |
| Gen1 inputs (relays, i3, Button) | `input`, `input_short`, `input_long`, `input_short_double` …, `event_cnt`, `lastEvent` |
| Energy meters | `power`, `voltage`, `current`, `energy`, `energyReturned`, `powerFactor`; Gen1 also `reactive`; Pro 3EM also `apparentPower`, `frequency`, plus `currentN` (neutral current) and `neutralErrors` on the parent |
| Dimmers and color lights | `onOffState`, `brightnessLevel`, `redLevel` / `greenLevel` / `blueLevel` / `whiteLevel` (color models), `power`, `energy` |
| Covers / rollers | `brightnessLevel` = position, `onOffState` (open), `coverState` (Gen2+) or `state` (Gen1), `lastDirection`, `power` |
| Gen2+ inputs (i4) | `onOffState` and `input` (switch mode), `lastEvent` and `lastEventTime` (button mode), `analogPercent` |
| Temperature / humidity | `Temperature` or `Humidity`, with min/max for today and yesterday, `batteryVoltage` |
| Alarms | Flood / Smoke / Gas (Gen1): `Flood` / `Smoke` / `Alarm`, `lastAlarm`, `previousAlarm`; Gen2+ alarms: `onOffState` = alarm, `alarmType`, `mute`, `batteryLevel` |
| Presence (Gen4) | `onOffState` = someone in the main zone, `easyTrigger` (firstEntered / lastLeft / personEntered / personLeft), `numObjects`, `zones`, `illumination`; live tracking: `trackedObjects`, `nearestDistance` [m], `nearestAngle` [°, 0 = straight ahead], `nearestX` / `nearestY` [m], `objectPositions` (all persons: id: distance angle) |
| Motion, Door/Window | motion / tamper / vibration triggers with their last times, `lux`, `illumination`, `tilt`, `state` (open/close), `batteryVoltage` |
| EV charger | `onOffState`, `chargerState`, `startCharging`, `currentLimit`, `sessionEnergy`, `sessionDuration`, `power`, `current`, `energy`, `voltageA..C`, `currentA..C`, `powerA..C`, `errors` |
| TRV | `Temperature`, setpoint, `valvePosition`, `valveState` + `lastValveChange` (from the device's valve_open / valve_close actions), `window_open`, `schedule`, `schedule_profile`, `boost_minutes`, `batteryVoltage` |

Energy units: Gen1 devices report `energy` in Wmin, Gen2+ devices in Wh.

Neutral current (`currentN`, Pro 3EM / 3EM-63 in 3 phase mode), device edit option: **from the device** (default; only meters with a neutral current sensor report it, the others report nothing), **calculated from the 3 phases** (vector sum of the phase currents using their power factors; an estimate, because the meter does not say whether a load is inductive or capacitive), or **off**.

### Daily statistics of sensors

Devices with a temperature, humidity, light (`lux`), pressure or gas concentration state also get its daily statistics, and on request the same for `power` (only max and average, its min is mostly 0), `current` and `voltage` (relays, plugs, dimmers, energy meters and their children), for example for `Temperature`:

| State | Meaning |
|---|---|
| `TemperatureMinToday`, `TemperatureMinTodayAt` | lowest value today and when |
| `TemperatureMaxToday`, `TemperatureMaxTodayAt` | highest value today and when |
| `TemperatureAveToday` | time-weighted average since midnight |
| `…Yesterday`, `…YesterdayAt` | the same for yesterday |

- **Average:** each value counts for as long as it was valid, so a sensor that reports rarely is not under-weighted.
- **At midnight:** today moves to yesterday. Today then starts with the last value, at "YYYY-MM-DD 00:00:00".
- **Updates:** with every new value, and at least once an hour.
- **After a plugin restart:** today's values continue from the states.
- **On / off per type, defaults in plugin config:** section *DAILY STATISTICS: defaults for all devices* in the plugin config has one checkbox per type: temperature, humidity, pressure, gas, lux (on), power, current, voltage, energy used today / yesterday, energy per 15 min (off). Saving it adds / removes the states on all devices that follow the default.
- **Per device:** the device edit (section *DAILY STATISTICS*) has a menu per measurement of that device, eg *current: daily min / max / ave*: **default** (= plugin config, shown in the menu), **on** or **off**. The states exist only while the measurement is on; they are added by the plugin, not fixed in the device definition. Settings of the earlier checkboxes are kept.

**Energy used today / yesterday:** devices with an energy counter (`energy`, and `energyReturned` on energy meters) get `energyToday`, `energyYesterday` and `energyTodayDate` (the day `energyToday` belongs to), same for `energyReturned…`.
- `energyToday` = how much the counter went up since midnight, in the unit of the counter (gen1: Wmin, gen2/3/4: Wh). At midnight it moves to `energyYesterday`.
- A counter that goes down was reset (gen1 devices after a reboot): its new value is counted from 0, nothing is lost.
- After a plugin restart today's value continues; if the plugin was off over midnight, the day before goes to yesterday.
- **Energy per 15 minutes** (option, off by default; quarter hours :00 :15 :30 :45):
  - `energyLast15Min` = energy used in the last finished quarter hour, eg for SQL logging / plots and the electricity cost (cost of a quarter hour = `energyLast15Min` x price).
  - A new counter value that spans two quarter hours is split by time. A quarter hour is closed 90 seconds after its end (or with the next value), so the last value of the device still goes into it.
  - The average power of a quarter hour = `energyLast15Min` x 4 (Wh --> W).
  - After a plugin restart, what came in while the plugin was off counts for the day, but not for one quarter hour.
  - Indigo writes a state only when it changes: two quarter hours with the same value give one SQL row.
- Set like the others: plugin config default + device menu *energy: used today / yesterday* and *energy: used per 15 min*, the same for *energy returned*.

**Energy history:** option *energy: day-2 .. day-6, week, month, year* (plugin config default, device edit default / on / off; default off). Adds `energyDay_2` .. `energyDay_6` (2 to 6 days ago), `energyThisWeek`, `energyLastWeek` (Monday to Sunday), `energyThisMonth`, `energyLastMonth`, `energyThisYear`, `energyLastYear`, same for `energyReturned…`. It also turns on today / yesterday. After a restart it continues where it was; if the plugin was off for some days, what was used meanwhile counts for the day it came back.

**Switchpoints (like homematic / piBeacon):** `energyAt0` is a json state with the counter value at the start of the day, week, month and year, eg `{"day": 4965.0, "week": 4900.0, "month": 4700.0, "year": 4000.0}`. Today = counter − day, this week = counter − week, and so on. When the counter goes down (reset on the device or with the RESET button) each switchpoint is set to minus what was used so far in that period, so the totals continue; `energyReset` gets the date. To correct a total, change the switchpoint with the menu *Set a state of any shellyDirect device*: eg this month should be 500 → month = counter − 500.

### Presence sensor: actions (enter, leave, number of persons, light)

The plugin sets three actions on the sensor (Shelly web UI → Actions), each calling the plugin's HTTP listener like the Gen1 action URLs:

| Action on the device | Calls | Updates |
|---|---|---|
| presence in zone changes (enter / leave) | `http://<indigo-ip>:<port>/?presence=true&cid=200` | `onOffState` |
| number of persons in zone changes | `…/?numObjects=2&cid=200` | `numObjects` |
| illumination changes | `…/?illumination=dark&cid=0` | `illumination` |

- **Device edit, what and when:**
  - *persons in room, update when:* **0 persons / 1 or more persons** (enter / leave, default): only the presence action is set; `numObjects` is written only when the room becomes occupied or empty. **every person added / removed**: also the counter action; `numObjects` follows every change. **off**: no presence actions on the device.
  - *illumination, update on change:* on by default.
  - *regular update of all states every* 1 (default), 5 or 15 minutes: the plugin asks the device at this interval even while the websocket or MQTT is connected, and writes all states, so `numObjects` is also current in enter / leave mode. Saving raises *expired after* if it is shorter than twice this interval.
  - Saving the device sets the actions on the device again.
- **Set automatically** when the device is created and at every plugin start, for every zone the sensor has. Only actions named `indigo_…` are touched; actions you made yourself stay.
- **Set again by hand:** Plugins → shellyDirect → *Set on device: action URLs + settings (gen1), actions (presence)*.
- They work next to the websocket / MQTT; a value that arrives twice is written once.

### Presence sensor: easy triggers
State `easyTrigger`, for triggers like *Device State Changed → easyTrigger → becomes equal to …*:

| value | menu text | when |
|---|---|---|
| `firstEntered` | first person has entered | room was empty, now occupied |
| `lastLeft` | last person has left | room is empty again |
| `personEntered` | one person has entered | number of persons goes up while the room is occupied |
| `personLeft` | one person has left | number of persons goes down, room still occupied |

- `easyTriggerTime` = when it happened.
- The same event twice in a row also fires: the state is set to `none` in between.
- `personEntered` / `personLeft` need the number of persons: they come with the websocket / MQTT, or with *every person added / removed*. With only enter / leave actions and no websocket / MQTT, just first / last fire.
- After a plugin start, the first data only sets the reference, nothing fires.

### Presence sensor: positions of persons

While someone is in the room, the plugin keeps the sensor's live tracking on (it runs 60 seconds per request). The sensor then sends every person's position about once a second, over the websocket or MQTT.

- `x` is sideways, `y` is the distance straight out from the sensor, both in meters. `nearestDistance` and `nearestAngle` are calculated from them; the angle is 0 straight ahead.
- **Device edit:** *positions of persons (live tracking), update states every* 2, 10 (default) or 60 seconds, or off. All position states are written together with the other states, in one update.
- When the room is empty, `trackedObjects` goes to 0 and `objectPositions` is cleared.

### Fewer state updates

Values that jitter are not written on every small change, so triggers, SQL logging and the event log stay quiet:

| State | Written when |
|---|---|
| power, apparentPower, current, currentN, powerFactor, frequency | changed by more than x% and more than the noise (1 W, 0.01 A, 0.05, 0.1 Hz), or 5 minutes since the last write |
| voltage | changed by more than 5% and more than 1 V, or 5 minutes since the last write |
| nearest..., objectPositions (presence) | the number of persons changed, a person moved more than 0.5 m, or 5 minutes since the last write; never faster than the update time set in the device edit |
| illumination | at most every 2 minutes |
| zones | at most every minute |
| numObjects (presence) | at most every 10 seconds |
| WiFi_rssi | at most every 5 minutes |
| lastMessageFromDevice | at most every minute |

x% is set in the plugin config, "Update analog states ...", default 3%. "off" writes every analog change. Daily statistics of these values use the written values.

### Actions from Indigo

| Device | Turn on / off / toggle | Brightness: set, brighten, dim | Color | Other |
|---|---|---|---|---|
| Relays and plugs | yes | – | – | – |
| Dimmers | yes | yes | – | – |
| Color lights, bulbs | yes | yes | yes (Gen1 also white temperature) | – |
| Covers (Gen2+) | on = open, off = close | set position | – | – |
| Shelly 2.5 roller | on = open, off = close | set position | – | stop, calibrate, move for x seconds (menu) |
| TRV | – | – | – | target temperature, schedule, boost … (menu *Set on device: thermostat (TRV) values*) |
| Gas | – | – | – | self test, mute / unmute (menu) |
| EV charger | on = start, off = stop charging | – | – | max current, energy / time limit, daily time window, charger settings (actions and menu) |

Sensors, energy meters, inputs and alarms are read-only. Every action is followed by an immediate status request, so Indigo shows the real result.

## Menu items

Plugins → shellyDirect:

| Menu item | What it does |
|---|---|
| Start Shelly device discovery Process | scans one IP number ("to" empty) or a range and creates the devices it finds |
| Request Status from Shelly Device | asks a device for its settings and status now |
| Set on device: MQTT server = plugin broker (gen1 + gen2) | sets MQTT on the device to the built-in broker |
| Set on device: action URLs + settings (gen1), actions (presence) | writes the action URLs and device settings to Gen1 devices again; sets the actions of the Presence Gen4 |
| Set on device: gas alarm (self test, mute) | Shelly Gas: start self test, mute or un-mute the current alarm |
| Set on device: thermostat (TRV) values | TRV: target temperature, schedule, boost … |
| EV charger: start / stop / max current / limits | start / stop, max current, limits, auto start, load balancing, all on one page |
| EV charger: one setting / daily time window | daily charging window (24 h) or one charger setting |
| Manage roller device (shelly-25 roller) | Shelly 2.5 in roller mode: go to position, move for xx secs, stop, start calibration |
| Print emeter data to logfile | energy meter data of a device |
| (Un) ignore IP numbers | stop or allow messages and device creation for an IP number |
| Print Shelly dev info to logfile | plugin-side info for one or all devices |
| Print help to logfile | short help |

## Troubleshooting

- **A switch or button press shows up late (Gen1):** the action URLs are missing. Check the API version setting, then run *Set on device: action URLs + settings (gen1), actions (presence)*.
- **A Gen2+ device updates only every few minutes:** check its `wsSubscription` state (websocket) or `mqttConnection` state. Battery devices need MQTT.
- **"Could not get time … no internet connection" in a Gen1 device's web page:** the page asks Shelly's cloud for a timezone list, and the cloud now refuses that request. The device itself is fine.
- **SQL Logger errors for a device:** reload the plugin, delete that device's `device_history_<id>` table, and let it be recreated.
- **Something else:** turn on the matching debug area in the plugin config. The log is in `…/Logs/com.karlwachs.shellyDirect/plugin.log`.

## Changelog

Changes per version are listed in [`Contents/changelist.txt`](Contents/changelist.txt), newest first.
