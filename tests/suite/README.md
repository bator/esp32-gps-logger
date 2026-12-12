# The suite's parts

`tests/test_gps_logger.py` runs these in order, in its own namespace: they
are one script cut where a check ends (the cut changed no line), so a part
uses what the harness and the parts before it set, and runs only through
the runner. The checks were added over time, so a part holds the checks of
one stretch of the work: its name says what most of them are about, the
list below what else it has (by the check names' prefixes).

| Part | Mostly | Also |
|------|--------|------|
| `01_wifi_track.py` | WiFi (WF, HID), the track and its keyframes (TRK, K1-K5, B1-B3) | flash cache, defaults |
| `02_stays_web.py` | stays (STAY, STAYWIFI, VETO, HB, GAPFAR), the status page server (WEB) | sleep |
| `03_build_deploy_diag.py` | `tools/build_firmware.sh` (BUILD), `deploy.sh` (DEPLOY) | the diag log, uptime, the receiver |
| `04_history_battery_setup.py` | the day history (HIST) | the battery, the receiver's setup, NMEA, the UART buffer |
| `05_upload_writes.py` | the upload (UPL, U, L, POS), track writes (WR, WB, W) | the page |
| `06_page_tls.py` | the page script (PAGE, SP) | TLS, POST, upload |
| `07_ota.py` | updates over WiFi (OTA) | review rounds, the page, boot |
| `08_trkb_receiver_clock.py` | `.trb` tracks (TRKB) | the UC6580, the clock, the loop |
| `09_tft_route.py` | the display (TFT, ROUTE) | the UC6580, NTP |
| `10_review_rounds.py` | review rounds (RV14, RB, RN, GD) | WiFi |
| `11_receiver_ota_env.py` | the receiver (RCV), OTA, `.env` | history, the page, deploy |
| `12_battery.py` | the battery (VBAT) | the receiver, deploy, `.env`, the map hosts |
| `13_sleep.py` | the idle sleep and its gap (SLEEP) | |

A new check goes at the end of the last part (or of a new `13_*.py`), as
it went at the end of the one file: moving checks between parts changes
the state the ones after them start from.
