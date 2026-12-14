# Configuration

[← README](../README.md)

- [GPS and points](#gps-and-points)
- [Track files](#track-files)
- [Stays](#stays)
- [WiFi](#wifi)
- [Upload](#upload)
- [System](#system)

Constants at the top of `gps_logger.py`; most never need changing.

## GPS and points

| Constant | Default | Meaning |
|----------|---------|---------|
| `GPS_HZ` | 5 | Fixes a second asked from the receiver, averaged into one point |
| `GPS_LOOP_WINDOW` | 10 s | How often the receiver's stamps are looked at (`_stamps_old`) |
| `UC_SETTLE` / `UC_SETTLE_KMH` | 60 s / 15 km/h | How long after a start a fix counts only at this speed |
| `GPS_FLAP_WINDOW` / `GPS_FLAP_RESTARTS` | 10 min / 5 | Full restarts within this window, NMEA or not = `gps reset loop?` |
| `GPS_STORM_WAIT` / `GPS_STORM_QUIET` | 30 s / 10 s | Least time between setups while the receiver keeps restarting; quiet this long after a restart (in a storm twice its last gap, up to `GPS_STORM_WAIT`) and it is set up within `GPS_RETRY` |
| `AVG_MAX_SPEED` | 10 km/h | Faster than this a second's point is its first fix, not the mean |
| `UC_ACK_WAIT` / `UC_GST_LOST` | 300 ms / 30 s | Wait for a command's `$OK`; no `GST` this long with sentences coming: set up again |
| `GPS_RETRY` / `GPS_RETRY_MAX` | 5 s / 5 min | Setup sent again while turned-off sentences keep coming (doubling while it does not answer) |
| `GPS_IGNORED_MAX` / `GPS_VERIFY` | 60 s / 10 s | Cap on the doubling wait for a receiver that answers but ignores the setup; when an answered setup is checked (still 1 fix/s or no `GST` = not taken) |
| `GPS_VERIFY_MAX` / `GPS_NOT_TAKEN_SAY` | 30 min / 10 min | Longest the check waits for 3 valid seconds; least time between `gps setup not taken` lines in the diagnostic log |
| `SECONDS_Q` | 8 | Averaged seconds queued for the logger |
| `MAX_HDOP` | 5 | Skip samples with a worse fresh HDOP |
| `GGA_FIX_MAX` | 5 | Highest GGA quality that is a fix (6, estimated, is not) |
| `GPS_MAX_STD` / `GST_HOLD` | 20 m / 6 s | Skip samples with a worse GST error estimate; how long the last estimate covers seconds without one |
| `HDOP_M` | 5 m | Metres per HDOP unit: `horizontal_accuracy` of a TRK1 line |
| `MIN_MOVE` | 1 m | Distance from the last point before a new one (`.env` `MIN_MOVE`) |
| `SAMPLE` | 1 s | Sampling interval when no averaged second is available (tests) |

## Track files

| Constant | Default | Meaning |
|----------|---------|---------|
| `FLUSH` | 60 s | Interval between flash writes |
| `NEW_FILE_GAP` | 300 s | Fix loss that starts a new file; also the max age of an open file on WiFi |
| `MIN_FREE` | 32 kB | Flash reserve |
| `HIST_RESERVE` | 1 MB | Free flash the day history leaves to the tracks (older days go first) |
| `MAX_BATCH` | 240 | Points kept in RAM while flash writes fail |
| `WFAIL_SWITCH` | 3 | Failed writes in a row to a track file (a bad block) before it is left (cut back to its last good footer, so a partly landed batch is not sent twice) and the points go on in a new file |
| `HOLD_MAX` | 150 | Lines a stay still being proven keeps in RAM |

## Stays

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:14a0c74d017db55c18a83fbc2edf0d2058ab934b60de5d6853cdd433eff8cfbd -->

| Constant | Default | Meaning |
|----------|---------|---------|
| `STILL_WINDOW` / `STILL_MIN_FIXES` | 60 s / 10 | Centroid window and the usable fixes it needs |
| `STILL_WINDOW_MAX` | 5 min | How long a sparse window may stay open |
| `STILL_RADIUS` | 50 m | Max distance between two consecutive centroids |
| `STILL_NEAR` | 50 m | Fixes this close refine the anchor |
| `STILL_EXIT` / `STILL_EXIT_N` / `STILL_TOL` | 150 m / 3 / 5 m | Leaving: distance, samples in a row, allowed fallback |
| `STILL_STEP` / `STILL_EXIT_SLOW` / `STILL_SLOW_GAIN` | 2 m / 10 / 5 m | Gain per leaving sample, or samples out there and their total gain |
| `STILL_MOVE_HITS` | 3 | Consecutive window pairs 50–150 m away that move the anchor |
| `STILL_HEARTBEAT` | 5 min | Anchor point interval away from home |
| `HOME_HEARTBEAT` | 0 (off) | Anchor point interval at home (`.env` `HOME_HEARTBEAT`, 600–86400 s) |
| `STILL_FILE` | 30 min | Age at which an away stay's file is closed on WiFi |
| `STILL_HOME_HOLD` | 60 s | Maximum time a current protected home link can hold a GNSS departure |
| `STILL_GAP` | 30 s | Time without a usable fix that counts as a gap |
| `STILL_HOME_FIX` | 5 min | An away stay whose last usable fix is younger when the home WiFi is up (no fix for `STILL_GAP`) becomes a home stay; older, it ends |
| `HOME_POS_NEAR` / `HOME_POS_MAX` / `HOME_POS_FILE` | 300 m / 4 / `/home_pos` | ... and only when its anchor is this close to a home position learned from a home stay on the home network that is up (with none learned on it yet the flip is unconfirmed: no home veto until a usable fix within `STILL_EXIT`); how many are kept over all home networks, the last proven first; the file that keeps them across reboots ("lat lon ssid", the SSID in hex) |
| `STILL_GAP_STAY` / `STILL_GAP_JUMP` | 60 s / 1 km | After a gap, beyond `STILL_EXIT`: how long `STILL_MIN_FIXES` fixes within `STILL_RADIUS` must span, or one fix's distance, to end the stay |
| `STILL_DEP_MAX` | 90 | Recent samples kept to write the way out |
| `STILL_MEAN_N` | 1800 | Fixes the anchor mean averages over |
| `HOLD_RELEASE` | 10 min | Without a fix this long, what a stay being proven holds is written (at home: dropped); at the battery cutoff's sleep at once |
| `STAY_WIFI` / `STAY_WIFI_LEARN` / `STAY_WIFI_MAX` | on / 3 / 16 | Away stay ends when its access points are gone: on, scans that learn them, how many kept |
| `STAY_WIFI_MISS` / `STAY_WIFI_GONE` | 6 / 60 s | Scans in a row without any of them, and the least time they span |

<!-- /coderabbit-ai-generated:v1 -->

## WiFi

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:e28831dec76cd885eca890c55757b8ee697e9a1a7d2bb0e5ff3cf36f859c2837 -->

| Constant | Default | Meaning |
|----------|---------|---------|
| `CONNECT_TIMEOUT` | 12 s | Per-network wait for an IP (polled) |
| `WIFI_RETRY` / `WIFI_BACKOFF_MAX` | 15 s / 10 min | Reconnect backoff with something to upload |
| `WIFI_SLEEP` / `WIFI_IDLE` | 1 h / 10 s | Radio-off time once all is uploaded; how often that is checked |
| `WIFI_WAKE_WAIT` | 60 s | A new stay away waits this long for its WiFi round |
| `PB_KEEPALIVE` | 5 s | Keep-alive pulse interval while the radio sleeps (`.env` `KEEPALIVE`) |
| `PB_KEEPALIVE_BAT` | 60 s | The pulse interval on the battery (its fit falls: no bank to keep on); a longer `KEEPALIVE` is kept, `0` stays off |
| `WIFI_OFF_WAIT` | 60 s | An upload backoff at least this long turns the radio off until it is due |
| `ROAM_CHECK` / `ROAM_BACKOFF_MAX` | 5 min / 60 min | Home-roam scans on another network, and their backoff cap |
| `ROAM_MIN_RSSI` | −75 dBm | Minimum home RSSI for a switch (also boot preference, and home range in a scan away from the home link) |
| `SEEN_MIN_RSSI` | −85 dBm | With `WEB`, a home a keep-alive scan sees at least this strong starts a round while the radio sleeps; also home range on the home link and in the scan while the radio sleeps after it |
| `UNLISTED_EVERY` | 4 | A network a good scan did not list is tried every Nth round (hidden ones also whenever the scan shows an empty-SSID AP) |
| `WEB_SEARCH` | 30 min | With `WEB` and no keep-alive scan that can see home (none, or a hidden home not learned yet), failed rounds keep searching this long before sleeping |
| `BLANK_BAD_HOLD` | 1 h | Hidden home: how long to skip a blank AP whose try failed |
| `HOME_AP_MAX` / `HOME_APS_FILE` | 4 / `/home_aps` | Maximum number of legacy hidden AP hints read for reconnects and the file they come from |

<!-- /coderabbit-ai-generated:v1 -->

## Upload

| Constant | Default | Meaning |
|----------|---------|---------|
| `UPLOAD_BATCH` | 50 | Points per POST |
| `UPLOAD_GAP` / `UPLOAD_GAP_AWAY` | 5 s / 30 s | Pause between POSTs at home / elsewhere |
| `UPLOAD_SCAN` | 4096 | Bytes a batch with no valid point yet reads on past `UPLOAD_BATCH` records (a damaged stretch) |
| `BACKOFF_START` / `BACKOFF_MAX` | 15 s / 30 min | Upload backoff (and `Retry-After` cap) |
| `AUTH_BACKOFF` | 30 min | Wait after HTTP 401 |
| `HTTP_TIMEOUT` | 15 s | Per-socket HTTP timeout (connect, TLS) |
| `HTTP_WAIT` / `HTTP_CHUNK` | 30 s / 1 KB | Wait for the server's answer, body piece; the UART is read between |
| `HTTP_LINE` / `HTTP_LINES` | 256 B / 64 | Bytes per read of an answer line; reads of the answer's head at most |
| `HTTP_MAX` | 60 s | Wall clock for one POST: the guard timer feeds the WDT, then closes the socket |
| `CA_FILE` | `/ca.der` | DER root certificate; if present, the server is verified (unreadable: no POST) |
| `RTC_DRIFT` | 5 s | Board clock vs GPS time before the clock is set again (certificate dates) |
| `TLS_REBOOT_N` | 5 | TLS allocation failures in a row (at home) before a clean reboot |
| `TLS_MIN_KB` | 48 KB | Largest IDF heap block a POST needs; below it no try (`gc.collect()` and wait) |
| `TLS_MIN_PY_KB` | 12 KB (frozen: 8 KB) | Free Python heap a POST over https needs after `gc.collect()`; below it the POST waits `LOWIDF_RETRY`, at home a clean reboot after `LOWIDF_WAIT` |
| `LOWIDF_RETRY` / `LOWIDF_WAIT` | 30 s / 5 min | Checks while the IDF block is low (at home); how long it may stay low with tracks waiting before a clean reboot |
| `LOWIDF_REBOOT_GAP` / `LOWIDF_MARK` | 30 min / `/lowidf` | At most one low-idf or low-mem reboot this often; the file that tells the next boot |
| `READ_ERR_MAX` | 3 | Read errors before a track is parked as `.err`; an unreadable `.pos` holds its track this many tries, then it is resent from 0 |
| `MAX_BAD_BYTES` | 64 kB | Cap on a `.bad` file |
| `MAX_GLOBAL_PAYLOAD` | 3 | Payload errors in a row that stop quarantining |

## System

| Constant | Default | Meaning |
|----------|---------|---------|
| `WDT_TIMEOUT` | 120 s | Hardware watchdog |
| `CPU_MHZ` / `CPU_MHZ_UPLOAD` | 80 / 160 | CPU clock in the loop and during a POST (`.env` `CPU_MHZ`, `CPU_MHZ_UP`); 0 = firmware default |
| `FREQ_TRIES` / `FREQ_RETRY` | 3 / 30 min | Tries per clock change; how long a refused clock is left alone before it is tried again |
| `KEEPALIVE_MAX` | 10 min | How long a Ctrl-C timer feeds the watchdog |
| `BOOT_OK_MS` | 60 s | Healthy loop time that clears the boot-fail counter |
| `STATUS` | 10 min | Console `status` line interval |
| `VBAT_CUTOFF` / `VBAT_CUT_RANGE` | 3.0 V (`VBAT_OCV`'s 0 %) / 2.9–3.6 V | Battery voltage under which the board closes the track, turns the GNSS off and deep-sleeps (`.env` `VBAT_CUTOFF`, 0 off); what `.env` may set |
| `VBAT_CUT_GAP` / `VBAT_BOOT_GAP` | 5 s / 1 s | After a low measurement the next one comes this soon (30 s otherwise); the boot's measurements this far apart (`VBAT_AGAIN`, 2, in a row decide) |
| `VBAT_WAKE` / `VBAT_WAKE_MAX` | 10 min / 1 h | The cutoff's first sleep; each wake still low doubles it, up to this (10, 20, 40, 60, 60 … min; kept in RTC memory). A low wake (~2-3 s, the GNSS off) every 10 min took ~4 mAh a day off a cell with ~5 mAh left under 3.0 V; hourly it is about the board's own sleep draw (estimated, not measured) |
| `VBAT_RESUME` / `VBAT_RESUME_MAX` | 0.5 V / 4.0 V | How far over the cutoff a wake from its sleep must read to start, else it sleeps again writing nothing (a brownout's boot too whose first reading is under `VBAT_BO_KNEE`, `RESET_STATE_REG`); at most this much, so a cutoff of 3.6 V still starts on a full cell (4.06-4.07 V on USB at rest after a charge) |
| `VBAT_BO_KNEE` | 3.2 V | The line a brownout's boot's first measurement on the battery goes by (the cutoff when that is higher): under it the boot needs a wake's line (`VBAT_RESUME`: the cell at its knee, 2 % on `VBAT_OCV`, its load browned it out), at it or over a power-on's, the cutoff (a glitch, the plug jolted or a slow power-up: with a wake's line a cell at 3.45 V, 20 %, slept until the charger, writing and showing nothing; a band of 0.2 V over a .env cutoff of 3.4 V took 3.55 V, 40 %). A second brownout's boot within 60 s of one that went on (`BOOT_OK_MS`, `bo <mV>` in RTC memory) needs the wake's line at any reading. An estimate: no brownout boot's reading was ever logged (on 2026-11-28 the running board's last readings were 3.00-2.83 V under its load, then 42 boots in a minute with no voltage on their lines), nor how far the cell rests back up by the boot's first reading, a second on with the GNSS off; the boot line now says it (`brownout V`) |
| `VBAT_WAKE_LIFT` | 0.1 V | Over the last low wake's reading a wake starts under that line too: the charger (its lift alone 180 mV; both read at rest, the GNSS off; 15 of the board's 6.5 mV noise sigma). The first wake after the cut has none to go by (the cut read under load). Never under the cutoff + 30 mV (`VBAT_BOOT_RISE`): from a last wake at 2.85 V a 2.96 V one started under the running cutoff, which cut it 5 s later, the low wakes and their backoff lost; over it, the running cutoff waits while the cell stays 30 mV over that last wake (the load's sag on the charger) |
| `VBAT_BOOT_RISE` | 0.03 V | A power-on boot under the cutoff starts when its second measurement is more than this over its first (the charger; a discharging cell under the boot's load does not rise; 3.3 sigma of two of the board's 6.5 mV), and the running cutoff then waits while the cell stays over that first one + this, until the cell first reads the cutoff + this on the battery (the charge proven: a later discharge in the same run sleeps at the cutoff, not 30 mV over the boot's first reading, near the knee). How fast a precharge lifts an empty cell is not measured, nor how fast a cell rests back up off a load (such a rise starts too, and the load back takes it under the first + this; not a brownout's, `RESET_STATE_REG`) |
| `USB_FRAME_REG` / `USB_FRAME_GAP` | `0x60038024` / 3 ms | The USB Serial/JTAG's SOF frame number (`USB_SERIAL_JTAG_FRAM_NUM_REG`, ESP32-S3 TRM; ESP-IDF `soc/esp32s3`), read twice this far apart through `machine.mem32` on an ESP32-S3: moving, a USB host is on the socket and the cutoff never sleeps (once a measurement while it runs, after the measurements at boot). A wall charger or a suspended host sends no SOF. Not tried on the board yet |
| `RESET_STATE_REG` | `0x60008038` | The chip's own reset cause (`RTC_CNTL_RESET_STATE_REG`, bits 5:0; ESP-IDF `soc/esp32s3`), read through `machine.mem32` on an ESP32-S3 at every power-on boot, at the import (the GNSS's rail and the UART's TX kept off until the battery check lets it boot, as on a wake) and by the battery check: MicroPython 1.29 reports a brownout as a power-on, and anything but the chip's power-on (1; ESP-IDF's brownout interrupt resets by software, 3, the detector itself 15) is one: when its first measurement on the battery is under `VBAT_BO_KNEE` (or the cutoff, when higher), or it follows a brownout's boot that went on less than 60 s before, its line is a wake's (`VBAT_RESUME`: off the load that browned it out the cell rests back up, and a run over the cutoff browned out again before the running cutoff measured, each boot writing), so it sleeps over the cutoff too; its rise (`VBAT_BOOT_RISE`) does not start it, nor a reset's charging start kept in RTC memory, and under the line it writes nothing and shows no sign, a failed ADC read's line too (said once a boot goes on; the boot line after counts them, `brownouts N`). At the knee or over it boots as a power-on, its boot line saying `brownout V`. Not tried on the board yet |
| `VBAT_SIGN` / `VBAT_SIGN_BOOT` | 3 s / 1 s | How long the display shows an empty battery (a red outline, `0%`) before the cutoff's sleep: running at full light; at a power-on or a reset's boot 1 s at `TFT_LIGHT` (30 %: the GNSS's rail on, the cell at its weakest; none at a brownout's, `RESET_STATE_REG`, nor where one goes unseen); not on a wake (the GNSS's rail, the display's, is off) |
| `SLEEP_AFTER` / `SLEEP_HOLD` / `SLEEP_RELEASE` | 1 h / 8 s / 30 s | The idle sleep: after this long in a stay (`.env` `SLEEP_AFTER`, 0 off), or the USER button held this long, deep sleep until the USER button (ext0, GPIO0 low) or the reset button; it waits for the button's release (held, the ext0 wake would fire at once), and a button still down after `SLEEP_RELEASE` is stuck: no sleep |
| `SLEEP_BEAT_MAX` / `SLEEP_BEAT_NOWIFI` | 60 s / 30 s | A timer wake (every `SLEEP_GHOST` while asleep) stays up this long at most to upload, and this long without a network |
| `SLEEP_UP_WAIT` / `SLEEP_GHOST` / `SLEEP_GHOST_MAX` / `SLEEP_CLOCK_WAIT` | 10 min / 10 min / 7 d / 15 min | On WiFi the sleep waits this long at most for what is still to upload; after wake the gap gets an anchor point every `SLEEP_GHOST` at the place it slept, `SLEEP_GHOST_MAX` of it at most, once a fix tells the time. A wake by the USER button can use the board clock after `SLEEP_CLOCK_WAIT` if GPS set it before sleep (it ran through sleep on the RTC's slow clock: minutes off a day, estimated). A reset waits for a fix. |
| `SLEEP_FILE` | `/sleep` | The sleep's start: UTC seconds since 2020 (-1 unknown), lat, lon (`-` unknown), the board clock (-1 unset), why. On flash, not RTC memory: the reset button is a power-on |
| `VBAT_EVERY` / `VBAT_HIST` / `VBAT_SPAN` / `VBAT_DROP` | 60 s / 31 / 10 min / 2 | The time left (`vbat_left_s`): a sample of the per cent a minute, the last 30 min kept; none until they span this long and their fit falls this many points |
| `VBAT_JUMP_MV` / `VBAT_KNEE` | 45 mV / 10 % | A jump of the samples (their per cent back in whole mV on `VBAT_OCV`, where a point is 4-16 mV, 16-105 under 10 %) off the median of the last 3, two samples in a row, starts them again: the charger put on or taken off (the unplug step 60 mV, the charger's lift 180 mV, the board's noise 6.5 mV); under `VBAT_KNEE` per cent a jump down is the cell's own fall and starts nothing |
| `VBAT_RISE_MV` / `VBAT_RISE_N` / `VBAT_RISE_HOLD` | 35 mV / 5 / 1 h | The mean of the last 5 samples this far over the 5 before (in mV, as the jump): the charger topping up; after it, or a jump up, no time left for this long, ended sooner off the charger (leaving 99 %, a jump down, the mean of the last 5 under where the lift began) |
| `VBAT_SAY_GAP` | 10 min | At most one `battery jump / rise / hold / off the top / none / knee` line of a kind per this long in the diagnostic log (the time left's state; the ones between counted as `(+N more)`, the last of them written once the gap is over if none of its kind came). A counted one is written early, so the log keeps the order they came in: before the next battery line of any kind, once another kind's gap is over, and before a deliberate reset or the cutoff's sleep. A line that turns the hold (`time left held` / `hold ended`) from what the last one said is always written, so the last line is the state |
| `DIAG` / `DIAG_MAX` | 60 s / 160 KB | Diagnostic log interval (`.env` `DIAG`) and size before `/diag.log` becomes `/diag.1` (the two: ~26 h of status lines, up to 320 KB of flash) |
| `WEB` / `WEB_PORT` | on / 80 | Status page (`.env` `WEB`), its port |
| `WEB_TIMEOUT` / `WEB_DEADLINE` / `WEB_HEAD_WAIT` | 2 s / 5 s / 1 s | How long one receive or send may wait; how long a whole request may take; how long its head may take |
| `OTA_FIRST` / `OTA_CHECK` / `OTA_RETRY` / `OTA_VALID_AFTER` / `OTA_HEALTH` / `OTA_MAX` | 2 min / 10 min / 1 h / 2 min / 10 min / 5 min | First update check after boot, then between checks; before a build whose download failed (or that was rolled back as a try) is downloaded again; how long a new firmware runs with WiFi connected before it is valid; how long it may take to get WiFi and read the manifest; wall clock for one download |
| `OTA_PROBE` / `OTA_TRIES_MAX` / `OTA_HOLD` / `OTA_STUCK` | 1 min / 2 / 24 h / 24 h | How often a pending firmware reads the manifest until it did; rollbacks that are not a crash (power-on, no WiFi / manifest, a reset from outside, a panic) before a build is held; how long it is held then (UTC, doubled each round, 32 times at most); how long without a successful upload before waiting points stop holding the update check back |
| `WEB_PAGE_GZ` / `WEB_GZ_WBITS` / `WEB_PAGE` / `WEB_REFRESH` | `/web.html.gz` / 12 / `/web.html` / 15 s | The page on the board, kept only gzipped (as is to clients accepting gzip, inflated for the others); its window (2^12 = 4 KB of heap to inflate; `deploy.sh` and `--publish` use it); an older board's plain page, served while it is there; how often the page polls `/status.json` |
| `KEY_EVERY` | 64 | Delta records between two keyframes of a `.trb` |
| `HIST_DIR` / `HIST_DAYS` / `HIST_REPLY` | `/hist` / 7 / 16 KB | The day history for the page's map (a `.trb` per UTC day), days kept, text bytes about per `/hist` reply (and bytes at most per `/diag` reply) |
| `WEB_AWAY` | off | The page served, and the radio kept on for it, on non-home networks too (`.env` `WEB_AWAY`) |
| `MAP_TILES` / `MAP_GEOCODE` | unset | The status page's map tiles and reverse geocoder instead of its own (`.env` `MAP_TILES`, `MAP_GEOCODE`; `MAP_URL_MAX` = 200 characters at most) |
| `SV_POLL` | 60 s | A satellite list younger than two of these gives the used count (else GGA) |
| `GSA_EVERY` / `GSA_MAX` | 5 s / 8 | GSA round interval; more GSA a second means the rate was not taken |
| `SEEN_WAIT` | 60 s | Least time between home-seen wakes |
| `WEB_REQ_MAX` / `WEB_CHUNK` | 2 KB / 1 KB | Request head read by the status page; reply bytes per send |
| `DEVICE_ID` / `HOSTNAME` | `Dawarich-GPS-tracker` | Overland id and DHCP hostname (set in `.env`) |
