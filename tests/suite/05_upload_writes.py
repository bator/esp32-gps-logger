# Part 5 of the suite (tests/test_gps_logger.py runs it): see
# tests/suite/README.md. Run in the runner's namespace, in order.

check("HIST-FUTURE: no day file for a line past the clock's day and one more (a clock a "
      "second behind is let be); under pressure a day past that goes first and today's stays",
      hf_today == "20261116" and hf_put == ["20261115.trb"] and hf_trim == ["20261115.trb"]
      and sorted(_hf_days) == [d_ for d_ in hf_window if d_ != "20261130"],
      repr((hf_today, hf_put, hf_trim, hf_window)))
# HIST-OLD: a track uploaded days late wrote its day file only for
# _hist_close to remove it at once, for every batch (flash wear)
_ho_dir = tempfile.mkdtemp()
_ho_saved = (gl.HIST_DIR, gl.log["clock"], gl._rm)
gl.HIST_DIR = os.path.join(_ho_dir, "hist")
os.mkdir(gl.HIST_DIR)
_ho_rm = []
try:
    gl.log["clock"] = (gl._kb_time(b"20261115T120000Z", 0), gl._stamp())
    for k_ in range(gl.HIST_DAYS):
        with builtins.open(os.path.join(gl.HIST_DIR, "202611%02d.trb" % (15 - k_)), "wb") as f:
            f.write(b"x")
    gl._rm = lambda p_: (_ho_rm.append(p_[-12:]), _ho_saved[2](p_))
    for b_ in range(3):
        hf_o = [None, False, False, None]
        for s_ in range(3):
            ln_ = b"47.500000,19.000000,10.0,,20261101T08%02d%02dZ\n" % (b_, s_)
            gl._rbuf[0:len(ln_)] = ln_
            gl._hist_put(hf_o, 0, len(ln_))
        gl._hist_close(hf_o)
    _ho_after = sorted(os.listdir(gl.HIST_DIR))
    os.remove(os.path.join(gl.HIST_DIR, "20261109.trb"))   # room in the window
    gl._hist_skip[0] = None
    hf_o = [None, False, False, None]
    ln_ = b"47.500000,19.000000,10.0,,20261108T080000Z\n"
    gl._rbuf[0:len(ln_)] = ln_
    gl._hist_put(hf_o, 0, len(ln_))
    gl._hist_close(hf_o)
    _ho_in = "20261108.trb" in os.listdir(gl.HIST_DIR)
finally:
    gl.HIST_DIR, gl.log["clock"], gl._rm = _ho_saved
    gl._hist_skip[0] = None
    shutil.rmtree(_ho_dir, ignore_errors=True)
check("HIST-OLD: a day older than the HIST_DAYS kept is not written (nor removed); "
      "one inside the window still is",
      _ho_rm == [] and "20261101.trb" not in _ho_after and len(_ho_after) == gl.HIST_DAYS
      and _ho_in, repr((_ho_rm, _ho_after, _ho_in)))

# WiFi: findings 1, 3, 8, 9, 22, 23 and the WiFi improvements
rv_td = tempfile.mkdtemp(prefix="rev29-")


def rv_nets(home_ip=None):
    return [{"ssid": "home", "pw": "x", "home": True, "hidden": False,
             "bssid": None, "ip": home_ip},
            {"ssid": "hot", "pw": "y", "home": False, "hidden": False,
             "bssid": None, "ip": None}]


def rv_connect(ok, aps, nets=None):
    online(rv_td)
    gl._wf.wifi["nets"] = nets or rv_nets()
    WLAN.ok = set(ok)
    WLAN.scan_aps = aps
    gl._wf.wifi["wlan"] = w = WLAN(0)
    w.active(True)
    gl._wf._wifi_begin_round(w)
    for _ in range(30):
        _clock[0] += 500
        gl._wf.wifi_tick()
        if gl._wf.wifi["state"] == "connected":
            break
    return w


saved_rv = (gl.WEB, gl.WEB_AWAY, WLAN.scan_aps, set(WLAN.ok), gl.PB_KEEPALIVE)
try:
    # W-1: a Latin-1 / cut-off UTF-8 SSID in a scan does not crash
    latin = ("K\xe1v\xe9z\xf3", -60, b"\x04" * 6)
    w = rv_connect([], [])
    w.active(True)
    WLAN.scan_aps = []
    real_scan = WLAN.scan
    WLAN.scan = lambda self: [(b"K\xe1v\xe9z\xf3", b"\x04" * 6, 1, -60, 4,
                               False), (b"hot", b"\x05" * 6, 1, -50, 4, False)]
    try:
        crash = None
        gl.log["still"] = sl = gl._still_state()
        sl.update(active=True, anchor=(47.5, 19.0), aref=(47.5, 19.0), n=100)
        try:
            found = gl._wf._scan_known(w)
            for _ in range(8):
                gl._stay_scan(w.scan())
        except Exception as e:
            crash = e
    finally:
        WLAN.scan = real_scan
    check("W-1: a non-UTF-8 SSID in a scan neither crashes nor matches",
          crash is None and found is not None
          and [n["ssid"] for n in found] == ["hot"]
          and b"\x04" * 6 in gl.log["still"]["aps"], repr(crash))

    # W-3: an away stay on a hotspot lets the radio sleep once uploaded
    gl.WEB, gl.WEB_AWAY = True, False
    w = rv_connect(["hot"], [("hot", -50), ("cafe", -60, b"\x04" * 6)])
    conn = gl._wf.wifi["state"] == "connected" and not gl._wf.wifi["home"]
    gl.log["clock"] = (800000000, gl._stamp())
    gl.log["still"] = sl = gl._still_state()
    sl.update(active=True, anchor=(47.5, 19.0), aref=(47.5, 19.0), n=100)
    states = []
    for _ in range(20 * 60):
        _clock[0] += 1000
        gl.log_tick()
        gl._wf.wifi_tick()
        gl.upload_tick()
        if not states or states[-1] != gl._wf.wifi["state"]:
            states.append(gl._wf.wifi["state"])
    check("W-3: an away stay on a hotspot: the radio sleeps once idle",
          conn and "sleep" in states and gl.log["file"] is not None,
          repr(states))

    # W-8: WEB at home: a keep-alive scan seeing home starts a round
    gl.WEB = True
    w = rv_connect(["home"], [("home", -50)])
    WLAN.ok, WLAN.scan_aps = set(), []
    gl._wf._wifi_off(w, "sleep")             # as after a failed round
    WLAN.ok, WLAN.scan_aps = {"home"}, [("home", -50)]
    t0 = _clock[0]
    back = None
    for _ in range(5 * 60):
        _clock[0] += 1000
        gl._wf.keepalive_tick(_clock[0])
        gl._wf.wifi_tick()
        if gl._wf.wifi["state"] == "connected":
            back = (_clock[0] - t0) // 1000
            break
    check("W-8: WEB, radio asleep, home seen by a keep-alive scan -> back",
          back is not None and back <= 60, "back after %r s" % back)

    # W-9: every waiting track held back -> the radio may sleep until then
    gl.WEB = False
    w = rv_connect(["hot"], [("hot", -50)])
    trk = os.path.join(rv_td, "20261029_100000.trk")
    make_trk(trk, 3)
    now = _clock[0]
    gl.up["hold"] = {trk: now + 1800000}
    gl.up["state"] = "held"
    wait = gl._wf._upload_wait(now)
    gl.up["hold"] = {trk: now - 1}
    due = gl._wf._upload_wait(now)
    gl.up["hold"] = {}
    os.remove(trk)
    check("W-9: all tracks held -> wait until the first hold ends",
          1790000 <= wait <= 1800000 and due == 0, "%r %r" % (wait, due))

    # W-9b: a hold left over from before a long trip is due again, on the
    # wrapping clock it reads 7 days (past 2**29 ms) after it was set
    make_trk(trk, 3)
    _w9 = 1 << 30
    _w9d, _w9a = time.ticks_diff, time.ticks_add
    time.ticks_diff = lambda a, b: (a - b + (_w9 >> 1)) % _w9 - (_w9 >> 1)
    time.ticks_add = lambda a, b: (a + b) % _w9
    try:
        gl.up.update(state="held", next_at=0)
        gl.up["hold"] = {trk: time.ticks_add(5000, 1000)}
        w9_fresh = gl._wf._upload_wait(5000)
        w9_stale = gl._wf._upload_wait((5000 + 7 * 86400000) % _w9)
    finally:
        time.ticks_diff, time.ticks_add = _w9d, _w9a
        gl.up["hold"] = {}
        os.remove(trk)
    check("W-9b: a hold 7 days old is due (no wait), a fresh one still waits",
          w9_fresh == 1000 and w9_stale == 0, "%r %r" % (w9_fresh, w9_stale))

    # W-22: lost -> offline stops the IDF reconnect before the round
    w = rv_connect(["hot"], [("hot", -50)])
    gl._wf.wifi["state"] = "lost"
    gl._wf.wifi["try_at"] = _clock[0] - 10 * gl.LOST_GRACE
    w._status = 5
    w._requested = True
    WLAN.ok = set()
    calls = []
    real_disc = getattr(WLAN, "disconnect", None)
    real_scan2 = WLAN.scan
    WLAN.disconnect = lambda self: (calls.append("disc"),
                                    real_disc(self) if real_disc else None)
    WLAN.scan = lambda self: (calls.append("scan"), real_scan2(self))[1]
    try:
        gl._wf.wifi_tick()
    finally:
        if real_disc:
            WLAN.disconnect = real_disc
        WLAN.scan = real_scan2
    check("W-22: lost -> offline disconnects before the round's scan",
          "scan" in calls and "disc" in calls
          and calls.index("disc") < calls.index("scan"), repr(calls))

    # W-23: no .env: the scan pulses get a WLAN of their own
    gl._wf.wifi_reset()
    gl._wf.wifi["state"] = "no .env"
    gl._wf._pb_w = None
    n0 = gl._wf.wifi["pb_scans"]
    _clock[0] += gl.PB_KEEPALIVE
    gl._wf.keepalive_tick(_clock[0])
    check("W-23: without .env the keep-alive still pulses",
          gl._wf.wifi["pb_scans"] == n0 + 1 and gl._wf._pb_w is not None,
          "%d" % gl._wf.wifi["pb_scans"])

    # DHCP after a static network: always asked for once any net is static
    cfgs = []
    real_ifc = getattr(WLAN, "ifconfig", None)

    def rec_ifc(self, *a):
        if a:
            cfgs.append(a[0])
            return None
        return ("192.168.1.99", "255.255.255.0", "192.168.1.1", "1.1.1.1")
    WLAN.ifconfig = rec_ifc
    try:
        gl._wf.wifi["nets"] = rv_nets(("192.168.1.60", "255.255.255.0",
                                   "192.168.1.1", "192.168.1.1"))
        gl._wf._wifi_ip(w, gl._wf.wifi["nets"][1])
    finally:
        if real_ifc:
            WLAN.ifconfig = real_ifc
    check("IP: a DHCP network asks for DHCP when another one is static",
          cfgs == ["dhcp"], repr(cfgs))

    # hidden home: a failed try on a neighbour's blank AP is not repeated
    gl._wf.wifi_reset()
    gl._wf.wifi["nets"] = [{"ssid": "home", "pw": "x", "home": True,
                        "hidden": True, "bssid": None, "ip": None}]
    gl._wf.wifi.update(blank_rssi=-40, blank_bssid=b"\x10" * 6, roaming=True)
    ok_before = gl._wf._blank_home_ok()
    gl._wf._mark_failed(b"home", "test")
    ok_after = gl._wf._blank_home_ok()
    gl._wf.wifi["blank_bssid"] = b"\x11" * 6
    ok_other = gl._wf._blank_home_ok()
    check("HIDDEN: a blank AP whose home try failed is not tried again",
          ok_before and not ok_after and ok_other,
          "%r %r %r" % (ok_before, ok_after, ok_other))

    # WR-4: a failed roam to the hidden home blamed that blank AP until
    # reboot (it may be our own router, briefly unreachable): the blame
    # ends after BLANK_BAD_HOLD and on any hidden-home connect
    gl._wf.wifi_reset()
    gl._wf.wifi["nets"] = [{"ssid": "home", "pw": "x", "home": True,
                        "hidden": True, "bssid": None, "ip": None}]
    gl._wf.wifi["wlan"] = wb = WLAN(0)
    gl._wf.wifi.update(blank_rssi=-50, blank_bssid=b"\x12" * 6, roaming=True)
    gl._wf._mark_failed(b"home", "test")
    held = not gl._wf._blank_home_ok()
    _clock[0] += gl.BLANK_BAD_HOLD
    expired = gl._wf._blank_home_ok()
    gl._wf.wifi["roaming"] = True
    gl._wf._mark_failed(b"home", "test")
    again = not gl._wf._blank_home_ok()
    gl._wf.wifi.update(ssid="home", ssid_key=b"home")
    gl._wf._wifi_got_ip(wb)
    cleared = gl._wf._blank_home_ok()
    check("WR-4: a blamed blank AP is cleared by time and by a home connect",
          held and expired and again and cleared,
          "%r %r %r %r" % (held, expired, again, cleared))

    # WR-5: connected to the hidden home, its BSSID is learned (v1.29 has
    # no config("bssid"): the one blank AP on the link's channel near its
    # RSSI); then a stranger's hidden AP is no longer "home in range" (it
    # vetoed departures), ours still is. Nothing learned: as before
    hid_nets = [{"ssid": "home", "pw": "x", "home": True, "hidden": True,
                 "bssid": None, "ip": None},
                {"ssid": "hot", "pw": "y", "home": False, "hidden": False,
                 "bssid": None, "ip": None}]
    mine_b, neigh_b = b"\x41" * 6, b"\x42" * 6
    w = rv_connect(["home"], [("", -55, mine_b), ("hot", -40)],
                   nets=[dict(n) for n in hid_nets])
    conn = gl._wf.wifi["state"] == "connected" and gl._wf.wifi["ssid"] == "home"
    gl._wf.wifi_tick()                       # the learning scan
    learned = list(gl._wf.wifi.get("home_aps") or [])
    gl._wf._wifi_off(w, "sleep")
    WLAN.scan_aps = [("", -40, neigh_b), ("hot", -40)]
    stranger = gl._wf.home_in_range()
    WLAN.scan_aps = [("", -60, mine_b), ("", -40, neigh_b)]
    ours = gl._wf.home_in_range()
    check("WR-5: the hidden home's BSSID is learned; strangers' blank APs "
          "no longer count as home", conn and learned == [mine_b]
          and stranger is False and ours is True,
          "%r %r %r %r" % (conn, learned, stranger, ours))
    w = rv_connect(["home"], [("", -55, mine_b), ("", -52, neigh_b),
                              ("hot", -40)], nets=[dict(n) for n in hid_nets])
    gl._wf.wifi_tick()
    amb = list(gl._wf.wifi.get("home_aps") or [])
    gl._wf._wifi_off(w, "sleep")
    WLAN.scan_aps = [("", -40, neigh_b)]
    before = gl._wf.home_in_range()
    check("WR-5: two blank APs that fit: nothing learned, any counts as before",
          amb == [] and before is True, "%r %r" % (amb, before))

    # WR-29: no GEO_URL/API_KEY ("no .env") or a full .bad ("bad full"):
    # the radio never went off away from home
    w = rv_connect(["hot"], [("hot", -50)])
    trk = os.path.join(rv_td, "20261031_100000.trk")
    make_trk(trk, 3)
    gl.up["url"] = None
    for _ in range(gl.WIFI_IDLE // 1000 + 5):
        _clock[0] += 1000
        gl.upload_tick()
        gl._wf.wifi_tick()
    noenv = (gl.up["state"], gl._wf.wifi["state"])
    gl.up["url"] = "https://dawarich.example.com"
    now = _clock[0]
    gl.up.update(state="bad full", next_at=now + gl.BACKOFF_START,
                 hold={trk: now + gl.BACKOFF_MAX})
    wait = gl._wf._upload_wait(now)
    gl.up["hold"] = {}
    os.remove(trk)
    check("WR-29: 'no .env' lets the radio sleep; 'bad full' waits for the hold",
          noenv == ("no .env", "sleep") and wait >= gl.BACKOFF_MAX - 1000,
          "%r %r" % (noenv, wait))

    # WR-30: WEB, radio asleep: a keep-alive scan seeing the hidden home's
    # learned BSSID starts a round (it only knew visible SSIDs)
    gl.WEB = True
    w = rv_connect(["home"], [("", -55, mine_b), ("hot", -40)],
                   nets=[dict(n) for n in hid_nets])
    gl._wf.wifi_tick()                       # learn
    WLAN.ok, WLAN.scan_aps = set(), []
    gl._wf._wifi_off(w, "sleep")
    WLAN.ok, WLAN.scan_aps = {"home"}, [("", -55, mine_b)]
    t0, back = _clock[0], None
    for _ in range(5 * 60):
        _clock[0] += 1000
        gl._wf.keepalive_tick(_clock[0])
        gl._wf.wifi_tick()
        if gl._wf.wifi["state"] == "connected":
            back = (_clock[0] - t0) // 1000
            break
    check("WR-30: a keep-alive scan seeing the hidden home's BSSID wakes it",
          back is not None and back <= 60, "back after %r s" % back)

    # WR-30: WEB on, no keep-alive (no scan sees home come back): a failed
    # round searches on with the backoff for WEB_SEARCH, then sleeps; it
    # dropped to WIFI_SLEEP (status page down 1 h) at once
    gl.PB_KEEPALIVE = 0
    w = rv_connect([], [])
    for _ in range(60):
        if gl._wf.wifi["state"] != "connecting":
            break
        _clock[0] += 1000
        gl._wf.wifi_tick()
    first = gl._wf.wifi["state"]
    WLAN.ok, WLAN.scan_aps = {"home"}, [("home", -50)]
    t0, back = _clock[0], None
    for _ in range(10 * 60):
        _clock[0] += 1000
        gl._wf.wifi_tick()
        if gl._wf.wifi["state"] == "connected":
            back = (_clock[0] - t0) // 1000
            break
    w = rv_connect([], [])
    for _ in range(45 * 60 // 5):
        _clock[0] += 5000
        gl._wf.wifi_tick()
    check("WR-30: WEB without scan keep-alive: a failed round searches on, "
          "then sleeps", first == "not found" and back is not None
          and back <= 120 and gl._wf.wifi["state"] == "sleep",
          "%r %r %r" % (first, back, gl._wf.wifi["state"]))
    gl.WEB, gl.PB_KEEPALIVE = False, 5000

    def wb_drop(w, aps_back, ok_back, after, limit=10 * 60):
        """The link drops (beacon timeout), the AP is back after `after` s:
        seconds until connected again (None within `limit`)."""
        WLAN.ok, WLAN.scan_aps = set(), []
        w._status = 5
        w._requested = True
        for i in range(limit):
            if i == after:
                WLAN.ok, WLAN.scan_aps = set(ok_back), aps_back
            _clock[0] += 1000
            gl._wf.wifi_tick()
            gl._wf.keepalive_tick(_clock[0])
            if i > after and gl._wf.wifi["state"] == "connected":
                return i + 1
        return None

    # WB-1: WEB on, the home AP at -78 dBm (connects fine, under
    # ROAM_MIN_RSSI), a router restart of 60 s with nothing to send: the
    # keep-alive scans saw home only at >= ROAM_MIN_RSSI, so the radio
    # slept WIFI_SLEEP (page down 1 h); at -60 dBm it was back in 64 s
    gl.WEB, gl.WEB_AWAY = True, False
    wb_mine = b"\x61" * 6
    wb_back = []
    for hid in (False, True):
        aps = [("" if hid else "home", -78, wb_mine)]
        ns = [dict(n) for n in hid_nets] if hid else rv_nets()
        w = rv_connect(["home"], aps, nets=ns)
        if hid:
            gl._wf.wifi["home_aps"] = [wb_mine]
        for _ in range(30):
            _clock[0] += 1000
            gl._wf.wifi_tick()
            gl._wf.keepalive_tick(_clock[0])
        wb_back.append(wb_drop(w, aps, ["home"], 60))
    check("WB-1: a weak home AP (-78 dBm) back after a router restart wakes "
          "the radio", all(b is not None and b <= 150 for b in wb_back),
          "back after %r s" % (wb_back,))
    # under SEEN_MIN_RSSI no scan wakes it: the drop searches instead
    aps = [("home", -88, wb_mine)]
    w = rv_connect(["home"], aps)
    for _ in range(gl.WIFI_CHECK // 1000 + 2):
        _clock[0] += 1000
        gl._wf.wifi_tick()
    rssi0 = gl._wf.wifi["rssi"]
    back = wb_drop(w, aps, ["home"], 60)
    check("WB-1: a home link dropped under SEEN_MIN_RSSI searches on",
          rssi0 == -88 and back is not None and back <= 150,
          "%r back after %r s" % (rssi0, back))

    # WB-2: WEB_AWAY, on the phone hotspot with nothing to send: a 20 s
    # blip took the "a keep-alive scan sees home come back" shortcut,
    # but those scans only watch home networks: page down 1 h
    gl.WEB, gl.WEB_AWAY = True, True
    w = rv_connect(["hot"], [("hot", -50)])
    for _ in range(60):
        _clock[0] += 1000
        gl._wf.wifi_tick()
        gl._wf.keepalive_tick(_clock[0])
    on_hot = gl._wf.wifi["state"] == "connected" and gl._wf.wifi["ssid"] == "hot"
    back = wb_drop(w, [("hot", -50)], ["hot"], 20)
    check("WB-2: WEB_AWAY: a hotspot blip searches on (not 1 h asleep)",
          on_hot and back is not None and back <= 120,
          "%r back after %r s" % (on_hot, back))
    # without WEB_AWAY there is no page on the hotspot: it sleeps as before
    gl.WEB_AWAY = False
    w = rv_connect(["hot"], [("hot", -50)])
    WLAN.ok, WLAN.scan_aps = set(), []
    w._status = 5
    w._requested = True
    for _ in range(30):
        _clock[0] += 1000
        gl._wf.wifi_tick()
    check("WB-2: without WEB_AWAY a hotspot drop still sleeps",
          gl._wf.wifi["state"] == "sleep", gl._wf.wifi["state"])

    # WEB-NET: SSIDn_WEB=1, the page on one's own phone hotspot without it
    # being home (a home flag on the phone made every place it went "home":
    # home stays, OTA): no WEB_AWAY, no WEB_TOKEN
    wn_said = []
    wn_say = gl._say
    gl._say = wn_said.append
    try:
        wn_nets = gl._load_nets({"SSID": "home", "WPA2": "x", "SSID3": "hot",
                                 "WPA2_3": "y", "SSID3_WEB": "1"})
        wn_good_said = list(wn_said)
        del wn_said[:]
        wn_bad = gl._load_nets({"SSID": "home", "WPA2": "x", "SSID2": "hot",
                                "WPA2_2": "y", "SSID2_WEB": "igen"})
    finally:
        gl._say = wn_say
    check("WEB-NET: SSID3_WEB=1 marks the page network, not home; no 'ignored'",
          [(n["home"], n.get("web")) for n in wn_nets] == [(True, False),
                                                        (False, True)]
          and wn_good_said == [],
          repr(([(n["home"], n.get("web")) for n in wn_nets], wn_good_said)))
    check("WEB-NET: SSID2_WEB not 1/0 is a diag line and no page there",
          [n.get("web") for n in wn_bad] == [False, False]
          and wn_said == ["env SSID2_WEB not 1/0, using no page there"],
          repr(([n.get("web") for n in wn_bad], wn_said)))
    check("WEB-NET: SSIDn_WEB is a fail-closed key (its line garbled: no page)",
          "SSID3_WEB" in gl._ENV_GUARD and "SSID_WEB" in gl._ENV_GUARD)
    gl.WEB, gl.WEB_AWAY = True, False
    wn_n = rv_nets()
    wn_n[1]["web"] = True
    w = rv_connect(["hot"], [("hot", -50)], wn_n)
    for _ in range(5):
        _clock[0] += gl.WIFI_IDLE
        gl._wf.wifi_tick()
    wn_state = (gl._wf.wifi["state"], gl._wf.wifi["ssid"], gl._wf.wifi["home"],
                w.active())
    wn_open = []
    wn_real_open = gl._web_open
    gl._web_open = lambda: wn_open.append(1)
    try:
        gl._web_close()
        gl._web_fail_at[0] = None
        gl.web_tick()
    finally:
        gl._web_open = wn_real_open
        gl._web_fail_at[0] = None
    check("WEB-NET: on the SSIDn_WEB hotspot the radio stays connected, not home",
          wn_state == ("connected", "hot", False, True), repr(wn_state))
    check("WEB-NET: ... and web_tick listens there", wn_open == [1],
          repr(wn_open))
    w = rv_connect(["hot"], [("hot", -50)], wn_n)
    for _ in range(60):
        _clock[0] += 1000
        gl._wf.wifi_tick()
        gl._wf.keepalive_tick(_clock[0])
    back = wb_drop(w, [("hot", -50)], ["hot"], 20)
    check("WEB-NET: a blip of the SSIDn_WEB hotspot searches on (not 1 h asleep)",
          back is not None and back <= 120, repr(back))

    # Two profiles can have the same display label. The link policy comes
    # from the selected profile, for both a new association and a reconnect.
    wn_policy = []
    gl._web_open = lambda: wn_open.append(1)
    try:
        for flag_ in ("SSID_HOME", "SSID_WEB"):
            wn_same = gl._load_nets({"SSID": "caf\u00e9", "WPA2": "x",
                                    "SSID2": b"caf\xe9", "WPA2_2": "y",
                                    "SSID_HOME": "0", flag_: "1"})
            for key_ in (b"caf\xe9", "caf\u00e9"):
                w = rv_connect([key_], [], wn_same)
                gl._web_close()
                gl._web_fail_at[0] = None
                wn_open[:] = []
                gl.web_tick()
                wn_policy.append((gl._wf.wifi["state"], gl._wf.at_home(), bool(wn_open)))
                w._status = 5
                gl._wf.wifi_tick()
                w._status = 3
                gl._wf.wifi_tick()
                wn_policy.append((gl._wf.wifi["state"], gl._wf.at_home(), gl._wf._web_link()))
    finally:
        gl._web_open = wn_real_open
        gl._web_fail_at[0] = None
    check("WEB-NET: matching display labels do not share home or web policy",
          wn_policy == ([("connected", False, False)] * 2
                        + [("connected", True, True)] * 2
                        + [("connected", False, False)] * 2
                        + [("connected", False, True)] * 2), repr(wn_policy))

    # WB-3: down_at was set by any failed round, also the hourly one after
    # a deliberate sleep (all uploaded): _web_search took that for a fresh
    # drop and searched for WEB_SEARCH (~7 extra rounds in ~35 min)
    gl.WEB, gl.WEB_AWAY, gl.PB_KEEPALIVE = True, False, 0
    w = rv_connect(["hot"], [("hot", -50)])
    gl._wf.wifi["idle_at"] = gl._stamp() - gl.WIFI_IDLE // 1000
    gl._wf.wifi_tick()
    slept = gl._wf.wifi["state"]
    WLAN.ok, WLAN.scan_aps = set(), []
    real_br = gl._wf._wifi_begin_round
    wb_rounds = [0]

    def wb_round(w, real=real_br):
        wb_rounds[0] += 1
        return real(w)
    gl._wf._wifi_begin_round = wb_round
    try:
        for _ in range(int(2.5 * 3600) // 5):
            _clock[0] += 5000
            gl._wf.wifi_tick()
    finally:
        gl._wf._wifi_begin_round = real_br
    check("WB-3: a failed round after a deliberate sleep is no drop (no "
          "WEB_SEARCH rounds)", slept == "sleep" and wb_rounds[0] <= 3
          and gl._wf.wifi["state"] == "sleep" and gl._wf.wifi["down_at"] is None,
          "%r %d rounds %r %r" % (slept, wb_rounds[0], gl._wf.wifi["state"],
                                  gl._wf.wifi["down_at"]))
    gl.WEB, gl.WEB_AWAY, gl.PB_KEEPALIVE = False, False, 5000

    # WB-4: a MemoryError after the scan (_stay_scan, _home_seen, the sort,
    # the dict copies) escaped wifi_tick and the roam: run()'s crash
    # handler reset the board. Now a failed scan (every network tried)
    w = rv_connect([], [("cafe", -60, b"\x04" * 6), ("hot", -50)])
    real_ss = gl._stay_scan

    def wb_boom(aps, fx=None):
        raise MemoryError("memory allocation failed")
    gl._stay_scan = wb_boom
    wb_err = []
    try:
        gl._wf.wifi["state"] = "not found"
        gl._wf.wifi["last_check"] = gl._stamp() - gl._wf.wifi["backoff"] // 1000 - 1
        try:
            gl._wf.wifi_tick()
        except MemoryError as e:
            wb_err.append(("round", repr(e)))
        tried = [c["ssid"] for c in gl._wf.wifi.get("cand") or []]
        try:
            gl._wf._try_roam_home(w)
        except MemoryError as e:
            wb_err.append(("roam", repr(e)))
    finally:
        gl._stay_scan = real_ss
    check("WB-4: a MemoryError after a scan is a failed scan, not a reset",
          not wb_err and tried == ["home", "hot"], "%r %r" % (wb_err, tried))

    # WB-5: a good scan with no empty-SSID AP at all: a hidden network
    # cannot be in range (it beacons with an empty SSID), so it waits for
    # the UNLISTED_EVERY round like the other unlisted ones (12 s each)
    w = rv_connect([], [], nets=[dict(n) for n in hid_nets])
    w.active(True)
    order = {}
    for name, aps, rounds in (("none", [("hot", -50)], 1),
                              ("blank", [("hot", -50), ("", -80, b"\x62" * 6)],
                               1),
                              ("every", [("hot", -50)], gl.UNLISTED_EVERY),
                              ("failed", [], 1)):
        WLAN.scan_aps = aps
        gl._wf.wifi["rounds"] = rounds
        gl._wf.wifi["empty"] = 0
        gl._wf.wifi["failed"] = {}
        order[name] = [c["ssid"] for c in gl._wf._candidate_order(w)]
    check("WB-5: no blank AP in a good scan: the hidden home waits for the "
          "UNLISTED_EVERY round", order == {"none": ["hot"],
                                             "blank": ["hot", "home"],
                                             "every": ["hot", "home"],
                                             "failed": ["home", "hot"]},
          repr(order))

    # WB-6: status() raising during a roam (_wifi_poll -> _wifi_next, no
    # _mark_failed) left roaming set once the hotspot fallback failed too;
    # a later failed hidden-home try in a plain round then blamed a blank
    # AP and grew hid_wait as if it were a roam
    w = rv_connect(["hot"], [("", -50, b"\x63" * 6), ("hot", -40)],
                   nets=[dict(n) for n in hid_nets])
    _clock[0] += gl.FAIL_HOLD            # the boot round's home try
    gl._wf._try_roam_home(w)
    roam_to = gl._wf.wifi.get("ssid")
    WLAN.ok = set()
    wb_raise = [2]

    def wb_status(arg=None, real=w.status):
        if wb_raise[0] > 0 and arg is None:
            wb_raise[0] -= 1
            raise OSError("status")
        return real(arg)
    w.status = wb_status
    try:
        for _ in range(30):
            _clock[0] += 500
            gl._wf.wifi_tick()
            if gl._wf.wifi["state"] != "connecting":
                break
    finally:
        del w.status
    check("WB-6: roaming is cleared once a roam's candidates are used up",
          roam_to == "home" and gl._wf.wifi["state"] in ("not found", "sleep")
          and gl._wf.wifi.get("roaming") is False,
          "%r %r %r" % (roam_to, gl._wf.wifi["state"], gl._wf.wifi.get("roaming")))

    # WR-e: wifi_tick asked any(home) of every configured network on every
    # loop pass: cached per nets list
    class WrNets(list):
        n = 0

        def __iter__(self):
            WrNets.n += 1
            return list.__iter__(self)
    w = rv_connect(["hot"], [("hot", -50)])
    gl._wf.wifi["nets"] = WrNets(gl._wf.wifi["nets"])
    for _ in range(50):
        _clock[0] += 100
        gl._wf.wifi_tick()
    check("WR-e: the 'any home network' flag is not rebuilt every pass",
          WrNets.n <= 2 and gl._wf.wifi["state"] == "connected", "%d" % WrNets.n)

    # WR-3: the esp32 port raises RuntimeError ("Wifi Unknown Error 0x...")
    # for an unmapped IDF error (no memory in a scan); every WLAN call site
    # caught OSError only -> machine.reset(), five early ones -> REPL
    def rt_err(*a, **k):
        raise RuntimeError("Wifi Unknown Error 0x101")
    names = ("scan", "active", "connect", "disconnect", "status", "ifconfig",
             "config")
    real_w = dict((k, WLAN.__dict__[k]) for k in names)
    real_ctor = sys.modules["network"].WLAN
    w = rv_connect(["hot"], [("hot", -50)])
    crashed = []

    def rt_try(label, fn):
        try:
            fn()
        except Exception as e:
            crashed.append("%s %r" % (label, e))
    for k in names:
        setattr(WLAN, k, rt_err)
    try:
        _clock[0] += gl.PB_KEEPALIVE
        rt_try("keepalive connected", lambda: gl._wf.keepalive_tick(_clock[0]))
        rt_try("wifi_tick connected", gl._wf.wifi_tick)
        gl._wf.wifi["state"] = "sleep"
        rt_try("home_in_range", gl._wf.home_in_range)
        _clock[0] += gl.PB_KEEPALIVE
        rt_try("keepalive asleep", lambda: gl._wf.keepalive_tick(_clock[0]))
        gl._wf.wifi["state"] = "not found"
        gl._wf.wifi["last_check"] = gl._stamp() - gl._wf.wifi["backoff"] // 1000
        rt_try("wifi_tick round", gl._wf.wifi_tick)
        gl._wf.wifi["state"] = "connecting"
        rt_try("wifi_tick connecting", gl._wf.wifi_tick)
        rt_try("wifi_stop", gl._wf.wifi_stop)
        sys.modules["network"].WLAN = rt_err
        gl._wf._pb_w = None
        rt_try("pb_wlan", gl._wf._pb_wlan)
        write_env(rv_td, "SSID=home\nWPA2=x\n")
        gl._wf.wifi_reset()
        rt_try("wifi_start", gl._wf.wifi_start)
    finally:
        for k in names:
            setattr(WLAN, k, real_w[k])
        sys.modules["network"].WLAN = real_ctor
        gl._wf._pb_w = None
    check("WR-3: a RuntimeError from any WLAN call does not escape",
          crashed == [] and gl._wf.wifi["state"] == "error", repr(crashed))

    # R2: WiFi review 2 (hidden home, unlisted networks, "no .env")
    R2_OURS, R2_NEIGH, R2_MESH = b"\x51" * 6, b"\x52" * 6, b"\x53" * 6
    r2_saved = (WLAN.assoc_channel, gl.PB_KEEPALIVE, gl.HOME_APS_FILE,
                gl.free)
    r2_haf = os.path.join(rv_td, "home_aps")
    r2_env = ("SSID=home\nWPA2=pw\nSSID_HIDDEN=1\nSSID2=phone\nWPA2_2=pw2\n"
              "GEO_URL=https://d.example\nAPI_KEY=k\n")

    def r2_boot(env_text, aps, ok):
        reset_wlan()
        WLAN.scan_aps = aps
        WLAN.ok = set(ok)
        write_env(rv_td, env_text)
        gl.LOG_DIR = rv_td
        gl.log_reset()
        gl._wf.wifi_reset()
        gl.up_reset()
        gl._wf.wifi_start()
        return gl._wf.wifi["wlan"]

    def r2_until(cond, secs, step=1000, pulse=False):
        for _ in range(secs * 1000 // step):
            _clock[0] += step
            if pulse:
                gl._wf.keepalive_tick(_clock[0])
            gl._wf.wifi_tick()
            if cond():
                return True
        return False

    try:
        gl.WEB = False
        # R2-1: the link drops between GOT_IP and the next wifi_tick (the
        # first POST), then a hotspot connects: its tick learned a
        # neighbour's blank AP on the hotspot's channel as the hidden home
        w = r2_boot(r2_env, [("", -55, R2_OURS, 6)], ["home"])
        first = (gl._wf.wifi["state"], gl._wf.wifi["ssid"])
        w._status = 0
        w._requested = False
        WLAN.ok = {"phone"}
        WLAN.scan_aps = [("phone", -60, b"\x06" * 6, 11),
                         ("", -62, R2_NEIGH, 11)]
        WLAN.assoc_channel = 11
        _clock[0] += 1000
        gl._wf.wifi_tick()                   # connected -> lost
        lost_learn = gl._wf.wifi.get("learn")
        r2_until(lambda: gl._wf.wifi["state"] == "connected", 120)
        gl._wf.wifi_tick()
        gl._wf.wifi_tick()
        check("R2-1: a drop before the learning tick and a hotspot connect "
              "learn no neighbour's blank AP", first == ("connected", "home")
              and not lost_learn and gl._wf.wifi["ssid"] == "phone"
              and gl._wf.wifi["home_aps"] == [] and not gl._wf.wifi.get("learn"),
              "%r %r %s %r" % (first, lost_learn, gl._wf.wifi["ssid"],
                               gl._wf.wifi["home_aps"]))
        WLAN.assoc_channel = 1

        # R2-1: a wrong BSSID in the list (learned once, or from the file)
        # goes after HOME_AP_MISS hidden-home connects through another one;
        # one the scan shows with a visible SSID goes at once. It stayed in
        # the MRU list (veto, wake) for good
        hid = [{"ssid": "home", "pw": "x", "home": True, "hidden": True,
                "bssid": None, "ip": None},
               {"ssid": "hot", "pw": "y", "home": False, "hidden": False,
                "bssid": None, "ip": None}]
        aps, miss = [R2_NEIGH], {}
        n_miss = gl.HOME_AP_MISS
        hist = []
        for _ in range(n_miss):
            rv_connect(["home"], [("", -50, R2_OURS)],
                       nets=[dict(n) for n in hid])
            gl._wf.wifi["home_aps"], gl._wf.wifi["home_miss"] = aps, miss
            gl._wf.wifi_tick()               # the learning scan
            aps = list(gl._wf.wifi["home_aps"])
            miss = gl._wf.wifi.get("home_miss") or {}
            hist.append(R2_NEIGH in aps)
        rv_connect(["home"], [("", -50, R2_OURS), ("cafe", -70, R2_MESH)],
                   nets=[dict(n) for n in hid])
        gl._wf.wifi["home_aps"] = [R2_OURS, R2_MESH]
        gl._wf.wifi_tick()
        vis = list(gl._wf.wifi["home_aps"])
        check("R2-1: a wrongly learned BSSID does not stick",
              hist == [True] * (n_miss - 1) + [False]
              and aps == [R2_OURS] and vis == [R2_OURS],
              "%r %r %r" % (hist, aps, vis))

        # R2-7: the hidden home's other node (mesh) is not learned yet:
        # still enough to roam home from a hotspot (it was filtered out once
        # one BSSID was learned), not for "home in range"; connected through
        # it, it is learned too. An AP the IDF names with the hidden SSID
        # while connected is taken over a blank one that only fits
        w = rv_connect(["hot"], [("hot", -40)], nets=[dict(n) for n in hid])
        on_hot = gl._wf.wifi["ssid"] == "hot"
        gl._wf.wifi["home_aps"] = [R2_OURS]
        WLAN.scan_aps = [("", -52, R2_MESH), ("hot", -40)]
        WLAN.ok = {"home", "hot"}
        WLAN.connects = []
        gl.st["speed"] = None
        gl._wf.wifi["roam_at"] = gl._stamp() - gl.ROAM_CHECK // 1000
        gl._wf.wifi_tick()
        roamed = [c[0] for c in WLAN.connects][:1] == ["home"]
        r2_until(lambda: gl._wf.wifi["state"] == "connected", 30, step=500)
        gl._wf.wifi_tick()                   # learning scan through the mesh node
        via = list(gl._wf.wifi["home_aps"])
        gl._wf._wifi_off(w, "sleep")
        WLAN.scan_aps = [("", -45, R2_NEIGH)]
        stranger = gl._wf.home_in_range()
        rv_connect(["home"], [("", -50, R2_OURS)],
                   nets=[dict(n) for n in hid])
        WLAN.scan_aps = [("home", -50, R2_MESH), ("", -48, R2_NEIGH)]
        gl._wf.wifi_tick()
        named = list(gl._wf.wifi["home_aps"])
        check("R2-7: an unlearned node of the hidden home is enough to roam "
              "and is learned through its link", on_hot and roamed
              and via == [R2_MESH, R2_OURS] and stranger is False
              and named == [R2_MESH], "%s %s %r %r %r" % (
                  on_hot, roamed, via, stranger, named))

        # R2-14: a failed hidden roam never blames a learned BSSID of ours
        # (one failed try shut our own router out for an hour)
        gl._wf.wifi_reset()
        gl._wf.wifi["nets"] = [dict(n) for n in hid]
        gl._wf.wifi.update(home_aps=[R2_OURS], blank_rssi=-50,
                       blank_bssid=R2_OURS, roaming=True)
        gl._wf._mark_failed(b"home", "test")
        ours_ok = gl._wf.wifi["blank_bad"] == [] and gl._wf._blank_home_ok()
        check("R2-14: a failed hidden roam does not blame a learned BSSID",
              ours_ok, repr(gl._wf.wifi["blank_bad"]))

        # R2-b: a blamed stranger's blank AP is skipped when the scan picks
        # the strongest one (it hid a weaker AP that may be ours)
        gl._wf.wifi_reset()
        gl._wf.wifi["nets"] = [dict(n) for n in hid]
        gl._wf.wifi["blank_bad"] = [(R2_NEIGH, gl._stamp())]
        WLAN.scan_aps = [("", -40, R2_NEIGH), ("", -60, R2_MESH)]
        gl._wf._scan_known(WLAN(0))
        skip = (gl._wf.wifi["blank_bssid"], gl._wf._blank_home_ok())
        check("R2-b: a blamed blank AP is skipped for the strongest one",
              skip == (R2_MESH, True), repr(skip))

        # R2-10: a network the scans do not list (a hotspot that does not
        # beacon yet, a hidden SSID without *_HIDDEN=1) is tried in the first
        # round after a link loss, a wake or an arrival: the round count ran
        # on, so it waited for every UNLISTED_EVERY-th round (~38 min)
        w = rv_connect(["home"], [("home", -50)])
        r0 = gl._wf.wifi["rounds"]
        w._status = 0
        w._requested = False
        WLAN.ok = {"hot"}
        WLAN.scan_aps = [("neighbour", -60, b"\x09" * 6)]
        WLAN.connects = []
        got = r2_until(lambda: gl._wf.wifi["state"] == "connected", 60)
        tried = [c[0] for c in WLAN.connects]
        gl._wf.wifi.update(state="not found", rounds=3)
        gl._wf.wifi_wake()
        woke = gl._wf.wifi["rounds"]
        gl._wf._wifi_off(w, "sleep")
        gl._wf.wifi.update(rounds=3, wake=True)
        gl._wf.wifi_tick()
        slept = gl._wf.wifi["rounds"]
        check("R2-10: the first round after a link loss / wake tries the "
              "unlisted networks", r0 % gl.UNLISTED_EVERY != 0 and got
              and gl._wf.wifi["ssid"] == "hot" and "hot" in tried and woke == 0
              and slept == 1, "%d %s %r %r %r" % (r0, got, tried, woke, slept))

        # R2-13: no GEO_URL/API_KEY ("no .env") with tracks waiting: away,
        # nothing in range, it searched every backoff / hour (34 rounds in
        # 6 h) for an upload that never happens
        gl.PB_KEEPALIVE = 0
        make_trk(os.path.join(rv_td, "20261031_110000.trk"), 3)
        w = r2_boot("SSID=home\nWPA2=pw\n", [("home", -50)], ["home"])
        for _ in range(30):
            _clock[0] += 1000
            gl._wf.wifi_tick()
            gl.upload_tick()
        idle = (gl.up["state"], gl._wf.wifi["state"])
        WLAN.ok, WLAN.scan_aps = set(), []
        r0 = gl._wf.wifi["rounds"]
        for _ in range(6 * 360):
            _clock[0] += 10000
            gl._wf.wifi_tick()
            gl.upload_tick()
        rounds = gl._wf.wifi["rounds"] - r0
        os.remove(os.path.join(rv_td, "20261031_110000.trk"))
        check("R2-13: 'no .env' with tracks waiting: no rounds while away",
              idle == ("no .env", "sleep") and rounds <= 1,
              "%r rounds=%d" % (idle, rounds))

        # R2-6 / R2-e: a hidden home that boots after the board, default
        # scan keep-alive, WEB on: a keep-alive scan cannot see a hidden
        # home whose BSSIDs are not known, so the failed boot round sleeps
        # WIFI_SLEEP (status page down ~1 h). Now it searches on
        gl.WEB, gl.PB_KEEPALIVE = True, 5000

        def r2_late_router(env_text, blank):
            r2_boot(env_text, [], [])
            gl.WEB, gl.PB_KEEPALIVE = True, 5000
            r2_until(lambda: gl._wf.wifi["state"] != "connecting", 60)
            boot = gl._wf.wifi["state"]
            _clock[0] += 60000
            t0 = _clock[0]
            WLAN.ok = {"home"}
            WLAN.scan_aps = [("" if blank else "home", -50, R2_OURS)]
            ok = r2_until(lambda: gl._wf.wifi["state"] == "connected", 900,
                          pulse=True)
            return boot, ((_clock[0] - t0) // 1000 if ok else None)
        hid_env = "SSID=home\nWPA2=pw\nSSID_HIDDEN=1\n"
        boot_h, back_h = r2_late_router(hid_env, True)
        boot_v, back_v = r2_late_router("SSID=home\nWPA2=pw\n", False)
        check("R2-6: a hidden home up after the board is found within "
              "minutes (scan keep-alive, WEB)", boot_h == "not found"
              and back_h is not None and back_h <= 300
              and boot_v == "sleep" and back_v is not None and back_v <= 120,
              "%s %r %s %r" % (boot_h, back_h, boot_v, back_v))

        # R2-a: the learned BSSIDs are kept in HOME_APS_FILE (written when
        # the list changes, not into MIN_FREE) and read at boot, so the
        # keep-alive wake knows the hidden home before it connected once;
        # a damaged file is no error
        gl.HOME_APS_FILE = r2_haf
        if os.path.exists(r2_haf):
            os.remove(r2_haf)
        gl.WEB = False
        rv_connect(["home"], [("", -50, R2_OURS)],
                   nets=[dict(n) for n in hid])
        gl._wf.wifi_tick()
        try:
            with open(r2_haf) as f:
                saved = f.read()
        except OSError:
            saved = None
        rv_connect(["home"], [("", -50, R2_MESH)],
                   nets=[dict(n) for n in hid])
        gl.free = lambda: gl.MIN_FREE - 1
        gl._wf.wifi_tick()
        gl.free = r2_saved[3]
        try:
            with open(r2_haf) as f:
                low = f.read()
        except OSError:
            low = None
        with open(r2_haf, "wb") as f:
            f.write(b"zz\n515151\n\xff\xfe\xfd\nABCDEFabcdef\n515151515151\n"
                    b"515151515151\n")
        r2_boot(hid_env, [], [])
        loaded = list(gl._wf.wifi["home_aps"])
        r2_boot("SSID=home\nWPA2=pw\n", [], [])
        visible = list(gl._wf.wifi["home_aps"])
        os.remove(r2_haf)
        r2_boot(hid_env, [], [])
        none = list(gl._wf.wifi["home_aps"])
        check("R2-a: learned BSSIDs are kept in a file and read at boot",
              saved == "515151515151\n" and low == saved
              and loaded == [b"\xab\xcd\xef\xab\xcd\xef", R2_OURS]
              and visible == [] and none == [],
              "%r %r %r %r %r" % (saved, low, loaded, visible, none))

        # R2-6 / R2-a / R2-e: rebooted with the hidden home's BSSID on file,
        # router up after the board: a keep-alive scan seeing it wakes the
        # radio at once
        with open(r2_haf, "w") as f:
            f.write("515151515151\n")
        boot_f, back_f = r2_late_router(hid_env, True)
        check("R2-6: with the hidden home's BSSID on file a keep-alive scan "
              "wakes the radio", boot_f == "sleep" and back_f is not None
              and back_f <= 60, "%s %r" % (boot_f, back_f))
    finally:
        (WLAN.assoc_channel, gl.PB_KEEPALIVE, gl.HOME_APS_FILE,
         gl.free) = r2_saved
        if os.path.exists(r2_haf):
            os.remove(r2_haf)

    # WR3: WiFi review 3 (WR3-n: the n-th finding of the WiFi section)
    wf_saved = (gl.PB_KEEPALIVE, gl.HOME_APS_FILE, gl.DIAG, builtins.print,
                builtins.open)
    wf_said = []

    def wf_print(*a, **k):
        wf_said.append(" ".join(str(x) for x in a))

    def wf_drop(w, secs, pulse=True):
        """Beacon timeout, the AP gone for good: (rounds, last state)."""
        WLAN.ok, WLAN.scan_aps = set(), []
        w._status = 5
        w._requested = True
        real_br = gl._wf._wifi_begin_round
        n = [0]

        def counted(w):
            n[0] += 1
            return real_br(w)
        gl._wf._wifi_begin_round = counted
        try:
            for _ in range(secs):
                _clock[0] += 1000
                gl._wf.wifi_tick()
                if pulse:
                    gl._wf.keepalive_tick(_clock[0])
        finally:
            gl._wf._wifi_begin_round = real_br
        return n[0], gl._wf.wifi["state"]

    try:
        # WR3-1: a MemoryError in the learning scan's processing (bytes() of
        # every BSSID, the lists; a dense scan at ~15 KB free) or in the
        # HOME_APS_FILE write escaped wifi_tick: run() reset the board
        gl.WEB = False
        w = rv_connect(["home"], [("", -55, b"\x41" * 6), ("hot", -40)],
                       nets=[dict(n) for n in hid_nets])
        conn = gl._wf.wifi["state"] == "connected" and gl._wf.wifi["learn"]
        wf_bytes0 = builtins.bytes

        def wf_bytes(*a):
            if a and isinstance(a[0], (bytes, bytearray)) and len(a[0]) == 6:
                raise MemoryError("memory allocation failed")
            return wf_bytes0(*a)
        wf_err = []
        gl.bytes = wf_bytes
        try:
            gl._wf.wifi_tick()
        except MemoryError as e:
            wf_err.append(("learn", repr(e)))
        finally:
            del gl.bytes
        learn_after = (gl._wf.wifi["learn"], gl._wf.wifi["state"])
        gl.HOME_APS_FILE = os.path.join(rv_td, "wf_home_aps")
        gl._wf.wifi["home_aps"] = [b"\x41" * 6]

        def wf_oom_open(*a, **k):
            raise MemoryError("memory allocation failed")
        builtins.open = wf_oom_open
        try:
            gl._wf._home_aps_save()
        except MemoryError as e:
            wf_err.append(("save", repr(e)))
        finally:
            builtins.open = wf_saved[4]
            gl.HOME_APS_FILE = None
        check("WR3-1: a MemoryError while learning the hidden home's BSSID "
              "(or saving it) is no reset", conn and not wf_err
              and learn_after == (False, "connected"),
              "%r %r %r" % (conn, wf_err, learn_after))

        # WR3-2: on the home link "home in range" still asked for
        # ROAM_MIN_RSSI (-75): at -78 dBm, associated, the veto did not
        # hold and a multipath jump ended the home stay. On the link the
        # bar is SEEN_MIN_RSSI (the one a keep-alive scan wakes it at)
        w = rv_connect(["home"], [("home", -78)])
        on78 = (gl._wf.wifi["state"], gl._wf.home_in_range(),
                gl._wf._home_veto(_clock[0], {}))
        WLAN.scan_aps = [("home", -90)]
        on90 = gl._wf.home_in_range()
        check("WR3-2: on the home link at -78 dBm home is in range (veto); "
              "at -90 it is not", on78 == ("connected", True, True)
              and on90 is False, "%r %r" % (on78, on90))

        # WR3-3: the "no page off home" exit of _web_search was in the scan
        # keep-alive branch only: with KEEPALIVE=0 a hotspot drop (WEB_AWAY off)
        # searched WEB_SEARCH (30 min) on
        gl.WEB, gl.WEB_AWAY = True, False
        wf3 = {}
        for ka in (5000, 0):
            gl.PB_KEEPALIVE = ka
            w = rv_connect(["hot"], [("hot", -50)])
            on_hot = gl._wf.wifi["ssid"] == "hot"
            wf3[ka] = (on_hot,) + wf_drop(w, 10 * 60)
        gl.PB_KEEPALIVE = 0
        w = rv_connect(["home"], [("home", -50)])
        wf3_home = wf_drop(w, 10 * 60)
        gl.PB_KEEPALIVE = 5000
        check("WR3-3: a hotspot drop without WEB_AWAY sleeps, keep-alive or not "
              "(a home drop with none to see it come back still searches)",
              all(v[0] and v[1] <= 1 and v[2] == "sleep"
                  for v in wf3.values())
              and wf3_home[0] >= 2 and wf3_home[1] == "not found",
              "%r %r" % (wf3, wf3_home))

        # WR3-4 / WR3-8: the same SSID twice in .env: the later entry took
        # over the scan match (its password, its home flag). The first one
        # wins, the later one is dropped with a warning; an SSIDn / WPA2_n
        # key the logger does not read and an empty WPA2 next to an SSID
        # are warned about too. Key names only, never a value
        diag_clear()
        gl.DIAG = 60000
        builtins.print = wf_print
        try:
            dup = gl._load_nets({"SSID": "home", "WPA2": "pw-new",
                                 "SSID3": "home", "WPA2_3": "pw-old"})
            dup2 = gl._load_nets({"SSID": "home", "WPA2": "pw-a",
                                  "SSID2": "hot", "WPA2_2": "pw-b",
                                  "SSID3": "hot", "WPA2_3": "pw-c",
                                  "HOME3": "1"})
            said4 = list(wf_said)
            del wf_said[:]
            unk = gl._load_nets({"SSID": "home", "WPA2": "pw-1",
                                 "SSID1": "cafe", "WPA2_1": "pw-secret",
                                 "SSID4": "bar", "WPA2_4": "pw-4",
                                 "SSID_HOME": "1", "SSID2_HIDDEN": "0"})
            said_unk = list(wf_said)
            del wf_said[:]
            opn = gl._load_nets({"SSID": "home", "WPA2": "",
                                 "SSID2": "open"})
            said_open = list(wf_said)
            del wf_said[:]
            gl._load_nets({"SSID": "home", "WPA2": "pw-1", "SSID2": "hot",
                           "WPA2_2": "pw-2", "HOME2": "0"})
            said_ok = list(wf_said)
        finally:
            builtins.print = wf_saved[3]
        wf_diag = "\n".join(diag_lines())
        WLAN.connects = []
        rv_connect([], [("home", -50)], nets=dup)
        tried = [c[1] for c in WLAN.connects]
        out4 = "\n".join(said4)
        check("WR3-4: a duplicate SSID in .env: the first entry wins, the "
              "later one is dropped with a warning (no password)",
              [(n["ssid"], n["pw"], n["home"]) for n in dup]
              == [("home", "pw-new", True)]
              and [(n["ssid"], n["pw"], n["home"]) for n in dup2]
              == [("home", "pw-a", True), ("hot", "pw-b", False)]
              and tried and set(tried) == {"pw-new"}
              and "SSID3" in out4 and "pw-" not in out4
              and "SSID3" in wf_diag and "pw-" not in wf_diag,
              "%r %r %r %r" % (dup, dup2, tried, said4))
        out_unk, out_open = "\n".join(said_unk), "\n".join(said_open)
        check("WR3-8: unknown SSIDn/WPA2_n keys and an empty WPA2 are "
              "warned about by name (no values)",
              len(unk) == 1 and len(opn) == 2
              and all(k in out_unk for k in ("SSID1", "WPA2_1", "SSID4",
                                             "WPA2_4"))
              and "SSID_HOME" not in out_unk
              and "SSID2_HIDDEN" not in out_unk
              and "pw-" not in out_unk and "cafe" not in out_unk
              and "bar" not in out_unk
              and "WPA2 " in out_open + " " and "WPA2_2" not in out_open
              and "home" not in out_open and said_ok == []
              and "SSID4" in wf_diag and "pw-" not in wf_diag,
              "%r %r %r" % (said_unk, said_open, said_ok))

        # WR3-5: _home_seeable was global: a visible home in .env made a
        # dropped hidden home whose BSSID is not learned "seeable", and
        # _web_search stopped (page down 1 h) although no keep-alive scan
        # sees that one come back. It is the dropped network's now
        gl.WEB, gl.WEB_AWAY, gl.PB_KEEPALIVE = True, False, 5000
        mix = [{"ssid": "home", "pw": "x", "home": True, "hidden": False,
                "bssid": None, "ip": None},
               {"ssid": "hid", "pw": "z", "home": True, "hidden": True,
                "bssid": None, "ip": None}]
        w = rv_connect(["hid"], [("", -50, b"\x43" * 6)],
                       nets=[dict(n) for n in mix])
        on_hid = gl._wf.wifi["ssid"] == "hid" and gl._wf.wifi["state"] == "connected"
        gl._wf.wifi["learn"] = False         # (several mesh nodes: none learned)
        gl._wf.wifi["home_aps"] = []
        hid_drop = wf_drop(w, 120)
        w = rv_connect(["home"], [("home", -50)], nets=[dict(n) for n in mix])
        vis_drop = wf_drop(w, 120)
        check("WR3-5: a dropped hidden home (BSSID unknown) searches on "
              "though a visible home is configured",
              on_hid and hid_drop[1] == "not found"
              and gl._wf.wifi["down_home"] is True and vis_drop[1] == "sleep",
              "%r %r %r" % (on_hid, hid_drop, vis_drop))

        # WR3-6: keep-alive scans stepped the rounds' empty-scan count: one
        # empty pulse made a round's own first empty scan (taken as failed:
        # every network tried) the second (a place without APs: nothing)
        gl.WEB, gl.PB_KEEPALIVE = False, 5000
        online(rv_td)
        gl._wf.wifi["nets"] = rv_nets()
        gl._wf.wifi["wlan"] = w = WLAN(0)
        gl._wf.wifi["state"] = "not found"
        WLAN.scan_aps = []
        gl._wf.wifi["pb_at"] = _clock[0] - gl.PB_KEEPALIVE
        gl._wf.keepalive_tick(_clock[0])
        pulsed = (gl._wf.wifi["pb_scans"], gl._wf.wifi["empty"])
        gl._wf.wifi["rounds"] = 1
        w.active(True)
        order = [c["ssid"] for c in gl._wf._candidate_order(w)]
        check("WR3-6: an empty keep-alive scan does not count as the "
              "round's empty scan", pulsed == (1, 0)
              and order == ["home", "hot"], "%r %r" % (pulsed, order))

        # WR3-7: dead state: wifi["pw"] (a second copy of the password in
        # RAM, never read), saw_connecting, tries, pb_conn_at
        w = rv_connect(["home"], [("home", -50)])
        dead = [k for k in ("pw", "saw_connecting", "tries", "pb_conn_at")
                if k in gl._wf.wifi]
        r2_boot("SSID=home\nWPA2=pw-x\n", [("home", -50)], ["home"])
        r2_until(lambda: gl._wf.wifi["state"] == "connected", 30)
        dead += [k for k in ("pw", "saw_connecting", "tries", "pb_conn_at")
                 if k in gl._wf.wifi]
        check("WR3-7: no dead WiFi state (no password copy outside nets)",
              gl._wf.wifi["state"] == "connected" and dead == [], repr(dead))
    finally:
        (gl.PB_KEEPALIVE, gl.HOME_APS_FILE, gl.DIAG, builtins.print,
         builtins.open) = wf_saved
        if hasattr(gl, "bytes"):
            del gl.bytes
finally:
    gl.WEB, gl.WEB_AWAY, WLAN.scan_aps, WLAN.ok, gl.PB_KEEPALIVE = saved_rv
    gl._wf.wifi_reset()


# Logger / stays: findings 4, 5, 6, 12, 24 and the empty-file flush
rv_dir = tempfile.mkdtemp(prefix="gpxlog-rv29-")
gl.LOG_DIR = rv_dir
gl.WEB = False


def rv_gga(t):
    return rv_nmea("GNGGA,%s.00,4730.0000,N,01900.0000,E,1,12,0.9,100.0,M,"
                   "40.0,M,," % t) + b"\r\n"


def rv_rmc(t):
    return rv_nmea("GNRMC,%s.00,A,4730.0000,N,01900.0000,E,0.1,,181026,,,A"
                   % t) + b"\r\n"


# L-4: a second without a date (GGA only, a warm boot) is skipped
sv_reset()
settled()
_uart_rx[:] = []
data = rv_gga("080000")
for t in ("080001", "080002"):
    for _ in range(5):
        data += rv_rmc(t) + rv_gga(t)
data += rv_rmc("080003")
_uart_rx.extend(data)
gl._rcv.read_uart()
crash = None
try:
    gl.log_tick()
except Exception as e:
    crash = e
_l4 = sv_lines()
check("L-4: a queued second without a date is skipped, no crash",
      crash is None and _l4 and all(l.split(",")[4].strip()[:8] == "20261018"
                                    for l in _l4), repr((crash, _l4)))

# L-5: an away stay, home WiFi, no fix for STILL_GAP -> the stay ends
sv_reset()
sv_drift(150)
active0 = sv_active()
for _ in range(40 * 60):
    hb_fix(0, 0, nofix=True)
gl._wf.wifi.update(state="connected", home=True)
for _ in range(60):
    hb_fix(0, 0, nofix=True)
check("L-5: away stay, home without a fix -> the stay ends",
      active0 and not sv_active(), "active=%s" % sv_active())
gl._wf.wifi.update(state="offline", home=False)

# L-5b: the home WiFi coming up just after a stay began (arriving home,
# WiFi not yet connected) is no "home without a fix": the stay began
# with a fix (it had none on record, read as none for STILL_GAP)
sv_reset()
gl._wf.wifi["sleep_home"] = False            # (left over: not a home stay)
hrnd = random.Random(5)
for _ in range(300):
    sv_fix(hrnd.uniform(-8, 8), hrnd.uniform(-8, 8), 1.0)
    if sv_active():
        break
active0, home0 = sv_active(), gl.log["still"]["home"]
gl.st["valid"] = False                   # indoors: no usable second since
gl._wf.wifi.update(state="connected", home=True)
for _ in range(5):
    hb_fix(0, 0, nofix=True, speed=0.0)
kept = sv_active()
for _ in range(gl.STILL_GAP // 1000):
    hb_fix(0, 0, nofix=True, speed=0.0)
check("L-5b: home WiFi just after a stay began keeps the stay",
      active0 and not home0 and kept,
      "active0=%s home0=%s kept=%s" % (active0, home0, kept))
check("L-5b: ... and STILL_GAP without a fix makes it a home stay (the fix "
      "lost at the door), not its end",
      sv_active() and gl.log["still"]["home"],
      "active=%s home=%s" % (sv_active(), gl.log["still"]["home"]))
gl._wf.wifi.update(state="offline", home=False)

# L-5c: 2026-11-28, Fehérvár: an away stay proven at the door (09:27:15Z),
# the fix lost going in, the home WiFi up 2 min later (09:29:18Z): it ended
# as "home without a fix", no stay could begin without a fix, and the
# hourly home anchor never came: no point 10:29-16:13 local. Now a home
# stay with its anchor points; a last fix older than STILL_HOME_FIX (the
# way home without one: a train) still ends it, as L-5
_l5c_hh = gl.HOME_HEARTBEAT
_l5c = []
try:
    gl.HOME_HEARTBEAT = 3600000
    for pre in (60, gl.STILL_HOME_FIX // 1000 - 30,
                gl.STILL_HOME_FIX // 1000 + 30):
        sv_reset()
        gl._wf.wifi["sleep_home"] = False
        hrnd = random.Random(7)
        for _ in range(300):
            sv_fix(hrnd.uniform(-8, 8), hrnd.uniform(-8, 8), 1.0)
            if sv_active():
                break
        a0 = sv_active() and not gl.log["still"]["home"]
        gl.st["valid"] = False
        for _ in range(pre):             # indoors, the WiFi not up yet
            hb_fix(0, 0, nofix=True, speed=0.0)
        gl._wf.wifi.update(state="connected", home=True)
        n0 = len([l for l in sv_lines() if l.split(",")[2] == ""])
        for _ in range(2 * 3600 + 60):
            hb_fix(0, 0, nofix=True, speed=0.0)
        beats = len([l for l in sv_lines() if l.split(",")[2] == ""]) - n0
        _l5c.append((pre, a0, sv_active(), gl.log["still"]["home"], beats))
finally:
    gl.HOME_HEARTBEAT = _l5c_hh
    gl._wf.wifi.update(state="offline", home=False)
check("L-5c: the fix lost at the door, home WiFi 1 or 4.5 min later: a home "
      "stay, an anchor point an hour without a fix",
      [r[1:] for r in _l5c[:2]] == [(True, True, True, 2)] * 2, _l5c)
check("L-5c: ... the last fix 5.5 min before the home WiFi: the stay ends, "
      "no anchor point (the way home without a fix)",
      _l5c[2][1:] == (True, False, False, 0), _l5c)

# L-5d: that flip trusted the fix's age alone. An away stay 2.2 km out,
# its fix lost there and the home WiFi up 2 min later (a car out of an
# underground garage, home without a fix) became a home stay at the old
# place: HOME_HEARTBEAT stamped it 2.2 km from home, and with the home
# WiFi up the veto kept it through every fix at home (no row there). Now
# the anchor must be within HOME_POS_NEAR of a home position learned from
# a home stay (HOME_POS_FILE), else the stay ends as L-5; with none
# learned (a new board) the flip is unconfirmed: the first fix out past
# STILL_EXIT is no GPS jump to veto, the stay departs. The reboot is run()'s
# (wifi_reset, wifi_start with a home network: it loads the positions), and
# a stay proven away that flips home with the WiFi learns there too
# (_still_active: a usable fix near the anchor), as a board does whose home
# stays all begin before the home WiFi is up. The border is HOME_POS_NEAR
# (50 m in a home, 100 m out none), and a position counts only for the home
# network it was learned on: a second home 5.5 km from the one learned, its
# own never learned (a garage, no fix indoors), ended every stay there
_l5d_saved = (gl.HOME_HEARTBEAT, gl._wf.home_in_range,
              getattr(gl, "HOME_POS_FILE", None), gl._wf._wifi_make, gl.CPU_MHZ,
              gl.CPU_MHZ_UPLOAD, gl.DEVICE_ID, gl.HOSTNAME)
_l5d_dir = tempfile.mkdtemp(prefix="gpxlog-l5d-")
_l5d_sec = None
_l5d_hp = os.path.join(_l5d_dir, "home_pos")
_l5d = {}


def _l5d_stay(east, seed, n=300, until=True):
    r = random.Random(seed)
    for _ in range(n):
        sv_fix(east + r.uniform(-8, 8), r.uniform(-8, 8), 1.0)
        if until and sv_active():
            break
    return sv_active()


def _l5d_far():
    return len([l for l in sv_lines()
                if l.split(",")[2] == "" and sv_m(l) > 1000])


def _l5d_anchor_m():
    a = gl.log["still"]["anchor"]
    return None if a is None else gl._dist(47.5, 19.0, a[0], a[1])


try:
    gl.HOME_HEARTBEAT = 3600000
    gl.HOME_POS_FILE = _l5d_hp
    gl._wf._wifi_make = lambda: None         # (wifi_start: no radio)
    for kind in ("learned", "new board", "door", "late", "near", "out",
                 "other home", "same ssid"):
        r = _l5d[kind] = {}
        door = kind in ("door", "near", "out", "other home", "same ssid")
        if kind == "late":               # (its fixes' seconds given back
            _l5d_sec = rv_sec[0]         # after: the times stay in a day)
        if os.path.exists(_l5d_hp):
            os.remove(_l5d_hp)
        sv_reset(home=kind == "learned")
        gl._wf.wifi["sleep_home"] = False
        gl._wf.wifi.update(ssid="h", ssid_key=b"h")  # the selected home link
        if kind in ("learned", "late"):
            # a home stay with fixes, on the home link: its place learned;
            # late: proven away (the WiFi down), the home link up after it,
            # then fixes at home
            r["home"] = _l5d_stay(0, 11) and gl.log["still"]["home"] == (kind == "learned")
            if kind == "late":
                r["unlearned"] = not os.path.exists(_l5d_hp)
                gl._wf.wifi.update(state="connected", home=True)
            _l5d_stay(0, 12, 60, False)
            r["home"] = r["home"] and gl.log["still"]["home"]
            if os.path.exists(_l5d_hp):
                with open(_l5d_hp) as f:
                    r["file"] = [(float(f_[0]), float(f_[1]),
                                  binascii.unhexlify(f_[2])
                                  if len(f_) > 2 else None)
                                 for f_ in (x.split() for x in
                                            f.read().splitlines())]
            gl._wf.wifi_reset()              # the reboot, as run() does it
            gl._wf.wifi_start({"SSID": "h", "WPA2": "pw", "SSID_HOME": "1"})
            r["loaded"] = gl._wf.wifi.get("home_pos") == r.get("file")
            gl._wf.wifi.update(state="offline", home=False)
            for i in range(1, 221):      # out 2.2 km, the WiFi gone
                sv_fix(i * 10.0, 0, 10.0)
            r["left"] = not sv_active()
        elif kind == "other home":       # (another home network's place)
            gl._wf.wifi["home_pos"] = [(47.5 + 5500 * M_LAT, 19.0, b"h2")]
        elif kind == "same ssid":        # (this one's, 5.5 km away)
            gl._wf.wifi["home_pos"] = [(47.5 + 5500 * M_LAT, 19.0, b"h")]
        elif door:
            gl._wf.wifi["home_pos"] = [(47.5, 19.0, b"h")]
        east = {"door": 0, "other home": 0, "same ssid": 0,
                "near": gl.HOME_POS_NEAR - 50,
                "out": gl.HOME_POS_NEAR + 100}.get(kind, 2200)
        r["away"] = _l5d_stay(east, 13) and not gl.log["still"]["home"]
        gl.st["valid"] = False
        for _ in range(60 if door else 120):
            hb_fix(0, 0, nofix=True, speed=0.0)
        gl._wf.wifi.update(state="connected", home=True, ssid_key=b"h")
        gl._wf.home_in_range = lambda fx=None: True
        n0 = _l5d_far()
        b0 = len([l for l in sv_lines() if l.split(",")[2] == ""])
        for _ in range(2 * 3600 + 60 if kind != "new board" else 600):
            hb_fix(0, 0, nofix=True, speed=0.0)
        st = gl.log["still"]
        r["flip"] = (sv_active(), st["home"], st.get("door"))
        r["far"] = _l5d_far() - n0
        r["beats"] = len([l for l in sv_lines() if l.split(",")[2] == ""]) - b0
        if door:
            continue
        _l5d_stay(0, 14, 300, False)     # fixes at home
        m = _l5d_anchor_m()
        r["at"] = (sv_active() and gl.log["still"]["home"]
                   and m is not None and m < 50)
        gl._wf.home_in_range = _l5d_saved[1]
        gl._wf.wifi.update(state="offline", home=False)
        n1 = len(sv_lines())
        for i in range(1, 301):          # and off north, 3 km
            sv_fix(0, i * 10.0, 10.0)
        r["gone"] = not sv_active() or (_l5d_anchor_m() or 0) > 1000
        r["way"] = len([l for l in sv_lines()[n1:]
                        if sv_m(l) > 500 and float(l.split(",")[0]) > 47.5
                        + 400 * M_LAT])
finally:
    (gl.HOME_HEARTBEAT, gl._wf.home_in_range, gl.HOME_POS_FILE, gl._wf._wifi_make,
     gl.CPU_MHZ, gl.CPU_MHZ_UPLOAD, gl.DEVICE_ID, gl.HOSTNAME) = _l5d_saved
    gl._set_freq(gl.CPU_MHZ)
    gl._wf.wifi_reset()
    gl.up_reset()
    gl._wf.wifi.update(state="offline", home=False)
    shutil.rmtree(_l5d_dir, ignore_errors=True)
    if _l5d_sec is not None:
        rv_sec[0] = _l5d_sec
_r = _l5d["learned"]
check("L-5d: a home stay on the home link learns its place (HOME_POS_FILE, "
      "read back by the reboot's wifi_start)",
      _r.get("home") and len(_r.get("file") or ()) == 1
      and gl._dist(47.5, 19.0, *_r["file"][0][:2]) < 20
      and _r["file"][0][2] == b"h" and _r.get("loaded"), _r)
check("L-5d: an away stay 2.2 km from it, its fix lost 2 min before the "
      "home WiFi: it ends, no anchor point out there in 2 h",
      _r.get("left") and _r.get("away")
      and (_r.get("flip") or ())[:2] == (False, False)
      and _r.get("far") == 0, _r)
check("L-5d: ... and the fixes at home make a home stay there, which "
      "departs as any", _r.get("at") and _r.get("gone")
      and _r.get("way", 0) > 100, _r)
_r = _l5d["late"]
check("L-5d: a stay proven away at home, the home WiFi up after it: the flip "
      "home learns the place at a usable fix near the anchor (_still_active), "
      "read back by the reboot's wifi_start; the away stay 2.2 km out then ends",
      _r.get("home") and _r.get("unlearned") and len(_r.get("file") or ()) == 1
      and gl._dist(47.5, 19.0, *_r["file"][0][:2]) < 20 and _r.get("loaded")
      and _r.get("left") and _r.get("away")
      and (_r.get("flip") or ())[:2] == (False, False) and _r.get("far") == 0, _r)
_r = _l5d["new board"]
check("L-5d: no home position learned: the flip is unconfirmed, and the "
      "first fixes at home 2.2 km out depart from it (no veto): a home "
      "stay at home, which departs as any",
      _r.get("away") and _r.get("flip") == (True, True, True)
      and _r.get("at") and _r.get("gone") and _r.get("way", 0) > 100, _r)
_r = _l5d["door"]
check("L-5d: the door within HOME_POS_NEAR of a learned home: a home stay, "
      "confirmed, an anchor point an hour without a fix (L-5c)",
      _r.get("away") and _r.get("flip") == (True, True, False)
      and _r.get("beats") == 2 and _r.get("far") == 0, _r)
check("L-5d: the border is HOME_POS_NEAR: 50 m within it the door flips "
      "confirmed, anchor points an hour; 100 m out of it the stay ends, none",
      _l5d["near"].get("away") and _l5d["near"].get("flip") == (True, True, False)
      and _l5d["near"].get("beats") == 2 and _l5d["out"].get("away")
      and (_l5d["out"].get("flip") or ())[:2] == (False, False)
      and _l5d["out"].get("beats") == 0,
      [_l5d["near"], _l5d["out"]])
_r = _l5d["other home"]
check("L-5d: a position counts only for the home network it was learned on: "
      "at a second home 5.5 km from the one learned (another SSID), its own "
      "never learned, the door flips unconfirmed, anchor points an hour (it "
      "ended: 'home without a fix, 5500 m from home')",
      _r.get("away") and _r.get("flip") == (True, True, True)
      and _r.get("beats") == 2 and _r.get("far") == 0, _r)
_r = _l5d["same ssid"]
check("L-5d: a second home on the same SSID (or the router moved) is told apart "
      "by the SSID alone (no BSSID getter in v1.29): its stay ends as the "
      "garage's, no anchor point, until a home stay there proves its place",
      _r.get("away") and (_r.get("flip") or ())[:2] == (False, False)
      and _r.get("beats") == 0 and _r.get("far") == 0, _r)

# HOME-POS-BOOK: the learned home positions' book-keeping. Each is kept with
# the home network it was learned on; one within HOME_POS_NEAR of a known one
# of its network is that one (none added), first again; a new one first, the
# oldest past HOME_POS_MAX dropped. The order is the file's too: kept in RAM
# only, a reboot read the order they were first learned in back, and one new
# place then dropped the home in use every night (the door flip without a
# fix gone there until a fixed home stay learned it again). The load reads
# HOME_POS_MAX at most
_hb_saved = (gl.HOME_POS_FILE, gl._wf._home_pos_save, list(gl._wf.wifi.get("home_pos") or []),
             gl._wf.wifi.get("ssid_key"), gl.free)
_hb = {}
_hb_dir = tempfile.mkdtemp(prefix="gpxlog-hpbook-")


def _hb_learn(north, ssid=b"h", east=0.0):
    gl._wf.wifi["ssid_key"] = ssid
    gl._wf._home_pos_learn({"anchor": (47.5 + north * M_LAT, 19.0 + east * M_LON),
                        "hp": False})


def _hb_file():
    with open(gl.HOME_POS_FILE) as f:
        return [(round((float(a_) - 47.5) / M_LAT), binascii.unhexlify(c_).decode())
                for a_, b_, c_ in (x.split() for x in f.read().splitlines())]


try:
    gl.HOME_POS_FILE = os.path.join(_hb_dir, "home_pos")
    gl.free = lambda: None
    gl._wf.wifi["home_pos"] = []
    gl._wf._home_pos_ro[0] = False
    _hb_saves = []
    gl._wf._home_pos_save = lambda: (_hb_saves.append(1), _hb_saved[1]())
    for i_ in range(5):                  # 5 places 1 km apart
        _hb_learn(1000 * i_)
    _hb["five"] = (_hb_file(), len(_hb_saves))
    _hb_learn(2000 + gl.HOME_POS_NEAR - 100)   # the third again, 200 m off
    _hb["again"] = (_hb_file(), len(_hb_saves))
    _hb_learn(2000 - 100, east=50)       # ... and again, first already
    _hb["first"] = (_hb_file(), len(_hb_saves), len(gl._wf.wifi["home_pos"]))
    _hb_learn(2000, ssid=b"h2")           # the same place, another network
    _hb["net"] = (_hb_file(), round(gl._wf._home_pos_m((47.5 + 4000 * M_LAT, 19.0), b"h2")),
                  gl._wf._home_pos_m((47.5 + 2000 * M_LAT, 19.0), b"h3"),
                  round(gl._wf._home_pos_m((47.5 + 3500 * M_LAT, 19.0), b"h")))
    _hb["reboot"] = [(round(a_, 6), round(b_, 6), c_) for a_, b_, c_ in gl._wf.wifi["home_pos"]]
    gl._wf._home_pos_load()
    _hb["reboot"] = _hb["reboot"] == [(round(a_, 6), round(b_, 6), c_)
                                      for a_, b_, c_ in gl._wf.wifi["home_pos"]]
    with open(gl.HOME_POS_FILE, "w") as f:
        for i_ in range(6):
            f.write("%.6f 19.000000 68\n" % (47.5 + i_ * 0.01))
    gl._wf._home_pos_load()
    _hb["six"] = [round((p_[0] - 47.5) * 100) for p_ in gl._wf.wifi["home_pos"]]
except Exception as e_:
    _hb["bug"] = repr(e_)
    import traceback
    traceback.print_exc()
finally:
    (gl.HOME_POS_FILE, gl._wf._home_pos_save, gl._wf.wifi["home_pos"], gl._wf.wifi["ssid_key"],
     gl.free) = _hb_saved
    gl._wf._home_pos_ro[0] = False
    shutil.rmtree(_hb_dir, ignore_errors=True)
check("HOME-POS-BOOK: 5 home places 1 km apart: the file the newest first, "
      "HOME_POS_MAX of them, the oldest dropped, one write each",
      "bug" not in _hb and gl.HOME_POS_MAX == 4
      and _hb.get("five") == ([(4000, "h"), (3000, "h"), (2000, "h"), (1000, "h")], 5),
      repr(_hb))
check("HOME-POS-BOOK: a home stay within HOME_POS_NEAR of a known place is that "
      "place, first again, the file rewritten in that order (a reboot read the "
      "old one back); first already, nothing written",
      "bug" not in _hb
      and _hb.get("again") == ([(2000, "h"), (4000, "h"), (3000, "h"), (1000, "h")], 6)
      and _hb.get("first") == ([(2000, "h"), (4000, "h"), (3000, "h"), (1000, "h")], 6, 4),
      repr(_hb))
check("HOME-POS-BOOK: the same place on another home network is its own "
      "position, distances only to its network's; a network none was learned "
      "on has none (None); a "
      "reboot reads them back in that order; a file of 6 reads its first 4",
      "bug" not in _hb
      and _hb.get("net") == ([(2000, "h2"), (2000, "h"), (4000, "h"), (3000, "h")],
                             2000, None, 500)
      and _hb.get("reboot") is True and _hb.get("six") == [0, 1, 2, 3],
      repr(_hb))

# L-6: a drive whose fix is lost: little stays in RAM, and it is written
sv_reset()
for i in range(10 * 60):
    sv_fix(i * 15.0, 0, 54.0)
for _ in range(60):
    hb_fix(0, 0, nofix=True)
in_ram = len(gl.log["batch"])
for _ in range(gl.HOLD_RELEASE // 1000 + 30):
    hb_fix(0, 0, nofix=True)
check("L-6: after a drive at most a window waits in RAM; later written",
      in_ram <= 70 and len(gl.log["batch"]) == 0, "ram=%d then %d"
      % (in_ram, len(gl.log["batch"])))
# L-6b: an open window that has spread out (a drive) holds nothing: before,
# a flush kept up to a whole window of the drive in RAM
sv_reset()
for i in range(10 * 60 + 40):                # 40 s into a window
    sv_fix(i * 15.0, 0, 54.0)
gl.flush(gl._still_hold())
check("L-6b: a flush during a drive leaves little of it in RAM",
      len(gl.log["batch"]) <= 15, "ram=%d" % len(gl.log["batch"]))

# L-12: the heartbeat comes after the queued seconds, in time order
sv_reset()
sv_drift(150)
sl12 = gl.log["still"]
while gl._age(_clock[0] + 1000, sl12["hb_at"]) < gl.STILL_HEARTBEAT - 3000:
    sv_fix(rnd.uniform(-5, 5), rnd.uniform(-5, 5))
gl.log["seq"] = gl.st["seq"]
gl.st["q"] = []
_clock[0] += 12000                       # a 12 s blocking POST
for k in range(10):                      # meanwhile: driving off, queued
    sec = rv_sec[0]
    rv_sec[0] += 1
    gl.st.update(seq=gl.st["seq"] + 1, valid=True, date="2026-10-18",
                 time="%02d:%02d:%02d" % (8 + sec // 3600, sec // 60 % 60,
                                          sec % 60),
                 lat=47.5, lon=19.0 + (160 + 20 * k) * M_LON, alt=100.0,
                 hdop=1.0, std=None, std_at=None, epochs=5, status="A",
                 fixtype=3, pos_at=_clock[0], hdop_at=_clock[0])
    gl.st["q"].append(gl._rcv._snap())
gl.log_tick()
times = [l.split(",")[4].strip() for l in sv_lines()]
check("L-12: no heartbeat before queued seconds (lines in time order)",
      times == sorted(times) and len(set(times)) == len(times),
      repr(times[-12:]))

# L-24: the arrival file could not be closed: the stay still rotates it
sv_reset()
real_close = gl._close_file
gl._close_file = lambda fx=None: False
try:
    sv_drift(150)
finally:
    gl._close_file = real_close
check("L-24: a stay whose arrival close failed gets a file_at",
      sv_active() and gl.log["file"] is not None
      and gl.log["still"]["file_at"] is not None)

# no empty file from a flush with nothing to write
sv_reset()
gl.start_file("20261018_090000")
gl.flush()
check("FLUSH: nothing to write creates no file",
      not os.path.exists(os.path.join(rv_dir, "20261018_090000.trk")))


# Upload / web: findings 10, 11, 13-17 and the upload/web improvements
up_td = tempfile.mkdtemp(prefix="rev29up-")
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"

# U-10: an unreadable oldest track neither blocks the rest nor stays
bad_p = os.path.join(up_td, "20261001_100000.trk")
ok_p = os.path.join(up_td, "20261002_100000.trk")
make_trk(bad_p, 3)
make_trk(ok_p, 3)
real_rb = gl.read_batch


def rb_fail(path, off=0, key=None):
    if path == bad_p:
        raise OSError(5)
    return real_rb(path, off, key)
gl.read_batch = rb_fail
_posts[:] = []
_post_code[0] = 201
try:
    for _ in range(gl.READ_ERR_MAX + 4):
        gl.up["next_at"] = _clock[0]
        for p_ in list(gl.up["hold"]):
            gl.up["hold"][p_] = _clock[0] - 1    # holds over
        gl.upload_tick()
        _clock[0] += 1000
finally:
    gl.read_batch = real_rb
check("U-10: an unreadable track is held, the next uploads, then .err",
      len(_posts) >= 1 and not os.path.exists(ok_p)
      and os.path.exists(bad_p + ".err") and not os.path.exists(bad_p),
      "posts=%d %r" % (len(_posts), os.listdir(up_td)))
for p_ in (bad_p, bad_p + ".err"):      # (a failed check leaves either: a
    if os.path.exists(p_):              # bare remove ended the whole run)
        os.remove(p_)

# UPL-7: the points of a track parked as .err leave up["left"] (counted at
# boot, they were never sent: 'left' stayed above 0 and held the OTA)
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
make_trk(bad_p, 5)
make_trk(ok_p, 3)
gl.up["left"] = gl.count_points()
u7_left0 = gl.up["left"]
gl.read_batch = rb_fail
try:
    for _ in range(gl.READ_ERR_MAX + 4):
        gl.up["next_at"] = _clock[0]
        for p_ in list(gl.up["hold"]):
            gl.up["hold"][p_] = _clock[0] - 1
        gl.upload_tick()
        _clock[0] += 1000
finally:
    gl.read_batch = real_rb
check("UPL-7: a track parked as .err after read errors leaves 'left'",
      u7_left0 == 8 and os.path.exists(bad_p + ".err")
      and not os.path.exists(ok_p) and gl.up["left"] == 0,
      repr((u7_left0, gl.up["left"], os.listdir(up_td))))
for p_ in (bad_p, bad_p + ".err"):
    if os.path.exists(p_):
        os.remove(p_)
# ... and one parked because it cannot be deleted after its last batch
make_trk(ok_p, 3)
gl.up["left"] = gl.count_points()
_rm7 = os.remove
os.remove = lambda path, *a: (_ for _ in ()).throw(OSError(5)) \
    if path == ok_p else _rm7(path, *a)
try:
    for _ in range(gl.READ_ERR_MAX + 1):
        gl.up["hold"] = {}
        pump()
        _clock[0] += 1000
finally:
    os.remove = _rm7
check("UPL-7: a track parked as .err after failed deletes leaves 'left'",
      os.path.exists(ok_p + ".err") and gl.up["left"] == gl.count_points()
      == 0, repr((gl.up["left"], os.listdir(up_td))))
for p_ in (ok_p, ok_p + ".err"):
    if os.path.exists(p_):
        os.remove(p_)

# UPL-4: a 5xx or another answer that is no payload error (404, 403, 3xx)
# for the same batch SRV_ERR_MAX times in a row holds that track, so the
# others go (only a global backoff: files[0] retried for ever, the queue
# blocked)
u4 = []
for code_ in (500, 404):
    online(up_td)
    gl.up["url"], gl.up["key"] = "https://d.example", "k"
    make_trk(bad_p, 3)
    make_trk(ok_p, 4)
    _post_code[0] = code_
    for _ in range(gl.SRV_ERR_MAX):
        pump()
        _clock[0] += 1000
    held4 = bad_p in (gl.up.get("hold") or {})
    _post_code[0] = 201
    _posts[:] = []
    pump()
    u4.append((code_, held4, len(locations()), os.path.exists(bad_p),
               os.path.exists(ok_p)))
    gl.up["hold"] = {}
    pump()
    u4[-1] += (os.path.exists(bad_p),)
check("UPL-4: SRV_ERR_MAX server errors on one batch hold that track, the "
      "next one goes, then the held one",
      u4 == [(500, True, 4, True, False, False),
             (404, True, 4, True, False, False)], repr(u4))

# UPL-SRV: a server-error hold is lifted by a 2xx of another track (the
# server is back: after a 2-minute Dawarich restart the oldest track
# waited BACKOFF_MAX); the same batch failing again is held by a hold no
# 2xx lifts; a payload hold stays through another track's 2xx
c_p = os.path.join(up_td, "20261003_100000.trk")
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
make_trk(bad_p, 3)
make_trk(ok_p, 4)
make_trk(c_p, 2)
_post_code[0] = 502
for _ in range(gl.SRV_ERR_MAX):
    pump()
    _clock[0] += 1000
us = [bad_p in gl.up["hold"]]
_post_code[0] = 201
pump()                                   # ok_p goes: bad_p's hold lifted
us.append((os.path.exists(ok_p), bad_p in gl.up["hold"]))
_post_code[0] = 502
pump()                                   # bad_p's batch fails once more
us.append(bad_p in gl.up["hold"])
_post_code[0] = 201
pump()                                   # c_p goes, bad_p stays held
us.append((os.path.exists(c_p), bad_p in gl.up["hold"]))
gl.up["hold"] = {}
pump()
us.append(os.path.exists(bad_p))
check("UPL-SRV: a 2xx of another track lifts a server-error hold once; the "
      "batch failing again stays held through the next 2xx",
      us == [True, (False, False), True, (False, True), False], repr(us))
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
make_trk(bad_p, 3)
make_trk(ok_p, 4)
gl.up["fail4"] = gl.MAX_GLOBAL_PAYLOAD - 1
_post_code[0] = 422
pump()                                   # "err payload": bad_p held
us2 = [bad_p in gl.up["hold"], gl.up["state"]]
_post_code[0] = 201
pump()
us2 += [os.path.exists(ok_p), bad_p in gl.up["hold"]]
check("UPL-SRV: a payload hold stays through another track's 2xx",
      us2 == [True, "err payload", False, True], repr(us2))
for x_ in (bad_p, c_p, bad_p + ".pos"):
    if os.path.exists(x_):
        os.remove(x_)

# UPL-FAIL4: a 2xx ends a run of payload errors: two 422s, a 201, then a
# 422 still quarantines (without the reset the third one was "err payload",
# its track held BACKOFF_MAX)
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
f4_p = os.path.join(up_td, "20261004_100000.trk")
make_trk(f4_p, 4 * gl.UPLOAD_BATCH + 5)
f4 = []
for code_ in (422, 422, 201, 422):
    _post_code[0] = code_
    pump()
    f4.append((gl.up["state"], gl.up["fail4"]))
_post_code[0] = 201
check("UPL-FAIL4: 422, 422, 201, 422: the last one is quarantined too",
      f4 == [("quarantine", 1), ("quarantine", 2), ("ok", 0),
             ("quarantine", 1)] and pts_in(f4_p + ".bad")
      == 3 * gl.UPLOAD_BATCH, repr((f4, pts_in(f4_p + ".bad"))))
for x_ in (f4_p, f4_p + ".pos", f4_p + ".bad"):
    if os.path.exists(x_):
        os.remove(x_)

# UPL-GATE: right after a quarantine (allow_bad off) the new .bad is not
# sent in the next round (only after a 2xx or at the next boot)
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
g_p = os.path.join(up_td, "20261004_110000.trk")
make_trk(g_p, 3)
_post_code[0] = 422
pump()
g1 = (os.path.exists(g_p), os.path.exists(g_p + ".bad"),
      gl.up["allow_bad"], len(_posts))
_post_code[0] = 201
pump()
g2 = (len(_posts), os.path.exists(g_p + ".bad"))
check("UPL-GATE: a .bad is not retried in the round after its quarantine",
      g1 == (False, True, False, 1) and g2 == (1, True), repr((g1, g2)))
for x_ in (g_p, g_p + ".bad"):
    if os.path.exists(x_):
        os.remove(x_)

# UPL-EOFPOS: the commit at the end of a track takes its .pos with it, not
# up_reset's orphan cleanup at the next boot
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
e_p = os.path.join(up_td, "20261004_120000.trk")
make_trk(e_p, gl.UPLOAD_BATCH + 5)
pump()
e1 = (os.path.exists(e_p), os.path.exists(e_p + ".pos"))
pump()
e2 = (os.path.exists(e_p), os.path.exists(e_p + ".pos"))
check("UPL-EOFPOS: a .pos is there between batches and goes with the last",
      e1 == (True, True) and e2 == (False, False), repr((e1, e2)))
for x_ in (e_p, e_p + ".pos"):
    if os.path.exists(x_):
        os.remove(x_)

# UPL-ERR: a track parked as .err after read errors says so in the diag
# log, so does a rename that fails too (it was a bare pass), and the JSON
# counts .err files (err_files: at boot, and as they are parked)
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
make_trk(bad_p, 3)
diag_clear()
_ue_dg, gl.DIAG = gl.DIAG, 60000
_ue_rn = os.rename
ue = []
gl.read_batch = rb_fail
try:
    os.rename = lambda a_, b_: ((_ for _ in ()).throw(OSError(5))
                                if a_ == bad_p else _ue_rn(a_, b_))
    for _ in range(gl.READ_ERR_MAX):
        gl.up["hold"] = {}
        pump()
    ue.append((os.path.exists(bad_p), gl.up.get("err_files")))
    os.rename = _ue_rn
    for _ in range(gl.READ_ERR_MAX):
        gl.up["hold"] = {}
        pump()
    ue.append((os.path.exists(bad_p + ".err"), gl.up.get("err_files"),
               dict(gl._web_rows()).get("err_files")))
    gl.up_reset()
    ue.append(gl.up.get("err_files"))
finally:
    os.rename = _ue_rn
    gl.read_batch = real_rb
    gl.DIAG = _ue_dg
ue_d = [l for l in diag_lines() if l.startswith("upload: ")]
check("UPL-ERR: parking an unreadable track and failing to are diag lines; "
      "err_files counts the .err files",
      ue == [(True, 0), (True, 1, 1), 1]
      and ue_d == ["upload: %s unreadable, not parked OSError(5)" % bad_p,
                   "upload: %s unreadable, parked as .err" % bad_p],
      repr((ue, ue_d)))
os.remove(bad_p + ".err")
diag_clear()

# UPL-SKIP: one passing MemoryError on a track set up["skip"], cleared only
# by a 2xx: the other track answered 500 for ever (and never held, the
# filtered list was 1 long), the skipped one was never tried again this boot
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
make_trk(bad_p, 3)
make_trk(ok_p, 4)
_sk_reads = []
_sk_boom = [1]


def _sk_rb(path, *a, **k):
    _sk_reads.append(path)
    if path == bad_p and _sk_boom[0]:
        _sk_boom[0] = 0
        raise MemoryError("heap")
    return real_rb(path, *a, **k)


gl.read_batch = _sk_rb
_post_code[0] = 500
try:
    for _ in range(8):
        pump()
        _clock[0] += 1000
    _sk_again = _sk_reads.count(bad_p)
    _post_code[0] = 201
    for _ in range(6):
        gl.up["hold"] = {}
        pump()
        _clock[0] += 1000
finally:
    gl.read_batch = real_rb
    _post_code[0] = 201
check("UPL-SKIP: a track skipped after one MemoryError is tried again while "
      "the other one keeps failing",
      _sk_again > 1 and not os.path.exists(bad_p) and not os.path.exists(ok_p),
      repr((_sk_again, gl.up["skip"], os.listdir(up_td))))

# POS-ERR: a batch with nothing to send whose .pos write fails is a flash
# error, not an unreadable track: READ_ERR_MAX of them must not park it
# (more than UPLOAD_SCAN bytes of them: the batch ends before the end)
pe_p = os.path.join(up_td, "20261002_100000.trk")
pe_n = gl.UPLOAD_SCAN // 30
make_trk(pe_p, pe_n, times=["2026-10-05T00:00:%02dX" % (i % 60)
                            for i in range(pe_n)])
real_wo = gl.write_offset
gl.write_offset = lambda path, off: (_ for _ in ()).throw(OSError(28))
_posts[:] = []
try:
    for _ in range(gl.READ_ERR_MAX + 2):
        gl.up["next_at"] = _clock[0]
        gl.up["hold"] = {}
        gl.upload_tick()
        _clock[0] += 1000
finally:
    gl.write_offset = real_wo
check("POS-ERR: a failing .pos write is 'fs err', the track is not parked",
      os.path.exists(pe_p) and not os.path.exists(pe_p + ".err")
      and gl.up["state"] == "fs err" and not _posts,
      "state %s %r" % (gl.up["state"], os.listdir(up_td)))
for x_ in (pe_p, pe_p + ".err"):
    if os.path.exists(x_):
        os.remove(x_)

# U-14: the quarantine copy lands but the offset write fails: no crash
q_p = os.path.join(up_td, "20261003_100000.trk")
make_trk(q_p, gl.UPLOAD_BATCH + 5)      # not EOF: the .pos is written
_post_code[0] = 422
real_wo = gl.write_offset
gl.write_offset = lambda path, off: (_ for _ in ()).throw(OSError(28))
crash = None
try:
    pump()
except Exception as e:
    crash = e
finally:
    gl.write_offset = real_wo
    _post_code[0] = 201
check("U-14: quarantine with a failing offset write: fs err, no crash",
      crash is None and gl.up["state"] == "fs err", repr(crash))
for n_ in os.listdir(up_td):
    os.remove(os.path.join(up_td, n_))
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"

# U-15: a long .bad drains past MAX_BAD_RETRY good batches in one boot
b_p = os.path.join(up_td, "20261004_100000.trk.bad")
make_trk(b_p, gl.UPLOAD_BATCH * (gl.MAX_BAD_RETRY + 3))
_posts[:] = []
for _ in range(gl.MAX_BAD_RETRY + 6):
    pump()
    _clock[0] += 1000
check("U-15: a .bad keeps draining after MAX_BAD_RETRY good batches",
      len(_posts) >= gl.MAX_BAD_RETRY + 3 and not os.path.exists(b_p),
      "posts=%d" % len(_posts))

# FAIL4-BAD: rejected .bad batches are not in fail4 (reset only by a 2xx):
# a normal track's 422 batch afterwards still goes to quarantine
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
fb_p = os.path.join(up_td, "20261004_110000.trk.bad")
make_trk(fb_p, 3)
_post_code[0] = 422
for _ in range(gl.MAX_GLOBAL_PAYLOAD + 1):
    gl.up["hold"] = {}
    pump()
    _clock[0] += 1000
bad_posts = len(_posts)
fn_p = os.path.join(up_td, "20261004_120000.trk")
make_trk(fn_p, 3)
pump()
_post_code[0] = 201
check("FAIL4-BAD: after rejected .bad batches a normal 422 is quarantined",
      bad_posts == gl.MAX_GLOBAL_PAYLOAD + 1
      and gl.up["state"] == "quarantine" and not os.path.exists(fn_p)
      and pts_in(fn_p + ".bad") == 3,
      "bad posts %d state %s fail4 %r" % (bad_posts, gl.up["state"],
                                          gl.up.get("fail4")))
for n_ in os.listdir(up_td):
    os.remove(os.path.join(up_td, n_))
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"

# POS-BIG: a corrupt, oversized .pos is read bounded (resent from 0), and a
# MemoryError reading it is "low mem" like the other read errors, not an
# exception out of upload_tick (a reset after every WiFi connect)
pb_p = os.path.join(up_td, "20261004_130000.trk")


class _PosSized(object):
    """A .pos whose whole read() does not fit in the heap."""
    def __init__(self, data):
        self.data = data

    def read(self, n=-1):
        if n is None or n < 0 or n > 256:
            raise MemoryError()
        return self.data[:n]

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


pb_mode = ["big"]


def _pb_open(name, mode="r", *a, **k):
    if name == pb_p + ".pos" and mode in ("r", "rb"):
        if pb_mode[0] == "oom":
            raise MemoryError()
        with builtins.open(name, mode) as f_:
            return _PosSized(f_.read())
    return builtins.open(name, mode, *a, **k)


pb_res = []
gl.open = _pb_open
try:
    for mode_ in ("big", "oom"):
        pb_mode[0] = mode_
        make_trk(pb_p, 3)
        with builtins.open(pb_p + ".pos", "w") as f:
            f.write("1" * 100000)
        _posts[:] = []
        gl.up["hold"] = {}
        try:
            pump()
            crash = None
        except MemoryError as e:
            crash = e
        pb_res.append((crash is None, len(locations()), gl.up["state"],
                       os.path.exists(pb_p)))
        _clock[0] += 1000
finally:
    del gl.open
check("POS-BIG: an oversized .pos is read bounded: resent from 0, no crash",
      pb_res[0] == (True, 3, "ok", False), repr(pb_res))
check("POS-BIG: a MemoryError reading the .pos is 'low mem', no crash",
      pb_res[1] == (True, 0, "low mem", True), repr(pb_res))
for n_ in os.listdir(up_td):
    os.remove(os.path.join(up_td, n_))

# POS-EIO: a .pos that is there but unreadable (EIO) is no offset 0: the
# track waits (the newer ones go) instead of resending what is up (and a
# .trb's history twice); after READ_ERR_MAX tries it resends from 0 after all
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
pe1 = os.path.join(up_td, "20261004_180000.trk")
pe2 = os.path.join(up_td, "20261004_190000.trk")
make_trk(pe1, gl.UPLOAD_BATCH * 2)
make_trk(pe2, 3)
pump()                                   # pe1's first batch up, .pos written


def _pe_open(name, mode="r", *a, **k):
    if name == pe1 + ".pos" and mode in ("r", "rb"):
        raise OSError(5)
    return builtins.open(name, mode, *a, **k)


def _pe_sizes():
    return [len(json.loads(p_["data"].decode())["locations"])
            for p_ in _posts]


_posts[:] = []
gl.open = _pe_open
try:
    _clock[0] += 1000
    pump()
    pe_eio = (gl.up["state"], _pe_sizes())
    _clock[0] += 1000
    pump()                               # pe1 held: pe2 goes
    pe_next = (_pe_sizes(), os.path.exists(pe2))
finally:
    del gl.open
_posts[:] = []
gl.up["hold"] = {}
_clock[0] += 1000
pump()                                   # readable again: resumes
pe_back = (_pe_sizes(), locations()[0]["geometry"]["coordinates"][1])
make_trk(pe1, gl.UPLOAD_BATCH * 2)
gl.write_offset(pe1, os.path.getsize(pe1) // 2)
_posts[:] = []
gl.open = _pe_open
try:
    for _ in range(gl.READ_ERR_MAX):
        gl.up["hold"] = {}
        _clock[0] += 1000
        pump()
finally:
    del gl.open
pe_max = _pe_sizes()
check("POS-EIO: an unreadable .pos holds the track, no resend from 0",
      pe_eio == ("fs err", []) and pe_next == ([3], False)
      and pe_back == ([gl.UPLOAD_BATCH],
                      round(52.5 + gl.UPLOAD_BATCH * 0.0001, 6)),
      "%r %r %r" % (pe_eio, pe_next, pe_back))
check("POS-EIO: after READ_ERR_MAX unreadable .pos tries it resends from 0",
      pe_max == [gl.UPLOAD_BATCH], repr(pe_max))
# POS-EIO-COUNT: count_points with that .pos unreadable counted the track
# as 0 waiting points (the OSError caught per file), while it still waits
# and may go up from 0: count it whole
make_trk(pe1, 30)
gl.write_offset(pe1, os.path.getsize(pe1) // 2)
gl.open = _pe_open
try:
    pc_n = gl.count_points()
finally:
    del gl.open
check("POS-EIO-COUNT: an unreadable .pos counts the whole track, not 0",
      pc_n == 30, repr(pc_n))
for n_ in os.listdir(up_td):
    os.remove(os.path.join(up_td, n_))

# UPL-1: a .pos that is not UTF-8 (a damaged flash block) is a corrupt one,
# resent from 0. Read as text it raised UnicodeError (a ValueError) out of
# read_pos, count_points, up_reset and upload_tick: a reset at every boot
online(up_td)
u1_p = os.path.join(up_td, "20261004_200000.trk")
make_trk(u1_p, 5)
with builtins.open(u1_p + ".pos", "wb") as f:
    f.write(b"\xff\xfe 12\n")
u1_res = []
for fn_ in (lambda: gl.read_pos(u1_p), gl.count_points, gl.up_reset):
    try:
        u1_res.append(fn_())
    except Exception as e:
        u1_res.append(type(e).__name__)
u1_left = gl.up.get("left")
gl.up["url"], gl.up["key"] = "https://d.example", "k"
gl._wf.wifi["state"] = "connected"
_posts[:] = []
try:
    pump()
    u1_up = (len(locations()), os.path.exists(u1_p))
except Exception as e:
    u1_up = type(e).__name__
check("UPL-1: a .pos that is not UTF-8 is corrupt: offset 0, counted, "
      "resent, no exception",
      u1_res == [(0, None), 5, None] and u1_left == 5 and u1_up == (5, False),
      repr((u1_res, u1_left, u1_up)))
# any other error counting one track (not only OSError / MemoryError)
# leaves the others counted: it ran in up_reset at boot
make_trk(u1_p, 5)
make_trk(os.path.join(up_td, "20261004_210000.trk"), 7)
real_rp = gl.read_pos
gl.read_pos = lambda p: ((_ for _ in ()).throw(ValueError("x"))
                         if p == u1_p else real_rp(p))
try:
    u1_cnt = gl.count_points()
except Exception as e:
    u1_cnt = type(e).__name__
finally:
    gl.read_pos = real_rp
check("UPL-1: count_points survives any error of one track",
      u1_cnt == 7, repr(u1_cnt))
for n_ in os.listdir(up_td):
    os.remove(os.path.join(up_td, n_))

# HTTP-NOGATE: the IDF block and Python heap margins guard TLS: a plain
# http:// GEO_URL posts with both low, and never reboots for them
online(up_td)
gl.up["url"], gl.up["key"] = "http://192.168.1.139:3000", "k"
hn_p = os.path.join(up_td, "20261004_140000.trk")
make_trk(hn_p, gl.UPLOAD_BATCH * 2)
hn_saved = (gl.idf_heap, gl._idf_info, gl.gc.mem_free)
gl.idf_heap = lambda: (30, 20)
gl._idf_info = lambda: (30 * 1024, 20 * 1024)
gl.gc.mem_free = lambda: 20 * 1024 + 2000
gl._wf.wifi["home"] = True
_resets[:] = []
try:
    for _ in range(3):
        try:
            pump()
        except SystemExit:
            break
        _clock[0] += gl.LOWIDF_WAIT
finally:
    gl.idf_heap, gl._idf_info, gl.gc.mem_free = hn_saved
    gl._wf.wifi["home"] = False
check("HTTP-NOGATE: plain http posts with low IDF and Python heaps, no reboot",
      len(_posts) == 2 and not _resets and not os.path.exists(hn_p),
      "posts %d resets %d state %s" % (len(_posts), len(_resets),
                                       gl.up["state"]))
for n_ in os.listdir(up_td):
    os.remove(os.path.join(up_td, n_))

# LEFT-BAD: points moved into a .bad leave "left" once; uploading the .bad
# later does not take them off again (count_points never counts a .bad)
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
lb1 = os.path.join(up_td, "20261004_150000.trk")
lb2 = os.path.join(up_td, "20261004_160000.trk")
make_trk(lb1, gl.UPLOAD_BATCH * 2)
make_trk(lb2, gl.UPLOAD_BATCH * 2)
gl.up["left"] = gl.count_points()
pump()                                   # lb1's first batch up
_post_code[0] = 422
_clock[0] += 1000
pump()                                   # its second to lb1.bad
_post_code[0] = 201
lb_q = (gl.up["left"], gl.count_points(), os.path.exists(lb1 + ".bad"))
gl.up["hold"] = {lb2: _clock[0] + gl.BACKOFF_MAX // 2}   # the .bad first
gl.up["allow_bad"] = True
for _ in range(3):
    _clock[0] += 1000
    pump()
lb_b = (os.path.exists(lb1 + ".bad"), dict(gl._web_rows())["left"],
        gl.count_points())
check("LEFT-BAD: a quarantined batch leaves 'left' once, not again when "
      "its .bad goes up",
      lb_q == (gl.UPLOAD_BATCH * 2, gl.UPLOAD_BATCH * 2, True)
      and lb_b == (False, gl.UPLOAD_BATCH * 2, gl.UPLOAD_BATCH * 2),
      "%r %r" % (lb_q, lb_b))
for n_ in os.listdir(up_td):
    os.remove(os.path.join(up_td, n_))

# BAD-IO: a .bad copy that fails for another reason than a full .bad (an
# I/O error, the flash reserve) is "fs err", not BAD FULL. BAD-FULL: a full
# .bad is BAD FULL only while that .bad is on flash
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
bi_p = os.path.join(up_td, "20261004_170000.trk")
make_trk(bi_p, 3)


def _bi_open(name, mode="r", *a, **k):
    if name == bi_p + ".bad" and "a" in mode:
        raise OSError(5)
    return builtins.open(name, mode, *a, **k)


def _bi_state():
    return (gl.up["state"], gl._bad_full_left())


_post_code[0] = 422
bi_res = []
gl.open = _bi_open
try:
    pump()
    bi_res.append(_bi_state())
finally:
    del gl.open
real_free_ = gl.free
gl.free = lambda: gl.MIN_FREE // 2       # the .bad's half of the reserve, used up
try:
    gl.up.update(hold={}, fail4=0)
    _clock[0] += 1000
    pump()
    bi_res.append(_bi_state())
finally:
    gl.free = real_free_
with builtins.open(bi_p + ".bad", "wb") as f:
    f.write(b"x" * gl.MAX_BAD_BYTES)
gl.up.update(hold={}, fail4=0)
_clock[0] += 1000
pump()
bf_full = _bi_state()
os.remove(bi_p + ".bad")                 # pulled: the track waits no more
bf_gone = (gl._bad_full_left(), os.path.exists(bi_p))
_post_code[0] = 201
check("BAD-IO: an I/O error or the flash reserve copying to .bad is "
      "'fs err', not BAD FULL",
      bi_res == [("fs err", False)] * 2, repr(bi_res))
check("BAD-FULL: a full .bad is BAD FULL only while that .bad is on flash",
      bf_full == ("bad full", True)
      and bf_gone == (False, True), "%r %r" % (bf_full, bf_gone))
for n_ in os.listdir(up_td):
    os.remove(os.path.join(up_td, n_))
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"

# U-16: at EOF the track goes without writing a .pos first (full flash)
e_p = os.path.join(up_td, "20261005_100000.trk")
make_trk(e_p, 3)
gl.write_offset = lambda path, off: (_ for _ in ()).throw(OSError(28))
try:
    pump()
finally:
    gl.write_offset = real_wo
check("U-16: the last batch deletes the track even if .pos cannot be written",
      not os.path.exists(e_p), repr(os.listdir(up_td)))

# U-17 / U-11: own POST: no redirects, chunked body and polled wait
class RvSock:
    def __init__(self, resp, polls=3):
        self.resp, self.polls, self.out, self.closed = resp, polls, b"", False
        self.rd = 0
        self.timeout = None

    def settimeout(self, t):
        self.timeout = t

    def setblocking(self, b):
        self.blocking = b

    def connect(self, addr):
        self.addr = addr

    def write(self, b):
        b = bytes(b)
        self.out += b
        return len(b)

    def read(self, n=-1):
        """(the answer's first byte; tickets: b"" items in self.early come
        first, each a read that finds no application data)"""
        e = getattr(self, "early", None)
        if e:
            e.pop(0)
            return None
        if self.rd >= len(self.resp) and getattr(self, "fail", None):
            raise self.fail
        n = len(self.resp) - self.rd if n is None or n < 0 else n
        out = self.resp[self.rd:self.rd + n]
        self.rd += len(out)
        return out

    def readline(self, n=-1):
        self.limits = getattr(self, "limits", []) + [n]
        if self.rd >= len(self.resp) and getattr(self, "fail", None):
            raise self.fail                  # reset / closed after the head
        i = self.resp.find(b"\n", self.rd)
        i = len(self.resp) if i < 0 else i + 1
        if n is not None and n >= 0:
            i = min(i, self.rd + n)
        line, self.rd = self.resp[self.rd:i], i
        return line

    def close(self):
        self.closed = True


class RvPoll:
    def __init__(self, sock):
        self.sock = sock

    def register(self, s, ev):
        pass

    def poll(self, ms):
        _clock[0] += ms
        if self.sock.polls > 0:
            self.sock.polls -= 1
            return []
        return [(self.sock, 1)]


class RvTls:
    PROTOCOL_TLS_CLIENT, CERT_NONE, CERT_REQUIRED = 2, 0, 2
    made = []

    class SSLContext:
        def __init__(self, proto):
            self.verify_mode, self.ca = None, None
            RvTls.made.append(self)

        def load_verify_locations(self, cadata, /):   # (as modtls: no keyword)
            self.ca = cadata

        def wrap_socket(self, s, server_hostname=None):
            self.host = server_hostname
            return s


def tls_ctx_reset():
    """Forget the SSLContext made once a boot (tests swap tls and CA_FILE)."""
    c = getattr(gl, "_tls_ctx", None)
    if c:
        c[0] = None


rv_sock = [None]
fake_sockmod = types.ModuleType("socket")
fake_sockmod.SOCK_STREAM = 1
fake_sockmod.getaddrinfo = lambda h, p, a=0, b=0: [(2, 1, 6, "", (h, p))]
fake_sockmod.socket = lambda *a: rv_sock[0]
fake_sel = types.ModuleType("select")
fake_sel.POLLIN = 1
fake_sel.poll = lambda: RvPoll(rv_sock[0])
real_mods = (gl.socket, gl.select, sys.modules.get("tls"))
gl.socket, gl.select = fake_sockmod, fake_sel
sys.modules["tls"] = RvTls
tls_ctx_reset()                          # up_reset() made one with the mock
uart_reads = [0]
real_ru = gl._rcv.read_uart
gl._rcv.read_uart = lambda: uart_reads.__setitem__(0, uart_reads[0] + 1)
try:
    rv_sock[0] = RvSock(b"HTTP/1.1 201 Created\r\nRetry-After: 7\r\n\r\n",
                        polls=3)
    body = b"x" * (gl.HTTP_CHUNK * 3 + 10)
    r = gl._raw_post("https://d.example:8443/sub", body,
                     {"Authorization": "Bearer k"}, 15)
    sent = rv_sock[0].out
    ok_post = (r[0] == 201 and r[1] == b"7"
               and sent.startswith(b"POST /sub HTTP/1.0\r\n"
                                   b"Host: d.example:8443\r\n")
               and b"Content-Length: %d\r\n" % len(body) in sent
               and sent.endswith(body) and rv_sock[0].closed
               and rv_sock[0].addr == ("d.example", 8443)
               and RvTls.made[-1].verify_mode == RvTls.CERT_NONE
               and uart_reads[0] >= 4 + 3)
    rv_sock[0] = RvSock(b"HTTP/1.1 301 Moved\r\nLocation: https://x/\r\n\r\n",
                        polls=0)
    r301 = gl._raw_post("https://d.example", b"{}", {}, 15)
    one_req = rv_sock[0].out.count(b"POST ") == 1
    ca_path = os.path.join(up_td, "ca.der")
    with open(ca_path, "wb") as f:
        f.write(b"\x30\x82der")
    gl.CA_FILE = ca_path
    tls_ctx_reset()                      # the context is made once a boot
    rv_sock[0] = RvSock(b"HTTP/1.1 201 Created\r\n\r\n", polls=0)
    gl._raw_post("https://d.example", b"{}", {}, 15)
    ca_ctx = RvTls.made[-1]
    # TLS-CTX: later POSTs reuse that context, CA_FILE is not read again
    made0 = len(RvTls.made)
    ca_reads = []
    real_open_ = builtins.open

    def _ca_open(name, *a, **k):
        if name == ca_path:
            ca_reads.append(name)
        return real_open_(name, *a, **k)
    builtins.open = _ca_open
    try:
        for _ in range(3):
            rv_sock[0] = RvSock(b"HTTP/1.1 201 Created\r\n\r\n", polls=0)
            gl._raw_post("https://d.example", b"{}", {}, 15)
    finally:
        builtins.open = real_open_
    ctx_reused = (len(RvTls.made) == made0 and not ca_reads
                  and RvTls.made[-1] is ca_ctx)
    # TLS-CTX: a context that failed to be made is made again next time
    tls_ctx_reset()
    real_ctx_cls = RvTls.SSLContext

    class _NoMemCtx(object):
        def __init__(self, proto):
            raise MemoryError("ctx")
    RvTls.SSLContext = _NoMemCtx
    try:
        rv_sock[0] = RvSock(b"HTTP/1.1 201 Created\r\n\r\n", polls=0)
        try:
            gl._raw_post("https://d.example", b"{}", {}, 15)
            ctx_fail = None
        except MemoryError as e:
            ctx_fail = e
    finally:
        RvTls.SSLContext = real_ctx_cls
    rv_sock[0] = RvSock(b"HTTP/1.1 201 Created\r\n\r\n", polls=0)
    r_again = gl._raw_post("https://d.example", b"{}", {}, 15)
    ctx_retry = (ctx_fail is not None and r_again[0] == 201
                 and getattr(gl, "_tls_ctx", [None])[0] is RvTls.made[-1])
    rv_sock[0] = RvSock(b"", polls=10 ** 6)
    t0 = _clock[0]
    try:
        gl._raw_post("https://d.example", b"{}", {}, 15)
        to = None
    except OSError as e:
        to = e
finally:
    gl.socket, gl.select = real_mods[0], real_mods[1]
    if real_mods[2] is None:
        sys.modules.pop("tls", None)
    else:
        sys.modules["tls"] = real_mods[2]
    gl._rcv.read_uart = real_ru
    gl.CA_FILE = "/ca.der"
    tls_ctx_reset()
check("U-11: POST body in chunks, UART read while writing and waiting",
      ok_post, repr(rv_sock[0].out[:80]))
check("U-17: a 301 is returned, not followed (no GET, no Bearer elsewhere)",
      r301[0] == 301 and one_req)
check("TLS: with CA_FILE on flash the server is verified",
      ca_ctx.verify_mode == RvTls.CERT_REQUIRED and ca_ctx.ca == b"\x30\x82der")
check("TLS-CTX: one SSLContext for every POST, CA_FILE read once",
      ctx_reused, "made %d->%d reads %r" % (made0, len(RvTls.made), ca_reads))
check("TLS-CTX: a context that failed to be made is made on the next POST",
      ctx_retry, repr(ctx_fail))
