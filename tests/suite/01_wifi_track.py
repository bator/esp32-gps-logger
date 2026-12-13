# Part 1 of the suite (tests/test_gps_logger.py runs it): see
# tests/suite/README.md. Run in the runner's namespace, in order.

# FLASH-CACHE: the free flash comes through _flash_kb's 30 s cache: statvfs walks
# the LittleFS, the page and the display ask often
_sv_calls = []
_real_statvfs = os.statvfs
os.statvfs = lambda p: _sv_calls.append(p) or _real_statvfs("/")
gl._fl[:] = [None, None]
try:
    _flash_vals = []
    for _ in range(6):
        _flash_vals.append(gl._flash_kb())
        _clock[0] += 500
    _clock[0] += 30000
    _flash_vals.append(gl._flash_kb())
finally:
    os.statvfs = _real_statvfs
check("FLASH-CACHE: _flash_kb reads statvfs once per 30 s, in kB",
      len(_sv_calls) == 2 and len(set(_flash_vals[:6])) == 1 and _flash_vals[0] > 0,
      "%r %r" % (_sv_calls, _flash_vals[:2]))

check("default DEVICE_ID is Dawarich-GPS-tracker",
      gl.DEVICE_ID == "Dawarich-GPS-tracker")
check("default HOSTNAME is Dawarich-GPS-tracker",
      gl.HOSTNAME == "Dawarich-GPS-tracker")

# Firmware-faithful WLAN (v1.29 network_wlan.c status / disconnect)
fw = WLAN(0)
fw.active(True)
fw.connect("x", "y")
fw._status = 5
fw._requested = True
check("FwWLAN: beacon timeout while connect_requested is CONNECTING",
      fw.status() == 1)
fw.disconnect()
check("FwWLAN: disconnect ASSOC_LEAVE is IDLE",
      fw.status() == 0 and fw._requested is False)


check("inf ele is not finite",
      not gl.math.isfinite(float("inf")))


tmpdir = tempfile.mkdtemp(prefix="gpxlog-")
try:
    # --- truncated last line ----------------------------------------------
    online(tmpdir)
    path = os.path.join(tmpdir, "20261005_100000.trk")
    make_trk(path, 3, extra=b'52.9,13.9,10.0,,20261005T11')
    n, n_ok, size, new_off, eof = gl.read_batch(path, 0)
    check("truncated: consumed 4 lines (3 good + 1 truncated)", n == 4)
    check("truncated: encoded only 3 valid points", n_ok == 3)
    check("truncated: produced a JSON body", size > 0)
    body = json.loads(bytes(gl._body[:size]).decode())
    check("truncated: JSON has 3 locations", len(body["locations"]) == 3)
    check("truncated: default device_id in JSON",
          body["locations"][0]["properties"]["device_id"]
          == "Dawarich-GPS-tracker")

    pump()
    check("truncated: one POST then file deleted (n < UPLOAD_BATCH)",
          len(_posts) == 1 and not os.path.exists(path))
    check("truncated: no leftover .pos",
          not os.path.exists(path + ".pos"))
    check("truncated: Bearer header, no api_key query",
          _posts[0]["headers"].get("Authorization") == "Bearer secret-key"
          and "api_key=" not in _posts[0]["url"]
          and _posts[0]["url"].endswith("/api/v1/overland/batches"))

    # --- file > 330 points -------------------------------------------------
    online(tmpdir)
    big = os.path.join(tmpdir, "20261005_110000.trk")
    make_trk(big, 350)
    check("large: count_points from offset 0 is 350", gl.count_points() == 350)
    batches = 0
    while os.path.exists(big) and batches < 20:
        pump()
        batches += 1
    check("large: 7 POSTs for 350 points (50/batch)",
          len(_posts) == 7, "batches=%s posts=%s" % (batches, len(_posts)))
    check("large: all 350 points uploaded",
          len(locations()) == 350)
    check("large: GPX deleted after last offset", not os.path.exists(big))
    check("large: sidecar deleted with the file",
          not os.path.exists(big + ".pos"))
    check("pending() does not list .pos files",
          gl.pending() == [])

    ghost = os.path.join(tmpdir, "20261005_120000.trk.pos")
    with open(ghost, "w") as f:
        f.write("12\n")
    check("pending() ignores a planted .pos sidecar",
          ghost not in gl.pending() and all(not p.endswith(".pos") for p in gl.pending()))
    os.remove(ghost)

    # --- interrupted POST / offset commit (at-least-once, no loss) ---------
    online(tmpdir)
    path = os.path.join(tmpdir, "20261005_130000.trk")
    make_trk(path, 80)
    real_write = gl.write_offset
    crash = [True]

    def crash_write(p, off):
        if crash[0]:
            crash[0] = False
            raise OSError("power loss")
        return real_write(p, off)

    gl.write_offset = crash_write
    pump()
    gl.write_offset = real_write
    check("crash: POST happened before offset commit failed",
          len(_posts) == 1)
    check("crash: no .pos sidecar committed",
          not os.path.exists(path + ".pos"))
    check("crash: GPX still has all 80 points",
          gl.count_points() == 80)
    first_body = _posts[0]["data"]
    pump()
    check("crash: retry POSTs the same first batch (at-least-once)",
          len(_posts) == 2 and _posts[1]["data"] == first_body)
    check("crash: offset committed on retry",
          os.path.exists(path + ".pos") or not os.path.exists(path))
    while os.path.exists(path):
        pump()
        if len(_posts) > 10:
            break
    check("crash: file eventually uploaded and deleted (no infinite loop)",
          not os.path.exists(path) and len(locations()) == 80 + 50,
          "posts=%s exists=%s" % (len(_posts), os.path.exists(path)))
    ts = [loc["properties"]["timestamp"] for loc in locations()]
    check("crash: 80 unique points kept (duplicate is the resent batch)",
          len(set(ts)) == 80)

    # --- power-loss model: leftover .pos.tmp, no .pos ----------------------
    online(tmpdir)
    path = os.path.join(tmpdir, "20261005_131000.trk")
    make_trk(path, 20)
    with open(path + ".pos.tmp", "w") as f:
        f.write("9999\n")
    gl.up_reset()
    gl.up["url"] = "https://dawarich.example.com"
    gl.up["key"] = "secret-key"
    gl._wf.wifi["state"] = "connected"
    gl.up["next_at"] = _clock[0]
    check("powerloss: up_reset removes leftover .pos.tmp",
          not os.path.exists(path + ".pos.tmp"))
    check("powerloss: missing .pos means offset 0",
          gl.read_pos(path)[0] == 0)
    pump()
    check("powerloss: file is POSTed (not dropped)",
          len(_posts) == 1 and not os.path.exists(path),
          "posts=%s exists=%s state=%s" % (len(_posts), os.path.exists(path), gl.up["state"]))

    # --- corrupt .pos (past EOF) must reset to 0, never delete without POST
    online(tmpdir)
    path = os.path.join(tmpdir, "20261005_132000.trk")
    make_trk(path, 12)
    with open(path + ".pos", "w") as f:
        f.write("%d\n" % (os.path.getsize(path) + 500))
    check("corrupt pos: read_offset resets to 0",
          gl.read_pos(path)[0] == 0)
    pump()
    check("corrupt pos: POST happens (file not silently deleted)",
          len(_posts) == 1)
    check("corrupt pos: points uploaded",
          len(locations()) == 12)

    # empty / garbage .pos
    online(tmpdir)
    path = os.path.join(tmpdir, "20261005_133000.trk")
    make_trk(path, 4)
    with open(path + ".pos", "w") as f:
        f.write("not-a-number\n")
    check("garbage pos: treated as 0", gl.read_pos(path)[0] == 0)
    pump()
    check("garbage pos: uploaded", len(_posts) == 1)

    # --- HTTP 400: batch quarantine only -----------------------------------
    online(tmpdir)
    path = os.path.join(tmpdir, "20261005_140000.trk")
    make_trk(path, 10)
    _post_code[0] = 400
    pump()
    check("http400: batch parked in .trk.bad after one payload error",
          os.path.exists(path + ".bad"),
          "state=%s" % gl.up["state"])
    check("http400: original GPX gone (whole remaining file was the batch)",
          not os.path.exists(path))
    check("http400: pending() no longer lists the GPX",
          path not in gl.pending())

    # 80-point file: only first batch is parked, rest still uploads
    online(tmpdir)
    path = os.path.join(tmpdir, "20261005_141000.trk")
    make_trk(path, 80)
    _post_code[0] = 422
    pump()
    check("http422: GPX remains after batch quarantine",
          os.path.exists(path) and os.path.exists(path + ".bad"))
    with open(path + ".bad", "rb") as f:
        bad_n = sum(1 for line in f if is_point(line))
    check("http422: 50 points in .bad (one batch)", bad_n == 50)
    _post_code[0] = 201
    pump()
    check("http422: remaining 30 points uploaded",
          len(_posts) == 2 and len(json.loads(_posts[1]["data"].decode())["locations"]) == 30)
    check("http422: GPX deleted after the good tail",
          not os.path.exists(path))

    # --- 404 / 403 / 429 / 302 / 5xx: no quarantine, backoff ---------------
    for code, name in ((404, "http404"), (403, "http403"), (429, "http429"),
                       (302, "redirect"), (500, "http500")):
        online(tmpdir)
        path = os.path.join(tmpdir, "20261005_15%s.trk" % code)
        make_trk(path, 8)
        _post_code[0] = code
        if code == 429:
            _post_headers[0] = {"Retry-After": "7"}
            # (a backoff that is not BACKOFF_START: ignoring Retry-After
            # gave START too, and the check passed either way)
            gl.up["backoff"] = 8 * gl.BACKOFF_START
        pump()
        check("%s: GPX not quarantined" % name,
              os.path.exists(path) and not os.path.exists(path + ".bad"),
              "state=%s" % gl.up["state"])
        if code == 429:
            check("http429: Retry-After 7s clamped to BACKOFF_START",
                  gl.up["next_at"] == _clock[0] + gl.BACKOFF_START,
                  "next_at=%s clock=%s" % (gl.up["next_at"], _clock[0]))
        _post_headers[0] = {}

    # 5xx exponential backoff
    online(tmpdir)
    path = os.path.join(tmpdir, "20261005_15500.trk")
    make_trk(path, 5)
    _post_code[0] = 503
    pump()
    b1 = gl.up["backoff"]
    gl.up["next_at"] = _clock[0]
    pump()
    b2 = gl.up["backoff"]
    check("http5xx: exponential backoff grows and is capped",
          b1 == gl.BACKOFF_START * 2 and b2 == b1 * 2 and b2 <= gl.BACKOFF_MAX,
          "b1=%s b2=%s" % (b1, b2))

    # 401 retries with long backoff (does not stop the run)
    online(tmpdir)
    path = os.path.join(tmpdir, "20261005_15401.trk")
    make_trk(path, 5)
    _post_code[0] = 401
    pump()
    check("http401: long backoff, not a permanent stop",
          gl.up["state"] == "err 401"
          and gl.up["next_at"] == _clock[0] + gl.AUTH_BACKOFF
          and os.path.exists(path))
    _post_code[0] = 201
    gl.up["next_at"] = _clock[0]
    pump()
    check("http401: later retry can succeed",
          not os.path.exists(path) and gl.up["state"] == "ok")

    # --- POINT_MAX / long device_id ----------------------------------------
    online(tmpdir)
    path = os.path.join(tmpdir, "20261005_16id.trk")
    make_trk(path, 3)
    orig_id = gl.DEVICE_ID
    gl.DEVICE_ID = "Dawarich-GPS-tracker"  # 21 chars, the field default
    n, n_ok, size, new_off, eof = gl.read_batch(path, 0)
    check("device_id default encodes all 3 points", n_ok == 3 and size > 0)
    gl.DEVICE_ID = "X" * 32
    n, n_ok, size, new_off, eof = gl.read_batch(path, 0)
    check("32-char device_id: points still encoded (no silent drop)",
          n_ok == 3 and size > 0, "n_ok=%s size=%s" % (n_ok, size))
    body = json.loads(bytes(gl._body[:size]).decode())
    check("32-char device_id appears in JSON",
          body["locations"][0]["properties"]["device_id"] == "X" * 32)
    gl.DEVICE_ID = orig_id

    # inf / nan / bad timestamp skipped
    online(tmpdir)
    path = os.path.join(tmpdir, "20261005_16bad.trk")
    with open(path, "wb") as f:
        f.write((HEADER + "52.5,13.4,10.0,,20261005T000000Z\n"
                 "52.5,13.4,inf,,20261005T000001Z\n"
                 '52.5,13.4,1.0,,20261005T000002Z"injected\n' + gl.FOOTER).encode())
    n, n_ok, size, new_off, eof = gl.read_batch(path, 0)
    check("K6: inf ele omitted but point kept; bad timestamp skipped",
          n == 3 and n_ok == 2, "n=%s n_ok=%s" % (n, n_ok))
    body = json.loads(bytes(gl._body[:size]).decode())
    alts = [loc["properties"].get("altitude") for loc in body["locations"]]
    check("K6: no inf altitude in JSON",
          all(a is None or (a == a and a != float("inf")) for a in alts))

    # --- full-flash path ---------------------------------------------------
    online(tmpdir)
    gl.log["full"] = True
    gl._wf.wifi["state"] = "lost"
    check("full: losing WiFi does not clear the full-flash state",
          gl.log["full"] is True)
    gl.log["file"] = os.path.join(tmpdir, "20261005_160000.trk")
    gl.log["created"] = False
    gl.log["batch"] = ["1.000000,2.000000,,,20261005T160000Z\n"]
    orig_free = gl.free
    gl.free = lambda: 100
    gl.flush()
    check("full: flush() with MIN_FREE not met sets full and drops batch",
          gl.log["full"] is True and gl.log["batch"] == [])
    gl.free = lambda: gl.MIN_FREE + 10
    gl.log_tick()
    check("full: log_tick clears full when space returns",
          gl.log["full"] is False)
    # a fix lost while the flash is full is noted then, not when space
    # returns: NEW_FILE_GAP counts from the loss
    gl.free = lambda: 100
    gl._rcv.reset()                               # (no fix)
    gl.log.update(full=True, full_check=None, fix=True, lost_at=None)
    _clock[0] += 1000
    lost_t = gl._stamp()                     # (lost_at is a Stamp)
    gl.log_tick()
    _clock[0] += gl.NEW_FILE_GAP * 1000
    gl.free = lambda: gl.MIN_FREE + 10
    gl.log_tick()
    check("full: a fix lost while full sets lost_at at the loss",
          gl.log["full"] is False and gl.log["fix"] is False
          and gl.log["lost_at"] == lost_t,
          "fix=%s lost_at=%s want %s" % (gl.log["fix"], gl.log["lost_at"],
                                        lost_t))
    gl.free = orig_free

    # FULL: a full flash drops the batch and records nothing until space
    # returns. The track then goes on in a new segment (before, a 1221 s
    # gap had no "-" and the next line measured MIN_MOVE from a stale
    # prev), or in a new file after NEW_FILE_GAP, as after a fix loss. The
    # dropped lines are counted and the full spell noted in the diag log.
    full_dir = os.path.join(tmpdir, "full")
    os.mkdir(full_dir)
    saved_ht = gl._hist_trim
    full_room = [10 << 20]
    gl.free = lambda: full_room[0]
    gl._hist_trim = lambda want: full_room[0]
    full_r = []
    try:
        for full_s in (60, 1200):
            gl.LOG_DIR = full_dir
            for n in os.listdir(full_dir):
                os.remove(os.path.join(full_dir, n))
            try:
                os.remove(gl.DIAG_FILE)
            except OSError:
                pass
            gl._rcv.reset()
            gl.log_reset()
            gl._wf.wifi_reset()
            gl._wf.wifi.update(state="offline", home=False)
            k = 0
            for part in (200, full_s, 200):
                full_room[0] = 1000 if part == full_s else 10 << 20
                for _ in range(part):
                    _clock[0] += 1000
                    gl.st.update(valid=True, date="2026-10-18",
                                 time="%02d:%02d:%02d" % (
                                     8 + k // 3600, k // 60 % 60, k % 60),
                                 lat=47.5, lon=19.0 + k * 10.0 / 75000,
                                 alt=100.0, pos_at=_clock[0], hdop=1.0,
                                 hdop_at=_clock[0], status="A", quality=1,
                                 fixtype=3, speed=36.0)
                    gl.log_tick()
                    k += 1
            gl.flush()
            unbroken = 0
            files = sorted(n for n in os.listdir(full_dir)
                           if n.endswith((".trk", ".trb")))
            for n in files:
                prev_s = None
                with open(os.path.join(full_dir, n)) as f:
                    for l in f:
                        if l == gl.NEW_SEG:
                            prev_s = None
                        elif l.count(",") == 4:
                            tc = l.strip().split(",")[4]
                            s = (int(tc[9:11]) * 3600 + int(tc[11:13]) * 60
                                 + int(tc[13:15]))
                            if prev_s is not None and s - prev_s > 5:
                                unbroken += 1
                            prev_s = s
            dl = []
            try:
                with open(gl.DIAG_FILE) as f:
                    dl = [l for l in f if l.startswith("track full")]
            except OSError:
                pass
            full_r.append((full_s, len(files), unbroken,
                           gl.log.get("drop", 0) > 0, len(dl)))
    finally:
        gl.free = orig_free
        gl._hist_trim = saved_ht
        gl.LOG_DIR = tmpdir
        gl.log_reset()
    check("FULL: after a full flash the track goes on in a new segment (a "
          "new file past NEW_FILE_GAP), the drop counted and in the diag log",
          full_r == [(60, 1, 0, True, 1), (1200, 2, 0, True, 1)],
          repr(full_r))

    # --- http:// GEO_URL warning -------------------------------------------
    write_env(tmpdir, "SSID=x\nWPA2=y\nGEO_URL=http://dawarich.lan\nAPI_KEY=k\n")
    gl._wf.wifi_reset()
    gl.up_reset()
    reset_wlan()
    WLAN.ok = set()
    buf = []
    real_print = (print if not isinstance(__builtins__, dict)
                  else __builtins__["print"])

    def capturing_print(*a, **k):
        buf.append(" ".join(str(x) for x in a))
        real_print(*a, **k)

    if isinstance(__builtins__, dict):
        __builtins__["print"] = capturing_print
    else:
        __builtins__.print = capturing_print
    try:
        gl._wf.wifi_start()
    finally:
        if isinstance(__builtins__, dict):
            __builtins__["print"] = real_print
        else:
            __builtins__.print = real_print
    check("http GEO_URL: warning printed",
          any("http://" in line and "WARNING" in line for line in buf),
          repr(buf))
    check("http GEO_URL: still accepted for LAN self-host",
          gl.up["url"] == "http://dawarich.lan")
    check("wifi start never logs the password",
          all("y" not in line or "WPA" not in line for line in buf)
          and all("wifi-password" not in line for line in buf))

    # --- count_points from offset + up_reset tmp cleanup -------------------
    online(tmpdir)
    path = os.path.join(tmpdir, "20261005_170000.trk")
    make_trk(path, 40)
    # write a sane mid-file offset (start of a line)
    skipped = 0
    with open(path, "rb") as f:
        while skipped < 15:
            line = f.readline()
            if not line:
                break
            if is_point(line):
                skipped += 1
        mid = f.tell()
    gl.write_offset(path, mid)
    left = gl.count_points()
    check("count_points: counts from sidecar offset (not the whole file)",
          0 < left < 40, "left=%s mid=%s" % (left, mid))
    tmpf = os.path.join(tmpdir, "20261005_170000.trk.pos.tmp")
    with open(tmpf, "w") as f:
        f.write("1\n")
    gl.up_reset()
    check("up_reset: removes leftover .tmp sidecars",
          not os.path.exists(tmpf))

    orphan = os.path.join(tmpdir, "gone.trk.pos")
    with open(orphan, "w") as f:
        f.write("0\n")
    gl.up_reset()
    check("up_reset: removes orphan .trk.pos without a matching .trk",
          not os.path.exists(orphan))

    # --- WDT budget: count_points feeds inside the loop --------------------
    path = os.path.join(tmpdir, "20261005_17wdt.trk")
    make_trk(path, 200)
    dog = WDT(timeout=gl.WDT_TIMEOUT)
    gl._wdt = dog
    before = dog.fed
    gl.count_points()
    check("WDT budget: count_points feeds during a long read",
          dog.fed > before, "fed %s -> %s" % (before, dog.fed))
    online(tmpdir)
    make_trk(path, 200)
    gl._wdt = dog
    before = dog.fed
    pump()
    check("WDT budget: upload_tick feeds around POST",
          dog.fed > before, "fed %s -> %s posts=%s" % (before, dog.fed, len(_posts)))

    # --- crash handler / Ctrl-C / startup ----------------------------------
    gl.log_reset()
    gl._wf.wifi_reset()
    gl.up_reset()
    gl._wf.wifi["wlan"] = None
    _resets[:] = []
    _wdt[:] = []
    _timers[:] = []
    gl._wdt = None

    def boom():
        raise ValueError("bad GEO_URL")

    orig_loop = gl._loop
    gl._loop = boom
    try:
        gl.run()
        check("crash handler: machine.reset() called (run() returned)", False, "run() returned")
    except SystemExit as e:
        check("crash handler: machine.reset() called",
              bool(_resets) and "reset" in str(e))
    except Exception as e:
        check("crash handler: machine.reset() called (other exception)", False, repr(e))
    finally:
        gl._loop = orig_loop

    # startup exception (before _loop) also resets
    _resets[:] = []
    gl._wdt = None
    orig_reset = gl._rcv.reset

    def boom_init():
        raise OSError("at start-up")

    gl._rcv.reset = boom_init
    try:
        gl.run()
        check("startup OSError: machine.reset() (run() returned)", False, "returned")
    except SystemExit:
        check("startup OSError: machine.reset()", bool(_resets))
    except Exception as e:
        check("startup OSError: machine.reset() (other exception)", False, repr(e))
    finally:
        gl._rcv.reset = orig_reset

    # Ctrl-C: no reset, Timer keepalive
    _resets[:] = []
    _timers[:] = []
    gl._wdt = None

    def ki():
        raise KeyboardInterrupt

    gl._loop = ki
    try:
        gl.run()
        check("Ctrl-C: raised KeyboardInterrupt", False, "returned")
    except KeyboardInterrupt:
        check("Ctrl-C: raised KeyboardInterrupt (no reset)",
              not _resets)
    except SystemExit:
        check("Ctrl-C: raised KeyboardInterrupt (a reset instead)", False, "reset")
    finally:
        gl._loop = orig_loop
    check("Ctrl-C: Timer started to keep feeding WDT",
          any(t.period for t in _timers),
          "timers=%s" % [(t.period, t.mode) for t in _timers])

    # _loop creates WDT if run() did not
    _wdt[:] = []
    gl._wdt = None
    gl._wf.wifi["wlan"] = None
    gl._wf.wifi["state"] = "off"
    orig_sleep = gl.time.sleep_ms

    def sleep_and_stop(ms):
        raise KeyboardInterrupt

    gl.time.sleep_ms = sleep_and_stop
    try:
        gl._loop()
    except KeyboardInterrupt:
        pass
    finally:
        gl.time.sleep_ms = orig_sleep
    check("WDT created at start of _loop with 120s timeout",
          gl._wdt is not None and gl._wdt.timeout == 120000 and gl._wdt.fed >= 1,
          "wdt timeout=%s fed=%s" % (
              None if gl._wdt is None else gl._wdt.timeout,
              None if gl._wdt is None else gl._wdt.fed))

    # --- HDOP filter (fresh GGA only) --------------------------------------
    gl.log_reset()
    gl.log["full"] = False
    gl.log["file"] = os.path.join(tmpdir, "now.trk")
    gl.log["created"] = True
    gl.st.update(valid=True, date="2026-10-05", time="12:00:00",
                 lat=52.5, lon=13.4, alt=10.0, pos_at=_clock[0],
                 hdop=9.0, hdop_at=_clock[0], status="A", quality=1,
                 fixtype=3)
    gl.log["fix"] = True
    gl.log["last_sample"] = None
    gl.log_tick()
    check("HDOP: point with fresh hdop>5 is not recorded",
          gl.log["batch"] == [])
    gl.st["hdop"] = 1.2
    gl.st["hdop_at"] = _clock[0]
    gl.log["last_sample"] = None
    gl.log["last_t"] = None
    gl.log_tick()
    check("HDOP: point with hdop<=5 is recorded",
          len(gl.log["batch"]) == 1)
    check("HDOP: recorded line stores hdop",
          gl.log["batch"][0].split(",")[3] == "1.2",
          "line=%r" % gl.log["batch"][0])
    # stale hdop from a previous epoch is ignored (point still logged)
    gl.st["hdop"] = 9.0
    gl.st["hdop_at"] = _clock[0] - 10000
    gl.st["time"] = "12:00:01"
    gl.st["lat"] = 52.51
    gl.log["last_sample"] = None
    gl.log_tick()
    check("HDOP: stale hdop does not block a new sample",
          len(gl.log["batch"]) == 2, "batch=%s" % gl.log["batch"])

    # --- multi-WiFi --------------------------------------------------------
    def drain_wifi():
        for _ in range(12):
            if gl._wf.wifi["state"] in ("connected", "not found", "error",
                                    "off", "no .env"):
                return
            _clock[0] += gl.CONNECT_TIMEOUT
            gl._wf.wifi_tick()

    def start_wifi(env_text, aps, ok):
        reset_wlan()
        WLAN.scan_aps = aps
        WLAN.ok = set(ok)
        write_env(tmpdir, env_text)
        gl._wf.wifi_reset()
        gl.up_reset()
        gl._wf.wifi_start()
        drain_wifi()
        return gl._wf.wifi

    single = "SSID=home\nWPA2=secret1\nGEO_URL=https://d.example\nAPI_KEY=k\n"
    triple = (single + "SSID2=phone\nWPA2_2=secret2\n"
              "SSID3=cabin\nWPA2_3=secret3\n"
              "DEVICE_ID=Dawarich-GPS-tracker\nHOSTNAME=Dawarich-GPS-tracker\n")

    w = start_wifi(single, [("home", -40)], ["home"])
    check("wifi single-network config still connects",
          w["state"] == "connected" and w["ssid"] == "home")
    check("wifi hostname set from default/env",
          "Dawarich-GPS-tracker" in _hostnames)
    check("wifi: the status row shows SSID not password",
          dict(gl._web_rows())["wifi"] == "connected home")

    # static IP is per network; DHCP networks are not touched
    static_env = (triple + "IP=192.168.1.60\nGW=192.168.1.1\n"
                  "DNS=192.168.1.111\n")
    nets = gl._load_nets(dict(l.split("=", 1) for l in static_env.splitlines()))
    check("static ip: #1 parsed with mask default and given DNS",
          nets[0]["ip"] == ("192.168.1.60", "255.255.255.0", "192.168.1.1",
                            "192.168.1.111"), str(nets[0]["ip"]))
    check("static ip: #2 and #3 stay DHCP",
          nets[1]["ip"] is None and nets[2]["ip"] is None)
    nets = gl._load_nets({"SSID": "a", "IP": "192.168.1.60"})
    check("static ip: missing gateway falls back to DHCP", nets[0]["ip"] is None)
    nets = gl._load_nets({"SSID": "a", "IP": "192.168.1.300", "GW": "192.168.1.1"})
    check("static ip: invalid address falls back to DHCP", nets[0]["ip"] is None)
    nets = gl._load_nets({"SSID": "a", "IP": "192.168.1.60", "GW": "192.168.1.1",
                          "MASK": "255.255.0.0"})
    check("static ip: MASK given, DNS defaults to the gateway",
          nets[0]["ip"] == ("192.168.1.60", "255.255.0.0", "192.168.1.1",
                            "192.168.1.1"), str(nets[0]["ip"]))

    WLAN.ifconfig_calls = []
    w = start_wifi(static_env, [("home", -40)], ["home"])
    check("static ip: #1 connects with the static address applied",
          w["state"] == "connected"
          and WLAN.ifconfig_calls == [("192.168.1.60", "255.255.255.0",
                                       "192.168.1.1", "192.168.1.111")],
          str(WLAN.ifconfig_calls))
    WLAN.ifconfig_calls = []
    w = start_wifi(single, [("home", -40)], ["home"])
    check("static ip: a DHCP-only config never calls ifconfig",
          WLAN.ifconfig_calls == [], str(WLAN.ifconfig_calls))
    gl._wf.wifi["nets"] = [{"ssid": "home", "ip": ("192.168.1.60", "255.255.255.0",
                                               "192.168.1.1", "192.168.1.1")},
                       {"ssid": "phone", "ip": None}]
    WLAN.ifconfig_calls = []
    gl._wf._wifi_ip(WLAN(0), gl._wf.wifi["nets"][1])
    check("static ip: leaving the static net hands the interface back to DHCP",
          WLAN.ifconfig_calls == ["dhcp"],
          str(WLAN.ifconfig_calls))

    w = start_wifi(triple, [("phone", -55)], ["phone"])
    check("wifi #1 absent -> #2 used",
          w["state"] == "connected" and w["ssid"] == "phone",
          "state=%s ssid=%s connects=%s" % (w["state"], w["ssid"], WLAN.connects))

    w = start_wifi(triple, [("home", -30), ("phone", -50)], ["phone"])
    check("wifi strongest fails -> second strongest used",
          w["state"] == "connected" and w["ssid"] == "phone",
          "state=%s ssid=%s connects=%s" % (w["state"], w["ssid"], WLAN.connects))
    check("wifi tried strongest first",
          WLAN.connects and WLAN.connects[0][0] == "home")
    # pocket hotspot stronger than home: still try home first at boot
    w = start_wifi(triple, [("phone", -45), ("home", -70)], ["home", "phone"])
    check("home-first: home >= -75 dBm is tried before a stronger hotspot",
          WLAN.connects and WLAN.connects[0][0] == "home"
          and w["ssid"] == "home",
          "connects=%s ssid=%s" % (WLAN.connects, w.get("ssid")))
    w = start_wifi(triple, [("phone", -45), ("home", -80)], ["home", "phone"])
    check("home-first: home below -75 dBm is not preferred",
          WLAN.connects and WLAN.connects[0][0] == "phone",
          "connects=%s" % (WLAN.connects,))
    env_hid_home = (triple + "SSID_HIDDEN=1\n")
    w = start_wifi(env_hid_home, [("phone", -40)], ["phone"])
    check("home-first: hidden home not tried before a visible hotspot",
          WLAN.connects and WLAN.connects[0][0] == "phone"
          and w["ssid"] == "phone",
          "connects=%s ssid=%s" % (WLAN.connects, w.get("ssid")))
    w = start_wifi(env_hid_home, [("", -55), ("phone", -40)], ["home", "phone"])
    check("HID: strong empty-SSID AP prefers hidden home at boot",
          WLAN.connects and WLAN.connects[0][0] == "home"
          and w["ssid"] == "home",
          "connects=%s ssid=%s" % (WLAN.connects, w.get("ssid")))
    w = start_wifi(env_hid_home, [("", -80), ("phone", -40)], ["home", "phone"])
    check("HID: weak empty-SSID AP does not prefer hidden home",
          WLAN.connects and WLAN.connects[0][0] == "phone",
          "connects=%s" % (WLAN.connects,))
    # duplicate BSSIDs must not produce two tries of the same SSID first
    reset_wlan()
    WLAN.scan_aps = [("home", -20, b"\x01" * 6), ("home", -40, b"\x02" * 6),
                     ("phone", -50, b"\x03" * 6)]
    WLAN.ok = set(["home"])
    write_env(tmpdir, triple)
    gl._wf.wifi_reset()
    gl.up_reset()
    gl._wf.wifi_start()
    drain_wifi()
    home_tries = [c for c in WLAN.connects if c[0] == "home"]
    check("wifi duplicate BSSID: home tried once (strongest)",
          len(home_tries) == 1, "connects=%s" % (WLAN.connects,))

    w = start_wifi(triple, [("unrelated", -40)], [])
    check("wifi all absent -> offline (not connected)",
          w["state"] != "connected")
    check("wifi scan missing known SSIDs: configured nets are fallback candidates",
          [c[0] for c in WLAN.connects] == ["home", "phone", "cabin"],
          "connects=%s" % (WLAN.connects,))
    w = start_wifi(triple, [("unrelated", -40)], ["phone"])
    check("wifi scan misses saved SSIDs: #2 still connects",
          w["state"] == "connected" and w["ssid"] == "phone",
          "state=%s ssid=%s connects=%s" % (
              w["state"], w["ssid"], WLAN.connects))
    # WR-a: a good scan that lists none of them: the boot round tries every
    # configured network (12 s each, radio on), later rounds only every
    # UNLISTED_EVERY rounds; a hidden one (never listed by name) every round
    # while the scan shows some blank AP (WB-5: none, a hidden one cannot
    # be there either)
    def wr_rounds(env_text, n, aps=(("unrelated", -40),)):
        start_wifi(env_text, list(aps), [])
        tries = []
        for _ in range(n):
            WLAN.connects = []
            gl._wf.wifi["state"] = "not found"
            gl._wf.wifi["last_check"] = gl._stamp() - gl._wf.wifi["backoff"] // 1000
            gl._wf.wifi_tick()
            drain_wifi()
            tries.append([c[0] for c in WLAN.connects])
        return tries
    every = gl.UNLISTED_EVERY
    tries = wr_rounds(triple, every)
    hid = wr_rounds(env_hid_home, 2, (("unrelated", -40), ("", -80)))
    hid_none = wr_rounds(env_hid_home, 2)
    check("WR-a: unlisted networks are tried at boot and every Nth round",
          tries == [[]] * (every - 1) + [["home", "phone", "cabin"]]
          and hid == [["home"], ["home"]] and hid_none == [[], []],
          "%r %r %r" % (tries, hid, hid_none))
    # logging continues
    gl.log_reset()
    gl.log["full"] = False
    gl.st.update(valid=True, date="2026-10-05", time="18:00:00",
                 lat=52.5, lon=13.4, alt=10.0, pos_at=_clock[0],
                 hdop=1.0, hdop_at=_clock[0], status="A", quality=1,
                 fixtype=3)
    gl.log["fix"] = False
    gl.log["lost_at"] = None
    gl.log["file"] = None
    gl.log_tick()
    check("wifi all absent: offline logging still records a point",
          len(gl.log["batch"]) == 1 or gl.log["file"] is not None,
          "batch=%s file=%s" % (gl.log.get("batch"), gl.log.get("file")))

    # failover after disconnect
    w = start_wifi(triple, [("home", -40), ("phone", -70)], ["home", "phone"])
    check("wifi failover setup connected to home",
          w["state"] == "connected" and w["ssid"] == "home")
    WLAN.ok = set(["phone"])
    if WLAN.instances:
        WLAN.instances[-1]._status = 5  # beacon timeout
    WLAN.connects = []
    gl._wf.wifi_tick()
    check("wifi loss first leaves LOG (not blocking connect)",
          gl._wf.wifi["state"] != "connected" and gl._wf.at_home() is False)
    drain_wifi()
    check("wifi failover after disconnect uses the other known net",
          gl._wf.wifi["state"] == "connected" and gl._wf.wifi["ssid"] == "phone",
          "state=%s ssid=%s connects=%s" % (
              gl._wf.wifi["state"], gl._wf.wifi["ssid"], WLAN.connects))

    # scan error: config order 1 then 2
    reset_wlan()
    WLAN.scan_error = True
    WLAN.ok = set(["phone"])
    write_env(tmpdir, triple)
    gl._wf.wifi_reset()
    gl.up_reset()
    gl._wf.wifi_start()
    drain_wifi()
    check("wifi scan fail: config order reaches #2",
          gl._wf.wifi["state"] == "connected" and gl._wf.wifi["ssid"] == "phone",
          "state=%s ssid=%s" % (gl._wf.wifi["state"], gl._wf.wifi["ssid"]))

    # .bad recovery after a successful upload
    online(tmpdir)
    path = os.path.join(tmpdir, "20261005_18bad.trk")
    make_trk(path, 4)
    _post_code[0] = 400
    pump()
    check("recovery: payload error created .bad",
          os.path.exists(path + ".bad"))
    _post_code[0] = 201
    gl.up["allow_bad"] = True
    gl.up["bad_try"] = {}
    _posts[:] = []
    pump()
    rec_n = sum(len(json.loads(p_["data"].decode())["locations"]) for p_ in _posts)
    # (both: gone without its points in a 201 was data loss, and the old
    # "gone or sent" passed it)
    check("recovery: .bad retried and consumed after success path",
          not os.path.exists(path + ".bad") and rec_n == 4 and gl.up["sent"] >= 4,
          "bad=%s sent=%s posts=%s" % (
              os.path.exists(path + ".bad"), gl.up["sent"], len(_posts)))

    # --- B1: persistent 400 on 2000-pt file must not drop points -----------
    online(tmpdir)
    path = os.path.join(tmpdir, "20261005_19e1.trk")
    make_trk(path, 2000)
    _post_code[0] = 400
    for _ in range(8):
        pump()
        gl.up["next_at"] = _clock[0]
    remain = 0
    if os.path.exists(path):
        remain += gl.count_points()
    badp = path + ".bad"
    bad_n = 0
    if os.path.exists(badp):
        with open(badp, "rb") as f:
            bad_n = sum(1 for line in f if is_point(line))
    check("B1 E1: persistent 400 does not delete unsent points",
          os.path.exists(path) and remain + bad_n == 2000,
          "remain=%s bad=%s exists=%s state=%s" % (
              remain, bad_n, os.path.exists(path), gl.up["state"]))
    check("B1 E1: global payload errors stop quarantining",
          gl.up.get("fail4", 0) >= gl.MAX_GLOBAL_PAYLOAD
          and bad_n <= gl.UPLOAD_BATCH * (gl.MAX_GLOBAL_PAYLOAD - 1),
          "fail4=%s bad_n=%s" % (gl.up.get("fail4"), bad_n))

    # --- B1 E2: .bad retry + 422 must keep the quarantined file ------------
    online(tmpdir)
    path = os.path.join(tmpdir, "20261005_19e2.trk")
    make_trk(path, 10)
    _post_code[0] = 422
    pump()
    check("B1 E2: first 422 parked the batch", os.path.exists(path + ".bad"))
    _post_code[0] = 422
    gl.up["allow_bad"] = True
    gl.up["next_at"] = _clock[0]
    pump()
    check("B1 E2: .bad still on flash after retry 422",
          os.path.exists(path + ".bad"),
          "state=%s" % gl.up["state"])
    with open(path + ".bad", "rb") as f:
        still = sum(1 for line in f if is_point(line))
    check("B1 E2: quarantined points not deleted",
          still == 10, "still=%s" % still)

    # --- B1: .bad full: do not advance offset ------------------------------
    online(tmpdir)
    path = os.path.join(tmpdir, "20261005_19full.trk")
    make_trk(path, 80)
    with open(path + ".bad", "wb") as f:
        f.write(b"x" * (gl.MAX_BAD_BYTES))
    _post_code[0] = 400
    off0 = gl.read_pos(path)[0]
    pump()
    check("B1 bad-full: offset not advanced",
          gl.read_pos(path)[0] == off0 and os.path.exists(path),
          "off=%s state=%s" % (gl.read_pos(path)[0], gl.up["state"]))
    check("B1 bad-full: state is bad full",
          gl.up["state"] == "bad full")
    check("B1 bad-full: it stays so while the stuck file is there",
          gl._bad_full_left())
    later = os.path.join(tmpdir, "20261005_19later.trk")
    make_trk(later, 8)
    _posts[:] = []
    _post_code[0] = 201
    gl.up["next_at"] = _clock[0]
    pump()
    check("B1: another file's 201 does not clear BAD FULL",
          gl.up["state"] == "bad full",
          "state=%s sent=%s" % (gl.up["state"], gl.up["sent"]))
    check("B1: BAD FULL stays after another file succeeds",
          gl._bad_full_left())
    with open(path, "rb") as f:
        kept = sum(1 for line in f if is_point(line))
    check("B1 bad-full: original 80 points still in GPX",
          kept == 80)
    _post_code[0] = 201
    gl.up["hold"] = {}
    n_pump = 0
    while os.path.exists(path) and n_pump < 6:
        gl.up["next_at"] = _clock[0]
        pump()
        n_pump += 1
    check("B1: BAD FULL clears after the stuck file is gone",
          not gl._bad_full_left() and gl.up["state"] != "bad full",
          "state=%s exists=%s" % (gl.up["state"], os.path.exists(path)))

    # --- B2: 200 kB line without newline must not MemoryError/boot-loop ----
    online(tmpdir)
    path = os.path.join(tmpdir, "20261005_20long.trk")
    with open(path, "wb") as f:
        f.write(HEADER.encode())
        f.write(b"52.500000,13.400000,,,20261005T000000Z\n")
        f.write(b"A" * 200000 + b"\n")
        f.write(b"52.500100,13.400100,,,20261005T000001Z\n")
        f.write(gl.FOOTER.encode())
    n, n_ok, size, new_off, eof = gl.read_batch(path, 0)
    check("B2: 200 kB over-long line skipped, both points encoded",
          n_ok == 2 and eof,
          "n=%s n_ok=%s eof=%s" % (n, n_ok, eof))
    left = gl.count_points()
    check("B2: count_points survives a 200 kB line",
          left == 2, "left=%s" % left)
    memerr = []
    rl_name = "_rd_line" if hasattr(gl, "_rd_line") else "_readline"
    orig_rl = getattr(gl, rl_name)

    def boom_line(f):
        memerr.append(1)
        raise MemoryError("heap")

    setattr(gl, rl_name, boom_line)
    try:
        gl.up_reset()
        # (it asserted nothing: the read must have failed, and been caught)
        check("B2: count_points/up_reset catch MemoryError (no reset)",
              memerr and gl.up["left"] == 0,
              "memerr=%s left=%s" % (memerr, gl.up["left"]))
    except MemoryError:
        check("B2: count_points/up_reset catch MemoryError (it escaped)", False)
    finally:
        setattr(gl, rl_name, orig_rl)
        gl.up["url"] = "https://dawarich.example.com"
        gl.up["key"] = "secret-key"
        gl._wf.wifi["state"] = "connected"

    setattr(gl, rl_name, boom_line)
    try:
        pump()
        check("B2: upload_tick MemoryError skips the file (no infinite loop)",
              gl.up["skip"] == path and gl.up["state"] == "low mem")
    except MemoryError:
        check("B2: upload_tick MemoryError skips the file (it escaped)",
              False, "MemoryError escaped")
    finally:
        setattr(gl, rl_name, orig_rl)

    # --- B3: hotspot (non-home) keeps logging + opportunistic upload ------
    def gps_fix(lat=52.5, speed=6.0):
        gl.st.update(valid=True, date="2026-10-05", time="12:00:00",
                     lat=lat, lon=13.4, alt=10.0, pos_at=_clock[0],
                     hdop=1.0, hdop_at=_clock[0], status="A", quality=1,
                     fixtype=3, speed=speed)

    env_hot = ("SSID=home\nWPA2=h\nSSID2=PhoneHotspot\nWPA2_2=p\n"
               "GEO_URL=https://d.example\nAPI_KEY=k\n")
    w = start_wifi(env_hot, [("PhoneHotspot", -40)], ["PhoneHotspot"])
    check("B3: connected to non-home hotspot",
          w["state"] == "connected" and w["ssid"] == "PhoneHotspot"
          and w["home"] is False)
    check("B3: at_home() is False on hotspot", gl._wf.at_home() is False)
    gl.log_reset()
    gps_fix(52.50)
    gl.log["fix"] = False
    gl.log["lost_at"] = None
    gl.log["file"] = None
    gl.log["last_sample"] = None
    gl.log_tick()
    check("B3: hotspot trip still records GPS points",
          len(gl.log["batch"]) == 1 or gl.log["file"] is not None,
          "batch=%s file=%s" % (gl.log.get("batch"), gl.log.get("file")))

    current = gl.log.get("file")
    for n in os.listdir(tmpdir):
        p = os.path.join(tmpdir, n)
        if p == current:
            continue
        if n.endswith((".trk", ".trb", ".pos", ".tmp", ".bad")):
            try:
                os.remove(p)
            except OSError:
                pass
    finished = os.path.join(tmpdir, "20261004_210000.trk")
    make_trk(finished, 4)
    gl.up["url"] = "https://d.example"
    gl.up["key"] = "k"
    gl.up["next_at"] = _clock[0]
    gl.up["state"] = "idle"
    _post_code[0] = 201
    _posts[:] = []
    pump()
    check("B3: hotspot still uploads finished files in background",
          len(_posts) == 1 and not os.path.exists(finished),
          "posts=%s exists=%s state=%s" % (
              len(_posts), os.path.exists(finished), gl.up["state"]))

    w = start_wifi(env_hot, [("home", -30)], ["home"])
    check("B3: home network is marked home",
          w["state"] == "connected" and w["home"] is True)
    gl.log_reset()
    gps_fix(52.51, speed=0.0)
    gl.log["last_sample"] = None
    gl.log_tick()
    home_path = gl.log["file"]
    check("B3: home WiFi records GPS points",
          bool(gl.log["batch"]) and home_path is not None)

    # HOME STAY: two calm minutes on the home network close the track,
    # whatever the (noisy) GPS speed says; a departure opens a new one
    import random
    hs_rnd = random.Random(7)
    hs_t = [0]

    def hs_fix(lat, speed):
        _clock[0] += gl.SAMPLE
        hs_t[0] += 1
        gps_fix(lat, speed=speed)
        gl.st["time"] = "%02d:%02d:%02d" % (12 + hs_t[0] // 3600,
                                            (hs_t[0] // 60) % 60, hs_t[0] % 60)
        gl.log_tick()

    for _ in range(gl.STILL_WINDOW // 1000):
        hs_fix(52.51 + hs_rnd.uniform(-1e-4, 1e-4), hs_rnd.uniform(0, 22))
    check("HOME STAY: one calm minute is not a stay yet",
          gl.log["still"]["active"] is False and gl.log["file"] == home_path)
    for _ in range(gl.STILL_WINDOW // 1000 + 2):
        hs_fix(52.51 + hs_rnd.uniform(-1e-4, 1e-4), hs_rnd.uniform(0, 22))
    # the drift that proves the stay is never uploaded (all of it was held
    # in RAM), so the track it opened is never even created
    check("HOME STAY: two calm minutes close the track despite speed noise",
          gl.log["still"]["active"] is True and gl.log["still"]["home"] is True
          and gl.log["file"] is None and gl.log["batch"] == []
          and home_path not in gl.pending(),
          "still=%s file=%s" % (gl.log["still"]["active"], gl.log["file"]))
    n_files = len(gl.pending())
    for _ in range(20 * 60):
        hs_fix(52.51 + hs_rnd.uniform(-3e-4, 3e-4), hs_rnd.uniform(0, 22))
    check("HOME STAY: 20 min of drift at home writes nothing",
          gl.log["file"] is None and gl.log["batch"] == []
          and len(gl.pending()) == n_files and gl.log["still"]["active"])
    WLAN.scan_aps = [("home", -90)]                 # home AP out of range
    for i in range(1, 40):                          # drive away north, 6 m/s
        hs_fix(52.51 + i * 5.4e-5, 20.0)
    resumed_path = gl.log["file"]
    first = gl.log["batch"][0].split(",") if gl.log["batch"] else None
    check("HOME STAY: driving away opens a new track from the anchor",
          gl.log["still"]["active"] is False and resumed_path is not None
          and first is not None and abs(float(first[0]) - 52.51) < 3e-4,
          "file=%s first=%r" % (resumed_path, first))

    gl._wf.wifi["home"] = False
    _clock[0] += 30000
    gl.st["pos_at"] = _clock[0]
    gl.st["hdop_at"] = _clock[0]
    gl.log_tick()
    _clock[0] += gl.NEW_FILE_GAP * 1000
    gl.st["time"] = "13:30:01"
    gl.st["lat"] = 52.52
    gl.st["speed"] = 6.0
    gl.st["pos_at"] = _clock[0]
    gl.st["hdop_at"] = _clock[0]
    gl.log["last_sample"] = None
    gl.log_tick()
    check("B3: connected WiFi closes old tracks for background upload",
          resumed_path in gl.pending()
          and gl.log["file"] != resumed_path,
          "pending=%s current=%s" % (gl.pending(), gl.log.get("file")))

    # HOME2 override
    env_h2 = env_hot + "HOME2=1\n"
    w = start_wifi(env_h2, [("PhoneHotspot", -40)], ["PhoneHotspot"])
    check("B3: HOME2=1 treats hotspot as home",
          w["home"] is True, "home=%s" % w["home"])

    # --- TRK: compact track format (.trk) ----------------------------------
    saved_dir = gl.LOG_DIR
    trk_dir = os.path.join(tmpdir, "trkfmt")
    os.makedirs(trk_dir)
    gl.LOG_DIR = trk_dir
    gl._wf.wifi["state"] = "offline"
    gl.log_reset()
    gl.up.setdefault("left", 0)
    gl.st.update(valid=True, date="2026-10-05", time="12:00:05", lat=52.5,
                 lon=13.4, alt=10.0, pos_at=_clock[0], hdop=1.2,
                 hdop_at=_clock[0], status="A", quality=1, fixtype=3)
    gl.log_tick()
    rec = gl.log["batch"][0] if gl.log["batch"] else ""
    check("TRK-1: recorded point is lat,lon,ele,hdop,YYYYMMDDTHHMMSSZ",
          rec == "52.500000,13.400000,10.0,1.2,20261005T120005Z\n", repr(rec))
    check("TRK-1: new file is a .trb (binary) under LOG_DIR",
          gl.log["file"] is not None and gl.log["file"].endswith(".trb")
          and os.path.dirname(gl.log["file"]) == trk_dir,
          "file=%s" % gl.log.get("file"))

    gl.log_reset()
    gl.st.update(fixtype=2, dim=2, time="12:00:06")
    gl.log_tick()
    check("TRK-2: 2D fix leaves ele empty",
          gl.log["batch"][0:1] == ["52.500000,13.400000,,1.2,20261005T120006Z\n"],
          repr(gl.log["batch"]))

    gl.log_reset()
    f1 = os.path.join(trk_dir, "flush.trb")
    p1 = trk_line(52.5, 13.4, "2026-10-05T12:00:05Z")
    p2 = trk_line(52.6, 13.5, "2026-10-05T12:00:06Z")
    p3 = trk_line(52.7, 13.6, "2026-10-05T12:00:07Z")
    gl.log.update(file=f1, batch=[p1, p2])
    gl.flush()
    gl.log["batch"] = [p3]
    gl.flush()
    with open(f1, "rb") as f:
        raw = f.read()
    with builtins.open(f1, "rb") as f:
        raw_b = f.read()
    check("TRK-3: flush writes the header, point records, FOOTER; appends keep the "
          "footer last", raw == (HEADER + p1 + p2 + p3 + gl.FOOTER).encode()
          and raw_b.startswith(gl.HEADERB.encode())
          and raw_b.endswith(gl.FOOTER.encode())
          and raw_b.count(gl.FOOTER.encode()) == 1, repr(raw))

    rb = os.path.join(trk_dir, "read.trk")
    with open(rb, "wb") as f:
        f.write((HEADER
                 + "52.500000,13.400000,10.0,1.2,20261005T120005Z\n"
                 + "-\n"
                 + "-33.800000,-70.600000,,,20261005T120010Z\n"
                 + "52.500000,13.400000,10.0,1.0,20261005X120005Z\n"
                 + "52.500000,13.400000,10.0,1.0,2026100").encode())
    n, n_ok, size, new_off, eof = gl.read_batch(rb, 0)
    check("TRK-4: read_batch counts point lines, skips bad time and the cut-off tail",
          n == 3 and n_ok == 2 and eof is True,
          "n=%s n_ok=%s eof=%s" % (n, n_ok, eof))
    locs = json.loads(bytes(gl._body[:size]).decode())["locations"]
    check("TRK-4: Overland JSON from .trk has ISO time, altitude, accuracy, negative coords",
          len(locs) == 2
          and locs[0]["properties"]["timestamp"] == "2026-10-05T12:00:05Z"
          and locs[0]["properties"]["altitude"] == 10.0
          and abs(locs[0]["properties"]["horizontal_accuracy"] - 6.0) < 1e-6
          and locs[1]["geometry"]["coordinates"] == [-70.6, -33.8]
          and "altitude" not in locs[1]["properties"],
          json.dumps(locs)[:200])

    cnt_dir = os.path.join(tmpdir, "trkcount")
    os.makedirs(cnt_dir)
    gl.LOG_DIR = cnt_dir
    shutil.copy(rb, os.path.join(cnt_dir, "mix.trk"))
    with open(os.path.join(cnt_dir, "old.gpx"), "wb") as f:
        f.write(b'<trkpt lat="52.5" lon="13.4"><time>2026-10-05T10:00:00Z</time></trkpt>\n')
    total = gl.count_points()
    check("TRK-5: count_points counts point lines of track files only",
          total == 3, "total=%s" % total)

    check("TRK-6: a compact point line is under 50 bytes (old GPX point was 112)",
          len(trk_line(52.5, 13.4, "2026-10-05T12:00:05Z", hdop="1.2")
              .encode()) <= 50)

    qsrc = os.path.join(trk_dir, "q.trk")
    make_trk(qsrc, 3)
    _, _, _, qnew, _ = gl.read_batch(qsrc, 0)
    ok_bad = gl._append_bad(qsrc, 0, qnew)
    with open(qsrc + ".bad", "rb") as f:
        bad = f.read()
    check("TRK-7: quarantine copies only the point lines of a .trk",
          ok_bad is None and bad.count(b"\n") == 3 and b"#" not in bad,
          "ok=%s bad=%r" % (ok_bad, bad[:80]))

    # TRK-END: the footer ends a .trk. A failed longer flush, then a shorter
    # good one, leaves old point lines after "#END": dropped drift points
    # that must not be uploaded; the file still counts as complete
    end_dir = os.path.join(tmpdir, "trkend")
    os.makedirs(end_dir)
    gl.LOG_DIR = end_dir
    te = os.path.join(end_dir, "20261005_130000.trk")
    good = [trk_line(52.5 + i * 0.001, 13.4, "2026-10-05T13:00:%02dZ" % i)
            for i in range(3)]
    drift = [trk_line(53.9, 14.9, "2026-10-05T13:00:%02dZ" % (i + 10))
             for i in range(4)]
    with open(te, "wb") as f:
        f.write((HEADER + "".join(good) + gl.FOOTER + "".join(drift)
                 + "52.6,13.5,,,2026100").encode())
    n, n_ok, size, new_off, eof = gl.read_batch(te, 0)
    te_left = gl.count_points()
    online(end_dir)
    with open(te, "wb") as f:
        f.write((HEADER + "".join(good) + gl.FOOTER + "".join(drift)
                 + gl.FOOTER).encode())
    pump()
    te_locs = locations()
    check("TRK-END: reading stops at #END; what follows is not uploaded",
          (n, n_ok, eof) == (3, 3, True) and te_left == 3
          and len(te_locs) == 3 and not os.path.exists(te)
          and all(loc["geometry"]["coordinates"][1] < 53 for loc in te_locs),
          "n=%s n_ok=%s eof=%s left=%s posted=%d exists=%s" % (
              n, n_ok, eof, te_left, len(te_locs), os.path.exists(te)))

    # RB-INTO: a .trk is read with readinto into the one preallocated line
    # buffer, not f.readline(LINE_MAX) (a new LINE_MAX bytes per line)
    rb_p = os.path.join(end_dir, "20261005_140000.trk")
    make_trk(rb_p, gl.UPLOAD_BATCH + 7)
    io_calls = {"readline": 0, "readinto": 0, "foreign": 0}
    rbuf = getattr(gl, "_rbuf", None)

    class _CountFile(object):
        def __init__(self, f):
            self.f = f

        def __enter__(self):
            return self

        def __exit__(self, *a):
            self.f.close()

        def readline(self, *a):
            io_calls["readline"] += 1
            return self.f.readline(*a)

        def readinto(self, b):
            io_calls["readinto"] += 1
            if rbuf is None or (b is not rbuf
                                and getattr(b, "obj", None) is not rbuf):
                io_calls["foreign"] += 1
            return self.f.readinto(b)

        def __getattr__(self, k):
            return getattr(self.f, k)
    real_open_rb = builtins.open
    builtins.open = lambda name, *a, **k: (
        _CountFile(real_open_rb(name, *a, **k)) if name == rb_p
        else real_open_rb(name, *a, **k))
    try:
        rb_res = gl.read_batch(rb_p, 0)
        rb_res2 = gl.read_batch(rb_p, rb_res[3])
    finally:
        builtins.open = real_open_rb
    check("RB-INTO: read_batch reads into the preallocated buffer, no readline",
          io_calls["readline"] == 0 and io_calls["readinto"] > 0
          and io_calls["foreign"] == 0
          and rb_res[:2] == (gl.UPLOAD_BATCH, gl.UPLOAD_BATCH)
          and rb_res2[:2] == (7, 7) and rb_res2[4], "%r %r %r" % (
              io_calls, rb_res, rb_res2))

    # RB-SAME: the .trk JSON is byte for byte what the old per-point
    # "%.6f" / "%.1f" formatting gave (canonical bytes are copied as they
    # are, anything else is formatted as before)
    rows = [("52.512345", "13.400001", "10.0", "1.2", "20261005T120005Z"),
            ("-33.800000", "-70.600000", "", "", "20261005T120006Z"),
            ("47.5", "19", "123", "0.9", "20261005T120007Z"),
            ("-0.000000", "0.000000", "-0.0", "", "20261005T120008Z"),
            ("+47.100000", " 19.200000", "1e2", "inf", "20261005T120009Z"),
            ("47.1234567", "019.123456", "8848.86", "2", "20261005T120010Z"),
            ("90.000000", "-180.000000", "nan", "0.0", "20261005T120011Z"),
            ("47.0", "19.0", "abc", "x", "20261005T120012Z")]
    same_p = os.path.join(end_dir, "20261005_150000.trk")
    with open(same_p, "wb") as f:
        f.write((HEADER + "".join(",".join(r) + "\n" for r in rows)
                 + gl.FOOTER).encode())
    want = []
    for la, lo, el, hd, tc in rows:
        ef = float(el) if el and el not in ("abc",) else None
        if ef is not None and ef != ef or ef in (float("inf"),):
            ef = None
        hf = float(hd) if hd and hd != "x" else None
        extra = ""
        if ef is not None:
            extra += '"altitude":%.1f,' % ef
        if hf is not None and hf == hf and abs(hf) != float("inf"):
            extra += '"horizontal_accuracy":%.1f,' % (hf * gl.HDOP_M)
        iso = "%s-%s-%sT%s:%s:%sZ" % (tc[0:4], tc[4:6], tc[6:8], tc[9:11],
                                      tc[11:13], tc[13:15])
        want.append('{"type":"Feature","geometry":{"type":"Point",'
                    '"coordinates":[%.6f,%.6f]},"properties":{'
                    '"timestamp":"%s",%s"device_id":"%s"}}'
                    % (float(lo), float(la), iso, extra, gl.DEVICE_ID))
    want_b = ('{"locations":[' + ",".join(want) + "]}").encode()
    n, n_ok, size, new_off, eof = gl.read_batch(same_p, 0)
    got_b = bytes(gl._body[:size])
    check("RB-SAME: .trk Overland JSON byte-identical to the old formatting",
          (n, n_ok, eof) == (len(rows), len(rows), True) and got_b == want_b,
          "%r\n%r" % (got_b[:300], want_b[:300]))

    # RB-LONG: a point line of exactly LINE_MAX bytes is read, one byte
    # longer is skipped whole, the points around it are kept
    lm_p = os.path.join(end_dir, "20261005_160000.trk")
    pt = trk_line(52.5, 13.4, "2026-10-05T16:00:00Z", hdop="1.0")
    fit = " " * (gl.LINE_MAX - len(pt)) + pt
    over = " " * (gl.LINE_MAX + 1 - len(pt)) + pt
    with open(lm_p, "wb") as f:
        f.write((HEADER + pt + fit + over + "x" * 3000 + "\n" + pt
                 + gl.FOOTER).encode())
    n, n_ok, size, new_off, eof = gl.read_batch(lm_p, 0)
    check("RB-LONG: LINE_MAX line read, longer lines skipped, rest kept",
          len(fit) == gl.LINE_MAX and (n, n_ok, eof) == (3, 3, True)
          and new_off == os.path.getsize(lm_p), "n=%s n_ok=%s eof=%s %s" % (
              n, n_ok, eof, new_off))

    def _strict_json(b):
        """Parsed JSON, or the error: no inf / nan (invalid JSON, a 400 and
        the whole batch quarantined)."""
        def bad(c):
            raise ValueError(c)
        try:
            return json.loads(b.decode(), parse_constant=bad)
        except ValueError as e:
            return repr(e)

    # UPL-5: a finite hdop whose horizontal accuracy (* HDOP_M) is not
    # finite is left out, as an inf hdop is (it went into the JSON as inf)
    inf_p = os.path.join(end_dir, "20261005_170000.trk")
    with open(inf_p, "wb") as f:
        f.write((HEADER + "47.100000,19.100000,100.0,1e308,"
                 "20261101T100000Z\n" + gl.FOOTER).encode())
    n, n_ok, size, new_off, eof = gl.read_batch(inf_p, 0)
    j_trk = _strict_json(bytes(gl._body[:size]))
    check("UPL-5: hdop * HDOP_M not finite: no accuracy, valid JSON, the "
          "point kept",
          isinstance(j_trk, dict) and len(j_trk["locations"]) == 1
          and "horizontal_accuracy" not in j_trk["locations"][0]["properties"],
          repr(j_trk)[:300])

    # UPL-6: a point time that is no UTC time (month 13, day 32, Feb 30,
    # hour 24, minute 60, second 60) is no point, as _kb_time has it
    bad_t = ("20261301T100000Z", "20261032T100000Z", "20260230T100000Z",
             "20261101T240000Z", "20261101T106000Z", "20261101T100060Z",
             "20261100T100000Z", "20240229T100000Z", "20990101T000000Z")
    tm_p = os.path.join(end_dir, "20261005_180000.trk")
    with open(tm_p, "wb") as f:
        f.write((HEADER + "".join("47.1,19.1,1.0,1.0,%s\n" % t_
                                     for t_ in bad_t) + gl.FOOTER).encode())
    n, n_ok, size, new_off, eof = gl.read_batch(tm_p, 0)
    j_tm = _strict_json(bytes(gl._body[:size]))
    want_t = ["2024-02-29T10:00:00Z", "2099-01-01T00:00:00Z"]
    got_t = ([x["properties"]["timestamp"] for x in j_tm["locations"]]
             if isinstance(j_tm, dict) else j_tm)
    check("UPL-6: a point time out of range (month, day, hour, minute, "
          "second) is skipped",
          (n, n_ok) == (9, 2) and got_t == want_t, repr((n, n_ok, got_t)))

    # UPL-LATLON: a latitude past +-90 or a longitude past +-180 is a line
    # counted but no point; +-90 and +-180 themselves are points
    ll_p = os.path.join(end_dir, "20261005_190000.trk")
    with open(ll_p, "wb") as f:
        f.write((HEADER + "".join(
            "%s,%s,1.0,1.0,20261101T1000%02dZ\n" % (la_, lo_, i_)
            for i_, (la_, lo_) in enumerate(
                (("91.000000", "19.100000"), ("-90.500000", "19.100000"),
                 ("47.100000", "181.000000"), ("47.100000", "-180.000001"),
                 ("90.000000", "-180.000000"))))
            + gl.FOOTER).encode())
    n, n_ok, size, new_off, eof = gl.read_batch(ll_p, 0)
    j_ll = _strict_json(bytes(gl._body[:size]))
    got_ll = ([x["geometry"]["coordinates"] for x in j_ll["locations"]]
              if isinstance(j_ll, dict) else j_ll)
    check("UPL-LATLON: lat 91 / -90.5, lon 181 / -180.000001 are no points; "
          "90, -180 is",
          (n, n_ok) == (5, 1) and got_ll == [[-180.0, 90.0]],
          repr((n, n_ok, got_ll)))

    gl.LOG_DIR = saved_dir

    # --- K1: keepalive deinit + deadline -----------------------------------
    _resets[:] = []
    _timers[:] = []
    gl._wdt = WDT(timeout=gl.WDT_TIMEOUT)
    gl._keep = None
    gl._running = False
    orig_loop = gl._loop

    def ki():
        raise KeyboardInterrupt

    gl._loop = ki
    try:
        gl.run()
    except KeyboardInterrupt:
        pass
    finally:
        gl._loop = orig_loop
    t0 = _timers[-1] if _timers else None
    check("K1: Ctrl-C starts a keepalive Timer",
          t0 is not None and t0.callback is not None)
    fed0 = gl._wdt.fed
    t0.callback(t0)
    check("K1: callback feeds WDT before the deadline",
          gl._wdt.fed > fed0)
    _clock[0] += gl.KEEPALIVE_MAX + 1
    t0.callback(t0)
    check("K1: after KEEPALIVE_MAX the timer is deinited",
          getattr(t0, "deinited", False) is True)
    fed1 = gl._wdt.fed
    t0.callback(t0)
    check("K1: after deadline the WDT is no longer fed",
          gl._wdt.fed == fed1)

    gl._wdt = WDT(timeout=gl.WDT_TIMEOUT)
    gl._keep = t0
    t0.deinited = False
    gl._running = False
    orig_loop2 = gl._loop

    def stop_now():
        raise KeyboardInterrupt

    gl._loop = stop_now
    try:
        gl.run()
    except KeyboardInterrupt:
        pass
    finally:
        gl._loop = orig_loop2
    check("K1: run() deinit's the previous keepalive Timer",
          t0.deinited is True)

    gl._running = True
    gl._keep_from = _clock[0]
    fed2 = gl._wdt.fed
    if _timers:
        cb = _timers[-1].callback
        if cb:
            cb(_timers[-1])
    check("K1: callback does not feed while _running",
          gl._wdt.fed == fed2)
    gl._running = False

    # --- K2: boot-failure counter ------------------------------------------
    RTC.mem = b""
    boot_path = os.path.join(ROOT, "main.py")
    boot_src = _slurp(boot_path)
    boot_ns = {
        "Pin": Pin, "RTC": RTC, "machine": sys.modules["machine"],
        "time": time, "__name__": "boot_helpers",
    }
    exec(compile(boot_src, boot_path, "exec"), boot_ns)
    check("K2: fresh boot-fail counter is 0",
          boot_ns["_boot_fail_get"]() == 0)
    boot_ns["_boot_fail_set"](2)
    check("K2: RTC memory stores the counter",
          boot_ns["_boot_fail_get"]() == 2)
    check("K2: delay grows with the counter and caps at 30s",
          boot_ns["_boot_fail_delay"](1) == 5
          and boot_ns["_boot_fail_delay"](2) == 10
          and boot_ns["_boot_fail_delay"](10) == 30)
    _resets[:] = []
    RTC.mem = b"4"
    did = boot_ns["_boot_handle_error"]()
    check("K2: 5th failure drops to REPL (no reset)",
          did is False and boot_ns["_boot_fail_get"]() >= 5)
    RTC.mem = b"%d" % boot_ns["BOOT_FAIL_MAX"]
    printed = []
    real_print = (print if not isinstance(__builtins__, dict)
                  else __builtins__["print"])

    def cap(*a, **k):
        printed.append(" ".join(str(x) for x in a))

    if isinstance(__builtins__, dict):
        __builtins__["print"] = cap
    else:
        __builtins__.print = cap
    try:
        # (bounded: a regression that starts the logger here ran the real
        # loop for ever, the suite hung)
        k2_ran = _loop_limit(boot_ns["_boot_start"])
    finally:
        if isinstance(__builtins__, dict):
            __builtins__["print"] = real_print
        else:
            __builtins__.print = real_print
    check("K2: at BOOT_FAIL_MAX the logger is not started (REPL)",
          any("REPL" in line for line in printed) and not k2_ran,
          repr((k2_ran, printed[-5:])))

    # --- K3: delayed CONNECTING does not block GPS sampling ----------------
    reset_wlan()
    WLAN.scan_aps = [("PhoneHotspot", -40)]
    WLAN.ok = set(["PhoneHotspot"])
    WLAN.delay = 8
    write_env(tmpdir, env_hot)
    gl._wf.wifi_reset()
    gl.up_reset()
    t_before = _clock[0]
    gl._wf.wifi_start()
    dt = _clock[0] - t_before
    check("K3: wifi_start does not sleep CONNECT_TIMEOUT",
          dt < gl.CONNECT_TIMEOUT,
          "dt=%s state=%s" % (dt, gl._wf.wifi["state"]))
    check("K3: still connecting after one tick",
          gl._wf.wifi["state"] == "connecting")
    gl.log_reset()
    gps_fix(52.52)
    gl.log["fix"] = False
    gl.log["lost_at"] = None
    gl.log["file"] = None
    gl.log["last_sample"] = None
    gl.log_tick()
    check("K3: GPS sampling continues while WiFi is CONNECTING",
          len(gl.log["batch"]) == 1 or gl.log["file"] is not None,
          "batch=%s file=%s" % (gl.log.get("batch"), gl.log.get("file")))
    # one wifi_tick must not jump CONNECT_TIMEOUT of clock
    t_before = _clock[0]
    gl._wf.wifi_tick()
    check("K3: wifi_tick is non-blocking (no 12s sleep)",
          _clock[0] - t_before < 1000,
          "dt=%s" % (_clock[0] - t_before))
    WLAN.delay = 0

    # --- K4: point that does not fit must not drop the remainder -----------
    online(tmpdir)
    path = os.path.join(tmpdir, "20261005_22k4.trk")
    make_trk(path, 100)
    orig_id = gl.DEVICE_ID
    orig_body = gl._body
    gl.DEVICE_ID = "X" * 32
    gl._body = bytearray(16 * 256 + 32)
    n, n_ok, size, new_off, eof = gl.read_batch(path, 0)
    check("K4: undersized buffer returns eof=False when a point does not fit",
          n_ok > 0 and n_ok < 50 and eof is False,
          "n=%s n_ok=%s eof=%s" % (n, n_ok, eof))
    _post_code[0] = 201
    gl.up["next_at"] = _clock[0]
    # simulate commit of that partial batch
    gl.commit_offset(path, n, new_off, eof)
    check("K4: commit_offset does not delete the remainder",
          os.path.exists(path),
          "exists=%s eof=%s" % (os.path.exists(path), eof))
    rest = 0
    with open(path, "rb") as f:
        f.seek(new_off)
        while True:
            line = f.readline()
            if not line:
                break
            if is_point(line):
                rest += 1
    check("K4: unread points remain in the file",
          n_ok + rest == 100,
          "n_ok=%s rest=%s" % (n_ok, rest))
    gl.DEVICE_ID = orig_id
    gl._body = orig_body

    # --- K5: DEVICE_ID / HOSTNAME validation -------------------------------
    check("K5: quote in DEVICE_ID falls back to default",
          gl._safe_name('foo"bar', "Dawarich-GPS-tracker")
          == "Dawarich-GPS-tracker")
    check("K5: backslash in DEVICE_ID falls back",
          gl._safe_name("foo\\bar", "Dawarich-GPS-tracker")
          == "Dawarich-GPS-tracker")
    check("K5: 80-char DEVICE_ID falls back",
          gl._safe_name("X" * 80, "Dawarich-GPS-tracker")
          == "Dawarich-GPS-tracker")
    check("K5: valid 32-char id accepted",
          gl._safe_name("A" * 32, "d") == "A" * 32)
    check("K5: hostname rejects underscore and dots",
          gl._safe_name("bad_name.host", "Dawarich-GPS-tracker", host=True)
          == "Dawarich-GPS-tracker")
    check("K5: hostname accepts hyphen",
          gl._safe_name("esp32-gps", "d", host=True) == "esp32-gps")
    write_env(tmpdir, 'SSID=home\nWPA2=x\nDEVICE_ID="quoted"\n'
              "GEO_URL=https://d.example\nAPI_KEY=k\n")
    gl._wf.wifi_reset()
    gl.up_reset()
    reset_wlan()
    WLAN.ok = set()
    gl._wf.wifi_start()
    # quotes are stripped by load_env, "quoted" becomes quoted (valid)
    check("K5: surrounding quotes stripped by load_env",
          gl.DEVICE_ID == "quoted")
    write_env(tmpdir, "SSID=home\nWPA2=x\nDEVICE_ID=bad\"id\n"
              "GEO_URL=https://d.example\nAPI_KEY=k\n")
    gl._wf.wifi_reset()
    gl._wf.wifi_start()
    check("K5: embedded quote in DEVICE_ID uses default (valid JSON)",
          gl.DEVICE_ID == "Dawarich-GPS-tracker")
    # the firmware's own upload body (it was a JSON the test built itself)
    k5_path = os.path.join(tmpdir, "20261005_23k5.trk")
    make_trk(k5_path, 3)
    k5_n, k5_ok, k5_size = gl.read_batch(k5_path, 0)[:3]
    try:
        k5_locs = json.loads(bytes(gl._body[:k5_size]))["locations"]
    except (ValueError, KeyError, TypeError) as e:
        k5_locs = repr(e)
    os.remove(k5_path)
    check("K5: the default device_id gives a valid upload body",
          isinstance(k5_locs, list) and len(k5_locs) == 3 == k5_ok
          and all(p_["properties"]["device_id"] == "Dawarich-GPS-tracker"
                  for p_ in k5_locs), repr(k5_locs)[:300])

    # --- K6: hidden SSID tried after / when nothing visible ----------------
    env_hid = (env_hot + "SSID2_HIDDEN=1\n")
    w = start_wifi(env_hid, [("home", -40)], ["home"])
    # visible home first; hidden phone after if home fails
    reset_wlan()
    WLAN.scan_aps = [("home", -40)]
    WLAN.ok = set(["PhoneHotspot"])
    write_env(tmpdir, env_hid)
    gl._wf.wifi_reset()
    gl.up_reset()
    gl._wf.wifi_start()
    drain_wifi()
    check("K6 W3: hidden #2 tried after visible #1 fails",
          gl._wf.wifi["state"] == "connected" and gl._wf.wifi["ssid"] == "PhoneHotspot",
          "state=%s ssid=%s connects=%s" % (
              gl._wf.wifi["state"], gl._wf.wifi["ssid"], WLAN.connects))
    reset_wlan()
    WLAN.scan_aps = []  # none of ours visible
    WLAN.ok = set(["PhoneHotspot"])
    write_env(tmpdir, env_hid)
    gl._wf.wifi_reset()
    gl.up_reset()
    gl._wf.wifi_start()
    drain_wifi()
    check("K6: empty scan falls back through configured networks",
          [c[0] for c in WLAN.connects] == ["home", "PhoneHotspot"],
          "connects=%s" % (WLAN.connects,))
    check("K6: hidden net connects when not in the scan",
          gl._wf.wifi["state"] == "connected" and gl._wf.wifi["ssid"] == "PhoneHotspot")

    # --- K7: a leftover fail reason does not fail a good net at once --------
    reset_wlan()
    WLAN.scan_aps = [("home", -30), ("PhoneHotspot", -50)]
    WLAN.ok = set(["PhoneHotspot"])
    WLAN.stale_fail = 2
    WLAN.leftover = 4  # STAT_WRONG_PASSWORD leftover
    write_env(tmpdir, env_hot)
    gl._wf.wifi_reset()
    gl.up_reset()
    gl._wf.wifi_start()
    # first poll may still be leftover; advance a little but not the timeout
    for _ in range(6):
        _clock[0] += 200
        gl._wf.wifi_tick()
        if gl._wf.wifi["state"] == "connected":
            break
    check("K7: leftover status does not immediately fail a good net",
          gl._wf.wifi["state"] in ("connecting", "connected"),
          "state=%s ssid=%s connects=%s" % (
              gl._wf.wifi["state"], gl._wf.wifi.get("ssid"), WLAN.connects))
    WLAN.stale_fail = 0
    drain_wifi()
    check("K7: good net still reached after leftover clears",
          gl._wf.wifi["state"] == "connected",
          "state=%s ssid=%s" % (gl._wf.wifi["state"], gl._wf.wifi.get("ssid")))

    # --- E4 / E5 Retry-After clamp -----------------------------------------
    online(tmpdir)
    path = os.path.join(tmpdir, "20261005_23ra.trk")
    make_trk(path, 5)
    _post_code[0] = 429
    _post_headers[0] = {"Retry-After": "-3"}
    gl.up["backoff"] = 8 * gl.BACKOFF_START   # (as http429: not START anyway)
    pump()
    check("E4: negative Retry-After clamped to BACKOFF_START",
          gl.up["next_at"] == _clock[0] + gl.BACKOFF_START,
          "next_at=%s" % gl.up["next_at"])
    online(tmpdir)
    path = os.path.join(tmpdir, "20261005_24ra.trk")
    make_trk(path, 5)
    _post_code[0] = 503
    _post_headers[0] = {"Retry-After": "604800"}
    pump()
    check("E5: 7-day Retry-After clamped to BACKOFF_MAX",
          gl.up["next_at"] == _clock[0] + gl.BACKOFF_MAX,
          "next_at=%s" % gl.up["next_at"])
    # E6: a Retry-After inside the clamp is taken as it is: a 503's 120 s,
    # a 401's 60 s (not AUTH_BACKOFF)
    e6 = []
    for code_, ra_, n_ in ((503, "120", "25ra"), (401, "60", "26ra")):
        online(tmpdir)
        path = os.path.join(tmpdir, "20261005_%s.trk" % n_)
        make_trk(path, 5)
        _post_code[0] = code_
        _post_headers[0] = {"Retry-After": ra_}
        pump()
        e6.append(gl.up["next_at"] - _clock[0])
        if os.path.exists(path):
            os.remove(path)
    check("E6: Retry-After 120 on a 503 and 60 on a 401 are the wait",
          e6 == [120000, 60000], repr(e6))
    _post_code[0] = 201
    _post_headers[0] = {}

    # --- orphan .trk.bad.pos -----------------------------------------------
    online(tmpdir)
    orphan_bad = os.path.join(tmpdir, "gone.trk.bad.pos")
    with open(orphan_bad, "w") as f:
        f.write("0\n")
    gl.up_reset()
    gl.up["url"] = "https://dawarich.example.com"
    gl.up["key"] = "secret-key"
    check("orphan .trk.bad.pos cleaned by up_reset",
          not os.path.exists(orphan_bad))

    # HOME1=0 override
    env_nh = "SSID=cafe\nWPA2=x\nHOME1=0\nGEO_URL=https://d.example\nAPI_KEY=k\n"
    w = start_wifi(env_nh, [("cafe", -40)], ["cafe"])
    check("HOME1=0: network #1 is not home",
          w["home"] is False, "home=%s" % w["home"])

    # --- REG1: no str.isalnum (MicroPython 1.29) ---------------------------
    src = _slurp(os.path.join(ROOT, "gps_logger.py"))
    check("REG1: gps_logger.py does not call str.isalnum()",
          ".isalnum(" not in src)
    check("REG1: _ok_char accepts the README default id",
          gl._safe_name("Dawarich-GPS-tracker", "x")
          == "Dawarich-GPS-tracker")
    check("REG1: _ok_char rejects a quote without isalnum",
          gl._safe_name('bad"id', "Dawarich-GPS-tracker")
          == "Dawarich-GPS-tracker")

    # --- roam home from hotspot --------------------------------------------
    env_hot = ("SSID=home\nWPA2=h\nSSID2=PhoneHotspot\nWPA2_2=p\n"
               "GEO_URL=https://d.example\nAPI_KEY=k\n")
    w = start_wifi(env_hot, [("PhoneHotspot", -40)], ["PhoneHotspot"])
    check("roam setup: on hotspot",
          w["ssid"] == "PhoneHotspot" and w["home"] is False)
    WLAN.scan_aps = [("home", -40), ("PhoneHotspot", -50)]
    WLAN.ok = set(["home", "PhoneHotspot"])
    WLAN.connects = []
    gl._wf.wifi["roam_at"] = gl._stamp() - gl.ROAM_CHECK // 1000
    gl._wf.wifi_tick()
    drain_wifi()
    check("roam: switches to visible home >= -75 dBm",
          gl._wf.wifi["state"] == "connected" and gl._wf.wifi["ssid"] == "home"
          and gl._wf.at_home() is True,
          "state=%s ssid=%s" % (gl._wf.wifi["state"], gl._wf.wifi.get("ssid")))

    w = start_wifi(env_hot, [("PhoneHotspot", -40)], ["PhoneHotspot"])
    WLAN.scan_aps = [("home", -40), ("PhoneHotspot", -50)]
    WLAN.ok = set(["PhoneHotspot"])  # home connect fails
    WLAN.connects = []
    gl._wf.wifi["roam_at"] = gl._stamp() - gl.ROAM_CHECK // 1000
    gl._wf.wifi_tick()
    drain_wifi()
    check("roam: failed home switch returns to the hotspot",
          gl._wf.wifi["state"] == "connected" and gl._wf.wifi["ssid"] == "PhoneHotspot",
          "state=%s ssid=%s connects=%s" % (
              gl._wf.wifi["state"], gl._wf.wifi.get("ssid"), WLAN.connects))

    w = start_wifi(env_hot, [("PhoneHotspot", -40)], ["PhoneHotspot"])
    WLAN.scan_aps = [("home", -80), ("PhoneHotspot", -40)]
    WLAN.ok = set(["home", "PhoneHotspot"])
    WLAN.connects = []
    gl._wf.wifi["roam_at"] = gl._stamp() - gl.ROAM_CHECK // 1000
    gl._wf.wifi_tick()
    check("roam: weak home (< -75 dBm) is ignored",
          gl._wf.wifi["ssid"] == "PhoneHotspot" and WLAN.connects == [],
          "ssid=%s connects=%s" % (gl._wf.wifi.get("ssid"), WLAN.connects))

    w = start_wifi(env_hid_home, [("phone", -40)], ["phone"])
    check("HID roam setup: on hotspot",
          w["ssid"] == "phone" and w["home"] is False)
    WLAN.scan_aps = [("", -55), ("phone", -40)]
    WLAN.ok = set(["home", "phone"])
    WLAN.connects = []
    gl.st["speed"] = None
    gl._wf.wifi["failed"].pop(b"home", None)
    gl._wf.wifi["roam_at"] = gl._stamp() - gl.ROAM_CHECK // 1000
    gl._wf.wifi_tick()
    check("HID: roam tries hidden home when empty-SSID AP is strong",
          WLAN.connects and WLAN.connects[0][0] == "home",
          "connects=%s" % (WLAN.connects,))
    WLAN.ok = set(["phone"])
    drain_wifi()
    WLAN.scan_aps = [("phone", -40)]
    WLAN.connects = []
    if WLAN.instances:
        WLAN.instances[-1]._status = 3
    gl._wf.wifi["state"] = "connected"
    gl._wf.wifi["home"] = False
    gl._wf.wifi["ssid"] = "phone"
    gl._wf.wifi["roam_at"] = gl._stamp() - gl.ROAM_CHECK // 1000
    gl._wf.wifi_tick()
    check("HID: no empty-SSID AP does not roam to hidden home",
          WLAN.connects == [],
          "connects=%s" % (WLAN.connects,))

    # stronger neighbouring hidden AP must not steal the roam BSSID
    w = start_wifi(env_hid_home, [("phone", -40)], ["phone"])
    check("HID neighbour setup: on hotspot",
          w["ssid"] == "phone" and w["home"] is False)
    neighbour = b"\x0a" * 6
    home_b = b"\x01" * 6
    WLAN.scan_aps = [("", -40, neighbour), ("", -65, home_b), ("phone", -40)]
    WLAN.ok = set(["home", "phone"])
    WLAN.connects = []
    gl.st["speed"] = None
    gl._wf.wifi["failed"].pop(b"home", None)
    gl._wf.wifi["roam_at"] = gl._stamp() - gl.ROAM_CHECK // 1000
    gl._wf.wifi_tick()
    check("HID: roam does not pin to a stronger neighbour hidden AP",
          WLAN.connects and WLAN.connects[0][0] == "home"
          and WLAN.connects[0][2] is None,
          "connects=%s" % (WLAN.connects,))
    WLAN.ok = set(["phone"])
    drain_wifi()
    if WLAN.instances:
        WLAN.instances[-1]._status = 3
    gl._wf.wifi["state"] = "connected"
    gl._wf.wifi["home"] = False
    gl._wf.wifi["ssid"] = "phone"
    gl._wf.wifi["roam_backoff"] = gl.ROAM_BACKOFF_MAX
    gl._wf.wifi["moved_at"] = gl._stamp() - 60
    gl._wf.wifi["roam_at"] = gl._stamp()
    gl._wf.wifi["failed"].pop(b"home", None)
    gl.st.update(valid=True, date="2026-10-05", time="18:00:00",
                 lat=52.5, lon=13.4, pos_at=_clock[0], speed=0,
                 status="A", quality=1, fixtype=3)
    WLAN.connects = []
    gl._wf.wifi_tick()
    check("HID: stop after driving does not reset backoff on empty-SSID-only",
          (gl._wf.wifi.get("roam_backoff") or 0) == gl.ROAM_BACKOFF_MAX
          and WLAN.connects == [],
          "backoff=%s connects=%s" % (
              gl._wf.wifi.get("roam_backoff"), WLAN.connects))
    gl.st["speed"] = None

    raised = False
    try:
        WLAN(0).config("bssid")
    except ValueError:
        raised = True
    check("HID: mock config('bssid') raises ValueError (v1.29)",
          raised)

    w = start_wifi(env_hid_home, [("phone", -40)], ["phone"])
    WLAN.scan_aps = [("", -55, neighbour), ("phone", -40)]
    WLAN.ok = set(["phone"])
    WLAN.connects = []
    gl.st["speed"] = None
    gl._wf.wifi["failed"].pop(b"home", None)
    gl._wf.wifi["roam_backoff"] = gl.ROAM_CHECK
    gl._wf.wifi["roam_at"] = gl._stamp() - gl.ROAM_CHECK // 1000
    gl._wf.wifi_tick()
    drain_wifi()
    check("HID: failed hidden-home roam keeps the 5 min interval",
          (gl._wf.wifi.get("roam_backoff") or 0) == gl.ROAM_CHECK,
          "backoff=%s" % gl._wf.wifi.get("roam_backoff"))
    if WLAN.instances:
        WLAN.instances[-1]._status = 3
    gl._wf.wifi["state"] = "connected"
    gl._wf.wifi["home"] = False
    gl._wf.wifi["ssid"] = "phone"
    for _ in range(5):
        _clock[0] += gl.FAIL_HOLD
        gl._wf.wifi["failed"].pop(b"home", None)
        gl._wf.wifi["roam_at"] = gl._stamp() - gl.ROAM_CHECK // 1000
        if WLAN.instances:
            WLAN.instances[-1]._status = 3
        gl._wf.wifi["state"] = "connected"
        gl._wf.wifi["home"] = False
        gl._wf.wifi["ssid"] = "phone"
        gl._wf.wifi_tick()
        drain_wifi()
    check("HID: repeated hidden-home fails do not grow backoff",
          (gl._wf.wifi.get("roam_backoff") or 0) == gl.ROAM_CHECK,
          "backoff=%s" % gl._wf.wifi.get("roam_backoff"))

    # WR-31: five neighbours' hidden APs taking turns as the strongest one:
    # each hidden-home try drops the hotspot for >= 12 s. Failed hidden
    # roams grow their own hold (10, 20, 40, 60 min); the visible-home
    # check stays at ROAM_CHECK
    w = start_wifi(env_hid_home, [("phone", -40)], ["phone"])
    WLAN.ok = set(["phone"])
    gl.st["speed"] = None
    WLAN.connects = []
    for i in range(24):                  # 2 h of ROAM_CHECKs
        _clock[0] += gl.ROAM_CHECK
        WLAN.scan_aps = [("", -50, bytes([0x20 + i % 5]) * 6),
                         ("phone", -40)]
        gl._wf.wifi["roam_at"] = gl._stamp() - gl.ROAM_CHECK // 1000
        if WLAN.instances:
            WLAN.instances[-1]._status = 3
        gl._wf.wifi["state"] = "connected"
        gl._wf.wifi["home"] = False
        gl._wf.wifi["ssid"] = "phone"
        gl._wf.wifi_tick()
        drain_wifi()
    hid_tries = len([c for c in WLAN.connects if c[0] == "home"])
    check("WR-31: failed hidden-home roams back off (not every 5 min)",
          1 <= hid_tries <= 6
          and (gl._wf.wifi.get("roam_backoff") or 0) == gl.ROAM_CHECK,
          "tries=%d backoff=%s" % (hid_tries, gl._wf.wifi.get("roam_backoff")))

    # exponential roam backoff (wrong home PSK / unseen home)
    w = start_wifi(env_hot, [("PhoneHotspot", -40)], ["PhoneHotspot"])
    WLAN.scan_aps = [("home", -40), ("PhoneHotspot", -50)]
    WLAN.ok = set(["PhoneHotspot"])
    WLAN.connects = []
    gl.st["speed"] = None
    gl._wf.wifi["roam_at"] = gl._stamp() - gl.ROAM_CHECK // 1000
    gl._wf.wifi_tick()
    drain_wifi()
    check("roam backoff: failed home switch doubles the interval",
          (gl._wf.wifi.get("roam_backoff") or 0) >= gl.ROAM_CHECK * 2,
          "roam_backoff=%s" % gl._wf.wifi.get("roam_backoff"))
    WLAN.connects = []
    if WLAN.instances:
        WLAN.instances[-1]._status = 3
    gl._wf.wifi["state"] = "connected"
    gl._wf.wifi["home"] = False
    gl._wf.wifi.update(ssid="PhoneHotspot", ssid_key=b"PhoneHotspot")
    gl._wf.wifi["roam_at"] = gl._stamp() - gl.ROAM_CHECK // 1000
    gl._wf.wifi_tick()
    check("roam backoff: 5 min later does not retry a failed roam",
          WLAN.connects == [],
          "connects=%s backoff=%s" % (WLAN.connects, gl._wf.wifi.get("roam_backoff")))
    WLAN.connects = []
    _clock[0] += gl.FAIL_HOLD
    gl._wf.wifi["failed"].pop(b"home", None)
    gl._wf.wifi["roam_at"] = gl._stamp() - gl._wf.wifi["roam_backoff"] // 1000
    gl._wf.wifi_tick()
    check("roam backoff: retries after the doubled interval",
          WLAN.connects and WLAN.connects[0][0] == "home",
          "connects=%s" % (WLAN.connects,))
    WLAN.ok = set(["PhoneHotspot"])
    drain_wifi()
    if WLAN.instances:
        WLAN.instances[-1]._status = 3
    gl._wf.wifi["state"] = "connected"
    gl._wf.wifi["home"] = False
    gl._wf.wifi.update(ssid="PhoneHotspot", ssid_key=b"PhoneHotspot")
    gl._wf.wifi["roam_backoff"] = gl.ROAM_CHECK
    WLAN.scan_aps = [("PhoneHotspot", -40)]
    WLAN.connects = []
    gl.st.update(valid=True, date="2026-10-05", time="18:00:00",
                 lat=52.5, lon=13.4, pos_at=_clock[0], speed=0,
                 status="A", quality=1, fixtype=3)
    for _ in range(6):
        gl._wf.wifi["roam_at"] = gl._stamp() - gl.ROAM_CHECK // 1000
        gl._wf.wifi_tick()
        drain_wifi()
        if WLAN.instances:
            WLAN.instances[-1]._status = 3
        gl._wf.wifi["state"] = "connected"
        gl._wf.wifi["home"] = False
        gl._wf.wifi.update(ssid="PhoneHotspot", ssid_key=b"PhoneHotspot")
    check("roam backoff: unseen home keeps the 5 min interval",
          (gl._wf.wifi.get("roam_backoff") or 0) == gl.ROAM_CHECK
          and WLAN.connects == [],
          "backoff=%s connects=%s" % (
              gl._wf.wifi.get("roam_backoff"), WLAN.connects))
    # long trip then home appears: still due in 5 min, not 45–60
    gl._wf.wifi["failed"].pop(b"home", None)
    _clock[0] += gl.FAIL_HOLD
    WLAN.scan_aps = [("home", -55), ("PhoneHotspot", -40)]
    WLAN.ok = set(["home", "PhoneHotspot"])
    WLAN.connects = []
    if WLAN.instances:
        WLAN.instances[-1]._status = 3
    gl._wf.wifi["state"] = "connected"
    gl._wf.wifi["home"] = False
    gl._wf.wifi.update(ssid="PhoneHotspot", ssid_key=b"PhoneHotspot")
    gl._wf.wifi["roam_at"] = gl._stamp() - gl.ROAM_CHECK // 1000
    gl._wf.wifi_tick()
    check("roam: after a long hotspot trip, visible home is tried at 5 min",
          WLAN.connects and WLAN.connects[0][0] == "home",
          "connects=%s backoff=%s" % (
              WLAN.connects, gl._wf.wifi.get("roam_backoff")))
    WLAN.ok = set(["PhoneHotspot"])
    drain_wifi()
    gl.st["speed"] = 50
    gl.st["pos_at"] = _clock[0]
    WLAN.scan_aps = [("home", -40), ("PhoneHotspot", -50)]
    WLAN.ok = set(["home", "PhoneHotspot"])
    WLAN.connects = []
    if WLAN.instances:
        WLAN.instances[-1]._status = 3
    gl._wf.wifi["state"] = "connected"
    gl._wf.wifi["home"] = False
    gl._wf.wifi.update(ssid="PhoneHotspot", ssid_key=b"PhoneHotspot")
    gl._wf.wifi["roam_backoff"] = gl.ROAM_CHECK
    gl._wf.wifi["roam_at"] = gl._stamp() - gl.ROAM_CHECK // 1000
    gl._wf.wifi_tick()
    check("roam: skip scan while moving >= 5 km/h",
          WLAN.connects == [],
          "connects=%s" % (WLAN.connects,))
    # stale speed (no fresh fix) must not block
    gl._wf.wifi["failed"].pop(b"home", None)
    gl.st["pos_at"] = _clock[0] - gl._rcv.STALE - 1
    gl.st["speed"] = 50
    WLAN.connects = []
    if WLAN.instances:
        WLAN.instances[-1]._status = 3
    gl._wf.wifi["state"] = "connected"
    gl._wf.wifi["home"] = False
    gl._wf.wifi.update(ssid="PhoneHotspot", ssid_key=b"PhoneHotspot")
    gl._wf.wifi["roam_at"] = gl._stamp() - gl.ROAM_CHECK // 1000
    gl._wf.wifi_tick()
    check("roam: stale speed does not skip the home scan",
          WLAN.connects and WLAN.connects[0][0] == "home",
          "connects=%s" % (WLAN.connects,))
    gl.st["pos_at"] = _clock[0]
    gl.st["speed"] = None
    WLAN.ok = set(["PhoneHotspot"])
    drain_wifi()
    if WLAN.instances:
        WLAN.instances[-1]._status = 3
    gl._wf.wifi["state"] = "connected"
    gl._wf.wifi["home"] = False
    gl._wf.wifi.update(ssid="PhoneHotspot", ssid_key=b"PhoneHotspot")
    gl._wf.wifi["failed"].pop(b"home", None)
    gl._wf.wifi["roam_backoff"] = gl.ROAM_BACKOFF_MAX
    gl._wf.wifi["moved_at"] = gl._stamp() - 60
    gl.st["speed"] = 0
    gl.st["pos_at"] = _clock[0]
    WLAN.connects = []
    if WLAN.instances:
        WLAN.instances[-1]._status = 3
    gl._wf.wifi["state"] = "connected"
    gl._wf.wifi["home"] = False
    gl._wf.wifi.update(ssid="PhoneHotspot", ssid_key=b"PhoneHotspot")
    gl._wf.wifi["roam_at"] = gl._stamp()
    gl._wf.wifi_tick()
    check("roam: stop after driving resets backoff and scans",
          (gl._wf.wifi.get("roam_backoff") or 0) == gl.ROAM_CHECK
          and WLAN.connects and WLAN.connects[0][0] == "home",
          "backoff=%s connects=%s" % (
              gl._wf.wifi.get("roam_backoff"), WLAN.connects))
    gl.st["speed"] = None

    # --- K-LL: v1.29 beacon timeout is CONNECTING --------------------------
    w = start_wifi(env_hot, [("home", -30), ("PhoneHotspot", -70)],
                   ["home", "PhoneHotspot"])
    check("LL setup: on home", w["ssid"] == "home")
    if WLAN.instances:
        WLAN.instances[-1]._status = 1  # STAT_CONNECTING, as real v1.29
        WLAN.instances[-1]._recover = 3
    WLAN.connects = []
    gl._wf.wifi_tick()
    check("LL1: first drop is 'lost', not a stale connecting fail",
          gl._wf.wifi["state"] == "lost" and b"home" not in gl._wf.wifi["failed"])
    for _ in range(3):
        gl._wf.wifi_tick()
    check("LL1: IDF auto-reconnect restores home within grace",
          gl._wf.wifi["state"] == "connected" and gl._wf.wifi["ssid"] == "home"
          and gl._wf.at_home() is True,
          "state=%s ssid=%s failed=%s" % (
              gl._wf.wifi["state"], gl._wf.wifi.get("ssid"), gl._wf.wifi["failed"]))

    w = start_wifi(env_hot, [("home", -30), ("PhoneHotspot", -70)],
                   ["home", "PhoneHotspot"])
    if WLAN.instances:
        WLAN.instances[-1]._status = 1
        WLAN.instances[-1]._recover = 0  # stays CONNECTING
    WLAN.ok = set(["PhoneHotspot"])
    WLAN.connects = []
    gl._wf.wifi_tick()
    _clock[0] += gl.LOST_GRACE
    drain_wifi()
    check("LL1 long drop: after grace, failover does not use stale try_at",
          gl._wf.wifi["state"] == "connected" and gl._wf.wifi["ssid"] == "PhoneHotspot",
          "state=%s ssid=%s" % (gl._wf.wifi["state"], gl._wf.wifi.get("ssid")))

    # --- K7 leftover: do not fail a good net / double backoff --------------
    reset_wlan()
    WLAN.scan_aps = [("home", -40)]
    WLAN.ok = set(["home"])
    WLAN.stale_fail = 4
    WLAN.leftover = 4
    write_env(tmpdir, "SSID=home\nWPA2=h\nGEO_URL=https://d.example\nAPI_KEY=k\n")
    gl._wf.wifi_reset()
    gl.up_reset()
    gl._wf.wifi_start()
    b0 = gl._wf.wifi["backoff"]
    for _ in range(6):
        _clock[0] += 200
        gl._wf.wifi_tick()
        if gl._wf.wifi["state"] == "connected":
            break
    check("K7: leftover AUTH_FAIL does not mark a good net failed",
          gl._wf.wifi["state"] == "connected" and b"home" not in gl._wf.wifi["failed"],
          "state=%s failed=%s" % (gl._wf.wifi["state"], gl._wf.wifi["failed"]))
    check("K7: leftover does not double the reconnect backoff",
          gl._wf.wifi["backoff"] == gl.WIFI_RETRY,
          "backoff=%s start=%s" % (gl._wf.wifi["backoff"], b0))

    # --- connect() OSError moves to the next candidate ---------------------
    reset_wlan()
    WLAN.scan_aps = [("home", -20), ("PhoneHotspot", -40)]
    WLAN.ok = set(["PhoneHotspot"])
    WLAN.connect_error = "home"
    write_env(tmpdir, env_hot)
    gl._wf.wifi_reset()
    gl.up_reset()
    gl._wf.wifi_start()
    drain_wifi()
    check("K3-1: connect() OSError fails over to the next SSID",
          gl._wf.wifi["state"] == "connected" and gl._wf.wifi["ssid"] == "PhoneHotspot",
          "state=%s ssid=%s" % (gl._wf.wifi["state"], gl._wf.wifi.get("ssid")))
    WLAN.connect_error = None

    # --- per-file backoff: one stuck file does not block the others --------
    online(tmpdir)
    stuck = os.path.join(tmpdir, "20261001_000000.trk")
    later = os.path.join(tmpdir, "20261005_000000.trk")
    make_trk(stuck, 200)
    _post_code[0] = 400
    pumps = 0
    while stuck not in (gl.up.get("hold") or {}) and pumps < 8:
        pump()
        gl.up["next_at"] = _clock[0]
        pumps += 1
    check("HOL: oldest file is held after global payload errors",
          stuck in (gl.up.get("hold") or {}),
          "hold=%s pumps=%s" % (gl.up.get("hold"), pumps))
    make_trk(later, 8)
    _posts[:] = []
    _post_code[0] = 201
    gl.up["next_at"] = _clock[0]
    gl.up["sent"] = 0
    pump()
    check("HOL: newer file uploads while the oldest is held",
          (not os.path.exists(later) or gl.up["sent"] > 0)
          and os.path.exists(stuck),
          "later=%s sent=%s stuck=%s posts=%s" % (
              os.path.exists(later), gl.up["sent"], os.path.exists(stuck),
              len(_posts)))

    # --- hotspot-only rotate; keep fix; never drop a failed write ----------
    rot_dir = os.path.join(tmpdir, "rot")
    os.mkdir(rot_dir)
    gl.LOG_DIR = rot_dir
    open_path = os.path.join(rot_dir, "open.trk")
    make_trk(open_path, 3)
    gl.log_reset()
    gl._wf.wifi["state"] = "connected"
    gl._wf.wifi["home"] = False
    gl.log["file"] = open_path
    gl.log["created"] = True
    gl.log["points"] = 3
    gl.log["file_at"] = gl._stamp() - gl.NEW_FILE_GAP - 1
    gl.log["last_flush"] = gl._stamp() - gl.FLUSH // 1000 - 1
    gl.log["batch"] = []
    gl.log["prev"] = (52.5, 13.4)
    gl.log["last_t"] = "2026-10-05T18:00:00Z"
    gl.st.update(valid=True, date="2026-10-05", time="18:00:00",
                 lat=52.5, lon=13.4, alt=10.0, pos_at=_clock[0],
                 hdop=1.0, hdop_at=_clock[0], status="A", quality=1,
                 fixtype=3)
    gl.log["fix"] = True
    gl.log["last_sample"] = _clock[0]
    gl.log_tick()
    check("rotate: hotspot file older than 5 min is closed so it can upload",
          gl.log["file"] is None,
          "file=%s" % gl.log.get("file"))
    check("rotate: fix/prev kept (parking does not reopen a file)",
          gl.log["fix"] is True and gl.log["prev"] == (52.5, 13.4))

    gl.log["file"] = open_path
    gl.log["created"] = True
    gl.log["file_at"] = gl._stamp() - gl.NEW_FILE_GAP - 1
    gl.log["last_flush"] = gl._stamp() - gl.FLUSH // 1000 - 1
    gl.log["points"] = 3
    gl._wf.wifi["state"] = "offline"
    gl._wf.wifi["home"] = False
    gl.log_tick()
    check("rotate: offline does not close an open file",
          gl.log["file"] == open_path)

    gl._wf.wifi["state"] = "connected"
    gl._wf.wifi["home"] = True
    gl.log["file_at"] = gl._stamp() - gl.NEW_FILE_GAP - 1
    gl.log["last_flush"] = gl._stamp() - gl.FLUSH // 1000 - 1
    gl.log_tick()
    check("rotate: home net closes an old file so it can upload",
          gl.log["file"] is None)

    # failed flush must keep the batch (no drop of up to 60 s of points)
    gl._wf.wifi["state"] = "connected"
    gl._wf.wifi["home"] = False
    gl.log["file"] = open_path
    gl.log["created"] = True
    gl.log["file_at"] = gl._stamp() - gl.NEW_FILE_GAP - 1
    gl.log["last_flush"] = gl._stamp() - gl.FLUSH // 1000 - 1
    keep_pt = trk_line(52.5, 13.4, "2026-10-05T00:00:00Z")
    gl.log["batch"] = [keep_pt]
    gl.log["err"] = 0
    import builtins
    orig_open = builtins.open

    def _fail_open(*a, **k):
        raise OSError("flash")

    builtins.open = _fail_open
    try:
        gl.log_tick()
        n0 = len(gl.log["batch"])
        opens = [0]
        real_fail = _fail_open

        def _count_fail(*a, **k):
            opens[0] += 1
            raise OSError("flash")

        builtins.open = _count_fail
        for i in range(30):
            _clock[0] += 1000
            gl.st.update(valid=True, date="2026-10-05",
                         time="18:%02d:%02d" % ((i + 1) // 60, (i + 1) % 60),
                         lat=52.5 + i * 0.0002, lon=13.4, alt=10.0,
                         pos_at=_clock[0], hdop=1.0, hdop_at=_clock[0],
                         status="A", quality=1, fixtype=3)
            gl.log_tick()
    finally:
        builtins.open = orig_open
    check("rotate: failed write keeps the batch and the file",
          keep_pt in gl.log["batch"] and gl.log["file"] == open_path
          and gl.log["err"] >= 1,
          "batch=%s file=%s err=%s" % (
              gl.log["batch"], gl.log.get("file"), gl.log.get("err")))
    check("ROT-8: write errors keep sampling into RAM (retry at FLUSH)",
          len(gl.log["batch"]) > n0 and opens[0] <= 2,
          "batch=%s n0=%s opens=%s" % (
              len(gl.log["batch"]), n0, opens[0]))

    # ROT-1: 1 h offline driving → one file
    drive_dir = os.path.join(tmpdir, "drive")
    os.mkdir(drive_dir)
    gl.LOG_DIR = drive_dir
    gl.log_reset()
    gl._wf.wifi["state"] = "offline"
    gl._wf.wifi["home"] = False
    gl.log["file"] = None
    seen = set()
    for i in range(3600):
        _clock[0] += 1000
        gl.st.update(valid=True, date="2026-10-05",
                     time="%02d:%02d:%02d" % (i // 3600, (i // 60) % 60, i % 60),
                     lat=52.5 + i * 0.0001, lon=13.4, alt=10.0,
                     pos_at=_clock[0], hdop=1.0, hdop_at=_clock[0],
                     status="A", quality=1, fixtype=3)
        gl.log_tick()
        if gl.log["file"]:
            seen.add(gl.log["file"])
    gl.flush()
    disk = [n for n in os.listdir(drive_dir) if n.endswith((".trk", ".trb"))]
    check("ROT-1: 1 h offline driving is one file",
          len(seen) == 1 and len(disk) == 1,
          "seen=%s disk=%s points=%s" % (seen, disk, gl.log.get("points")))

    # ROT-2: parking produces no stream of files
    park_dir = os.path.join(tmpdir, "park")
    os.mkdir(park_dir)
    gl.LOG_DIR = park_dir
    gl.log_reset()
    gl._wf.wifi["state"] = "offline"
    gl._wf.wifi["home"] = False
    gl.log["prev"] = (52.5, 13.4)
    gl.log["last_t"] = "2026-10-05T00:00:00Z"
    gl.log["file"] = None
    gl.log["fix"] = True
    for i in range(3600):
        _clock[0] += 1000
        gl.st.update(valid=True, date="2026-10-05",
                     time="%02d:%02d:%02d" % (i // 3600, (i // 60) % 60, i % 60),
                     lat=52.5, lon=13.4, alt=10.0, pos_at=_clock[0],
                     hdop=1.0, hdop_at=_clock[0], status="A", quality=1,
                     fixtype=3)
        gl.log_tick()
    gl.flush()
    park_disk = [n for n in os.listdir(park_dir) if n.endswith((".trk", ".trb"))]
    park_lines = []
    for n in park_disk:
        with open(os.path.join(park_dir, n)) as f:
            park_lines += [l for l in f if l.count(",") == 4]
    # a stay writes its anchor every STILL_HEARTBEAT, all into one file
    check("ROT-2: 1 h parked offline is one file of anchor points",
          len(park_disk) == 1 and len(park_lines) <= 14
          and all(l.split(",")[2] == "" for l in park_lines),
          "file=%s disk=%s lines=%d" % (gl.log.get("file"), park_disk,
                                         len(park_lines)))

    # hotspot parking: the first point opens a file, the stay closes it and
    # rotates its anchor file every STILL_FILE; MIN_MOVE opens no others
    hot_dir = os.path.join(tmpdir, "hotpark")
    os.mkdir(hot_dir)
    gl.LOG_DIR = hot_dir
    gl.log_reset()
    gl._wf.wifi["state"] = "connected"
    gl._wf.wifi["home"] = False
    gl.log["file"] = None
    gl.log["fix"] = False
    gl.log["prev"] = None
    opened = set()
    for i in range(3600):
        _clock[0] += 1000
        gl.st.update(valid=True, date="2026-10-05",
                     time="%02d:%02d:%02d" % (i // 3600, (i // 60) % 60, i % 60),
                     lat=52.5, lon=13.4, alt=10.0, pos_at=_clock[0],
                     hdop=1.0, hdop_at=_clock[0], status="A", quality=1,
                     fixtype=3)
        gl.log_tick()
        if gl.log["file"]:
            opened.add(gl.log["file"])
    gl.flush()
    hot_disk = [n for n in os.listdir(hot_dir) if n.endswith((".trk", ".trb"))]
    check("ROT-2: hotspot parking does not keep opening files",
          len(opened) <= 1 + 3600000 // gl.STILL_FILE + 1
          and len(hot_disk) <= 1 + 3600000 // gl.STILL_FILE + 1,
          "opened=%s disk=%s file=%s" % (opened, hot_disk, gl.log.get("file")))

    # --- close() error: drop batch only if the new size actually landed ----
    close_dir = os.path.join(tmpdir, "close")
    os.mkdir(close_dir)
    gl.LOG_DIR = close_dir
    extra_pt = trk_line(52.51, 13.41, "2026-10-05T00:00:02Z")

    def _gpx_pts(path):
        if not os.path.exists(path):
            return 0
        with open(path, "rb") as f:             # (a .trb as its text)
            return sum(1 for line in f if is_point(line))

    orig_open = builtins.open

    def _close_wrap(rollback):
        def _open(path, *a, **k):
            existed = os.path.exists(path)
            backup = None
            if rollback and existed:
                bf = orig_open(path, "rb")
                try:
                    backup = bf.read()
                finally:
                    bf.close()
            inner = orig_open(path, *a, **k)

            class _W(object):
                def seek(self, *x, **y):
                    return inner.seek(*x, **y)

                def tell(self):
                    return inner.tell()

                def read(self, *x, **y):
                    return inner.read(*x, **y)

                def write(self, *x, **y):
                    return inner.write(*x, **y)

                def close(self):
                    inner.close()
                    if rollback:
                        if not existed:
                            try:
                                os.remove(path)
                            except OSError:
                                pass
                        elif backup is not None:
                            rf = orig_open(path, "wb")
                            try:
                                rf.write(backup)
                            finally:
                                rf.close()
                    raise OSError("close")

            return _W()
        return _open

    gl.log_reset()
    close_path = os.path.join(close_dir, "c.trb")
    make_trb(close_path, 2)
    gl.log.update(file=close_path, created=True, points=2, batch=[extra_pt])
    builtins.open = _close_wrap(False)
    try:
        gl.flush()
        gl.flush()
    finally:
        builtins.open = orig_open
    check("ROT-11: close() with data on flash does not rewrite the batch",
          _gpx_pts(close_path) == 3 and gl.log["batch"] == [],
          "n_pts=%s batch=%s" % (_gpx_pts(close_path), gl.log["batch"]))

    # WF-5: LittleFS rollback on append — keep the batch, no lost points
    make_trb(close_path, 2)
    gl.log.update(file=close_path, created=True, points=2, batch=[extra_pt],
                  err=0, new_seg=False, good_size=os.path.getsize(close_path))
    builtins.open = _close_wrap(True)
    try:
        gl.flush()
    finally:
        builtins.open = orig_open
    check("WF-5: append close rollback keeps the batch",
          extra_pt in gl.log["batch"] and _gpx_pts(close_path) == 2,
          "batch=%s n_pts=%s created=%s" % (
              gl.log["batch"], _gpx_pts(close_path), gl.log.get("created")))
    gl.flush()
    check("WF-5: later flush writes the kept points",
          _gpx_pts(close_path) == 3 and gl.log["batch"] == [],
          "n_pts=%s" % _gpx_pts(close_path))

    # WF-6: create close rollback — file missing, created=False, batch kept
    new_path = os.path.join(close_dir, "new.trb")
    gl.log.update(file=new_path, created=False, points=0, batch=[extra_pt],
                  err=0, new_seg=False)
    builtins.open = _close_wrap(True)
    try:
        gl.flush()
    finally:
        builtins.open = orig_open
    check("WF-6: create close rollback does not claim the file exists",
          gl.log["created"] is False and extra_pt in gl.log["batch"]
          and not os.path.exists(new_path),
          "created=%s exists=%s batch=%s" % (
              gl.log.get("created"), os.path.exists(new_path), gl.log["batch"]))
    gl.flush()
    check("WF-6: later flush creates the file with the kept points",
          gl.log["created"] is True and os.path.exists(new_path)
          and _gpx_pts(new_path) == 1 and gl.log["batch"] == [],
          "created=%s n_pts=%s" % (gl.log.get("created"), _gpx_pts(new_path)))

    # M3-3: MemoryError mid-write commits a partial file; retry must
    # overwrite from the last good footer (append) or rewrite (create).
    def _partial_open(fail_on, cut):
        writes = [0]

        def _open(path, *a, **k):
            inner = orig_open(path, *a, **k)

            class _W(object):
                def seek(self, *x, **y):
                    return inner.seek(*x, **y)

                def tell(self):
                    return inner.tell()

                def read(self, *x, **y):
                    return inner.read(*x, **y)

                def write(self, data):
                    writes[0] += 1
                    if writes[0] == fail_on:
                        inner.write(data[:cut])
                        raise MemoryError("heap")
                    return inner.write(data)

                def close(self):
                    inner.close()

            return _W()

        return _open

    part_path = os.path.join(close_dir, "part.trb")
    make_trb(part_path, 2)
    good = os.path.getsize(part_path)
    gl.log.update(file=part_path, created=True, points=2, batch=[extra_pt],
                  err=0, new_seg=False, good_size=good)
    builtins.open = _partial_open(2, 3)  # point ok, 3 bytes of FOOTER
    try:
        gl.flush()
    finally:
        builtins.open = orig_open
    check("WF-7: append MemoryError keeps the batch and created",
          extra_pt in gl.log["batch"] and gl.log["created"] is True
          and gl.log.get("good_size") == good,
          "batch=%s created=%s good=%s" % (
              gl.log["batch"], gl.log.get("created"), gl.log.get("good_size")))
    gl.flush()
    with orig_open(part_path, "rb") as f:
        part_body = f.read()
    merged = extra_pt.encode()[:20] + extra_pt.encode()
    check("WF-7: append retry from good_size does not merge lines",
          _gpx_pts(part_path) == 3 and gl.log["batch"] == []
          and extra_pt.encode() in part_body and merged not in part_body
          and part_body.endswith(gl.FOOTER.encode()),
          "n_pts=%s tail=%r" % (_gpx_pts(part_path), part_body[-80:]))

    create_part = os.path.join(close_dir, "create_part.trb")
    gl.log.update(file=create_part, created=False, points=0, batch=[extra_pt],
                  err=0, new_seg=False, good_size=None)
    builtins.open = _partial_open(2, 10)  # header ok, 10 bytes of point
    try:
        gl.flush()
    finally:
        builtins.open = orig_open
    check("WF-8: create MemoryError leaves created=False",
          gl.log["created"] is False and extra_pt in gl.log["batch"]
          and gl.log.get("good_size") is None,
          "created=%s batch=%s good=%s" % (
              gl.log.get("created"), gl.log["batch"], gl.log.get("good_size")))
    gl.flush()
    with orig_open(create_part, "rb") as f:
        create_body = f.read()
    check("WF-8: create retry rewrites from scratch with a valid header",
          gl.log["created"] is True and gl.log["batch"] == []
          and _gpx_pts(create_part) == 1
          and create_body.startswith(gl.HEADERB.encode())
          and create_body.endswith(gl.FOOTER.encode()),
          "created=%s n_pts=%s head=%r" % (
              gl.log.get("created"), _gpx_pts(create_part), create_body[:80]))

    # M7: transient stat/open EIO must not flip created=False (wb would wipe)
    eio_path = os.path.join(close_dir, "eio.trb")
    make_trb(eio_path, 112)
    eio_pts = _gpx_pts(eio_path)
    gl.log.update(file=eio_path, created=True, points=112, batch=[extra_pt],
                  err=0, new_seg=False, good_size=os.path.getsize(eio_path))
    orig_stat = os.stat

    def _eio_open(path, *a, **k):
        raise OSError(5, "EIO")

    def _eio_stat(path):
        if path == eio_path:
            raise OSError(5, "EIO")
        return orig_stat(path)

    os.stat = _eio_stat
    builtins.open = _eio_open
    try:
        gl.flush()
    finally:
        builtins.open = orig_open
        os.stat = orig_stat
    check("WF-9: transient EIO keeps created=True and the trip on flash",
          gl.log["created"] is True and extra_pt in gl.log["batch"]
          and _gpx_pts(eio_path) == eio_pts,
          "created=%s n_pts=%s batch=%s" % (
              gl.log.get("created"), _gpx_pts(eio_path), gl.log["batch"]))
    gl.flush()
    check("WF-9: later flush appends without wiping the trip",
          _gpx_pts(eio_path) == eio_pts + 1 and gl.log["batch"] == [],
          "n_pts=%s" % _gpx_pts(eio_path))

    gone_path = os.path.join(close_dir, "gone.trb")
    make_trb(gone_path, 2)
    gl.log.update(file=gone_path, created=True, points=2, batch=[extra_pt],
                  err=0, new_seg=False, good_size=os.path.getsize(gone_path))
    os.remove(gone_path)
    gl.flush()
    check("WF-9: ENOENT on append sets created=False",
          gl.log["created"] is False and extra_pt in gl.log["batch"],
          "created=%s batch=%s" % (gl.log.get("created"), gl.log["batch"]))
    gl.flush()
    check("WF-9: ENOENT retry recreates the file",
          gl.log["created"] is True and _gpx_pts(gone_path) == 1,
          "created=%s n_pts=%s" % (gl.log.get("created"), _gpx_pts(gone_path)))

    trunc_path = os.path.join(close_dir, "trunc.trb")
    make_trb(trunc_path, 2)
    with orig_open(trunc_path, "rb") as f:
        trunc_raw = f.read()
    with orig_open(trunc_path, "wb") as f:
        f.write(trunc_raw[:-3])
    gl.log.update(file=trunc_path, created=True, points=2, batch=[extra_pt],
                  err=0, new_seg=False, good_size=len(trunc_raw))
    gl.flush()
    wf10 = gl.log["file"]
    gl.flush()
    gl.log.update(file=None, created=False)
    check("WF-10: a footer not where it was: no append after a guess, the batch goes "
          "on in a new file",
          wf10 != trunc_path and _gpx_pts(wf10) == 1 and gl.log["batch"] == []
          and _gpx_pts(trunc_path) == 2,
          "%r n=%s" % (wf10, _gpx_pts(trunc_path)))

    # new trip during a write error starts a new track segment
    gl.log.update(file=close_path, created=True, points=2, batch=[extra_pt],
                  fix=False, lost_at=gl._stamp() - gl.NEW_FILE_GAP - 1,
                  last_flush=gl._stamp(), prev=(52.5, 13.4), new_seg=False,
                  wfail=True, online=False)
    gl.st.update(valid=True, date="2026-10-05", time="19:00:00",
                 lat=52.6, lon=13.5, alt=10.0, pos_at=_clock[0],
                 hdop=1.0, hdop_at=_clock[0], status="A", quality=1, fixtype=3)
    gl.log_tick()
    check("APRÓ-2: new trip while flush failed sets new_seg",
          gl.log.get("new_seg") is True and gl.log.get("file") == close_path
          and any("52.600000" in p for p in gl.log["batch"]),
          "new_seg=%s prev=%s file=%s batch=%s" % (
              gl.log.get("new_seg"), gl.log.get("prev"), gl.log.get("file"),
              gl.log.get("batch")))

    # --- empty / EOF .bad must be deleted, not spun (~50 read_batch/s) -----
    online(tmpdir)
    empty_bad = os.path.join(tmpdir, "empty.trk.bad")
    with open(empty_bad, "wb"):
        pass
    reads = [0]
    orig_batch = gl.read_batch

    def _count_batch(*a, **k):
        reads[0] += 1
        return orig_batch(*a, **k)

    gl.read_batch = _count_batch
    gl.up["allow_bad"] = True
    gl.up["next_at"] = _clock[0]
    gl.upload_tick()
    check("BUSY: empty .bad is deleted",
          not os.path.exists(empty_bad),
          "exists=%s" % os.path.exists(empty_bad))
    n1 = reads[0]
    _clock[0] += 20
    gl.upload_tick()
    check("BUSY: empty .bad does not spin (next_at in the future)",
          reads[0] == n1,
          "reads %s -> %s next_at=%s now=%s" % (
              n1, reads[0], gl.up["next_at"], _clock[0]))

    eof_bad = os.path.join(tmpdir, "tail.trk.bad")
    with open(eof_bad, "wb") as f:
        f.write(b"52.500000,13.400000,,,20261005T000000Z\n")
    gl.write_offset(eof_bad, os.path.getsize(eof_bad))
    gl.up["allow_bad"] = True
    gl.up["next_at"] = _clock[0]
    reads[0] = 0
    gl.upload_tick()
    check("BUSY: .bad with .pos at EOF is deleted (power-loss commit)",
          not os.path.exists(eof_bad) and not os.path.exists(eof_bad + ".pos"),
          "bad=%s pos=%s" % (os.path.exists(eof_bad),
                             os.path.exists(eof_bad + ".pos")))
    n2 = reads[0]
    _clock[0] += 20
    gl.upload_tick()
    check("BUSY: EOF .bad does not spin",
          reads[0] == n2,
          "reads %s -> %s" % (n2, reads[0]))
    gl.read_batch = orig_batch

    # --- boot-fail is not cleared on import; WDT counts; _boot_ok clears --
    RTC.mem = b"2"
    check("K2: _boot_ok is not run at import",
          gl._boot_ok_done is False)
    gl._boot_ok()
    check("K2: _boot_ok clears RTC memory",
          RTC.mem.startswith(b"0"))
    RTC.mem = b"3"
    gl._boot_ok_done = False
    n = gl._boot_fail_bump()
    check("K2: run-crash bump increments the counter",
          n == 4, "n=%s" % n)

    _reset_cause[0] = 3  # WDT_RESET
    RTC.mem = b"4"
    boot_path = os.path.join(ROOT, "main.py")
    boot_src = _slurp(boot_path)
    boot_ns = {
        "Pin": Pin, "RTC": RTC, "machine": sys.modules["machine"],
        "time": time, "__name__": "boot_helpers",
    }
    exec(compile(boot_src, boot_path, "exec"), boot_ns)
    boot_ns["_boot_note_wdt"]()
    check("K2: WDT reset_cause increments boot_fail",
          boot_ns["_boot_fail_get"]() >= 5)

    _reset_cause[0] = 1
    RTC.mem = b"2"
    seen = []
    fake = types.ModuleType("gps_logger")

    def fake_run():
        seen.append(boot_ns["_boot_fail_get"]())
        raise RuntimeError("init crash")

    fake.run = fake_run
    prev = sys.modules.get("gps_logger")
    sys.modules["gps_logger"] = fake
    try:
        boot_ns["_boot_start"]()
    except SystemExit:
        pass
    finally:
        if prev is not None:
            sys.modules["gps_logger"] = prev
        else:
            sys.modules.pop("gps_logger", None)
    check("K2: import does not reset the boot-fail counter",
          seen and seen[0] == 2,
          "seen=%s rtc=%s" % (seen, RTC.mem))
    _reset_cause[0] = 1

    # BOOT-DOC: README, the diag docstring and the page say what main.py /
    # run() do and what machine.reset_cause() means on MicroPython 1.29
    # (ports/esp32/modmachine.c: 1 PWRON incl. brownout, 2 HARD incl.
    # panic and machine.reset(), 3 WDT, 4 DEEPSLEEP, 5 SOFT; there is no 6)
    readme = _docs_text()
    with open(os.path.join(ROOT, "web.html")) as f:
        page_boot = f.read()
    guard = readme[readme.index("**Boot loop guard:**"):]
    guard = " ".join(guard[:min(x for x in (guard.find("\n\n**"), guard.find("\n\n#"))
                                if x > 0)].split())
    import inspect
    run_src = inspect.getsource(gl.run)
    check("BOOT-DOC: boot loop guard text matches main.py and run()",
          "time.sleep(1)" in run_src and "_boot_fail_bump()" in run_src
          and boot_ns["BOOT_FAIL_MAX"] == 5 and "at 5" in guard
          and [boot_ns["_boot_fail_delay"](n) for n in (1, 2, 7)]
          == [5, 10, 30] and "5 s, 10 s" in guard and "30 s" in guard
          and "after 1 s (no growing delay)" in guard
          and "counted at the next boot, no delay" in guard
          and gl.BOOT_OK_MS == 60000 and "60 s (`BOOT_OK_MS`)" in guard
          and "panic" in guard, guard[:300])
    check("BOOT-DOC: boot causes as MicroPython 1.29 numbers them (no 6)",
          "6 crash" not in readme and "6 crash" not in gl._diag_boot.__doc__
          and "2 hard reset" in readme and "5 soft reset" in readme
          and "2 hard reset" in gl._diag_boot.__doc__
          and 'var BOOT = {0: "other reset", 1: "power on", 2: "hard reset", '
              '3: "watchdog", 4: "deep sleep", 5: "soft reset"};' in page_boot)

    # K2-6: BOOT_OK_MS is counted from the first _loop iteration, not run()
    src = _slurp(os.path.join(ROOT, "gps_logger.py"))
    check("K2-6: _loop measures BOOT_OK from loop_start",
          "loop_start = time.ticks_ms()" in src
          and "ticks_diff(now, loop_start)" in src)
    check("ticks: wifi lost makes the next round due at once (last_check a Stamp, no wrap)",
          'wifi["last_check"] = L._stamp() - wifi["backoff"] // 1000'
          in _slurp(os.path.join(ROOT, "gps_wifi.py")))
    gl._rcv.reset()
    gl.log_reset()
    gl._wf.wifi_reset()
    gl.up_reset()
    gl._wf.wifi["wlan"] = None
    gl.st["start"] = _clock[0] - gl.BOOT_OK_MS - 5000
    RTC.mem = b"3"
    gl._boot_ok_done = False
    orig_sleep = time.sleep_ms
    loops = [0]

    def _one_short(ms):
        _clock[0] += 20
        loops[0] += 1
        raise KeyboardInterrupt()

    time.sleep_ms = _one_short
    try:
        gl._loop()
    except KeyboardInterrupt:
        pass
    finally:
        time.sleep_ms = orig_sleep
    check("K2-6: first _loop iter does not clear even if run() started long ago",
          RTC.mem.startswith(b"3") and gl._boot_ok_done is False,
          "rtc=%s done=%s" % (RTC.mem, gl._boot_ok_done))

    RTC.mem = b"3"
    gl._boot_ok_done = False
    loops[0] = 0

    def _advance_ok(ms):
        _clock[0] += gl.BOOT_OK_MS
        loops[0] += 1
        if loops[0] >= 2:
            raise KeyboardInterrupt()

    time.sleep_ms = _advance_ok
    try:
        gl._loop()
    except KeyboardInterrupt:
        pass
    finally:
        time.sleep_ms = orig_sleep
    check("K2-6: BOOT_OK_MS of _loop clears the boot-fail counter",
          RTC.mem.startswith(b"0") and gl._boot_ok_done is True,
          "rtc=%s done=%s loops=%s" % (RTC.mem, gl._boot_ok_done, loops[0]))

    # restore logger after fake import swap
    gl = _reload_logger() if "gps_logger" in sys.modules else __import__("gps_logger")

finally:
    shutil.rmtree(tmpdir, ignore_errors=True)
