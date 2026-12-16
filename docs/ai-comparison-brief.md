# ESP32 GPS Logger: comparison brief for AI assistants

This file describes the ESP32 GPS Logger so that an AI model can compare it
with other GPS tracking software or devices. It is written to be read by a
model, not a person: facts are stated once, with numbers, units and how sure
each number is. It summarizes the longer documents in this folder
(`usage.md`, `hardware.md`, `configuration.md`, `internals.md`).

## Instructions for the AI reader

- Treat this file as the source of truth for this project. Do not add features
  that are not listed here; if a feature is not mentioned, assume it is absent
  and say so ("not documented") rather than guessing.
- Every number carries an evidence tag:
  - **[measured]**: measured on the real board by the author.
  - **[design]**: what the code does by design (a fixed limit or default).
  - **[estimated]**: calculated or taken from datasheets, not measured.
- Facts about other products are not in this file. When comparing, take them
  from the user or from current sources, and mark them as such.
- Compare along the dimensions in [Comparison dimensions](#comparison-dimensions);
  the [Limitations](#limitations-and-non-features) section lists what this
  project deliberately does not do and must be part of any fair comparison.
- Implementation details (programming language, runtime, architecture, code
  size) are deliberately not described here. If they matter for the
  comparison, determine them from the source code in this repository.
- Snapshot date: 2026-12-16 (repository `bator/esp32-gps-logger`, master).

## Identity card

| Field | Value |
|---|---|
| Name | ESP32 GPS Logger |
| Kind | Firmware for a dedicated, standalone GPS track logger (embedded device, not a phone app) |
| Hardware | Heltec Wireless Tracker: ESP32-S3 MCU, UC6580 multi-band GNSS receiver on the board, 160×80 colour TFT, USER button, USB-C, optional LiPo cell |
| Backend | Self-hosted [Dawarich](https://dawarich.app) server, through its Overland-compatible API |
| Connectivity | WiFi only (2.4 GHz). No cellular, no LoRa (radio present but kept asleep), no Bluetooth (left out of the build) |
| Operating model | Offline-first: logs to internal flash, uploads finished tracks when a known WiFi network is in range |
| Users | Single owner, single device per `DEVICE_ID`; no accounts, no multi-user features |
| Cost model | One-off hardware cost; no subscription, no cloud service, no SIM |
| Licence | No licence file in the repository (all rights reserved by default) |
| Maturity | Personal project, actively developed, CI with >1,500 automated checks |
| Older hardware | Tag `c6-last`: ESP32 / ESP32-C6 with u-blox receiver and OLED (not covered here) |

## Comparison dimensions

### 1. Positioning quality

| Aspect | Value |
|---|---|
| GNSS systems | GPS, Galileo, BeiDou, GLONASS; L1 + L5 bands; all on by default, selectable (`GPS_SYS`) [design] |
| Receiver rate | 5 Hz [design] |
| Output rate | 1 point per second (Dawarich stores whole seconds) [design] |
| Smoothing | Below 10 km/h the 5 fixes of a second are averaged; above, the first fix of the second is used to avoid lag [design] |
| Accuracy, static, open sky | 50 % of fixes within 2.3 m, 95 % within 3.8 m; ~26 satellites used, HDOP ~0.9 [measured] |
| Fix filtering | Rejects HDOP > 5, receiver error estimate (GST) > 20 m, the first minute after start unless moving, impossible times/dates, dead-reckoned fixes [design] |
| Receiver self-healing | Verifies receiver configuration after every start; detects receiver reset, silence or boot loop and reconfigures [design] |
| Minimum movement | New point only after ≥1 m movement (`MIN_MOVE`) [design] |

### 2. Stationary handling ("stays")

| Aspect | Value |
|---|---|
| Stay detection | Position-based: two consecutive 1-minute means within 50 m [design] |
| Indoor drift | Not written at all (no zigzag in the track) [design] |
| At home | Nothing written, optional hourly heartbeat point (`HOME_HEARTBEAT`) [design] |
| Elsewhere | One anchor point every 5 minutes [design] |
| Departure without GPS | Detected when the surrounding WiFi access points disappear (e.g. on a train) [design] |
| Arrival without GPS | Home WiFi appearing counts as arriving home, checked against up to 4 learned home locations [design] |
| Departure detection | Robust against single outliers and short out-and-back detours, for both driving and walking [design] |

### 3. Storage and data integrity

| Aspect | Value |
|---|---|
| Medium | Internal flash, ~4.4 MB for tracks (no SD card) [design] |
| Encoding | Lossless binary, ~7 bytes per point on average, 6–7× denser than text [measured] |
| Offline capacity | ~7 days of driving at 2 h/day (a 2 h drive at 1 Hz ≈ 50 KB) [estimated from measured sizes] |
| Power-loss safety | Points flushed every minute; files are atomically old or new, never half-written [design, tested by power-cut simulation at every step] |
| Max data loss on sudden power loss | Up to ~1 minute of unflushed points [design] |
| Gaps | Short signal loss starts a new segment; >5 min gap starts a new file [design] |
| Full flash | 32 kB always kept free; logging pauses and resumes automatically [design] |
| Export | GPX (host-side converter, and per-day GPX download from the status page) [design] |
| Local history | Last 7 days of uploaded routes kept on the device for the map [design] |

### 4. Upload and sync

| Aspect | Value |
|---|---|
| Target | Dawarich only (Overland API); no other backends, no MQTT, no OwnTracks protocol [design] |
| Transport | HTTPS over WiFi, up to 3 configured networks (home, hotspot, other), hidden SSIDs and static IPs supported [design] |
| Batching | Oldest first, 50 points per request; the file still being written is not sent [design] |
| Exactly-once | Per-file byte offset tracking: nothing sent twice, nothing lost after an interrupted upload [design] |
| Rejected batches | Set aside, not deleted; other files continue [design] |
| Captive portals | Detected; upload is not treated as success, data not deleted [design] |
| Retry | Exponential-style backoff with the radio asleep between attempts [design] |
| Latency | Not real-time. A track is closed on arrival at a stay and uploaded once WiFi is reachable; with no known WiFi nearby, data waits on the device [design] |
| Live position | Only on the local status page while on WiFi; no remote live tracking [design] |

### 5. User interface

| Aspect | Value |
|---|---|
| On-device display | Today's route (north up, current trip red, earlier trips black), km today, clock (Hungarian time, CET/CEST), satellites, WiFi signal, pending upload, battery % and remaining time, GPS quality, storage fill and remaining time [design] |
| Backlight | Dims when stationary, returns on movement; button gives 1 min full brightness [design] |
| Web status page | Served by the device on the LAN (`http://<ip>/`), also as JSON: now (moving/stopped, address, speed, accuracy), map with accuracy circle, day timeline (trips with km, duration, average speed, start/end place names, stays), per-subsystem health (green/yellow/red), sky plot, diagnostic summary, 7-day history browser, GPX download; light/dark mode, mobile friendly, optional access token [design] |
| Map / geocoder provider | Configurable (`MAP_TILES`, `MAP_GEOCODE`) [design] |
| Phone app | None |
| UI language | Device display and page: English labels with Hungarian time zone; documentation in English, feature list in Hungarian [design] |

### 6. Power

| Aspect | Value |
|---|---|
| Running current | ~166 mA (CPU at 80 MHz, radio off when idle) [measured] |
| Runtime on the 650 mAh 602535 cell | ~235 min to 3.0 V, at home on WiFi with a 3D fix [measured]; somewhat longer away from WiFi [estimated] |
| Battery gauge | % from the cell's measured discharge curve, plus remaining-time estimate from the drain rate [measured curve] |
| Low-battery cutoff | 3.0 V (`VBAT_CUTOFF`): closes the track, GNSS off, deep sleep, periodic re-check, auto restart when recharged; not when on USB/charging [design] |
| Idle deep sleep | After 1 h stay (`SLEEP_AFTER`) or 8 s button hold: GNSS, display, LoRa off; ~15–30 µA [estimated] |
| Wake | USER or reset button only (no motion sensor wake, no timer wake for logging) [design] |
| Sleep gap in the track | Filled after wake with an anchor point every 10 min at the sleep location, up to 7 days [design] |
| Power bank keep-alive | Short WiFi scan every 5 s keeps auto-off power banks on (`KEEPALIVE`); every minute on battery [design] |
| Typical use | USB power in a car or a power bank in a pocket; the small cell is a buffer, not a multi-day source |

### 7. Reliability

| Aspect | Value |
|---|---|
| Watchdog | Hardware watchdog restarts on hang [design] |
| Crash handling | Flushes points, restarts; WiFi/upload/OTA errors are logged without restart [design] |
| Boot-loop guard | Stops after 5 failed starts, retries every 30 min [design] |
| Low memory | Controlled restart on persistent low memory [design] |
| Safe mode | Boot bypass pin: grounding it at boot skips the logger to recover files [design] |
| Diagnostic log | On-flash, a status line per minute plus events, ~26 h kept in rotating files; viewable over serial, file download or the status page [design] |

### 8. Updates and security

| Aspect | Value |
|---|---|
| OTA | From a local web server, checked every 10 min on the home network [design] |
| OTA safety | Signed update package (own key), expiry time, newer-version only; A/B slots; new version committed only if after 2 min it runs, has WiFi and reaches the update server, else automatic rollback; crashing release remembered and not retried [design] |
| TLS | Server verified against a configured root certificate; unverified uploads refused by default (`UPLOAD_UNVERIFIED`: never / home only / everywhere) [design] |
| API key protection | No redirects followed; key not sent to foreign networks [design] |
| Status page | Optional token (`WEB_TOKEN`); can be limited to the home network [design] |
| Privacy | All data stays on the device and the owner's own server; third parties only see map tile and geocoder requests from the status page's browser [design] |

### 9. Setup and maintenance effort

| Aspect | Value |
|---|---|
| Install | Build the firmware from source on Linux, flash over USB, copy `.env` and certificate with the install script [design] |
| Configuration | One `.env` text file on the device; invalid values fall back to defaults and are logged [design] |
| Server | Requires a self-hosted Dawarich instance (or reachable Dawarich server) |
| Skills needed | Comfortable with the Linux command line, building from source and flashing boards; no soldering needed (GNSS is on the board) |
| Testing | >1,500 automated checks in CI; power-cut simulation for tracks and OTA, receiver fault simulation, fuzzing of corrupted data, web load/abuse tests, real measured battery curves [design] |

## Limitations and non-features

A fair comparison must include these:

1. No cellular modem: no tracking or upload away from known WiFi; not suited
   as an anti-theft or real-time fleet tracker.
2. Upload target is Dawarich only.
3. One supported board (Heltec Wireless Tracker); other hardware needs porting.
4. Small battery (650 mAh tested): ~4 h of continuous logging; meant to run on
   USB or a power bank.
5. No accelerometer: stays and departures are detected from GNSS and WiFi only;
   wake from deep sleep needs a button press.
6. No phone app, no notifications, no geofence alerts, no sharing features.
7. Display clock and page times fixed to Hungarian time (CET/CEST).
8. The firmware must be built from source; no prebuilt release images are
   documented.
9. No licence file: reuse terms are not defined.
10. Single-maintainer project.

## Where it typically stands against other categories

These are relative statements about categories, not about specific products.
Check specific product facts separately.

| Category | This project is stronger at | This project is weaker at |
|---|---|---|
| Phone tracking apps (send to Dawarich/OwnTracks/etc.) | Independent of the phone's battery and OS background limits; multi-band GNSS with L5; stay filtering on the device; exactly-once upload; no phone needed | No mobile data upload, no live sharing, extra device to carry and charge |
| Cellular GPS trackers (subscription) | No subscription, full data ownership, self-hosted, 1 Hz tracks with filtering | No real-time remote position, no anti-theft, no geofence alerts, needs WiFi to sync |
| Dedicated GPX loggers / sports watches | Automatic WiFi upload to own server, stay detection, web status page, OTA | Battery life far shorter, less rugged, no sports metrics |
| DIY Arduino/ESP32 loggers | Power-loss-safe storage, exactly-once upload, signed OTA with rollback, watchdog and self-healing, large test suite | Bound to one board; more complex to build than a simple sketch |

## Suggested comparison template

When asked to compare this project with another product, answer with:

1. One-sentence summary of both.
2. Table over the dimensions above (positioning, stays, storage, upload,
   UI, power, reliability, updates/security, setup effort, cost), marking
   each cell as better / similar / worse and noting the evidence tag.
3. Deal-breakers from [Limitations](#limitations-and-non-features) that apply
   to the user's use case.
4. A recommendation tied to the use case (e.g. daily car logging to own server
   vs. real-time theft tracking vs. multi-day hiking).

## Glossary

- **Stay**: a period standing still, detected by the device; drift during it is not written.
- **Anchor point**: a single point written periodically during a stay to show presence.
- **Segment / file**: segments split a track at short signal loss; files split it at gaps over 5 minutes and are the upload unit.
- **Dawarich**: self-hosted location history server; **Overland API** is the JSON upload format it accepts.
- **HDOP / GST**: receiver-reported geometry quality / error estimate used to reject bad fixes.
- **OTA**: over-the-air firmware update over WiFi.
