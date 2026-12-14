# airRoaster

ESP32-based controller for a hot-air coffee roaster. Controls a heating element and fan independently via two [RBDimmer DimmerLink](https://www.rbdimmer.com/docs/dimmerlink-I2CCommunication) I2C AC dimmers, with a WebSocket interface for remote control and an OLED display for local status.

---

## Hardware

| Component | Details |
|-----------|---------|
| MCU | ESP32-S3 Feather with 4MB Flash 2MB PSRAM, https://www.adafruit.com/product/5477 (any ESP32 variant with I2C and WiFi) |
| Display | FeatherWing OLED - 128x64 OLED, https://www.adafruit.com/product/4650 (SH1107 64×128 OLED), I2C address `0x3C` |
| Dimmer interface | RBDimmer DimmerLink ([overview](https://www.rbdimmer.com/docs/dimmerlink-overview), [I2C protocol](https://www.rbdimmer.com/docs/dimmerlink-I2CCommunication)), I2C address heat: `0x51`; fan: `0x52`. Curve is set to RMS (mode `1`) at startup; switchable at runtime with the `CURVE` command. |
| Dimmers |Dimmers purchased from RobotDyn Official Store on AliExpress. "Dimmer AC module High Power for 40A 600V High Load, 1 Channel, 3.3V/5V logic"; "Dimmer AC module for 16A/24A 600V High Load, 1 Channel, 3.3V/5V logic with current load control" |
| RTD amplifiers (BT/ET) | 2× MAX31865, https://www.adafruit.com/product/3648 (PT1000 version, 4.3 kΩ reference), on the shared SPI bus. BT (bean) probe on CS `GPIO 10`, 4-wire PT1000; ET board on CS `GPIO 9` has no probe yet (`RTD_ET_ENABLED 0`, channel reads 0.0). Driven register-direct in continuous auto-convert mode via `max31865_direct.h`, not the Adafruit library — see [Dependencies](#dependencies) for why, and `hardware/emi.md` for the RTD noise/fault history. |
| Thermocouple amplifier (IN) | MAX31855, https://www.adafruit.com/product/269, K-type inlet probe, on the shared SPI bus (CS `GPIO 8`). Read via the Adafruit library (non-blocking, free-running conversions). Its cold-junction temperature is a selectable ambient source for Artisan's `AT` channel (`AMB SRC CJ`). |
| Heater | from sdm2020_tools on eBay and listed as "1 set 230V 3600W 132.387 Heating Element & mica casing for hot air blower guns". Its power in my use is a little higher because I use 240V.|
| Blower | Ametek 116392-00 |

---

## Configuration

### WiFi credentials

Copy the credentials template and fill in your network details. This file is gitignored and should never be committed.

```
cp secrets.h.example secrets.h   # edit WIFI_SSID and WIFI_PASS
```

If `secrets.h.example` does not exist yet, create `secrets.h` manually:

```cpp
#pragma once
#define WIFI_SSID   "your_ssid"
#define WIFI_PASS   "your_password"
// Optional: dedicated password for over-the-air updates.
// If omitted, OTA authentication falls back to WIFI_PASS (never unauthenticated).
#define OTA_PASS    "your_ota_password"
// Optional: shared secret for WebSocket command authentication (see
// README § Command authentication). Omitted or empty, auth is fully disabled.
#define AUTH_KEY    "your_command_auth_secret"
```

### Compile-time constants

| Constant | Default | Description |
|----------|---------|-------------|
| `DUTY_STEP` | `1` | Increment/decrement step for UP/DOWN commands (%) — single percent; the fan responds over a narrow band |
| `WS_PORT` | `81` | WebSocket server port |
| `DL_INIT_RETRY_DELAY_MS` | `500` | Delay between DimmerLink ready-check retries at startup (ms) |
| `IL_FAN_MIN_DFLT` | `48` | Default fan level below which heat is always 0 (runtime-set via `IL`, NVS-persisted) |
| `IL_FAN_FULL_DFLT` | `55` | Default fan level at or above which heat is fully unrestricted (soft mode) |
| `IL_HEAT_AT_MIN_DFLT` | `30` | Default heat cap (%) when fan is exactly at the fan minimum (soft mode) |
| `WDT_TIMEOUT_MS` | `8000` | Task watchdog: panic→reset if the loop hangs this long |
| `INLET_PV_STALE_MS` | `3000` | Closed loop / tune failsafe if the inlet reading is older than this |
| `INLET_TRIM_MAX_C` | `80` | Bound on the `INLET TRIM` offset (°C, symmetric) |
| `INLET_TRIM_STALE_MS` | `15000` | No `INLET TRIM` for this long → ramp the trim out |
| `INLET_TRIM_DECAY_CPS` | `2` | Rate the stale trim ramps toward 0 (°C/s) |
| `INLET_OVERTEMP_C` | `350` | Closed loop failsafe above this inlet temperature (°C) — overshoot margin above the 300 °C setpoint max |
| `COOL_FAN_OFF_C` | `70` | Cooldown guard: the fan may stop only after the inlet stays below this (°C) — see [Cooldown guard](#cooldown-guard) |
| `COOL_DWELL_S_DFLT` | `30` | Default dwell (s) the inlet must stay below `COOL_FAN_OFF_C` before a deferred fan level is applied (runtime-set via `COOL DWELL`, NVS-persisted) |
| `COOL_FAN_MIN_DFLT` | `50` | Default fan level enforced while cooling down (runtime-set via `COOL MIN`, NVS-persisted) |
| `WIFI_CONNECT_TIMEOUT_MS` | `15000` | Boot-time WiFi wait; the roaster starts without network after this |
| `TELEM_PERIOD_MS` | `1000` | Telemetry push cadence (runtime-adjustable via `TELEM`) |
| `OTA_HOSTNAME` | `airroaster` | mDNS name the OTA updater answers to (`airroaster.local`) |

---

## Over-the-air firmware updates

After the first USB flash, updates can be pushed over WiFi:

```
./verify.sh ota              # push to airroaster.local
./verify.sh ota 192.168.1.42 # or by IP (shown on the OLED)
```

Uses [ArduinoOTA](https://docs.espressif.com/projects/arduino-esp32/en/latest/ota_web_update.html)
(part of the ESP32 core — no new dependencies), authenticated with `OTA_PASS`
(falling back to `WIFI_PASS`). **Set a dedicated random `OTA_PASS`** — the
fallback means the OTA credential is the WiFi password, which everyone on the
WLAN knows by definition, i.e. anyone on the network could push firmware:

```
python3 tools/auth_key.py ota    # 64-hex CSPRNG OTA_PASS into secrets.h
./verify.sh upload               # first flash after a change must be USB —
                                 # the device still expects the old password
```

`./verify.sh ota` reads `OTA_PASS` from `secrets.h` automatically thereafter.
The build uses the TinyUF2 **OTA** partition
scheme: two 1408 KB app slots — the update writes to the inactive slot and the
device reboots into it. NVS (persisted tunings and interlock config) is
untouched by updates.

**The updater is only serviced while the roaster is idle** — manual mode with
heat at 0 (the fan may run). A push attempted mid-roast times out on the host
and the roast is unaffected. This is deliberate: the flash write blocks the
main loop, and with it the interlock and sensor failsafes, for its ~15 s
duration, which must never happen with the heater energized. When an update
starts, the heater is additionally forced to 0 at the dimmer and the task
watchdog is detached for the write (re-armed if the update fails). Progress is
shown on the OLED.

Caveats:

- **The first flash after adopting this partition scheme must be over USB**
  (`./verify.sh upload`) — the partition table itself cannot be rewritten over
  the air.
- A bad-but-bootable image sticks (the core has no automatic rollback); USB
  reflash is the recovery path. This is an inconvenience, not a hazard — boot
  always forces heat to 0 before anything else runs.

---

## Startup sequence

1. Task watchdog armed (8 s, panic→reset — safe because of step 4)
2. Display and I2C bus initialize
3. Both DimmerLink devices initialize — retried up to 3 times each (`DL_INIT_RETRY_DELAY_MS` apart); failures are logged. Dimmer init happens before WiFi to avoid missing the ready window at power-on.
4. **Boot dimmer sync**: heat is forced to `0`, and the fan level is restored from an RTC no-init RAM shadow (magic + checksum validated) — after an MCU-only reset (crash / watchdog / OTA reboot) the dimmers keep running at their last levels, so a hot roaster keeps its cooling airflow while the heater is killed. After a true power-on the shadow is invalid and the fan defaults to 0, matching the also-unpowered fan module. (The fan is deliberately *not* read back from the module: DimmerLink register reads are unreliable while a module is firing — see [hardware/emi.md](hardware/emi.md).)
5. Sensors initialize (MAX31865s enter continuous conversion with on-chip fault thresholds armed)
6. ESP32 connects to WiFi — bounded wait (15 s), then boot proceeds regardless; the link is watched and reconnected from the main loop. The roaster is fully operable over serial with no network.
7. OTA updater starts (deferred until the link is up if WiFi was down at boot)
8. WebSocket server starts on port `81`
9. IP address is shown on the display

---

## Interfaces

### Dashboard ([dashboard.html](dashboard.html))

A single self-contained HTML file at the repo root — no build step, no
dependencies, works opened straight from `file://`. It is the commissioning
and tuning console: it connects to the device's WebSocket (below) and every
button simply sends one of the plain-text commands documented in the next
section, so anything the dashboard does can also be typed by hand.

- **Connection bar** — device IP and auth key (remembered in the browser),
  connect/disconnect with optional auto-reconnect, link indicator, and
  always-visible safety actions: `HEAT 0`, `INLET HOLD` (sends `INLET OFF`, which
  holds heat at its current level), `TUNE ABORT`. The Setpoint panel's **OFF** sends
  `INLET 0` (heat to 0); its **hold** sends `INLET OFF`.
- **Status** — mode badge (manual / inlet / tune), heat bar showing the
  applied level against the requested level (so an interlock cap is visible at
  a glance), fan bar, interlock state, and cooldown-guard state (whether the
  fan is being held with a release pending).
- **Temperatures** — large IN / BT / ET readouts with per-channel fault
  badges, current setpoint, the MAX31855 cold-junction temperature, and the
  age of the last telemetry frame.
- **Inlet control chart** — rolling strip chart of IN, SV, and BT against
  heat/fan % , fed by the telemetry push; selectable window (1–60 min), pause,
  BT toggle, CSV export of the buffer.
- **Setpoint / Manual** — engage or release the closed loop; set the base
  setpoint and the [outer-loop trim](#base--trim-inlet-trim) separately, with a
  `base + trim = SV` readout that follows the status push; direct heat and fan
  entry with fan presets and ±1 % nudges.
- **Tuning panels** — PID editor (prefilled from device reports); feedforward
  (read/set the four map coefficients, one-point `TRIM`, on/off); step test
  (start `TUNE`, then apply the tight or conservative gain suggestion); and
  **FF step cal**, a client-side calibration that measures the fan slope from a
  fan step while
  the loop holds (the preferred method — see
  [Feedforward](#feedforward-airflow-compensation)).
- **Interlock** — hard/soft mode and the three limits, read/set live
  (NVS-persisted on the device).
- **Cooldown** — arm/disarm the [cooldown guard](#cooldown-guard) and read/set
  the enforced cooldown fan minimum and release dwell (NVS-persisted on the
  device); shows the hold state and release criteria, prefilled from the
  `cool` report on connect.
- **Curves** — runtime dimmer-curve selection per channel, with an indicator
  for whether the heat power map is active.
- **Ambient** — select the ambient source reported to Artisan (cold-start
  memory / cold junction / manual) and enter a manual value in °F (default) or
  °C — converted to °C before sending; see
  [Ambient temperature](#ambient-temperature-at).
- **Auth** — the device's connect-time challenge is answered automatically
  from the connection-bar key; read/set the enforcement mode — see
  [Command authentication](#command-authentication). A badge beside the
  connection status shows the session state at a glance: `authed · <mode>`
  (green), `not authed` (red), `auth off`, or — when the device never answers
  `AUTH` at all — a "no reply" warning, which means the firmware predates
  v0.18.
- **Console + log** — free-form command line, every message timestamped into
  a capped capture buffer with per-class show/hide (telemetry hidden by
  default) and free-text filtering, **Save log** to a file. The device keeps
  only 8 error-log entries in RAM, so this buffer is the durable record; the
  dashboard requests `LOG` on connect.
- **Commissioning sequence** — a collapsible guided checklist from first
  flash through step-test, gain apply, feedforward calibration, and
  closed-loop verification (see [Commissioning](#commissioning)).

### WebSocket (`ws://<device-ip>:81`)

The controller speaks two protocols on the same connection:

#### Artisan protocol (request/response)

Artisan polls the device on its sample interval. The controller responds with the current temperature readings.

**Request** (sent by Artisan):
```json
{"command": "getData", "id": 12345, "machine": 0}
```

**Response** (sent by controller):
```json
{"id": 12345, "data": {"BT": 195.3, "ET": 210.0, "IN": 182.4, "AT": 21.9}}
```

`BT` is the bean RTD (MAX31865, read register-direct in continuous mode — see
`max31865_direct.h`), `IN` is the inlet thermocouple (MAX31855). `ET` reads
`0.0` until a second RTD probe is wired and `RTD_ET_ENABLED` is set to `1`.
During a sensor fault a channel holds its last good value rather than dropping
to 0 (see [hardware/emi.md](hardware/emi.md)); anything closing a loop on a
reading also checks its freshness. `AT` is the ambient temperature (°C) from
the source selected with the `AMB` command — see
[Ambient temperature](#ambient-temperature-at) for how Artisan consumes it.

#### Plain-text commands

Artisan sliders and any other client send plain-text commands. Token delimiters are space, comma, semicolon, or equals sign. Commands are case-insensitive.

| Command | Example | Description |
|---------|---------|-------------|
| `OT1 <value>` | `OT1 60` | Set heat level, 0–100% **of max power** (power-linearized — see below) |
| `OT1 UP` | `OT1 UP` | Increase heat by `DUTY_STEP` |
| `OT1 DOWN` | `OT1 DOWN` | Decrease heat by `DUTY_STEP` |
| `OT2 <value>` | `OT2 50` | Set fan level (0–100%). A level below the cooldown fan minimum while the inlet is ≥ 70 °C is **deferred**, not obeyed — see [Cooldown guard](#cooldown-guard) |
| `OT2 UP` | `OT2 UP` | Increase fan by `DUTY_STEP` |
| `OT2 DOWN` | `OT2 DOWN` | Decrease fan by `DUTY_STEP` |
| `INLET <degC>` | `INLET 165` | Set the **base** inlet setpoint and engage closed-loop control (see [Inlet temperature control](#inlet-temperature-control)) |
| `INLET 0` | `INLET 0` | No setpoint: disengage closed-loop control and set heat to 0 (cooldown) |
| `INLET OFF` | `INLET OFF` | Disengage closed-loop control; heat holds at its current level |
| `INLET TRIM <degC>` | `INLET TRIM 12.5` | Set the outer-loop **trim** added to the base setpoint (±80 °C); see [Base + trim](#base--trim-inlet-trim) |
| `INLET TRIM` | `INLET TRIM` | Report the base, the trim, and the effective setpoint (`inlet` push message) |
| `PID` | `PID` | Report current PID gains, setpoint, and mode |
| `PID <kp ki kd>` | `PID 1.5 0.05 0` | Set PID gains live (for manual tuning) |
| `TUNE` | `TUNE` | Run an open-loop step test and suggest PI gains (see [Tuning](#tuning)) |
| `TUNE <pct>` | `TUNE 20` | Step test with a specific heat step (% points) |
| `TUNE ABORT` | `TUNE ABORT` | Cancel a running step test |
| `TUNE APPLY` | `TUNE APPLY` | Apply the last test's "tight" suggested gains |
| `FF` | `FF` | Report the feedforward map, its current value and its fan slope (see [Feedforward](#feedforward-airflow-compensation)) |
| `FF SET <c0> <cfan> <csv> <cfansv>` | `FF SET 69.87 -0.857 -0.5101 1.1423` | Install a whole map (and enable it) |
| `FF SLOPE <%/fan-unit>` | `FF SLOPE 1.42` | Rescale the fan dependence to a measured fan slope, holding the current operating point |
| `FF TRIM` | `FF TRIM` | Shift the intercept so the map matches the heat the loop is applying now (offset only) |
| `FF ON` / `FF OFF` | `FF OFF` | Enable / disable the feedforward term |
| `STAT` | `STAT` | Report and reset the load counters: worst control-step late-fire and worst single loop pass (µs). Also carries the setpoint split (`inBase`, `inTrim`, `inSV`) |
| `TELEM <ms>` | `TELEM 500` | Set the telemetry push period (100–10000 ms); `TELEM OFF` disables; `TELEM` reports |
| `IL` | `IL` | Report interlock mode, limits, and current heat cap (`il` push message) |
| `IL HARD` / `IL SOFT` | `IL SOFT` | Set the interlock mode explicitly (see [Fan interlock](#fan-interlock)) |
| `IL <fanMin> <fanFull> <heatAtMin>` | `IL 48 55 30` | Set the interlock limits; validated (`1 ≤ fanMin ≤ fanFull ≤ 100`, `heatAtMin ≤ 100`), applied immediately, NVS-persisted |
| `COOL` | `COOL` | Report the cooldown guard state (`cool` push message) |
| `COOL MIN <level>` | `COOL MIN 50` | Set the fan level enforced while cooling down (1–100; 0 is rejected — it would defeat the guard). Applied immediately to a held fan, NVS-persisted |
| `COOL DWELL <s>` | `COOL DWELL 90` | Set the release dwell (1–3600 s, NVS-persisted): how long the inlet must stay below 70 °C before the fan releases. Size it to outlast soak-back or the guard will cycle the fan |
| `COOL ON` / `COOL OFF` | `COOL OFF` | Arm / disarm the cooldown guard. `OFF` releases any deferred fan level immediately (operator escape hatch, e.g. an inlet sensor stuck hot). Runtime-only — every reboot re-arms |
| `AMB` | `AMB` | Report the ambient state (`amb` push message): source, the value reported to Artisan, cold-start capture, cold junction, manual value |
| `AMB SRC COLD\|CJ\|MANUAL` | `AMB SRC CJ` | Select the ambient source reported to Artisan as `AT` (NVS-persisted): the cold-start capture (default), the live MAX31855 cold junction, or the manual value — see [Ambient temperature](#ambient-temperature-at) |
| `AMB <degC>` | `AMB 22.5` | Set the manual ambient value (−40…60 °C) and switch the source to manual, NVS-persisted. Always °C — the dashboard's °F entry converts before sending |
| `CURVE` | `CURVE` | Report both dimmer curve modes (`curve` push message) |
| `CURVE HEAT\|FAN <0-2>` | `CURVE FAN 0` | Set a channel's dimmer curve: 0=linear, 1=rms, 2=log. Runtime-only — reboot restores RMS |
| `DLRESET HEAT\|FAN` | `DLRESET FAN` | Soft-reset a stuck dimmer module. **The module output goes to full for ~3–4 s during the reset** — `DLRESET HEAT` is refused unless the fan is at or above the interlock minimum |
| `AUTH` | `AUTH` | Report auth state: key presence, enforcement mode, whether this connection is authenticated (`auth` push) — see [Command authentication](#command-authentication) |
| `AUTH <hex>` | `AUTH 98ab…031c` | Answer the connect-time challenge: `HMAC-SHA256(AUTH_KEY, nonce-hex)`, hex-encoded |
| `AUTH MODE OFF\|CONFIG\|FULL` | `AUTH MODE FULL` | Set the enforcement tier (NVS-persisted). Always requires an authenticated connection when a key exists |
| `LOG` | `LOG` | Retrieve the error log (sent only to requesting client) |

> **Changed in v0.10.0:** bare `IL` used to *toggle* the mode; it now reports.
> A toggle desyncs against a stateful dashboard — use `IL HARD` / `IL SOFT`.

Numeric arguments are validated strictly: an invalid value (e.g. `OT1 x`) is
rejected with an `error` push back to the sender — never coerced to `0`.

**Heat is power-linearized** (v0.11.0): on the RMS curve the dimmer level maps
linearly to V<sub>rms</sub>, so heater power would go as level². Commanded heat
passes through a √ map at the hardware write, making **heat % proportional to
watts** — constant plant gain for the PID across the range, and the
feedforward's heat ∝ power assumption holds. The map is active only while the
heat curve is RMS (`CURVE` reports `heatPowerMap`). Gains identified before
v0.11.0 are in raw dimmer units — **re-run `TUNE`**; the feedforward map has
been re-measured since (v0.20.0) and ships with the result.

> **Quantization note.** The map's slope falls below 1 above ~25% power, so
> some adjacent heat commands collapse to the same dimmer level (~2:1 near full
> scale: `OT1 96` and `OT1 97` both drive level 98). This is the hardware's
> true power resolution made visible, not a loss from the map — the DimmerLink
> has 101 discrete V<sub>rms</sub> steps, and P ∝ V² means one step near full
> scale spans ~2% of max power however it is commanded. In closed loop
> (`INLET`, the normal mode) it is immaterial: the integrator dithers between
> adjacent levels, so *average* power resolves finer than one step.

Sending `OT1 <value>` (manual heat) at any time is an **instant override**: it
drops the controller out of closed-loop mode and applies the manual level.

All unsolicited messages use Artisan's push message envelope so any client can use a consistent format:

**Status broadcast** (sent to all clients on any state change, and to new clients on connect):

```json
{"pushMessage": "status", "data": {"heat": 60, "heatReq": 60, "fan": 50, "ilCap": 100, "ilSoft": false, "mode": "manual", "inSV": 0.0, "inBase": 0.0, "inTrim": 0.0, "cool": false}}
```

| `data` field | Description |
|-------|-------------|
| `heat` | Actual heat level applied to the dimmer (%) |
| `heatReq` | Requested heat level before interlock (%) |
| `fan` | Fan level (%) |
| `ilCap` | Current heat ceiling imposed by the interlock (0–100%); `0` means heat is fully blocked, `100` means unrestricted |
| `ilSoft` | `true` if soft (linear) interlock mode is active; `false` for hard (binary) mode |
| `mode` | `"manual"` (heat set directly by `OT1`), `"inlet"` (heat modulated by the closed loop), or `"tune"` (a step test is running) |
| `inSV` | **Effective** inlet setpoint (°C) in use when `mode` is `"inlet"` — i.e. `clamp(inBase + inTrim)` |
| `inBase` | Base setpoint (°C) as last set by `INLET <degC>` (see [Base + trim](#base--trim-inlet-trim)) |
| `inTrim` | Outer-loop trim (°C) as last set by `INLET TRIM <degC>`; 0 unless a client is driving it |
| `cool` | `true` while the cooldown guard is holding the fan up with a deferred level pending (see [Cooldown guard](#cooldown-guard)) |

**Telemetry broadcast** (periodic, default 1 Hz, 2 Hz during a tune — the
dashboard's data feed; `TELEM <ms>|OFF` adjusts):

```json
{"pushMessage": "telem", "data": {"t": 123456, "IN": 182.4, "BT": 165.1, "ET": 0.0,
  "cj": 27.3, "amb": 21.9,
  "sv": 185.0, "heat": 42, "heatReq": 42, "fan": 57, "ilCap": 100, "mode": "inlet",
  "p": 3.9, "i": 35.2, "d": 0.0, "ff": 0.0, "fltIN": 0, "fltBT": 0}}
```

`t` is device millis; `cj` is the MAX31855 cold-junction (board/enclosure)
temperature and `amb` the ambient value currently reported to Artisan (see the
`AMB` command); `p`/`i`/`d`/`ff` are the last control-step term values
(meaningful in `inlet` mode); `fltIN`/`fltBT` flag a channel currently in the
debounced-fault state (its value is held, not live).

**Error broadcast** (sent to all clients when an error is logged):

```json
{"pushMessage": "error", "data": "DimmerLink 0x51 ERR_PARAM (0xFE)"}
```

**Log response** (sent only to the client that sent `LOG`):

```json
{"pushMessage": "log", "data": "DimmerLink 0x52 not ready after 3 tries"}
{"pushMessage": "log", "data": "no errors"}
```

### Serial (115200 baud)

Accepts the same command set as WebSocket, terminated by newline. Maximum command length is 32 bytes. `LOG` prints the error log to Serial, one entry per line prefixed with `[LOG]`.

---

## Command authentication

The WebSocket drives a heating element, so from v0.18.0 the command surface
can require clients to prove a shared secret. **With no `AUTH_KEY` in
`secrets.h` the feature is entirely off** and the device behaves exactly as
before — nothing about a keyless build changes.

**Session model.** On connect the device pushes a challenge
(`{"pushMessage":"auth","data":{"nonce":"<32 hex>","mode":"…"}}`). The client
answers `AUTH <hex>` where `<hex>` = `HMAC-SHA256(AUTH_KEY, nonce)` — the MAC
is computed over the nonce's ASCII hex string exactly as received, keyed with
the raw `AUTH_KEY` bytes, sent hex-encoded. On a match that **connection** is
trusted until it drops. Every failed attempt burns the nonce (a fresh
challenge is pushed); after 5 failures the connection must re-open. Serial is
physically local and always trusted.

**Enforcement tiers** (`AUTH MODE`, NVS-persisted). A keyed build's first
boot defaults to `CONFIG` — guardrails locked, Artisan still direct; an
explicit `AUTH MODE` choice persists and overrides the default thereafter:

| Mode | Requires auth | Stays open |
|------|---------------|------------|
| `OFF` | nothing | everything (the power-on state of a keyless device) |
| `CONFIG` | safety/config mutations: `PID`, `FF`, `IL`, `COOL MIN/DWELL/OFF`, `CURVE`, `DLRESET`, `AMB`, `TUNE` start/apply, `AUTH MODE` | the roast-driving set (`OT1`, `OT2`, `INLET`) — Artisan connects directly |
| `FULL` | every mutation | reads + the safe subset — Artisan connects through the proxy |

**The safe subset is always open, in every mode** (operator requirement): all
reads (`LOG`, `STAT`, `TELEM`, bare `PID`/`FF`/`IL`/`COOL`/`CURVE`/`AMB`,
`getData`) plus the safety-*increasing* commands `OT1 0`, `INLET OFF`,
`INLET 0`, `COOL ON`, and `TUNE ABORT`. Any device on the network can stop the
roaster; none can start it. **`INLET TRIM` is *not* in that subset — no form
of it, `INLET TRIM 0` included**: the trim can be negative, so removing it
*raises* the setpoint, which makes it a driving command however it looks.
`AUTH MODE` itself always requires auth when a key exists, so enforcement can
be raised but never lowered by an unkeyed client.

**Key management** (`tools/auth_key.py`, no dependencies). The secret lives in
one place — `#define AUTH_KEY` in the gitignored `secrets.h` — and every other
holder is fed from it:

```
python3 tools/auth_key.py generate     # 32-byte CSPRNG key into secrets.h
./verify.sh upload                     # compile it into the device (USB)
```

`generate` refuses to replace an existing key unless given `--rotate` (a key
change locks out every client until updated). `show` prints the key for
pasting into the dashboard; `hmac <nonce>` computes a challenge response for
manual testing. Rotation = `generate --rotate` + reflash + re-paste in the
dashboard; the proxy picks the new key up from `secrets.h` by itself. Prefer
USB over OTA for the key-changing flash: the OTA image (key included) crosses
the LAN unencrypted. There is one shared key — no per-client identity — so
revoking a single client means rotating everything. If the key is ever lost,
serial still works and reflashing with an empty `AUTH_KEY` disables auth.

**Clients.**
- **Dashboard** — enter the key in the connection bar (`auth_key.py show`);
  the challenge is answered automatically (Web Crypto, which requires the
  page be opened from `file://` or `localhost`). The Auth panel reads/sets
  the mode. The key is remembered in browser localStorage — don't reuse a
  valuable password.
- **Artisan** — cannot authenticate itself (plain `ws://`, no auth support).
  In `CONFIG` mode it connects directly and drives sliders as always. In
  `FULL` mode, run the signing proxy on the operator's machine and point
  Artisan's WebSocket Host at `127.0.0.1`, port `8181`:

  ```
  pip install websockets
  python3 tools/roaster_proxy.py --roaster <device-ip>
  ```

  The proxy reads the key from the repo's `secrets.h` automatically
  (override with `--key` / `--key-file` / `AIRROASTER_KEY`, in that order).

  The proxy answers the device's challenge and relays everything else
  untouched; against a keyless device it degrades to a transparent pipe. One
  upstream connection is opened per Artisan connection, so Artisan's own
  reconnect logic drives the proxy's reconnects.

**Threat model honesty.** This authenticates *connections*, not messages: it
stops unauthorized clients from issuing commands, which is the LAN exposure
that matters here. It does not defend against an adversary who can inject
into an established TCP stream or read traffic (the key itself is never on
the wire, but commands are) — that adversary calls for TLS, which Artisan
cannot speak anyway. Physical serial access remains fully trusted.

---

## Fan interlock

The interlock prevents the heating element from running without adequate airflow. It is always active and has two modes, set with `IL HARD` / `IL SOFT` (default: hard).

The mode **and** the three limits are runtime-configurable — from the dashboard's Interlock panel or directly with `IL <fanMin> <fanFull> <heatAtMin>` — and persist in NVS like the controller tunings (the compile-time `*_DFLT` constants are only the first-boot defaults). Values are validated on set *and* on load; inconsistent NVS data falls back to the defaults rather than a weaker interlock.

### Hard mode (default)

Binary cutoff: heat is forced to `0` when `fan < fanMin`, and fully unrestricted otherwise.

### Soft mode

Linear ramp between two breakpoints (shown with the default limits):

| Fan level | Heat cap |
|-----------|----------|
| `< fanMin` (48) | 0% (blocked) |
| `fanMin` (48) | `heatAtMin` (30%) |
| `fanFull` (55) | 100% (unrestricted) |
| `> fanFull` | 100% |

Between `fanMin` and `fanFull` the cap is interpolated linearly, so heat scales with airflow rather than snapping on at a threshold.

In both modes:
- `heatReq` tracks what the user commanded
- `heat` reflects what is actually applied after capping
- Heat adjusts automatically whenever the fan level changes
- The interlock is re-evaluated every loop iteration

---

## Cooldown guard

The interlock stops heat without airflow; the cooldown guard is its mirror —
it stops the **airflow from quitting while the roaster is still hot**. It is
armed by default and enforces minimum fan-shutdown criteria: the fan may stop
only once the inlet has stayed below `COOL_FAN_OFF_C` (70 °C) for the release
dwell (`COOL DWELL`, default 30 s, NVS-persisted) on fresh sensor readings,
with the heater off. Size the dwell to outlast the roaster's soak-back — after
the fan stops, heat stored in the element and body re-warms the stagnant inlet
air, and a too-short dwell releases early and cycles the fan (observed on
hardware at 30 s: two re-enforce cycles after the first release).

**Deferred fan-off.** An `OT2` command below the cooldown fan minimum
(`COOL MIN`, default 50, NVS-persisted) while the inlet is at or above 70 °C
is deferred, not obeyed: the fan holds at the minimum, the sender gets an
`error` push explaining the hold, and the requested level applies itself
automatically once the criteria are met (a `cool` push and status update
announce the release). So the normal end-of-roast sequence is simply
`INLET 0` (heat off) then `OT2 0` — the firmware runs the cooldown and stops
the fan when it is actually safe to.

**Autonomous enforcement.** If the roaster is hot with the fan below the
minimum — a hot boot where the RTC fan shadow was lost, or inlet soak-back
after the fan was released — the guard forces the fan up to the cooldown
minimum on its own (logged), and in manual mode zeroes the requested heat so
the raised fan cannot silently un-block a previously interlock-capped heat
level. If the
temperature rebounds past 70 °C after a release, enforcement kicks the fan
back on: "below 70 °C" must genuinely *hold*.

**Fail safety and the escape hatch.** Decisions use the hold-last-good inlet
value, so a sensor that dies while hot keeps the fan running; the release
additionally requires readings fresher than `INLET_PV_STALE_MS`. If that ever
strands the fan on (e.g. an inlet sensor stuck at a hot reading), `COOL OFF`
disarms the guard and applies the deferred level immediately. The disarm is
runtime-only — every reboot re-arms the guard. `COOL` reports the guard state
at any time; the OLED shows `Cool: fan held` while a release is pending and
`Cool guard OFF` while disarmed.

---

## Inlet temperature control

The controller can hold a target **inlet** temperature itself, closing the loop
on-device instead of relying on Artisan's 1 Hz command cycle. This is a
switchable mode layered on top of manual heat control.

### Modes

| Mode | How heat is set |
|------|-----------------|
| `manual` (default) | Heat is whatever `OT1` last commanded |
| `inlet` | Heat is modulated by a PI(D) loop to hold the inlet setpoint |

- `INLET <degC>` engages `inlet` mode (bumpless — no heat step on engage) and
  sets the **base** setpoint. Sending `INLET` again just retargets and keeps
  the integrator, so a gradually-changing setpoint during a roast (e.g. driven
  from an Artisan background profile) does not reset the loop.
- `INLET 0` (or any setpoint ≤ 0) means "no setpoint": returns to `manual`
  with heat 0. A heater cannot track 0 °C, and Artisan's SV slider parks at 0
  at the end of a background playback — treating that as a target would leave
  the loop railed with heat pinned at 0.
- `INLET OFF` returns to `manual`, holding heat at its current level.
- `OT1 <value>` is an instant manual override (drops back to `manual`).

#### Base + trim (`INLET TRIM`)

The setpoint the loop holds is the sum of **two independently commanded
numbers**, so an outer loop can hand the firmware a planned trajectory and a
correction on it separately:

```
INLET <degC>        sets the base   (unchanged command, unchanged semantics)
INLET TRIM <degC>   sets the trim   (±80 °C, INLET_TRIM_MAX_C)
INLET TRIM          reports base, trim, and the effective setpoint
effective SV = clamp(base + trim, INLET_SV_MIN_C, INLET_SV_MAX_C)
```

Why: driven as an *absolute* setpoint, an outer loop's integrator has to supply
the whole operating point, so it ramps for the entire roast and leaves a
standing tracking error behind it. With a precomputed inlet schedule replayed
open-loop as the base, the outer loop only has to trim — the operating point is
feedforward and the integrator sits still. Artisan can drive the two on
separate custom-event sliders (background event playback is per event type),
which is what makes the split worth having on the device rather than in the
client's arithmetic.

Everything downstream of the setpoint sees only the effective value: the
control law, the feedforward, the OLED, the `getData` `SV` node, and the `inSV`
status field are unchanged. `inBase` and `inTrim` are additional status fields
(also carried by `STAT` and the `INLET TRIM` report).

- The trim **does not engage the loop** and does not touch the integrator — it
  is half a setpoint, not a mode. Sent in `manual` it just parks a value the
  next `INLET` will pick up.
- The trim **returns to 0** on `INLET OFF`, on `INLET 0` (or any base ≤ 0), on
  an inlet failsafe, on entry to `tune` mode, and at boot. A stale trim is a
  stuck heat offset, so it is never carried across a disengage.
- **Staleness ramp.** In `inlet` mode, a trim not refreshed for
  `INLET_TRIM_STALE_MS` (15 s, against a ~1 Hz outer loop) is ramped toward 0
  at `INLET_TRIM_DECAY_CPS` (2 °C/s) and logged once. The base keeps running,
  so a dead outer loop degrades the roaster to **open-loop feedforward**, not
  to no heat — that is the intended degraded mode, and it is why the ramp is
  gentle rather than a snap. It is *not* the same as a safe direction: the trim
  may be negative, in which case decaying it raises the effective setpoint.
  What bounds that is the setpoint clamp and the failsafes below, not the sign
  of the decay. **Staleness of the *base* is deliberately not handled** — the
  firmware has always held the last `INLET` indefinitely, and changing that is
  a separate roast-safety decision.
- The trim is bounded **on the device**, not only in the client's slider
  mapping; out-of-range values are clamped, exactly as `INLET` clamps its own.

**Failsafe.** The loop lets go — drops to `manual` at **heat 0** and logs/
broadcasts an error — if the inlet reading goes stale (no accepted sample for
`INLET_PV_STALE_MS`, 3 s) or exceeds `INLET_OVERTEMP_C` (350 °C). Stale matters
because a faulted sensor *holds* its last good value: without the freshness
check the integrator would wind against a frozen reading indefinitely. The fan
keeps running (airflow only cools once the heater is off).

### Driving the setpoint from a roast profile (Artisan event playback)

Rather than nudging `INLET` by hand, the setpoint can follow a planned curve by
letting Artisan **replay a background profile's events**. Artisan's background
event playback (replay *by time*) linearly interpolates a custom event slider
between successive events and fires the slider's action on every sample tick — so
a handful of points become a smooth setpoint ramp streamed to the firmware:

```
background .alog  →  Artisan replays T_inlet events (ramped, by time)
                  →  slider action: send({"command":"INLET","value":{}})
                  →  firmware INLET <degC>  →  closed-loop inlet control
```

Because `INLET` retargeting is bumpless (the loop keeps its integrator), the
interpolated stream drives the setpoint without resetting the loop between points.

**Artisan setup** (a configured example lives in `artisan/`):

1. **Custom event slider** on event type 3, named `T_inlet`, action **WebSocket**
   `send({{"command":"INLET","value":{}}})`, **Temp** ticked, unit `C`.
2. **Config › Background › Playback**: tick **Playback Events**, set replay to
   **by time**, and tick **Playback** + **Ramp** on the `T_inlet` row. An optional
   **Ramp lookahead** of a few seconds leads the setpoint against system lag.
3. Load the generated profile as the background — its events are charge-aligned,
   so the schedule begins when you mark **CHARGE**.

> The background profile's event-type name for slot 3 **must** be `T_inlet` (it has
> to match the foreground event type), or Artisan silently skips the replay.

**Generating a profile.** `artisan/make_inlet_background.py --events N` samples a
shaped curve into `N` discrete `T_inlet` events (default 8), progressively
concentrated over the final portion of the roast so the setpoint has the finest
resolution through the development phase and the drop:

```
python3 artisan/make_inlet_background.py --mode ror_endpoint \
    --T_start 175 --T_drop 245 --t_drop 330 --ror_start 22 \
    --unit C --events 8 --out inlet_events.alog
```

Curve shape comes from the same parameters in either output mode (`ror_endpoint` /
`anchor` / `ror`); `--events` only changes *how* it is written — discrete playback
events here, versus a continuous channel for Artisan's software-PID "Follow
Background" mode without it. See the script's `--help` for `--tail-width` /
`--tail-bias` (point clustering toward the drop) and the anchor/RoR modes.

### Control law

`controlStep()` runs on a fixed cadence (`CONTROL_PERIOD_MS`, default 250 ms)
from the main loop. The law is intentionally isolated in that one function
operating on shared globals — the *seam* that lets it move to a dedicated
FreeRTOS task later without changing the math (see `work.md`). It is currently
**cooperative** (single-core): adequate for a thermal plant with tens-of-seconds
time constants, and free of the cross-core I²C/SPI bus contention a dedicated
control task would introduce. The `STAT` command reports the worst observed
control-step timing jitter as evidence on whether a dedicated core is ever
warranted.

Key properties:
- **Derivative on measurement** (no setpoint-change kick), low-pass filtered.
- **Back-calculation anti-windup** against the *actually applied* heat — i.e.
  post-interlock — so the fan interlock capping heat does not wind up the
  integrator.
- Starts **PI-only** (`Kd = 0`); the inlet thermocouple is noisy near the
  dimmers (see [hardware/emi.md](hardware/emi.md)), so derivative is added only
  after the plant is characterized.

### Tuning

> ⚠️ The default gains (`pidKp`/`pidKi`/`pidKd` in the firmware) are **untuned
> placeholders** and are not expected to control well. Characterize the plant
> with `TUNE` (below) and apply gains before relying on closed-loop control.

- `PID` reports the current gains, setpoint, and mode.
- `PID <kp> <ki> <kd>` sets the gains live over WebSocket/serial, so you can tune
  without recompiling.

#### Autotune (`TUNE`)

`TUNE` runs an **open-loop step test**: it holds the current heat to measure a
baseline inlet temperature, applies a heat step, records the response, fits a
first-order-plus-dead-time (FOPDT) model (two-point 28.3%/63.2% method), and
suggests PI gains via the SIMC rule at two robustness levels.

**Procedure**

1. Set the fan to a representative level (your normal roasting range) and a
   moderate heat, and let the inlet temperature settle.
2. Send `TUNE` (default step) or `TUNE <pct>` (e.g. `TUNE 20`). The display shows
   `Tuning...` and `mode` becomes `tune`.
3. The test holds baseline (~8 s), steps heat up, and watches until the response
   flattens (or a 180 s cap). Heat returns to baseline and mode returns to
   `manual` automatically.
4. The result is broadcast as a `tune` push message:
   ```json
   {"pushMessage":"tune","data":{"ok":true,"settled":true,"fan":57,"step":15,"dT":42.3,
     "Kp":2.82,"tau":18.5,"theta":3.2,
     "tight":{"kp":1.97,"ki":0.13},"cons":{"kp":0.79,"ki":0.05}}}
   ```
   - `settled:false` means the test hit the 180 s cap before the response
     flattened — the fit underestimates `dT` and the suggested gains run hot.
     Re-run longer/steadier before trusting them.
   - `Kp` (°C/%), `tau`, `theta` (s) are the identified plant model.
   - `tight` is the brisker suggestion (tracking-first); `cons` is more
     conservative. Start with `tight`, fall back to `cons` if it overshoots or
     oscillates.
5. Apply gains with `TUNE APPLY` (uses the `tight` set) or `PID <kp> <ki> <kd>`
   to enter a chosen pair manually. Then `INLET <degC>` to run closed-loop.

**Safety / aborts.** The step goes through the fan interlock, so inadequate
airflow aborts the test (`interlock capped step`). It also aborts on over-temp
(`> 280 °C` inlet) and on any `OT1`/`INLET`/`TUNE ABORT`. A failed fit reports
`{"ok":false,"reason":...}`.

Because plant gain and time constant vary with airflow, run `TUNE` at the center
of your fan range (~57). The feedforward below — not the PID gains — is the main
mechanism for robustness against airflow changes.

### Feedforward (airflow compensation)

Steady-state heater power is airflow × temperature rise plus standing losses, so
the controller adds a feedforward term:

```
heat_ff = c0 + cfan·fan + csv·sv + cfansv·fan·sv/100
```

summed into the control output, clamped to 0..100. The PID then only has to trim
the residual. The payoff is **airflow rejection**: when the fan changes mid-roast
`heat_ff` moves *immediately*, instead of waiting for the inlet temperature to
drift and the integrator to catch up.

**The coefficients are measured.** Roast 47 (2026-09-06) ran an empty chamber
through nine steady windows — fan **58-80** crossed against SV **145/185** on a
grid deliberately offset so no fan step landed within 30 s of an inlet step — and
this form fits them to **rms 0.68 %**. The defaults are that fit:

```
c0 69.8685   cfan −0.8570   csv −0.5101   cfansv 1.1423
   ≡ 0.011423·(fan − 44.7)·(sv − 75.0) + 31.6
```

Feedforward is **on by default** since v0.20.0, and the coefficients persist in
NVS with the tuning set — check `FF` before trusting an old value.

**What replaced what, and why it matters.** Before v0.20.0 the map was a single
product through the origin, `ffK·fan·(sv − ambient)`. It fits the same measured
grid to only 2.99 %, and as calibrated it sat **clamped at 100 for 430 of 430
samples** of roast 46 — so `d(FF)/d(fan)` was zero and the term was not merely
miscalibrated but inert, while holding `pidITerm` at −45..−64 purely to cancel
itself. The affine model proposed as its replacement
(`−30.62 + 0.99·fan + 0.0096·sv`) came from five *preheat* fan steps over which
the setpoint barely moved; against the measured grid it under-predicts by 11-26 %
with its `sv` coefficient **26× too small**. A coefficient is only as good as the
range its input moved over.

**The map is empty-chamber, and the fan terms are expected to move once loaded.**
A bean bed changes the pressure drop and therefore the flow a given fan level
delivers. That is why every coefficient is runtime-settable and persisted — a
loaded refit is a command, never a reflash — and why `FF SLOPE` exists.

**Recalibrating the fan sensitivity (the one to re-run with beans in).** Use the
dashboard's **FF step cal** panel: with the inlet loop holding a steady
roast-representative setpoint it measures steady heat, steps the fan (default +7),
waits for re-settle, restores the fan, and reports

```
slope = Δheat / Δfan          % per fan level, at this setpoint
```

then offers one-click apply, which sends `FF SLOPE <m>`. The firmware rescales
**both** fan terms by `m / current_slope` while holding `heat_ff` at the present
`(fan, sv)` fixed — i.e. "the flow this fan level delivers changed by a factor",
which is exactly what loading the chamber does. The split between `cfan` and
`cfansv` is not identifiable from a single setpoint, so they scale together. The
routine works the same with FF on or off during the test, since total steady heat
is total steady heat regardless of how P/I/FF split it.

**`FF TRIM` is an offset correction only.** It shifts `c0` so the map matches the
heat the loop is applying right now, and leaves the shape — and therefore the fan
rejection the term exists for — untouched. That is the honest limit of one steady
point.

**Validity.** The fit covers fan 58-80 and sv 145-185, and was checked once
outside it at fan 60 / sv 240, where it predicts 60.5 % against roast 46's
measured 55. It is a local fit: below sv ≈ 120 the intercept dominates and the map
over-predicts. The integrator absorbs that — its bounds are `I ∈ [−ff, 100−ff]`,
keeping the steady command `I+FF` within 0..100 — but `ff` at a low setpoint means
nothing.

`FF` reports as an `ff` push message:
`{"on":true,"c0":69.8685,"cfan":-0.857,"csv":-0.5101,"cfansv":1.1423,"ff":60.5,"slope":1.884}`.
`FF SET` installs all four at once (a partially applied map is not a model of
anything); `FF ON`/`FF OFF` gate the term. **`FF CAL` and `FF AMB` were removed in
v0.20.0** — both fitted a coefficient that no longer exists — and reply saying so
rather than failing as a malformed number.

---

## Commissioning

Bring the controller up in this order. Every step after the flash is a command
sent over WebSocket — the dashboard at [dashboard.html](dashboard.html)
has a **Commissioning sequence** panel that walks these steps with the value
fields prefilled, plus a live chart, PID/FF editors, and a filtering console
that captures the log (the device keeps only 8 entries in RAM — save from the
dashboard).

1. **Flash.** With the board connected, run `./verify.sh upload` on the host.
2. **Sanity.** Stay in `manual`; confirm sensors, OLED, and Artisan still behave.
   After a few minutes send `STAT` to read control-cadence jitter — this is the
   evidence on whether the cooperative single-core design holds (expect
   single-digit ms).
3. **Characterize.** Set the fan to the center of your range (`OT2 57`) and a
   moderate heat (`OT1 40`), let the inlet temperature settle, then run `TUNE`.
   Eyeball the reported `dT`/`Kp`/`tau`/`theta` for sanity.
4. **Apply gains.** `TUNE APPLY` uses the `tight` suggestion; if it looks twitchy,
   enter the `cons` set by hand with `PID <kp> <ki> <kd>`.
5. **Check feedforward.** The map ships measured and enabled, so there is
   nothing to calibrate from cold — send `FF` at a roast-representative setpoint
   and confirm the reported value is near the heat the loop is applying. `FF TRIM`
   corrects an offset; the **FF step cal** panel corrects the fan sensitivity,
   and that is the one to re-run with beans in the chamber.
6. **Close the loop.** `INLET <degC>` near the current inlet temp (bumpless), then
   nudge the setpoint and watch tracking.
7. **The real test.** With the loop holding, deliberately change fan speed and
   confirm the inlet temperature barely moves — that is the feedforward earning
   its keep. Tune gains from there.

## OLED display layout

```
+--------------------------------+
|  airRoaster vX.Y.Z             |  ROW1 (firmware version)
|  Heat: 60        Req: 60       |  ROW2
|  Fan: 50                       |  ROW3
|  IL:H ok                       |  ROW4 (interlock status — see below)
|  Inlet SV:165                  |  ROW5 ("Inlet: off" in manual mode)
|  192.168.1.42                  |  ROW6 (IP address or "No WiFi")
|  Cool: fan held                |  ROW7 (cooldown guard; blank when idle, "Cool guard OFF" when disarmed)
|  B:198.4 E:212.0 I:264.1       |  ROW8 (BT / ET / inlet temps, °C)
+--------------------------------+
```

ROW4 interlock status values:

| Display | Meaning |
|---------|---------|
| `IL:H ok` | Hard mode, fan above threshold, heat unrestricted |
| `IL:S ok` | Soft mode, fan above `fanFull`, heat unrestricted |
| `IL:S cap=N%` | Soft mode, fan in ramp zone, heat capped at N% |
| `IL:H BLOCKED` | Hard mode, fan below `fanMin`, heat forced to 0 |
| `IL:S BLOCKED` | Soft mode, fan below `fanMin`, heat forced to 0 |

---

## Error logging

Errors are stored in a RAM-only circular buffer (8 entries × 64 chars). No flash writes are performed. The log is lost on reboot — the dashboard's console buffer is the durable record (it requests `LOG` on connect and can save the session to a file).

Errors are generated for:
- DimmerLink not ready at startup (after 3 retries)
- DimmerLink error register non-zero after a write (`ERR_SYNTAX`, `ERR_NOT_READY`, `ERR_INDEX`, `ERR_PARAM`, or unknown code)
- DimmerLink error register polled every 5 seconds during operation — **diagnostic logging only**, rate-limited per module (a repeating identical state logs once a minute), with "not responding" distinguished from module error codes. Register reads are unreliable while a module is firing (see [hardware/emi.md](hardware/emi.md)), so nothing acts on them; instead each module's curve + level are unconditionally re-asserted every 5 s (writes are reliable), and the level readback is checked only when a channel is commanded off. A module is **never soft-reset automatically** — a DimmerLink soft reset drives its output to full for ~3–4 s; use `DLRESET` deliberately if a module is truly stuck
- DimmerLink level write failures (rate-limited), and a channel reading back non-zero while commanded off
- Sensor faults (MAX31865 fault codes, MAX31855 fault bits), debounced and rate-limited; the channel holds its last good value during a fault
- Inlet-control failsafe events (stale PV / over-temp)

Retrieve the log at any time by sending `LOG` over WebSocket.

---

## Artisan integration

A ready-to-import Artisan settings file is provided at `artisan/airRoaster.aset` in this repo.

**Before importing**, open the file in a text editor and replace `<device-ip>` with your ESP32's IP address (shown on the OLED at startup). Then import via **File › Load Settings** in Artisan.

| Artisan setting | Value |
|-----------------|-------|
| Device | WebSocket (id 111) |
| Host | your ESP32's IP |
| Port | 81 |
| Input 1 → BT | `BT` node — bean RTD (the connected probe) |
| Input 2 → ET | `ET` node — second RTD (no probe yet; reads ~0) |
| Input 3 → IN | `IN` node — inlet thermocouple |
| Input 4 → AT | `AT` node — ambient temperature (see [Ambient temperature](#ambient-temperature-at)) |
| Slider 0 | Fan — sends `OT2;<value>` |
| Slider 1 | Heat — sends `OT1;<value>` |

A third, temperature-scaled `T_inlet` slider sends `INLET` for closed-loop
control and can be driven automatically from a background profile — see
[Driving the setpoint from a roast profile](#driving-the-setpoint-from-a-roast-profile-artisan-event-playback).

**Configuring the WebSocket inputs.** This is the key step, and it lives under
**Config › Port › WebSocket** — in the **Nodes** row, type the firmware's JSON
field name into each Input's **Node** box and set **Mode** to `C`:
**Input 1: `BT`, Input 2: `ET`, Input 3: `IN`, Input 4: `AT`** (i.e.
`channel_nodes=BT, ET, IN, AT` in the `.aset`). The node names select which JSON
field from the flat `data` object feeds each Input — the firmware doesn't assign
channel numbers, this row does. For Inputs 3+ to exist as channels, define the
matching extra WebSocket device(s) under **Config › Device › Extra Devices**
(pointed at the same `ws://<device-ip>:81`); untick their LCD/Curve boxes for
any channel you only want logged, not plotted.

If a channel reads 0 °C / 32 °F while live data appears on a *different* curve,
the cause is almost always the **firmware** reading the wrong board for that
channel — confirm `CS_RTD_BT` points at the MAX31865 the bean probe is actually
wired to (see [hardware/pins.md](hardware/pins.md)). It is *not* an Artisan
channel-order issue.

The `ET` channel returns `0.0` until a second RTD probe is wired and
`RTD_ET_ENABLED` is set to `1` in the firmware.

### Ambient temperature (AT)

Every `getData` response carries an `AT` node: the ambient temperature in °C,
from the source selected with `AMB SRC` (dashboard: Ambient panel; NVS-persisted):

- **cold-start memory** (default) — once per boot, when the BT RTD (sitting in
  the air path) agrees with the MAX31855 cold junction within 8 °C, the roaster
  provably started cold and the RTD reading is saved as the ambient
  measurement. A power cycle on a *hot* roaster fails that match, so the
  capture from the last genuinely cold boot is kept, not overwritten.
- **cold junction** — the live MAX31855 die temperature. Tracks the enclosure,
  which runs a little warm while powered; useful as a continuous estimate.
- **manual** — a value entered on the dashboard (°F or °C entry; sent to the
  firmware in °C). `AMB <degC>` sets it and switches the source to manual.

**Getting it into Artisan.** The `AT` node becomes an Artisan input via the
**Config › Port › WebSocket** Nodes row — the same place BT/ET/IN are mapped
(above). In the reference setup `AT` is **Input 4** (Node `AT`, Mode `C`),
right after `IN` on Input 3:

1. Under **Config › Device › Extra Devices**, ensure an extra WebSocket device
   exists so Inputs 3–4 are live channels (same host/port). Untick its
   LCD/Curve boxes if you don't want `AT` plotted.
2. Under **Config › Port › WebSocket**, set Input 4's **Node** to `AT` and
   **Mode** to `C`.
3. To auto-fill **Roast Properties**, open **Config › Device › Ambient** and
   select the `AT` channel as the **Temperature** source — Artisan samples it at
   CHARGE and stores it with the roast's ambient conditions (it converts to the
   display unit itself — the wire value stays °C).

This is deliberately separate from `FF AMB` (the feedforward's reference
temperature): `AT` is roast metadata, `ffAmbient` is a control-law parameter.

### Adding more sensors

Artisan supports up to 10 channels via WebSocket: 2 on the main device plus 2 per extra device (max 4 extra devices), all pointing at the same `ws://<device-ip>:81`. The 10-channel ceiling is a total across the main device and all extra devices combined.

**To add channels** (firmware):
1. Add a global float for the new sensor
2. Extend the `data` object in `handleArtisanRequest()`:
   ```cpp
   snprintf(buf, sizeof(buf),
            "{\"id\":%s,\"data\":{\"BT\":%.1f,\"ET\":%.1f,\"inlet\":%.1f}}",
            idStr, btTemp, etTemp, inletTemp);
   ```

**To expose new channels in Artisan** (up to 10 total):
- For the first 2 channels beyond BT/ET, add node names to `channel_nodes` in the main device's `.aset` entry
- For additional pairs, add WebSocket extra devices in Artisan pointing at the same `ws://<device-ip>:81`, each with its own `channel_nodes` pair — they connect as additional clients and `handleArtisanRequest()` serves them all from the same `data` object with no firmware changes needed

**Beyond 10 channels:** a second WebSocket server on a different port would be required, as Artisan's framework caps at 10 channels per connection group.

---

## Dependencies

Install via Arduino Library Manager:

- [Adafruit GFX Library](https://github.com/adafruit/Adafruit-GFX-Library)
- [Adafruit SH110X](https://github.com/adafruit/Adafruit_SH110x)
- [Adafruit MAX31855](https://github.com/adafruit/Adafruit-MAX31855-library) (inlet thermocouple)
- [WebSockets by Markus Sattler](https://github.com/Links2004/arduinoWebSockets)

The MAX31865 RTD boards are **not** driven through the Adafruit library: its
read path is a blocking one-shot that defeats continuous-mode operation (see
`max31865_direct.h` for the register-level driver and the rationale, and
[hardware/emi.md](hardware/emi.md) for the fault history that motivated it).

---

## Further documentation

Deeper design notes, hardware debugging history, and development state live in
companion documents alongside this README:

| Document | What's in it |
|----------|--------------|
| [config.md](config.md) | Setup steps that happen outside the runtime command surface: `secrets.h` credentials, the DimmerLink factory UART→I2C dimmer provisioning, and the full Artisan WebSocket configuration. |
| [hardware/pins.md](hardware/pins.md) | Authoritative pin / bus / I2C-address map for the ESP32-S3 Feather — the ground truth for wiring. Do not invent pins; check here first. |
| [hardware/emi.md](hardware/emi.md) | How the AC dimmers couple noise into the temperature sensors, the RTD fault/noise history, and the mitigations. Read before touching `serviceRtd()` or the robust-read constants. |
| [hardware/triac-protection.md](hardware/triac-protection.md) | Protecting the RBDimmer triac modules against the observed fan-channel failure (failed-closed / full output): snubber placement, MOV/TVS transient suppression, inductive-fan vs. resistive-heater differences. |
| [max31865_direct.h](max31865_direct.h) | The register-direct MAX31865 RTD driver (continuous auto-convert mode) and the rationale for not using the Adafruit library. |
| [tools/roaster_proxy.py](tools/roaster_proxy.py) | Artisan-facing authentication proxy: answers the device's connect-time HMAC challenge on Artisan's behalf and relays everything else — see [Command authentication](#command-authentication). |
| [tools/auth_key.py](tools/auth_key.py) | AUTH_KEY management: generate/rotate the shared secret in `secrets.h`, print it for the dashboard, compute challenge responses for manual testing. |
| [tools/merge_inlet_base.py](tools/merge_inlet_base.py) | Merges the inlet feed-forward base schedule into a recorded background `.alog` as replayable special events, for the cascade's `INLET TRIM` arrangement — see state-plan.md § The base-curve authoring gap. |
| [artisan/artisan_help_events.md](artisan/artisan_help_events.md) | Reference for Artisan's Event configuration (custom buttons and sliders): fields, label substitutions, and the full command list (from upstream help text). |
| [state-current.md](state-current.md) | Development state: the active effort, plus a "read this first" framework overview for anyone (human or LLM) picking the project up. |
| [state-plan.md](state-plan.md) | Planned work and the specifications currently in force: the cascade `.aset` deltas, the test plan for the 170 s residual, the characterisation-run config, the step-9 feed-forward design, and the remaining on-roaster validation checklist. |
| [state-history.md](state-history.md) | Index of the investigation records below. |
| [state-history-cascade.md](state-history-cascade.md) | Commissioning the cascade and identifying the plant — roasts 40–49, the tuning, the plant refits, and `feedforward()`. |
| [state-history-charge.md](state-history-charge.md) | The charge state, the dip model and authoring the background — the charge-thermal test and roasts 50–56. |
| [state-history-residual.md](state-history-residual.md) | The −2.9 degC residual at 170 s and the bench measurements — phase 0, roast 57, and Phase A (roasts 58–59). |
| [state-archive.md](state-archive.md) | Completed work, code-review findings (F-numbers), and decided-and-done rationale — the durable historical record. |
| [work.md](work.md) | Future-work scratchpad and utility notes (e.g. the `make_inlet_background.py` inlet-SV background profile generator). |

---

## License

MIT — see [LICENSE](LICENSE).
