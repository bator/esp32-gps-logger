# Part 12 of the suite (tests/test_gps_logger.py runs it): see
# tests/suite/README.md. Run in the runner's namespace, in order.

check("OTA-SEEN-EIO: /ota.seen unreadable (not absent) refuses the update, "
      "writes nothing, floors at the build; read again it is the record",
      oe == [("seen err", [], True), ("superseded", []), "1700000300\n"], repr(oe))

# RTC-GPS-OVER-NTP: a fix's Anchor corrects the board clock an NTP answer set
# (NTP is not asked once a fix told the time: a lie stood for the run, every
# verified POST "expired")
rg = []
rg_saved = (list(gl._ntp), gl._rtc_set[0], gl._rtc_ntp[0], gl.st.get("valid"),
            gl.log.get("clock"), RTC.datetime)
try:
    gl.st["valid"] = False
    gl.log["clock"] = None
    RTC.dt, RTC.sets[:] = (2000, 1, 1, 5, 0, 0, 0, 0), []
    gl._rtc_set[0] = False
    s1_ = (_dt.date(2026, 11, 16) - _dt.date(2020, 1, 1)).days * 86400 + 12 * 3600
    gl._ntp[0] = (s1_ + 3 * 365 * 86400, gl._stamp())   # the lie
    gl._rtc_sync(_clock[0])
    gl.log["clock"] = (s1_, gl._stamp())                # a fix, gone again
    gl._rtc_sync(_clock[0])
    gl._rtc_sync(_clock[0])              # (the Anchor's again: nothing)
    rg.append(([t_[:3] for t_ in RTC.sets], gl._rtc_ntp[0]))

    def rg_write_fails(self, t=None):
        if t is not None:
            raise OSError("RTC write failed")
        return rg_saved[5](self)

    gl.log["clock"] = None
    gl._rtc_set[0] = False
    gl._ntp[0] = (s1_ - 1, gl._stamp())  # even just within RTC_DRIFT
    gl._rtc_sync(_clock[0])
    gl.log["clock"] = (s1_, gl._stamp())
    RTC.datetime = rg_write_fails
    gl._rtc_sync(_clock[0])
    rg.append(gl._rtc_ntp[0] is gl._ntp[0])
    RTC.datetime = rg_saved[5]
    gl._rtc_sync(_clock[0])
    rg.append((RTC.dt[4:7], gl._rtc_ntp[0]))
finally:
    gl._ntp[:] = rg_saved[0]
    gl._rtc_set[0], gl._rtc_ntp[0] = rg_saved[1], rg_saved[2]
    gl.st["valid"] = rg_saved[3]
    gl.log["clock"] = rg_saved[4]
    RTC.datetime = rg_saved[5]
check("RTC-GPS-OVER-NTP: a fix's Anchor corrects the clock an NTP answer set, "
      "once", rg[0] == ([(2029, 11, 15), (2026, 11, 16)], None), repr(rg))
check("RTC-GPS-PROVENANCE: GPS replaces even a close NTP time, and a failed "
      "write leaves NTP as the source", rg[1:] == [True, ((12, 0, 0), None)],
      repr(rg))

# ENV-KEY-GUESS: a key with bytes past ASCII is skipped; one that looks like
# WEB_TOKEN or a WPA2 (without them, or with them in its letters' places) is
# that key garbled: the routes closed, its network dropped. Any other closes
# nothing (a "Megjegyzés=" line closed an open home network and the page)
ek = []
ek_saved = (gl.WEB_TOKEN, gl._web_tok_bad[0])
try:
    p_ = os.path.join(_rv_td, "env-key")
    for body_ in (b"SSID=home\nWPA\xd62=secret\n",
                  b"SSID=Cafe\nMegjegyz\xe9s=x\nWEB=1\n",
                  b"SSID=Cafe\n\xc2\xa0WEB_TOKEN=abcdefghij\n",
                  b"SSID=home\nWPA2=secret\n"):
        with open(p_, "wb") as f:
            f.write(body_)
        gl.WEB_TOKEN, gl._web_tok_bad[0] = None, False
        env_ = gl.load_env(p_)
        gl._web_env(env_)
        ek.append((gl._env_partial[0], [n["ssid"] for n in gl._load_nets(env_)],
                   gl._web_tok_bad[0]))
finally:
    gl._env_partial[0] = False
    del gl._env_skipped[:]
    gl.WEB_TOKEN, gl._web_tok_bad[0] = ek_saved
check("ENV-KEY-GUESS: a garbled WPA2 key drops its network, a garbled "
      "WEB_TOKEN key (an NBSP too) closes the routes; another key not ASCII "
      "closes nothing; none marks the read part way",
      ek == [(False, [], False), (False, ["Cafe"], False), (False, ["Cafe"], True),
             (False, ["home"], False)], repr(ek))

# ENV-KEY-AMBIG: "WPA2_" and a bad byte may be WPA2_2 or WPA2_3: both
# networks lose their password (the one read keeps it); before, only WPA2_2
# was marked and SSID3 (a home network) was tried open, nothing said
ea = []
try:
    p_ = os.path.join(_rv_td, "env-ambig")
    with open(p_, "wb") as f:
        f.write(b"SSID=A\nWPA2=a\nSSID2=B\nWPA2_2=b\nSSID3=Office\n"
                b"WPA2_\xb3=pw3\nSSID3_HOME=1\n")
    env_ = gl.load_env(p_)
    ea.append(sorted(gl._env_skipped))
    ea.append([n["ssid"] for n in gl._load_nets(env_)])
finally:
    gl._env_partial[0] = False
    del gl._env_skipped[:]
check("ENV-KEY-AMBIG: a garbled key that fits WPA2_2 and WPA2_3 marks both; "
      "the network whose password was not read is dropped, not tried open",
      ea == [["WPA2_2", "WPA2_3"], ["A", "B"]], repr(ea))
# ENV-KEY-MULTI: a letter turned into a UTF-8 one (two bytes) or U+FFFD
# (three: a UTF-8 editor's mark for a bad ANSI byte) is that key garbled
# (none fitted: the routes stayed open, SSID2 was tried open); a byte in a
# letter's place is that letter, not the key without it (SSID\xb2_HOME is
# SSID2_HOME or SSID3_HOME, not SSID_HOME: network #1 lost its home flag)
em_ = [gl._env_key_guess(k_) for k_ in (
    b"WPA2_\xef\xbf\xbd", b"WEB_T\xc3\x96KEN", b"UPLOAD_UNVERIFIE\xc3\x84",
    b"SSID\xb2_HOME", b"Megjegyz\xc3\xa9s", b"Megjegyz\xe9s", b"\xc3\x89rt\xc3\xa9k")]
check("ENV-KEY-MULTI: two- and three-byte garbles guessed; a replaced letter "
      "is not a dropped one; plain words are no key",
      em_ == [["WPA2_2", "WPA2_3"], ["WEB_TOKEN"], ["UPLOAD_UNVERIFIED"],
              ["SSID2_HOME", "SSID3_HOME"], [], [], []], repr(em_))

# ENV-HOME-CLOSED: the home flag fails closed: a .env read part way, or a
# garbled SSID_HOME/HOME1 line, makes the first network not home (it may
# have been a 0: home by default sent the key over unverified TLS with
# UPLOAD_UNVERIFIED=home on a hotspot); one read is still used
eh = []
try:
    for part_, body_ in ((False, b"SSID=Phone\nWPA2=x\n"),
                         (True, b"SSID=Phone\nWPA2=x\n"),
                         (False, b"SSID=Phone\nWPA2=x\nSSID_HOM\xc5=0\n"),
                         (False, b"SSID=Phone\nWPA2=x\nHOM\xc51=0\n"),
                         (True, b"SSID=Phone\nWPA2=x\nSSID_HOME=1\n"),
                         (False, b"SSID=Phone\nWPA2=x\nSSID_HOME=0 # h\xe1l\xf3zat\n"),
                         (False, b"SSID=Caf\xe9\nWPA2=x\n"),
                         (False, b"SSID=Phone\nWPA2=x\nSSID_HOME=n\n"),
                         (False, b"SSID=Phone\nWPA2=x\nSSID_HOME=0 ; hotspot\n"),
                         (False, b"SSID=Phone\nWPA2=x\nSSID_HOM\xc5=0\nHOME1=1\n"),
                         (False, b"SSID=Home\nWPA2=x\nSSID_HOME=1 # otthoni h\xe1l\xf3zat\n")):
        p_ = os.path.join(_rv_td, "env-home")
        with open(p_, "wb") as f:
            f.write(body_)
        env_ = gl.load_env(p_)
        gl._env_partial[0] = part_
        eh.append([n["home"] for n in gl._load_nets(env_)])
finally:
    gl._env_partial[0] = False
    del gl._env_skipped[:]
check("ENV-HOME-CLOSED: a home flag not read (part way, garbled key, a value "
      "not UTF-8: it was kept as bytes for its SSID prefix, no flag), or one "
      "that is no 1/0 (n, \"0 ; hotspot\"), is not home, its HOME1 alias not "
      "looked past it; a clean file's default, a flag read, an ANSI SSID and "
      "a flag whose comment alone is ANSI are kept",
      eh == [[True], [False], [False], [False], [True], [False], [True], [False],
             [False], [False], [True]], repr(eh))

# ENV-UNV-CLOSED: UPLOAD_UNVERIFIED not read (garbled, not UTF-8, past an I/O
# error) stays 0: the old UPLOAD_AWAY_UNVERIFIED=1 next to it made uploads
# unverified everywhere; read, or the old key alone, as before
eu = []
eu_saved = gl.UPLOAD_UNVERIFIED
try:
    for part_, skip_, env_ in ((False, [], {"UPLOAD_AWAY_UNVERIFIED": "1"}),
                               (False, ["UPLOAD_UNVERIFIED"], {"UPLOAD_AWAY_UNVERIFIED": "1"}),
                               (True, [], {"UPLOAD_AWAY_UNVERIFIED": "1"}),
                               (True, [], {"UPLOAD_UNVERIFIED": "home"})):
        gl.UPLOAD_UNVERIFIED = "0"
        gl._env_partial[0] = part_
        gl._env_skipped[:] = skip_
        gl._up_env(env_)
        eu.append(gl.UPLOAD_UNVERIFIED)
finally:
    gl._env_partial[0] = False
    del gl._env_skipped[:]
    gl.UPLOAD_UNVERIFIED = eu_saved
check("ENV-UNV-CLOSED: UPLOAD_UNVERIFIED not read is 0, the old key not used",
      eu == ["1", "0", "0", "home"], repr(eu))

# WEB-ERRNO-MORE: the names MicroPython's errno lacks (ENFILE: lwIP out of
# sockets) are newlib's numbers, not dropped; a reopened listen socket starts
# its error count anew
wm = []
wm_saved = sys.modules.get("errno")
try:
    import types as _types
    fake_ = _types.ModuleType("errno")
    fake_.EAGAIN, fake_.ECONNABORTED = 11, 113
    sys.modules["errno"] = fake_
    wm.append(gl._errnos("EAGAIN", "EWOULDBLOCK", "ECONNABORTED", "EINTR",
                         "ENFILE", "EMFILE", "ENOSUCH"))
finally:
    if wm_saved is None:                 # (not loaded before: none again)
        sys.modules.pop("errno", None)
    else:
        sys.modules["errno"] = wm_saved
# (a listen socket opened anew: an old one's accept errors are not its own)


class _WmSock(object):
    def setsockopt(self, *a):
        pass

    def bind(self, a):
        pass

    def listen(self, n):
        pass

    def setblocking(self, b):
        pass

    def close(self):
        pass


class _WmMod(object):
    AF_INET, SOCK_STREAM, SOL_SOCKET, SO_REUSEADDR = 2, 1, 1, 2

    @staticmethod
    def socket(*a):
        return _WmSock()

    @staticmethod
    def getaddrinfo(h, p):
        return [(2, 1, 0, "", (h, p))]


wm_s = (gl.socket, gl._web_poller, gl._web_sock, gl._web_poll, gl._web_acc_err[0])
try:
    gl.socket, gl._web_poller = _WmMod, lambda s_: None
    gl._web_sock = None
    gl._web_acc_err[0] = 7
    gl._web_open()
    wm.append((gl._web_sock is not None, gl._web_acc_err[0]))
finally:
    gl.socket, gl._web_poller, gl._web_sock, gl._web_poll = wm_s[:4]
    gl._web_acc_err[0] = wm_s[4]
check("WEB-ERRNO-MORE: EWOULDBLOCK/EINTR/ENFILE/EMFILE by newlib's numbers when "
      "the module lacks them; the count starts anew with a listen socket",
      wm == [(11, 113, 4, 23, 24), (True, 0)] and 23 in gl.WEB_ACCEPT_OK, repr(wm))

# RCV-EPRUN-CAP: a run of fixes past TICKS_CAP (_stamps_old ended its start)
# begins again: the 1 fix/s watch was off for good after a day of fixes
er = []
er_saved = (dict(gr_.st), dict(gr_.ep), len(gr_.st["q"]))
try:
    now_ = time.ticks_ms()
    gr_.st.update(ep_run=None, ep_at=now_ - 500, ep1_n=0, checked=True)
    gr_._ep_new("120000")
    gr_.ep["g"] = [47.5, 19.0, 0.0, 0.0, 1]
    gr_._publish()
    er.append((gr_.st["ep_run"] is not None, gr_.st["ep1_n"]))
finally:
    del gr_.st["q"][er_saved[2]:]
    gr_.st.clear()
    gr_.st.update(er_saved[0])
    gr_.ep.clear()
    gr_.ep.update(er_saved[1])
check("RCV-EPRUN-CAP: a run whose start expired (TICKS_CAP) begins again at the "
      "next second", er == [(True, 1)], repr(er))

# DEPLOY-NO-ANSWER / -PIPE / -REFUSED: a swap whose output never came back
# (the link lost after the renames) is finished, not taken for "nothing
# changed" and reset onto a board without main.py; the trap's echoes to a
# stderr gone (| tee ended by the Ctrl-C) no longer stop it before the reset;
# a preflight that refused says so on the board's word
_dp7 = _slurp(os.path.join(ROOT, "deploy.sh"))
check("DEPLOY-NO-ANSWER: the refusal needs the board's traceback without a "
      "preflight ok; the trap ignores PIPE, runs set +e, times its roll forward "
      "out; the inline roll forward leaves the trap's retry",
      "print('preflight ok')" in _dp7
      and 'grep -qE "^(preflight ok|swapped |removing )"' in _dp7
      and 'grep -q "^Traceback"' in _dp7
      and "trap '' INT TERM HUP PIPE\n    set +e" in _dp7
      and "TMO=(timeout -s KILL 60 bash -c" in _dp7
      and '"$MPREMOTE" connect "$PORT" exec "$(swap_py False)" || exit 1' in _dp7, "")
if shutil.which("bash") and shutil.which("sha256sum"):
    dn = []
    rc, out, err, dev, calls = deploy_run({"FAKE_RENAME_MAX": "1", "FAKE_SWAP_MUTE": "1",
                                           "FAKE_FROZEN": "full"})
    dn.append((rc == 0, "Swap refused" in err, dev_file(dev, "main.py") != b"old main",
               sorted(n for n in os.listdir(dev) if n.endswith(".dpl")),
               dev_logger(dev)[-1:] == ["reset"]))
    rc, out, err, dev, calls = deploy_run({"FAKE_RENAME_MAX": "1", "FAKE_SWAP_KILL": "1",
                                           "FAKE_STDERR_GONE": "1", "FAKE_FROZEN": "full"})
    dn.append((dev_file(dev, "main.py") != b"old main",
               dev_logger(dev)[-1:] == ["reset"]))
    rc, out, err, dev, calls = deploy_run({"FAKE_DPL_GONE": "main.py", "FAKE_FROZEN": "full"})
    dn.append((rc != 0, "Swap refused" in err, dev_file(dev, "main.py") == b"old main"))
    check("DEPLOY-NO-ANSWER: no answer from the swap is finished and reset, not "
          "'refused'; a stderr gone does not stop the trap's reset; a refused "
          "preflight keeps the old install",
          dn == [(True, False, True, [], True), (True, True), (True, True, True)],
          repr(dn))
else:
    skip_check("DEPLOY-NO-ANSWER", "no bash or sha256sum")

# RCV-FAILS-CLEAR: a GST or the rate seen after a FAIL clears it (a stray
# FAIL days later made it "refused" twice, the watch off for good)
fc = []
fc_saved = dict(gr_.st)
try:
    now_ = time.ticks_ms()
    gr_.st.update(checked=False, setup_at=now_ - gr_.GPS_VERIFY - 1,
                  gps_boots=0, set_boots=0, hz1=0, hz5=5, gst_at=now_ - 10,
                  gst_fails=1, gst_nak=False, rate_fails=1, rate_nak=False,
                  extra=0, ok=100, set_ok=0)
    gr_._setup_check(now_)
    fc.append((gr_.st["gst_fails"], gr_.st["rate_fails"]))
finally:
    gr_.st.clear()
    gr_.st.update(fc_saved)
check("RCV-FAILS-CLEAR: a setup whose GST and GPS_HZ came clears the FAILs "
      "before it", fc == [(0, 0)], repr(fc))

# RCV-DATE-RANGE: an RMC date that does not exist ("321126": a flip the
# checksum let through, or a receiver past a week rollover) is no date (it
# was a fix every second of which the logger dropped); a real one is kept
rd_ = []
rd_saved = (dict(gr_.st), dict(gr_.ep), list(gr_._day))
try:
    for dt_ in ("321126", "161126"):
        gr_.reset()
        for k_ in range(3):
            gr_.handle(_nmea("GNRMC,1200%02d.00,A,4730.0000,N,01900.0000,E,0.0,0.0,%s,,,A"
                             % (k_, dt_)).encode())
        rd_.append(gr_.st["date"])
finally:
    gr_.st.clear()
    gr_.st.update(rd_saved[0])
    gr_.ep.clear()
    gr_.ep.update(rd_saved[1])
    gr_._day[:] = rd_saved[2]
check("RCV-DATE-RANGE: an RMC date that does not exist is none, a real one kept",
      rd_ == [None, "2026-11-16"], repr(rd_))

# RCV-DIM-LOST: a fix lost and regained (2D, say) before the next GSA round
# has no fix type its elevation may stand on: no elevation until GSA says;
# the screen keeps the last one (before: the fixtype of the fix before the
# loss gave the regained fix an elevation for up to 5 s)
dm_ = []
dm_saved = (dict(gr_.st), dict(gr_.ep), list(gr_._day))
try:
    gr_.reset()
    gsa_ = _nmea("GNGSA,A,3,01,02,03,04,,,,,,,,,1.5,1.0,1.1,1").encode()

    def _rmc(k_, a_):
        gr_.handle(_nmea("GNRMC,1200%02d.00,%s,4730.0000,N,01900.0000,E,0.0,0.0,161126,,,A"
                         % (k_, a_)).encode())
    _rmc(0, "A")
    gr_.handle(gsa_)
    _rmc(1, "A")
    _rmc(2, "A")
    dm_.append((gr_.st["dim"], gr_._snap()[gr_.F_FIXTYPE]))
    _rmc(3, "V")
    _rmc(4, "V")
    _rmc(5, "A")
    _rmc(6, "A")
    gr_.st["alt"] = 100.0
    dm_.append((gr_.st["dim"], gr_.st["fixtype"], gr_._snap()[gr_.F_FIXTYPE],
                gl._fields(_clock[0])[0], gl._fields(_clock[0], gr_._snap())[0]))
    gr_.handle(gsa_)
    dm_.append((gr_.st["dim"], gl._fields(_clock[0])[0]))
    # no GSA round within its period after the fix came back (1 Hz, the rate
    # refused: 25 s; none set up): unknown again, the elevation written
    _rmc(7, "V")
    _rmc(8, "A")                         # (publishes the fixless second 7)
    gr_.st["dim_at"] = None
    _rmc(9, "A")                         # (the fix back: timed from now, not
    dm_.append((gr_.st["dim"],))         # from the fixless second)
    gr_.st["dim_at"] = time.ticks_ms() - gr_._gsa_wait() - 1
    _rmc(10, "A")
    gr_.st["alt"] = 100.0
    dm_.append((gr_.st["dim"], gl._fields(_clock[0])[0]))
    gr_.handle(gsa_)
    gr_._gps_restarted()                 # (a fix right after it: not the one
    dm_.append((gr_.st["dim"],))         # before it)
finally:
    gr_.st.clear()
    gr_.st.update(dm_saved[0])
    gr_.ep.clear()
    gr_.ep.update(dm_saved[1])
    gr_._day[:] = dm_saved[2]
check("RCV-DIM-LOST: after a second without a fix the elevation waits for the "
      "next GSA round (the screen keeps 3D); a 3D round brings it back",
      dm_ == [(3, 3), (0, 3, 0, "", ""), (3, "100.0"), (0,), (None, "100.0"), (0,)],
      repr(dm_))

# RCV-SETTLE-LOST: a restart found by its lost setup (no banner) re-arms the
# settle rule as a seen restart does (its first minute's drift was a walk)
# (its minute from the restart, the last GST, when the fix held since: from
# the detection, UC_GST_LOST later, the restart's first 30 s were a walk;
# a fix lost since: from the next one; a GST refused once (the receiver
# answered, no restart): no settle rule, no date dropped)
sl_ = []
sl_saved = dict(gr_.st)
try:
    for case_ in ("held", "back", "nofix", "refused", "stray"):
        now_ = time.ticks_ms()
        sa_ = now_ - 600000
        g_ = now_ - gr_.UC_GST_LOST - 1000
        if case_ == "refused":           # (no GST since that setup)
            g_ = sa_ - 1000
        run_ = g_ + 5000 if case_ == "back" else now_ - 300000
        gr_.st.update(fix_first=now_ - 600000, settled=True, gst_said=now_,
                      setup_ok=True, setup_at=sa_, extra=0, dim=3,
                      gst_nak=False, gst_at=g_, rx=now_, rx_back=None,
                      ep_run=run_, ep_at=now_ - (10000 if case_ == "nofix" else 200),
                      date="2026-11-17",
                      gst_fails=1 if case_ in ("refused", "stray") else 0)
        gr_._uc_watch(now_)
        ff_ = gr_.st["fix_first"]
        sl_.append((gr_.st["extra"],
                    "gst" if ff_ == g_ else "run" if ff_ == run_ else
                    None if ff_ is None else "old",
                    gr_.st["settled"], gr_.st["date"], gr_.st["dim"]))
finally:
    gr_.st.clear()
    gr_.st.update(sl_saved)
check("RCV-SETTLE-LOST: a lost setup's settle minute runs from the last GST "
      "when the fix held, from its run's start when it came back after it, "
      "from the next fix with none now; a refusal (no GST since the setup) "
      "re-arms nothing and keeps the date; a stray FAIL with GST after the "
      "setup is a restart; the fix type is not known after a restart",
      sl_ == [(1, "gst", False, None, 0), (1, "run", False, None, 0),
              (1, None, False, None, 0), (1, "old", True, "2026-11-17", 3),
              (1, "gst", False, None, 0)], repr(sl_))

# RCV-FAILS-EARLY: a GST after the setup clears its FAIL count, a second of
# several fixes the rate's (left until _setup_check's verdict, a stray FAIL
# later made it "refused" twice); a FAIL count makes the GSA wait 1 Hz's
fe_ = []
fe_saved = (dict(gr_.st), dict(gr_.ep), list(gr_._day))
try:
    gr_.reset()
    gr_.st.update(setup_at=time.ticks_ms() - 1000, gst_fails=1, rate_fails=1)
    fe_.append(gr_._gsa_wait())
    gr_.handle(_nmea("GNGST,120000.00,1.0,2.0,1.5,30.0,1.2,1.3,2.5").encode())
    fe_.append(gr_.st["gst_fails"])
    for ms_ in ("00", "20", "40"):
        gr_.handle(_nmea("GNGGA,1200%s.%s,4730.0000,N,01900.0000,E,1,20,0.8,100.0,M,40.0,M,,"
                         % ("01", ms_)).encode())
    gr_.handle(_nmea("GNGGA,120002.00,4730.0000,N,01900.0000,E,1,20,0.8,100.0,M,40.0,M,,").encode())
    fe_.append((gr_.st["rate_fails"], gr_._gsa_wait()))
finally:
    gr_.st.clear()
    gr_.st.update(fe_saved[0])
    gr_.ep.clear()
    gr_.ep.update(fe_saved[1])
    gr_._day[:] = fe_saved[2]
check("RCV-FAILS-EARLY: GST after the setup clears gst_fails, a multi-fix "
      "second rate_fails; the GSA wait is 1 Hz's while the rate FAILed",
      fe_ == [(gr_.GSA_EVERY * gr_.GPS_HZ + 2) * 1000, 0,
              (0, (gr_.GSA_EVERY + 2) * 1000)], repr(fe_))

# RCV-BANNER-GLUED: the start-up banner after a sentence the restart cut (no
# CR/LF between) is a restart, not a bad sentence; a sentence after a banner
# on the same line is still read
bg_ = []
bg_saved = (dict(gr_.st), dict(gr_.ep), list(gr_._day))
try:
    gr_.reset()
    b0_, e0_ = gr_.st["gps_boots"], gr_.st["err"]
    gr_.handle(b"$GNGGA,123519.00,4807.038,N,01131.000,E,1,2UC6580 FWVer R3.4.21")
    bg_.append((gr_.st["gps_boots"] - b0_, gr_.st["err"] - e0_))
    ok0_ = gr_.st["ok"]
    gr_.handle(b"FWVer R6.0.0.0Build3700"
               + _nmea("GNRMC,120000.00,A,4730.0000,N,01900.0000,E,0.0,0.0,161126,,,A").encode())
    bg_.append((gr_.st["gps_boots"] - b0_, gr_.st["ok"] - ok0_))
finally:
    gr_.st.clear()
    gr_.st.update(bg_saved[0])
    gr_.ep.clear()
    gr_.ep.update(bg_saved[1])
    gr_._day[:] = bg_saved[2]
check("RCV-BANNER-GLUED: a banner glued to a cut sentence counts a restart, no "
      "bad sentence; a sentence after it is read",
      bg_ == [(1, 0), (2, 1)], repr(bg_))

# NTP-SEEN-ERR: while /ota.seen cannot be read the NTP floor is unknown: no
# answer believed (one between the build and the newest seen passed)
ns = []
ns_saved = (hl.socket, hl.FW_BUILD, dict(hl.ota), hl.OTA_SEEN)
try:
    hl.socket = _NtpMod
    hl.FW_BUILD = hl._days(2026, 11, 1) * 86400
    ns_dir = os.path.join(_rv_td, "seen-eio-hl")
    os.makedirs(ns_dir)
    hl.OTA_SEEN = ns_dir
    hl.ota.pop("seen", None)
    b20_ = (hl._days(2026, 11, 5) - hl.EPOCH_DAYS) * 86400
    ns.append(_nask(_nreply(b20_)))
    hl.OTA_SEEN = None                   # (no record: the build's floor)
    hl.ota.pop("seen", None)
    hl.ota.pop("seen_err", None)
    ns.append(_nask(_nreply(b20_)) == b20_)
finally:
    hl.socket, hl.FW_BUILD, hl.OTA_SEEN = ns_saved[0], ns_saved[1], ns_saved[3]
    hl.ota.clear()
    hl.ota.update(ns_saved[2])
check("NTP-SEEN-ERR: /ota.seen unreadable refuses NTP's answer; readable "
      "(none) it is taken", ns == [None, True], repr(ns))

# DEPLOY-ROLL-CHECK: the roll forward swaps nothing in when a file without
# its .dpl is not the copy (no answer from the swap and a .dpl gone: a mixed
# set, "Deployed", rc 0); the trap's mpremote ignores the signals under
# timeout too
_dp8 = _slurp(os.path.join(ROOT, "deploy.sh"))
if shutil.which("bash") and shutil.which("sha256sum"):
    dr = []
    rc, out, err, dev, calls = deploy_run({"FAKE_RENAME_MAX": "1", "FAKE_SWAP_MUTE": "1",
                                           "FAKE_DPL_GONE": "main.py", "FAKE_FROZEN": "full"})
    dr.append((rc != 0, "Swap FAILED part way" in err, "Deployed" in out,
               dev_file(dev, "main.py") == b"old main",
               [l for l in dev_logger(dev) if l.startswith("reset")]))
    check("DEPLOY-ROLL-CHECK: a roll forward with a file not the copy swaps "
          "nothing more, says FAILED, no reset; the trap's mpremote ignores "
          "INT/TERM/HUP under timeout",
          dr == [(True, True, False, True, [])]
          and "trap \"\" INT TERM HUP; exec \"$@\"" in _dp8
          and "raise OSError('not the copy, not swapped: ' + n)" in _dp8, repr(dr))
else:
    skip_check("DEPLOY-ROLL-CHECK", "no bash or sha256sum")



def deploy_again(dev, env_extra):
    """deploy.sh once more in deploy_run's copy, against the same fake board
    (what it holds after the run before): (rc, stdout, stderr, logger)."""
    work = os.path.dirname(dev)
    for n_ in ("log", "logger", "swap-cut", "swap-muted", "reset-failed", "swap-noexec"):
        try:
            os.remove(os.path.join(work, n_))
        except OSError:
            pass
    env = dict(os.environ, PORT=os.path.join(work, "ttyACM0"), FAKE_DEV=dev,
               FAKE_LOG=os.path.join(work, "log"),
               FAKE_LOGGER=os.path.join(work, "logger"),
               FAKE_SHIM=os.path.join(work, ".venv", "bin", "shim.py"))
    env.update(env_extra)
    r = subprocess.run(["bash", os.path.join(work, "deploy.sh")], env=env,
                       capture_output=True, text=True, timeout=60)
    return r.returncode, r.stdout, r.stderr, dev_logger(dev)


# DEPLOY-CUT-RERUN: a swap that failed part way leaves /deploy.cut; a rerun
# that fails before its own swap resets nothing (before round 9: it reset
# onto the mixed set) but runs the logger again without a reset (round 9 left
# it stopped: the WDT booted the mixed set anyway, and rolled a pending OTA
# back), an OTA pending too; it drops the old .dpl before its free-flash
# count (kept, a nearly full board had no room for the rerun); a marker with
# no swap behind it is no reset either, until a clean deploy clears it
if shutil.which("bash") and shutil.which("sha256sum") and web_min:
    cr = []

    def _cr_dpl(dev_):
        return sorted(n_ for n_ in os.listdir(dev_) if n_.endswith(".dpl"))

    def _cr_lg(lg_):
        return [l_.split(";")[0] for l_ in lg_ if l_.startswith(("reset", "run"))]
    rc, out, err, dev, calls = deploy_run({"FAKE_RENAME_MAX": "0", "FAKE_RENAME_ALL": "1",
                                           "FAKE_FROZEN": "full"})
    cr.append((rc != 0, "Swap FAILED part way" in err,
               os.path.exists(os.path.join(dev, "deploy.cut")), _cr_dpl(dev),
               _cr_lg(dev_logger(dev))))
    rc, out, err, lg = deploy_again(dev, {"FAKE_FREE_BLOCKS": "1", "FAKE_FROZEN": "full"})
    cr.append((rc != 0, "Not enough free flash" in err, "no reset onto a possibly" in err,
               _cr_dpl(dev), _cr_lg(lg)))
    with open(os.path.join(dev, "ota.pending"), "w") as f:
        f.write("1793557995 6b62646\n")
    rc, out, err, lg = deploy_again(dev, {"FAKE_TRUNC": "main.py", "FORCE_PENDING": "1",
                                          "FAKE_FROZEN": "full"})
    cr.append((rc != 0, "Copy check FAILED" in err, _cr_dpl(dev), _cr_lg(lg)))
    os.remove(os.path.join(dev, "ota.pending"))
    rc, out, err, lg = deploy_again(dev, {"FAKE_FROZEN": "full"})
    cr.append((rc, os.path.exists(os.path.join(dev, "deploy.cut")), _cr_dpl(dev),
               dev_file(dev, "main.py") != b"old main", lg[-1:]))
    open(os.path.join(dev, "deploy.cut"), "w").close()   # (left with no swap)
    rc, out, err, lg = deploy_again(dev, {"FAKE_FREE_BLOCKS": "1", "FAKE_FROZEN": "full"})
    cr.append((rc != 0, _cr_lg(lg)))
    # (a stale marker: the trap's roll forward that swapped all in, and a
    # whole swap whose reset failed once, clear it and reset)
    open(os.path.join(dev, "deploy.cut"), "w").close()
    rc, out, err, lg = deploy_again(dev, {"FAKE_RENAME_MAX": "1", "FAKE_SWAP_KILL": "1",
                                          "FAKE_FROZEN": "full"})
    cr.append((os.path.exists(os.path.join(dev, "deploy.cut")), _cr_lg(lg)[-1:]))
    open(os.path.join(dev, "deploy.cut"), "w").close()
    rc, out, err, lg = deploy_again(dev, {"FAKE_RESET_FAIL": "1", "FAKE_FROZEN": "full"})
    cr.append((rc, os.path.exists(os.path.join(dev, "deploy.cut")), _cr_lg(lg)))
    # (the first swap session never ran, no answer: the roll forward makes
    # its own marker and swaps all in; without it the marker's removal
    # failed: "FAILED", the logger stopped, every file in)
    rc, out, err, lg = deploy_again(dev, {"FAKE_SWAP_NOEXEC": "1", "FAKE_FROZEN": "full"})
    cr.append((rc, "Deployed" in out, os.path.exists(os.path.join(dev, "deploy.cut")),
               _cr_lg(lg)[-1:]))
    check("DEPLOY-CUT-RERUN: a swap failed part way leaves /deploy.cut; a rerun "
          "failing before its swap resets nothing but runs the logger again (an "
          "OTA pending too) and drops the old .dpl first; a clean rerun swaps all "
          "in, the marker gone, then resets",
          cr == [(True, True, True, ["main.py.dpl", "web.html.gz.dpl"],
                  ["run import gps_logger"]),
                 (True, True, True, [], ["run import gps_logger"]),
                 (True, True, [], ["run import gps_logger"]),
                 (0, False, [], True, ["reset"]),
                 (True, ["run import gps_logger"]),
                 (False, ["reset"]),
                 (0, False, ["reset"]),
                 (0, True, False, ["reset"])], repr(cr))
else:
    skip_check("DEPLOY-CUT-RERUN", "no bash, sha256sum or web_min")

# DEPLOY-CA-LOCAL: CA_DER is checked before the first board session: a
# missing file or a PEM stops with no mpremote call (before: the logger was
# stopped twice and the board reset for a typo); a DER goes up as /ca.der
if shutil.which("bash") and shutil.which("sha256sum") and web_min:
    ca_ = []
    ca_dir = tempfile.mkdtemp(dir=dp_td)
    pem_ = os.path.join(ca_dir, "ca.pem")
    der_ = os.path.join(ca_dir, "root.der")
    with open(pem_, "w") as f:
        f.write("-----BEGIN CERTIFICATE-----\nMIIB\n-----END CERTIFICATE-----\n")
    der_b = b"\x30\x82\x01\x00" + bytes(range(256))
    with open(der_, "wb") as f:
        f.write(der_b)
    for src_ in (os.path.join(ca_dir, "nonexist.der"), pem_):
        rc, out, err, dev, calls = deploy_run({"CA_DER": src_, "FAKE_FROZEN": "full"})
        ca_.append((rc != 0, calls, dev_logger(dev)))
    rc, out, err, dev, calls = deploy_run({"CA_DER": der_, "FAKE_FROZEN": "full"})
    ca_.append((rc, dev_file(dev, "ca.der") == der_b, dev_logger(dev)[-1:]))
    check("DEPLOY-CA-LOCAL: a missing or PEM CA_DER stops before any board "
          "session; a DER is sent as /ca.der",
          ca_ == [(True, [], []), (True, [], []), (0, True, ["reset"])], repr(ca_))
else:
    skip_check("DEPLOY-CA-LOCAL", "no bash, sha256sum or web_min")

# DEPLOY-SWAP-MPY: deploy.sh's board-side swap runs under the real
# MicroPython (the fake mpremote runs it under CPython only): the first try
# swaps every .dpl in, drops the stale files and its /deploy.cut; the roll
# forward finishes a cut one (a file already in checked against the copy:
# one that is not refuses, nothing more swapped)
if shutil.which("bash") and shutil.which("sha256sum") and mpy_bin:
    sm_ = []
    sm_dir = tempfile.mkdtemp(dir=dp_td)
    sm_lib = os.path.join(sm_dir, "lib")
    sm_src = os.path.join(sm_dir, "src")         # the copy, by its own names
    os.makedirs(sm_lib)
    os.makedirs(sm_src)
    with open(os.path.join(sm_lib, "machine.py"), "w") as f:
        f.write("class RTC:\n    def memory(self, b=None):\n"
                "        open('.rtc', 'wb').write(b)\n")
    for n_, b_ in (("web.html.gz", b"new page"), ("main.py", b"new main")):
        with open(os.path.join(sm_src, n_), "wb") as f:
            f.write(b_)
    sm_gen = os.path.join(sm_dir, "gen.sh")
    with open(sm_gen, "w") as f:
        f.write('set -eu\nFILES="web.html.gz main.py"\nKEEP_TFT=0; RM_MPY=1; SEEN_RESET=1\n'
                'EXPECT=""\nfor f in $FILES; do EXPECT+="$f $(wc -c < "$2/$f") '
                '$(sha256sum "$2/$f" | cut -d" " -f1)"$\'\\n\'; done\n'
                'eval "$(sed -n \'/^swap_py() {/,/^}/p\' "$3")"\nswap_py "$1"\n')

    # (a file system whose rename does not replace: the remove-then-rename
    # fallback; the unix port's rename replaces, the os module overridden)
    sm_lib2 = os.path.join(sm_dir, "lib2")
    os.makedirs(sm_lib2)
    shutil.copy(os.path.join(sm_lib, "machine.py"), sm_lib2)
    with open(os.path.join(sm_lib2, "os.py"), "w") as f:
        f.write("import sys\n_p = sys.path\nsys.path = []\nimport os as _os\n"
                "sys.path = _p\nlistdir, stat, remove = _os.listdir, _os.stat, _os.remove\n"
                "def rename(a, b):\n    if b in _os.listdir():\n"
                "        raise OSError(17)\n    _os.rename(a, b)\n")

    def _sm_case(first_, page_in, lib_=None):
        dev_ = tempfile.mkdtemp(dir=sm_dir)
        for n_, b_ in (("main.py", b"old"), ("web.html", b"old page"),
                       ("ota.seen", b"1"), ("gps_logger.mpy", b"OLD"),
                       ("main.py.dpl", b"new main")):
            with open(os.path.join(dev_, n_), "wb") as f:
                f.write(b_)
        if page_in is None:              # (not swapped yet)
            with open(os.path.join(dev_, "web.html.gz.dpl"), "wb") as f:
                f.write(b"new page")
        else:                            # (swapped before the cut)
            with open(os.path.join(dev_, "web.html.gz"), "wb") as f:
                f.write(page_in)
            open(os.path.join(dev_, "deploy.cut"), "w").close()
        code_ = subprocess.run(["bash", sm_gen, first_, sm_src,
                                os.path.join(ROOT, "deploy.sh")],
                               capture_output=True, text=True).stdout
        r_ = subprocess.run([mpy_bin, "-c", code_], cwd=dev_, capture_output=True,
                            text=True, env=dict(os.environ, MICROPYPATH=lib_ or sm_lib))
        return (r_.returncode,
                [l_ for l_ in r_.stdout.split("\n")
                 if l_.startswith(("preflight", "roll", "swapped", "removing"))],
                sorted(os.listdir(dev_)), dev_file(dev_, "main.py"))
    sm_.append(_sm_case("True", None))
    sm_.append(_sm_case("False", b"new page"))
    sm_.append(_sm_case("False", b"other page"))
    sm_.append(_sm_case("True", None, sm_lib2))
    check("DEPLOY-SWAP-MPY: the swap under MicroPython: every .dpl in, the stale "
          "files and /deploy.cut gone; the roll forward finishes a cut swap, "
          "refuses one whose swapped file is not the copy",
          sm_[0] == (0, ["preflight ok", "swapped web.html.gz", "swapped main.py"],
                     [".rtc", "main.py", "web.html.gz"], b"new main")
          and sm_[1] == (0, ["roll forward ok", "swapped main.py"],
                         [".rtc", "main.py", "web.html.gz"], b"new main")
          and sm_[2][0] != 0 and sm_[2][1] == [] and sm_[2][3] == b"old"
          and "deploy.cut" in sm_[2][2]
          and sm_[3] == (0, ["preflight ok", "swapped web.html.gz", "removing main.py",
                             "swapped main.py"],
                         [".rtc", "main.py", "web.html.gz"], b"new main"), repr(sm_))
else:
    skip_check("DEPLOY-SWAP-MPY", "no bash, sha256sum or MICROPYTHON")

gl.DIAG, gl.DIAG_FILE, gl.DIAG_OLD, gl.free, gl.DIAG_MAX = _rv_saved
diag_clear()
shutil.rmtree(_rv_td, ignore_errors=True)

# VBAT-CUT: the low-voltage cutoff. On 2026-11-28 the cell ran on to 2.83 V,
# then the board power-on booted 42 times in a minute until the charger, each
# boot writing LittleFS at brownout voltage. VBAT_AGAIN measurements in a row
# on the battery (spread up to VBAT_SWING) under VBAT_CUTOFF: the track flushed
# and closed, one diag line, Vext off (held), deep sleep VBAT_WAKE s. At boot
# the same before any write but one diag line; a wake from that sleep still
# under VBAT_CUTOFF + VBAT_RESUME (at most VBAT_RESUME_MAX, under a full cell
# at rest) sleeps again writing nothing. One stray low
# measurement, USB (the swing without a battery, the charger's lift with one)
# and VBAT_CUTOFF=0 never sleep. .env VBAT_CUTOFF: 0 or VBAT_CUT_RANGE.
_vc_ok = (all(hasattr(gl._bat, n_) for n_ in ("_vbat_boot", "_vbat_env"))
          and hasattr(gl, "VBAT_CUTOFF"))
_vc_saved = (gl._diag_write, gl._close_file, gl._wf.wifi_stop, gl.Pin, getattr(gl, "VBAT_CUTOFF", None),
             gl.ENV_FILE, gl._wdt, _reset_cause[0], gl.DIAG, gl.flush)
_vc_m = sys.modules["machine"]
_vc_ev = []                              # what happened, in order


class _VcPin(Pin):
    def __init__(self, n, *a, **k):
        Pin.__init__(self, n, *a, **k)
        if "value" in k:
            _vc_ev.append(("pin", n, k["value"], k.get("hold")))


def _vc_uv(v, swing=False):
    """32 reads: a steady battery at v V, or the charger's swing around it."""
    u = int(v / gl.VBAT_DIV * 1e6)
    if swing:
        return [u - 90000 + (i * 7187) % 180000 for i in range(32)]
    return [u] * 32


def _vc_run_ticks(uv_at, secs, step=1):
    """vbat_tick every step s for secs s; uv_at(t) the reads at t s. -> the
    second it slept at, or None."""
    _vc_ev[:] = []
    _deepsleeps[:] = []
    _vb_reset()
    gl._bat._vb_low[:] = [0]
    t0 = _clock[0]
    for t_ in range(0, secs + 1, step):
        _clock[0] = t0 + t_ * 1000
        _VbAdc.uv = uv_at(t_)
        try:
            gl._bat.vbat_tick(_clock[0])
        except SystemExit:
            return t_
    return None


def _vc_boot(cause, uvs):
    """_vbat_boot at reset cause cause, the reads uvs one measurement each;
    a wake (4) has the cut's state in RTC memory (at VBAT_CUTOFF, the
    cutoff's first sleep), a power-on none. -> whether it slept."""
    _vc_ev[:] = []
    _deepsleeps[:] = []
    _reset_cause[0] = cause
    RTC.mem = (b"0\nvbat %d 2950 0 600 0" % int(gl.VBAT_CUTOFF * 1000 + 0.5)
               if cause == 4 else b"")
    seq_ = list(uvs)
    orig_read = gl._bat._vbat_read

    def _read(*a):                       # (a: _vbat_read's say)
        _VbAdc.uv = seq_.pop(0) if len(seq_) > 1 else seq_[0]
        return orig_read(*a)
    gl._bat._vbat_read = _read
    try:
        gl._bat._vbat_boot(*_vb_boot_args())
        return False
    except SystemExit:
        return True
    finally:
        gl._bat._vbat_read = orig_read
        _reset_cause[0] = 1


vc = {}
def _vc_deepsleep(ms=None):
    _vc_ev.append(("sleep",))
    _deepsleep(ms)


if _vc_ok:
    _vc_m.ADC = _VbAdc
    _vc_m.deepsleep = _vc_deepsleep
    try:
        gl._diag_write = lambda ln: _vc_ev.append(("diag", ln))
        gl._close_file = lambda fx=None: _vc_ev.append(("close",)) or True
        gl._wf.wifi_stop = lambda: _vc_ev.append(("wifi_stop",))
        gl.Pin = _VcPin
        gl.VBAT_CUTOFF = 3.0
        gl.DIAG = 60000
        # running: 3.95 V for 2 min, then 2.95 V (the knee): asleep at the
        # second low measurement, VBAT_CUT_GAP s after the first
        vc["fire_at"] = _vc_run_ticks(lambda t: _vc_uv(3.95 if t < 120 else 2.95), 300)
        vc["fire_ev"] = list(_vc_ev)
        vc["fire_ms"] = list(_deepsleeps)
        # one stray low measurement between good ones: no sleep
        _vc_st = [False]                 # the low one taken: good again

        def _vc_stray(t):
            if gl._bat._vb_low[0]:
                _vc_st[0] = True
            return _vc_uv(2.95 if t >= 60 and not _vc_st[0] else 3.80)
        vc["stray"] = _vc_run_ticks(_vc_stray, 600)
        vc["stray_ev"] = list(_vc_ev)
        vc["stray_seen"] = _vc_st[0]
        # USB without a battery: the charger's swing, its median under the
        # cutoff; USB with one: the charger's lift (4.06 V at rest)
        vc["usb_swing"] = _vc_run_ticks(lambda t: _vc_uv(2.9, True), 600)
        vc["usb_swing_w"] = gl._bat._vb[1]
        vc["usb_cell"] = _vc_run_ticks(lambda t: _vc_uv(4.06), 600)
        # the cutoff off
        gl.VBAT_CUTOFF = 0
        vc["off"] = _vc_run_ticks(lambda t: _vc_uv(2.95), 300)
        vc["off_boot"] = _vc_boot(1, [_vc_uv(2.95)])
        gl.VBAT_CUTOFF = 3.0
        # at boot
        vc["b_pwr"] = (_vc_boot(1, [_vc_uv(2.95)]), list(_vc_ev), list(_deepsleeps))
        vc["b_pwr_ok"] = _vc_boot(1, [_vc_uv(3.20)])
        vc["b_wake"] = (_vc_boot(4, [_vc_uv(3.20)]), list(_vc_ev), list(_deepsleeps))
        vc["b_wake_ok"] = _vc_boot(4, [_vc_uv(3.60)])
        vc["b_stray"] = _vc_boot(1, [_vc_uv(2.95), _vc_uv(3.40)])
        vc["b_usb"] = _vc_boot(1, [_vc_uv(2.9, True)])
        vc["b_usb_wake"] = _vc_boot(4, [_vc_uv(3.2, True)])
        # a wake at the highest .env cutoff: its line stops under a full cell
        # (4.06-4.07 V on USB at rest, 4.08 V on the battery) and boots; under
        # the line it still sleeps
        gl.VBAT_CUTOFF = gl.VBAT_CUT_RANGE[1]
        vc["b_full"] = [_vc_boot(4, [_vc_uv(v_)]) for v_ in (4.06, 4.07, 4.08)]
        vc["b_full_pwr"] = _vc_boot(1, [_vc_uv(4.06)])
        vc["b_full_low"] = _vc_boot(4, [_vc_uv(3.95)])
        gl.VBAT_CUTOFF = 3.0
        del _vc_m.ADC
        vc["b_noadc"] = _vc_boot(1, [_vc_uv(2.95)])
        _vc_m.ADC = _VbAdc
        # run(): a wake still low sleeps before any write (no diag line, no
        # track write), a power-on boot low writes the one line; an invalid
        # .env VBAT_CUTOFF is said only once the battery let it boot
        _vc_env = os.path.join(diag_dir, "vc.env")
        with open(_vc_env, "w") as f_:
            f_.write("VBAT_CUTOFF=9\nDIAG=60\n")
        gl.ENV_FILE = _vc_env
        gl.flush = lambda *a, **k: _vc_ev.append(("flush",))
        for cause_ in (4, 1):
            _vc_ev[:] = []
            _deepsleeps[:] = []
            _reset_cause[0] = cause_
            RTC.mem = b"0\nvbat 3000 2950 0 600 0" if cause_ == 4 else b""
            _VbAdc.uv = _vc_uv(2.95)
            _vb_reset()
            gl._wdt = None
            try:
                gl.run()
                _vc_ev.append(("returned",))
            except SystemExit as e_:
                _vc_ev.append(("exit", str(e_)))
            vc["run%d" % cause_] = (list(_vc_ev), list(_deepsleeps))
        _reset_cause[0] = 1
        # .env
        said_ = []
        gl._diag_write = said_.append
        vc_env = []
        for v_ in ("3.1", "3.20 # margin", "0", "2.5", "4", "abc", "nan", "", None):
            gl.VBAT_CUTOFF = 3.0
            gl._bat._vbat_env({} if v_ is None else {"VBAT_CUTOFF": v_})
            vc_env.append(gl.VBAT_CUTOFF)
        vc["env_said"] = list(said_)
        gl.VBAT_CUTOFF = 0
        gl._bat._vbat_env({"VBAT_CUTOFF": "x"})
        vc["env_off_said"] = said_[-1]
        del said_[:]
        q_ = []
        gl.VBAT_CUTOFF = 3.0
        gl._bat._vbat_env({"VBAT_CUTOFF": "5"}, q_)
        gl._diag_env({"DIAG": "1"}, q_)
        vc["env_quiet"] = (list(said_), q_)
        vc["env"] = vc_env
    except Exception as e_:
        vc["bug"] = repr(e_)
        import traceback
        traceback.print_exc()
    finally:
        if hasattr(_vc_m, "ADC"):
            del _vc_m.ADC
        _vc_m.deepsleep = _deepsleep
        (gl._diag_write, gl._close_file, gl._wf.wifi_stop, gl.Pin, gl.VBAT_CUTOFF,
         gl.ENV_FILE, gl._wdt, _reset_cause[0], gl.DIAG, gl.flush) = _vc_saved
        _vb_reset()
        if hasattr(gl._bat, "_vb_low"):
            gl._bat._vb_low[:] = [0]
_vc_vext = ("pin", gl.HELTEC_VEXT, 0, True)
_vc_wake = gl.VBAT_WAKE * 1000 if _vc_ok else None
check("VBAT-CUT: on the battery under VBAT_CUTOFF twice in a row while running: "
      "the track closed, a status line, one diag line, the radio off, Vext held "
      "off, deep sleep VBAT_WAKE (the second measurement VBAT_CUT_GAP s after the "
      "first)",
      _vc_ok and "bug" not in vc and vc["fire_at"] is not None
      and 120 + gl.VBAT_CUT_GAP <= vc["fire_at"] <= 120 + 30 + gl.VBAT_CUT_GAP
      and vc["fire_ev"][:1] == [("close",)] and vc["fire_ev"][1][0] == "diag"
      and vc["fire_ev"][1][1].startswith("up ")
      and vc["fire_ev"][2:] == [("diag", "battery empty 2.95 V, sleeping"),
                                ("wifi_stop",), _vc_vext, ("sleep",)]
      and vc["fire_ms"] == [_vc_wake],
      repr(vc.get("bug") or (vc.get("fire_at"), vc.get("fire_ev"), vc.get("fire_ms"))))
check("VBAT-CUT: one stray low measurement does not sleep",
      _vc_ok and "bug" not in vc and vc["stray"] is None and vc["stray_seen"]
      and not [e for e in vc["stray_ev"] if e[0] in ("sleep", "diag", "close")],
      repr(vc.get("bug") or (vc.get("stray"), vc.get("stray_ev"))))
check("VBAT-CUT: USB never sleeps: the charger's swing without a battery (its "
      "median under the cutoff), the charger's lift with one, at boot and running; "
      "VBAT_CUTOFF=0 never; no ADC boots",
      _vc_ok and "bug" not in vc and vc["usb_swing"] is None
      and vc["usb_swing_w"] > gl.VBAT_SWING and vc["usb_cell"] is None
      and vc["off"] is None and vc["off_boot"] is False
      and vc["b_usb"] is False and vc["b_usb_wake"] is False and vc["b_noadc"] is False,
      repr(vc.get("bug") or [vc.get(k) for k in ("usb_swing", "usb_swing_w", "usb_cell",
                                                 "off", "off_boot", "b_usb", "b_usb_wake",
                                                 "b_noadc")]))
check("VBAT-CUT: at boot, a power-on under the cutoff writes one line and sleeps "
      "(over it boots); a wake from the cutoff's sleep under it + VBAT_RESUME sleeps "
      "again writing nothing, twice as long (over it boots); one stray low "
      "measurement boots",
      _vc_ok and "bug" not in vc
      and vc["b_pwr"] == (True, [("diag", "battery empty 2.95 V at boot, sleeping"),
                                 _vc_vext, ("sleep",)], [_vc_wake])
      and vc["b_pwr_ok"] is False
      and vc["b_wake"] == (True, [_vc_vext, ("sleep",)], [2 * _vc_wake])
      and vc["b_wake_ok"] is False and vc["b_stray"] is False,
      repr(vc.get("bug") or [vc.get(k) for k in ("b_pwr", "b_pwr_ok", "b_wake",
                                                 "b_wake_ok", "b_stray")]))
check("VBAT-CUT: a wake from the cutoff's sleep at the highest .env cutoff "
      "(VBAT_CUT_RANGE's 3.6 V) boots at a steady 4.06, 4.07 and 4.08 V (a full "
      "cell at rest on USB, on the battery): its line stops at VBAT_RESUME_MAX; "
      "under that it sleeps again",
      _vc_ok and "bug" not in vc and vc["b_full"] == [False, False, False]
      and vc["b_full_pwr"] is False and vc["b_full_low"] is True,
      repr(vc.get("bug") or [vc.get(k) for k in ("b_full", "b_full_pwr", "b_full_low")]))
# the line's constants: the default cutoff's wake line not clipped; every .env
# cutoff's line over the cutoff; VBAT_RESUME_MAX at least 3 of the board's
# 6.5 mV noise sigma under the least a full cell read at rest on USB
# (tests/vbat_charge_2026-11-28.json, before the charger started again)
_vc_rest = []
for r_ in _vh_rows:
    if r_[1] > 4.1:
        break
    _vc_rest.append(r_[1])
_vc_max = getattr(gl, "VBAT_RESUME_MAX", None)
check("VBAT-CUT: VBAT_RESUME_MAX: over VBAT_OCV's 0 % + VBAT_RESUME and "
      "VBAT_CUT_RANGE's top, 20 mV or more under a full cell at rest on USB "
      "(4.06 V, 2026-11-28)",
      _vc_max is not None and len(_vc_rest) == 33 and min(_vc_rest) == 4.06
      and gl.VBAT_OCV[-1] + gl.VBAT_RESUME <= _vc_max
      and gl.VBAT_CUT_RANGE[1] < _vc_max <= min(_vc_rest) - 0.02,
      repr((_vc_max, len(_vc_rest), _vc_rest and min(_vc_rest), gl.VBAT_OCV[-1],
            gl.VBAT_RESUME, gl.VBAT_CUT_RANGE)))
check("VBAT-CUT: run(): a wake still low sleeps before any write (no diag line, no "
      "track write, no .env refusal); a power-on low writes only the battery line; "
      "the import's Vext releases the hold",
      _vc_ok and "bug" not in vc
      and [e for e in vc["run4"][0] if e[0] != "pin"][:1] == [("sleep",)]
      and vc["run4"][1] == [2 * _vc_wake]
      and [e for e in vc["run1"][0] if e[0] != "pin"][:2]
      == [("diag", "battery empty 2.95 V at boot, sleeping"), ("sleep",)]
      and vc["run1"][1] == [_vc_wake],
      repr(vc.get("bug") or (vc.get("run4"), vc.get("run1"))))
check("VBAT-CUT: .env VBAT_CUTOFF: 0 off, VBAT_CUT_RANGE taken, the rest refused "
      "(the default kept, said by key only); before the boot check refusals wait",
      _vc_ok and "bug" not in vc
      and vc["env"] == [3.1, 3.2, 0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0]
      and vc["env_said"] == ["env VBAT_CUTOFF not 0 or 2.9-3.6 V, using 3.00 V"] * 4
      and vc["env_off_said"] == "env VBAT_CUTOFF not 0 or 2.9-3.6 V, using off"
      and vc["env_quiet"] == ([], ["env VBAT_CUTOFF not 0 or 2.9-3.6 V, using 3.00 V",
                                   "env DIAG not 0 or 10-3600 s, using 60 s"]),
      repr(vc.get("bug") or (vc.get("env"), vc.get("env_said"), vc.get("env_off_said"),
                             vc.get("env_quiet"))))

# VBAT-CUT-EXIT: the cutoff's sleep is a deliberate reset as the memory
# reboot, the OTA install and the rollback: a status line right before its
# own (_diag_final), else the next boot's prev_up and end were the last
# regular one's, up to DIAG short. A close that failed was swallowed (False
# or what it raised): only the write's error line, one per WERR_EVERY, and
# nothing of the cutoff or of the lines the sleep loses; now its line says
# so, and a hold release at home that raised (swallowed, no trace). A time
# left's line _vb_say kept goes before it. The real track file and diag
# log, a full flash for the last write.
_vx_ok = hasattr(gl._bat, "_vbat_cut")
_vx_saved = (gl.LOG_DIR, gl._wf.wifi_stop, gl.DIAG, gl._close_file,
             builtins.open, sys.modules["machine"].deepsleep, gl._hold_drop)
_vx_dir = tempfile.mkdtemp(prefix="vcut-")
_vx_bo = builtins.open
vx = {}


def _vx_full(path, mode="r", *a, **k):
    if str(path).endswith(".trb") and (mode[:1] in "wa" or "+" in mode):
        raise OSError(28, "ENOSPC")
    return _vx_bo(path, mode, *a, **k)


def _vx_cut(fail=None, kept=False, rel=None):
    """A track of 30 lines flushed, 50 s on (under DIAG) 40 more in the
    batch, then the cutoff at 2.95 V; fail: 'full' (the flash), or what
    _close_file raises; kept: a time left's line _vb_say kept (the second
    of its kind within VBAT_SAY_GAP); rel: what _hold_drop raises, at home.
    -> (slept, the last 2 diag lines, prev_run's up read back, the uptime at
    the cut, the lines in the file, the file, the last 4 diag lines)."""
    gl.log_reset()
    gl._bat._vb_said.clear()
    gl._bat._vb_said_held[0] = False
    diag_clear()
    gl.start_file("20261128_120000")
    f_ = gl.log["file"]
    for i in range(70):
        ln_ = trk_line(47.5 + i * 1e-4, 19.0, "20261128T12%02d%02dZ" % (i // 60, i % 60))
        gl.log["batch"].append(ln_)
        if i == 29:
            gl.flush()
            gl._diag(_clock[0])          # the last regular status line
            _clock[0] += 50000
    t_ = gl.uptime_s()
    if fail == "full":
        builtins.open = _vx_full
    elif fail is not None:
        def _raise(fx=None):
            raise fail
        gl._close_file = _raise
    if kept:
        gl._bat._vb_say("battery off the top 4.05 V, samples again", t_ - 120, False)
        gl._bat._vb_say("battery off the top 4.00 V, samples again", t_ - 60, False)
    w0_ = dict(gl._wf.wifi)
    if rel is not None:
        gl.log["still"]["last_home"] = True
        gl._wf.wifi.update(state="connected", home=True)

        def _rel(sl, t):
            raise rel
        gl._hold_drop = _rel
    _deepsleeps[:] = []
    try:
        gl._bat._vbat_cut(2.95)
        slept = False
    except SystemExit:
        slept = _deepsleeps == [gl.VBAT_WAKE * 1000]
    finally:
        builtins.open = _vx_bo
        gl._close_file = _vx_saved[3]
        gl._hold_drop = _vx_saved[6]
        gl._wf.wifi.clear()
        gl._wf.wifi.update(w0_)
    lines_ = diag_lines()
    _clock[0] += 600000                  # the wake, a boot
    gl._diag_prev()
    return (slept, lines_[-2:], gl.prev_run["up"], t_,
            pts_in(f_) if os.path.exists(f_) else None, f_, lines_[-4:])


if _vx_ok:
    try:
        gl.LOG_DIR = _vx_dir
        gl._wf.wifi_stop = lambda: None
        gl.DIAG = 60000
        sys.modules["machine"].deepsleep = _deepsleep
        vx["ok"] = _vx_cut()
        vx["ok_file"] = gl.log["file"]
        vx["full"] = _vx_cut("full")
        vx["raise"] = _vx_cut(OSError(5))
        vx["kept"] = _vx_cut(kept=True)
        vx["rel"] = _vx_cut(rel=ValueError("x"))
    except Exception as e_:
        vx["bug"] = repr(e_)
        import traceback
        traceback.print_exc()
    finally:
        (gl.LOG_DIR, gl._wf.wifi_stop, gl.DIAG, gl._close_file,
         builtins.open, sys.modules["machine"].deepsleep, gl._hold_drop) = _vx_saved
        gl.log_reset()
        gl._bat._vb_said.clear()
        gl._bat._vb_said_held[0] = False
        diag_clear()
        shutil.rmtree(_vx_dir, ignore_errors=True)
check("VBAT-CUT-EXIT: the cutoff writes a status line right before its own, "
      "as every deliberate reset: the next boot's prev_up is the cut's uptime, "
      "not the last regular line's 50 s before",
      _vx_ok and "bug" not in vx
      and all(vx[k][0] and vx[k][1][0].startswith("up %d " % vx[k][3])
              and vx[k][1][1].startswith("battery empty 2.95 V, sleeping")
              and vx[k][2] == vx[k][3] for k in ("ok", "full", "raise")),
      repr(vx.get("bug") or [vx.get(k) for k in ("ok", "full", "raise")]))
check("VBAT-CUT-EXIT: a close that went: the line as before, all 70 lines in the "
      "real track file, closed",
      _vx_ok and "bug" not in vx
      and vx["ok"][1][1] == "battery empty 2.95 V, sleeping"
      and vx["ok"][4] == 70 and vx["ok_file"] is None,
      repr(vx.get("bug") or (vx.get("ok"), vx.get("ok_file"))))
check("VBAT-CUT-EXIT: the flash full for the last write (_close_file False): "
      "'close failed' and the 40 lines the sleep loses in the cutoff's line, "
      "the file still the 30 written",
      _vx_ok and "bug" not in vx
      and vx["full"][1][1] == "battery empty 2.95 V, sleeping, close failed, 40 lines lost"
      and vx["full"][4] == 30,
      repr(vx.get("bug") or vx.get("full")))
check("VBAT-CUT-EXIT: a close that raised: what it raised and the lines lost in "
      "the line, no re-raise (the board sleeps all the same)",
      _vx_ok and "bug" not in vx
      and vx["raise"][1][1] == "battery empty 2.95 V, sleeping, close failed %r, "
      "40 lines lost" % (OSError(5),) and vx["raise"][0],
      repr(vx.get("bug") or vx.get("raise")))
check("VBAT-CUT-EXIT: a time left's line _vb_say kept (the second of its kind "
      "within VBAT_SAY_GAP, none after it) is said before the status line, not "
      "lost in the sleep",
      _vx_ok and "bug" not in vx and vx["kept"][0]
      and vx["kept"][6][:2] == ["battery off the top 4.05 V, samples again",
                                "battery off the top 4.00 V, samples again"]
      and vx["kept"][6][2].startswith("up ")
      and vx["kept"][6][3] == "battery empty 2.95 V, sleeping",
      repr(vx.get("bug") or vx.get("kept")))
check("VBAT-CUT-EXIT: the hold's release at home that raised is in the cutoff's "
      "line (it was swallowed, no trace), the hold let go all the same: all 70 "
      "lines written, closed, asleep",
      _vx_ok and "bug" not in vx and vx["rel"][0]
      and vx["rel"][1][1] == "battery empty 2.95 V, sleeping, hold release "
      "failed %r" % (ValueError("x"),)
      and vx["rel"][4] == 70,
      repr(vx.get("bug") or vx.get("rel")))

# VBAT-CUT-HELD: the running cutoff end to end, through the real fixes
# (log_tick), the ADC (_VbAdc at 2.95 V from the cut on), vbat_tick, the real
# flush and close and the track file on disk (VBAT-CUT mocks the close, the
# flush and the radio). A drive, then the board put down: a stay still being
# proven holds its window in RAM (_still_hold), here the drive's last 27 s
# with the drift, and the cut comes before the stay is proven. The close
# kept that in RAM for the sleep, lost (`, 62 lines lost`), the trip's end
# 270 m short; now it goes as HOLD_RELEASE lets it go: away all written, in
# the file the drive was in, closed (its footer last: it uploads after the
# charge), no other file (not an empty one); at home the drift within
# STILL_NEAR of the last fix dropped (`stay drift dropped`), the way in kept
_vd_ok = hasattr(gl._bat, "_vbat_cut") and hasattr(gl._bat, "_vb_low")
_vd_saved = (gl.LOG_DIR, gl._wf.wifi_stop, gl.DIAG, getattr(_vc_m, "ADC", None), RTC.mem)
_vd_dir = tempfile.mkdtemp(prefix="vcut-held-")
_vd_sec = [12 * 3600]
_VD_M = 1 / 111195.0                     # degrees per metre (lat)
vd = {}


def _vd_fix(east, north, speed):
    _clock[0] += 1000
    _vd_sec[0] += 1
    s = _vd_sec[0]
    gl.st.update(valid=True, date="2026-11-28",
                 time="%02d:%02d:%02d" % (s // 3600 % 24, s // 60 % 60, s % 60),
                 lat=47.5 + north * _VD_M, lon=19.0 + east * _VD_M / 0.6755,
                 alt=100.0, pos_at=_clock[0], hdop=1.0, hdop_at=_clock[0],
                 status="A", quality=1, fixtype=3, speed=speed)
    gl.log_tick()


def _vd_run(home):
    """150 s at 36 km/h, 20 s of drift at the stop (3.80 V), then the drift on
    at 2.95 V until the cutoff sleeps; home: on the home WiFi. -> what was
    before the sleeping tick (the batch, _still_hold, the file's points, the
    stay active) and after (the slept tick and ms, the batch, the file, the
    next one on disk, the files, the file's bytes and points, the last
    diag lines)."""
    import random as _vd_random
    _VbAdc.uv = _vc_uv(3.80)
    _vb_reset()
    gl._bat._vb_low[:] = [0]
    gl._bat._vb_kept[:] = [0, None]
    gl._bat._vb_chg[0] = None
    gl._rcv.reset()
    gl.log_reset()
    gl._wf.wifi_reset()
    gl.up_reset()
    gl._wf.wifi.update(state="connected" if home else "offline", home=home)
    gl.st["settled"] = True
    diag_clear()
    for n_ in os.listdir(_vd_dir):
        os.remove(os.path.join(_vd_dir, n_))
    _deepsleeps[:] = []
    rnd_ = _vd_random.Random(1130)
    for i_ in range(150):
        _vd_fix(-1500 + i_ * 10, 0, 36.0)
        gl._bat.vbat_tick(_clock[0])
    for i_ in range(20):
        _vd_fix(rnd_.uniform(-3, 3), rnd_.uniform(-3, 3), 1.0)
        gl._bat.vbat_tick(_clock[0])
    _VbAdc.uv = _vc_uv(2.95)
    r_ = {"file": gl.log["file"]}
    for i_ in range(60):
        _vd_fix(rnd_.uniform(-3, 3), rnd_.uniform(-3, 3), 1.0)
        r_["before"] = (list(gl.log["batch"]), gl._still_hold(),
                        pts_in(r_["file"]) if os.path.exists(r_["file"]) else 0,
                        gl.log["still"]["active"])
        try:
            gl._bat.vbat_tick(_clock[0])
        except SystemExit:
            r_["slept"] = (i_, list(_deepsleeps))
            break
    f_ = gl.log["file"]
    r_["after"] = (list(gl.log["batch"]), f_, f_ is not None and os.path.exists(f_))
    r_["disk"] = sorted(os.listdir(_vd_dir))
    with builtins.open(r_["file"], "rb") as fh_:
        r_["raw"] = fh_.read()
    r_["pts"] = pts_in(r_["file"])
    r_["diag"] = diag_lines()[-3:]
    return r_


if _vd_ok:
    try:
        gl.LOG_DIR = _vd_dir
        gl._wf.wifi_stop = lambda: None
        gl.DIAG = 60000
        _vc_m.ADC = _VbAdc
        vd["away"] = _vd_run(False)
        vd["home"] = _vd_run(True)
    except Exception as e_:
        vd["bug"] = repr(e_)
        import traceback
        traceback.print_exc()
    finally:
        gl.LOG_DIR, gl._wf.wifi_stop, gl.DIAG, _a, RTC.mem = _vd_saved
        if _a is None:
            if hasattr(_vc_m, "ADC"):
                del _vc_m.ADC
        else:
            _vc_m.ADC = _a
        _vb_reset()
        gl._bat._vb_low[:] = [0]
        gl._rcv.reset()
        gl.log_reset()
        gl._wf.wifi_reset()
        gl.up_reset()
        diag_clear()
        _deepsleeps[:] = []
        shutil.rmtree(_vd_dir, ignore_errors=True)


def _vd_split(r):
    """The batch before the sleeping tick: (held, before the hold, the held
    ones over STILL_NEAR from the last fix: the way in)."""
    b_, h_ = (r.get("before") or ([], None))[:2]
    held_ = [ln_ for ln_ in b_ if h_ is not None and ln_[-17:-1] >= h_]
    c_ = tuple(float(x_) for x_ in b_[-1].split(",")[:2]) if b_ else None
    far_ = [ln_ for ln_ in held_ if gl._line_m(c_, ln_) > gl.STILL_NEAR]
    return held_, len(b_) - len(held_), far_


def _vd_common(r):
    """Asleep with a stay's window held, the drive's file closed and the only
    one, the next one not on disk, the status line before the cutoff's."""
    return (r and "slept" in r and r["slept"][1] == [gl.VBAT_WAKE * 1000]
            and r["before"][3] is False and r["before"][1] is not None
            and r["disk"] == [os.path.basename(r["file"])]
            and r["raw"].endswith(gl.FOOTER.encode())
            and r["after"][0] == [] and r["after"][2] is False
            and r["diag"][-2].startswith("up ")
            and r["diag"][-1] == "battery empty 2.95 V, sleeping")


_vd_a = _vd_split(vd.get("away") or {})
_vd_h = _vd_split(vd.get("home") or {})
check("VBAT-CUT-HELD: the running cutoff through the real fixes, ADC, flush and "
      "close, away: a stay's window held in RAM (the drive's last seconds and "
      "the drift) is written as HOLD_RELEASE writes it, in the drive's file, "
      "closed (the footer last), no other file, no lines lost",
      _vd_ok and "bug" not in vd and _vd_common(vd["away"])
      and len(_vd_a[0]) >= 40 and len(_vd_a[2]) >= 20
      and vd["away"]["pts"] == vd["away"]["before"][2] + _vd_a[1] + len(_vd_a[0])
      and vd["away"]["pts"] >= 150 + 20,
      repr(vd.get("bug") or (vd.get("away", {}).get("slept"),
                             (vd.get("away", {}).get("before") or [None])[1:],
                             [len(x_) if isinstance(x_, list) else x_ for x_ in _vd_a],
                             vd.get("away", {}).get("pts"), vd.get("away", {}).get("disk"),
                             vd.get("away", {}).get("diag"),
                             vd.get("away", {}).get("raw", b"")[-8:])))
check("VBAT-CUT-HELD: at home the held drift within STILL_NEAR of the last fix "
      "is dropped (said), the way in written, the file closed, no lines lost",
      _vd_ok and "bug" not in vd and _vd_common(vd["home"])
      and len(_vd_h[2]) >= 20 and len(_vd_h[0]) > len(_vd_h[2])
      and vd["home"]["pts"] == vd["home"]["before"][2] + _vd_h[1] + len(_vd_h[2])
      and vd["home"]["diag"][0] == "stay drift dropped %d lines at home"
      % (len(_vd_h[0]) - len(_vd_h[2])),
      repr(vd.get("bug") or (vd.get("home", {}).get("slept"),
                             (vd.get("home", {}).get("before") or [None])[1:],
                             [len(x_) if isinstance(x_, list) else x_ for x_ in _vd_h],
                             vd.get("home", {}).get("pts"), vd.get("home", {}).get("disk"),
                             vd.get("home", {}).get("diag"))))

# VBAT-WAKE: the cutoff's wake. run() did the receiver's, the track's, the
# WiFi's and the upload's resets (the backlog counted, the TLS context, a
# mark removed) and read .env before the battery check, the import had
# turned Vext (the GNSS, its LNA, the TFT) on: every low wake, 144 a day at
# the cell's lowest, was a whole boot with the receiver on. Now the check is
# first, a wake with the cut's state in RTC memory touches no file, and Vext
# stays off on a wake until the check lets it boot. The sleep doubled from
# VBAT_WAKE to VBAT_WAKE_MAX (fixed at 10 min it drained the empty cell), a
# rise of VBAT_WAKE_LIFT over the last low wake is the charger, the low
# wakes are counted for the next boot's first line, and a bug in the check
# is a diag line, not a silent cutoff off. The state follows the boot-fail
# count's line in RTC memory: main.py and gps_boot read and keep that line.
_vw_ok = hasattr(gl._bat, "_vb_rtc") and all(hasattr(gl, n_) for n_ in ("VBAT_WAKE_MAX", "VBAT_WAKE_LIFT"))
_vw_saved = (gl._diag_write, gl._close_file, gl._wf.wifi_stop, gl.Pin, gl.VBAT_CUTOFF,
             gl.ENV_FILE, gl._wdt, gl.DIAG, gl.flush, gl.load_env, gl.log_reset,
             gl._wf.wifi_reset, gl.up_reset, gl._rcv.reset, gl._diag_boot,
             builtins.open, RTC.mem, _vc_m.deepsleep)
_vw_ev = []
vw = {}


class _VwStop(BaseException):
    """Ends run() at its boot line (no Exception: run() catches those)."""


class _VwPin(Pin):
    def __init__(self, n, *a, **k):
        Pin.__init__(self, n, *a, **k)
        if n == gl.HELTEC_VEXT and "value" in k:
            _vw_ev.append(("vext", k["value"]))


def _vw_spy(name, fn):
    def f(*a, **k):
        _vw_ev.append(name)
        return fn(*a, **k)
    return f


def _vw_open(path, *a, **k):
    _vw_ev.append(("open", os.path.basename(str(path))))
    return _vw_saved[15](path, *a, **k)


def _vw_boot(cause, v, mem):
    """_vbat_boot at cause, a steady v V, RTC memory mem. -> (the s it
    slept or None: booted, RTC memory after)."""
    RTC.mem = mem
    _deepsleeps[:] = []
    _reset_cause[0] = cause
    _VbAdc.uv = _vc_uv(v)
    _vb_reset()
    try:
        gl._bat._vbat_boot(*_vb_boot_args())
        slept = None
    except SystemExit:
        slept = _deepsleeps[-1] // 1000
    finally:
        _reset_cause[0] = 1
    return slept, RTC.mem


def _vw_run(cause, v, mem):
    """run() at cause, a steady v V, RTC memory mem, every open, reset,
    .env read and Vext level in _vw_ev, stopped at its boot line. -> (the
    events, the ms it slept)."""
    _vw_ev[:] = []
    _deepsleeps[:] = []
    RTC.mem = mem
    _reset_cause[0] = cause
    _VbAdc.uv = _vc_uv(v)
    _vb_reset()
    gl._wdt = None
    builtins.open = _vw_open
    try:
        gl.run()
        _vw_ev.append("returned")
    except SystemExit as e_:
        _vw_ev.append(("exit", str(e_)))
    except _VwStop:
        pass
    finally:
        builtins.open = _vw_saved[15]
        _reset_cause[0] = 1
    return list(_vw_ev), list(_deepsleeps)


_VW_CUT = b"2\nvbat 3000 2950 0 600 0"   # the count 2, the cut at 2.95 V
if _vw_ok:
    _vc_m.ADC = _VbAdc
    _vc_m.deepsleep = _deepsleep
    try:
        gl._diag_write = lambda ln: _vw_ev.append(("diag", ln))
        gl._close_file = lambda fx=None: True
        gl._wf.wifi_stop = lambda: None
        gl.flush = lambda *a, **k: None
        gl.VBAT_CUTOFF = 3.0
        gl.DIAG = 60000
        # the cut: its state after the count's line, the count kept
        RTC.mem = b"2"
        _deepsleeps[:] = []
        try:
            gl._bat._vbat_cut(2.95)
        except SystemExit:
            pass
        vw["cut"] = (RTC.mem, list(_deepsleeps))
        # low wakes: each doubles the sleep up to VBAT_WAKE_MAX, its reading
        # kept, counted; rises of 10 mV are no charger
        m_, seq_ = RTC.mem, []
        for v_ in (3.10, 3.11, 3.12, 3.13, 3.14):
            sl_, m_ = _vw_boot(4, v_, m_)
            seq_.append(sl_)
        vw["seq"] = (seq_, m_)
        # the charger: VBAT_WAKE_LIFT over the last low wake (3.13 V) boots
        # under the line, less sleeps; the first wake has no reading to go by
        # (the cut's 2.95 V was under load): 3.30 V sleeps
        _vw_last = b"2\nvbat 3000 2950 3 3600 3130"
        vw["lift"] = [_vw_boot(4, v_, _vw_last)[0] for v_ in (3.25, 3.23, 3.20)]
        vw["first"] = _vw_boot(4, 3.30, _VW_CUT)
        # at the highest .env cutoff the lift still boots under VBAT_RESUME_MAX
        vw["lift36"] = [_vw_boot(4, v_, b"0\nvbat 3600 3550 2 2400 3700")[0]
                        for v_ in (3.85, 3.75)]
        # the cutoff comes from RTC memory, not .env (not read on a wake): a
        # cut at 3.6 V (.env then) sleeps at 3.90 V with 3.0 V in VBAT_CUTOFF
        vw["own_cut"] = _vw_boot(4, 3.90, b"0\nvbat 3600 3550 1 1200 3850")[0]
        # a wake without the state (an older build's cut, a writer that wiped
        # it): .env's cutoff, counted from here
        vw["no_state"] = _vw_boot(4, 3.10, b"2")
        # a power-on (the reset button) keeps a state RTC memory kept for its
        # boot line, boots over the cutoff
        vw["pwr_keep"] = _vw_boot(1, 3.10, b"0\nvbat 3000 2950 4 3600 3120")
        # run(): a wake still low sleeps before anything else: no file
        # opened, no .env read, no reset, Vext never on
        gl.Pin = _VwPin
        gl.load_env = _vw_spy("load_env", _vw_saved[9])
        gl.log_reset = _vw_spy("log_reset", _vw_saved[10])
        gl._wf.wifi_reset = _vw_spy("wifi_reset", _vw_saved[11])
        gl.up_reset = _vw_spy("up_reset", _vw_saved[12])
        gl._rcv.reset = _vw_spy("rcv_reset", _vw_saved[13])
        gl._rcv.uart.init = lambda *a, **k: _vw_ev.append(("uart_init", k))

        def _vw_db():
            _vw_ev.append("diag_boot")
            raise _VwStop()
        gl._diag_boot = _vw_db
        _vw_env = os.path.join(diag_dir, "vw.env")
        with open(_vw_env, "w") as f_:
            f_.write("VBAT_CUTOFF=3.0\nDIAG=60\n")
        gl.ENV_FILE = _vw_env
        vw["run_low"] = _vw_run(4, 3.10, _VW_CUT)
        # a power-on low: .env read for its cutoff, nothing reset
        vw["run_pwr"] = _vw_run(1, 2.95, b"")
        # a wake that boots: Vext on, then .env, then the resets
        vw["run_up"] = _vw_run(4, 3.60, _VW_CUT)
        # a bug in the check (the ADC raising what _vbat_read lets through):
        # the logger starts, a diag line says it
        _VbAdc.fail = RuntimeError("adc")
        try:
            vw["run_bug"] = _vw_run(1, 2.95, b"")
        finally:
            _VbAdc.fail = None
        gl._diag_boot = _vw_saved[14]
        # the next real boot's first line: the cut, the low wakes, the last
        # one's V; the state taken off, the count kept
        _vw_ev[:] = []
        RTC.mem = b"0\nvbat 3000 2950 4 3600 3120"
        gl._diag_boot()
        _vw_b1 = (list(_vw_ev), RTC.mem)
        _vw_ev[:] = []
        gl._diag_boot()
        vw["report"] = (_vw_b1, list(_vw_ev), RTC.mem)
        _vw_ev[:] = []
        RTC.mem = _VW_CUT
        gl._diag_boot()
        vw["report0"] = list(_vw_ev)
    except Exception as e_:
        vw["bug"] = repr(e_)
        import traceback
        traceback.print_exc()
    finally:
        if hasattr(_vc_m, "ADC"):
            del _vc_m.ADC
        gl._rcv.uart.__dict__.pop("init", None)
        if hasattr(gl._bat, "_vb_chg"):
            gl._bat._vb_chg[0] = None
        (gl._diag_write, gl._close_file, gl._wf.wifi_stop, gl.Pin, gl.VBAT_CUTOFF,
         gl.ENV_FILE, gl._wdt, gl.DIAG, gl.flush, gl.load_env, gl.log_reset,
         gl._wf.wifi_reset, gl.up_reset, gl._rcv.reset, gl._diag_boot,
         builtins.open, RTC.mem, _vc_m.deepsleep) = _vw_saved
        _vb_reset()
        _reset_cause[0] = 1
_VW_RESETS = ("load_env", "log_reset", "wifi_reset", "up_reset", "rcv_reset")
check("VBAT-WAKE: run(): a wake still low sleeps first: no file opened, no .env "
      "read, no reset (the backlog, the TLS context), Vext never on",
      _vw_ok and "bug" not in vw
      and vw["run_low"][0] == [("vext", 0), ("exit", "machine.deepsleep")]
      and vw["run_low"][1] == [1200000],
      repr(vw.get("bug") or vw.get("run_low")))
check("VBAT-WAKE: run(): a power-on low reads .env (its cutoff) and resets "
      "nothing before it sleeps",
      _vw_ok and "bug" not in vw
      and [e for e in vw["run_pwr"][0] if e in _VW_RESETS] == ["load_env"]
      and ("open", "vw.env") in vw["run_pwr"][0]
      and ("vext", 1) not in vw["run_pwr"][0]
      and vw["run_pwr"][0][-1] == ("exit", "machine.deepsleep"),
      repr(vw.get("bug") or vw.get("run_pwr")))
_vw_up = [e for e in (vw.get("run_up") or [[]])[0]
          if e in _VW_RESETS + ("diag_boot",) or e in (("vext", 0), ("vext", 1))]
check("VBAT-WAKE: run(): a wake that boots turns Vext on, then reads .env, "
      "then resets, then the boot line",
      _vw_ok and "bug" not in vw
      and _vw_up == [("vext", 1), "load_env", "rcv_reset", "log_reset",
                     "wifi_reset", "up_reset", "diag_boot"]
      and vw["run_up"][1] == [],
      repr(vw.get("bug") or vw.get("run_up")))
_vw_imp = {}
_vw_tx = {}
_vw_hold = {}
if _vw_ok:
    for c_ in (4, 1):
        _reset_cause[0] = c_
        _pin_levels[:] = []
        _pin_modes[:] = []
        _pin_holds[:] = []
        try:
            gl = _reload_logger()
        finally:
            _reset_cause[0] = 1
        _vw_imp[c_] = [lv[1] for lv in _pin_levels if lv[0] == gl.HELTEC_VEXT]
        _vw_tx[c_] = [m_ for n_, m_ in _pin_modes if n_ == gl._rcv.GPS_TX]
        _vw_hold[c_] = [h_[1:] for h_ in _pin_holds if h_[0] == gl.HELTEC_VEXT]
    _pin_holds[:] = []
    gl._vext_on()                        # (run()'s, once _vbat_boot let it boot)
    _vw_hold["on"] = [h_[1:] for h_ in _pin_holds if h_[0] == gl.HELTEC_VEXT]
check("VBAT-WAKE: the import keeps Vext off on a wake from deep sleep, on at a "
      "power-on, the cutoff sleep's hold released both ways (hold=False); "
      "run()'s _vext_on releases it too",
      _vw_imp.get(4) == [0] and _vw_imp.get(1) == [1]
      and _vw_hold.get(4) == [(0, False)] and _vw_hold.get(1) == [(1, False)]
      and _vw_hold.get("on") == [(1, False)], repr((_vw_imp, _vw_hold)))
_vw_ui = [[e for e in (vw.get(k_) or [[]])[0]
           if e in (("vext", 0), ("vext", 1)) or e[0] == "uart_init"]
          for k_ in ("run_up", "run_low", "run_pwr")]
check("VBAT-WAKE: on a wake the UART's TX (GPIO34, idle high) is an input from "
      "the import, not driving the unpowered UC6580; a wake that boots gives it "
      "back to the UART (UART.init) right after Vext is on; a power-on keeps the "
      "UART's, a low wake never takes it back",
      _vw_ok and "bug" not in vw and _vw_tx.get(4) == [Pin.IN] and _vw_tx.get(1) == []
      and _vw_ui[0][:2] == [("vext", 1), ("uart_init", {"tx": 34, "rx": 33})]
      and _vw_ui[1] == [("vext", 0)] and _vw_ui[2] == [("vext", 0)],
      repr((_vw_tx, _vw_ui)))
check("VBAT-WAKE: the cut's state follows the boot-fail count's line in RTC "
      "memory (the count kept), its first sleep VBAT_WAKE",
      _vw_ok and "bug" not in vw
      and vw["cut"] == (b"2\nvbat 3000 2950 0 600 0", [gl.VBAT_WAKE * 1000]),
      repr(vw.get("bug") or vw.get("cut")))
check("VBAT-WAKE: each wake still low doubles the sleep up to VBAT_WAKE_MAX "
      "(20, 40, 60, 60, 60 min), counted, its reading kept, the count's line kept",
      _vw_ok and "bug" not in vw
      and vw["seq"] == ([1200, 2400, 3600, 3600, 3600], b"2\nvbat 3000 2950 5 3600 3140"),
      repr(vw.get("bug") or vw.get("seq")))
check("VBAT-WAKE: the charger under the line: VBAT_WAKE_LIFT over the last low "
      "wake boots (3.25, 3.23 V on 3.13), less sleeps (3.20); the first wake has "
      "none to go by (3.30 V on a cut at 2.95 under load sleeps); at a 3.6 V "
      "cutoff 3.85 V on 3.70 boots, 3.75 sleeps",
      _vw_ok and "bug" not in vw
      and vw["lift"] == [None, None, 3600]
      and vw["first"] == (1200, b"2\nvbat 3000 2950 1 1200 3300")
      and vw["lift36"] == [None, 3600],
      repr(vw.get("bug") or [vw.get(k) for k in ("lift", "first", "lift36")]))
check("VBAT-WAKE: a wake takes the cutoff from RTC memory, not .env (a cut at 3.6 V "
      "sleeps at 3.90 V); without the state .env's, counted from that wake; a "
      "power-on boots over the cutoff and keeps the state for its boot line",
      _vw_ok and "bug" not in vw and vw["own_cut"] == 2400
      and vw["no_state"] == (1200, b"2\nvbat 3000 3100 1 1200 3100")
      and vw["pwr_keep"] == (None, b"0\nvbat 3000 2950 4 3600 3120"),
      repr(vw.get("bug") or [vw.get(k) for k in ("own_cut", "no_state", "pwr_keep")]))
_vw_bug = [e for e in (vw.get("run_bug") or [[]])[0]
           if isinstance(e, tuple) and e[0] == "diag"]
check("VBAT-WAKE: a bug in the boot check (the ADC raising) is a diag line, "
      "the logger starts all the same, Vext on",
      _vw_ok and "bug" not in vw
      and _vw_bug == [("diag", "bug vbat boot %r" % (RuntimeError("adc"),))]
      and ("vext", 1) in vw["run_bug"][0] and "diag_boot" in vw["run_bug"][0]
      and vw["run_bug"][1] == [],
      repr(vw.get("bug") or vw.get("run_bug")))
_vw_rep = vw.get("report") or (([], b""), [], b"")
check("VBAT-WAKE: the next real boot's first line says the cut, the low wakes and "
      "the last one's V, then takes the state off (the count kept); the boot "
      "after says nothing of it; no wake yet: no last",
      _vw_ok and "bug" not in vw and len(_vw_rep[0][0]) == 1
      and _vw_rep[0][0][0][1].startswith("boot cause ")
      and _vw_rep[0][0][0][1].endswith(" cut 2.95 wakes 4 last 3.12")
      and _vw_rep[0][1] == b"0"
      and len(_vw_rep[1]) == 1 and " cut " not in _vw_rep[1][0][1]
      and len(vw["report0"]) == 1 and vw["report0"][0][1].endswith(" cut 2.95 wakes 0"),
      repr(vw.get("bug") or (vw.get("report"), vw.get("report0"))))
# RTC memory: the count's line first, the state after it. main.py's and
# gps_boot's parsers read the count up to the line break (a bare "%d", an
# older board's, still is one), their writers and the logger's keep the rest
_vw_rt = {}
try:
    _vw_bp = os.path.join(ROOT, "main.py")
    _vw_ns = {"Pin": Pin, "RTC": RTC, "machine": sys.modules["machine"],
              "time": time, "__name__": "boot_helpers"}
    exec(compile(_slurp(_vw_bp), _vw_bp, "exec"), _vw_ns)
    _VW_ST = b"\nvbat 3000 2950 4 3600 3120"
    _vw_rt["parse"] = [_vw_ns["_parse_count"](b"3" + _VW_ST), _vw_ns["_parse_count"](b"7"),
                       _vw_ns["_parse_count"](_VW_ST), _gboot._count(b"3" + _VW_ST),
                       _gboot._count(b"7")]
    RTC.mem = b"3" + _VW_ST
    _vw_ns["_boot_fail_set"](4)
    _vw_rt["main_set"] = (RTC.mem, _vw_ns["_boot_fail_get"]())
    RTC.mem = b"3"
    _vw_ns["_boot_fail_set"](4)
    _vw_rt["main_bare"] = RTC.mem
    RTC.mem = b"3" + _VW_ST
    _gboot.fail_set(5)
    _vw_rt["boot_set"] = (RTC.mem, _gboot.fail_get())
    RTC.mem = b"3" + _VW_ST
    gl._boot_ok_done = False
    gl._boot_ok()
    _vw_rt["ok"] = RTC.mem
    RTC.mem = b"3" + _VW_ST
    _vw_rt["bump"] = (gl._boot_fail_bump(), RTC.mem)
    _vw_rt["state"] = []
    for m_ in (b"3" + _VW_ST, _VW_ST, b"7", b"", b"3\nvbat 1 2",
               b"3\nvbat 3000 2950 -1 600 0", b"3\nvbat 3000 2950 x 600 0",
               b"3\nother 1 2 3 4 5", b"3\nvbat 0 2950 0 600 0", b"\xff\xfe\nvbat"):
        RTC.mem = m_
        _vw_rt["state"].append(gl._bat._vb_rtc() if hasattr(gl._bat, "_vb_rtc") else "none")
except Exception as e_:
    _vw_rt["bug"] = repr(e_)
finally:
    RTC.mem = b""
    gl._boot_ok_done = False
_VW_T = (3000, 2950, 4, 3600, 3120)
check("VBAT-WAKE: RTC memory: main.py and gps_boot read the count before the "
      "state, a bare count as before; their writers, _boot_ok and the crash bump "
      "keep the state; the logger reads it only in its own form",
      "bug" not in _vw_rt and _vw_rt["parse"] == [3, 7, 0, 3, 7]
      and _vw_rt["main_set"] == (b"4" + _VW_ST, 4) and _vw_rt["main_bare"] == b"4"
      and _vw_rt["boot_set"] == (b"5" + _VW_ST, 5)
      and _vw_rt["ok"] == b"0" + _VW_ST and _vw_rt["bump"] == (4, b"4" + _VW_ST)
      and _vw_rt["state"] == [_VW_T, _VW_T] + [None] * 8,
      repr(_vw_rt))


# VBAT-USB: USB with a deeply discharged cell. A precharged cell reads
# 2.8-2.95 V with a battery's tight spread, so the cutoff, which knew USB only
# by the swing of a charger without a cell, slept on USB power, the board
# dead to look at. A USB host's SOF frame number (USB_SERIAL_JTAG_FRAM_NUM_REG,
# machine.mem32, mocked here) moving keeps it running, at boot and while it
# runs (asked once a measurement); a power-on whose two measurements rise more
# than the noise (the charger) starts, and the running cutoff then waits while
# the cell stays over the first, until the cell first reads the cutoff + 30
# mV (it waited the whole run: a later discharge slept near the knee); a
# lift wake never boots under that and waits as a rise does; a cutoff's
# sleep shows the empty battery on the TFT first (not a wake's: Vext off),
# at a power-on boot briefly and dim. A wall charger sends no SOF.
_vu_ok = (all(hasattr(gl._bat, n_) for n_ in ("_usb_host", "_vbat_sign"))
          and all(hasattr(gl, n_) for n_ in ("USB_FRAME_REG", "VBAT_BOOT_RISE", "VBAT_SIGN")))
_vu_m = gl.machine
_vu_saved = (gl._diag_write, gl._close_file, gl._wf.wifi_stop, gl.VBAT_CUTOFF,
             getattr(gl, "_USB_SOF", None), gl._tft, gl.DIAG, gl.flush, gl.ENV_FILE,
             gl._wdt, gl._diag_boot, RTC.mem, _vu_m.deepsleep, gl.load_env)
_vu_ev = []
vu = {}


_VU_RST = {1: 1, 2: 12, 3: 7, 4: 5}     # reset_cause -> the chip's own cause:
                                         # power-on, machine.reset() (esp_restart:
                                         # CPU0_SW), the WDT (MWDT0), deep sleep


class _VuMem(object):
    """machine.mem32: USB_FRAME_REG's frame number moving with the clock (a
    host's SOF every 1 ms) over bits a real read has above it, or still;
    RESET_STATE_REG the chip's cause for _reset_cause (_VU_RST, else 3) or
    rst, raising fail as the frame's read does."""
    host = True
    fail = None
    reads = []
    rst = None                           # RESET_STATE_REG's cause: _VU_RST's

    def __getitem__(self, a):
        if a == getattr(gl, "RESET_STATE_REG", None):
            if _VuMem.fail is not None:
                raise _VuMem.fail
            return 0x2A4C0 | (_VU_RST.get(_reset_cause[0], 3) if _VuMem.rst is None
                              else _VuMem.rst)   # (bits over the cause's 5:0)
        _VuMem.reads.append(a)
        if _VuMem.fail is not None:
            raise _VuMem.fail
        return 0xABCDE000 | ((_clock[0] if _VuMem.host else 0x123) & 0x7FF)


def _vu_ds(ms=None):
    _vu_ev.append(("sleep", ms))
    raise SystemExit("machine.deepsleep")


def _vu_boot(cause, uvs, host, mem=None):
    """_vbat_boot at cause, the measurements uvs (V, one each), a USB host or
    not. -> (what it returned or "slept", the events)."""
    _vu_ev[:] = []
    _VuMem.host = host
    _reset_cause[0] = cause
    RTC.mem = (mem if mem is not None else b"0\nvbat 3000 2950 0 600 0"
               if cause == 4 else b"")
    seq_ = [_vc_uv(v_) for v_ in uvs]
    orig_read = gl._bat._vbat_read

    def _read(*a):                       # (a: _vbat_read's say)
        _VbAdc.uv = seq_.pop(0) if len(seq_) > 1 else seq_[0]
        return orig_read(*a)
    gl._bat._vbat_read = _read
    _vb_reset()
    try:
        r_ = gl._bat._vbat_boot(*_vb_boot_args())
    except SystemExit:
        r_ = "slept"
    finally:
        gl._bat._vbat_read = orig_read
        _reset_cause[0] = 1
    return r_, list(_vu_ev)


def _vu_ticks(v_at, secs, host):
    """vbat_tick every s for secs s, the cell at v_at(t) V, a USB host or
    not. -> (the second it slept at or None, the events, mem32 reads, low
    measurements)."""
    _vu_ev[:] = []
    _VuMem.reads[:] = []
    _VuMem.host = host
    _vb_reset()
    gl._bat._vb_low[:] = [0]
    t0, lows = _clock[0], 0
    for t_ in range(0, secs + 1):
        _clock[0] = t0 + t_ * 1000
        _VbAdc.uv = _vc_uv(v_at(t_))
        n0 = gl._bat._vb_low[0]
        try:
            gl._bat.vbat_tick(_clock[0])
        except SystemExit:
            return t_, list(_vu_ev), len(_VuMem.reads), lows + 1
        lows += gl._bat._vb_low[0] > n0
    return None, list(_vu_ev), len(_VuMem.reads), lows


if _vu_ok:
    _vu_m.ADC = _VbAdc
    _vu_m.mem32 = _VuMem()
    _vu_m.deepsleep = _vu_ds
    try:
        gl._diag_write = lambda ln: _vu_ev.append(("diag", ln))
        gl._close_file = lambda fx=None: True
        gl._wf.wifi_stop = lambda: _vu_ev.append(("wifi_stop",))
        gl.flush = lambda *a, **k: None
        gl.VBAT_CUTOFF = 3.0
        gl.DIAG = 60000
        gl._USB_SOF = True
        gl._tft = None
        # the register: its address, 11 bits, a moving one a host
        _VuMem.reads[:] = []
        _VuMem.host = True
        vu["host"] = gl._bat._usb_host()
        vu["addr"] = list(_VuMem.reads)
        _VuMem.host = False
        vu["none"] = gl._bat._usb_host()
        _VuMem.fail = ValueError("address")
        vu["fail"] = gl._bat._usb_host()
        _VuMem.fail = None
        gl._USB_SOF = False
        _VuMem.reads[:] = []
        vu["not_s3"] = (gl._bat._usb_host(), len(_VuMem.reads))
        gl._USB_SOF = True
        _vu_mem32 = _vu_m.mem32
        del _vu_m.mem32
        vu["no_mem"] = gl._bat._usb_host()
        _vu_m.mem32 = _vu_mem32
        # at boot: a precharged cell on a host, a power-on and a wake, boot
        # with a line; without a host they sleep
        vu["b_host"] = _vu_boot(1, [2.90], True)
        vu["b_wall"] = _vu_boot(1, [2.90], False)
        vu["b_wake_host"] = _vu_boot(4, [3.10], True)
        vu["b_wake_wall"] = _vu_boot(4, [3.10], False)
        # the rise: a power-on whose second measurement is 40 mV over its
        # first starts (the first kept for the running cutoff); 30 mV, a
        # fall, a wake's rise (VBAT_WAKE_LIFT's) sleep
        vu["rise"] = (_vu_boot(1, [2.88, 2.92], False), gl._bat._vb_chg[0])
        vu["rise30"] = _vu_boot(1, [2.88, 2.91], False)[0]
        vu["fall"] = _vu_boot(1, [2.92, 2.88], False)[0]
        vu["rise_wake"] = _vu_boot(4, [3.10, 3.15], False)[0]
        vu["rise_reset"] = gl._bat._vb_chg[0]
        # running on a host: never asleep, one line, the register read once
        # a measurement; the host gone, asleep at the next one
        vu["run_host"] = _vu_ticks(lambda t: 2.90, 300, True)

        def _vu_gone(t):
            if t == 200:
                _VuMem.host = False
            return 2.90
        vu["run_gone"] = _vu_ticks(_vu_gone, 400, True)
        vu["run_wall"] = _vu_ticks(lambda t: 2.90, 300, False)
        # running after a rise let it start (2.88 V first): over 2.91 V it
        # waits, said once; back down to it, it sleeps
        gl._bat._vb_chg[0] = 2880
        vu["run_chg"] = _vu_ticks(lambda t: 2.95 if t < 200 else 2.90, 400, False)
        gl._bat._vb_chg[0] = None
        # the charge proven: once on the battery at the cutoff +
        # VBAT_BOOT_RISE, the next fall under the line is the cell's, asleep
        # at VBAT_AGAIN measurements (it waited for the rest of the run, down
        # to 2.91 V, at the knee); at the line itself (3.02 V) it still waits
        vu["chg_boot"] = _vu_boot(1, [2.88, 2.92], False)[0]
        vu["chg_over"] = (_vu_ticks(lambda t: 4.10 if t < 100 else 2.95, 300, False),
                          gl._bat._vb_chg[0])
        gl._bat._vb_chg[0] = 2880
        vu["chg_line"] = _vu_ticks(lambda t: 3.02 if t < 100 else 2.95, 300, False)
        gl._bat._vb_chg[0] = None
        # a lift wake never under the cutoff + VBAT_BOOT_RISE (2.96 V from a
        # last wake at 2.85 booted, the running cutoff cut it 5 s on, the
        # wakes and the backoff lost): it sleeps, counted, its reading kept;
        # over it it boots with the last wake kept (_vb_chg): the running
        # cutoff waits while the cell stays 30 mV over it (the load's sag on
        # the charger), asleep once the charger is gone
        _vu_lw = b"0\nvbat 3000 2950 1 1200 2850"
        vu["lift_low"] = (_vu_boot(4, [2.96], False, _vu_lw), RTC.mem)
        vu["lift_up"] = (_vu_boot(4, [3.05], False, _vu_lw), gl._bat._vb_chg[0])
        vu["lift_run"] = _vu_ticks(lambda t: 2.97 if t < 200 else 2.86, 400, False)
        gl._bat._vb_chg[0] = None
        # the sign: a power-on boot's sleep starts the TFT, draws the empty
        # battery at full light for VBAT_SIGN ms, then dark, then the sleep
        _TftSpi.panel.clear()
        _TftSpi.fail = False
        _pin_levels[:] = []
        _ft._D.pwm = None
        _vu_t0 = _clock[0]
        vu["sign_pwr"] = _vu_boot(1, [2.90], False)
        _vu_bl = [(d_, c_ - _vu_t0) for n_, d_, c_ in _pin_levels if n_ == gl.HELTEC_TFT_BL]
        _vu_ex, _vu_ey = _ft.EMPTY_X, _ft.EMPTY_Y
        vu["sign_px"] = (_px(_vu_ex + 1, _vu_ey + 10), _px(_vu_ex + 20, _vu_ey + 13),
                         _px(_vu_ex + _ft.EMPTY_W + 1, _vu_ey + 13), _px(5, 5),
                         len(_TftSpi.panel))
        vu["sign_bl"] = (_vu_bl[-2:], _clock[0] - _vu_t0)
        # a wake's sleep: no TFT (Vext off)
        _TftSpi.panel.clear()
        _vu_f = _TftSpi.frames
        vu["sign_wake"] = (_vu_boot(4, [3.10], False)[0], _TftSpi.frames - _vu_f)
        # running: the display it has, after the radio; without one none
        _TftSpi.panel.clear()
        gl._tft = _ft
        _pin_levels[:] = []
        vu["sign_run"] = _vu_ticks(lambda t: 2.90, 120, False)
        vu["sign_run_px"] = _px(_vu_ex + 1, _vu_ey + 10)
        _vu_bl = [(d_, c_) for n_, d_, c_ in _pin_levels if n_ == gl.HELTEC_TFT_BL]
        vu["sign_run_bl"] = [(d_, c_ - _vu_bl[-2][1]) for d_, c_ in _vu_bl[-2:]]
        gl._tft = None
        _vu_f = _TftSpi.frames
        vu["sign_none"] = (_vu_ticks(lambda t: 2.90, 120, False)[0], _TftSpi.frames - _vu_f)
        # an old gps_tft without empty(), a dead bus: asleep all the same
        _vu_e = _ft.empty
        del _ft.empty
        try:
            vu["sign_old"] = _vu_boot(1, [2.90], False)[0]
        finally:
            _ft.empty = _vu_e
        _TftSpi.fail = True
        try:
            vu["sign_dead"] = _vu_boot(1, [2.90], False)[0]
        finally:
            _TftSpi.fail = False
        # run(): a power-on low on a host starts and says why, after .env
        _vu_env = os.path.join(diag_dir, "vu.env")
        with open(_vu_env, "w") as f_:
            f_.write("VBAT_CUTOFF=3.0\nDIAG=60\n")
        gl.ENV_FILE = _vu_env

        def _vu_db():
            _vu_ev.append("diag_boot")
            raise _VwStop()
        gl._diag_boot = _vu_db
        gl.load_env = lambda *a: _vu_ev.append("load_env") or _vu_saved[13](*a)
        _vu_ev[:] = []
        _VuMem.host = True
        RTC.mem = b""
        _VbAdc.uv = _vc_uv(2.90)
        _vb_reset()
        gl._wdt = None
        try:
            gl.run()
            _vu_ev.append("returned")
        except SystemExit as e_:
            _vu_ev.append(("exit", str(e_)))
        except _VwStop:
            pass
        vu["run"] = [e for e in _vu_ev if e != ("wifi_stop",)]
    except Exception as e_:
        vu["bug"] = repr(e_)
        import traceback
        traceback.print_exc()
    finally:
        if hasattr(_vu_m, "ADC"):
            del _vu_m.ADC
        if hasattr(_vu_m, "mem32"):
            del _vu_m.mem32
        (gl._diag_write, gl._close_file, gl._wf.wifi_stop, gl.VBAT_CUTOFF, _vu_sof, gl._tft,
         gl.DIAG, gl.flush, gl.ENV_FILE, gl._wdt, gl._diag_boot, RTC.mem,
         _vu_m.deepsleep, gl.load_env) = _vu_saved
        if _vu_sof is not None:
            gl._USB_SOF = _vu_sof
        _VuMem.host, _VuMem.fail = True, None
        _vb_reset()
        _reset_cause[0] = 1
        _TftSpi.fail = False
        if hasattr(gl._bat, "_vb_low"):
            gl._bat._vb_low[:] = [0]
        if hasattr(gl._bat, "_vb_chg"):
            gl._bat._vb_chg[0] = None
_VU_WAKE = gl.VBAT_WAKE * 1000
_VU_SB = getattr(gl, "VBAT_SIGN_BOOT", -1)
check("VBAT-USB: _usb_host reads USB_SERIAL_JTAG_FRAM_NUM_REG (0x60038024) twice, "
      "its 11 bits: moving is a host, still none; a read that raises, no ESP32-S3, "
      "no mem32: unknown",
      _vu_ok and "bug" not in vu and vu["host"] is True
      and vu["addr"] == [0x60038024] * 2 and gl.USB_FRAME_REG == 0x60038024
      and vu["none"] is False and vu["fail"] is None and vu["not_s3"] == (None, 0)
      and vu["no_mem"] is None,
      repr(vu.get("bug") or [vu.get(k) for k in ("host", "addr", "none", "fail", "not_s3",
                                                 "no_mem")]))
# The gate itself (_USB_SOF, set at import; the checks above force it): the
# MCU after os.uname().machine's " with " (extmod/modos.c's "<board> with
# <MCU>"), hyphens aside, an ESP32-S3: this firmware's "ESP32S3", MicroPython
# 1.29's ESP32_GENERIC_S3 "ESP32-S3", others' "ESP32-S3-FN8" (the S3 in the
# board's name alone took the latter for no S3, and a board named so with
# another chip for one), sys.platform "esp32"; a uname that raises is none
_vg_saved = (gl.sys, gl.os)
_vg = {}


class _VgUname(object):
    def __init__(self, m):
        self.m = m

    def uname(self):
        if self.m is None:
            raise OSError(1)
        return types.SimpleNamespace(machine=self.m)


_VG_CASES = [("esp32", "Heltec Wireless Tracker with ESP32S3", True),
             ("esp32", "Generic ESP32S3 module with ESP32-S3", True),
             ("esp32", "Unexpected Maker TinyS3 with ESP32-S3-FN8", True),
             ("esp32", "Generic ESP32 module with ESP32", False),
             ("esp32", "Generic ESP32S2 module with ESP32-S2", False),
             ("esp32", "Generic ESP32C6 module with ESP32-C6", False),
             ("esp32", "ESP32S3 clone with ESP32", False),
             ("linux", "Heltec Wireless Tracker with ESP32S3", False),
             ("esp32", None, False)]
try:
    for pl_, m_, _w in _VG_CASES:
        gl.sys = types.SimpleNamespace(platform=pl_)
        gl.os = _VgUname(m_)
        _vg[(pl_, m_)] = gl._usb_sof_chip()
except Exception as e_:
    _vg["bug"] = repr(e_)
finally:
    gl.sys, gl.os = _vg_saved
check("VBAT-USB: the SOF register is read on an ESP32-S3 only: the MCU os.uname() "
      "names after ' with ' (hyphens aside), on sys.platform esp32; the board's "
      "name does not count, a uname that raises is none; off by itself here",
      "bug" not in _vg and hasattr(gl, "_usb_sof_chip")
      and [_vg.get((pl_, m_)) for pl_, m_, _w in _VG_CASES]
      == [w_ for _p, _m, w_ in _VG_CASES]
      and getattr(gl, "_USB_SOF", None) is False,
      repr(_vg))
check("VBAT-USB: at boot a precharged cell (2.90 V, a battery's spread) on a USB "
      "host starts, a power-on and a wake, with a line for run(); on a wall charger "
      "(no SOF) they sleep as before",
      _vu_ok and "bug" not in vu
      and vu["b_host"] == ("battery empty 2.90 V at boot, on USB, not sleeping", [])
      and vu["b_wall"][0] == "slept"
      and vu["b_wake_host"] == ("battery empty 3.10 V at boot, on USB, not sleeping", [])
      and vu["b_wake_wall"] == ("slept", [("sleep", 2 * _VU_WAKE)]),
      repr(vu.get("bug") or [vu.get(k) for k in ("b_host", "b_wall", "b_wake_host",
                                                 "b_wake_wall")]))
check("VBAT-USB: a power-on whose second measurement rose over VBAT_BOOT_RISE "
      "(2.88 -> 2.92 V: the charger) starts, the first kept; 30 mV, a fall and a "
      "wake's rise sleep",
      _vu_ok and "bug" not in vu
      and vu["rise"] == (("battery empty 2.88 -> 2.92 V at boot, charging, not sleeping",
                          []), 2880)
      and vu["rise30"] == "slept" and vu["fall"] == "slept" and vu["rise_wake"] == "slept"
      and vu["rise_reset"] is None,
      repr(vu.get("bug") or [vu.get(k) for k in ("rise", "rise30", "fall", "rise_wake",
                                                 "rise_reset")]))
check("VBAT-USB: running on a USB host under the cutoff: never asleep, one line, "
      "the register read once a measurement (not every tick); the host gone, "
      "asleep at the next measurement; no host asleep as before",
      _vu_ok and "bug" not in vu and vu["run_host"][0] is None
      and [e for e in vu["run_host"][1] if e[0] == "diag"]
      == [("diag", "battery empty 2.90 V, on USB, not sleeping")]
      and 0 < vu["run_host"][2] <= 2 * vu["run_host"][3] < 300
      and vu["run_gone"][0] is not None and 200 <= vu["run_gone"][0] <= 200 + gl.VBAT_CUT_GAP
      and ("sleep", _VU_WAKE) in vu["run_gone"][1]
      and vu["run_wall"][0] is not None and vu["run_wall"][0] <= 30 + gl.VBAT_CUT_GAP,
      repr(vu.get("bug") or [vu.get(k) for k in ("run_host", "run_gone", "run_wall")]))
check("VBAT-USB: running after a rise let it start: over the first measurement + "
      "VBAT_BOOT_RISE it waits (said once), back down it sleeps",
      _vu_ok and "bug" not in vu and vu["run_chg"][0] is not None
      and 200 <= vu["run_chg"][0] <= 200 + 30 + gl.VBAT_CUT_GAP
      and [e for e in vu["run_chg"][1] if e[0] == "diag"][:1]
      == [("diag", "battery empty 2.95 V, charging, not sleeping")]
      and len([e for e in vu["run_chg"][1] if e[0] == "diag" and "not sleeping" in e[1]]) == 1,
      repr(vu.get("bug") or vu.get("run_chg")))
check("VBAT-USB: a charging boot's wait ends once the cell read the cutoff + "
      "VBAT_BOOT_RISE on the battery: its next fall under the line sleeps at "
      "VBAT_AGAIN measurements, no 'charging' line; at the line itself it waits",
      _vu_ok and "bug" not in vu
      and vu["chg_boot"] == "battery empty 2.88 -> 2.92 V at boot, charging, not sleeping"
      and vu["chg_over"][1] is None and vu["chg_over"][0][0] is not None
      and 100 < vu["chg_over"][0][0] <= 100 + 30 + gl.VBAT_CUT_GAP
      and ("sleep", _VU_WAKE) in vu["chg_over"][0][1]
      and not [e for e in vu["chg_over"][0][1] if e[0] == "diag" and "not sleeping" in e[1]]
      and vu["chg_line"][0] is None
      and ("diag", "battery empty 2.95 V, charging, not sleeping") in vu["chg_line"][1],
      repr(vu.get("bug") or [vu.get(k) for k in ("chg_boot", "chg_over", "chg_line")]))
check("VBAT-USB: a lift wake never boots under the cutoff + VBAT_BOOT_RISE (2.96 V "
      "on a last wake at 2.85 sleeps, counted, its reading kept); over it it boots "
      "charging from the last wake: the running cutoff waits while the cell is 30 "
      "mV over it, sleeps once the charger is gone",
      _vu_ok and "bug" not in vu
      and vu["lift_low"] == (("slept", [("sleep", 2400000)]), b"0\nvbat 3000 2950 2 2400 2960")
      and vu["lift_up"] == ((None, []), 2850)
      and vu["lift_run"][0] is not None
      and 200 <= vu["lift_run"][0] <= 200 + gl.VBAT_CUT_GAP
      and [e for e in vu["lift_run"][1] if e[0] == "diag"][:1]
      == [("diag", "battery empty 2.97 V, charging, not sleeping")],
      repr(vu.get("bug") or [vu.get(k) for k in ("lift_low", "lift_up", "lift_run")]))
check("VBAT-USB: a power-on boot's sleep shows the empty battery on the TFT first (a "
      "red outline, paper inside, the whole panel) at TFT_LIGHT for VBAT_SIGN_BOOT "
      "(a brownout reset is a power-on too: not 3 s at full light), dark before "
      "the sleep; a wake's sleep none (Vext off)",
      _vu_ok and "bug" not in vu and vu["sign_pwr"][0] == "slept"
      and [e[0] for e in vu["sign_pwr"][1]] == ["diag", "sleep"]
      and vu["sign_px"] == (_RED_C, _PAPER_C, _RED_C, _PAPER_C, 160 * 80)
      and _VU_SB == 1000
      and vu["sign_bl"][0] == [(gl.TFT_LIGHT * 65535 // 100, vu["sign_bl"][0][0][1]),
                               (0, vu["sign_bl"][0][0][1] + _VU_SB)]
      and vu["sign_bl"][1] >= _VU_SB
      and vu["sign_wake"] == ("slept", 0),
      repr(vu.get("bug") or [vu.get(k) for k in ("sign_pwr", "sign_px", "sign_bl",
                                                 "sign_wake")]))
check("VBAT-USB: the running cutoff shows it on its display after the radio, at "
      "full light for VBAT_SIGN, none without one; an old gps_tft or a dead bus "
      "sleep all the same",
      _vu_ok and "bug" not in vu and vu["sign_run"][0] is not None
      and vu["sign_run_px"] == _RED_C
      and vu["sign_run_bl"] == [(65535, 0), (0, gl.VBAT_SIGN)]
      and [e[0] for e in vu["sign_run"][1]][-2:] == ["wifi_stop", "sleep"]
      and vu["sign_none"][0] is not None and vu["sign_none"][1] == 0
      and vu["sign_old"] == "slept" and vu["sign_dead"] == "slept",
      repr(vu.get("bug") or [vu.get(k) for k in ("sign_run", "sign_run_px", "sign_none",
                                                 "sign_run_bl", "sign_old",
                                                 "sign_dead")]))
check("VBAT-USB: run(): a power-on low on a USB host starts, its line after .env "
      "is read, before the boot line",
      _vu_ok and "bug" not in vu
      and vu["run"] == ["load_env", ("diag", "battery empty 2.90 V at boot, on USB, not sleeping"),
                        "diag_boot"]
      and not [e for e in vu["run"] if e[0] == "sleep"],
      repr(vu.get("bug") or vu.get("run")))

# VBAT-REVIEW: what the review of the cutoff found.
# - A reset while the running cutoff waited on a charging start (an OTA
#   install, a memory reboot, a crash, the watchdog: no power-on, no wake)
#   lost it (RAM): the boot's two measurements on a steady charge rise no
#   VBAT_BOOT_RISE, so it slept on the charger, the first wake's line the full
#   resume. The start goes into RTC memory (_diag_boot, taken off once the
#   charge is proven), and such a reset starts while the cell is over it; a
#   power-on (a brownout too) does not trust it.
# - The "not sleeping" line came again on each turn of its reason: between
#   "charging" and "on USB" at the charging start + 30 mV (10 mV steps, 6.5
#   mV of noise) a line every 5 s. Once a run of low measurements now.
# - _vb_say's kept lines were flushed at the cutoff's sleep only: a memory
#   reboot or an OTA install in their gap lost them. _diag_final flushes.
# - One failed ADC read was "battery none": the history, the time left and
#   the charger's hold gone. One keeps the measurement before (a stray one's
#   rule); two in a row are none, said so ("read failed").
# - A sign that raised said nothing: printed, a diag line a kind.
_vr_ok = all(hasattr(gl._bat, n_) for n_ in ("_vb_chg_store", "_vb_chg_load", "_vb_restart"))
_vr_saved = (gl._diag_write, gl._close_file, gl._wf.wifi_stop, gl.VBAT_CUTOFF,
             getattr(gl, "_USB_SOF", None), gl._tft, gl.flush, RTC.mem, _vu_m.deepsleep)
vr = {}


def _vr_diag(ev, part):
    return [e[1] for e in ev if e[0] == "diag" and part in e[1]]


def _vr_run(secs, v_at, fails=(None, 0), host=False):
    """vbat_tick every s for secs s, the cell at v_at(t) V; from fails[0] s
    on the ADC raises until fails[1] measurements failed. -> the events."""
    _vu_ev[:] = []
    _VuMem.host = host
    t0, e0 = _clock[0], gl._bat._vb_err[0]
    for t_ in range(secs + 1):
        _clock[0] = t0 + t_ * 1000
        _VbAdc.uv = _vc_uv(v_at(t_))
        _VbAdc.fail = (OSError(5, "EIO") if fails[0] is not None and t_ >= fails[0]
                       and gl._bat._vb_err[0] - e0 < fails[1] else None)
        gl._bat.vbat_tick(_clock[0])
    _VbAdc.fail = None
    return list(_vu_ev)


try:
    _vu_m.ADC = _VbAdc
    _vu_m.mem32 = _VuMem()
    _vu_m.deepsleep = _vu_ds
    gl._diag_write = lambda ln: _vu_ev.append(("diag", ln))
    gl._close_file = lambda fx=None: True
    gl._wf.wifi_stop = lambda: _vu_ev.append(("wifi_stop",))
    gl.flush = lambda *a, **k: None
    gl.VBAT_CUTOFF = 3.0
    gl._USB_SOF = True
    gl._tft = None
    # a charging power-on, its boot line: the start into RTC memory
    vr["pwr"] = _vu_boot(1, [2.88, 2.92], False, b"0")[0]
    gl._diag_boot()
    vr["mem"] = RTC.mem
    _vr_mem = RTC.mem
    # the resets while it charges: a steady 2.96 V starts, the start kept
    vr["hard"] = (_vu_boot(2, [2.96], False, _vr_mem), gl._bat._vb_chg[0])
    vr["wdt"] = (_vu_boot(3, [2.96], False, _vr_mem)[0], gl._bat._vb_chg[0])
    vr["soft"] = _vu_boot(5, [2.96], False, _vr_mem)[0]
    # a power-on does not trust it; under the start + 30 mV it sleeps (its
    # sleep's line over it); over the line it boots, the start kept
    vr["pwr2"] = _vu_boot(1, [2.96], False, _vr_mem)[0]
    vr["low"] = (_vu_boot(2, [2.90], False, _vr_mem)[0], RTC.mem[:7])
    vr["over"] = (_vu_boot(2, [3.02], False, _vr_mem)[0], gl._bat._vb_chg[0])
    # the charge proven while it runs: taken off RTC memory too; a stale one
    # a boot did not take is taken off by its boot line
    gl._bat._vb_chg[0] = 2880
    RTC.mem = _vr_mem
    _vb_reset()
    gl._bat._vb_low[:] = [0]
    _vr_run(40, lambda t: 3.10)
    vr["proven"] = (gl._bat._vb_chg[0], RTC.mem)
    RTC.mem = _vr_mem
    gl._diag_boot()
    vr["stale"] = RTC.mem
    # the reason turning between "charging" and "on USB" every 5 s: one line
    gl._bat._vb_chg[0] = 2880
    _vb_reset()
    gl._bat._vb_low[:] = [0]
    _vr_ev = _vr_run(120, lambda t: 2.91 if (t // 5) % 2 else 2.92, host=True)
    vr["flap"] = _vr_diag(_vr_ev, "not sleeping")
    gl._bat._vb_chg[0] = None
    # a line _vb_say counted and kept: a deliberate reset's _diag_final says it
    _vb_reset()
    _vu_ev[:] = []
    gl._bat._vb_say("battery knee 3.27 V, a jump down 50 mV kept: the cell's fall", 1000, False)
    gl._bat._vb_say("battery knee 3.00 V, a jump down 60 mV kept: the cell's fall", 1100, False)
    gl._diag_final()
    vr["final"] = _vr_diag(_vu_ev, "battery knee")
    # a failed read: one keeps the history, the time left; two are none
    _vb_reset()
    gl._bat._vb_low[:] = [0]
    _vr_run(1500, lambda t: 3.90 - t * 0.0001)
    vr["before"] = (len(gl._bat._vb_hist), gl._bat._vb_left[0] is not None)
    gl._bugs.clear()
    _vr_ev = _vr_run(300, lambda t: 3.75 - t * 0.0001, fails=(100, 1))
    vr["one"] = (len(gl._bat._vb_hist), gl._bat._vb_left[0] is not None,
                 _vr_diag(_vr_ev, "battery none"), len(_vr_diag(_vr_ev, "bug vbat")))
    gl._bugs.clear()
    _vr_ev = _vr_run(300, lambda t: 3.72 - t * 0.0001, fails=(100, 4))
    vr["two"] = (_vr_diag(_vr_ev, "battery none"), gl._bat._vb_left[0])
    # a sign that raised: printed and a diag line, asleep all the same
    gl._bugs.clear()
    _vr_e = _ft.empty
    del _ft.empty
    try:
        _vr_b = _vu_boot(1, [2.90], False, b"0")
    finally:
        _ft.empty = _vr_e
    vr["sign"] = (_vr_b[0], _vr_diag(_vr_b[1], "bug tft sign"))
except Exception as e_:
    vr["bug"] = repr(e_)
    import traceback
    traceback.print_exc()
finally:
    for n_ in ("ADC", "mem32"):
        if hasattr(_vu_m, n_):
            delattr(_vu_m, n_)
    (gl._diag_write, gl._close_file, gl._wf.wifi_stop, gl.VBAT_CUTOFF, _vr_sof, gl._tft,
     gl.flush, RTC.mem, _vu_m.deepsleep) = _vr_saved
    if _vr_sof is not None:
        gl._USB_SOF = _vr_sof
    _VuMem.host, _VuMem.fail = True, None
    _VbAdc.fail = None
    _vb_reset()
    _reset_cause[0] = 1
    gl._bat._vb_low[:] = [0]
    gl._bat._vb_chg[0] = None
check("VBAT-REVIEW: a charging start is kept in RTC memory through a reset while "
      "it runs (an OTA install, a crash, the watchdog, a soft reset): a steady "
      "charge over it starts, said, the start kept; a power-on does not trust "
      "it, under it + 30 mV it sleeps, over the line it boots with it",
      _vr_ok and "bug" not in vr
      and vr["pwr"] == "battery empty 2.88 -> 2.92 V at boot, charging, not sleeping"
      and vr["mem"] == b"0\nchg 2880"
      and vr["hard"] == (("battery empty 2.96 V at boot, charging since 2.88 V, "
                          "not sleeping", []), 2880)
      and vr["wdt"] == ("battery empty 2.96 V at boot, charging since 2.88 V, "
                        "not sleeping", 2880)
      and vr["soft"] == vr["wdt"][0] and vr["pwr2"] == "slept"
      and vr["low"] == ("slept", b"0\nvbat ") and vr["over"] == (None, 2880),
      repr(vr))
check("VBAT-REVIEW: the charge proven while it runs takes it off RTC memory; a "
      "boot line takes off one its boot did not take",
      _vr_ok and "bug" not in vr and vr["proven"] == (None, b"0")
      and vr["stale"] == b"0", repr(vr))
check("VBAT-REVIEW: under the cutoff its reason turning between charging and on "
      "USB every 5 s: one 'not sleeping' line a run (a line each turn)",
      _vr_ok and "bug" not in vr
      and len(vr["flap"]) == 1, repr(vr))
check("VBAT-REVIEW: a battery line _vb_say counted and kept is said by "
      "_diag_final (a memory reboot, an OTA install: not only the cutoff's sleep)",
      _vr_ok and "bug" not in vr and len(vr["final"]) == 2
      and "3.00 V" in vr["final"][1], repr(vr))
check("VBAT-REVIEW: one failed ADC read keeps the history and the time left "
      "(its bug line said); more in a row are none, 'read failed'",
      _vr_ok and "bug" not in vr and vr["before"][1] and vr["before"][0] > 10
      and vr["one"][1] and vr["one"][0] >= vr["before"][0] - 1
      and vr["one"][2] == [] and vr["one"][3] == 1
      and vr["two"][0] == ["battery none, read failed, samples again"]
      and vr["two"][1] is None, repr(vr))
check("VBAT-REVIEW: an empty-battery sign that raised is a diag line (bug tft "
      "sign), the board asleep all the same",
      _vr_ok and "bug" not in vr and vr["sign"][0] == "slept"
      and len(vr["sign"][1]) == 1 and "AttributeError" in vr["sign"][1][0], repr(vr))

# VBAT-R2: what the second review of the cutoff found.
# - A failed ADC read counted in the stray ones' count (_vb[5]): next to one
#   stray measurement it turned the verdict ("battery none": the history, the
#   time left, the charger's hold gone; "read failed" after one failure), and
#   under "none" it let one battery reading turn it back. Counted apart now
#   (_vb_err[1], failed reads in a row): one keeps the values whatever the
#   stray count, VBAT_AGAIN in a row are none.
# - At boot one failed read booted: a reset's charging start dropped (its boot
#   line then took it off RTC memory, and the running cutoff slept on the
#   charger), a low wake booted in full. Measured again now, as the running
#   cutoff lets one go; VBAT_AGAIN in a row boot, the start kept.
# - A brownout is a power-on to machine.reset_cause(): its boot's rise (the
#   cell resting back up off the load) started it, and the boot browned out
#   again before the running cutoff's first measurement. The chip's own reset
#   cause (RESET_STATE_REG through machine.mem32, mocked here) not its
#   power-on: no rise starts, its line says so.
_r2_ok = (all(hasattr(gl, n_) for n_ in ("_brownout", "RESET_STATE_REG"))
          and hasattr(gl._bat, "_vb_chg_load"))
_r2_saved = (gl._diag_write, gl.VBAT_CUTOFF, getattr(gl, "_USB_SOF", None), gl._tft,
             RTC.mem, _vu_m.deepsleep, gl._bat._vbat_read)
r2 = {}
_r2_ev = []


def _r2_boot(cause, seq, mem, rst=None, host=False, at=None):
    """_vbat_boot at cause, the measurements seq (V, one each; None: that
    read fails; ("w", V): the charger's swing around it), RTC memory mem,
    RESET_STATE_REG's cause rst (None: the chip's for cause), a USB host's
    SOFs or not, the clock at each measurement into the list at. -> (what
    it returned or "slept", _vb_chg, RTC memory after, the diag lines)."""
    _r2_ev[:] = []
    _VuMem.host, _VuMem.rst = host, rst
    _reset_cause[0] = cause
    RTC.mem = mem
    seq_ = list(seq)
    orig_ = _r2_saved[6]

    def _read(*a):
        if at is not None:
            at.append(_clock[0])
        x_ = seq_.pop(0) if len(seq_) > 1 else seq_[0]
        w_ = isinstance(x_, tuple)
        if w_:
            x_ = x_[1]
        _VbAdc.fail = OSError(5, "EIO") if x_ is None else None
        if x_ is not None:
            _VbAdc.uv = _vc_uv(x_, w_)
        try:
            return orig_(*a)
        finally:
            _VbAdc.fail = None
    gl._bat._vbat_read = _read
    _vb_reset()
    try:
        r_ = gl._bat._vbat_boot(*_vb_boot_args())
    except SystemExit:
        r_ = "slept"
    finally:
        gl._bat._vbat_read = orig_
        _reset_cause[0] = 1
        _VuMem.rst = None
    return r_, gl._bat._vb_chg[0], RTC.mem, list(_r2_ev)


try:
    _vu_m.ADC = _VbAdc
    _vu_m.mem32 = _VuMem()
    _vu_m.deepsleep = _vu_ds
    gl._diag_write = _r2_ev.append
    gl.VBAT_CUTOFF = 3.0
    gl._USB_SOF = True
    gl._tft = None
    _VuMem.host = False
    _r2_fail = OSError(5, "EIO")

    def _r2_seq(ops):
        """_vbat at each op 31 s apart: "s" steady 3.95 V, "w" the charger's
        swing, "f" a failed read. -> what each returned."""
        out_ = []
        for o_ in ops:
            _VbAdc.fail = _r2_fail if o_ == "f" else None
            out_.append(_vb_again(_VB_SWING if o_ == "w" else _VB_STEADY))
        _VbAdc.fail = None
        return out_
    _r2_bat = _vb_read(_VB_STEADY)
    gl._bugs.clear()
    r2["stray_fail"] = _r2_seq("wfs")
    _vb_read(_VB_STEADY)
    r2["fail_stray"] = _r2_seq("fwss")
    _vb_read(_VB_STEADY)
    r2["fail_fail"] = _r2_seq("ffs")
    _r2_none = _vb_read(_VB_SWING)
    r2["none_fail"] = (_r2_none, _r2_seq("fsw"))
    # at boot: a reset while it charged, its first read failed
    r2["reset_one"] = _r2_boot(2, [None, 2.96], b"0\nchg 2880")
    r2["reset_two"] = _r2_boot(2, [None, None, 2.96], b"0\nchg 2880")
    # a low wake, its first read failed: still measured, asleep again (its
    # bug line not written: a wake writes nothing)
    gl._bugs.clear()
    r2["wake_one"] = _r2_boot(4, [None, 2.95], b"0\nvbat 3000 2950 0 600 0")
    r2["wake_two"] = _r2_boot(4, [None, None, 2.95], b"0\nvbat 3000 2950 0 600 0")
    # a brownout's rise: asleep (software reset 3, the detector's 15), a true
    # power-on's starts
    r2["bo_sw"] = _r2_boot(1, [2.88, 2.92], b"0", rst=3)
    r2["bo_hw"] = _r2_boot(1, [2.88, 2.92], b"0", rst=0x0F)
    r2["pwr"] = _r2_boot(1, [2.88, 2.92], b"0", rst=1)
    gl._USB_SOF = False
    r2["not_s3"] = _r2_boot(1, [2.88, 2.92], b"0", rst=3)[0]
    gl._USB_SOF = True
    _VuMem.rst, _VuMem.fail = 3, ValueError("address")
    r2["bo_fail"] = gl._brownout()
    _VuMem.rst, _VuMem.fail = None, None
except Exception as e_:
    r2["bug"] = repr(e_)
    import traceback
    traceback.print_exc()
finally:
    for n_ in ("ADC", "mem32"):
        if hasattr(_vu_m, n_):
            delattr(_vu_m, n_)
    (gl._diag_write, gl.VBAT_CUTOFF, _r2_sof, gl._tft, RTC.mem, _vu_m.deepsleep,
     gl._bat._vbat_read) = _r2_saved
    if _r2_sof is not None:
        gl._USB_SOF = _r2_sof
    _VuMem.host, _VuMem.fail, _VuMem.rst = True, None, None
    _VbAdc.fail = None
    _vb_reset()
    _reset_cause[0] = 1
    gl._bat._vb_low[:] = [0]
    gl._bat._vb_chg[0] = None
_r2_b = (3.95, 0.01)
check("VBAT-R2: a failed ADC read is counted apart from the stray measurements: "
      "after a stray one, and before one, it keeps the values (the stray one "
      "let go, no verdict turned); two in a row are none",
      _r2_ok and "bug" not in r2
      and r2["stray_fail"] == [_r2_b, _r2_b, _r2_b]
      and r2["fail_stray"] == [_r2_b, _r2_b, _r2_b, _r2_b]
      and r2["fail_fail"] == [_r2_b, (None, None), _r2_b], repr(r2))
check("VBAT-R2: under the verdict none a failed read is no battery reading: one "
      "battery measurement after it is let go as a stray one",
      _r2_ok and "bug" not in r2 and r2["none_fail"][0][1] > gl.VBAT_SWING
      and r2["none_fail"][1] == [r2["none_fail"][0]] * 3, repr(r2))
check("VBAT-R2: at boot one failed read is measured again: a reset while it "
      "charged starts with its start kept; two in a row boot, the start kept "
      "all the same",
      _r2_ok and "bug" not in r2
      and r2["reset_one"][:2] == ("battery empty 2.96 V at boot, charging since "
                                  "2.88 V, not sleeping", 2880)
      and r2["reset_two"][:2] == (None, 2880), repr(r2))
check("VBAT-R2: a low wake whose first read failed still sleeps, counted and "
      "backed off (it booted in full, its wakes and backoff lost), its bug "
      "line not written; two in a row boot",
      _r2_ok and "bug" not in r2
      and r2["wake_one"][0] == "slept"
      and r2["wake_one"][2] == b"0\nvbat 3000 2950 1 1200 2950"
      and r2["wake_one"][3] == []
      and r2["wake_two"][0] is None, repr(r2))
check("VBAT-R2: a brownout (a power-on to reset_cause; the chip's own cause the "
      "software reset or the detector's) sleeps on its rise, counted in RTC "
      "memory; a true power-on's rise starts; no ESP32-S3 or a failed read: no "
      "brownout",
      _r2_ok and "bug" not in r2
      and r2["bo_sw"][0] == "slept" and r2["bo_hw"][0] == "slept"
      and r2["bo_sw"][2] == b"0\nvbat 3000 2920 0 600 0 1"
      and r2["pwr"][:2] == ("battery empty 2.88 -> 2.92 V at boot, charging, "
                            "not sleeping", 2880)
      and r2["not_s3"] == r2["pwr"][0] and r2["bo_fail"] is False, repr(r2))

# VBAT-R3: what the third review of the cutoff found.
# - A brownout boot over the cutoff started in full (a power-on's line), and
#   its load browned it out again before the running cutoff's measurements,
#   each boot writing (a .env VBAT_CUTOFF=2.9 is 70 mV over the 2.83 V the
#   board browned out at on 2026-11-28; the cell rests back up off the load).
#   Its line is a wake's first now (VBAT_RESUME).
# - Under the line it still wrote its diag line and lit the TFT, the load and
#   the write that could brown it out again, a line each boot: neither now,
#   the brownouts counted in RTC memory, said by the full boot's line.
# - One measurement over VBAT_SWING at boot booted a low wake in full: the
#   running cutoff's first sleep then lost its wakes, backoff and lift. One is
#   measured again now; VBAT_AGAIN in a row boot (USB without a battery).
# - A reset's rise started it as a power-on's does (and took over the start
#   kept, lower): a reset goes by the start kept alone.
# - A wake's failed read wrote its bug line (a wake writes nothing): said by
#   run() once it boots.
# - "battery none, read failed" after one failed read under the charger's
#   swing's none (the failures not its cause).
# - Untested: a failed read in the running cutoff's low count, between two
#   stray measurements, and apart at boot; the mock's register a power-on for
#   every reset cause, never failing (its own cause per reset now: _VU_RST).
_r3_ok = _r2_ok and hasattr(gl._bat, "_vb_bo") and hasattr(gl._bat, "_vb_bug")
_r3_saved = (gl._diag_write, gl.VBAT_CUTOFF, getattr(gl, "_USB_SOF", None), gl._tft,
             RTC.mem, _vu_m.deepsleep, gl._bat._vbat_sign, gl._close_file, gl._wf.wifi_stop,
             gl.flush, gl.ENV_FILE, gl._wdt, gl._diag_boot, gl.load_env)
r3 = {}


def _r3_ticks(secs, v, fail_at):
    """vbat_tick every s for secs s, the cell at v V, the reads failing at
    the seconds fail_at. -> the second it slept at, or None."""
    _vb_reset()
    gl._bat._vb_low[:] = [0]
    t0 = _clock[0]
    try:
        for t_ in range(secs + 1):
            _clock[0] = t0 + t_ * 1000
            _VbAdc.uv = _vc_uv(v)
            _VbAdc.fail = _r2_fail if t_ in fail_at else None
            try:
                gl._bat.vbat_tick(_clock[0])
            except SystemExit:
                return t_
    finally:
        _VbAdc.fail = None
    return None


try:
    _vu_m.ADC = _VbAdc
    _vu_m.mem32 = _VuMem()
    _vu_m.deepsleep = _vu_ds
    gl._diag_write = _r2_ev.append
    gl._bat._vbat_sign = lambda *a: _r2_ev.append(("sign",) + a)
    gl._close_file = lambda fx=None: True
    gl._wf.wifi_stop = lambda: None
    gl.flush = lambda *a, **k: None
    gl.VBAT_CUTOFF = 3.0
    gl._USB_SOF = True
    gl._tft = None
    _VuMem.host = False
    # the mock: each reset cause its chip's own
    r3["reg"] = []
    for c_ in (1, 2, 3, 4):
        _reset_cause[0] = c_
        r3["reg"].append((_VuMem()[gl.RESET_STATE_REG] & 0x3F, gl._brownout()))
    _reset_cause[0] = 1
    # a brownout over the cutoff: asleep under a wake's first line, counted,
    # nothing written; over that line, a true power-on and a reset boot
    r3["bo_over"] = _r2_boot(1, [3.03, 3.04], b"0", rst=3)
    r3["bo_full"] = _r2_boot(1, [3.55], b"0", rst=3)[0]
    r3["pwr_over"] = _r2_boot(1, [3.03], b"0")[0]
    r3["reset_over"] = _r2_boot(2, [3.03], b"0")[0]
    gl.VBAT_CUTOFF = 2.9
    r3["bo_290"] = _r2_boot(1, [2.94, 2.95], b"0", rst=3)[:3:2]
    gl.VBAT_CUTOFF = 3.0
    # under it: no line, no sign, the count goes on through a brownout and a
    # wake; the full boot's line says it, RTC memory cleared; a reset's and a
    # power-on's line and sign as before
    r3["bo_under"] = _r2_boot(1, [2.90], b"0", rst=3)
    r3["bo_again"] = _r2_boot(1, [2.90], r3["bo_under"][2], rst=0x0F)[2]
    r3["bo_wake"] = _r2_boot(4, [2.95], r3["bo_again"])[2]
    _r2_ev[:] = []
    RTC.mem = r3["bo_wake"]
    _reset_cause[0] = 4
    gl._diag_boot()
    _reset_cause[0] = 1
    r3["bo_line"] = ([ln for ln in _r2_ev if "boot cause" in ln], RTC.mem)
    r3["reset_under"] = _r2_boot(2, [2.90], b"0")
    r3["pwr_under"] = _r2_boot(1, [2.90], b"0")
    # a reset's rise: asleep (a power-on's starts), with a start kept too
    r3["reset_rise"] = _r2_boot(2, [2.88, 2.92], b"0")[::3]
    r3["wdt_rise"] = _r2_boot(3, [2.88, 2.92], b"0")[0]
    r3["reset_rise_chg"] = _r2_boot(2, [2.88, 2.92], b"0\nchg 2900")[:3]
    # a low wake's stray measurement over VBAT_SWING: measured again, asleep,
    # counted and backed off; two in a row boot; a battery one between
    r3["wake_wide"] = _r2_boot(4, [("w", 2.95), 2.95, 2.95],
                               b"0\nvbat 3000 2950 3 3600 2950")[:3:2]
    r3["wake_wide2"] = _r2_boot(4, [("w", 2.95), ("w", 2.95), 2.95],
                                b"0\nvbat 3000 2950 3 3600 2950")[0]
    r3["wake_wnwn"] = _r2_boot(4, [("w", 2.95), 2.95, ("w", 2.95), 2.95],
                               b"0\nvbat 3000 2950 3 3600 2950")[:3:2]
    r3["pwr_nobat"] = _r2_boot(1, [("w", 3.0)], b"0")[0]
    # failed reads apart at boot: the count starts again between them
    r3["wake_fnfn"] = _r2_boot(4, [None, 2.95, None, 2.95],
                               b"0\nvbat 3000 2950 0 600 0")[:3:2]
    # a wake that boots after two failed reads: not written by _vbat_boot,
    # by run() after .env, before the boot line
    gl._bugs.clear()
    gl._bat._vb_bug[0] = None
    r3["wake_boot"] = _r2_boot(4, [None, None, 2.95], b"0\nvbat 3000 2950 0 600 0")[::3]
    r3["wake_bug"] = gl._bat._vb_bug[0] is not None and gl._bat._vb_bug[0][0].startswith("bug vbat")
    _r3_env = os.path.join(diag_dir, "r3.env")
    with open(_r3_env, "w") as f_:
        f_.write("VBAT_CUTOFF=3.0\nDIAG=60\n")
    gl.ENV_FILE = _r3_env

    def _r3_db():
        _r2_ev.append("diag_boot")
        raise _VwStop()
    gl._diag_boot = _r3_db
    gl.load_env = lambda *a: _r2_ev.append("load_env") or _r3_saved[13](*a)
    gl._bugs.clear()
    _r2_ev[:] = []
    RTC.mem = b"0\nvbat 3000 2950 0 600 0"
    _reset_cause[0] = 4
    _VbAdc.fail = _r2_fail
    _vb_reset()
    gl._wdt = None
    try:
        gl.run()
        _r2_ev.append("returned")
    except SystemExit as e_:
        _r2_ev.append(("exit", str(e_)))
    except _VwStop:
        pass
    finally:
        _VbAdc.fail = None
        _reset_cause[0] = 1
    r3["run"] = [e for e in _r2_ev if e in ("load_env", "diag_boot")
                 or str(e).startswith("bug vbat")]
    gl._diag_boot, gl.load_env, gl.ENV_FILE = _r3_saved[12], _r3_saved[13], _r3_saved[10]
    gl._diag_write = _r2_ev.append
    # one failed read after the charger's swing turned the verdict none
    _vb_reset()
    gl._bat._vb_low[:] = [0]
    gl._bat._vb_err[1] = 0
    _VbAdc.uv = _VB_STEADY
    gl._bat._vb_sample(100)
    _vb_again(_VB_SWING)
    _vb_again(_VB_SWING)
    _r2_ev[:] = []
    _VbAdc.fail = _r2_fail
    _clock[0] += 31000
    gl._bat._vb_sample(200)
    _VbAdc.fail = None
    r3["swing_fail"] = ([ln for ln in _r2_ev if "battery none" in ln], gl._bat._vb_err[1])
    # the running cutoff: low, a failed read, low sleeps at the second low
    # one (VBAT_CUT_GAP); a failed read between two stray ones turns it
    r3["low_fail_low"] = _r3_ticks(60, 2.95, (5,))
    _vb_read(_VB_STEADY)
    r3["wfw"] = _r2_seq("wfw")
except Exception as e_:
    r3["bug"] = repr(e_)
    import traceback
    traceback.print_exc()
finally:
    for n_ in ("ADC", "mem32"):
        if hasattr(_vu_m, n_):
            delattr(_vu_m, n_)
    (gl._diag_write, gl.VBAT_CUTOFF, _r3_sof, gl._tft, RTC.mem, _vu_m.deepsleep,
     gl._bat._vbat_sign, gl._close_file, gl._wf.wifi_stop, gl.flush, gl.ENV_FILE, gl._wdt,
     gl._diag_boot, gl.load_env) = _r3_saved
    if _r3_sof is not None:
        gl._USB_SOF = _r3_sof
    _VuMem.host, _VuMem.fail, _VuMem.rst = True, None, None
    _VbAdc.fail = None
    _vb_reset()
    _reset_cause[0] = 1
    gl._bat._vb_low[:] = [0]
    gl._bat._vb_chg[0] = None
    if hasattr(gl._bat, "_vb_bug"):
        gl._bat._vb_bug[0] = None
check("VBAT-R3: the mock's RESET_STATE_REG is each reset cause's own (power-on 1, "
      "machine.reset 12, the WDT 7, deep sleep 5): only a power-on's is no "
      "brownout, so the boot goes by it at a power-on alone",
      _r3_ok and "bug" not in r3
      and r3["reg"] == [(1, False), (12, True), (7, True), (5, True)], repr(r3))
check("VBAT-R3: a brownout boot over the cutoff sleeps under a wake's first line "
      "(cutoff + VBAT_RESUME), counted in RTC memory, nothing written; over it "
      "it boots, and so do a true power-on and a reset over the cutoff",
      _r3_ok and "bug" not in r3
      and r3["bo_over"][0] == "slept" and r3["bo_over"][3] == []
      and r3["bo_over"][2] == b"0\nvbat 3000 3040 0 600 0 1"
      and r3["bo_290"] == ("slept", b"0\nvbat 2900 2950 0 600 0 1")
      and r3["bo_full"] is None and r3["pwr_over"] is None
      and r3["reset_over"] is None, repr(r3))
check("VBAT-R3: a brownout boot under the cutoff writes no diag line and shows no "
      "sign, its count going on through brownouts and wakes and said by the "
      "full boot's line; a reset's and a power-on's sleep write and show them",
      _r3_ok and "bug" not in r3
      and r3["bo_under"][0] == "slept" and r3["bo_under"][3] == []
      and r3["bo_under"][2] == b"0\nvbat 3000 2900 0 600 0 1"
      and r3["bo_again"] == b"0\nvbat 3000 2900 0 600 0 2"
      and r3["bo_wake"] == b"0\nvbat 3000 2900 1 1200 2950 2"
      and len(r3["bo_line"][0]) == 1
      and r3["bo_line"][0][0].endswith(" cut 2.90 wakes 1 last 2.95 brownouts 2")
      and r3["bo_line"][1] == b"0"
      and r3["reset_under"][0] == "slept"
      and r3["reset_under"][2] == b"0\nvbat 3000 2900 0 600 0"
      and r3["reset_under"][3] == ["battery empty 2.90 V at boot, sleeping",
                                   ("sign", None, gl.VBAT_SIGN_BOOT, gl.TFT_LIGHT)]
      and r3["pwr_under"][3] == r3["reset_under"][3], repr(r3))
check("VBAT-R3: a reset's rise does not start it (a power-on's does): it goes by "
      "the charging start kept alone, which it keeps",
      _r3_ok and "bug" not in r3
      and r3["reset_rise"] == ("slept", ["battery empty 2.92 V at boot, sleeping",
                                         ("sign", None, gl.VBAT_SIGN_BOOT,
                                          gl.TFT_LIGHT)])
      and r3["wdt_rise"] == "slept"
      and r3["reset_rise_chg"][0] == "slept"
      and r3["reset_rise_chg"][2] == b"0\nvbat 3000 2920 0 600 0", repr(r3))
check("VBAT-R3: one measurement over VBAT_SWING at a low wake is measured again: "
      "asleep, counted and backed off (a battery one between does not start "
      "the count again); two in a row boot, so does USB without a battery",
      _r3_ok and "bug" not in r3
      and r3["wake_wide"] == ("slept", b"0\nvbat 3000 2950 4 3600 2950")
      and r3["wake_wide2"] is None
      and r3["wake_wnwn"] == ("slept", b"0\nvbat 3000 2950 4 3600 2950")
      and r3["pwr_nobat"] is None, repr(r3))
check("VBAT-R3: failed reads apart at boot are no two in a row: a low wake with "
      "a battery reading between them sleeps",
      _r3_ok and "bug" not in r3
      and r3["wake_fnfn"] == ("slept", b"0\nvbat 3000 2950 1 1200 2950"), repr(r3))
check("VBAT-R3: a wake's failed read is not written by the battery check; once the "
      "wake boots run() says it, after .env, before the boot line",
      _r3_ok and "bug" not in r3
      and r3["wake_boot"] == (None, []) and r3["wake_bug"]
      and len(r3["run"]) == 3 and r3["run"][0] == "load_env"
      and str(r3["run"][1]).startswith("bug vbat OSError")
      and r3["run"][2] == "diag_boot", repr(r3))
check("VBAT-R3: one failed read after the charger's swing turned the verdict none "
      "is no 'read failed' (the swing the none)",
      _r3_ok and "bug" not in r3
      and r3["swing_fail"] == (["battery none, samples again"], 1), repr(r3))
check("VBAT-R3: the running cutoff's low count goes on over a failed read (asleep "
      "at the second low one, VBAT_CUT_GAP on); a failed read between two stray "
      "measurements does not start their count again",
      _r3_ok and "bug" not in r3
      and r3["low_fail_low"] == 2 * gl.VBAT_CUT_GAP
      and r3["wfw"][:2] == [_r2_b, _r2_b] and r3["wfw"][2][1] > gl.VBAT_SWING,
      repr(r3))

# VBAT-R4: what the fourth review of the cutoff found.
# - A brownout's boot took a wake's line (cutoff + VBAT_RESUME) at any
#   charge: one glitch (the SH1.25 plug jolted, a slow power-up) at 3.45 V,
#   20 %, slept until the charger, writing and showing nothing. Its first
#   reading under the cutoff + VBAT_BO_BAND takes it now; at the band or
#   over, the power-on's line (the cutoff).
# - Its failed read wrote its bug line (it writes nothing): kept in
#   _vb_bug as a wake's, said by run() once it boots.
# - The import turned the GNSS's rail on for it (only a wake kept it off):
#   the receiver, its LNA and the TFT on from the import to its sleep, the
#   cell at its weakest. Off now (_dark), the UART's TX an input, both
#   given back by run() once it boots.
# - Untested: the boot's measurements VBAT_BOOT_GAP apart (the mock gave one
#   a call, whatever the clock), their count, the watchdog fed between them;
#   a brownout with a reset's charging start in RTC memory; the charging
#   wait's end at the cutoff + VBAT_BOOT_RISE exactly, and a wide one not.
_r4_ok = _r3_ok and hasattr(gl, "_dark")
_r4_saved = (gl._diag_write, gl.VBAT_CUTOFF, getattr(gl, "_USB_SOF", None), gl._tft,
             RTC.mem, _vu_m.deepsleep, gl._bat._vbat_sign, gl._wdt, gl._bat._vbat_read,
             gl._diag_boot, gl.ENV_FILE)
r4 = {}


class _R4Wdt(object):
    def feed(self):
        _r2_ev.append(("feed", _clock[0]))


try:
    _vu_m.ADC = _VbAdc
    _vu_m.mem32 = _VuMem()
    _vu_m.deepsleep = _vu_ds
    gl._diag_write = _r2_ev.append
    gl._bat._vbat_sign = lambda *a: _r2_ev.append(("sign",) + a)
    gl.VBAT_CUTOFF = 3.0
    gl._USB_SOF = True
    gl._tft = None
    _VuMem.host = False
    # a brownout's boot over the band: the power-on's line; under it a
    # wake's; the first measurement on the battery decides
    r4["bo_345"] = _r2_boot(1, [3.45, 3.45], b"0", rst=3)
    r4["bo_band"] = _r2_boot(1, [3.20], b"0", rst=0x0F)[0]
    r4["bo_under"] = _r2_boot(1, [3.19], b"0", rst=3)
    r4["bo_first"] = _r2_boot(1, [3.10, 3.25], b"0", rst=3)[:3:2]
    r4["bo_fail_over"] = _r2_boot(1, [None, 3.45], b"0", rst=3)[0]
    r4["bo_wide_over"] = _r2_boot(1, [("w", 3.0), 3.45], b"0", rst=3)[0]
    gl.VBAT_CUTOFF = 2.9
    r4["bo_290"] = (_r2_boot(1, [3.20], b"0", rst=3)[0],
                    _r2_boot(1, [3.19], b"0", rst=3)[:3:2])
    gl.VBAT_CUTOFF = 3.0
    # a brownout's failed read: not written, kept for run(); under the line
    # asleep, over it booted (run() says it)
    gl._bugs.clear()
    gl._bat._vb_bug[0] = None
    r4["bo_fail"] = _r2_boot(1, [None, 2.95], b"0", rst=3)
    r4["bo_fail_bug"] = (gl._bat._vb_bug[0] is not None
                         and gl._bat._vb_bug[0][0].startswith("bug vbat OSError"))
    gl._bat._vb_bug[0] = None
    r4["pwr_fail"] = _r2_boot(1, [None, 2.95], b"0", rst=1)[3]
    gl._bugs.clear()
    # a brownout with a reset's charging start in RTC memory: asleep, the
    # start not its (a power-on's); the reset starts by it
    r4["bo_chg"] = _r2_boot(1, [2.98, 2.98], b"0\nchg 2880", rst=3)
    r4["reset_chg"] = _r2_boot(2, [2.98, 2.98], b"0\nchg 2880")
    # the boot's measurements: VBAT_BOOT_GAP apart on the clock, the watchdog
    # fed after the gap; a charger's rise of 40 mV a second starts a power-on
    # (no gap: no rise), a low wake reads VBAT_AGAIN measurements, no more
    _r4_reads = []
    _r4_orig = _r4_saved[8]

    def _r4_read(*a):
        _r4_reads.append(_clock[0])
        _r2_ev.append(("read", _clock[0]))
        _VbAdc.uv = _vc_uv(2.88 + 0.04 * (_clock[0] - _r4_t0[0]) / 1000.0)
        return _r4_orig(*a)

    def _r4_boot(cause, mem):
        _r4_reads[:] = []
        _r2_ev[:] = []
        _VbAdc.made[:] = []
        _r4_t0[0] = _clock[0]
        _reset_cause[0] = cause
        RTC.mem = mem
        _vb_reset()
        _r4_n = [0]
        _r4_ru = _VbAdc.read_uv

        def _cnt(self_):
            _r4_n[0] += 1
            return _r4_ru(self_)
        _VbAdc.read_uv = _cnt
        try:
            r_ = gl._bat._vbat_boot(*_vb_boot_args())
        except SystemExit:
            r_ = "slept"
        finally:
            _VbAdc.read_uv = _r4_ru
            _reset_cause[0] = 1
        return (r_, [t_ - _r4_t0[0] for t_ in _r4_reads], _r4_n[0],
                [(e_[0], e_[1] - _r4_t0[0]) for e_ in _r2_ev
                 if isinstance(e_, tuple) and e_[0] in ("read", "feed")])
    _r4_t0 = [0]
    gl._bat._vbat_read = _r4_read
    gl._wdt = _R4Wdt()
    r4["gap_pwr"] = _r4_boot(1, b"0")
    r4["gap_wake"] = _r4_boot(4, b"0\nvbat 3000 2950 0 600 0")[1:3]
    gl._bat._vbat_read = _r4_orig
    gl._wdt = _r4_saved[7]
    # the charging wait ends at the cutoff + VBAT_BOOT_RISE exactly, not 10
    # mV under; a wide measurement over it (the charger's swing, its median
    # 3.11 V) does not end it
    _r4_end = []
    for x_, w_ in ((3.03, False), (3.02, False), (3.20, True)):
        RTC.mem = b"0\nchg 2880"
        gl._bat._vb_chg[0] = 2880
        _VbAdc.uv = _vc_uv(x_, w_)
        _vb_reset()
        gl._bat._vb_low[:] = [0]
        gl._bat._vbat()
        _r4_end.append((gl._bat._vb_chg[0], RTC.mem))
    r4["chg_end"] = _r4_end
    gl._bat._vb_chg[0] = None
    # run(): a brownout's boot that goes on turns Vext on and gives the
    # UART its TX back
    _r4_env = os.path.join(diag_dir, "r4.env")
    with open(_r4_env, "w") as f_:
        f_.write("VBAT_CUTOFF=3.0\nDIAG=60\n")
    gl.ENV_FILE = _r4_env
    _r4_ui = "init" in vars(gl._rcv.uart)   # (the mock's: none, or a check's)
    _r4_uo = getattr(gl._rcv.uart, "init", None)

    def _r4_db():
        _r2_ev.append("diag_boot")
        raise _VwStop()
    gl._diag_boot = _r4_db
    gl._rcv.uart.init = lambda *a, **k: _r2_ev.append(("uart_init", k))
    _r2_ev[:] = []
    _pin_levels[:] = []
    RTC.mem = b"0"
    _reset_cause[0] = 1
    _VuMem.rst = 3
    _VbAdc.uv = _vc_uv(3.45)
    _vb_reset()
    gl._wdt = None
    try:
        gl.run()
        _r2_ev.append("returned")
    except SystemExit as e_:
        _r2_ev.append(("exit", str(e_)))
    except _VwStop:
        pass
    finally:
        _VuMem.rst = None
        if _r4_ui:
            gl._rcv.uart.init = _r4_uo
        else:
            del gl._rcv.uart.init
    r4["run"] = ([lv[1] for lv in _pin_levels if lv[0] == gl.HELTEC_VEXT],
                 [e_ for e_ in _r2_ev if e_ == "diag_boot"
                  or isinstance(e_, tuple) and e_[0] in ("uart_init", "exit")])
except Exception as e_:
    r4["bug"] = repr(e_)
    import traceback
    traceback.print_exc()
finally:
    for n_ in ("ADC", "mem32"):
        if hasattr(_vu_m, n_):
            delattr(_vu_m, n_)
    (gl._diag_write, gl.VBAT_CUTOFF, _r4_sof, gl._tft, RTC.mem, _vu_m.deepsleep,
     gl._bat._vbat_sign, gl._wdt, gl._bat._vbat_read, gl._diag_boot, gl.ENV_FILE) = _r4_saved
    if _r4_sof is not None:
        gl._USB_SOF = _r4_sof
    _VuMem.host, _VuMem.fail, _VuMem.rst = True, None, None
    _VbAdc.fail = None
    _vb_reset()
    _reset_cause[0] = 1
    gl._bat._vb_low[:] = [0]
    gl._bat._vb_chg[0] = None
    if hasattr(gl._bat, "_vb_bug"):
        gl._bat._vb_bug[0] = None
# The import on a brownout's boot: an ESP32-S3 (sys.platform, os.uname), the
# chip's own cause the brownout interrupt's software reset; then a true
# power-on, then the host's import back
_r4_imp = {}
_r4_os = (sys.platform, os.uname, getattr(sys.modules["machine"], "mem32", None))
try:
    sys.platform = "esp32"
    os.uname = lambda: types.SimpleNamespace(
        machine="Heltec Wireless Tracker with ESP32S3")
    sys.modules["machine"].mem32 = _VuMem()
    for rst_ in (3, 1):
        _VuMem.rst = rst_
        _reset_cause[0] = 1
        _pin_levels[:] = []
        _pin_modes[:] = []
        try:
            gl = _reload_logger()
        finally:
            _reset_cause[0] = 1
        _r4_imp[rst_] = ([lv[1] for lv in _pin_levels if lv[0] == gl.HELTEC_VEXT],
                         [m_ for n_, m_ in _pin_modes if n_ == gl._rcv.GPS_TX])
except Exception as e_:
    _r4_imp["bug"] = repr(e_)
    import traceback
    traceback.print_exc()
finally:
    sys.platform, os.uname = _r4_os[0], _r4_os[1]
    if _r4_os[2] is None:
        if hasattr(sys.modules["machine"], "mem32"):
            delattr(sys.modules["machine"], "mem32")
    else:
        sys.modules["machine"].mem32 = _r4_os[2]
    _VuMem.rst = None
    gl = _reload_logger()
check("VBAT-R4: a brownout's boot whose first measurement on the battery is at "
      "VBAT_BO_KNEE or over boots on the power-on's line (a "
      "glitch at 3.45 V slept until the charger); under it a wake's line, "
      "the first measurement deciding (a failed read or a wide one not)",
      _r4_ok and "bug" not in r4
      and r4["bo_345"] == (None, None, b"0", [])
      and r4["bo_band"] is None
      and r4["bo_under"] == ("slept", None, b"0\nvbat 3000 3190 0 600 0 1", [])
      and r4["bo_first"] == ("slept", b"0\nvbat 3000 3250 0 600 0 1")
      and r4["bo_fail_over"] is None and r4["bo_wide_over"] is None
      and r4["bo_290"] == (None, ("slept", b"0\nvbat 2900 3190 0 600 0 1")),
      repr(r4))
check("VBAT-R4: a brownout's failed read is not written: under the line it "
      "sleeps with no diag line, the bug line kept for run(); a power-on's "
      "is written as before",
      _r4_ok and "bug" not in r4
      and r4["bo_fail"] == ("slept", None, b"0\nvbat 3000 2950 0 600 0 1", [])
      and r4["bo_fail_bug"]
      and len(r4["pwr_fail"]) == 3 and r4["pwr_fail"][0].startswith("bug vbat OSError")
      and r4["pwr_fail"][1] == "battery empty 2.95 V at boot, sleeping", repr(r4))
check("VBAT-R4: a brownout does not go by a reset's charging start in RTC "
      "memory (asleep, nothing written); the reset starts by it",
      _r4_ok and "bug" not in r4
      and r4["bo_chg"] == ("slept", None, b"0\nvbat 3000 2980 0 600 0 1", [])
      and r4["reset_chg"] == ("battery empty 2.98 V at boot, charging since 2.88 V, "
                              "not sleeping", 2880, b"0\nchg 2880", []), repr(r4))
check("VBAT-R4: the boot's measurements are VBAT_BOOT_GAP apart on the clock, "
      "VBAT_AGAIN of VBAT_N reads, the watchdog fed after the gap: a charger's "
      "rise over the gap starts a power-on; a low wake reads no more",
      _r4_ok and "bug" not in r4
      and r4["gap_pwr"][0] == "battery empty 2.88 -> 2.92 V at boot, charging, "
                              "not sleeping"
      and r4["gap_pwr"][1] == [i_ * gl.VBAT_BOOT_GAP for i_ in range(gl.VBAT_AGAIN)]
      and r4["gap_pwr"][2] == gl.VBAT_AGAIN * gl.VBAT_N
      and r4["gap_pwr"][3][:3] == [("read", 0), ("feed", gl.VBAT_BOOT_GAP),
                                   ("read", gl.VBAT_BOOT_GAP)]
      and r4["gap_wake"] == ([i_ * gl.VBAT_BOOT_GAP for i_ in range(gl.VBAT_AGAIN)],
                             gl.VBAT_AGAIN * gl.VBAT_N), repr(r4))
check("VBAT-R4: the charging wait ends at a measurement of the cutoff + "
      "VBAT_BOOT_RISE exactly (taken off RTC memory), not 10 mV under it, nor "
      "at a wide one over it",
      _r4_ok and "bug" not in r4
      and r4["chg_end"] == [(None, b"0"), (2880, b"0\nchg 2880"),
                            (2880, b"0\nchg 2880")], repr(r4))
check("VBAT-R4: the import keeps the GNSS's rail off on a brownout's boot (the "
      "UART's TX an input), on at a true power-on; run() turns it on and "
      "gives the TX back once the brownout's boot goes on",
      _r4_ok and "bug" not in r4 and "bug" not in _r4_imp
      and _r4_imp.get(3) == ([0], [Pin.IN]) and _r4_imp.get(1) == ([1], [])
      and r4["run"][0] == [1]
      and r4["run"][1] == [("uart_init", {"tx": 34, "rx": 33}), "diag_boot"],
      repr((r4, _r4_imp)))

# VBAT-R5: what the fifth review of the cutoff found.
# - The brownout's band was the cutoff + 0.2 V: at a .env cutoff of 3.4 V one
#   glitch at 3.55 V (40 %) slept until the charger, writing and showing
#   nothing (3.3 V: 3.45 V, 20 %). The knee now (VBAT_BO_KNEE, 3.2 V; the
#   cutoff when higher).
# - Over it a brownout booted in full every time, nothing kept between the
#   boots: a cell resting over the knee that browned out under the run's
#   load looped as on 2026-11-28 (each boot a line). Its first reading is
#   marked in RTC memory ("bo <mV>") until its run held BOOT_OK_MS: a second
#   brownout before that takes a wake's line. Its boot line was a true
#   power-on's: "brownout V" on it now.
# - .env's own lines (load_env: an ANSI comment, a key not ASCII, a read
#   stopped) went to the diag before the battery check: a brownout's boot
#   that slept wrote one each boot. Into said now, as the refusals.
# - Untested: a brownout on a USB host; the gap before a failed or a wide
#   read's second measurement; run() saying a brownout boot's failed read;
#   a low wake without its state in RTC memory writing nothing; two failed
#   reads in a row ending the running cutoff's low count.
_r5_saved = (gl._diag_write, gl.VBAT_CUTOFF, getattr(gl, "_USB_SOF", None), gl._tft,
             RTC.mem, _vu_m.deepsleep, gl._bat._vbat_sign, gl._wdt, gl._bat._vbat_read,
             gl.ENV_FILE, gl._wf._gps_sys_env, gl._close_file, gl._wf.wifi_stop, gl.flush)
r5 = {}


def _r5_run(rst, seq, mem=b"0"):
    """run() at a power-on, RESET_STATE_REG's cause rst, the measurements
    seq (as _r2_boot's), RTC memory mem, the .env with an ANSI comment,
    stopped after the boot line. -> (the diag lines and "slept", RTC memory
    after)."""
    _r2_ev[:] = []
    RTC.mem = mem
    _reset_cause[0] = 1
    _VuMem.rst = rst
    seq_ = list(seq)

    def _read(*a):
        x_ = seq_.pop(0) if len(seq_) > 1 else seq_[0]
        _VbAdc.fail = OSError(5, "EIO") if x_ is None else None
        if x_ is not None:
            _VbAdc.uv = _vc_uv(x_)
        try:
            return _r5_saved[8](*a)
        finally:
            _VbAdc.fail = None
    gl._bat._vbat_read = _read
    _vb_reset()
    gl._wdt = None
    gl._bugs.clear()
    if hasattr(gl._bat, "_vb_bug"):
        gl._bat._vb_bug[0] = None
    try:
        gl.run()
        _r2_ev.append("returned")
    except SystemExit:
        _r2_ev.append("slept")
    except _VwStop:
        pass
    finally:
        gl._bat._vbat_read = _r5_saved[8]
        _VuMem.rst = None
    return [e_ for e_ in _r2_ev if isinstance(e_, str)], RTC.mem


try:
    _vu_m.ADC = _VbAdc
    _vu_m.mem32 = _VuMem()
    _vu_m.deepsleep = _vu_ds
    gl._diag_write = _r2_ev.append
    gl._bat._vbat_sign = lambda *a: _r2_ev.append(("sign",) + a)
    gl._close_file = lambda fx=None: True
    gl._wf.wifi_stop = lambda: None
    gl.flush = lambda *a, **k: None
    gl.VBAT_CUTOFF = 3.0
    gl._USB_SOF = True
    gl._tft = None
    _VuMem.host = False
    # the knee, not the cutoff + 0.2 V: a .env cutoff of 3.4 V or 3.3 V
    gl.VBAT_CUTOFF = 3.4
    r5["k340"] = (_r2_boot(1, [3.55, 3.55], b"0", rst=3),
                  _r2_boot(1, [3.45, 3.45], b"0", rst=3)[0])
    gl.VBAT_CUTOFF = 3.3
    r5["k330"] = (_r2_boot(1, [3.45, 3.45], b"0", rst=3)[0],
                  _r2_boot(1, [3.29, 3.29], b"0", rst=3)[:3:2])
    gl.VBAT_CUTOFF = 3.0
    # a second brownout before the first one's run held: the wake's line at
    # any reading; a true power-on goes by the cutoff
    r5["again"] = (_r2_boot(1, [3.45, 3.45], b"0\nbo 3450", rst=3),
                   _r2_boot(1, [3.55], b"0\nbo 3450", rst=3)[0],
                   _r2_boot(1, [3.45], b"0\nbo 3450", rst=1)[0])
    # a brownout on a USB host: it boots, nothing kept; without one asleep
    r5["bo_host"] = (_r2_boot(1, [2.95], b"0", rst=3, host=True),
                     _r2_boot(1, [2.95], b"0", rst=3)[0])
    # a low wake without its state in RTC memory: asleep, nothing written
    r5["wake_nostate"] = _r2_boot(4, [2.95], b"0")
    # a failed or a wide read measured again VBAT_BOOT_GAP on, fed first
    gl._wdt = _R4Wdt()
    r5["gap"] = []
    for sq_ in ([None, 2.95], [("w", 2.95), 2.95]):
        _r5_at = []
        _r5_t0 = _clock[0]
        g_ = _r2_boot(4, sq_, b"0\nvbat 3000 2950 0 600 0", at=_r5_at)
        r5["gap"].append((g_[0], g_[2], [t_ - _r5_t0 for t_ in _r5_at],
                          [e_[1] - _r5_t0 for e_ in g_[3]
                           if isinstance(e_, tuple) and e_[0] == "feed"]))
    gl._wdt = None
    # the running cutoff: low at 0 s, failed reads at 5 and 10 s (none: the
    # count ends, the next one 30 s on), then low ones again: asleep at
    # their second (one failed read: at the second low one, 10 s)
    r5["low_ffl"] = (_r3_ticks(60, 2.95, (5, 10)), _r3_ticks(60, 2.95, (5,)))
    # run(): the .env's own line waits for the battery check
    _r5_env = os.path.join(diag_dir, "r5.env")
    with open(_r5_env, "wb") as f_:
        f_.write(b"VBAT_CUTOFF=3.0\nDIAG=60\nSSID_HOME=1 # otthoni h\xe1l\xf3zat\n")
    gl.ENV_FILE = _r5_env
    _r5_ui = "init" in vars(gl._rcv.uart)
    _r5_uo = getattr(gl._rcv.uart, "init", None)
    gl._rcv.uart.init = lambda *a, **k: None

    def _r5_stop(*a):
        raise _VwStop()
    gl._wf._gps_sys_env = _r5_stop
    try:
        r5["run_under"] = _r5_run(3, [3.10, 3.10])
        r5["run_go"] = _r5_run(3, [None, 3.45])
        gl._boot_ok_done = False
        gl._boot_ok()
        r5["run_ok"] = RTC.mem
        r5["run_again"] = _r5_run(3, [3.45, 3.45], r5["run_go"][1])
        r5["run_pwr"] = _r5_run(1, [3.45])
    finally:
        if _r5_ui:
            gl._rcv.uart.init = _r5_uo
        else:
            del gl._rcv.uart.init
except Exception as e_:
    r5["bug"] = repr(e_)
    import traceback
    traceback.print_exc()
finally:
    for n_ in ("ADC", "mem32"):
        if hasattr(_vu_m, n_):
            delattr(_vu_m, n_)
    (gl._diag_write, gl.VBAT_CUTOFF, _r5_sof, gl._tft, RTC.mem, _vu_m.deepsleep,
     gl._bat._vbat_sign, gl._wdt, gl._bat._vbat_read, gl.ENV_FILE, gl._wf._gps_sys_env,
     gl._close_file, gl._wf.wifi_stop, gl.flush) = _r5_saved
    if _r5_sof is not None:
        gl._USB_SOF = _r5_sof
    _VuMem.host, _VuMem.fail, _VuMem.rst = True, None, None
    _VbAdc.fail = None
    _vb_reset()
    _reset_cause[0] = 1
    gl._bat._vb_low[:] = [0]
    gl._bat._vb_chg[0] = None
    gl._boot_ok_done = False
    for n_ in ("_vb_bug", "_vb_bo_go"):
        if hasattr(gl._bat, n_):
            getattr(gl._bat, n_)[0] = None
_r5_env_ln = "env SSID_HOME: its comment not UTF-8, dropped"
check("VBAT-R5: a brownout's boot goes by the knee, not the cutoff + 0.2 V: at a "
      ".env cutoff of 3.4 V it boots at 3.55 V and 3.45 V (it slept at 3.55 V, "
      "40 %, until the charger), at 3.3 V at 3.45 V; under the cutoff a wake's "
      "line",
      "bug" not in r5
      and r5["k340"] == ((None, None, b"0", []), None)
      and r5["k330"] == (None, ("slept", b"0\nvbat 3300 3290 0 600 0 1")), repr(r5))
check("VBAT-R5: a brownout's boot that goes on is marked in RTC memory before the "
      "GNSS's rail is on and says its first reading on its boot line; a second "
      "brownout before the run held BOOT_OK_MS takes a wake's line at any reading "
      "(the loop of 42 boots a minute over the knee), over it boots; the held run "
      "takes the mark off; a true power-on neither marks nor goes by it",
      "bug" not in r5
      and r5["again"] == (("slept", None, b"0\nvbat 3000 3450 0 600 0 1", []), None, None)
      and r5["run_go"][1] == b"0\nbo 3450"
      and len([l_ for l_ in r5["run_go"][0] if l_.startswith("boot cause 1 ")]) == 1
      and [l_ for l_ in r5["run_go"][0]
           if l_.startswith("boot cause 1 ")][0].endswith(" brownout 3.45")
      and r5["run_ok"] == b"0"
      and r5["run_again"] == (["slept"], b"0\nvbat 3000 3450 0 600 0 1")
      and r5["run_pwr"][1] == b"0"
      and [l_ for l_ in r5["run_pwr"][0] if l_.startswith("boot cause")] != []
      and not any("brownout" in l_ for l_ in r5["run_pwr"][0]), repr(r5))
check("VBAT-R5: a brownout's boot under the knee writes nothing, .env's own line "
      "too (said once a boot goes on, before the battery check's lines); one "
      "that goes on says its failed read (run(), before the boot line)",
      "bug" not in r5
      and r5["run_under"] == (["slept"], b"0\nvbat 3000 3100 0 600 0 1")
      and len(r5["run_go"][0]) == 3 and r5["run_go"][0][0] == _r5_env_ln
      and r5["run_go"][0][1].startswith("bug vbat OSError")
      and r5["run_go"][0][2].startswith("boot cause 1 ")
      and r5["run_pwr"][0][0] == _r5_env_ln, repr(r5))
check("VBAT-R5: a brownout on a USB host's SOFs boots, nothing kept; a low wake "
      "without its state in RTC memory sleeps writing and showing nothing",
      "bug" not in r5
      and r5["bo_host"] == (("battery empty 2.95 V at boot, on USB, not sleeping",
                             None, b"0", []), "slept")
      and r5["wake_nostate"] == ("slept", None, b"0\nvbat 3000 2950 1 1200 2950", []),
      repr(r5))
check("VBAT-R5: a failed or a wide read at boot is measured again VBAT_BOOT_GAP "
      "on, the watchdog fed first; VBAT_AGAIN failed reads in a row end the "
      "running cutoff's low count (asleep at the second low one after them, not "
      "the first)",
      "bug" not in r5
      and r5["gap"] == [("slept", b"0\nvbat 3000 2950 1 1200 2950",
                         [0, gl.VBAT_BOOT_GAP, 2 * gl.VBAT_BOOT_GAP],
                         [gl.VBAT_BOOT_GAP, 2 * gl.VBAT_BOOT_GAP])] * 2
      and r5["low_ffl"] == (10 + 30 + gl.VBAT_CUT_GAP, 2 * gl.VBAT_CUT_GAP), repr(r5))

# MAP-ENV: the status page's map tiles and reverse geocoder from .env
# (MAP_TILES, MAP_GEOCODE): status.json carries them only when set, "0" /
# "off" turns one off (""), a value the page could not put into an
# <img src="..."> as it is is refused with a diag line, the default kept
_me_said = []
_me_say = gl._say
gl._say = _me_said.append
try:
    _me = {}
    gl._map_env({})
    _me["unset"] = (gl.MAP_TILES, gl.MAP_GEOCODE, gl._map_json())
    gl._map_env({"MAP_TILES": "https://tiles.example.org/osm/",
                 "MAP_GEOCODE": "http://192.168.1.5:2322/reverse"})
    _me["set"] = (gl.MAP_TILES, gl.MAP_GEOCODE,
                  json.loads("{" + gl._map_json()[1:] + "}"))
    gl._map_env({"MAP_TILES": "off", "MAP_GEOCODE": "0"})
    _me["off"] = (gl.MAP_TILES, gl.MAP_GEOCODE, gl._map_json())
    _me["bad"] = []
    for k_, v_ in (("MAP_TILES", "https://tiles.example.org/osm"),      # no /
                   ("MAP_TILES", 'https://x.org/"><script>/'),
                   ("MAP_TILES", "ftp://x.org/"),
                   ("MAP_TILES", "https://"),
                   ("MAP_GEOCODE", "https://x.org/a b"),
                   ("MAP_GEOCODE", "https://x.org/" + "a" * gl.MAP_URL_MAX),
                   ("MAP_GEOCODE", "javascript:alert(1)")):
        del _me_said[:]
        gl._map_env({k_: v_})
        _me["bad"].append((gl.MAP_TILES, gl.MAP_GEOCODE, len(_me_said),
                           all(v_ not in l_ for l_ in _me_said)))
    gl.MAP_TILES = "https://t.example/"
    _me_parts = "".join(gl._web_json_parts([], []))
    gl.MAP_TILES = None
    _me["json"] = json.loads(_me_parts).get("map_tiles")
finally:
    gl._say = _me_say
    gl.MAP_TILES = gl.MAP_GEOCODE = None
check("MAP-ENV: MAP_TILES / MAP_GEOCODE unset send nothing (the page's "
      "defaults), set go into status.json, 0/off are off (\"\")",
      _me["unset"] == (None, None, "")
      and _me["set"] == ("https://tiles.example.org/osm/",
                         "http://192.168.1.5:2322/reverse",
                         {"map_tiles": "https://tiles.example.org/osm/",
                          "map_geocode": "http://192.168.1.5:2322/reverse"})
      and _me["off"] == ("", "", ',"map_tiles":"","map_geocode":""')
      and _me["json"] == "https://t.example/", repr(_me))
check("MAP-ENV: a tile URL without its closing /, a quote or a space, not "
      "http(s), no host or too long is refused: one diag line without the "
      "value, the page's default",
      _me["bad"] == [(None, None, 1, True)] * 7, repr(_me["bad"]))
