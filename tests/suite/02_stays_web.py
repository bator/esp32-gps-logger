# Part 2 of the suite (tests/test_gps_logger.py runs it): see
# tests/suite/README.md. Run in the runner's namespace, in order.


# --- Review fixes: home gate, .env comments, ticks wrap, NMEA validity ------
gl = _reload_logger()
rv_dir = tempfile.mkdtemp(prefix="gpxlog-rv-")
try:
    gl.LOG_DIR = rv_dir
    gl._rcv.reset()
    gl.log_reset()
    gl._wf.wifi_reset()
    gl.up_reset()
    rv_sec = [0]

    def rv_fix(lat, speed):
        s = rv_sec[0]
        rv_sec[0] += 1
        gl.st.update(valid=True, date="2026-10-17",
                     time="%02d:%02d:%02d" % (12 + s // 3600, (s // 60) % 60,
                                              s % 60),
                     lat=lat, lon=19.0, alt=100.0, pos_at=_clock[0],
                     hdop=1.0, hdop_at=_clock[0], status="A", quality=1,
                     fixtype=3, speed=speed)

    # REVIEW-2: trailing comments on flag / IP / name keys
    env_p = os.path.join(rv_dir, "env")
    with open(env_p, "w") as f:
        f.write("SSID=home\nWPA2=pa#ss word\n"
                "IP=192.168.1.60  # car\nGW=192.168.1.1\n"
                "MASK=255.255.255.0   # optional\n"
                "DNS=192.168.1.111    # optional, defaults to GW\n"
                "SSID2=Phone#1\nWPA2_2=x\nHOME2=1  # treat as home\n"
                "IP2=10.0.0.5\nGW2=10.0.0.1\nDNS2=10.0.0.999\n"
                "DEVICE_ID=car-1 # id\n")
    rv_nets = gl._load_nets(gl.load_env(env_p))
    check("REVIEW-2: trailing comment does not drop DNS to the gateway",
          rv_nets[0]["ip"] == ("192.168.1.60", "255.255.255.0",
                               "192.168.1.1", "192.168.1.111"),
          repr(rv_nets[0]["ip"]))
    check("REVIEW-2: password and SSID with '#' are kept verbatim",
          rv_nets[0]["pw"] == "pa#ss word" and rv_nets[1]["ssid"] == "Phone#1")
    check("REVIEW-2: HOME2 flag with a trailing comment is honoured",
          rv_nets[1]["home"] is True)
    check("REVIEW-2: invalid DNS2 falls back to GW2",
          rv_nets[1]["ip"] == ("10.0.0.5", "255.255.255.0", "10.0.0.1",
                               "10.0.0.1"), repr(rv_nets[1]["ip"]))
    reset_wlan()
    gl.ENV_FILE = env_p
    gl._wf.wifi_reset()
    gl._wf.wifi_start()
    check("REVIEW-2: DEVICE_ID with a trailing comment is accepted",
          gl.DEVICE_ID == "car-1" and gl.HOSTNAME == "car-1",
          "%s %s" % (gl.DEVICE_ID, gl.HOSTNAME))
    readme = _docs_text()
    blk = readme[readme.index("IP=192.168.1.60"):]
    blk = blk[:blk.index("```")]
    with open(env_p, "w") as f:
        f.write("SSID=home\n" + blk)
    rv_nets = gl._load_nets(gl.load_env(env_p))
    check("REVIEW-2: README static-IP example parses as documented",
          rv_nets[0]["ip"] == ("192.168.1.60", "255.255.255.0",
                               "192.168.1.1", "192.168.1.111"),
          repr(rv_nets[0]["ip"]))
    gl._wf.wifi_reset()

    # REVIEW-3: ticks_ms wraps at 2**30 and ticks_diff is signed
    TP = 1 << 30
    orig_ticks = (time.ticks_ms, time.ticks_diff, time.ticks_add)
    time.ticks_ms = lambda: _clock[0] & (TP - 1)
    time.ticks_diff = lambda a, b: ((a - b + TP // 2) & (TP - 1)) - TP // 2
    time.ticks_add = lambda a, b: (a + b) & (TP - 1)
    saved_clock = _clock[0]
    try:
        _clock[0] = (1 << 29) + 1000        # ~6.2 days after ticks 0
        now = _clock[0]
        check("REVIEW-3: a wrapped age counts as very old",
              gl._age(now, 0) == _gck.TICKS_OLD and gl._age(now, now - 5) == 5)
        check("REVIEW-3: a wrapped deadline is due, a near one is pending",
              not gl._waiting(now, 0, gl.UP_WAIT_MAX)
              and gl._waiting(now, now + 1000, gl.UP_WAIT_MAX))
        gl._rcv.reset()
        gl.log_reset()
        gl._wf.wifi_reset()
        gl._wf.wifi["failed"][b"home"] = gl._stamp() - 6 * 86400  # (a Stamp)
        check("REVIEW-3: a failure 6 days ago is not 'recently failed'",
              gl._recent(now, gl._wf.wifi["failed"].get(b"home"), gl.FAIL_HOLD)
              is False)
        gl.st.update(valid=True, date="2026-10-17", time="12:00:00",
                     lat=47.5, lon=19.0, pos_at=0)
        check("REVIEW-3: a 6-day-old position is not a fix",
              not gl.has_fix(now))
        for start in (None, gl._stamp() - 3600):    # (a Stamp: seconds of uptime)
            gl.log_reset()
            gl.log.update(full=True, full_check=start)
            gl.log_tick()
            check("REVIEW-3: full flash is re-polled (full_check=%r)" % (start is None),
                  gl.log["full"] is False and gl.log["full_check"] == gl._stamp())
        gl.log_reset()
        gl.log.update(last_sample=0, last_flush=gl._stamp() - 3600)  # (a Stamp)
        rv_fix(47.5, 30.0)
        gl.log_tick()
        # the sample opens a stay window, so the flush holds it in RAM
        check("REVIEW-3: wrapped last_sample/last_flush still sample + flush",
              gl.log["points"] + len(gl.log["batch"]) == 1
              and gl.log["last_flush"] == gl._stamp(),
              "points=%s batch=%s flush=%s" % (
                  gl.log["points"], len(gl.log["batch"]), gl.log["last_flush"]))
        gl.flush()
        done = gl.log["file"]
        gl.log.update(file=None)
        for n in os.listdir(rv_dir):         # leave only this track
            if os.path.join(rv_dir, n) != done:
                os.remove(os.path.join(rv_dir, n))
        gl.up.update(url="https://d.example", key="k", state="idle",
                     next_at=0, hold={done: 0})
        gl._wf.wifi.update(state="connected", home=True)
        _post_code[0] = 201
        _posts[:] = []
        gl.upload_tick()
        check("REVIEW-3: wrapped next_at / hold do not block uploads",
              len(_posts) == 1 and not os.path.exists(done),
              "posts=%s state=%s" % (len(_posts), gl.up["state"]))
    finally:
        time.ticks_ms, time.ticks_diff, time.ticks_add = orig_ticks
        _clock[0] = saved_clock

    # REVIEW-4 / AVG: a second becomes the fix when the next one starts;
    # its validity is that of its own sentences, its position their mean
    def nmea(body):
        c = 0
        for ch in body.encode():
            c ^= ch
        return ("$%s*%02X" % (body, c)).encode()

    def epoch(hhmmss, lat="4730.000", lon="01900.000", status="A", q=1,
              hdop="1.0", alt="100.0", date="171026", kn="2.0"):
        gl._rcv.handle(nmea("GPRMC,%s,%s,%s,N,%s,E,%s,90.0,%s,,,A"
                       % (hhmmss, status, lat, lon, kn, date)))
        gl._rcv.handle(nmea("GPGGA,%s,%s,N,%s,E,%d,08,%s,%s,M,40.0,M,,"
                       % (hhmmss, lat, lon, q, hdop, alt)))

    gl._rcv.reset()
    epoch("120000.00")
    check("AVG: a second is not a fix while it is still being collected",
          not gl.has_fix(_clock[0]) and gl.st["seq"] == 0)
    epoch("120001.00")
    check("REVIEW-4: valid RMC + GGA is a fix (once the next second starts)",
          bool(gl.has_fix(_clock[0])) and gl.st["time"] == "12:00:00"
          and gl.st["date"] == "2026-10-17" and gl.st["seq"] == 1)
    _clock[0] += 1000
    gl._rcv.handle(nmea("GPRMC,120002.00,V,,,,,,,171026,,,N"))  # 12:00:01 done
    fix_at = gl.st["pos_at"]
    gl._rcv.handle(nmea("GPGGA,120002.00,,,,,0,00,99.9,,M,,M,,"))
    gl._rcv.handle(nmea("GPRMC,120003.00,V,,,,,,,171026,,,N"))
    check("REVIEW-4: a void second is no fix and does not refresh pos_at",
          gl.st["valid"] is False and gl.st["pos_at"] == fix_at
          and gl.st["time"] == "12:00:02")
    _clock[0] += 1000
    gl._rcv.handle(nmea("GPRMC,120004.00,A,,,,,,,171026,,,A"))
    gl._rcv.handle(nmea("GPGGA,120004.00,,,,,1,08,1.0,,M,,M,,"))
    gl._rcv.handle(nmea("GPRMC,120005.00,V,,,,,,,171026,,,N"))
    check("REVIEW-4: a valid second without a position is no fix",
          gl.st["valid"] is False and gl.st["pos_at"] == fix_at)

    # NMEA-DR: GGA quality 6 and RMC mode E are an estimate (dead
    # reckoning, the last fix carried on) and were a fix. DGPS (2) still is
    def dr_case(q, mode, gga=True, rmc=True):
        gl._rcv.reset()
        for t in ("120040.00", "120041.00", "120042.00"):
            if rmc:
                gl._rcv.handle(nmea("GPRMC,%s,A,4730.000,N,01900.000,E,0.1,0.0,"
                               "171026,,%s" % (t, "" if mode is None
                                                else "," + mode)))
            if gga:
                gl._rcv.handle(nmea("GPGGA,%s,4730.000,N,01900.000,E,%d,04,2.0,"
                               "100.0,M,40.0,M,," % (t, q)))
        return gl.st["valid"], gl.st["seq"]

    dr = (dr_case(6, "E"), dr_case(6, "A", rmc=False),
          dr_case(1, "E", gga=False), dr_case(2, "D"), dr_case(1, "A"),
          dr_case(1, None, gga=False))       # (NMEA 2.2: no mode field)
    check("NMEA-DR: GGA quality 6 / RMC mode E -> no fix; 1, 2 still are",
          dr == ((False, 0), (False, 0), (False, 0), (True, 2), (True, 2),
                 (True, 2)), repr(dr))

    # AVG: five fixes of one second publish their mean, once
    gl._rcv.reset()
    lats = ("4730.0000", "4730.0010", "4730.0020", "4730.0030", "4730.0040")
    for k, la in enumerate(lats):
        epoch("120010.%02d" % (k * 20), lat=la, hdop="%.1f" % (1.0 + k * 0.1))
    epoch("120011.00", lat="4731.0000")
    want = 47.5 + 0.0020 / 60
    check("AVG: five fixes of a second publish their mean position",
          gl.st["epochs"] == 5 and abs(gl.st["lat"] - want) < 1e-7
          and gl.st["seq"] == 1 and abs(gl.st["hdop"] - 1.2) < 1e-6,
          "lat=%r epochs=%s hdop=%s" % (gl.st["lat"], gl.st["epochs"],
                                        gl.st["hdop"]))
    # AVG: moving faster than AVG_MAX_SPEED the point is the second's first
    # fix (the mean would lie ~0.4 s along the track, stamped the second)
    gl._rcv.reset()
    for k, la in enumerate(lats):
        epoch("120010.%02d" % (k * 20), lat=la, kn="20.0" if k == 2 else "2.0",
              hdop="%.1f" % (1.0 + k * 0.1))
    epoch("120011.00", lat="4731.0000")
    check("AVG: above AVG_MAX_SPEED the point is the second's first fix",
          gl.st["epochs"] == 5 and abs(gl.st["lat"] - 47.5) < 1e-7
          and abs(gl.st["hdop"] - 1.2) < 1e-6,
          "lat=%r hdop=%s" % (gl.st["lat"], gl.st["hdop"]))
    gl._rcv.reset()
    for k in range(5):
        epoch("120020.%02d" % (k * 20), q=0 if k < 3 else 1,
              lat="4730.%04d" % (k * 10))
    epoch("120021.00")
    check("AVG: only the second's valid fixes are averaged",
          gl.st["epochs"] == 2
          and abs(gl.st["lat"] - (47.5 + 0.0035 / 60)) < 1e-7,
          "epochs=%s lat=%r" % (gl.st["epochs"], gl.st["lat"]))
    # AVG: a second's fixes across 180° average the short way round (the
    # offsets of the W fixes were ~-360: the mean came out ~36°, 15000 km)
    am_lon = []
    for fixes in ((("17959.9988", "E"), ("17959.9994", "E"), ("18000.0000", "E"),
                   ("17959.9994", "W"), ("17959.9988", "W")),
                  (("17959.9988", "W"), ("17959.9994", "W"),
                   ("17959.9994", "E"))):
        gl._rcv.reset()
        for k, (lo, ew) in enumerate(fixes):
            gl._rcv.handle(nmea("GPGGA,120025.%02d,1700.000,S,%s,%s,1,08,1.0,"
                           "10.0,M,40.0,M,," % (k * 20, lo, ew)))
        gl._rcv.handle(nmea("GPGGA,120026.00,1700.000,S,17959.9988,E,1,08,1.0,"
                       "10.0,M,40.0,M,,"))
        am_lon.append(gl.st["lon"])
    check("AVG: the mean of a second across 180° stays at 180° and in range",
          len(am_lon) == 2 and all(-180 <= x <= 180 for x in am_lon)
          and abs(abs(am_lon[0]) - 180) < 1e-6
          and abs(am_lon[1] - (-180 + 0.00002 / 3)) < 1e-6,
          repr(am_lon))
    gl._rcv.reset()
    gl._rcv.handle(nmea("GPRMC,120030.00,A,4730.000,N,01900.000,E,1.0,0.0,"
                   "171026,,,A"))
    gl._rcv.handle(nmea("GPRMC,120031.00,A,4730.000,N,01900.000,E,1.0,0.0,"
                   "171026,,,A"))
    check("AVG: RMC positions are used when a second has no GGA",
          bool(gl.has_fix(_clock[0])) and gl.st["epochs"] == 1)

    # AVG: the logger records one point per averaged second, its mean
    avg_dir = tempfile.mkdtemp(prefix="gpxlog-avg-")
    saved_dir = gl.LOG_DIR
    try:
        gl.LOG_DIR = avg_dir
        gl._rcv.reset()
        gl.log_reset()
        gl._wf.wifi_reset()
        settled()
        for sec in range(30):
            for k in range(5):                    # 5 Hz, 1.4 m/s north
                north = (sec * 5 + k) * 0.28
                epoch("1201%02d.%02d" % (sec, k * 20),
                      lat="4730.%04d" % int(round(north / 1.852 * 10000 / 1000)))
                _clock[0] += 200
                gl.log_tick()
        lines = list(gl.log["batch"])
        secs = [l.strip().split(",")[4] for l in lines]
        check("AVG: 5 Hz in, at most one point a second out, in time order",
              len(lines) >= 5 and len(set(secs)) == len(secs)
              and secs == sorted(secs), "points=%d" % len(lines))
    finally:
        gl.LOG_DIR = saved_dir
        shutil.rmtree(avg_dir, ignore_errors=True)

    # AVG: seconds published together (after a blocking POST) all count
    q_dir = tempfile.mkdtemp(prefix="gpxlog-q-")
    saved_dir = gl.LOG_DIR
    try:
        gl.LOG_DIR = q_dir
        gl._rcv.reset()
        gl.log_reset()
        gl._wf.wifi_reset()
        settled()
        epoch("120200.00", lat="4730.0000")
        epoch("120201.00", lat="4730.0100")
        gl.log_tick()                                # first second
        n0 = len(gl.log["batch"])
        for k, la in ((2, "4730.0200"), (3, "4730.0300"), (4, "4730.0400")):
            epoch("12020%d.00" % k, lat=la)
            _clock[0] += 1000                        # a 3 s POST: no ticks
        epoch("120205.00", lat="4730.0500")
        gl.log_tick()
        secs = [l.strip().split(",")[4][9:15] for l in gl.log["batch"]]
        check("AVG: seconds published during a blocking call are all points",
              len(gl.log["batch"]) - n0 == 4
              and secs == ["120200", "120201", "120202", "120203", "120204"]
              and gl.st["time"] == "12:02:04", "secs=%s" % secs)
    finally:
        gl.LOG_DIR = saved_dir
        shutil.rmtree(q_dir, ignore_errors=True)

    # AVG: valid seconds published just before a fix loss still count
    q_dir = tempfile.mkdtemp(prefix="gpxlog-q2-")
    saved_dir = gl.LOG_DIR
    try:
        gl.LOG_DIR = q_dir
        gl._rcv.reset()
        gl.log_reset()
        gl._wf.wifi_reset()
        settled()
        epoch("120300.00", lat="4730.0000")
        epoch("120301.00", lat="4730.0100")
        gl.log_tick()
        n0 = len(gl.log["batch"])
        for k, la in ((2, "4730.0200"), (3, "4730.0300")):
            epoch("12030%d.00" % k, lat=la)
            _clock[0] += 1000                        # a POST: no ticks
        epoch("120304.00", q=0, status="V")          # the fix is lost
        epoch("120305.00", q=0, status="V")
        gl.log_tick()
        check("AVG: seconds before a fix loss in the same burst are points",
              len(gl.log["batch"]) - n0 == 3 and not gl.log["fix"],
              "new=%d" % (len(gl.log["batch"]) - n0))
    finally:
        gl.LOG_DIR = saved_dir
        shutil.rmtree(q_dir, ignore_errors=True)

    # reset loop: restarts over and over -> warned and counted
    out = []
    real_print = gl.print if hasattr(gl, "print") else None
    gl.print = lambda *a, **k: out.append(" ".join(str(x) for x in a))
    gl._rcv.print = gl.print           # (the receiver's lines too)
    try:
        banner = b"FWVer R6.0.0.0Build3700\r\n"
        gl._rcv.reset()
        _uart_rx.extend(banner)
        for k in range(12):
            _uart_rx.extend(nmea("GPRMC,1205%02d.00,V,,,,,,,171026,,,N" % k)
                            + b"\r\n")
            gl._rcv.read_uart()
            _clock[0] += 1000
            gl._rcv.gps_check(_clock[0])
        normal = gl.st["loops"]
        # restarts with NMEA in between: GPS_FLAP_RESTARTS in the window
        def restarts(n, gap):
            for k in range(n):
                _uart_rx.extend(banner)
                for j in range(3):
                    _uart_rx.extend(
                        nmea("GPRMC,1206%02d.00,V,,,,,,,171026,,,N" % j)
                        + b"\r\n")
                gl._rcv.read_uart()
                _clock[0] += gap
                gl._rcv.gps_check(_clock[0])
        gl._rcv.reset()
        out[:] = []
        restarts(gl._rcv.GPS_FLAP_RESTARTS, 10000)
        flap = gl.st["loops"]
        flap_warned = any("gps reset loop" in o and "restarts" in o
                          for o in out)
        flap_ok = gl.st["ok"]
        restarts(gl._rcv.GPS_FLAP_RESTARTS - 1, 10000)
        flap_again = gl.st["loops"]
        restarts(1, 10000)
        flap_twice = gl.st["loops"]
        gl._rcv.reset()
        restarts(gl._rcv.GPS_FLAP_RESTARTS * 2,
                 gl._rcv.GPS_FLAP_WINDOW // (gl._rcv.GPS_FLAP_RESTARTS - 1) + 1000)
        flap_slow = gl.st["loops"]
    finally:
        if real_print is None:
            del gl.print
        else:
            gl.print = real_print
        gl._rcv.__dict__.pop("print", None)
    check("LOOP: one start-up banner followed by NMEA is not a loop",
          normal == 0, "loops=%d" % normal)
    check("LOOP: GPS_FLAP_RESTARTS restarts with NMEA in between -> warned",
          flap == 1 and flap_warned and flap_ok > 0,
          "loops=%d ok=%d out=%s" % (flap, flap_ok, out[-2:]))
    check("LOOP: after a warning the next restarts are counted afresh",
          flap_again == 1 and flap_twice == 2,
          "%d %d" % (flap_again, flap_twice))
    check("LOOP: restarts spread wider than GPS_FLAP_WINDOW are no loop",
          flap_slow == 0, "loops=%d" % flap_slow)

    import inspect
    run_src = inspect.getsource(gl.run)
    check("HOLD: Ctrl-C / crash flushes keep the held drift out",
          run_src.count("flush(_still_hold())") == 2   # crash, finally (Ctrl-C)
          and "flush()" not in run_src)

    # GST: the receiver's own error estimate keeps a converging cold start
    # out (good HDOP, hundreds of metres off), a settled fix is used
    def gst_second(hhmmss, std):
        epoch(hhmmss)
        gl._rcv.handle(nmea("GPGST,%s,20,,,,%.1f,%.1f,%.1f"
                       % (hhmmss, std, std * 0.8, std * 2)))

    gl._rcv.reset()
    settled()
    gst_second("120100.00", 150.0)
    epoch("120101.00")
    check("GST: an estimate of 150 m makes the second unusable",
          gl.st["std"] == 150.0 and not gl._usable(_clock[0])
          and gl._sample_line(_clock[0], None, None) is None)
    gl._rcv.reset()
    settled()
    gst_second("120110.00", 4.0)
    epoch("120111.00")
    check("GST: an estimate of 4 m is usable",
          gl.st["std"] == 4.0 and gl._usable(_clock[0])
          and gl._sample_line(_clock[0], None, None) is not None)
    gl._rcv.reset()
    settled()
    epoch("120120.00")
    epoch("120121.00")
    check("GST: without GST (none yet, or its setup lost) only HDOP decides",
          gl.st["std"] is None and gl._usable(_clock[0]))
    # REV-5: at 1 Hz GST comes once per 5 epochs (and one may be lost):
    # the seconds between keep its estimate for GST_HOLD, not None (that
    # let 4 of 5 seconds of a converging cold start through)
    gl._rcv.reset()
    settled()
    gst_second("120130.00", 150.0)
    _clock[0] += 1000
    epoch("120131.00")
    _clock[0] += 1000
    epoch("120132.00")
    held = (gl.st["std"], gl._usable(_clock[0]))
    _clock[0] += gl.GST_HOLD + 1000
    epoch("120133.00")
    _clock[0] += 1000
    epoch("120134.00")
    check("REV-5: a second without GST keeps the last estimate (GST_HOLD), "
          "then only HDOP decides",
          held == (150.0, False) and gl._usable(_clock[0]),
          repr((held, gl.st.get("std"))))

    # SETUP-AGAIN: a receiver still booting at setup stays at 1 Hz -> sent
    # again, less and less often; one that took it is left alone
    gsv_line = nmea("GPGSV,3,1,12,01,40,083,46,02,17,308,41,12,07,344,39,"
                    "14,22,228,45,1")
    vtg_line = nmea("GNVTG,,T,,M,0.0,N,0.0,K,A")
    cfg_n = setup_cmds

    gl._rcv.reset()
    _uart_rx[:] = []
    _uart_tx[:] = []
    gl._rcv.gps_setup()
    gl._rcv.read_uart()
    n_frames = cfg_n()
    gl._rcv.handle(vtg_line)                             # still in the UART buffer
    gl._rcv.handle(gsv_line)                             # (GSV stays on: never extra)
    _clock[0] += gl._rcv.GPS_RETRY
    gl._rcv.gps_check(_clock[0])
    check("SETUP-AGAIN: sentences queued before the setup do not count",
          cfg_n() == n_frames and gl.st["extra"] == 0)
    gl._rcv.handle(gsv_line)
    gl._rcv.gps_check(_clock[0])
    no_again = cfg_n()
    gl._rcv.handle(vtg_line)
    gl._rcv.gps_check(_clock[0])
    check("SETUP-AGAIN: VTG after the setup -> it is sent again; GSV is not "
          "what it turned off",
          no_again == n_frames and cfg_n() == 2 * n_frames
          and gl.st["extra"] == 0 and gl.st["setup_wait"] == gl._rcv.GPS_RETRY,
          "%d %d %d" % (no_again, cfg_n(), n_frames))
    _clock[0] += 1500
    gl._rcv.handle(nmea("GNGLL,,,,,120000.00,V,N"))
    _clock[0] += gl._rcv.GPS_RETRY
    gl._rcv.gps_check(_clock[0])
    check("SETUP-AGAIN: one that acknowledges and ignores (GLL too): again after "
          "GPS_RETRY, then doubling",
          cfg_n() == 3 * n_frames and gl.st.get("ack_n") == 2
          and gl.st["setup_wait"] == 2 * gl._rcv.GPS_RETRY,
          "frames=%d wait=%d" % (cfg_n(), gl.st["setup_wait"]))
    _clock[0] += 10 * gl._rcv.GPS_RETRY_MAX
    gl._rcv.gps_check(_clock[0])
    check("SETUP-AGAIN: a receiver that took it is never sent it again",
          cfg_n() == 3 * n_frames)
    # a receiver that never answers: less and less often
    gl._rcv.uart.silent = True
    try:
        gl._rcv.reset()
        gl._rcv.gps_setup()
        sends = []
        for _ in range(40):
            _clock[0] += 1500
            gl._rcv.handle(gsv_line)
            n0 = cfg_n()
            gl._rcv.gps_check(_clock[0])
            if cfg_n() > n0:
                sends.append(_clock[0])
        gaps = [(b2 - a2) // 1000 for a2, b2 in zip(sends, sends[1:])]
    finally:
        gl._rcv.uart.silent = False
    check("SETUP-AGAIN: a silent receiver is retried with a doubling wait",
          len(gaps) >= 2 and gaps == sorted(gaps) and gaps[-1] > gaps[0],
          "gaps=%s" % gaps)
    # a restart banner sets it up again within GPS_RETRY
    gl._rcv.reset()
    _uart_rx[:] = []
    gl._rcv.gps_setup()
    gl._rcv.read_uart()
    gl.st["setup_wait"] = gl._rcv.GPS_RETRY_MAX
    n0 = cfg_n()
    _clock[0] += gl._rcv.GPS_RETRY
    gl._rcv.handle(b"FWVer R6.0.0.0Build3700")
    gl._rcv.gps_check(_clock[0])
    check("SETUP-AGAIN: a restart banner sends the setup again at once",
          cfg_n() > n0 and gl.st["gps_boots"] == 1)
    # a receiver that stops answering mid-setup: the rest not sent, no long block
    gl._rcv.reset()
    _uart_rx[:] = []
    _uart_tx[:] = []
    real_write = _UcUart.write
    calls = [0]

    def silent_after_two(self, data):
        """Answer only PDTINFO and the first setup command."""
        calls[0] += 1
        if calls[0] <= 2:
            return real_write(self, data)
        _uart_tx.append(bytes(data))
        return len(data)
    _UcUart.write = silent_after_two
    t0 = _clock[0]
    try:
        gl._rcv.gps_setup()
    finally:
        _UcUart.write = real_write
    check("SETUP-AGAIN: a receiver silent after the first command: setup_ok "
          "False, the rest not sent, one UC_ACK_WAIT",
          gl.st["setup_ok"] is False and cfg_n() == 2
          and _clock[0] - t0 <= gl._rcv.UC_ACK_WAIT + 100,
          "ms=%d frames=%d" % (_clock[0] - t0, cfg_n()))
    _uart_rx[:] = []
    out = []
    real_print = gl.print if hasattr(gl, "print") else None
    gl.print = lambda *a, **k: out.append(" ".join(str(x) for x in a))
    gl._rcv.print = gl.print           # (the receiver's lines too)
    try:
        gl.log_reset()
        gl.up["sent"] = 0
        gl._status()
    finally:
        if real_print is None:
            del gl.print
        else:
            gl.print = real_print
        gl._rcv.__dict__.pop("print", None)
    check("STATUS: the console line works without a temperature sensor",
          out and out[0].startswith("status temp None hz"), repr(out))

    gl._rcv.reset()
    st_ok = gl.st["ok"]
    gl._rcv.handle(b"\xb5\x62\x05\x01\x02\x00\x06\x01\x0f\x38"
              + nmea("GNGSA,A,3,01,02,03,,,,,,,,,,2.0,1.0,1.7,1"))
    check("HANDLE: garbage (0xB5 0x62 too) that runs into a line does not lose it",
          gl.st["ok"] == st_ok + 1 and gl.st["fixtype"] == 3)

    # REVIEW3-2: a strong, visible candidate gets one immediate retry; the
    # fail / retry lines carry the raw status
    import contextlib

    def rv_start_wifi(env_text, aps, ok, fail_first=(), fail_always=()):
        reset_wlan()
        WLAN.scan_aps = aps
        WLAN.ok = set(ok)
        write_env(rv_dir, env_text)
        gl._wf.wifi_reset()
        gl.up_reset()
        calls = []
        orig_connect = WLAN.connect

        def connect(self, ssid, pw, bssid=None):
            calls.append(ssid)
            if ssid in fail_always or (ssid in fail_first
                                       and calls.count(ssid) == 1):
                WLAN.ok.discard(ssid)
            elif ssid in ok:
                WLAN.ok.add(ssid)
            return orig_connect(self, ssid, pw, bssid)

        WLAN.connect = connect
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                gl._wf.wifi_start()
                drain_wifi()
        finally:
            WLAN.connect = orig_connect
        return gl._wf.wifi, calls, out.getvalue()

    rv_env = ("SSID=home\nWPA2=h\nSSID2=phone\nWPA2_2=p\n"
              "GEO_URL=https://d.example\nAPI_KEY=k\n")
    w, calls, out = rv_start_wifi(rv_env, [("home", -40), ("phone", -50)],
                                  ["home", "phone"], fail_first=("home",))
    check("REVIEW3-2: first home attempt fails, the retry connects home",
          w["state"] == "connected" and w["ssid"] == "home"
          and calls == ["home", "home"], "calls=%s state=%s ssid=%s" % (
              calls, w["state"], w["ssid"]))
    check("REVIEW3-2: the retry line carries the raw status",
          "wifi retry home status" in out and "wifi fail home" not in out,
          out)
    check("REVIEW3-2: a successful retry leaves the SSID not failed",
          b"home" not in w["failed"])

    w, calls, out = rv_start_wifi(rv_env, [("home", -40), ("phone", -50)],
                                  ["home", "phone"], fail_always=("home",))
    check("REVIEW3-2: a retry that fails too moves on to the next network",
          w["ssid"] == "phone" and w["state"] == "connected"
          and calls == ["home", "home", "phone"] and b"home" in w["failed"],
          "calls=%s" % calls)
    check("REVIEW3-2: one 'wifi fail' line with the status per demotion",
          out.count("wifi fail home status") == 1, out)

    w, calls, out = rv_start_wifi(rv_env, [("home", -80), ("phone", -85)],
                                  ["home", "phone"], fail_always=("home",))
    check("WIFI-202: a weak candidate (< ROAM_MIN_RSSI) failing with 202 "
          "(STAT_WRONG_PASSWORD, the C6 quirk) is retried once",
          calls == ["home", "home", "phone"] and w["ssid"] == "phone",
          "calls=%s" % calls)
    # the mock fails with 4 (its STAT_WRONG_PASSWORD): as another status
    # (beacon timeout, no AP) the weak candidate gets no retry
    saved_wp = sys.modules["network"].STAT_WRONG_PASSWORD
    sys.modules["network"].STAT_WRONG_PASSWORD = 99
    try:
        w, calls, out = rv_start_wifi(rv_env, [("home", -80), ("phone", -85)],
                                      ["home", "phone"], fail_always=("home",))
    finally:
        sys.modules["network"].STAT_WRONG_PASSWORD = saved_wp
    check("REVIEW3-2: a weak candidate failing otherwise is not retried",
          calls == ["home", "phone"] and w["ssid"] == "phone",
          "calls=%s" % calls)

    w, calls, out = rv_start_wifi(rv_env, [], ["home", "phone"],
                                  fail_always=("home",))
    check("REVIEW3-2: an SSID missing from the scan is not retried",
          calls == ["home", "phone"] and w["ssid"] == "phone",
          "calls=%s" % calls)
    # WR-30: a hidden home behind a strong blank AP gets that RSSI, so its
    # failed first association (the C6 cold-boot 202) is retried at once;
    # R2-c: only behind one of its learned BSSIDs (here from HOME_APS_FILE,
    # as after a reboot): a stranger's blank AP cost 2 x 12 s every round
    saved_haf = gl.HOME_APS_FILE
    gl.HOME_APS_FILE = os.path.join(rv_dir, "home_aps")
    try:
        with open(gl.HOME_APS_FILE, "w") as f:
            f.write("313131313131\n")
        w, calls, out = rv_start_wifi(
            rv_env + "SSID_HIDDEN=1\n",
            [("", -55, b"\x31" * 6), ("phone", -40)],
            ["home", "phone"], fail_first=("home",))
        check("WR-30: a hidden home behind a strong blank AP is retried at "
              "once", calls == ["home", "home"] and w["ssid"] == "home"
              and w["state"] == "connected", "calls=%s" % calls)
        os.remove(gl.HOME_APS_FILE)
        w, calls, out = rv_start_wifi(
            rv_env + "SSID_HIDDEN=1\n",
            [("", -55, b"\x32" * 6), ("phone", -40)],
            ["home", "phone"], fail_first=("home",))
        check("R2-c: behind an unlearned blank AP the hidden home is tried "
              "first but not retried at once", calls == ["home", "phone"]
              and w["ssid"] == "phone", "calls=%s" % calls)
    finally:
        gl.HOME_APS_FILE = saved_haf
    gl._wf.wifi_reset()

    # STAY: position-based stationary filter. Indoors the GPS speed is noise
    # (measured on the board lying still: p50 5.4 km/h, max 22 km/h), so
    # every fix below carries a random 0-22 km/h speed unless it is a drive.
    import random
    M_LAT = 1 / 111195.0                       # degrees per metre (lat)
    M_LON = M_LAT / 0.6755                     # at 47.5° N
    rnd = random.Random(1016)
    NOISE = "noise"

    def sv_reset(home=False):
        gl._rcv.reset()
        gl.log_reset()
        gl._wf.wifi_reset()
        gl.up_reset()
        gl._wf.wifi.update(state="connected" if home else "offline", home=home)
        for n in os.listdir(rv_dir):
            os.remove(os.path.join(rv_dir, n))

    def sv_fix(east, north, speed=NOISE, alt=100.0):
        """Fix east/north metres from 47.5, 19.0; one SAMPLE later."""
        if speed == NOISE:
            speed = rnd.uniform(0, 22)
        _clock[0] += gl.SAMPLE
        sec = rv_sec[0]
        rv_sec[0] += 1
        gl.st.update(valid=True, date="2026-10-18",
                     time="%02d:%02d:%02d" % (8 + sec // 3600,
                                              (sec // 60) % 60, sec % 60),
                     lat=47.5 + north * M_LAT, lon=19.0 + east * M_LON,
                     alt=alt, pos_at=_clock[0], hdop=1.0, hdop_at=_clock[0],
                     status="A", quality=1, fixtype=3, speed=speed)
        gl.log_tick()

    def sv_lines():
        out = []
        for n in sorted(os.listdir(rv_dir)):
            if n.endswith((".trk", ".trb")):
                with open(os.path.join(rv_dir, n)) as f:
                    out.extend(l for l in f if l.count(",") == 4)
        return out + list(gl.log["batch"])

    def sv_m(line):
        f = line.split(",")
        return gl._dist(47.5, 19.0, float(f[0]), float(f[1]))

    def sv_m_ok(line):
        return line.count(",") == 4

    def sv_drift(seconds, box=40.0, step=8.0, speed=NOISE):
        """Indoor drift: a random walk within +-box m (p90 ~ box)."""
        e = n = 0.0
        for _ in range(seconds):
            e = max(-box, min(box, e + rnd.uniform(-step, step)))
            n = max(-box, min(box, n + rnd.uniform(-step, step)))
            sv_fix(e, n, speed, alt=100 + rnd.uniform(-25, 25))

    def sv_active():
        return gl.log["still"]["active"]

    # away from home: 30 min of indoor drift with speed noise
    sv_reset()
    sv_drift(150)
    check("STAY: drift with 0-22 km/h speed noise becomes a stay in 2.5 min",
          sv_active() is True and gl.log["still"]["home"] is False)
    sv_drift(30 * 60 - 150)
    gl.flush()
    lines = sv_lines()
    beats = [l for l in lines if l.split(",")[2] == ""]
    # only the drift of the two windows that prove the stay can be on flash
    check("STAY: 30 min of drift -> two minutes of it plus anchor points",
          len(lines) <= 2 * gl.STILL_WINDOW // 1000 + 10 and sv_active(),
          "lines=%d" % len(lines))
    check("STAY: anchor on entry and every 5 min, without elevation",
          len(beats) >= 6, "beats=%d" % len(beats))
    if len(beats) >= 3:
        ts = [l.strip().split(",")[4] for l in beats[1:3]]
        gap = ((int(ts[1][9:11]) - int(ts[0][9:11])) * 3600
               + (int(ts[1][11:13]) - int(ts[0][11:13])) * 60
               + int(ts[1][13:15]) - int(ts[0][13:15]))
        # (drift past STILL_NEAR, here to 56 m, delays one by up to STILL_BACK)
        check("STAY: heartbeats are STILL_HEARTBEAT apart, at most STILL_BACK late",
              gl.STILL_HEARTBEAT // 1000 <= gap
              <= (gl.STILL_HEARTBEAT + gl.STILL_BACK) // 1000 + 2, "gap=%s" % gap)
    a = gl.log["still"]["anchor"]
    check("STAY: the anchor is the mean of the drift (< 15 m off)",
          gl._dist(a[0], a[1], 47.5, 19.0) < 15.0,
          "%.1f m" % gl._dist(a[0], a[1], 47.5, 19.0))

    # RING: the departure ring is preallocated; a stay's state keeps no
    # per-sample objects (as tuples of line, time and position the 90
    # samples took ~20 kB of the board's heap and broke uploads)
    def deep_size(o, seen=None):
        seen = set() if seen is None else seen
        if id(o) in seen:
            return 0
        seen.add(id(o))
        n = sys.getsizeof(o)
        if isinstance(o, dict):
            n += sum(deep_size(k, seen) + deep_size(v, seen)
                     for k, v in o.items())
        elif isinstance(o, (list, tuple)):
            n += sum(deep_size(v, seen) for v in o)
        return n
    still_size = deep_size(gl.log["still"])
    check("RING: a 30 min stay's state stays small (no per-sample objects)",
          sv_active() and still_size < 4000, "%d bytes" % still_size)

    # excursions that turn back do not end the stay
    n_before = len(sv_lines())
    for m in (30, 55, 80, 95, 70, 40, 10):           # beyond the drift box
        sv_fix(m, 0)
    for m in (60, 120, 155, 162, 130, 60, 20):       # two samples past 150 m
        sv_fix(0, m)
    check("STAY: excursions that turn back keep the stay, write nothing",
          sv_active() is True and len(sv_lines()) == n_before,
          "active=%s new=%d" % (sv_active(), len(sv_lines()) - n_before))

    # a real departure leaves and writes the way out from the anchor
    for _ in range(5):
        sv_fix(0, 0)
    n_before = len(sv_lines())
    for i in range(1, 41):                           # 20 km/h, 5.5 m/sample
        sv_fix(i * 5.5, 0, 20.0)
    new = sv_lines()[n_before:]
    check("STAY: driving away ends the stay and keeps recording",
          sv_active() is False and len(new) >= 38,
          "active=%s new=%d" % (sv_active(), len(new)))
    check("STAY: the departure is written from the anchor, not from 150 m",
          bool(new) and sv_m(new[0]) < 15.0,
          repr(new[0] if new else None))
    check("RING: the way out rebuilt from the ring is a regular track line",
          bool(new) and len(new[0].split(",")) == 5
          and new[0].split(",")[2:4] == ["100.0", "1.0"]
          and len(new[0].split(",")[4]) == 17 and new[0].endswith("Z\n"),
          repr(new[:2]))
    # RING: the rebuilt way out is the very line _sample_line writes for
    # the fix: an elevation of 123.45 m kept as a single float came back as
    # 123.4 where the line said 123.5 (HDOP 1.25 likewise). (On the board's
    # single-precision floats: MICROPYTHON_F32, tests/mpy_unix_logger.py.)
    def ring_lines(alt, hdop, lat0, lon0, date="2026-10-18"):
        gl.log_reset()
        gl.log["still"] = sl = gl._still_state()
        sl.update(active=True, anchor=(lat0, lon0), aref=(lat0, lon0), n=10)
        want = []
        for k in range(gl.STILL_DEP_MAX + 10):
            gl.st.update(valid=True, date=date, alt=alt, hdop=hdop,
                         hdop_at=_clock[0], fixtype=3, std=None,
                         time="09:%02d:%02d" % (k // 60, k % 60),
                         lat=lat0 + k * 0.0000271828,
                         lon=lon0 + k * 0.0000314159)
            want.append(gl._sample_line(_clock[0], None, None)[1])
            gl._ring_add(sl, _clock[0], (gl.st["lat"], gl.st["lon"]),
                         10.0 + k)
        gl._still_leave()
        return want[-gl.STILL_DEP_MAX:], list(gl.log["batch"])

    want, got = ring_lines(123.45, 1.25, 47.49791234567, 19.04024561234)
    bad = [(w, g) for w, g in zip(want, got) if w != g]
    check("RING: the way out is the line _sample_line writes (123.45 m, "
          "HDOP 1.25)", len(got) == len(want) and not bad, repr(bad[:2]))
    want, got = ring_lines(-0.04, 2.35, 51.47781234567, -0.00213141593)
    bad = [(w, g) for w, g in zip(want, got) if w != g]
    check("RING: ... also across the prime meridian (-0.0 m, HDOP 2.35)",
          len(got) == len(want) and not bad, repr(bad[:2]))
    # ANTIMERID: across 180° the longitude difference wraps (the distance
    # was 38000 km, the window sums mixed +180 and -180): 10 min sitting
    # in Fiji is a stay, its drift dropped, its anchor a longitude there
    am_d = gl._dist(-17.0, 179.9999, -17.0, -179.9999)
    sv_reset()
    am_sec = rv_sec[0]                    # (later tests keep their times)
    arnd = random.Random(180)
    for i in range(600):
        lon = 179.9999 + arnd.uniform(-0.0002, 0.0002)
        if lon > 180:
            lon -= 360
        _clock[0] += gl.SAMPLE
        sec = rv_sec[0]
        rv_sec[0] += 1
        gl.st.update(valid=True, date="2026-10-18",
                     time="%02d:%02d:%02d" % (8 + sec // 3600,
                                              (sec // 60) % 60, sec % 60),
                     lat=-17.0 + arnd.uniform(-0.0001, 0.0001), lon=lon,
                     alt=10.0, pos_at=_clock[0], hdop=1.0,
                     hdop_at=_clock[0], status="A", quality=1, fixtype=3,
                     speed=0.5)
        gl.log_tick()
    gl.flush()
    am_l = sv_lines()
    am_a = gl.log["still"]["anchor"]
    am_lon = [float(l.split(",")[1]) for l in am_l]
    check("ANTIMERID: 21 m across 180°; a stay there, its anchor within "
          "+-180° and near the drift",
          20 < am_d < 22 and sv_active() and am_a is not None
          and -180 <= am_a[1] <= 180
          and gl._dist(am_a[0], am_a[1], -17.0, 179.9999) < 15
          and len(am_l) <= 2 * gl.STILL_WINDOW // 1000 + 10
          and all(-180 <= x <= 180 for x in am_lon),
          "d=%.0f active=%s anchor=%r lines=%d" % (
              am_d, sv_active(), am_a, len(am_l)))
    rv_sec[0] = am_sec
    # times in the ring count from its first sample: from 2088 on seconds
    # since 2020 overflowed its 32-bit array (CPython raised, the board
    # stamped the way out 1951)
    try:
        want, got = ring_lines(100.0, 1.0, 47.5, 19.0, date="2088-01-19")
        err = None
    except OverflowError as e:
        want, got, err = [1], [], e
    check("RING: ring times after 2088 do not overflow", err is None
          and got == want and got[0].endswith("20880119T090010Z\n"),
          "err=%r first=%r" % (err, got[:1]))
    # the way out is the whole ring: _ring_add starts it over at a sample
    # that falls back, or one within STILL_TOL of the anchor (at the place),
    # so the walk back for the receding run (removed) always reached its
    # start
    frnd = random.Random(23)
    bad = 0
    for _ in range(200):
        gl.log_reset()
        gl.log["still"] = sl = gl._still_state()
        sl.update(active=True, anchor=(47.5, 19.0), aref=(47.5, 19.0), n=10)
        gl.st.update(valid=True, date="2026-10-18", alt=None, hdop=None,
                     fixtype=3)
        dd, ref = frnd.uniform(0, 300), []
        for k in range(frnd.randint(1, 300)):
            dd = max(0.0, dd + frnd.choice((-7, -5.01, -4.99, 0, 2, 6)))
            gl.st["time"] = "%02d:%02d:%02d" % (10 + k // 3600, k // 60 % 60,
                                                k % 60)
            gl._ring_add(sl, _clock[0], (47.5 + k * 1e-4, 19.0), dd)
            ref.append((k, dd))
        ref = ref[-gl.STILL_DEP_MAX:]
        i = len(ref) - 1
        while (i > 0 and ref[i][1] > gl.STILL_TOL
               and ref[i - 1][1] <= ref[i][1] + gl.STILL_TOL):
            i -= 1
        gl._still_leave()
        tcs = [l.split(",")[4] for l in gl.log["batch"]]
        got = [int(t[9:11]) * 3600 + int(t[11:13]) * 60 + int(t[13:15])
               - 36000 for t in tcs]
        bad += [k for k, _ in ref[i:]] != got
    check("RING: the way out is the whole ring, a run that kept receding",
          bad == 0, "mismatches=%d" % bad)
    gl.log_reset()


    # HOME-FLIP: a home stay that a phone hotspot (not home) turns into an
    # away one: hb_at None let an anchor go at once, past far_at and
    # STILL_RUN, in the first metres walked out of the house. Now the first
    # one waits STILL_BACK, and those checks hold meanwhile
    gl.log_reset()
    gl.log["still"] = sl = gl._still_state()
    sl.update(active=True, anchor=(47.5, 19.0), aref=(47.5, 19.0), n=10, home=True)
    _hf_hb = gl._still_heartbeat
    _hf_beats = []
    gl._still_heartbeat = lambda now: _hf_beats.append(now)
    _hf_w = dict(gl._wf.wifi)
    try:
        gl._wf.wifi.update(state="connected", home=False, ssid="phone")
        gl.st.update(valid=True, date="2026-10-18", time="10:00:00", alt=None,
                     hdop=None, fixtype=3)
        gl._still_active(_clock[0], (47.50005, 19.0))
        _hf_flip = (sl["home"], sl["hb_at"] is not None)
        gl._still_beat(_clock[0])
        _hf_now = len(_hf_beats)
        _clock[0] += gl.STILL_BACK + 2000
        gl._still_beat(_clock[0])
        _hf_later = len(_hf_beats)
    finally:
        gl._still_heartbeat = _hf_hb
        gl._wf.wifi.clear()
        gl._wf.wifi.update(_hf_w)
        gl.log_reset()
    check("HOME-FLIP: a home stay turned away by a hotspot writes no anchor at once; the "
          "first comes after STILL_BACK",
          _hf_flip == (False, True) and _hf_now == 0 and _hf_later == 1,
          repr((_hf_flip, _hf_now, _hf_later)))

    # walking (1.4 m/s) is never a stay, even with the speed reading low
    sv_reset()
    for i in range(10 * 60):
        sv_fix(i * 1.4, 0, 1.0)
    walk_pts = len(sv_lines())
    check("STAY: a 10 min walk is never stationary, fully recorded",
          sv_active() is False and walk_pts >= 190,
          "points=%d" % walk_pts)
    check("MINMOVE: 1 m default - walking (1.4 m/s) gets ~a point a second",
          gl.MIN_MOVE == 1 and walk_pts >= 550, "points=%d" % walk_pts)
    saved_mm = gl.MIN_MOVE
    try:
        gl.MIN_MOVE = 3
        sv_reset()
        for i in range(10 * 60):
            sv_fix(i * 1.4, 0, 1.0)
        walk3 = len(sv_lines())
    finally:
        gl.MIN_MOVE = saved_mm
    # standing still: the receiver's static hold keeps the fix within cm;
    # the 5-fix mean wobbles well under a metre
    sv_reset()
    sv_fix(0, 0, 0.0)
    before = len(sv_lines())
    for i in range(30):                # (no rnd: later tests use its sequence)
        sv_fix((i * 7 % 7 - 3) * 0.1, (i * 5 % 7 - 3) * 0.1, 0.0)
    still_new = len(sv_lines()) - before
    check("MINMOVE: 3 m kept a point every ~2-3 s; standing adds none",
          walk3 < 0.5 * walk_pts and still_new == 0,
          "3m=%d 1m=%d still=%d" % (walk3, walk_pts, still_new))
    # ... and the way out rebuilt from the departure ring the same (its
    # samples are STILL_DEP_STEP apart): MIN_MOVE 10, a walk out of a stay
    mrnd, mm_sec0 = random.Random(1119), rv_sec[0]
    saved_mm = gl.MIN_MOVE
    try:
        gl.MIN_MOVE = 10
        sv_reset()
        for i in range(150):
            sv_fix(mrnd.uniform(-0.3, 0.3), mrnd.uniform(-0.3, 0.3), 1.0)
        mm_stay = sv_active()
        for i in range(1, 160):
            sv_fix(i * 1.4, 0, 5.0)
        gl.flush()
        mm_way = [l for l in sv_lines() if l.split(",")[2] != ""][-80:]
        mm_gap = [gl._dist(*(list(map(float, a.split(",")[:2]))
                             + list(map(float, b.split(",")[:2]))))
                  for a, b in zip(mm_way, mm_way[1:])]
    finally:
        gl.MIN_MOVE = saved_mm
    check("MINMOVE: the way out from the departure ring is thinned as the "
          "track (MIN_MOVE 10: no two of its points closer)",
          mm_stay and not sv_active() and bool(mm_gap) and min(mm_gap) > 10,
          repr((mm_stay, sv_active(), min(mm_gap) if mm_gap else None)))
    rv_sec[0] = mm_sec0

    # walking slowly away from a stay (1 m/s) leaves past STILL_EXIT
    sv_reset()
    sv_drift(150, box=10.0, step=3.0)
    check("STAY: setup - stationary", sv_active() is True)
    left = None
    for i in range(1, 600):
        sv_fix(i * 1.0, 0, 3.6)
        if not sv_active():
            left = i * 1.0
            break
    # the first STILL_NEAR m of a slow walk pass for drift and pull the
    # anchor along, so it leaves somewhat past STILL_EXIT
    check("STAY: a slow walk away leaves just past STILL_EXIT",
          left is not None and gl.STILL_EXIT < left < gl.STILL_EXIT + 25,
          "left at %s m" % left)

    # no speed reading at all: the same, positions only
    sv_reset()
    sv_drift(200, speed=None)                # up to three windows
    check("STAY: works without a speed reading", sv_active() is True)

    # a traffic jam: two minutes within 30 m is a stay; driving on ends it
    sv_reset()
    for i in range(1, 21):
        sv_fix(i * 5.5, 0, 20.0)
    for i in range(130):
        sv_fix(110 + i * 0.15, 0, 2.0)               # crawling ~20 m
    check("STAY: a jam of two calm minutes is a stay", sv_active() is True)
    for i in range(1, 40):
        sv_fix(130 + i * 6.0, 0, 22.0)
    check("STAY: driving on after the jam ends it", sv_active() is False)

    # an out-and-back with the turn near a window boundary: the window out
    # and the window back have the same centroid. That paired as a stay and
    # dropped the held lines (a car lost 36 s / 360 m, a bike ~100 s).
    # (A walk: STAY-WALK below.)
    uturn = []
    for v in (10.0, 4.0, 3.0):
        for delta in range(-10, 11, 2):
            sv_reset()
            for i in range(180):
                sv_fix(i * v, 0, v * 3.6)
            x0 = 179 * v
            wa = gl.log["still"]["win_at"]
            to_b = gl.STILL_WINDOW - (gl._age(_clock[0], wa) if wa is not None
                                      else gl.STILL_WINDOW)
            turn = to_b // 1000 + gl.STILL_WINDOW // 1000 + delta
            stayed = False
            for t in range(1, turn + 1):
                sv_fix(x0, t * v, v * 3.6)
                stayed = stayed or sv_active()
            for t in range(1, 300):
                sv_fix(x0, (turn - t) * v, v * 3.6)
                stayed = stayed or sv_active()
            gl.flush()
            tcs = [l.strip().split(",")[4] for l in sv_lines()]
            secs = sorted(int(tc[9:11]) * 3600 + int(tc[11:13]) * 60
                          + int(tc[13:15]) for tc in tcs)
            gap = max(b - a for a, b in zip(secs, secs[1:]))
            if stayed or gap > 5:
                uturn.append((v, delta, stayed, gap))
    check("STAY: an out-and-back U-turn is no stay, nothing dropped",
          uturn == [], repr(uturn))
    # STAY-WALK: ... at walking pace too. Two windows of an out and back
    # (or a walk and the stop after it) have centroids within STILL_RADIUS
    # there: a 1.4 m/s walk 70-98 m out and back kept only 6-55 m of it,
    # at 2 m/s a 100-140 m detour went. A steady window (_walking) pairs
    # with nothing. (Own random numbers and times: later tests keep rnd's
    # sequence and rv_sec's hours.)
    def ws_secs(line, t0):
        tc = line.strip().split(",")[4]
        return (int(tc[9:11]) * 3600 + int(tc[11:13]) * 60 + int(tc[13:15])
                - 8 * 3600 - t0)

    ws_sec0 = rv_sec[0]
    wrnd = random.Random(1402)
    ws_bad = []
    for v, leg, lead in ((1.4, 50, 0), (1.4, 50, 40), (1.4, 60, 30),
                         (1.4, 70, 20), (1.2, 60, 10), (2.0, 50, 0),
                         (2.0, 60, 40), (2.0, 70, 30)):
        sv_reset()
        rv_sec[0] = 0
        stayed = False
        for i in range(200 + lead):
            sv_fix(-v * (200 + lead) + i * v, wrnd.gauss(0, 1.5), v * 3.6)
        for i in range(1, leg + 1):
            sv_fix(i * v, wrnd.gauss(0, 1.5), v * 3.6)
            stayed = stayed or sv_active()
        for i in range(1, 300):
            sv_fix((leg - i) * v, wrnd.gauss(0, 1.5), v * 3.6)
            stayed = stayed or sv_active()
        gl.flush()
        ws_l = sv_lines()
        far = max((float(l.split(",")[1]) - 19.0) / M_LON for l in ws_l)
        secs = sorted(ws_secs(l, 0) for l in ws_l)
        gap = max(b - a for a, b in zip(secs, secs[1:]))
        if stayed or far < 0.9 * leg * v or gap > 5:
            ws_bad.append((v, leg, lead, stayed, round(far), gap))
    check("STAY-WALK: a walking out and back (1.2-2 m/s) is no stay, its "
          "turn kept", ws_bad == [], repr(ws_bad))
    # ... and a walk, a stop of 2.5-10 min, a walk on: the arrival was cut
    # at STILL_NEAR from an anchor pulled back along the way in (~50 s /
    # 69 m lost), and the departure ring held the last STILL_DEP_MAX
    # samples of a walk out past STILL_EXIT, ~120 s (lost: ~25 s / 37 m)
    ws_bad = []
    for pause, off in ((150, 0), (150, 20), (150, 40), (300, 10),
                       (300, 30), (600, 50)):
        sv_reset()
        rv_sec[0] = 0
        stayed = False
        t_in = 300 + off
        for i in range(t_in):
            sv_fix((i - t_in) * 1.4, wrnd.gauss(0, 0.7), 5.0)
        for i in range(pause):
            sv_fix(wrnd.gauss(0, 3), wrnd.gauss(0, 3), 0.3)
            stayed = stayed or sv_active()
        for i in range(1, 300):
            sv_fix(i * 1.4 + wrnd.gauss(0, 0.7), wrnd.gauss(0, 0.7), 5.0)
        gl.flush()
        ws_l = [l for l in sv_lines() if l.split(",")[2] != ""]
        arr = t_in - max([ws_secs(l, 0) for l in ws_l
                          if ws_secs(l, 0) < t_in] or [0])
        dep = min([ws_secs(l, 0) for l in ws_l
                   if ws_secs(l, 0) > t_in + pause] or [9999]) - t_in - pause
        if not stayed or arr > 8 or dep > 8:
            ws_bad.append((pause, off, stayed, arr, dep))
    check("STAY-WALK: walking in to a stop and on, at most a few seconds of "
          "the walk are lost on either side", ws_bad == [], repr(ws_bad))
    rv_sec[0] = ws_sec0
    # STOP-DRIVE: a car stopped 90-150 s and driving off (1.5 m/s² to 14
    # m/s): the later window's centroid lay at the stop with the drive off
    # already in it, the pair proved a stay, and the drive off (over 10 m a
    # line) was dropped as drift: 15-26 s, 150-290 m of it. UTURN-PARK: 240
    # m past the place, a U-turn and back to park there: the stay dropped
    # the whole loop in some window alignments. (Own random numbers and
    # times, as above.)
    sd_sec0 = rv_sec[0]
    srnd = random.Random(1115)
    sd_bad = []
    for stop, pre in ((90, 200), (90, 255), (110, 235), (110, 240),
                      (150, 205), (150, 210)):
        sv_reset()
        rv_sec[0] = 0
        e = 0.0
        for i in range(pre):
            e += 14.0
            sv_fix(e, 0, 50.0)
        e0, v, off = e, 0.0, {}
        for i in range(stop):
            sv_fix(e0 + srnd.uniform(-0.5, 0.5), srnd.uniform(-0.5, 0.5), 1.0)
        for i in range(120):
            v = min(14.0, v + 1.5)
            e += v
            off[rv_sec[0]] = e - e0
            sv_fix(e, 0, v * 3.6)
        gl.flush()
        have = set(ws_secs(l, 0) for l in sv_lines())
        far = max([m for t, m in off.items() if t not in have] or [0])
        if far > gl.STILL_NEAR:
            sd_bad.append((stop, pre, round(far)))
    check("STOP-DRIVE: a car stopped 90-150 s and off again keeps its drive "
          "off (nothing farther than STILL_NEAR from the stop dropped)",
          sd_bad == [], repr(sd_bad))
    sd_bad = []
    for over, pre in ((240, 200), (240, 205), (240, 210), (360, 200)):
        sv_reset()
        rv_sec[0] = 0
        e, loop = 0.0, {}
        for i in range(pre):
            e += 12.0
            sv_fix(e, 0, 43.0)
        dest = e
        for i in range(over // 12):
            e += 12.0
            loop[rv_sec[0]] = e - dest
            sv_fix(e, 0, 43.0)
        for i in range(over // 12):
            e -= 12.0
            loop[rv_sec[0]] = e - dest
            sv_fix(e, 4.0, 43.0)
        for i in range(400):
            sv_fix(e + srnd.uniform(-0.5, 0.5), 4.0 + srnd.uniform(-0.5, 0.5),
                   1.0)
        gl.flush()
        have = set(ws_secs(l, 0) for l in sv_lines())
        far = max([abs(m) for t, m in loop.items() if t not in have] or [0])
        if far > gl.STILL_NEAR:
            sd_bad.append((over, pre, round(far)))
    check("UTURN-PARK: 240-360 m past the place, a U-turn and back to park "
          "there keeps the loop (nothing farther than STILL_NEAR dropped)",
          sd_bad == [], repr(sd_bad))
    rv_sec[0] = sd_sec0

    # home network: arrive, stay, leave
    sv_reset(home=True)
    for i in range(-20, 1):                          # arriving at 20 km/h
        sv_fix(i * 5.5, 0, 20.0)
    arrived = len(sv_lines())
    check("STAY: arriving home is recorded up to the stop", arrived >= 20,
          "points=%d" % arrived)
    home_file = gl.log["file"]
    sv_drift(150)
    check("STAY: a stay on the home network closes the track",
          sv_active() and gl.log["still"]["home"] and gl.log["file"] is None
          and home_file in gl.pending(),
          "active=%s home=%s file=%s batch=%d pending=%r" % (
              sv_active(), gl.log["still"].get("home"), gl.log["file"],
              len(gl.log["batch"]), gl.pending()))
    n_before = len(sv_lines())
    sv_drift(30 * 60)
    check("STAY: 30 min at home writes no points (no heartbeat)",
          len(sv_lines()) == n_before and gl.log["file"] is None,
          "new=%d" % (len(sv_lines()) - n_before))
    for _ in range(5):
        sv_fix(0, 0)
    for i in range(1, 41):
        sv_fix(0, i * 5.5, 20.0)
    new = gl.log["batch"]
    check("STAY: leaving home opens a new track from the anchor",
          sv_active() is False and gl.log["file"] not in (None, home_file)
          and bool(new) and sv_m(new[0]) < 15.0,
          "file=%s first=%r" % (gl.log["file"], new[0] if new else None))
    check("STAY: the new track is named after its first point",
          bool(new) and gl.log["file"].endswith(
              new[0].strip().split(",")[4].replace("T", "_")[:15] + gl.TRB),
          "file=%s first=%r" % (gl.log["file"], new[0] if new else None))
    # RING-CALM: a home stay in calm reception (the jitter rarely moves
    # STILL_DEP_STEP and never falls back STILL_TOL) kept filling the
    # departure ring for hours, and a home stay writes no anchor point to
    # cut it: the way out began with STILL_DEP_MAX samples of the stay, the
    # oldest 1-2 h before the drive, and the new track was named after it
    rc_sec0 = rv_sec[0]
    crnd = random.Random(1116)
    sv_reset(home=True)
    rv_sec[0] = 0
    for i in range(60):
        sv_fix(-14.0 * (60 - i), 0, 50.0)
    x = y = 0.0
    for i in range(3600):
        x = max(-1.5, min(1.5, x + crnd.uniform(-0.4, 0.4)))
        y = max(-1.5, min(1.5, y + crnd.uniform(-0.4, 0.4)))
        sv_fix(x, y, 1.0)
    rc_home = sv_active() and gl.log["still"]["home"]
    rc_dep = rv_sec[0]
    for i in range(1, 41):
        sv_fix(i * 14.0, 0, 50.0)
    gl.flush()
    with open(gl.log["file"]) as f:
        rc_new = [l for l in f if l.count(",") == 4]
    rc_old = [l for l in rc_new if ws_secs(l, 0) < rc_dep]
    check("RING-CALM: leaving a calm home stay the way out begins at the "
          "departure, not with the stay's samples (the track named after it)",
          rc_home and not sv_active() and bool(rc_new) and len(rc_old) <= 2
          and rc_dep - ws_secs(rc_new[0], 0) <= 5,
          repr((rc_home, sv_active(), len(rc_old), rc_new[:1], gl.log["file"])))
    rv_sec[0] = rc_sec0

    # driving past the home network without stopping is all recorded
    sv_reset(home=True)
    for i in range(300):
        sv_fix(i * 6.0, 0, 22.0)
    check("STAY: driving through home WiFi is never a stay",
          sv_active() is False and len(sv_lines()) >= 290)

    # home network lost during a stay: anchor points start, no resume
    sv_reset(home=True)
    sv_drift(150)
    check("STAY: setup - home stay", sv_active() and gl.log["still"]["home"])
    gl._wf.wifi.update(state="offline", home=False)
    sv_drift(11 * 60)
    beats = [l for l in sv_lines() if l.split(",")[2] == ""]
    check("STAY: home WiFi lost while staying -> heartbeats, still a stay",
          sv_active() and gl.log["still"]["home"] is False
          and 2 <= len(beats) <= 4, "beats=%d" % len(beats))

    # HB: the stay's heartbeat needs no fix; GAP: windows across a fix gap;
    # ORDER: the way out stays in time order

    def hb_fix(east, north, hdop=1.0, nofix=False, speed=NOISE):
        """Like sv_fix; nofix leaves pos/time stale (no new GPS epoch)."""
        if speed == NOISE:
            speed = rnd.uniform(0, 22)
        _clock[0] += gl.SAMPLE
        if nofix:
            gl.log_tick()
            return
        sec = rv_sec[0]
        rv_sec[0] += 1
        gl.st.update(valid=True, date="2026-10-18",
                     time="%02d:%02d:%02d" % (8 + sec // 3600,
                                              (sec // 60) % 60, sec % 60),
                     lat=47.5 + north * M_LAT, lon=19.0 + east * M_LON,
                     alt=100.0, pos_at=_clock[0], hdop=hdop,
                     hdop_at=_clock[0], status="A", quality=1, fixtype=3,
                     speed=speed)
        gl.log_tick()

    def hb_secs(line):
        tc = line.strip().split(",")[4]
        return calendar.timegm((int(tc[0:4]), int(tc[4:6]), int(tc[6:8]),
                                int(tc[9:11]), int(tc[11:13]),
                                int(tc[13:15]), 0, 0, 0))

    # calendar arithmetic against the CPython calendar
    ok = True
    for y, m, d, hh, mi, ss in ((2026, 10, 18, 8, 0, 0), (2026, 12, 31, 23, 59, 59),
                                (2028, 2, 29, 12, 0, 0), (2100, 3, 1, 0, 0, 0),
                                (2000, 1, 1, 0, 0, 0), (2099, 12, 31, 23, 59, 59)):
        secs = calendar.timegm((y, m, d, hh, mi, ss, 0, 0, 0))
        gl.st.update(date="%04d-%02d-%02d" % (y, m, d),
                     time="%02d:%02d:%02d" % (hh, mi, ss))
        iso = "%04d-%02d-%02dT%02d:%02d:%02dZ" % (y, m, d, hh, mi, ss)
        fs = gl._fix_s()                 # (none outside 2020-2099: _ymd_ok)
        ok = ok and (fs is None if y in (2000, 2100) else fs + _EPOCH_S == secs) \
            and gl._stamp_s(secs - _EPOCH_S)[0] == iso
    ok = ok and gl._stamp_s(calendar.timegm((2026, 12, 31, 23, 59, 59, 0, 0, 0)) - _EPOCH_S
                             + 1)[0] == "2027-01-01T00:00:00Z"
    check("HB: UTC date arithmetic matches the calendar (year end, leap, 2100)",
          ok)
    # the clock counts from 2020: a small int on MicroPython (< 2**30)
    gl.st.update(date="2026-10-18", time="08:00:00")
    s20 = gl._fix_s() if hasattr(gl, "_fix_s") else None
    check("HB: internal seconds count from 2020 and stay below 2**30",
          s20 is not None and 0 < s20 < 2 ** 30
          and gl._stamp_s(s20)[0] == "2026-10-18T08:00:00Z"
          and gl._fix_s() + _EPOCH_S == calendar.timegm((2026, 10, 18, 8, 0, 0, 0, 0, 0)),
          "s20=%s" % s20)
    # a receiver past a GPS week rollover says 1999 (read as 2099) or 2000:
    # such a fix is not used, moving or in a stay. (From 2088 on its
    # seconds overflowed the departure ring: CPython raised, the board
    # stamped the way out 1951; the README's week-rollover note.)
    def hb_dated(date, n, east=0.0):
        errs = []
        for k in range(n):
            _clock[0] += gl.SAMPLE
            gl.st.update(valid=True, date=date, time="08:00:%02d" % k,
                         lat=47.5, lon=19.0 + (east + k * 6.0) * M_LON,
                         alt=100.0, pos_at=_clock[0], hdop=1.0,
                         hdop_at=_clock[0], status="A", quality=1,
                         fixtype=3, speed=22.0)
            try:
                gl.log_tick()
            except Exception as e:
                errs.append(e)
        return errs

    sv_reset()
    errs = hb_dated("2099-08-22", 20) + hb_dated("2000-01-01", 20)
    check("HB: a fix dated 2099 or 2000 (GPS week rollover) is not used",
          not errs and not sv_lines() and gl.log["clock"] is None,
          "errs=%r lines=%s" % (errs[:1], sv_lines()[:1]))
    sv_reset()
    sv_drift(150)
    ok0, n0 = sv_active(), len(sv_lines())
    errs = hb_dated("2099-08-22", 40, east=200.0)
    check("HB: ... nor in a stay (no overflow, no way out stamped wrong)",
          ok0 and not errs and sv_active() and len(sv_lines()) == n0,
          "errs=%r active=%s new=%s" % (errs[:1], sv_active(),
                                        sv_lines()[n0:n0 + 1]))

    # TIME-BACK: one plausible but false time (a receiver glitch, 3 h on)
    # became last_t, and every later line, heartbeats too, was older:
    # nothing was written until a reboot. Usable fixes that stay over an
    # hour behind it for TIME_BACK_N seconds let it go: a new segment, the
    # false line still in RAM dropped, a diag line.
    def tb_walk(k0, n, hh=8):
        for k in range(k0, k0 + n):
            _clock[0] += gl.SAMPLE
            gl.st.update(valid=True, date="2026-10-18",
                         time="%02d:%02d:%02d" % (hh, k // 60, k % 60),
                         lat=47.5, lon=19.0 + k * 1.4 * M_LON, alt=100.0,
                         pos_at=_clock[0], hdop=1.0, hdop_at=_clock[0],
                         status="A", quality=1, fixtype=3, speed=1.4)
            gl.log_tick()

    tb_saved = rnd.getstate(), rv_sec[0]     # (later tests keep theirs)
    sv_reset()
    try:
        os.remove(gl.DIAG_FILE)
    except OSError:
        pass
    tb_walk(0, 30)
    tb_walk(30, 1, hh=11)                    # the glitch: 3 h on
    tb_walk(31, 89)
    gl.flush()
    tb_l = sv_lines()
    tb_t = [l.strip().split(",")[4] for l in tb_l]
    tb_after = [x for x in tb_t if "T080031Z" <= x[8:] <= "T080159Z"]
    tb_txt = ""
    for n in sorted(os.listdir(rv_dir)):
        if n.endswith((".trk", ".trb")):
            with open(os.path.join(rv_dir, n)) as f:
                tb_txt += f.read()
    tb_d = []
    try:
        with open(gl.DIAG_FILE) as f:
            tb_d = [x for x in f if x.startswith("time back")]
    except OSError:
        pass
    check("TIME-BACK: a false future time lets go after TIME_BACK_N fixes "
          "an hour behind it: the walk goes on in a new segment",
          len(tb_after) >= 89 - gl.TIME_BACK_N - 2
          and not any(x[9:11] == "11" for x in tb_t)
          and "\n-\n" in tb_txt and len(tb_d) == 1,
          "after=%d glitch=%s diag=%r" % (
              len(tb_after), [x for x in tb_t if x[9:11] == "11"], tb_d))
    # ... in a stay too, where no track line is sampled: the anchor
    # points come again
    sv_reset()
    sv_drift(150)
    tb_b0 = len([l for l in sv_lines() if l.split(",")[2] == ""])
    gl.log["last_t"] = "2026-10-18T23:00:00Z"
    sv_drift(400)
    tb_b1 = len([l for l in sv_lines() if l.split(",")[2] == ""])
    check("TIME-BACK: ... in a stay too, the anchor points come again",
          sv_active() and tb_b1 > tb_b0 and gl.log["last_t"] is not None
          and gl.log["last_t"] < "2026-10-18T23",
          "beats %d -> %d last_t=%s" % (tb_b0, tb_b1, gl.log["last_t"]))
    rnd.setstate(tb_saved[0])
    rv_sec[0] = tb_saved[1]

    # HDOP too dilute for 30 min after entering: anchor points keep coming
    sv_reset()
    sv_drift(150)
    check("HB: setup - away stay", sv_active() is True)
    n0 = len([l for l in sv_lines() if l.split(",")[2] == ""])
    for _ in range(30 * 60):
        hb_fix(rnd.uniform(-15, 15), rnd.uniform(-15, 15), hdop=8.0)
    beats = [l for l in sv_lines() if l.split(",")[2] == ""]
    check("HB: HDOP > MAX_HDOP for 30 min still writes an anchor every 5 min",
          len(beats) - n0 >= 6, "beats=%d" % (len(beats) - n0))

    # no fix at all for 30 min: stamped from the last fix's time + ticks
    sv_reset()
    sv_drift(150)
    last_fix_line = sv_lines()[-1]
    t_last = rv_sec[0] - 1                      # seconds of the last fix
    for _ in range(30 * 60):
        hb_fix(0, 0, nofix=True)
    beats = [l for l in sv_lines() if l.split(",")[2] == ""]
    secs = [hb_secs(l) for l in beats]
    gaps = [b - a for a, b in zip(secs, secs[1:])]
    t0 = calendar.timegm((2026, 10, 18, 8, 0, 0, 0, 0, 0))
    check("HB: no fix for 30 min still writes an anchor every 5 min",
          len(beats) >= 7 and all(gl.STILL_HEARTBEAT // 1000 <= g
                                  <= gl.STILL_HEARTBEAT // 1000 + 2
                                  for g in gaps[1:]),
          "beats=%d gaps=%s" % (len(beats), gaps))
    check("HB: the anchor time runs on from the last GPS time",
          bool(secs) and abs(secs[-1] - (t0 + t_last + 30 * 60)) <= 300,
          "last=%s expected~%s" % (secs[-1:], t0 + t_last + 30 * 60))

    # at home there is no heartbeat, fix or not
    sv_reset(home=True)
    sv_drift(150)
    n_before = len(sv_lines())
    for _ in range(20 * 60):
        hb_fix(0, 0, nofix=True)
    check("HB: a home stay writes nothing without a fix either",
          len(sv_lines()) == n_before and gl.log["file"] is None)

    nt_saved = rnd.getstate(), rv_sec[0]     # (later tests keep theirs:
                                             # 8 + rv_sec // 3600 is the hour)
    # HB-FAR: indoors the drift stays out past STILL_NEAR, under STILL_EXIT,
    # its centroid on the anchor (no move): the gate on the last sample's
    # distance held every anchor point back, an office stay was silent for
    # 98 min (2026-11-20). Now 2 * STILL_HEARTBEAT at most between them.
    sv_reset()
    sv_drift(150)
    ok0 = sv_active()
    n0 = len([l for l in sv_lines() if l.split(",")[2] == ""])
    for k in range(60 * 60):
        s_ = 1 if k % 2 else -1
        hb_fix(s_ * rnd.uniform(70, 90), rnd.uniform(-10, 10))
    beats = [l for l in sv_lines() if l.split(",")[2] == ""][n0:]
    secs = [hb_secs(l) for l in beats]
    gaps = [b - a for a, b in zip(secs, secs[1:])]
    check("HB-FAR: drift 70-90 m out for 60 min still writes an anchor point "
          "every 2 * STILL_HEARTBEAT at most",
          ok0 and sv_active() and len(beats) >= 5
          and all(g <= 2 * gl.STILL_HEARTBEAT // 1000 + 2 for g in gaps),
          "active=%s beats=%d gaps=%s" % (sv_active(), len(beats), gaps))

    # HB-FAR-OUT: ... but no anchor point in a walk off that begins as the
    # cap runs out: one 31 s into it lost the first 50 m of the way
    hfo_bad = []
    for lead in (40, 30, 20):
        sv_reset()
        sv_drift(150)
        sl_ = gl.log["still"]
        k = 0
        while gl._age_s(sl_["hb_at"]) < 2 * gl.STILL_HEARTBEAT // 1000 - lead:
            hb_fix((1 if k % 2 else -1) * rnd.uniform(70, 90),
                   rnd.uniform(-10, 10))
            k += 1
        t_walk = rv_sec[0]
        for j in range(400):
            hb_fix(80 + j * 1.4, 0, speed=5.0)
        t0_ = calendar.timegm((2026, 10, 18, 8, 0, 0, 0, 0, 0))
        late = [l for l in sv_lines() if l.split(",")[2] == ""
                and hb_secs(l) - t0_ >= t_walk]
        way = [sv_m(l) for l in sv_lines() if l.split(",")[2] != ""
               and hb_secs(l) - t0_ >= t_walk]
        if sv_active() or late or not way or min(way[:5]) > 100:
            hfo_bad.append((lead, sv_active(), len(late), way[:3]))
    check("HB-FAR-OUT: a walk off from the drift band as the cap runs out "
          "gets no anchor point, its way out starts out there", not hfo_bad,
          hfo_bad)

    # HOME-HB: HOME_HEARTBEAT (opt-in) writes an anchor point that often at
    # home, fix or not; 0 (the default) nothing, as before
    _hh_saved = getattr(gl, "HOME_HEARTBEAT", None)
    try:
        gl.HOME_HEARTBEAT = 3600000
        sv_reset(home=True)
        sv_drift(150)
        ok0, home0 = sv_active(), gl.log["still"]["home"]
        n0 = len([l for l in sv_lines() if l.split(",")[2] == ""])
        for _ in range(3 * 3600 + 120):
            hb_fix(0, 0, nofix=True)
        beats = [l for l in sv_lines() if l.split(",")[2] == ""][n0:]
        secs = [hb_secs(l) for l in beats]
        gaps = [b - a for a, b in zip(secs, secs[1:])]
        check("HOME-HB: HOME_HEARTBEAT=3600 writes an anchor point an hour at "
              "home, without a fix, and closes its file",
              ok0 and home0 and sv_active() and len(beats) == 3
              and all(3600 <= g <= 3602 for g in gaps)
              and all(gl._dist(gl.log["still"]["anchor"][0],
                               gl.log["still"]["anchor"][1],
                               float(l.split(",")[0]),
                               float(l.split(",")[1])) < 1 for l in beats)
              and gl.log["file"] is None,
              "ok=%s home=%s beats=%d gaps=%s file=%s" % (
                  ok0, home0, len(beats), gaps, gl.log["file"]))
        # the radio asleep (sleep_home): no point until a round is up on
        # the home WiFi, a round asked for; a board that left without a fix
        # stamped home all the while
        sv_reset(home=True)
        sv_drift(150)
        gl._wf.wifi.update(state="sleep", sleep_home=True, wake=False)
        n0 = len(sv_lines())
        for _ in range(3600 + 60):
            hb_fix(0, 0, nofix=True)
        asleep = (len(sv_lines()) - n0, gl._wf.wifi.get("wake"))
        gl._wf.wifi.update(state="connected", home=True, sleep_home=False)
        for _ in range(3):
            hb_fix(0, 0, nofix=True)
        woke = len([l for l in sv_lines()[n0:] if l.split(",")[2] == ""])
        check("HOME-HB: with the radio asleep no anchor point, a round is "
              "asked for; on the home WiFi it comes", sv_active()
              and asleep == (0, True) and woke == 1, (asleep, woke))
        # due 40 s into a walk out of the door: none in the way out
        sv_reset(home=True)
        sv_drift(150)
        sl_ = gl.log["still"]
        sl_["hb_at"] = gl._stamp() - (gl.HOME_HEARTBEAT // 1000 - 40)
        t_walk = rv_sec[0]
        gl._wf.wifi.update(state="sleep", sleep_home=True)
        for j in range(300):
            hb_fix(j * 1.4, 0, speed=5.0)
            if j == 60:                  # (a round up mid-walk)
                gl._wf.wifi.update(state="connected", home=True)
        t0_ = calendar.timegm((2026, 10, 18, 8, 0, 0, 0, 0, 0))
        late = [l for l in sv_lines() if l.split(",")[2] == ""
                and hb_secs(l) - t0_ >= t_walk]
        check("HOME-HB: an anchor point due in a walk out of the door is not "
              "written", late == [], late)
        gl.HOME_HEARTBEAT = 0
        sv_reset(home=True)
        sv_drift(150)
        n0 = len(sv_lines())
        for _ in range(2 * 3600):
            hb_fix(0, 0, nofix=True)
        check("HOME-HB: HOME_HEARTBEAT=0 (the default) writes nothing at home",
              len(sv_lines()) == n0)
        hh_env = []
        _hh_say, gl._say = gl._say, lambda l: hh_env.append(l)
        try:
            for v_ in ("3600", "0", "5", "x", "90000", ""):
                gl.HOME_HEARTBEAT = 7000
                getattr(gl._wf, "_home_heartbeat_env", lambda e: None)(
                    {"HOME_HEARTBEAT": v_})
                hh_env.append(gl.HOME_HEARTBEAT)
        finally:
            gl._say = _hh_say
        check("HOME-HB: .env HOME_HEARTBEAT 0 or 600-86400 s, else refused "
              "(said, the default kept)",
              hh_env == [3600000, 0, "env HOME_HEARTBEAT not 0 or 600-86400 s, "
                         "using 7 s", 7000,
                         "env HOME_HEARTBEAT not 0 or 600-86400 s, using 7 s",
                         7000,
                         "env HOME_HEARTBEAT not 0 or 600-86400 s, using 7 s",
                         7000, 7000], hh_env)
    finally:
        gl.HOME_HEARTBEAT = _hh_saved if _hh_saved is not None else 0

    # STAY-DIAG: a stay's start, end and how it ended are diag lines: which
    # of recede, gap or the access points ended the office stay was not
    # known afterwards (2026-11-20)
    sd_said = []
    _sd_say, gl._say = gl._say, lambda l: sd_said.append(l)
    try:
        sv_reset()
        sv_drift(150)
        for i in range(1, 300):
            sv_fix(i * 2.0, 0, 7.0)              # walking off, 600 m
    finally:
        gl._say = _sd_say
    sd_stay = [l for l in sd_said if l.startswith("stay ")]
    check("STAY-DIAG: a stay's start and its end (recede, how far) are diag "
          "lines", not sv_active() and len(sd_stay) == 2
          and sd_stay[0].startswith("stay away kept ")
          and sd_stay[1].startswith("stay end recede far "), sd_said)

    # HOLD-HOME: at home, HOLD_RELEASE without a fix, what a stay being
    # proven held is drift, dropped: after a boot at home 34 points over 57 m
    # went up as a trip (2026-11-21). Away it is written, as before.
    for home in (True, False):
        hh_said = []
        _hh_say2, gl._say = gl._say, lambda l: hh_said.append(l)
        try:
            sv_reset(home=home)
            sv_drift(90, box=15.0, step=5.0)     # 90 s: no stay proven
            held = len(gl.log["batch"])
            for _ in range((gl.HOLD_RELEASE + 2 * gl.FLUSH) // 1000):
                hb_fix(0, 0, nofix=True)
        finally:
            gl._say = _hh_say2
        lines = [l for l in sv_lines() if l.split(",")[2] != ""]
        if home:
            check("HOLD-HOME: at home the held drift is dropped after "
                  "HOLD_RELEASE without a fix, a diag line",
                  held >= 60 and not sv_active() and lines == []
                  and gl.log["batch"] == []
                  and any(l.startswith("stay drift dropped ") for l in hh_said),
                  "held=%d lines=%d said=%s" % (held, len(lines), hh_said))
        else:
            check("HOLD-HOME: ... away it is written, as before",
                  held >= 60 and len(lines) >= 60
                  and not any(l.startswith("stay drift") for l in hh_said),
                  "held=%d lines=%d" % (held, len(lines)))
    # HOLD-HOME-2: the drop lets the hold go: the first fix back is kept,
    # one diag line; a way in from farther out is kept; lines held away
    # are written when home comes up meanwhile
    hh_said = []
    _hh_say3, gl._say = gl._say, lambda l: hh_said.append(l)
    try:
        sv_reset(home=True)
        sv_drift(90, box=15.0, step=5.0)
        for _ in range((gl.HOLD_RELEASE + 2 * gl.FLUSH) // 1000):
            hb_fix(0, 0, nofix=True)
        n0 = len(sv_lines())
        hb_fix(100.0, 0)                 # the first fix back, 100 m out
        first_kept = len(sv_lines()) == n0 + 1
        drops = len([l for l in hh_said if l.startswith("stay drift")])
        sv_reset(home=True)
        for i in range(60):              # a walk in from 140 m, then sitting
            sv_fix(140 - i * 1.5, 0, 5.0)
        sv_drift(45, box=6.0, step=2.0)
        for _ in range((gl.HOLD_RELEASE + 2 * gl.FLUSH) // 1000):
            hb_fix(0, 0, nofix=True)
        way_in = [sv_m(l) for l in sv_lines() if l.split(",")[2] != ""]
        sv_reset()                       # away: fixes 3 km out, no stay
        for i in range(95):
            sv_fix(3000 + rnd.uniform(-20, 20), rnd.uniform(-20, 20))
        held_away = len(gl.log["batch"])
        for k_ in range((gl.HOLD_RELEASE + 2 * gl.FLUSH) // 1000):
            if k_ == 400:
                gl._wf.wifi.update(state="connected", home=True)
            hb_fix(0, 0, nofix=True)
        away_lines = len([l for l in sv_lines() if l.split(",")[2] != ""])
    finally:
        gl._say = _hh_say3
        gl._wf.wifi.update(state="offline", home=False)
    check("HOLD-HOME-2: after the drop the first fix back is kept (one diag "
          "line); a way in from 140 m is kept beyond STILL_NEAR; lines held "
          "away are written when home comes up meanwhile",
          first_kept and drops == 1
          and len([m for m in way_in if m > 60]) >= 50
          and held_away >= 60 and away_lines >= held_away,
          (first_kept, drops, len([m for m in way_in if m > 60]), held_away,
           away_lines))
    rnd.setstate(nt_saved[0])
    rv_sec[0] = nt_saved[1]

    # STAYWIFI: without a fix on the way (a train), an away stay ended only
    # at home, and every heartbeat until then was stamped at the old place.
    # The keep-alive scans tell that the access points around are gone.
    def ka_setup(aps):
        sv_reset()
        sv_drift(150)
        w = gl.network.WLAN(gl.network.STA_IF)
        gl._wf.wifi.update(wlan=w, state="not found",
                       nets=[{"ssid": "phone", "pw": "x", "home": False}])
        WLAN.scan_aps = aps
        return gl.log["still"]["active"]

    def ka_run(secs):
        for _ in range(secs):
            hb_fix(0, 0, nofix=True)
            gl._wf.keepalive_tick(_clock[0])

    def ka_beats():
        return len([l for l in sv_lines() if l.split(",")[2] == ""])

    office = ("office", -60, b"\x01" * 6)
    cafe = ("cafe", -85, b"\x04" * 6)
    phone = ("phone", -40, b"\x09" * 6)
    train = ("MAVSTART-WIFI", -70, b"\x03" * 6)
    saved_aps = WLAN.scan_aps
    try:
        ok_a = ka_setup([office, cafe, phone])
        ka_run(60)
        WLAN.scan_aps = [phone, train]   # the phone hotspot comes along
        ka_run(3 * 60)
        left = not gl.log["still"]["active"]
        b0 = ka_beats()
        ka_run(30 * 60)
        beats_after = ka_beats() - b0
        # the same place: APs fading in and out for 40 s is no departure
        ok_b = ka_setup([office, cafe])
        ka_run(60)
        WLAN.scan_aps = []
        ka_run(40)
        WLAN.scan_aps = [cafe]
        ka_run(10 * 60)
        stayed = gl.log["still"]["active"]
        b0 = ka_beats()
        ka_run(10 * 60)
        stayed_beats = ka_beats() - b0
        # nothing around while learning: no WiFi verdict, as before
        ok_c = ka_setup([])
        ka_run(60)
        WLAN.scan_aps = [train]
        ka_run(5 * 60)
        no_aps = gl.log["still"]["active"]
    finally:
        WLAN.scan_aps = saved_aps
        gl._wf.wifi.update(wlan=None, state="offline", nets=[])
    check("STAYWIFI: setup - away stays", ok_a and ok_b and ok_c)
    check("STAYWIFI: the stay's access points gone -> the stay ends, no fix",
          left)
    check("STAYWIFI: no heartbeat at the old place after leaving",
          beats_after == 0, "beats=%d" % beats_after)
    check("STAYWIFI: APs fading for 40 s at the same place keep the stay",
          stayed and stayed_beats >= 1, "beats=%d" % stayed_beats)
    check("STAYWIFI: no access points while learning -> the stay goes on",
          no_aps)
    # STAYWIFI: the access points gone write a way out only when the last
    # sample was out past STILL_NEAR; otherwise the ring is the stay's
    # drift (its last receding run, within metres of the anchor) and the
    # stay just ends
    res = []
    try:
        for last in ((1, 3, 6, 10), (60, 80, 100, 120)):
            ka_setup([office, cafe])
            ka_run(60)
            n0 = len(sv_lines())
            for m in last:
                hb_fix(m, 0, speed=0.0)
            WLAN.scan_aps = []
            ka_run(3 * 60)
            res.append((not gl.log["still"]["active"], sv_lines()[n0:]))
    finally:
        WLAN.scan_aps = saved_aps
        gl._wf.wifi.update(wlan=None, state="offline", nets=[])
    check("STAYWIFI: left near the anchor: the stay ends, no drift written",
          res[0][0] and res[0][1] == [], repr(res[0]))
    check("STAYWIFI: left out past STILL_NEAR: the way out is written",
          res[1][0] and len(res[1][1]) >= 3
          and sv_m(res[1][1][-1]) > 110, repr(res[1]))

    # GAP: a minute at A, fix lost for an hour, back 1.5 km away
    sv_reset()
    sv_drift(119, box=10.0, step=3.0)
    for _ in range(3600):
        hb_fix(0, 0, nofix=True)
    hb_fix(1500, 0)
    first_b = sv_lines()[-1]
    for _ in range(5):
        hb_fix(1500, 0)
    beats = [l for l in sv_lines() if l.split(",")[2] == ""]
    check("GAP: a fix gap does not prove a stay at the old place",
          sv_active() is False and beats == [],
          "active=%s beats=%s" % (sv_active(), beats))
    check("GAP: the first fix after the gap is kept",
          abs(float(first_b.split(",")[1]) - (19.0 + 1500 * M_LON)) < 1e-4,
          repr(first_b))

    # GAP: the same place after a gap keeps its windows
    sv_reset()
    sv_drift(70, box=10.0, step=3.0)
    prev_before = gl.log["still"]["prev"]
    for _ in range(45):
        hb_fix(0, 0, nofix=True)
    hb_fix(2, 2)
    check("GAP: a gap at the same place keeps the previous window",
          prev_before is not None and gl.log["still"]["prev"] is prev_before)
    sv_drift(60, box=10.0, step=3.0)
    check("GAP: ... and the stay is entered on time",
          sv_active() is True)

    # GAPFAR: an away stay, no fix for 2 min (a metro, a garage), then
    # sitting still elsewhere: nothing recedes, so the stay never ended and
    # nothing was written there (no heartbeat either: last sample far out).
    # Own random source: later tests depend on rnd's sequence.
    grnd = random.Random(2)

    def g_drift(seconds, east=0.0, box=10.0, step=3.0):
        e = n = 0.0
        for _ in range(seconds):
            e = max(-box, min(box, e + grnd.uniform(-step, step)))
            n = max(-box, min(box, n + grnd.uniform(-step, step)))
            sv_fix(east + e, n, 1.0)

    sv_reset()
    g_drift(150)
    ok0 = sv_active()
    for _ in range(120):
        hb_fix(0, 0, nofix=True, speed=0.0)
    n0 = len(sv_lines())
    g_drift(10 * 60, east=3000.0, box=1.0, step=0.5)   # outdoors: still
    a = gl.log["still"]["anchor"]
    there = [l for l in sv_lines()[n0:] if sv_m(l) > 2900]
    check("GAPFAR: back after a gap 3 km away, sitting still: the stay ends",
          ok0 and (not sv_active() or gl._dist(a[0], a[1], 47.5, 19.0) > 2900)
          and len(there) >= 1, "active=%s there=%d" % (sv_active(), len(there)))
    check("GAPFAR: ... the new place starts from the first fix there",
          bool(there) and there[0] == sv_lines()[n0], repr(there[:1]))
    # 200 m out, sitting still (no clear jump): STILL_MIN_FIXES fixes there
    # over STILL_GAP_STAY end it, the way out from the first of them.
    # (STILL_EXIT_N samples out there did: a jump frozen for 3 s too.)
    def g_gap():
        sv_reset()
        g_drift(150)
        ok = sv_active()
        for _ in range(120):
            hb_fix(0, 0, nofix=True, speed=0.0)
        return ok, len(sv_lines())

    gap_stay = gl.STILL_GAP_STAY
    gap_jump = gl.STILL_GAP_JUMP
    ok0, n0 = g_gap()
    states = []
    first = None
    for k in range(gap_stay // 1000 + 5):
        sv_fix(200.0 + grnd.uniform(-1, 1), grnd.uniform(-1, 1), 0.0)
        first = first or gl._tc()
        states.append(sv_active())
    left = states.index(False) if False in states else None
    new = sv_lines()[n0:]
    check("GAPFAR: 200 m out after a gap, sitting still: leaves after "
          "STILL_GAP_STAY", ok0 and left is not None
          and gap_stay // 1000 <= left
          <= gap_stay // 1000 + 1, "left at %s" % left)
    check("GAPFAR: ... the way out starts at the first fix there",
          bool(new) and abs(sv_m(new[0]) - 200) < 3
          and new[0].endswith(first + "\n"), "%r %s" % (new[:1], first))
    # the false departures the review found: one 320 m outlier, a jump
    # frozen 200 m out for 3 s, a cold start walking in from 230 m
    ok0, n0 = g_gap()
    sv_fix(320.0, 0, 0.0)
    g_drift(30)
    out = [l for l in sv_lines()[n0:] if sv_m(l) > gl.STILL_EXIT]
    check("GAPFAR: one 320 m outlier after a gap keeps the stay, no spike",
          ok0 and sv_active() and not out, "active=%s out=%s" % (
              sv_active(), out))
    ok0, n0 = g_gap()
    for _ in range(3):
        sv_fix(200.0, 0, 0.0)
    g_drift(30)
    out = [l for l in sv_lines()[n0:] if sv_m(l) > gl.STILL_EXIT]
    check("GAPFAR: a jump frozen 200 m out for 3 s after a gap keeps the stay",
          ok0 and sv_active() and not out, "active=%s out=%s" % (
              sv_active(), out))
    ok0, n0 = g_gap()
    for m in range(230, 0, -15):                  # converging, 15 m a fix
        sv_fix(float(m), 0, 0.0)
    g_drift(30)
    out = [l for l in sv_lines()[n0:] if sv_m(l) > gl.STILL_EXIT]
    check("GAPFAR: a cold start walking in from 230 m keeps the stay",
          ok0 and sv_active() and not out, "active=%s out=%s" % (
              sv_active(), out))
    # ... and what still leaves after a gap: walking on away (a receding
    # run), indoor drift at a new place 400 m away (fixes coming closer
    # every other second are not counted, nor do they start over)
    ok0, n0 = g_gap()
    left = None
    for k in range(60):
        sv_fix(160.0 + k * 1.4, 0, 5.0)
        if left is None and not sv_active():
            left = k + 1
    check("GAPFAR: walking on away after a gap leaves (receding run)",
          ok0 and left is not None and left <= gl.STILL_EXIT_SLOW + 1,
          "left after %s" % left)
    ok0, n0 = g_gap()
    states = []
    for k in range(3 * 60):
        sv_fix(400.0 + grnd.uniform(-35, 35), grnd.uniform(-35, 35), 0.0)
        states.append(sv_active())
    left = states.index(False) if False in states else None
    check("GAPFAR: indoor drift 400 m away after a gap ends the stay",
          ok0 and left is not None and left <= 2 * gap_stay // 1000,
          "left at %s" % left)
    ok0, n0 = g_gap()
    sv_fix(gap_jump + 50.0, 0, 0.0)
    check("GAPFAR: one fix past STILL_GAP_JUMP after a gap ends it at once",
          ok0 and not sv_active())
    # a gap with the fix back at the stay keeps it
    sv_reset()
    g_drift(150)
    for _ in range(120):
        hb_fix(0, 0, nofix=True, speed=0.0)
    g_drift(60)
    check("GAPFAR: a gap with the fix back at the place keeps the stay",
          sv_active())

    # ORDER: an anchor point due while the car drives off
    sv_reset()
    sv_drift(150, box=10.0, step=3.0)
    gl.log["still"]["hb_at"] = gl._stamp() - gl.STILL_HEARTBEAT // 1000 + 4
    for i in range(1, 41):
        hb_fix(i * 6.0, 0, speed=22.0)
    lines = sv_lines()
    ts = [hb_secs(l) for l in lines]
    check("ORDER: the track stays in time order through a departure",
          all(b >= a for a, b in zip(ts, ts[1:])) and sv_active() is False,
          "steps back=%d" % sum(1 for a, b in zip(ts, ts[1:]) if b < a))
    out = [l for l in lines if sv_m(l) > 15]
    check("ORDER: the way out is still written from near the anchor",
          bool(out) and sv_m(out[0]) < 60.0,
          repr(out[0] if out else None))
    # ... and on foot: an anchor point falling due 25 s into a 2 m/s walk out
    # (still within STILL_NEAR) was stamped there, and the way out lost the
    # 50 m before it: anchor to 52 m out in a second
    rs = rnd.getstate()                  # (the later tests' drift unchanged)
    sv_reset()
    sv_drift(150, box=10.0, step=3.0)
    n0 = len(sv_lines())
    gl.log["still"]["hb_at"] = gl._stamp() - gl.STILL_HEARTBEAT // 1000 + 25
    for i in range(1, 201):
        sv_fix(i * 2.0, 0, speed=2.0)
    gl.flush()
    lines = sv_lines()[n0:]
    step = []
    for a, b in zip(lines, lines[1:]):
        dt = hb_secs(b) - hb_secs(a)
        step.append(gl._dist(*(map(float, a.split(",")[:2])),
                             *map(float, b.split(",")[:2])) / max(dt, 1))
    out = [l for l in lines if l.split(",")[2] != ""]
    check("ORDER: an anchor point due on a walk out waits; the way out keeps "
          "its first metres",
          sv_active() is False and bool(out) and sv_m(out[0]) < 15.0
          and max(step) < 2 * gl.STILL_RUN,
          repr((out[0] if out else None, max(step) if step else None)))
    rnd.setstate(rs)

    # BEATPASS (2026-11-04, on the road): a walk to the car past STILL_NEAR held
    # the due anchor point back, the car then passed the anchor 44 m off, and
    # that second's anchor point, with the way out after it, read 158 km/h
    sv_reset()
    sv_drift(150, box=10.0, step=3.0)
    n0 = len(sv_lines())
    gl.log["still"]["hb_at"] = gl._stamp() - gl.STILL_HEARTBEAT // 1000 + 4
    for i in range(60):
        sv_fix(90.0 + (i % 7), 30.0)               # at the car, 95 m out
    n1 = len(sv_lines())
    for i in range(45):
        sv_fix(90.0 - i * 8.0, -44.0, 30.0)        # the drive past, 8 m/s
    gl.flush()
    lines = sv_lines()
    step = []
    for a, b in zip(lines[n1:], lines[n1 + 1:]):
        dt = hb_secs(b) - hb_secs(a)
        step.append(gl._dist(*(map(float, a.split(",")[:2])),
                             *map(float, b.split(",")[:2])) / max(dt, 1))
    beats = [l for l in lines[n1:] if l.split(",")[2] == ""]
    check("BEATPASS: an anchor point due while out past STILL_NEAR waits; the "
          "car passing within STILL_NEAR writes none, no false speed on the way out",
          n1 == n0 and not beats and sv_active() is False
          and bool(step) and max(step) < 12.0,
          repr((n0, n1, len(beats), max(step) if step else None)))
    # ... and coming back to stay: the anchor points go on once it holds
    sv_reset()
    sv_drift(150, box=10.0, step=3.0)
    gl.log["still"]["hb_at"] = gl._stamp() - gl.STILL_HEARTBEAT // 1000 + 4
    for i in range(30):
        sv_fix(90.0, 30.0)
    n1 = len(sv_lines())
    wait = None
    for i in range(gl.STILL_BACK // 1000 + 10):
        sv_fix(5.0, 5.0)
        if wait is None and len(sv_lines()) > n1:
            wait = i + 1
    check("BEATBACK: back at the place the anchor point comes after STILL_BACK",
          sv_active() is True and wait is not None
          and gl.STILL_BACK // 1000 - 1 <= wait <= gl.STILL_BACK // 1000 + 2,
          repr(wait))
    # ... and under drift out past STILL_NEAR all the time it is late, not lost
    sv_reset()
    sv_drift(150, box=10.0, step=3.0)
    gl.log["still"]["hb_at"] = gl._stamp() - gl.STILL_HEARTBEAT // 1000
    n1 = len(sv_lines())
    wait = None
    for i in range(gl.STILL_HEARTBEAT // 1000 + 10):
        sv_fix(5.0 if i % 20 else 70.0, 5.0)
        if wait is None and len(sv_lines()) > n1:
            wait = i + 1
    check("BEATBACK: drift past STILL_NEAR every 20 s delays an anchor point by "
          "at most one STILL_HEARTBEAT",
          sv_active() is True and wait is not None
          and wait <= gl.STILL_HEARTBEAT // 1000 + 2, repr(wait))

    # BEATOUT: home WiFi lost while the board is out past STILL_NEAR (at the
    # car, 80 m out): the anchor points begin, but none stamped out there
    # (a home stay had none, so nothing else held this one back)
    bo_rs, bo_sec0 = rnd.getstate(), rv_sec[0]
    sv_reset(home=True)
    sv_drift(150, box=10.0, step=3.0)
    bo_home = sv_active() and gl.log["still"]["home"]
    for i in range(1, 58):
        sv_fix(i * 1.4, 0, 5.0)
    for i in range(20):
        sv_fix(80.0, (i % 3) * 0.5, 1.0)
    gl._wf.wifi.update(state="offline", home=False)
    n1 = len(sv_lines())
    for i in range(60):
        sv_fix(80.0, (i % 3) * 0.5, 1.0)
    beats = [l for l in sv_lines()[n1:] if l.split(",")[2] == ""]
    check("BEATOUT: home WiFi lost while out past STILL_NEAR: the stay goes "
          "on away, no anchor point stamped out there",
          bo_home and sv_active() and not gl.log["still"]["home"]
          and beats == [], repr((bo_home, sv_active(), beats)))
    rnd.setstate(bo_rs)
    rv_sec[0] = bo_sec0

    # EXIT: a frozen multipath jump is not a departure; a slow walk still is
    sv_reset()
    sv_drift(150, box=15.0, step=5.0)
    check("EXIT: setup - away stay", sv_active() is True)
    n0 = len(sv_lines())
    for _ in range(3):
        sv_fix(200.0, 0)                           # frozen 200 m jump, 3 s
    sv_drift(5, box=15.0, step=5.0)
    check("EXIT: a 3 s frozen jump to 200 m is not a departure",
          sv_active() is True and len(sv_lines()) == n0,
          "active=%s new=%d" % (sv_active(), len(sv_lines()) - n0))
    for i in range(9):
        sv_fix(200.0 + i * 1.5, 0)                 # jump that creeps 1.5 m/s
    check("EXIT: a creeping jump below STILL_STEP needs STILL_EXIT_SLOW samples",
          sv_active() is True)
    sv_fix(220.0, 0)
    check("EXIT: ... and leaves on the 10th sample out there",
          sv_active() is False)
    sv_reset()
    sv_drift(150, box=15.0, step=5.0)
    for i in range(1, 60):
        sv_fix(i * 6.0, 0, 22.0)
    check("EXIT: a car (6 m/s) leaves after STILL_EXIT_N gaining samples",
          sv_active() is False and len([l for l in sv_lines()
                                        if sv_m(l) > 150]) >= 25)

    # EXIT-BACK: out past STILL_EXIT a sample that falls back more than
    # STILL_TOL starts the departure count over: a jump bouncing 160-195 m
    # out never makes STILL_EXIT_SLOW samples that gained STILL_SLOW_GAIN.
    # After a fix gap too (_still_recede then counts every sample). Without
    # one a sample that falls back counts as one at the place: STILL_MOVE_HITS
    # window pairs out there move the anchor there.
    eb_rs, eb_sec0 = rnd.getstate(), rv_sec[0]
    eb = []
    for gap in (True, False):
        sv_reset()
        sv_drift(150, box=10.0, step=3.0)
        a0 = gl.log["still"]["anchor"]
        ok = sv_active()
        if gap:
            for _ in range(gl.STILL_GAP // 1000 + 5):
                hb_fix(0, 0, nofix=True)
        for k in range(12 if gap else 360):
            sv_fix((160.0, 190.0, 165.0, 195.0)[k % 4], 0, 1.0)
            ok = ok and sv_active()
        a = gl.log["still"]["anchor"] or a0     # (None: the stay ended)
        eb.append((ok, round(gl._dist(a0[0], a0[1], a[0], a[1]))))
    check("EXIT-BACK: samples bouncing 160-195 m out, after a fix gap or "
          "not, keep the stay; without a gap the anchor moves out there",
          eb[0][0] and eb[1][0] and eb[1][1] > gl.STILL_EXIT, repr(eb))
    rnd.setstate(eb_rs)
    rv_sec[0] = eb_sec0

    # ARRIVE: entering a stay closes the arrival track on any network; the
    # anchor file rotates every STILL_FILE while connected
    sv_reset()
    gl._wf.wifi.update(state="connected", home=False)
    for i in range(300):                            # 5 min drive at 6 m/s
        sv_fix(-6.0 * (300 - i), 0, 22.0)
    arrival = gl.log["file"]
    sv_drift(150, box=15.0, step=5.0)
    check("ARRIVE: the arrival track is closed when the stay begins",
          sv_active() and arrival in gl.pending() and gl.log["file"] != arrival,
          "file=%s pending=%s" % (gl.log["file"], gl.pending()))
    anchor_file = gl.log["file"]
    sv_drift(3600, box=15.0, step=5.0)
    check("ARRIVE: the anchor file rotates every STILL_FILE on WiFi",
          anchor_file in gl.pending() and len(gl.pending()) >= 3,
          "pending=%d" % len(gl.pending()))
    check("ARRIVE: files opened during the stay hold anchor points only",
          all(l.split(",")[2] == "" for p in gl.pending() if p >= anchor_file
              for l in open(p) if l.count(",") == 4))
    sv_reset()
    sv_drift(150, box=15.0, step=5.0)               # offline
    af, n_pend = gl.log["file"], len(gl.pending())
    sv_drift(3600, box=15.0, step=5.0)
    check("ARRIVE: offline the anchor file is kept open (nothing to upload to)",
          gl.log["file"] == af and len(gl.pending()) == n_pend)

    # HBFILE: a heartbeat that opens a file names it after its own time, and
    # the file closes once the home network is back, fix or not
    sv_reset(home=True)
    sv_drift(150, box=15.0, step=5.0)
    for _ in range(3600):
        hb_fix(0, 0, nofix=True)                    # an hour without a fix
    gl._wf.wifi.update(state="offline", home=False)
    for _ in range(10):
        hb_fix(0, 0, nofix=True)
    f = gl.log["file"]
    b = ([l for l in open(f) if l.count(",") == 4]
         if f and os.path.exists(f) else []) + list(gl.log["batch"])
    check("HBFILE: heartbeat file is named after the anchor point's time",
          f is not None and b and os.path.basename(f)[:15]
          == b[0].strip().split(",")[4].replace("T", "_")[:15],
          "file=%s line=%r" % (f, b[:1]))
    gl._wf.wifi.update(state="connected", home=True)
    for _ in range(5):
        hb_fix(0, 0, nofix=True)
    check("HBFILE: back on home WiFi the file closes without a fix",
          gl.log["file"] is None and gl.log["batch"] == [] and f in gl.pending())

    # BAND: settled 50-150 m from the anchor (out of the car, into the
    # building) moves the anchor there; the heartbeat goes on
    def beats_of(lines):
        return [l for l in lines if l.split(",")[2] == ""]

    sv_reset()
    sv_drift(150, box=10.0, step=3.0)
    check("BAND: setup - away stay", sv_active() is True)
    n0 = len(beats_of(sv_lines()))
    for _ in range(30 * 60):
        sv_fix(100 + rnd.uniform(-10, 10), rnd.uniform(-10, 10))
    new = beats_of(sv_lines())[n0:]
    a = gl.log["still"]["anchor"]
    a_off = gl._dist(a[0], a[1], 47.5, 19.0 + 100 * M_LON)
    check("BAND: 30 min settled 100 m away moves the anchor there",
          sv_active() is True and a_off < 15.0, "anchor %.1f m off" % a_off)
    check("BAND: ... and writes anchor points there every 5 min",
          len(new) >= 5 and all(80 < sv_m(l) < 120 for l in new[1:]),
          "beats=%d at %s m" % (len(new), [int(sv_m(l)) for l in new]))
    n0 = len(sv_lines())
    for i in range(1, 60):
        sv_fix(100 + i * 6.0, 0, 22.0)
    out = sv_lines()[n0:]
    check("BAND: driving off later leaves from the new anchor",
          sv_active() is False and bool(out) and 85 < sv_m(out[0]) < 130,
          "active=%s first=%s" % (sv_active(), out[:1]))
    # a visit to 100 m shorter than two windows does not move it
    sv_reset()
    sv_drift(150, box=10.0, step=3.0)
    for _ in range(90):
        sv_fix(100 + rnd.uniform(-10, 10), rnd.uniform(-10, 10))
    sv_drift(60, box=10.0, step=3.0)
    a = gl.log["still"]["anchor"]
    check("BAND: 90 s at 100 m that comes back keeps the anchor",
          sv_active() is True and gl._dist(a[0], a[1], 47.5, 19.0) < 15.0,
          "%.1f m" % gl._dist(a[0], a[1], 47.5, 19.0))

    sv_reset()
    sv_drift(150, box=10.0, step=3.0)
    for _ in range(210):                           # 3.5 min shifted 100 m
        sv_fix(100 + rnd.uniform(-10, 10), rnd.uniform(-10, 10))
    sv_drift(60, box=10.0, step=3.0)
    a = gl.log["still"]["anchor"]
    check("BAND: a 3.5 min shift (a multipath episode) keeps the anchor",
          sv_active() is True and gl._dist(a[0], a[1], 47.5, 19.0) < 15.0,
          "%.1f m" % gl._dist(a[0], a[1], 47.5, 19.0))

    sv_reset()
    sv_drift(150, box=10.0, step=3.0)
    for secs, (e, n) in ((125, (80, 0)), (60, (0, 80)), (125, (80, 0)),
                         (60, (0, 80)), (125, (80, 0))):
        for _ in range(secs):                       # recurring, not steady
            sv_fix(e + rnd.uniform(-5, 5), n + rnd.uniform(-5, 5))
    a = gl.log["still"]["anchor"]
    check("BAND: recurring 80 m episodes (hits not consecutive) keep the anchor",
          sv_active() is True and gl._dist(a[0], a[1], 47.5, 19.0) < 15.0,
          "%.1f m" % gl._dist(a[0], a[1], 47.5, 19.0))

    # FLASH: anchor points written without a fix reach flash every FLUSH
    sv_reset()
    sv_drift(150, box=10.0, step=3.0)
    for _ in range(2 * 3600):
        hb_fix(0, 0, nofix=True)
    on_flash = 0
    for n in os.listdir(rv_dir):
        if n.endswith((".trk", ".trb")):
            on_flash += len(beats_of(l for l in open(os.path.join(rv_dir, n))
                                     if l.count(",") == 4))
    check("FLASH: 2 h without a fix -> the anchor points are on flash",
          on_flash >= 24 and len(gl.log["batch"]) <= 1,
          "flash=%d ram=%d" % (on_flash, len(gl.log["batch"])))

    # ONEFILE: a fix that comes back after a long gap keeps the stay's file
    sv_reset()
    sv_drift(150, box=10.0, step=3.0)
    stay_file = gl.log["file"]
    for _ in range(18):                             # 3 h, fix every 10 min
        for _ in range(9 * 60):
            hb_fix(0, 0, nofix=True)
        sv_drift(60, box=10.0, step=3.0)
    gl.flush()
    trk = sorted(os.path.join(rv_dir, n) for n in os.listdir(rv_dir)
                 if n.endswith((".trk", ".trb")))
    check("ONEFILE: 3 h offline stay with fix gaps stays in one file",
          sv_active() and gl.log["file"] == stay_file
          and [p for p in trk if p >= stay_file] == [stay_file],
          "files=%s" % [os.path.basename(p) for p in trk])

    # RETRY: a failing flush at home is retried every FLUSH, not every tick
    sv_reset(home=True)
    real_flush, calls = gl.flush, [0]

    def failing_flush(*a):
        calls[0] += 1
        gl.log["last_flush"] = gl._stamp()
    gl.flush = failing_flush
    try:
        for i in range(-180, 1):
            sv_fix(i * 8.3, 0, 30.0)
        sv_drift(150, box=10.0, step=3.0)
        c0 = calls[0]
        for _ in range(500):                        # 10 s of 20 ms loops
            _clock[0] += 20
            gl.log_tick()
        tries = calls[0] - c0
    finally:
        gl.flush = real_flush
    check("RETRY: a failing flush in a home stay is not retried every tick",
          sv_active() and gl.log["file"] is not None and tries <= 1,
          "flushes in 10 s=%d" % tries)
    for _ in range(gl.FLUSH // 1000 + 2):
        hb_fix(0, 0, nofix=True)
    check("RETRY: ... and once flash works the home track closes",
          gl.log["file"] is None and gl.log["batch"] == [])

    # FROZEN: a jump frozen out past STILL_EXIT gains nothing, however long
    sv_reset()
    sv_drift(150, box=15.0, step=5.0)
    n0 = len(sv_lines())
    for _ in range(30):
        sv_fix(200.0 + rnd.uniform(-0.5, 0.5), 0)
    sv_drift(5, box=15.0, step=5.0)
    check("FROZEN: a 30 s frozen jump to 200 m is not a departure",
          sv_active() is True and len(sv_lines()) == n0,
          "active=%s new=%d" % (sv_active(), len(sv_lines()) - n0))

    # HOLD: the drift that proves a stay is held in RAM, so a boot (or a new
    # fix) at home uploads nothing of it; a real arrival is still kept
    for home in (True, False):
        sv_reset(home=home)
        for _ in range(30 * 60):
            e, n = rnd.gauss(0, 25), rnd.gauss(0, 25)
            if rnd.random() < 0.05:                 # multipath jumps
                ang = rnd.uniform(0, 2 * math.pi)
                e, n = e + 110 * math.cos(ang), n + 110 * math.sin(ang)
            sv_fix(e, n)
        gl.flush()
        drift = [l for l in sv_lines() if l.split(",")[2] != ""]
        check("HOLD: 30 min of drift from boot leaves no drift point (home=%s)"
              % home, sv_active() is True and drift == [],
              "drift lines=%d" % len(drift))
    sv_reset(home=True)
    for i in range(-300, 1):                        # 30 km/h, stop at 0
        sv_fix(i * 8.3, 0, 30.0)
    sv_drift(200, box=10.0, step=3.0)
    gl.flush()
    way_in = [sv_m(l) for l in sv_lines()]
    check("HOLD: the way in is kept up to the stay",
          sv_active() is True and len(way_in) >= 240
          and min(way_in) < gl.STILL_NEAR + 15,
          "points=%d closest=%.0f m" % (len(way_in), min(way_in or [0])))
    # a window that ends the drive and starts the stop, and does not pair
    # with the next one, is no longer held: at most its tail reaches flash
    at_stop = [m for m in way_in if m < 15]
    check("HOLD: ... and at most one window of the drift at the stop",
          len(at_stop) <= gl.STILL_WINDOW // 1000,
          "drift lines at the stop=%d" % len(at_stop))
    # a fix that stays but is never usable (indoors, HDOP 9) closes no
    # window and is no fix loss: the lines held at the door stayed in RAM
    # for hours, and a reboot dropped them (88 lines). HOLD_RELEASE after
    # the last usable fix they go to flash, as after a fix loss.
    sv_reset()
    for i in range(180):
        sv_fix(i * 1.4, 0, 5.0)                     # a 3 min walk
    for i in range(30):
        sv_fix(252 + i % 3, 0, 0.0)                 # 30 s at the door
    held0 = len(gl.log["batch"])
    for _ in range((gl.HOLD_RELEASE + 2 * gl.FLUSH) // 1000):
        hb_fix(252, 0, hdop=9.0, speed=0.0)         # inside: not usable
    check("HOLD: a fix that stays unusable lets the held lines go after "
          "HOLD_RELEASE", held0 > gl.FLUSH // 1000 and not sv_active()
          and gl.log["batch"] == [] and len(sv_lines()) >= 200,
          "held=%d ram=%d lines=%d" % (held0, len(gl.log["batch"]),
                                       len(sv_lines())))

    # HOLD-FAR: a calm minute, then driving on: once the open window is
    # STILL_EXIT from the calm one, that one can pair with nothing, and a
    # flush writes it with the drive (held to the open window's end before)
    hrnd, hr_sec0 = random.Random(1118), rv_sec[0]
    sv_reset()
    for i in range(65):
        sv_fix(hrnd.uniform(-1, 1), hrnd.uniform(-1, 1), 1.0)
    for i in range(1, 36):
        sv_fix(i * 10.0, 0, 36.0)
    gl.flush(gl._still_hold())
    hf = (len(sv_lines()), len(gl.log["batch"]))
    check("HOLD-FAR: a calm minute and a drive on STILL_EXIT from it: a "
          "flush writes the minute and the drive",
          not sv_active() and hf[0] > 60 and hf[1] == 0, repr(hf))
    # HOLD-GAP: drift, a fix gap, the first fix back 60 m off (the window
    # starts over and holds on from where the first began), drift at the
    # place again: the stay drops the drift from before the gap too
    sv_reset()
    for i in range(200):
        sv_fix(-600.0 + i * 10.0, 0, 36.0)        # until a window closes
        if i > 50 and gl.log["still"]["win_at"] is None:
            break
    hg_first = set()
    for i in range(40):
        sv_fix(hrnd.uniform(-3, 3), hrnd.uniform(-3, 3), 1.0)
        hg_first.add(gl.log["batch"][-1])
    for _ in range(gl.STILL_GAP // 1000 + 5):
        hb_fix(0, 0, nofix=True)
    sv_fix(60.0, 0, 1.0)
    for i in range(200):
        sv_fix(hrnd.uniform(-3, 3), hrnd.uniform(-3, 3), 1.0)
    gl.flush()
    hg_left = [l for l in sv_lines() if l in hg_first]
    # (the way in may keep the first few: the arrival)
    check("HOLD-GAP: a stay proven across a fix gap (back 60 m off first) "
          "drops the drift from before the gap too",
          sv_active() and len(hg_first) > 20 and len(hg_left) <= 3,
          repr((sv_active(), len(hg_first), len(hg_left))))
    rv_sec[0] = hr_sec0

    # MIDNIGHT: a GGA past midnight whose RMC was lost is not dated a day back
    gl._rcv.reset()
    settled()
    epoch("235959.00", date="181026")
    epoch("235959.20", date="181026")
    gl._rcv.handle(nmea("GPGGA,000000.00,4730.000,N,01900.000,E,1,08,1.0,100.0,"
                   "M,40.0,M,,"))                   # its RMC was lost
    check("MIDNIGHT: setup - fix at 23:59:59",
          bool(gl.has_fix(_clock[0])) and gl.st["date"] == "2026-10-18"
          and gl.st["time"] == "23:59:59")
    _clock[0] += 1000
    epoch("000001.00", date="191026")
    check("MIDNIGHT: the second past midnight without an RMC is no fix",
          not gl.has_fix(_clock[0]) and gl._fix_s() is None
          and gl.st["time"] == "00:00:00")
    _clock[0] += 1000
    epoch("000002.00", date="191026")
    s = gl._sample_line(_clock[0], None, None)
    check("MIDNIGHT: the next second brings the new date back",
          bool(gl.has_fix(_clock[0])) and s is not None
          and s[0] == "2026-10-19T00:00:01Z", repr(s))
    gl._rcv.reset()
    epoch("235959.00", date="181026")
    epoch("000000.00", date="191026")               # RMC first: new date
    check("MIDNIGHT: the last second of a day keeps its own date",
          gl.st["time"] == "23:59:59" and gl.st["date"] == "2026-10-18")

    # SPARSE: indoors only a few usable fixes a minute; a window waits for
    # STILL_MIN_FIXES (up to STILL_WINDOW_MAX), so the stay is still proven
    def sparse(minutes, per_min, east_of=lambda s: 0.0):
        for m in range(minutes):
            on = set(rnd.sample(range(60), per_min))
            for k in range(60):
                if k in on:
                    sv_fix(east_of(m * 60 + k) + rnd.gauss(0, 20),
                           rnd.gauss(0, 20))
                else:
                    hb_fix(0, 0, nofix=True)
    sv_reset(home=True)
    sparse(60, 3)
    gl.flush()
    check("SPARSE: 3 usable fixes a minute at home -> a stay, no drift track",
          sv_active() and len(sv_lines()) <= 5,
          "active=%s lines=%d" % (sv_active(), len(sv_lines())))
    leaks = []
    for seed in range(5):                            # home WiFi connected
        sv_reset(home=True)
        rnd.seed(seed)
        sparse(14, 3)
        on_flash = 0
        for n in os.listdir(rv_dir):
            if n.endswith((".trk", ".trb")):
                on_flash += len([l for l in open(os.path.join(rv_dir, n))
                                 if l.count(",") == 4])
        leaks.append((sv_active(), on_flash))
    rnd.seed(1016)
    check("SPARSE: no drift reaches flash while the stay is proven (WiFi on)",
          all(a2 and f == 0 for a2, f in leaks), "runs=%s" % leaks)
    # CLOSE: closing a track for upload keeps the held drift out of it
    sv_reset()
    gl.start_file("20261018_080000")
    gl.log["batch"][:] = ["47.500000,19.000000,100.0,1.0,20261018T0800%02dZ\n"
                          % k for k in (0, 5)]
    gl.flush()
    old = gl.log["file"]
    gl.log["still"].update(win_at=gl._stamp(), win_tc="20261018T080010Z")
    gl.log["batch"][:] = ["47.500100,19.000000,100.0,1.0,20261018T0800%02dZ\n"
                          % k for k in (10, 15)]
    closed = gl._close_file()
    with open(old) as fh:
        old_pts = [l for l in fh if l.count(",") == 4]
    check("CLOSE: the closed track has only lines before the hold",
          closed and len(old_pts) == 2 and old in gl.pending())
    check("CLOSE: the held lines move on to a file named after the first",
          gl.log["file"].endswith("20261018_080010.trb")
          and len(gl.log["batch"]) == 2 and not gl.log["created"])
    # GARAGE: a window at A, no fix for 2 min, then a stay 120 m away at B:
    # the stay is anchored at B, not between the two
    sv_reset()
    for _ in range(40):
        sv_fix(rnd.uniform(-5, 5), rnd.uniform(-5, 5))
    for _ in range(120):
        hb_fix(0, 0, nofix=True)
    for _ in range(200):
        sv_fix(120 + rnd.uniform(-5, 5), rnd.uniform(-5, 5))
    a = gl.log["still"]["anchor"]
    off = gl._dist(a[0], a[1], 47.5, 19.0 + 120 * M_LON) if a else None
    check("GARAGE: a stay after a gap 120 m away is anchored there",
          sv_active() and off is not None and off < 15.0, "off=%s" % off)

    # SEG: a short fix loss puts the segment break before the first line
    # after it, not before lines recorded earlier and not yet flushed
    sv_reset()
    for i in range(10):
        sv_fix(i * 6.0, 0, 22.0)                    # driving, in RAM
    for _ in range(20):
        hb_fix(0, 0, nofix=True)                    # 20 s without a fix
    for i in range(10, 20):
        sv_fix(i * 6.0, 0, 22.0)
    gl.flush()
    with open(gl.log["file"]) as fh:
        body = [l for l in fh if not l.startswith("#")]
    mark = body.index("-\n") if "-\n" in body else None
    check("SEG: the break lands between the lines before and after the loss",
          mark is not None and 8 <= mark <= 10 and body.count("-\n") == 1,
          "mark=%s lines=%d" % (mark, len(body)))

    # SEG2: two short losses while the lines are held (a walk) are two
    # breaks; the second one used to merge into the first, still unwritten
    sv_reset()
    x = 0.0
    for part in (30, 10, 10):
        if x:
            for _ in range(40):
                hb_fix(0, 0, nofix=True, speed=5.0)  # 40 s without a fix
                x += 1.4
        for _ in range(part):
            sv_fix(x, 0, 5.0)
            x += 1.4
    held = len(gl.log["batch"])
    gl.flush()
    with open(gl.log["file"]) as fh:
        body = [l for l in fh if not l.startswith("#")]
    marks = [i for i, l in enumerate(body) if l == "-\n"]
    check("SEG2: two short losses within held lines give two breaks",
          held >= 40 and marks == [30, 41], "held=%d marks=%s" % (held, marks))
    # SEGCAP: breaks queued while writes fail (or lines are held) with a
    # flapping fix: a cap of 16 dropped the oldest, 18 losses wrote 16
    # breaks. Breaks whose lines the MAX_BATCH cap dropped go before the
    # oldest line left, one for all, so the queue stays within the batch.
    def seg_run(losses):
        sv_reset()
        gl.start_file("20261029_060000")
        top = 0

        def rec(k):
            gl._record(("x", "47.500000,%.6f,,,20261029T%02d%02d%02dZ\n"
                        % (19.0 + k * 1e-4, 6 + k // 3600, k // 60 % 60,
                           k % 60)), (47.5, 19.0))
        rec(0)
        for k in range(1, losses + 1):
            gl._seg_break()
            rec(k)
            top = max(top, len(gl.log["seg_tc"]))
        gl.flush()
        with open(gl.log["file"]) as fh:
            body = [l for l in fh if not l.startswith("#")]
        return body, top

    body, top = seg_run(18)
    marks = [i for i, l in enumerate(body) if l == "-\n"]
    check("SEGCAP: 18 losses before a write give 18 breaks",
          len(marks) == 18 and all(body[m + 1] != "-\n" for m in marks)
          and marks[0] == 1, "marks=%s" % marks)
    body, top = seg_run(gl.MAX_BATCH + 60)
    marks = [i for i, l in enumerate(body) if l == "-\n"]
    check("SEGCAP: breaks of lines the batch cap dropped merge into one",
          len(body) - len(marks) == gl.MAX_BATCH
          and len(marks) == gl.MAX_BATCH - 1 and body[0] != "-\n"
          and top <= gl.MAX_BATCH + 1, "lines=%d marks=%d top=%d" % (
              len(body) - len(marks), len(marks), top))
    # DROP: lines the batch cap drops are counted (log["drop"], with the
    # full flash's): they went silently while writes failed
    check("DROP: the 61 lines the MAX_BATCH cap dropped are counted",
          gl.log.get("drop") == 61, "drop=%r" % gl.log.get("drop"))

    # FIXGAP: a fix back after a long gap closes the track; what a stay
    # still being proven holds moves on, nothing of it is written
    sv_reset()
    gl._wf.wifi.update(state="offline")
    for i in range(20):
        sv_fix(i * 6.0, 0, 22.0)                    # a drive
    gl.flush()
    trip = gl.log["file"]
    for _ in range(40):
        sv_fix(120 + rnd.uniform(-5, 5), rnd.uniform(-5, 5))   # held
    for _ in range(gl.NEW_FILE_GAP + 10):
        hb_fix(0, 0, nofix=True)
    held_before = len(gl.log["batch"])
    _clock[0] += gl.FLUSH
    sv_fix(120, 0)
    with open(trip) as fh:
        trip_pts = [l for l in fh if l.count(",") == 4]
    check("FIXGAP: the trip closes with only its own lines",
          trip in gl.pending() and len(trip_pts) == 20
          and gl.log["file"] != trip, "pts=%d file=%s" % (len(trip_pts),
                                                         gl.log["file"]))
    check("FIXGAP: the held drift moved on in RAM, not to flash",
          held_before > 0 and len(gl.log["batch"]) >= held_before)
    # (at a flush tick the new trip went on the moved lines without a break)
    first_new = gl.log["batch"][-1]
    gl.flush()
    with open(gl.log["file"]) as fh:
        body = [l for l in fh if not l.startswith("#")]
    check("FIXGAP: the new trip goes after a break, not on the moved lines",
          body.count("-\n") == 1 and body[-1] == first_new
          and body[-2] == "-\n", repr(body[-3:]))
    # FIXGAP: the gap is judged once. The fix back after NEW_FILE_GAP ran
    # _still_gap before the old track closed, and again from _sample with
    # last_at unchanged: the first verdict (from the open window, 95 m off)
    # held the previous window over to the new file, the second (from that
    # window, 185 m off) released it there. The old place's drift belongs
    # to the old track.
    sv_reset()
    gl._wf.wifi.update(state="offline")
    crnd = random.Random(5)
    for i in range(30):
        sv_fix(-300 + i * 10.0, 0, 20.0)            # arriving
    for _ in range(92):                             # two windows here
        sv_fix(crnd.uniform(-5, 5), crnd.uniform(-5, 5), 1.0)
    w3 = gl.log["still"]["win_at"]
    for _ in range(30):                             # the third 90 m off
        sv_fix(90 + crnd.uniform(-5, 5), crnd.uniform(-5, 5), 1.0)
    trip = gl.log["file"]
    before = [l for l in gl.log["batch"] if sv_m(l) < 30]
    for _ in range(gl.NEW_FILE_GAP + 10):
        hb_fix(0, 0, nofix=True, speed=0.0)
    for _ in range(70):
        sv_fix(185 + crnd.uniform(-1, 1), 0, 1.0)
    gl.flush()
    with open(trip) as fh:
        trip_body = fh.read()
    later = [l for n in sorted(os.listdir(rv_dir))
             if n.endswith((".trk", ".trb")) and os.path.join(rv_dir, n) != trip
             for l in open(os.path.join(rv_dir, n)) if sv_m_ok(l)
             and sv_m(l) < 30]
    check("FIXGAP: the old place's drift before the gap stays in its track",
          w3 is None and not sv_active() and before
          and all(l in trip_body for l in before) and not later,
          "held=%d in trip=%d in later files=%d" % (
              len(before), sum(l in trip_body for l in before), len(later)))
    # ... and with seconds queued as the fix comes back (the loop blocked),
    # the oldest 400 m off (a cold start), the latest at the place: judged
    # again from the oldest (_sample, last_at unchanged), the gap released
    # the drift held for the stay to the next flush
    fq_rs, fq_sec0 = rnd.getstate(), rv_sec[0]
    qrnd = random.Random(1117)

    def fq_pub(east, north, tick=True):
        _clock[0] += gl.SAMPLE
        sec = rv_sec[0]
        rv_sec[0] += 1
        gl.st.update(valid=True, date="2026-10-18",
                     time="%02d:%02d:%02d" % (8 + sec // 3600,
                                              (sec // 60) % 60, sec % 60),
                     lat=47.5 + north * M_LAT, lon=19.0 + east * M_LON,
                     alt=100.0, hdop=1.0, hdop_at=_clock[0], status="A",
                     quality=1, fixtype=3, speed=1.0, std=None, std_at=None,
                     epochs=5)
        gl._rcv._published(_clock[0])
        if tick:
            gl.log_tick()
    sv_reset()
    gl._wf.wifi.update(state="offline")
    for i in range(200):
        fq_pub(-600.0 + i * 10.0, 0)              # until a window closes
        if i > 50 and gl.log["still"]["win_at"] is None:
            break
    fq_held = set()
    for i in range(80):
        fq_pub(qrnd.uniform(-3, 3), qrnd.uniform(-3, 3))
        fq_held.add(gl.log["batch"][-1])
    for _ in range(gl.NEW_FILE_GAP + 10):
        hb_fix(0, 0, nofix=True)
    for e in (400.0, 200.0, 0.0):
        fq_pub(e, 0, tick=False)
    gl.log_tick()
    for i in range(150):
        fq_pub(qrnd.uniform(-3, 3), qrnd.uniform(-3, 3))
    gl.flush()
    fq_out = [l for n in sorted(os.listdir(rv_dir))
              if n.endswith((".trk", ".trb"))
              for l in open(os.path.join(rv_dir, n)) if l in fq_held]
    check("FIXGAP: ... with seconds queued, the oldest 400 m off: the drift "
          "held for the stay is not written",
          sv_active() and bool(fq_held) and fq_out == [],
          repr((sv_active(), len(fq_held), len(fq_out))))
    sv_reset()                           # (sv_fix: no queued seconds)
    rnd.setstate(fq_rs)
    rv_sec[0] = fq_sec0
    # a fix back elsewhere right after a flush: the drive held by its open
    # window kept the batch non-empty, so the new trip went into the old
    # file after a "-"; a loss over NEW_FILE_GAP is a new file
    sv_reset()
    gl._wf.wifi.update(state="offline")
    for i in range(20):
        sv_fix(i * 6.0, 0, 22.0)
    trip = gl.log["file"]
    for _ in range(gl.NEW_FILE_GAP + 10):
        hb_fix(0, 0, nofix=True)
    gl.log["last_flush"] = gl._stamp()              # a flush just happened
    sv_fix(500, 0, 22.0)
    trip_pts = []
    if os.path.exists(trip):
        with open(trip) as fh:
            trip_pts = [l for l in fh if l.count(",") == 4]
    check("FIXGAP: a loss over NEW_FILE_GAP starts a new file, flush or not",
          trip in gl.pending() and len(trip_pts) == 20
          and gl.log["file"] not in (None, trip) and not gl.log["new_seg"]
          and gl.log["prev"] is not None,
          "file=%s pts=%d new_seg=%s" % (gl.log["file"], len(trip_pts),
                                         gl.log["new_seg"]))
    # WFAIL: a write failure belongs to the batch and file it hit: a track
    # closed with nothing left to write (the batch dropped by a stay or a
    # full flash) or a new track starts clean, so a fix back after
    # NEW_FILE_GAP within FLUSH still closes the next one
    sv_reset()
    gl.start_file("20261018_090000")
    gl.log["wfail"] = True
    closed = gl._close_file()
    w_close = gl.log["wfail"]
    gl.log["wfail"] = True
    gl.start_file("20261018_090100")
    check("WFAIL: a closed or a new track clears the old write failure",
          closed and w_close is False and gl.log["wfail"] is False,
          "close=%s new=%s" % (w_close, gl.log["wfail"]))

    sv_reset()
    sparse(20, 3, east_of=lambda s: s * 1.4)
    check("SPARSE: a walk with 3 fixes a minute is never a stay",
          not sv_active() and len(sv_lines()) >= 40,
          "active=%s lines=%d" % (sv_active(), len(sv_lines())))

    # SLEEP: the radio is on only until everything is uploaded, then off for
    # WIFI_SLEEP; a round that finds nothing also sleeps; a new stay wakes it
    def wl():
        return gl._wf.wifi["wlan"]

    def both(seconds, east=0.0, box=10.0, speed=NOISE):
        for _ in range(seconds):
            sv_fix(east + rnd.uniform(-box, box), rnd.uniform(-box, box), speed)
            gl._wf.wifi_tick()

    def beats_now():
        return len([l for l in sv_lines() if l.split(",")[2] == ""])

    sv_reset()
    w, calls, out = rv_start_wifi(rv_env, [("home", -40)], ["home"])
    make_trk(os.path.join(rv_dir, "20261018_070000.trk"), 3)
    gl.up["left"] = 3
    _clock[0] += gl.WIFI_IDLE
    gl._wf.wifi_tick()
    check("SLEEP: a track waiting for upload keeps the WiFi on",
          gl._wf.wifi["state"] == "connected" and wl().active())
    _posts[:] = []
    _post_code[0] = 201
    pump()
    _clock[0] += gl.WIFI_IDLE
    gl._wf.wifi_tick()
    check("SLEEP: once everything is uploaded the radio goes off",
          len(_posts) == 1 and gl._wf.wifi["state"] == "sleep"
          and not wl().active() and gl._wf.wifi["state"] != "connected",
          "posts=%d state=%s" % (len(_posts), gl._wf.wifi["state"]))
    n_conn = len(WLAN.connects)
    _clock[0] += gl.WIFI_SLEEP - 1000
    gl._wf.wifi_tick()
    check("SLEEP: nothing is tried for WIFI_SLEEP",
          gl._wf.wifi["state"] == "sleep" and len(WLAN.connects) == n_conn)
    for _ in range(30):
        _clock[0] += gl.WIFI_IDLE
        gl._wf.wifi_tick()
    check("SLEEP: after the hour, with nothing to upload, it sleeps on",
          gl._wf.wifi["state"] == "sleep" and not wl().active()
          and len(WLAN.connects) == n_conn)
    make_trk(os.path.join(rv_dir, "20261018_080000.trk"), 3)
    _clock[0] += gl.WIFI_IDLE
    gl._wf.wifi_tick()
    drain_wifi()
    check("SLEEP: ... and searches once a track waits for upload",
          gl._wf.wifi["state"] == "connected" and wl().active()
          and len(WLAN.connects) > n_conn)
    os.remove(os.path.join(rv_dir, "20261018_080000.trk"))

    # WEB: at home the status page keeps the radio on; away it sleeps as
    # before, but an hourly round finds home again without points
    gl.WEB = True
    try:
        sv_reset()
        w, calls, out = rv_start_wifi(rv_env, [("home", -40)], ["home"])
        for _ in range(5):
            _clock[0] += gl.WIFI_IDLE
            gl._wf.wifi_tick()
        web_home = gl._wf.wifi["state"] == "connected" and wl().active()
        sv_reset()
        w, calls, out = rv_start_wifi(rv_env, [("phone", -40)], ["phone"])
        away_conn = (gl._wf.wifi["state"] == "connected"
                     and gl._wf.wifi["ssid"] == "phone" and not gl._wf.wifi["home"])
        _clock[0] += gl.WIFI_IDLE
        gl._wf.wifi_tick()
        web_away = gl._wf.wifi["state"] if away_conn else "not connected"
        n_conn = len(WLAN.connects)
        _clock[0] += gl.WIFI_SLEEP + gl.WIFI_IDLE
        gl._wf.wifi_tick()
        drain_wifi()
        web_hourly = len(WLAN.connects) > n_conn
        # WEB_AWAY=1: the page keeps the radio on on the other networks too
        gl.WEB_AWAY = True
        sv_reset()
        w, calls, out = rv_start_wifi(rv_env, [("phone", -40)], ["phone"])
        aw_conn = (gl._wf.wifi["state"] == "connected"
                   and gl._wf.wifi["ssid"] == "phone" and not gl._wf.wifi["home"])
        for _ in range(5):
            _clock[0] += gl.WIFI_IDLE
            gl._wf.wifi_tick()
        web_away_on = (gl._wf.wifi["state"] if aw_conn else "not connected",
                       wl().active())
        gl.WEB, gl.WEB_AWAY = False, True
        sv_reset()
        w, calls, out = rv_start_wifi(rv_env, [("phone", -40)], ["phone"])
        _clock[0] += gl.WIFI_IDLE
        gl._wf.wifi_tick()
        away_no_web = gl._wf.wifi["state"]
    finally:
        gl.WEB = False
        gl.WEB_AWAY = False
    check("WEB: at home, everything uploaded, the radio stays connected",
          web_home, "state=%s" % gl._wf.wifi["state"])
    check("WEB: on a non-home network it still sleeps once uploaded",
          web_away == "sleep", web_away)
    check("WEB: after WIFI_SLEEP a round runs even with nothing to upload",
          web_hourly)
    check("WEB_AWAY: on a non-home network the radio stays connected",
          web_away_on == ("connected", True), repr(web_away_on))
    check("WEB_AWAY: without WEB the radio still sleeps away",
          away_no_web == "sleep", away_no_web)

    # WEB server: GET / and /status.json answered from the main loop
    inf_wbits = gl.WEB_GZ_WBITS

    class FakeConn:
        def __init__(self, req, fail=False):
            self.req, self.fail, self.sent, self.closed = req, fail, b"", False
            self.timeout = None

        def settimeout(self, t):
            self.timeout = t

        def recv(self, n):
            if self.fail:
                raise OSError(104)
            return self.req[:n]

        def sendall(self, b):
            self.sent += b

        def close(self):
            self.closed = True

    class SendLog(FakeConn):
        """A FakeConn that keeps the size of each send."""
        def __init__(self, req):
            FakeConn.__init__(self, req)
            self.lens = []

        def sendall(self, b):
            self.lens.append(len(b))
            self.sent += bytes(b)

    class FakeListen:
        def __init__(self):
            self.waiting, self.closed, self.bound = [], False, None
            self.opts, self.blocking, self.backlog = [], True, None

        def setsockopt(self, *a):
            self.opts.append(a)

        def bind(self, addr):
            self.bound = addr

        def listen(self, n):
            self.backlog = n

        def setblocking(self, b):
            self.blocking = b

        def accept(self):
            if not self.waiting:
                raise OSError(11)
            return self.waiting.pop(0), ("192.168.1.209", 50000)

        def close(self):
            self.closed = True

    class FakeSocketMod:
        AF_INET, SOCK_STREAM, SOL_SOCKET, SO_REUSEADDR = 2, 1, 1, 4
        made = []

        @classmethod
        def socket(cls, *a):
            cls.made.append(FakeListen())
            return cls.made[-1]

        @staticmethod
        def getaddrinfo(host, port):
            return [(2, 1, 0, "", (host, port))]

    real_socket = gl.socket
    gl.socket = FakeSocketMod
    gl.WEB = True
    saved_page = gl.WEB_PAGE
    gl.WEB_PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "..", "web.html")
    with open(gl.WEB_PAGE, "rb") as f:
        page_file = f.read()
    try:
        gl._web_close()
        gl._wf.wifi.update(state="connected", ip="192.168.1.60", ssid="<b>home",
                       rssi=-50, home=True)
        gl.log["points"] = 42
        gl.up["left"] = 7
        gl.up["sent"] = 35
        gl._diag_write("boot cause 1 mhz 80 mem 1")
        gl._diag_write("up 60 utc - nmea 300/0 <x>")
        gl.web_tick()
        lst = FakeSocketMod.made[-1]
        opened = (lst.bound == ("0.0.0.0", 80) and lst.blocking is False
                  and gl._web_sock is lst)
        reqs = [FakeConn(b"GET / HTTP/1.1\r\nHost: 192.168.1.60\r\n\r\n"),
                FakeConn(b"GET /status.json HTTP/1.1\r\n\r\n"),
                FakeConn(b"GET /nope HTTP/1.1\r\n\r\n"),
                FakeConn(b"", fail=True),
                FakeConn(b"GET /status.json?diag HTTP/1.1\r\n\r\n")]
        gl.WEB_PAGE = gl.WEB_PAGE + ".missing"
        nopage = FakeConn(b"GET / HTTP/1.1\r\n\r\n")
        lst.waiting.append(nopage)
        gl.web_tick()
        gl.WEB_PAGE = gl.WEB_PAGE[:-len(".missing")]
        for c in reqs:
            lst.waiting.append(c)
            gl.web_tick()
        gl.web_tick()                        # nobody waiting: no error
        # WEB-GZIP: web.html.gz (deploy.sh) to a client accepting gzip
        import gzip
        gz_td = tempfile.mkdtemp(prefix="webgz-")
        gz_file = gzip.compress(page_file)
        with open(os.path.join(gz_td, "web.html.gz"), "wb") as f:
            f.write(gz_file)
        saved_gz = gl.WEB_PAGE_GZ
        gl.WEB_PAGE_GZ = os.path.join(gz_td, "web.html.gz")
        gz_reqs = [
            FakeConn(b"GET / HTTP/1.1\r\nHost: 192.168.1.60\r\n"
                     b"Accept-Encoding: gzip, deflate, br\r\n\r\n"),
            FakeConn(b"GET /?x HTTP/1.1\r\naccept-encoding: GZIP\r\n\r\n"),
            FakeConn(b"GET / HTTP/1.1\r\nAccept-Encoding: identity\r\n"
                     b"X-Note: gzip\r\n\r\n"),
            FakeConn(b"GET / HTTP/1.1\r\n\r\n")]
        for c in gz_reqs:
            lst.waiting.append(c)
            gl.web_tick()
        gl.WEB_PAGE_GZ = os.path.join(gz_td, "missing.gz")
        gz_none = FakeConn(b"GET / HTTP/1.1\r\nAccept-Encoding: gzip\r\n\r\n")
        lst.waiting.append(gz_none)
        gl.web_tick()
        # WEB-INFLATE: the board keeps only web.html.gz (deploy.sh and the
        # OTA put no plain copy up): a client without gzip (curl, a test)
        # gets it inflated with the small window it was made with, a piece
        # per send; no deflate module is a 406, no RAM for it a 503; a
        # board still holding the old plain page serves it as before
        small_gz = _gz_small(page_file, inf_wbits)
        with open(os.path.join(gz_td, "small.gz"), "wb") as f:
            f.write(small_gz)
        gl.WEB_PAGE_GZ = os.path.join(gz_td, "small.gz")
        gl.WEB_PAGE = gl.WEB_PAGE + ".missing"
        saved_deflate = sys.modules.get("deflate", "unset")
        inf_res = {}
        try:
            for case, mod in (("plain", _FakeDeflate), ("gzip", _FakeDeflate),
                              ("nodeflate", None), ("lowmem", _LowMemDeflate)):
                sys.modules["deflate"] = mod
                del _FakeDeflate.made[:]
                c = SendLog(b"GET / HTTP/1.1\r\nHost: 192.168.1.60\r\n"
                            + (b"Accept-Encoding: gzip\r\n"
                               if case == "gzip" else b"") + b"\r\n")
                lst.waiting.append(c)
                gl.web_tick()
                inf_res[case] = (c, list(_FakeDeflate.made))
        finally:
            if saved_deflate == "unset":
                sys.modules.pop("deflate", None)
            else:
                sys.modules["deflate"] = saved_deflate
            gl.WEB_PAGE = gl.WEB_PAGE[:-len(".missing")]
        old_plain = SendLog(b"GET / HTTP/1.1\r\n\r\n")   # both on the board:
        lst.waiting.append(old_plain)                    # the plain one as is
        gl.web_tick()
        if saved_gz is None:
            del gl.WEB_PAGE_GZ
        else:
            gl.WEB_PAGE_GZ = saved_gz
        shutil.rmtree(gz_td, ignore_errors=True)
        head, _, html = reqs[0].sent.partition(b"\r\n\r\n")
        jhead, _, jbody = reqs[1].sent.partition(b"\r\n\r\n")
        try:
            jd = json.loads(jbody)
        except ValueError:
            jd = {}
        try:
            jdd = json.loads(reqs[4].sent.partition(b"\r\n\r\n")[2])
        except ValueError:
            jdd = {}
        gl._wf.wifi["state"] = "sleep"
        gl.web_tick()
        closed_on_sleep = lst.closed and gl._web_sock is None
        gl.WEB = False
        gl._wf.wifi["state"] = "connected"
        n_made = len(FakeSocketMod.made)
        gl.web_tick()
        off_no_socket = len(FakeSocketMod.made) == n_made
        envs = []
        for v in ("0", "1", "maybe"):
            gl.WEB = True
            gl._web_env({"WEB": v})
            envs.append(gl.WEB)
        aways = []
        for start, v in ((False, "1"), (True, "0"), (True, "maybe"),
                         (False, None)):
            gl.WEB_AWAY = start
            gl._web_env(dict({"WEB_AWAY": v} if v is not None else {},
                             WEB_TOKEN="tok-12345"))
            aways.append(gl.WEB_AWAY)
        gl.WEB_TOKEN = None
    finally:
        gl._web_close()
        gl.socket = real_socket
        gl.WEB_PAGE = saved_page
        gl.WEB = False
        gl.WEB_AWAY = False
        gl._wf.wifi["state"] = "sleep"
    check("WEB: listens on port 80, non-blocking, while connected", opened)
    check("WEB: GET / sends web.html from flash with its Content-Length",
          head.startswith(b"HTTP/1.0 200 OK") and b"text/html" in head
          and (b"Content-Length: %d" % len(page_file)) in head
          and html == page_file and reqs[0].closed
          and reqs[0].timeout == gl.WEB_TIMEOUT, repr(reqs[0].sent[:300]))
    gz_got = [c.sent.partition(b"\r\n\r\n") for c in gz_reqs + [gz_none]]
    check("WEB-GZIP: Accept-Encoding gzip (any case) gets web.html.gz, "
          "Content-Encoding and its length",
          all(h.startswith(b"HTTP/1.0 200 OK") and b"text/html" in h
              and b"\r\nContent-Encoding: gzip\r\n" in h
              and (b"Content-Length: %d\r\n" % len(gz_file)) in h
              and b == gz_file for h, _, b in gz_got[:2]),
          repr([g[0][:200] for g in gz_got[:2]]))
    check("WEB-GZIP: no gzip in Accept-Encoding, or no .gz on the board -> "
          "the plain page",
          all(b"Content-Encoding" not in h and b == page_file
              and (b"Content-Length: %d\r\n" % len(page_file)) in h
              for h, _, b in gz_got[2:]),
          repr([g[0][:200] for g in gz_got[2:]]))
    ic, iw = inf_res["plain"]
    ih, _, ib = ic.sent.partition(b"\r\n\r\n")
    check("WEB-INFLATE: only web.html.gz on the board: a client without "
          "gzip gets the page inflated (no Content-Length, no "
          "Content-Encoding), WEB_CHUNK a send, window WEB_GZ_WBITS",
          ih.startswith(b"HTTP/1.0 200 OK") and b"text/html" in ih
          and b"Content-Length" not in ih and b"Content-Encoding" not in ih
          and ib == page_file and iw == [inf_wbits]
          and max(ic.lens) <= gl.WEB_CHUNK and len(ic.lens) > 10
          and ic.closed, repr((ih[:200], len(ib), iw, ic.lens[:5])))
    gc_, gw = inf_res["gzip"]
    gh2, _, gb2 = gc_.sent.partition(b"\r\n\r\n")
    check("WEB-INFLATE: a gzip client still gets web.html.gz as is, nothing "
          "inflated", b"\r\nContent-Encoding: gzip\r\n" in gh2
          and gb2 == small_gz and gw == [], repr((gh2[:200], gw)))
    nd = inf_res["nodeflate"][0].sent
    lm = inf_res["lowmem"][0].sent
    check("WEB-INFLATE: no deflate module -> 406 naming curl --compressed; "
          "no RAM for the window -> 503; neither sends a 200",
          nd.startswith(b"HTTP/1.0 406") and b"--compressed" in nd
          and lm.startswith(b"HTTP/1.0 503") and b"200 OK" not in nd + lm,
          repr((nd[:200], lm[:200])))
    oh, _, ob = old_plain.sent.partition(b"\r\n\r\n")
    check("WEB-INFLATE: a board that still has the plain web.html (before "
          "its next deploy or OTA) sends it as is to a client without gzip",
          ob == page_file and (b"Content-Length: %d\r\n" % len(page_file))
          in oh, repr(oh[:200]))
    check("WEB-GZ-WBITS: the page's window is 2**9..2**12 bytes (the RAM "
          "the inflate takes: ~15 KB of heap is free; gzip -9's 32 KB is "
          "not)", 9 <= gl.WEB_GZ_WBITS <= 12,
          gl.WEB_GZ_WBITS)
    check("WEB: no web.html on the board -> 404 naming deploy.sh and the JSON",
          nopage.sent.startswith(b"HTTP/1.0 404") and b"deploy.sh" in
          nopage.sent and b"/status.json" in nopage.sent,
          repr(nopage.sent[:200]))
    check("WEB: /status.json has the same values; the diag tail only on "
          "/status.json?diag (the page reads the whole log from /diag: "
          "every poll read the tail for nothing)",
          jhead.startswith(b"HTTP/1.0 200 OK") and jd.get("points") == 42
          and jd.get("left") == 7 and jd.get("sent") == 35
          and "fix" in jd and "sats" in jd and jd.get("refresh_s") == 15
          and jd.get("wifi") == "connected <b>home" and "diag" not in jd
          and jdd.get("points") == 42 and "satellites" in jdd
          and jdd.get("diag", [""])[-1].startswith("up 60"),
          repr((jd, jdd))[:400])
    check("WEB: unknown path 404, a failing client is closed, no raise",
          reqs[2].sent.startswith(b"HTTP/1.0 404") and reqs[3].closed
          and reqs[3].sent == b"")
    check("WEB: the server closes when the radio sleeps; WEB=0 opens none",
          closed_on_sleep and off_no_socket)
    check("WEB: .env WEB 0/1, anything else keeps the setting",
          envs == [False, True, True], repr(envs))
    check("WEB_AWAY: .env 1/0, invalid or missing keeps the setting",
          aways == [True, False, True, False], repr(aways))
    import inspect
    check("WEB: _loop serves the page; wifi_stop closes it",
          "web_tick" in inspect.getsource(gl._loop)
          and "_web_close()" in inspect.getsource(gl._wf.wifi_stop))

    # WEB-DEADLINE: one wall-clock limit per request (a client that sends
    # or reads a byte at a time held the loop ~50 s: 2 s per recv/send);
    # WEB-GET: only a GET is answered (an empty request got the 21 KB page);
    # WEB-HOST: DNS rebinding guard on the Host header
    class SlowConn(FakeConn):
        def __init__(self, req, slow_recv=False, slow_send=False):
            FakeConn.__init__(self, req)
            self.slow_recv, self.slow_send, self.timeouts = (
                slow_recv, slow_send, [])

        def settimeout(self, t):
            self.timeouts.append(t)

        def recv(self, n):
            if self.slow_recv:           # one byte a second
                _clock[0] += 1000
                n = 1
            b, self.req = self.req[:n], self.req[n:]
            return b

        def sendall(self, b):
            if self.slow_send:           # every send waits its whole timeout
                _clock[0] += int(self.timeouts[-1] * 1000)
            self.sent += bytes(b)

    gl.socket = FakeSocketMod
    gl.WEB = True
    gl.WEB_PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "..", "web.html")
    gl._wf.wifi.update(state="connected", ip="192.168.1.60", home=True)
    good = b"GET / HTTP/1.1\r\nHost: 192.168.1.60\r\n\r\n"

    def serve(c):
        lst = gl._web_sock or (gl.web_tick() or gl._web_sock)
        lst.waiting.append(c)
        t0 = _clock[0]
        gl.web_tick()
        return _clock[0] - t0

    try:
        gl._web_close()
        slow_in = SlowConn(good, slow_recv=True)
        t_in = serve(slow_in)
        slow_out = SlowConn(good, slow_send=True)
        t_out = serve(slow_out)
        empty, post = FakeConn(b""), FakeConn(b"POST / HTTP/1.1\r\n\r\n")
        serve(empty)
        serve(post)
        hosts = {}
        for h in (b"evil.example", b"192.168.1.60:80", b"192.168.1.60",
                  b"dawarich-gps-tracker.local", b"Dawarich-GPS-tracker",
                  b"DAWARICH-GPS-TRACKER.LOCAL.", b"192.168.1.60.evil.example",
                  b"evil.example:80", None):
            c = FakeConn(b"GET /status.json HTTP/1.1\r\n"
                         + (b"Host: " + h + b"\r\n" if h else b"")
                         + b"Accept: */*\r\n\r\n")
            serve(c)
            hosts[h] = c.sent.split(b"\r\n", 1)[0]
        low = FakeConn(b"GET / HTTP/1.1\r\nhost: evil.example\r\n\r\n")
        serve(low)
    finally:
        gl._web_close()
        gl.socket = real_socket
        gl.WEB_PAGE = saved_page
        gl.WEB = False
        gl._wf.wifi["state"] = "sleep"
    check("WEB-DEADLINE: a client sending a byte a second is dropped at "
          "WEB_DEADLINE, unanswered",
          t_in <= gl.WEB_DEADLINE * 1000 and slow_in.sent == b""
          and slow_in.closed, "%d ms %r" % (t_in, slow_in.sent[:60]))
    check("WEB-DEADLINE: a slow reader gets at most WEB_DEADLINE s of sends, "
          "timeouts cut to what is left",
          t_out <= gl.WEB_DEADLINE * 1000
          and 0 < len(slow_out.sent) < len(page_file)
          and max(slow_out.timeouts) <= gl.WEB_TIMEOUT
          and min(slow_out.timeouts) < gl.WEB_TIMEOUT and slow_out.closed,
          "%d ms %d B %r" % (t_out, len(slow_out.sent), slow_out.timeouts))
    check("WEB-GET: an empty or non-GET request is closed without a reply",
          empty.sent == b"" and empty.closed and post.sent == b""
          and post.closed, repr((empty.sent[:60], post.sent[:60])))
    ok200, no = b"HTTP/1.0 200 OK", b"HTTP/1.0 403 Forbidden"
    check("WEB-HOST: Host must be the board's IP, HOSTNAME[.local] or none",
          hosts[b"evil.example"] == no and hosts[b"evil.example:80"] == no
          and hosts[b"192.168.1.60.evil.example"] == no
          and low.sent.startswith(no) and b"192.168.1.60" in low.sent
          and all(hosts[h] == ok200 for h in (
              b"192.168.1.60:80", b"192.168.1.60", None,
              b"dawarich-gps-tracker.local", b"Dawarich-GPS-tracker",
              b"DAWARICH-GPS-TRACKER.LOCAL.")), repr(hosts))

    # SATS: the UC6580's satellite list: a GSV round, GSA's used ones, read out
    # of the stream; status.json lists it with names per system
    def sats_round():
        """A round's sentences, then the next round's first that closes it."""
        for s_ in ("GNGSA,A,3,12,05,,,,,,,,,,,1.2,0.8,0.9,1",
                   "GNGSA,A,3,11,,,,,,,,,,,,1.2,0.8,0.9,3",
                   "GNGSA,A,3,22,,,,,,,,,,,,1.2,0.8,0.9,4",
                   "GPGSV,1,1,03,05,71,200,44,12,54,010,38,25,08,300,,1",
                   "GAGSV,1,1,01,11,45,120,37,7",
                   "GBGSV,1,1,02,22,20,010,30,33,,,,1",
                   "GLGSV,1,1,01,03,05,300,,1",
                   "GPGSV,1,1,00,1"):
            _uart_rx.extend(nmea(s_) + b"\r\n")

    gl._rcv.reset()
    _uart_rx[:] = []
    gl.st["setup_ok"] = True
    sats_round()
    t0 = _clock[0]
    gl._rcv.read_uart()
    c = FakeConn(b"GET /status.json HTTP/1.1\r\n\r\n")
    gl._web_reply(c, c.req)
    waited = _clock[0] - t0
    jd = json.loads(c.sent.partition(b"\r\n\r\n")[2])
    names = [(v["name"], v["used"], v["elev"]) for v in jd["satellites"]]
    check("SATS: a GSV round lists the satellites per system, used from GSA, "
          "used first, by signal; 0x0A-free text read out of the stream",
          gl.st["err"] == 0 and names == [
              ("GPS 5", True, 71), ("GPS 12", True, 54), ("Galileo 11", True, 45),
              ("BeiDou 22", True, 20), ("GPS 25", False, 8),
              ("BeiDou 33", False, None), ("GLONASS 3", False, 5)]
          and jd["satellites_age_s"] == 0 and waited == 0,
          repr((gl.st["err"], names, waited)))
    check("SATS: status.json's row of a satellite",
          jd["satellites"][1] == {"name": "GPS 12", "system": "GPS", "svid": 12,
                                  "cno": 38, "elev": 54, "azim": 10, "used": True,
                                  "unhealthy": False, "l1": 38, "l5": 0},
          repr(jd["satellites"][1]))
    check("SATS: seen counts the satellites with a signal, used those in the fix",
          gl._rcv.sv_seen() == 4 and gl._rcv.sv_used() == 4,
          repr((gl._rcv.sv_seen(), gl._rcv.sv_used())))
    gl._rcv.handle(b"FWVer R6.0.0.0Build3700")
    check("SATS: a receiver restart forgets the list and the model",
          (gl.st["svs"], gl.st["gps_ver"]) == (None, None),
          repr((gl.st["svs"], gl.st["gps_ver"])))
    gl._rcv.reset()
    gl._rcv.handle(gsv_line)
    seen_gsv = gl._rcv.sv_seen()
    _uart_rx[:] = []
    gl._rcv.gps_setup()
    check("SATS: GSV's count until a list is made; a setup leaves it (GSV stays on)",
          seen_gsv == 12 and gl.st["view"] == {"GP": 12} and gl._rcv.sv_seen() == 12,
          "%d %r" % (seen_gsv, gl.st["view"]))
    gl._rcv.reset()
    _uart_rx[:] = []
    t0 = _clock[0]
    c3 = FakeConn(b"GET /status.json HTTP/1.1\r\n\r\n")
    gl._web_reply(c3, c3.req)
    jd3 = json.loads(c3.sent.partition(b"\r\n\r\n")[2])
    check("SATS: no list yet: empty, no age, and the page does not wait for one",
          jd3["satellites"] == [] and jd3["satellites_age_s"] is None
          and _clock[0] == t0, repr((jd3["satellites"], _clock[0] - t0)))

    # OFF: while uploads back off for WIFI_OFF_WAIT or more (server down,
    # 401) the radio goes off until the retry is due, then a round
    # reconnects and the upload goes on; a short backoff keeps it on
    sv_reset()
    w, calls, out = rv_start_wifi(rv_env, [("home", -40)], ["home"])
    off_trk = os.path.join(rv_dir, "20261018_100000.trk")
    make_trk(off_trk, 3)
    gl.up["left"] = 3
    _posts[:] = []
    _post_code[0] = 503
    pump()                                           # backoff 15 s: on
    _clock[0] += gl.WIFI_IDLE
    gl._wf.wifi_tick()
    check("OFF: a short upload backoff keeps the radio on",
          len(_posts) == 1 and gl.up["state"] == "err 503"
          and gl._wf.wifi["state"] == "connected" and wl().active(),
          "state=%s up=%s" % (gl._wf.wifi["state"], gl.up["state"]))
    for _ in range(3):                               # 30 s, 60 s, 120 s
        _clock[0] = gl.up["next_at"]
        gl.upload_tick()
    wait = gl.up["next_at"] - _clock[0]
    _clock[0] += gl.WIFI_IDLE
    gl._wf.wifi_tick()
    check("OFF: a backoff of WIFI_OFF_WAIT or more turns the radio off",
          wait >= gl.WIFI_OFF_WAIT and gl._wf.wifi["state"] == "sleep"
          and not wl().active()
          and gl._wf.wifi["wake_at"] == gl.up["next_at"],
          "wait=%s state=%s" % (wait, gl._wf.wifi["state"]))
    n_conn = len(WLAN.connects)
    _clock[0] = gl._wf.wifi["wake_at"] - 2 * gl.WIFI_IDLE
    gl._wf.wifi_tick()
    check("OFF: it stays off until the retry is due",
          gl._wf.wifi["state"] == "sleep" and len(WLAN.connects) == n_conn)
    _post_code[0] = 201
    _clock[0] = gl._wf.wifi["wake_at"] + 1
    gl._wf.wifi_tick()
    drain_wifi()
    gl.upload_tick()
    _clock[0] += gl.WIFI_IDLE
    gl._wf.wifi_tick()
    check("OFF: when the retry is due a round connects, uploads and sleeps",
          len(WLAN.connects) > n_conn and len(_posts) == 5
          and _posts[-1]["data"].count(b'"type":"Feature"') == 3
          and gl.up["state"] == "ok" and gl._wf.wifi["state"] == "sleep"
          and gl._wf.wifi["wake_at"] is None,
          "posts=%d up=%s state=%s" % (len(_posts), gl.up["state"],
                                        gl._wf.wifi["state"]))

    # CPU: 80 MHz in the loop, CPU_MHZ_UPLOAD around a POST, back after
    sv_reset()
    w, calls, out = rv_start_wifi(rv_env, [("home", -40)], ["home"])
    check("CPU: wifi_start sets CPU_MHZ (default 80 MHz)",
          _freqs[-1] == gl.CPU_MHZ * 1000000 and gl.CPU_MHZ == 80,
          "freqs=%s" % _freqs[-3:])
    make_trk(off_trk, 2)
    gl.up["left"] = 2
    _posts[:] = []
    n0 = len(_freqs)
    pump()
    check("CPU: a POST runs at CPU_MHZ_UPLOAD and the loop clock comes back",
          len(_posts) == 1 and _freqs[n0:] == [gl.CPU_MHZ_UPLOAD * 1000000,
                                               gl.CPU_MHZ * 1000000],
          "freqs=%s" % _freqs[n0:])
    saved_cpu = gl.CPU_MHZ, gl.CPU_MHZ_UPLOAD
    try:
        out = []
        real_print = gl.print if hasattr(gl, "print") else None
        gl.print = lambda *x, **k: out.append(" ".join(str(y) for y in x))
        gl._rcv.print = gl.print           # (the receiver's lines too)
        try:
            gl._freq_bad[:] = []
            gl._set_freq(100)
            gl._set_freq(100)
            once = sum(1 for o in out if o.startswith("cpu freq 100")) == 1
            s3 = [gl._mhz_env({"CPU_MHZ": v}, "CPU_MHZ", 80)
                  for v in ("40", "240", "160", "80", "0", "100")]
        finally:
            if real_print is None:
                del gl.print
            else:
                gl.print = real_print
            gl._rcv.__dict__.pop("print", None)
        check("CPU: an unsupported clock is reported once, not per POST",
              once, repr(out))
        check("CPU: 20/40/80/160/240 (or 0) are accepted from .env",
              s3 == [40, 240, 160, 80, 0, 80], repr(s3))
        a = gl._mhz_env({"CPU_MHZ": "160  # fast"}, "CPU_MHZ", 80)
        b = gl._mhz_env({"CPU_MHZ": "0"}, "CPU_MHZ", 80)
        c = gl._mhz_env({"CPU_MHZ": "100"}, "CPU_MHZ", 80)
        d = gl._mhz_env({}, "CPU_MHZ", 80)
        n0 = len(_freqs)
        gl._set_freq(0)
        gl._set_freq(100)                            # unsupported: left alone
        gl._set_freq(_freqs[-1] // 1000000)          # already there: no call
        same = len(_freqs) == n0
    finally:
        gl.CPU_MHZ, gl.CPU_MHZ_UPLOAD = saved_cpu
    check("CPU: .env CPU_MHZ 160 / 0 taken, 100 and missing keep the default",
          (a, b, c, d) == (160, 0, 80, 80) and same,
          "%s %s %s %s same=%s" % (a, b, c, d, same))
    # WR-d: one failed clock change (the drop-back after a POST) is tried
    # again, not blacklisted for good (the board stayed at 160 MHz)
    mach = sys.modules["machine"]
    real_freq = mach.freq
    fails = [1]

    def flaky_freq(v=None):
        if v is not None and fails[0]:
            fails[0] -= 1
            raise OSError("busy")
        return real_freq(v)
    mach.freq = flaky_freq
    try:
        gl._freq_bad[:] = []
        real_freq(160000000)
        gl._set_freq(80)
        dropped = _freqs[-1] == 80000000 and 80 not in gl._freq_bad
        fails[0] = 99
        gl._set_freq(160)
        capped = 160 in gl._freq_bad and fails[0] >= 99 - 5
    finally:
        mach.freq = real_freq
        gl._freq_bad[:] = []
    check("WR-d: a failed clock change is retried, refused ones capped",
          dropped and capped, "%s %s %r" % (dropped, capped, _freqs[-3:]))
    # R2-d: a clock refused FREQ_TRIES times (a passing failure of the
    # drop-back after a POST) is tried again after FREQ_RETRY: it stayed
    # blacklisted until reboot, the board pinned at the upload clock
    fails = [0]
    mach.freq = flaky_freq
    try:
        gl._freq_bad[:] = []
        real_freq(160000000)
        fails[0] = gl.FREQ_TRIES
        gl._set_freq(80)
        stuck = _freqs[-1] == 160000000 and 80 in gl._freq_bad
        _clock[0] += 60000
        gl._set_freq(80)                 # within the hold: left alone
        held = _freqs[-1] == 160000000
        _clock[0] += gl.FREQ_RETRY
        gl._set_freq(80)
        back = _freqs[-1] == 80000000 and 80 not in gl._freq_bad
    finally:
        mach.freq = real_freq
        gl._freq_bad[:] = []
    check("R2-d: a refused clock is tried again after FREQ_RETRY",
          stuck and held and back, "%s %s %s %r" % (stuck, held, back,
                                                     _freqs[-3:]))
    # RV3: the retry needs a caller: the main loop re-applies CPU_MHZ, so a
    # refused drop-back with no later POST did not keep the board at 160 MHz
    fails = [0]
    mach.freq = flaky_freq
    stubs = ("read_uart", "gps_check", "log_tick", "wifi_tick",
             "keepalive_tick", "upload_tick", "web_tick", "ota_tick",
             "ntp_tick", "tft_tick", "_status", "_diag", "_boot_ok")
    saved = dict((k, getattr(_own(gl, k), k)) for k in stubs)
    orig_sleep = time.sleep_ms
    loops = [0]

    def _tick_on(ms):
        _clock[0] += gl.STATUS
        loops[0] += 1
        if loops[0] >= 5:
            raise KeyboardInterrupt()
    try:
        for k in stubs:
            setattr(_own(gl, k), k, lambda *a, **kw: None)
        gl._freq_bad[:] = []
        real_freq(160000000)
        fails[0] = gl.FREQ_TRIES
        gl._set_freq(gl.CPU_MHZ)
        pinned = _freqs[-1] == 160000000 and gl.CPU_MHZ in gl._freq_bad
        time.sleep_ms = _tick_on
        try:
            gl._loop()
        except KeyboardInterrupt:
            pass
        looped = (_freqs[-1] == gl.CPU_MHZ * 1000000
                  and gl.CPU_MHZ not in gl._freq_bad)
    finally:
        time.sleep_ms = orig_sleep
        for k in stubs:
            setattr(_own(gl, k), k, saved[k])
        mach.freq = real_freq
        gl._freq_bad[:] = []
    check("RV3: the loop retries a refused CPU_MHZ without a POST",
          pinned and looped, "%s %s %r" % (pinned, looped, _freqs[-3:]))

    # a round that finds no network: nothing to upload -> sleep; with a
    # track waiting -> the usual backoff, 15 s doubling to 10 min, until a
    # network connects
    w, calls, out = rv_start_wifi(rv_env, [], [])
    check("SLEEP: no network and nothing to upload -> radio off",
          gl._wf.wifi["state"] == "sleep" and not wl().active(),
          "state=%s" % gl._wf.wifi["state"])
    make_trk(os.path.join(rv_dir, "20261018_090000.trk"), 3)
    w, calls, out = rv_start_wifi(rv_env, [], [])
    n_conn = len(WLAN.connects)
    check("SLEEP: no network with a track waiting -> backoff, radio off",
          gl._wf.wifi["state"] == "not found" and not wl().active()
          and gl._wf.wifi["backoff"] == 2 * gl.WIFI_RETRY,
          "state=%s backoff=%s" % (gl._wf.wifi["state"], gl._wf.wifi["backoff"]))
    rounds, on_between = [], 0
    for _ in range(40 * 60 // 5):                  # 40 minutes
        _clock[0] += 5000
        before = gl._wf.wifi.get("rounds")   # (a good scan listing none of
        gl._wf.wifi_tick()                   # them tries none: no connect)
        drain_wifi()
        if gl._wf.wifi.get("rounds") != before:
            rounds.append(_clock[0])
        on_between += bool(wl().active())
    check("SLEEP: ... the radio is off between the rounds",
          on_between == 0, "ticks with radio on=%d" % on_between)
    gaps = [(b2 - a2) // 1000 for a2, b2 in zip(rounds, rounds[1:])]
    check("SLEEP: ... retried with growing gaps up to WIFI_BACKOFF_MAX",
          len(rounds) >= 5 and gaps == sorted(gaps)
          and max(gaps) <= gl.WIFI_BACKOFF_MAX // 1000 + 60, "gaps=%s" % gaps)
    WLAN.scan_aps, WLAN.ok = [("home", -40)], {"home"}
    for _ in range(gl.WIFI_BACKOFF_MAX // 5000 + 2):
        _clock[0] += 5000
        gl._wf.wifi_tick()
        drain_wifi()
        if gl._wf.wifi["state"] == "connected":
            break
    check("SLEEP: ... until a network connects",
          gl._wf.wifi["state"] == "connected")
    os.remove(os.path.join(rv_dir, "20261018_090000.trk"))

    # a stay at home while the radio sleeps: still a home stay, no anchor
    sv_reset()
    w, calls, out = rv_start_wifi(rv_env, [("home", -40)], ["home"])
    both(15)
    check("SLEEP: the drift held for a stay being proven keeps the WiFi on",
          gl._wf.wifi["state"] == "connected")
    both(150)
    check("SLEEP: a home stay, all uploaded -> asleep as home",
          sv_active() and gl.log["still"]["home"]
          and gl._wf.wifi["state"] == "sleep" and gl._wf.wifi["sleep_home"]
          and gl._wf.at_home(), "state=%s sleep_home=%s" % (
              gl._wf.wifi["state"], gl._wf.wifi["sleep_home"]))
    sv_reset()
    w, calls, out = rv_start_wifi(rv_env, [("home", -40)], ["home"])
    gl._wf._wifi_off(wl(), "sleep")                 # asleep before any stay
    check("SLEEP: setup - asleep, no stay yet: not home",
          gl._wf.wifi["state"] == "sleep" and not gl._wf.at_home())
    n_conn = len(WLAN.connects)
    both(150)
    check("SLEEP: a new stay wakes the WiFi, finds home, sleeps as home",
          sv_active() and gl.log["still"]["home"]
          and len(WLAN.connects) > n_conn and gl._wf.wifi["state"] == "sleep"
          and gl._wf.wifi["sleep_home"] and gl._wf.at_home(),
          "state=%s home=%s sleep_home=%s" % (
              gl._wf.wifi["state"], gl.log["still"]["home"],
              gl._wf.wifi["sleep_home"]))
    both(30 * 60)
    check("SLEEP: 30 min at home asleep writes no anchor point",
          beats_now() == 0 and gl._wf.wifi["state"] == "sleep",
          "beats=%d" % beats_now())
    WLAN.scan_aps = [("home", -90)]                 # home AP out of range
    for i in range(1, 41):
        sv_fix(i * 5.5, 0, 20.0)
        gl._wf.wifi_tick()
    check("SLEEP: leaving ends the home stay while asleep",
          not sv_active() and not gl._wf.at_home())
    # somewhere else, no network there: the first anchor waits for the round
    WLAN.scan_aps, WLAN.ok = [], set()
    gl._wf.wifi["last_check"] = gl._stamp()           # (the hour is not over yet)
    n_conn = len(WLAN.connects)
    entered = None
    for k in range(400):
        sv_fix(600 + rnd.uniform(-10, 10), rnd.uniform(-10, 10))
        gl._wf.wifi_tick()
        if entered is None and sv_active():
            entered = k
        if entered is not None and k == entered + 30:
            early = beats_now()
    check("SLEEP: a new stay away wakes the WiFi (nothing found)",
          entered is not None and len(WLAN.connects) > n_conn
          and gl._wf.wifi["state"] == "not found" and not gl.log["still"]["home"])
    check("SLEEP: ... and its first anchor point waits for the round",
          entered is not None and early == 0 and beats_now() >= 1,
          "early=%s beats=%d" % (early if entered is not None else None,
                                 beats_now()))

    # A scan can request a round, but a reply must have passed Wi-Fi
    # authentication before it can hold a GNSS departure.
    veto_rng, veto_sec = rnd.getstate(), rv_sec[0]
    secure_env = rv_env.replace("WPA2=h\n", "WPA2=test-home-key\n")
    for hidden, known in ((False, False), (True, False), (True, True)):
        sv_reset()
        bssid = b"\x08" * 6
        env = secure_env + ("SSID_HIDDEN=1\n" if hidden else "")
        aps = [("" if hidden else "home", -40, bssid)]
        w, calls, out = rv_start_wifi(env, aps, ["home"])
        both(150)
        if known:
            gl._wf.wifi["home_aps"] = [bssid]
        slept = sv_active() and gl.log["still"]["home"] and gl._wf.wifi["state"] == "sleep"
        WLAN.scan_aps, WLAN.ok = aps, set()
        said, real_say = [], gl._say
        gl._say = lambda l: (said.append(l), real_say(l))
        nscan, real_scan_v = [0], WLAN.scan

        def scan_v(self, *a):
            nscan[0] += 1
            return real_scan_v(self, *a)
        WLAN.scan = scan_v
        try:
            for i in range(1, 120):
                sv_fix(i * 5.5, 0, 20.0)
                if not sv_active():
                    break
        finally:
            gl._say = real_say
            WLAN.scan = real_scan_v
        line_m = [sv_m(line) for line in sv_lines() if sv_m_ok(line)]
        sl_s = gl.log["still"]
        if hidden and not known:
            # any strong blank AP: a hint for a round, never a hold
            check("VETO: scan of an unknown blank AP wakes Wi-Fi without "
                  "delaying departure", slept and not sv_active() and i < 40
                  and gl._wf.wifi["wake"] and any(3 < m < 30 for m in line_m),
                  repr((slept, i, gl._wf.wifi["wake"], line_m[:4])))
            continue
        # WEB=0 at home: the radio asleep after the home link, the home
        # network in a scan holds the departure STILL_HOME_HOLD (one scan
        # for the hold), the way out kept in the ring and written after it
        check("VETO: radio asleep at home, home in a scan (%s) holds the "
              "departure STILL_HOME_HOLD, the way out kept"
              % ("known hidden BSSID" if hidden else "visible SSID"),
              slept and not sv_active()
              and 45 <= i <= 40 + gl.STILL_HOME_HOLD // 1000
              and "stay kept: home in range" in said
              and any(3 < m < 30 for m in line_m)
              and nscan[0] <= 5,
              repr((slept, i, nscan[0], line_m[:4])))

    def protected_stay():
        sv_reset()
        rv_start_wifi(secure_env, [("home", -78)], ["home"])
        for _ in range(150):
            sv_fix(0, 0, 0.0)             # no wifi_tick: keep the link awake
        return gl.log["still"]

    sl_v = protected_stay()
    for i in range(12):
        sv_fix(160 + i * 5, 0)
    before = sl_v["veto_at"]
    sv_fix(0, 0)
    check("VETO: the protected home link filters a transient jump",
          before is not None and sv_active() and sl_v["veto_at"] is None)

    for ring_limit in (False, True):
        sl_v = protected_stay()
        first_veto = None
        for i in range(1, 130):
            sv_fix(i * 2.2 if ring_limit else 155 + i * 5, 0, 20.0)
            if first_veto is None:
                first_veto = sl_v["veto_at"]
            if not sv_active():
                break
        line_m = [sv_m(line) for line in sv_lines() if sv_m_ok(line)]
        elapsed = gl._stamp() - first_veto if first_veto is not None else -1
        check("VETO: sustained movement ends the stay at the %s limit"
              % ("buffer" if ring_limit else "time"),
              not sv_active() and sl_v["veto_at"] == first_veto
              and 0 <= elapsed <= gl.STILL_HOME_HOLD // 1000
              and (sl_v["rn"] == gl.STILL_DEP_MAX and sl_v["ri"] == 0
                   and elapsed < gl.STILL_HOME_HOLD // 1000
                   and any(2 < m < 30 for m in line_m) if ring_limit
                   else elapsed == gl.STILL_HOME_HOLD // 1000),
              repr((i, elapsed, sl_v["rn"], sl_v["ri"], line_m[:4])))

    sl_v = protected_stay()
    _clock[0] += gl.STILL_GAP + 1000
    sv_fix(gl.STILL_GAP_JUMP + 20, 0, 0.0)
    held_gap = sv_active() and sl_v["veto_at"] is not None
    for _ in range(gl.STILL_HOME_HOLD // gl.SAMPLE + 1):
        sv_fix(gl.STILL_GAP_JUMP + 20, 0, 0.0)
        if not sv_active():
            break
    check("VETO: confirmed displacement after a fix gap has the same deadline",
          held_gap and not sv_active() and len(sv_lines()) > 0)

    sl_v = protected_stay()
    for i in range(12):
        sv_fix(160 + i * 5, 0)
    wl().disconnect()                     # application hasn't polled the drop
    sv_fix(225, 0)
    check("VETO: a stale connected flag cannot extend a hold",
          sl_v["veto_at"] is not None and not sv_active())

    sv_reset()
    w, calls, out = rv_start_wifi(rv_env, [], [])  # nothing in range: away
    both(150)
    check("VETO: setup - away stay", sv_active()
          and not gl.log["still"]["home"])
    WLAN.scan_aps, WLAN.ok = [("home", -40)], {"home"}
    for i in range(1, 41):
        sv_fix(i * 5.5, 0, 20.0)
    check("VETO: an away stay is never vetoed",
          not sv_active() and gl.log["still"].get("veto_at") is None)
    sv_reset()
    gl.log["still"]["home"] = True
    check("VETO: no WLAN (tests, no .env) -> no veto",
          gl._wf.home_in_range() is None)
    sl_v = protected_stay()
    real_status = WLAN.status

    def no_rssi(self, arg=None):
        if arg == "rssi":
            raise ValueError("rssi")
        return real_status(self, arg)
    WLAN.status = no_rssi
    try:
        WLAN.scan_aps = [("home", -40)]
        check("VETO: unknown associated RSSI cannot fall back to scans",
              gl._wf.home_in_range() is True
              and not gl._wf._home_veto(_clock[0], sl_v))
    finally:
        WLAN.status = real_status
    gl._wf.wifi["nets"][0]["pw"] = ""
    check("VETO: an open home link cannot hold a departure",
          not gl._wf._home_veto(_clock[0], sl_v))

    rnd.setstate(veto_rng)
    rv_sec[0] = veto_sec                   # keep later fixtures within their day

    # PB_KEEPALIVE: with the radio asleep, one scan every PB_KEEPALIVE ms keeps a
    # power bank from switching off; none while the radio is on anyway
    scans = [0]
    ons = [0]
    real_scan = WLAN.scan
    real_active = WLAN.active

    def counting_scan(self):
        scans[0] += 1
        return real_scan(self)

    def counting_active(self, x=None):
        if x:
            ons[0] += 1
        return real_active(self, x)
    WLAN.scan = counting_scan
    WLAN.active = counting_active
    try:
        sv_reset()
        w, calls, out = rv_start_wifi(rv_env, [("home", -40)], ["home"])
        for _ in range(3):
            _clock[0] += gl.PB_KEEPALIVE
            gl._wf.keepalive_tick(_clock[0])
        check("PB_KEEPALIVE: no keep-alive pulse while connected",
              gl._wf.wifi["state"] == "connected" and gl._wf.wifi["pb_scans"] == 0)
        gl._wf._wifi_off(wl(), "sleep")
        n0 = scans[0]
        for _ in range(4):
            _clock[0] += gl.PB_KEEPALIVE // 2
            gl._wf.keepalive_tick(_clock[0])
        check("PB_KEEPALIVE scan: one scan per PB_KEEPALIVE, radio off after",
              scans[0] - n0 == 2 and gl._wf.wifi["pb_scans"] == 2
              and not wl().active() and gl._wf.wifi["state"] == "sleep",
              "scans=%d" % (scans[0] - n0))
        saved = gl.PB_KEEPALIVE
        try:
            gl._wf._keepalive_env({"KEEPALIVE": "0"})
            off = gl.PB_KEEPALIVE
            gl._wf._keepalive_env({"KEEPALIVE": "30  # seconds"})
            thirty = gl.PB_KEEPALIVE
            gl._wf._keepalive_env({"KEEPALIVE": "2"})
            kept = gl.PB_KEEPALIVE
            gl._wf._keepalive_env({"KEEPALIVE": "x"})
            kept2 = gl.PB_KEEPALIVE
            gl.PB_KEEPALIVE = 0
            n0 = scans[0]
            _clock[0] += 10 * saved
            gl._wf.keepalive_tick(_clock[0])
            none = scans[0] - n0
        finally:
            gl.PB_KEEPALIVE = saved
        check("PB_KEEPALIVE: .env 0 = off, 30 = 30 s, out of range / invalid kept",
              off == 0 and thirty == 30000 and kept == 30000
              and kept2 == 30000 and none == 0,
              "%s %s %s %s %s" % (off, thirty, kept, kept2, none))
        # PB_KEEPALIVE_BAT: on the battery (its fit falls, _vb_left) one
        # pulse a minute, no bank to keep on; back on a charger or a bank
        # (no fit) every PB_KEEPALIVE again; KEEPALIVE=0 stays off, a longer
        # KEEPALIVE is kept
        saved_left = gl._bat._vb_left[0]

        def pulses(left, ka, secs):
            gl._bat._vb_left[0] = left
            gl.PB_KEEPALIVE = ka
            gl._wf.wifi["pb_at"] = _clock[0]
            n0 = scans[0]
            for _ in range(secs // 5):
                _clock[0] += 5000
                gl._wf.keepalive_tick(_clock[0])
            return scans[0] - n0
        try:
            bat = pulses(3600, saved, 180)
            usb = pulses(None, saved, 60)
            bat_off = pulses(3600, 0, 180)
            bat_long = pulses(3600, 120000, 240)
            radio = gl._wf.wifi["state"] == "sleep" and not wl().active()
        finally:
            gl._bat._vb_left[0] = saved_left
            gl.PB_KEEPALIVE = saved
        check("PB_KEEPALIVE_BAT: on the battery a pulse a minute (3 in 3 min, "
              "not 36), off it every 5 s again; 0 stays off, 120 s kept",
              gl.PB_KEEPALIVE_BAT == 60000 and bat == 3 and usb == 12
              and bat_off == 0 and bat_long == 2 and radio,
              "bat=%d usb=%d off=%d long=%d" % (bat, usb, bat_off, bat_long))
    finally:
        WLAN.scan = real_scan
        WLAN.active = real_active

    # BOM: a .env saved by Windows Notepad
    bom = os.path.join(rv_dir, "env_bom")
    with open(bom, "wb") as fh:
        fh.write(b"\xef\xbb\xbfSSID=home\nWPA2=x\nGEO_URL=https://d\nAPI_KEY=k\n")
    check("BOM: a UTF-8 BOM before the first key is ignored",
          "SSID" in gl.load_env(bom) and len(gl._load_nets(gl.load_env(bom))) == 1)

    # WR-11: a .env saved as ANSI (Notepad): UnicodeError at every boot ->
    # boot-fail -> REPL. Now read as bytes: a non-UTF-8 SSID/WPA2 stays
    # bytes (connect() takes them), any other such value is skipped
    ansi = os.path.join(rv_dir, "env_ansi")
    with open(ansi, "wb") as fh:
        fh.write(b"SSID=K\xe1v\xe9z\xf3\nWPA2=jelsz\xf3\nGEO_URL=https://d\xe9\n"
                 b"API_KEY=k\nDEVICE_ID=bike\n")
    crash, env = None, {}
    try:
        env = gl.load_env(ansi)
        nets = gl._load_nets(env)
    except Exception as e:
        crash, nets = e, []
    raw = b"K\xe1v\xe9z\xf3"
    ok_env = (crash is None and env.get("SSID") == raw
              and env.get("WPA2") == b"jelsz\xf3" and "GEO_URL" not in env
              and env.get("API_KEY") == "k" and env.get("DEVICE_ID") == "bike")
    got = None
    if nets:
        real_scan = WLAN.scan
        WLAN.scan = lambda self: [(raw, b"\x07" * 6, 1, -50, 4, False)]
        try:
            reset_wlan()
            WLAN.ok = {raw}
            gl._wf.wifi_reset()
            gl._wf.wifi["nets"] = nets
            gl._wf.wifi["wlan"] = wa = WLAN(0)
            wa.active(True)
            gl._wf._wifi_begin_round(wa)
            for _ in range(10):
                _clock[0] += 500
                gl._wf.wifi_tick()
            got = (gl._wf.wifi["state"], [c[:2] for c in WLAN.connects[:1]],
                   dict(gl._web_rows())["wifi"])
        except Exception as e:
            crash = e
        finally:
            WLAN.scan = real_scan
            gl._wf.wifi_reset()
    check("WR-11: a non-UTF-8 .env neither raises nor loses the network",
          ok_env and got is not None and got[0] == "connected"
          and got[1] == [(raw, b"jelsz\xf3")]
          and got[2].startswith("connected K"), "%r %r %r" % (crash, env, got))

    # WR-c: quotes and a comment on a comment-safe key: comment off first,
    # then the quotes (IP="192.168.1.60" # static kept the quotes: DHCP)
    qenv = os.path.join(rv_dir, "env_quote")
    with open(qenv, "wb") as fh:
        fh.write(b'SSID=home\nIP="192.168.1.60"  # static\n'
                 b"GW='192.168.1.1' # router\nDEVICE_ID=\"bike\" # mine\n")
    qn = gl._load_nets(gl.load_env(qenv))
    check("WR-c: a quoted value with a comment loses both (static IP kept)",
          qn and qn[0]["ip"] == ("192.168.1.60", "255.255.255.0",
                                 "192.168.1.1", "192.168.1.1")
          and gl._plain('"bike" # mine') == "bike",
          repr(qn and qn[0]["ip"]))

    # REVIEW2-2: a timestamp taken just after now is age 0, not "very old"
    now = _clock[0]
    check("REVIEW2-2: small negative difference is age 0",
          gl._age(now, now + 500) == 0
          and gl._age(now, now + _gck.TICKS_SKEW + 1) == _gck.TICKS_OLD)
    gl.st.update(valid=True, date="2026-10-17", time="12:00:00",
                 lat=47.5, lon=19.0, pos_at=now + 200)
    check("REVIEW2-2: a fix stamped just after now is still a fix",
          bool(gl.has_fix(now)))
finally:
    shutil.rmtree(rv_dir, ignore_errors=True)
