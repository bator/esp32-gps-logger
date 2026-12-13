# Part 9 of the suite (tests/test_gps_logger.py runs it): see
# tests/suite/README.md. Run in the runner's namespace, in order.

_uc_feed(hl, _nmea("GPGSV,1,1,01,14,77,011,50,1"))
_uc_feed(hl, _nmea("GPGSV,1,1,01,14,77,011,50,1"))
_again = [v[1] for v in hl.st["svs"]] == [50]
check("UC-GSV: one list from a round: a satellite once with its strongest band, "
      "used from GSA, with its system's id; GSV is no sentence the "
      "setup turned off",
      _svs.get((0, 14)) == (14, 44, 77, 11, True, False, 0, 40, 44)
      and _svs.get((0, 17)) == (17, 35, 56, 319, True, False, 0, 35, 0)
      and _svs.get((0, 30)) == (30, 0, 36, 201, False, False, 0, 0, 0)
      and _svs.get((3, 25)) == (25, 38, 75, 249, True, False, 3, 38, 0)
      and _svs.get((2, 13)) == (13, 0, 42, 203, False, False, 2, 0, 0)
      and _e1 == 0 and hl.st["extra"] == 0, repr((_svs, _e1, hl.st["extra"])))
# each band's C/N0 on its own: L1/E1/B1I and L5/E5a/B2a by GSV's signal id
# (UFirebird II table 1-3: Galileo E5a is 1, E1 is 7); a hex id (BDS B2I "B")
# is no band and no broken sentence
_clock[0] += hl._rcv.GSV_EVERY * 1000 + 1
_eb = hl.st["err"]
_uc_feed(hl, _nmea("GPGSV,1,1,01,14,77,011,37,1"),
         _nmea("GPGSV,1,1,01,14,77,011,27,8"),
         _nmea("GAGSV,1,1,01,31,40,100,32,7"),
         _nmea("GAGSV,1,1,01,31,40,100,22,1"),
         _nmea("GBGSV,1,1,01,24,30,200,23,5"),
         _nmea("GBGSV,1,1,01,24,30,200,36,1"),
         _nmea("GBGSV,1,1,01,24,30,200,41,B"),
         _nmea("GLGSV,1,1,01,80,60,50,39,1"))
_clock[0] += 200
_uc_feed(hl, _nmea("GPGSV,1,1,00,1"))
_bands = {(v[6], v[0]): (v[1], v[7], v[8]) for v in (hl.st["svs"] or [])}
check("UC-GSV-BANDS: a satellite's L1 and L5 C/N0 each from its signal id, "
      "its cno the strongest of all; a hex signal id counts in cno only",
      _bands == {(0, 14): (37, 37, 27), (2, 31): (32, 32, 22),
                 (3, 24): (41, 36, 23), (6, 80): (39, 39, 0)}
      and hl.st["err"] == _eb, repr((_bands, hl.st["err"] - _eb)))
check("UC-GSV-SKIP: GSV_EVERY s of GSV not decoded after a list (1 Hz with a "
      "fix); then not from a round's middle, a whole round again",
      _skip and _mid and _again, repr((_skip, _mid, _again, hl.st["svs"])))
_clock[0] += hl._rcv.GSV_EVERY * 1000 + 1
_uc_feed(hl, _nmea("GPGSV,1,1,00,1"), _nmea("GAGSV,1,1,00,7"))
_clock[0] += hl._rcv.GSV_EVERY * 1000 + 1
_uc_feed(hl, _nmea("GPGSV,1,1,00,1"))    # closes the empty round
check("UC-GSV-EMPTY: a round with no satellites (no signal) is the list: "
      "none seen, not the last round's",
      hl.st["svs"] == [] and hl._rcv.sv_seen() == 0 and hl._sv_list() == [],
      repr((hl.st["svs"], hl._rcv.sv_seen())))
# UC-GSV-WEAK: a satellite's cno is its strongest band's: a later weaker or
# empty band (L5 listed without a C/N0) overwrote it while its elevation was
# still empty (#107); the elevation comes from whichever band has one
hl._rcv.reset()
_clock[0] += hl._rcv.GSV_EVERY * 1000 + 1
_uc_feed(hl, _nmea("GPGSV,1,1,03,14,,,40,17,56,319,35,20,,,30,1"),
         _nmea("GPGSV,1,1,03,14,,,,17,56,319,20,20,33,120,25,8"),
         _nmea("GPGSV,1,1,00,1"))
_wk = {v[0]: v[:4] + v[6:] for v in hl.st["svs"] or []}
check("UC-GSV-WEAK: a weaker or empty band later keeps a satellite's cno; its "
      "elevation from the band that has it",
      _wk == {14: (14, 40, None, 0, 0, 40, 0), 17: (17, 35, 56, 319, 0, 35, 20),
              20: (20, 30, 33, 120, 0, 30, 25)}, repr(_wk))


# UC-GSV-ROUND: a round is one receiver second's GSV. It began only with GPS's
# ",1" sentence: a GPS_SYS mask without GPS never made a list, and an empty GPS
# sentence of another signal never closed one (the last sky stayed)
def _gsv_s(t, *bodies):
    _uc_feed(hl, _nmea("GNRMC,%s.00,V,,,,,,,151126,,,N,V" % t),
             *[_nmea(b_) for b_ in bodies])
    _clock[0] += 1000


hl._rcv.reset()
_clock[0] += hl._rcv.GSV_EVERY * 1000 + 1
_gsv_s("101000", "GAGSV,1,1,01,11,45,120,37,7", "GBGSV,1,1,01,22,20,010,30,1")
_gsv_s("101001", "GAGSV,1,1,01,11,45,120,36,7", "GBGSV,1,1,01,22,20,010,31,1")
_ng = sorted((v[6], v[0], v[1]) for v in hl.st["svs"] or [])
hl._rcv.reset()
_clock[0] += hl._rcv.GSV_EVERY * 1000 + 1
_gsv_s("101100", "GPGSV,1,1,01,14,77,011,40,1")
for _k in range(1, 13):                  # the sky goes dark
    _gsv_s("1011%02d" % _k, "GPGSV,1,1,00,0")
_dark = (hl.st["svs"], hl._rcv.sv_seen())
hl._rcv.reset()
check("UC-GSV-ROUND: a round per receiver second: without GPS in the mask a list "
      "is made; GPS's empty sentence of another signal ends the last sky",
      _ng == [(2, 11, 37), (3, 22, 30)] and _dark == ([], 0), repr((_ng, _dark)))

# Exercise both caps with a small heap budget, without changing the UART cadence.
_sv_rcv = hl._rcv
_sv_max, _sv_sec, _sv_now = _sv_rcv.UC_SV_MAX, list(_sv_rcv._sec), _clock[0]
_sv_gsa = "GNGSA,A,3,270,14,14,17,20,,,,,,,,1.2,0.8,0.9,1"
_sv_gsv = "GPGSV,1,1,04,270,40,100,33,14,40,100,30,17,40,100,31,20,40,100,32,1"
_sv_l5 = "GPGSV,1,1,01,14,40,100,40,8"
try:
    _sv_rcv.UC_SV_MAX = 2
    _sv_rcv._sec[0] = "120000"
    _uc_feed(hl, _nmea(_sv_gsa), _nmea(_sv_gsa), _nmea(_sv_gsv), _nmea(_sv_l5))
    _sv_u = _sv_rcv._uc_sv
    _sv_kept = (list(_sv_u["used"]), sorted(_sv_u["new"]), _sv_u["new"].get(14))
    _clock[0] += _sv_rcv.UC_SV_AGE - 1
    _uc_feed(hl, _nmea(_sv_gsa), _nmea(_sv_l5))
    _sv_alive = _sv_u["open"] and len(_sv_u["used"]) == 2
    _clock[0] += 1
    _sv_rcv.read_uart()                  # empty UART; host uptime alone expires both
    _sv_expired = not (_sv_u["open"] or _sv_u["new"] or _sv_u["used"])
    _sv_expired = _sv_expired and hl.st["svs"] is None
    _uc_feed(hl, _nmea(_sv_gsa), _nmea(_sv_gsv), _nmea(_sv_l5), _nmea(_sv_gsv))
    _sv_recovered = [(v[0], v[1], v[4]) for v in hl.st["svs"] or []]
finally:
    _sv_rcv.UC_SV_MAX, _sv_rcv._sec[:], _clock[0] = _sv_max, _sv_sec, _sv_now
    _sv_rcv.reset()
check("UC-SV-BOUNDS: distinct IDs only, bounded rounds still update known satellites, "
      "and host expiry discards unfinished rounds even with a frozen receiver second",
      _sv_kept == ([14, 17], [14, 17], [40, 40, 100, 30, 40])
      and _sv_alive and _sv_expired and sorted(_sv_recovered) == [(14, 40, True), (17, 31, True)],
      repr((_sv_kept, _sv_alive, _sv_expired, _sv_recovered)))

# GPS_SYS: a mask set once, only when the receiver has another
class _UcSys(_UcUart):
    has = "H35155"

    def write(self, data):
        n = super().write(data)
        if bytes(data) == b"$CFGSYS\r\n":
            del _uart_rx[-8:]
            _uart_rx.extend(_nmea("CFGSYS," + self.has).encode() + b"\r\n$OK*04\r\n")
        return n


hl._rcv.reset()
hl._rcv.UC_SYS = None
hl._wf._gps_sys_env({"GPS_SYS": "h135155"})
_w = hl._rcv.UC_SYS
hl._wf._gps_sys_env({"GPS_SYS": "xyz"})
_bad = hl._rcv.UC_SYS
hl._rcv.uart = _UcSys()
hl._rcv.gps_setup()
_c1 = list(hl._rcv.uart.cmds)
hl._rcv.gps_setup()
_c2 = hl._rcv.uart.cmds[len(_c1):]
hl._rcv.reset()
hl._rcv.uart = _UcSys()
hl._rcv.uart.has = "H135155"
hl._rcv.gps_setup()
_c3 = list(hl._rcv.uart.cmds)
hl._rcv.UC_SYS = None
hl._rcv.reset()
hl._rcv.uart = _UcUart()
hl._rcv.gps_setup()
_c4 = list(hl._rcv.uart.cmds)
hl._rcv.UC_SYS = 0x135155
hl._rcv.reset()
hl._rcv.uart = _UcSys(bad=("CFGSYS,",))       # the board's: $FAIL for the SBAS bit
_rl, _rw = [], hl._diag_write
hl._diag_write = _rl.append
hl._rcv.gps_setup()
hl._diag_write = _rw
_c5 = list(hl._rcv.uart.cmds)
_r5 = hl.st["setup_ok"]
hl._rcv.UC_SYS = None
check("UC-SYS-REFUSED: a refused mask is said as refused and the setup goes on: "
      "the receiver is not left at its defaults (1 Hz, no GST)",
      any(l.startswith("gps refused CFGSYS,") for l in _rl)
      and not any(l.startswith("gps systems") for l in _rl)
      and any(c.startswith(b"$CFGNAV") for c in _c5) and _r5 is True, repr((_rl, _c5[:4])))
_set = lambda cs: [c for c in cs if c.startswith(b"$CFGSYS,")]
check("UC-SYS: GPS_SYS sets the mask once a boot and only when it differs (it "
      "restarts the receiver, the setup then comes back); without it none is sent",
      _w == 0x135155 and _bad == 0x135155 and len(_set(_c1)) == 1
      and _set(_c1)[0].startswith(b"$CFGSYS,h135155*") and not _set(_c2)
      and any(c.startswith(b"$CFGNAV") for c in _c2) and not _set(_c3)
      and any(c.startswith(b"$CFGNAV") for c in _c3)
      and not any(c.startswith(b"$CFGSYS") for c in _c4), repr((_c1, _c3[:3])))

# the first minute of a fix counts only moving (its GST says 0.3 m while 4 m off)
def _uc_fixes(m, n, kn="0.05", q=1):
    """n seconds of a fix through the real parser."""
    for _i in range(n):
        _c = _clock[0] // 1000 % 86400
        _t = "%02d%02d%02d.00" % (_c // 3600, _c // 60 % 60, _c % 60)
        _uc_feed(m, _nmea("GNRMC,%s,A,4711.1214,N,01825.6160,E,%s,,041126,,,A,V" % (_t, kn)),
                 _nmea("GNGGA,%s,4711.1214,N,01825.6160,E,%d,14,0.80,120.5,M,40.0,M,," % (_t, q)))
        _clock[0] += 1000


hl._rcv.reset()
hl._rcv.uart = _UcUart()
_clock[0] += 1000
_uc_feed(hl, _nmea("GNRMC,090328.00,V,,,,,,,170126,,,N,V"))
_clock[0] += 1000
_uc_feed(hl, _nmea("GNRMC,090329.00,V,,,,,,,170126,,,N,V"))
_v0 = hl.st["fix_first"]
_clock[0] = (_clock[0] // 1000 + 1) * 1000
_uc_fixes(hl, 3)
_f0 = hl.st["fix_first"]
_u0 = hl._usable(_clock[0])
_uc_fixes(hl, 2, kn="27.0")              # 50 km/h: a car's trip keeps its start
_u1 = hl._usable(_clock[0])
_uc_fixes(hl, 2)
_f1 = hl.st["fix_first"]
_u2 = hl._usable(_clock[0])
_clock[0] += hl._rcv.UC_SETTLE
_uc_fixes(hl, 2)
_u3 = hl._usable(_clock[0])
_s3 = hl.st["settled"]
check("UC-SETTLE: no fix does not start it; the first fix does, later ones do not "
      "move it; slow points wait UC_SETTLE, above UC_SETTLE_KMH they count at once, "
      "after it all do",
      _v0 is None and _f0 is not None and _f1 == _f0 and _u0 is False
      and _u1 is True and _u2 is False and _u3 is True and _s3 is True,
      repr((_v0, _f0, _f1, _u0, _u1, _u2, _u3, _s3)))
# a day later: no second window (it was in the 24 h stamp clean-up)
_clock[0] += _gck.TICKS_CAP + 1000
hl._rcv._stamps_old(_clock[0])
_uc_fixes(hl, 2)
_u4 = hl._usable(_clock[0])
_nofirst = hl.st["fix_first"] == _f0
gl._rcv.reset()
gl.st.update(speed=2.0)
_u5 = gl._usable(_clock[0])
check("UC-SETTLE-DAY: the rule does not come back after TICKS_CAP of uptime; no fix "
      "yet: nothing to wait for", _u4 is True and _nofirst and _u5 is True,
      repr((_u4, hl.st["fix_first"], _f0, _u5)))
# UC-SETTLE-STAY: the stay checks (sv_fix, hb_fix) write st directly, a receiver
# already settled (no fix_first: the rule has nothing to wait for). From the first
# fix, through the parser: its first minute standing still writes nothing and
# feeds no stay window, then the stay is proven as ever; a car's trip keeps its
# start
_se_td = tempfile.mkdtemp(prefix="settle-")
_se_saved = hl.LOG_DIR
try:
    hl.LOG_DIR = _se_td
    hl._rcv.reset()
    hl.log_reset()
    hl._wf.wifi_reset()
    hl.up_reset()
    hl._wf.wifi.update(state="offline", home=False)
    hl._rcv.uart = _UcUart()
    _clock[0] = (_clock[0] // 1000 + 1) * 1000
    _se_early = []
    for _i in range(hl._rcv.UC_SETTLE // 1000 - 2):
        _uc_fixes(hl, 1)
        hl.log_tick()
        _se_early.append(len(hl.log["batch"]) + bool(hl.log["still"]["win_at"]))
    for _i in range(150):
        _uc_fixes(hl, 1)
        hl.log_tick()
    _se_stay = hl.log["still"]["active"]
    hl._rcv.reset()
    hl.log_reset()
    _clock[0] = (_clock[0] // 1000 + 1) * 1000
    for _i in range(5):
        _uc_fixes(hl, 1, kn="27.0")
        hl.log_tick()
    _se_car = list(hl.log["batch"])
finally:
    hl.LOG_DIR = _se_saved
    hl.log_reset()
    hl._rcv.reset()
    shutil.rmtree(_se_td, ignore_errors=True)
check("UC-SETTLE-STAY: standing still from the first fix: nothing recorded for "
      "UC_SETTLE, then a stay as ever; at 50 km/h points from the start",
      not any(_se_early) and _se_stay is True and len(_se_car) == 1,
      repr((sum(_se_early), _se_stay, _se_car[:2])))
# a restart in the middle of a second: its fixes do not start the rule
hl.st.update(settled=True, fix_first=5)
_uc_fixes(hl, 1)
_uc_feed(hl, "FWVer R6.0.0.0Build3700")
_r0 = (hl.st["fix_first"], hl.st["settled"])
_clock[0] += 1000
_uc_feed(hl, _nmea("GNRMC,090330.00,V,,,,,,,170126,,,N,V"))
_clock[0] += 1000
_uc_feed(hl, _nmea("GNRMC,090331.00,V,,,,,,,170126,,,N,V"))
_r1 = hl.st["fix_first"]
check("UC-SETTLE-RESTART: the banner starts the rule anew, and the unfinished second "
      "from before it does not count as the first fix",
      _r0 == (None, False) and _r1 is None, repr((_r0, _r1)))
# a second queued before the restart, drained after the new first fix: it is
# older than fix_first, which must not count as UC_SETTLE gone by
_clock[0] = (_clock[0] // 1000 + 1) * 1000
_uc_fixes(hl, 2)
_q0 = hl.st["fix_first"]
hl.st.update(speed=0.0)
_q1 = hl._usable(time.ticks_add(_q0, -10000))
_q2 = hl.st["settled"]
_q3 = hl._usable(_clock[0])
check("UC-SETTLE-QUEUED: a second from before fix_first does not settle the "
      "receiver; standing still still waits",
      _q0 is not None and _q1 is False and _q2 is False and _q3 is False,
      repr((_q0, _q1, _q2, _q3)))
# a first fix that never settled (a short fix, then days without one): the
# stamps tick settles it at TICKS_CAP, long before _usable's ticks_diff would
# wrap negative on the board (6.2 days) and drop every slow fix
hl.st.update(settled=False, fix_first=time.ticks_add(_clock[0], 1 - _gck.TICKS_CAP))
hl._rcv._stamps_old(_clock[0])
_w0 = hl.st["settled"]
hl.st["fix_first"] = time.ticks_add(_clock[0], -_gck.TICKS_CAP)
hl._rcv._stamps_old(_clock[0])
_w1 = (hl.st["settled"], hl.st["fix_first"] is not None)
check("UC-SETTLE-WRAP: an unsettled first fix TICKS_CAP old is settled by the "
      "stamps tick; younger it still waits",
      _w0 is False and _w1 == (True, True), repr((_w0, _w1)))

# a restart whose banner was lost: no GST with sentences coming
hl._rcv.reset()
hl._rcv.uart = _UcUart()
hl._rcv.gps_setup()
_dl2, _dw2 = [], hl._diag_write
hl._diag_write = _dl2.append
_clock[0] += hl._rcv.UC_GST_LOST - 1000
hl.st["rx"] = _clock[0]
hl._rcv._uc_watch(_clock[0])
_w0 = hl.st["extra"]
_clock[0] += 2000
hl.st["rx"] = None                       # silent: another case
hl._rcv._uc_watch(_clock[0])
_w1 = hl.st["extra"]
hl.st["rx"] = _clock[0]
hl.st["gst_at"] = _clock[0] - 1000       # GST comes: all is well
hl._rcv._uc_watch(_clock[0])
_w2 = hl.st["extra"]
hl.st["gst_at"] = _clock[0] - hl._rcv.UC_GST_LOST
hl._rcv._uc_watch(_clock[0])
_w3 = hl.st["extra"]
hl._rcv._uc_watch(_clock[0])
_cn = len(hl._rcv.uart.cmds)
hl.st["setup_at"] = _clock[0] - hl.st["setup_wait"]
hl._rcv.gps_check(_clock[0])
_w4 = len(hl._rcv.uart.cmds) > _cn and hl.st["extra"] == 0
hl._diag_write = _dw2
check("UC-WATCH: no GST for UC_GST_LOST with sentences coming: gps_check sets it up "
      "again, said; not before, not when silent, not while GST comes",
      _w0 == 0 and _w1 == 0 and _w2 == 0 and _w3 == 1 and _w4
      and _dl2 == ["gps setup lost: no GST"], repr((_w0, _w1, _w2, _w3, _w4, _dl2)))
hl._rcv.reset()
_ipolls = []


class _Ipoll(object):
    def ipoll(self, t):
        _ipolls.append(t)
        return iter(())


hl._rcv._usb_in = _Ipoll()
hl._rcv.gps_check(_clock[0])
_ip_ok = _ipolls == [0]


class _IpollBad(object):
    def ipoll(self, t):
        raise MemoryError()


hl._rcv._usb_in = _IpollBad()
hl._rcv._usb_drain()
hl._rcv._usb_in = None
check("USB-DRAIN: every gps_check reads stdin on the Heltec, without a list per pass "
      "(ipoll); no MemoryError leaves it", _ip_ok, repr(_ipolls))

# GSA: a round is the GSAs of one receiver second (the last time sentence's),
# wherever the uptime's second falls in it and however the reading paused
hl._rcv.reset()
hl._rcv.uart = _UcUart()
_clock[0] += 1000
hl._rcv._sec[0] = "120000"
_uc_feed(hl, _nmea("GNGSA,A,3,14,17,,,,,,,,,,,1.2,0.8,0.9,1"))
hl.st["gsa_at"] = _clock[0] - 1000       # the next one a second after the first
_clock[0] += 400                         # a loop pass in the burst (a POST)
_uc_feed(hl, _nmea("GNGSA,A,3,25,,,,,,,,,,,,1.2,0.8,0.9,4"))
_u1 = sorted(hl._rcv._uc_sv["used"])
hl._rcv._sec[0] = "120005"               # the next round, read in the same ms
_uc_feed(hl, _nmea("GNGSA,A,3,30,,,,,,,,,,,,1.2,0.8,0.9,1"))
_u2 = list(hl._rcv._uc_sv["used"])
hl._rcv._sec[0] = None                   # no time sentence yet: the pause
_clock[0] += 200
_uc_feed(hl, _nmea("GNGSA,A,3,31,,,,,,,,,,,,1.2,0.8,0.9,1"))
_u3 = list(hl._rcv._uc_sv["used"])
hl._rcv._sec[0] = "120005"
check("UC-GSA: the satellites in use of one receiver second's burst stay together "
      "past an uptime second's boundary and a long loop pass; the next one's start the next "
      "round's, read at once or not; before any time sentence a pause does",
      _u1 == sorted([14, 17, 3 << 8 | 25]) and _u2 == [30] and _u3 == [31],
      repr((_u1, _u2, _u3)))
_e0 = hl.st["err"]
_uc_feed(hl, _nmea("GNGSA,A,2,30,,,,,,,,,,,,1.2,0.8,0.9"))
check("UC-GSA-OLD: a GSA without a system id (NMEA before 4.10, VDOP last) is a "
      "good sentence: its fix type taken, the list of used satellites left alone",
      hl.st["err"] == _e0 and hl.st["fixtype"] == 2 and hl._rcv._uc_sv["used"] == [31],
      repr((hl.st["err"] - _e0, hl.st["fixtype"], hl._rcv._uc_sv["used"])))
# the GSA rate by the receiver's second: two rounds (5 s apart) read in one
# uptime second are no lost rate; GSA_MAX + 1 in one receiver second are
hl._rcv.reset()
hl.st["setup_at"] = _clock[0] - 5000
for _sx in ("120000", "120005"):
    hl._rcv._sec[0] = _sx
    for _i in range(5):
        _uc_feed(hl, _nmea("GNGSA,A,3,14,,,,,,,,,,,,1.2,0.8,0.9,%d" % (_i + 1)))
_gx0 = hl.st["extra"]
hl._rcv._sec[0] = "120010"
for _i in range(hl._rcv.GSA_MAX + 1):
    _uc_feed(hl, _nmea("GNGSA,A,3,14,,,,,,,,,,,,1.2,0.8,0.9,1"))
_gx1 = hl.st["extra"]
check("UC-GSA-RATE: GSAs counted per receiver second: two rounds read together "
      "after a blocked loop are no lost rate; GSA_MAX + 1 in one second are",
      (_gx0, _gx1) == (0, 1), repr((_gx0, _gx1)))

# the display: the fonts, the values, what goes to the panel
import gps_tft as _ft
import gps_tft_font as _ff
_fo = []
for _f in (_ff.CLOCK, _ff.SATS, _ff.UP, _ff.WORD, _ff.SMALL):
    _chars, _wd, _of, _dat, _h, _base = _f
    _end = 0
    _ok1 = len(_wd) == len(_chars) and len(_of) == 2 * len(_chars) and 0 < _base <= _h
    for _i in range(len(_chars)):
        _o = _of[_i * 2] | _of[_i * 2 + 1] << 8
        _ok1 = _ok1 and _o == _end
        _end = _o + ((_wd[_i] + 1) // 2) * _h
    _fo.append(_ok1 and _end == len(_dat) and len(set(_dat)) > 2)
check("TFT-FONT: every glyph's offset and size add up, 16 levels (the design's five sizes: "
      "TFT-FONT-BASE)", all(_fo), repr(_fo))

hl._rcv.reset()
hl.log_reset()
hl._wf.wifi_reset()
hl.up_reset()
hl.LOG_DIR = os.path.join(diag_dir, "gpx-h")
os.makedirs(hl.LOG_DIR, exist_ok=True)
hl.up["url"] = "https://x"
hl.up["left"] = 1284
hl._wf.wifi["state"] = "off"
hl.st.update(date="2026-11-04", time="10:42:10", valid=True, lat=47.1, lon=18.4,
             pos_at=_clock[0], speed=46.6, hdop=0.968, used=22, view={"GP": 28},
             alt=182.4, rx=_clock[0], fixtype=3)
_s1 = hl._tft_state(_clock[0])
_s2 = hl._tft_state(_clock[0] + hl._rcv.STALE + 1)
hl._wf.wifi.update(state="connected", ssid="krumpli", rssi=-55, ip="192.168.1.60")
hl.up["left"] = 0
_s3 = hl._tft_state(_clock[0] + hl._rcv.STALE + 1)
_lv = []
for _r in (-55, -60, -61, -70, -71, -80, -81, None):
    _lv.append(hl._wifi_level(_r, None))
_hy = [hl._wifi_level(-61, 3), hl._wifi_level(-60, 2), hl._wifi_level(-58, 2), hl._wifi_level(-57, 2),
       hl._wifi_level(-85, 3), hl._wifi_level(-40, 0), hl._wifi_level(-67, 1), hl._wifi_level(-77, 0)]
hl._tft_b[2] = None
hl.up["url"] = None
_s4 = hl._tft_state(_clock[0])
hl.up["url"] = "https://x"
hl.up["left"] = 12345
_s5 = hl._tft_state(_clock[0])
hl.up["left"] = 0
_gq = []
for _hd, _us in ((0.9, 26), (1.5, 10), (1.5, 9), (1.6, 26), (3.0, 12), (3.1, 26), (9.0, 8), (None, 26)):
    hl.st.update(hdop=_hd, used=_us, svs=None)
    _gq.append(hl._gps_quality(True))
_gq0 = hl._gps_quality(False)
check("TFT-STATE: the fix; the clock; WiFi off or its "
      "level by the signal, down at once, up only past a margin; what waits, short when long, done or nothing set up; the "
      "GPS's quality from HDOP and the satellites in the fix",
      _s1[2:5] == (True, 22, "11:42") and _s1[5] is None and _s1[7:9] == ("1284", True)
      and _s2[2] is False
      and _s3[5] == 3 and _s3[7:9] == ("kész", False)
      and _lv == [3, 3, 2, 2, 1, 1, 0, 0] and _hy == [2, 2, 2, 3, 0, 3, 2, 1]
      and _s4[7] == " " and _s5[7] == "12k"
      and _gq == [3, 3, 2, 2, 2, 1, 1, 1] and _gq0 == 0 and _s1[6] == 3 and _s2[6] == 0,
      repr((_s1, _s2, _s3, _lv, _s4, _s5, _gq, _gq0)))
_ls = lambda d, t: hl.st.update(date=d, time=t) or hl._local_hm()
check("TFT-CLOCK: Hungarian time from the fix: CET in winter, CEST in summer, "
      "the switch on the last Sunday at 01:00 UTC, past midnight, no date",
      _ls("2026-11-04", "10:42:10") == "11:42" and _ls("2026-07-01", "23:10:00") == "01:10"
      and _ls("2026-03-29", "00:59:00") == "01:59" and _ls("2026-03-29", "01:00:00") == "03:00"
      and _ls("2026-10-25", "00:59:00") == "02:59" and _ls("2026-10-25", "01:00:00") == "02:00"
      and _ls(None, None) == "--:--")
hl.st["rx"] = _clock[0] - hl._rcv.NO_DATA
check("TFT-CLOCK-SILENT: a silent receiver's clock shows --:--, not a stopped time",
      _ls("2026-11-04", "10:42:10") == "--:--")
hl.log["clock"] = ((hl._days(2026, 11, 4) - hl.EPOCH_DAYS) * 86400 + 10 * 3600 + 42 * 60 + 10,
                   hl._stamp() - 60)       # (an Anchor: UTC and the Stamp then)
check("TFT-CLOCK-RUNS: with the receiver silent the last fix's clock runs on by the "
      "uptime (as the route's day does): a minute on, 11:43",
      _ls("2026-11-04", "10:42:10") == "11:43", _ls("2026-11-04", "10:42:10"))
# 13 days with no fix, the loop summing the uptime only: the Anchors (a fix's
# and NTP's) need no rebasing. With tick stamps, past 2**29 ms the age read
# TICKS_OLD (--:--), past 2**30 young again (10:15 behind)
_cw_ticks = (time.ticks_ms, time.ticks_diff, time.ticks_add, list(_gck._up))
_CW = 1 << 30
time.ticks_ms = lambda: _clock[0] & (_CW - 1)
time.ticks_diff = lambda a, b: ((a - b + _CW // 2) & (_CW - 1)) - _CW // 2
time.ticks_add = lambda a, b: (a + b) & (_CW - 1)
_cw_s = (hl._days(2026, 11, 4) - hl.EPOCH_DAYS) * 86400 + 10 * 3600 + 42 * 60 + 10
_cw_at, _cw_ntp, _cw_hm = _clock[0], hl._ntp[0], []
_gck._up[:] = [0, _clock[0] & (_CW - 1), 0]   # (the Anchors on a whole second)
hl.log["clock"] = (_cw_s, hl._stamp())
hl._ntp[0] = (_cw_s + 7, hl._stamp())
try:
    for _cw_day in (7, 13):
        while _clock[0] - _cw_at < _cw_day * 86400000:
            _clock[0] += 1234567             # (not whole seconds: no drift either)
            hl.uptime_s()                    # (what _loop does every pass)
        _cw_t = hl._stamp_s(_cw_s + (_clock[0] - _cw_at) // 1000)[0]   # (CET: UTC+1)
        _cw_hm.append((_ls(None, None) == "%02d:%s" % ((int(_cw_t[11:13]) + 1) % 24, _cw_t[14:16]),
                       [hl._utc_s(c) - _cw_s for c in (hl.log["clock"], hl._ntp[0])]))
finally:
    time.ticks_ms, time.ticks_diff, time.ticks_add, _cw_up = _cw_ticks
    _gck._up[:] = _cw_up
_cw_el = (_clock[0] - _cw_at) // 1000
check("TFT-CLOCK-WRAP: with no fix for 7 and 13 days the last fix's clock and NTP's run "
      "on to the second, past the 2**29 and 2**30 ms of the ticks, with no rebasing",
      _cw_hm[0][0] and _cw_hm[1][0]
      and _cw_hm[1][1] == [_cw_el, _cw_el + 7]
      and not hasattr(hl, "_clock_on") and "_clock_on" not in inspect.getsource(hl._loop),
      repr((_cw_hm, _cw_el)))
_clock[0] = _cw_at
hl._ntp[0] = _cw_ntp
hl.log["clock"] = None
hl.st["rx"] = _clock[0]

# the flash: per cent taken, how long a drive still fits
_sv0, _hn0, _fsz0 = os.statvfs, hl._hist_names, hl._file_size
_sv_n = []


def _store(free_kb, hist=(), total_kb=4544, at=None):
    os.statvfs = lambda p: _sv_n.append(p) or (1024, 1024, total_kb, free_kb, free_kb, 0, 0, 0, 0, 255)
    hl._hist_names = lambda: [n for n, _z in hist]
    hl._file_size = lambda p: dict(hist).get(p.rsplit("/", 1)[-1])
    hl._tft_fs[:] = [None, None]
    return hl._store_state(_clock[0] if at is None else at)


_stores = (_store(4412), _store(1136), _store(182), _store(64), _store(33), _store(32), _store(0))
# an older day's file counts as room, today's and a vanished one do not
_sh = _store(100, (("20261101.trb", 1024 * 1024), ("20261102.trb", None), ("20261103.trb", 500 * 1024)))
_sh0 = _store(100, (("20261103.trb", 1024 * 1024),))
_sh1 = _store(100, (("20261103.trb", 1024 * 1024), ("20261103.trk", 1024 * 1024)))
_sv_n[:] = []
_sa = _store(4412, at=_clock[0])
_sb = hl._store_state(_clock[0] + hl.TFT_STORE - 1)
_n1 = len(_sv_n)
_sc = hl._store_state(_clock[0] + hl.TFT_STORE)
_n2 = len(_sv_n)


def _sv_fail(p):
    raise OSError(5)


os.statvfs = _sv_fail
hl._tft_fs[:] = [None, None]
_sf = hl._store_state(_clock[0])
_st9 = hl._tft_state(_clock[0])
os.statvfs, hl._hist_names, hl._file_size = _sv0, _hn0, _fsz0
hl._tft_fs[:] = [None, None]
check("TFT-STORE: the flash in per cent and the time a 1 Hz drive still fits: days from "
      "48 h, then hours, under an hour, full at the reserve; older history days count as "
      "room, today's not; statvfs once per TFT_STORE; unreadable: nothing, no exception",
      _stores == ((3, "7 nap"), (75, "44 óra"), (96, "6 óra"), (99, "1 óra"), (99, "<1 óra"),
                  (100, "tele"), (100, "tele"))
      and _sh == (76, "44 óra") and _sh0 == (98, "2 óra")
      and _sa == _sb == _sc and _n1 == 1 and _n2 == 2
      and _sf is None and _st9[9] is None
      and all(c in _ff.SMALL[0] for _p, _l in _stores for c in "%d%%" % _p + _l),
      repr((_stores, _sh, _sh0, _n1, _n2, _sf, _st9[9])))
check("TFT-STORE-PAIR: today's day written as .trk and .trb: neither counts as room",
      _sh1 == _sh0, repr((_sh1, _sh0)))

# the drawing, on a model of the panel: real pixels, at real coordinates
_order = []
_pin0 = _ft.Pin


class _BlPin(Pin):
    def __init__(self, n, *a, **k):
        super().__init__(n, *a, **k)
        if n == 21:
            _order.append((k.get("value"), len(_TftSpi.out)))


class _BlPwm(_Pwm):
    """The backlight's duty set after the panel's commands: the order, as for the Pin."""
    def duty_u16(self, d=None):
        if d is not None:
            _order.append((1 if d else 0, len(_TftSpi.out)))
        return super().duty_u16(d)


_pwm0 = _ft.PWM
_ft.Pin, _ft.PWM = _BlPin, _BlPwm
_ft._D.pwm = None
_TftSpi.out[:] = []
_TftSpi.panel.clear()
_TftSpi.fail = False
_ft.start(100, 21)
_cmds0 = list(_TftSpi.out)
_ft.Pin, _ft.PWM = _pin0, _pwm0
_ft._D.pwm = None
_PAPER_C = _ft._COL[_ft.PAPER]
_INK_C, _RED_C, _AMB_C = _ft._COL[_ft.INK], _ft._COL[_ft.RED], _ft._COL[_ft.AMBER]
_bg_all = len(_TftSpi.panel) == 160 * 80 and set(_TftSpi.panel.values()) == {_PAPER_C}
check("TFT-INIT: 16 bits a pixel and landscape, the whole panel cleared to paper, the "
      "backlight only after that (no flash of random RAM)",
      b"\x36" in _cmds0 and b"\x68" in _cmds0 and b"\x05" in _cmds0 and _bg_all
      and _order[0][0] == 0 and _order[-1][0] == 1 and _order[-1][1] == len(_cmds0),
      repr((_order, len(_cmds0), _bg_all)))

_px = lambda x, y: _TftSpi.panel.get((x + _ft.XO, y + _ft.YO))
_cnt = lambda x0, y0, x1, y1, c: sum(1 for y in range(y0, y1) for x in range(x0, x1) if _px(x, y) == c)
_rect = lambda x0, y0, x1, y1: set(_px(x, y) for y in range(y0, y1) for x in range(x0, x1))
_rgb = lambda h: _ft._c(tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)))
_pal16 = lambda fg, bg: set(_ft._gs4_palette(fg, bg).pixel(v, 0) for v in range(16))
_ink15 = _ft._gs4_palette(_ft.INK).pixel(15, 0)
_red15 = _ft._gs4_palette(_ft.RED).pixel(15, 0)
_amb15 = _ft._gs4_palette(_ft.AMBER).pixel(15, 0)
_STD = (None, "8,6 km", True, 22, "11:42", None, 3, "kész", False, (5, "7 nap"))


def _show(*a, **k):
    """A frame of _STD with these fields changed, by name."""
    v = dict(zip(("route", "km", "fix", "used", "clock", "level", "quality", "up", "up_on", "store"), _STD))
    v.update(k)
    _ft.set_state(*[v[n] for n in ("route", "km", "fix", "used", "clock", "level", "quality", "up", "up_on", "store")])
    _ft.frame()


_show()
check("TFT-COLOURS: exactly the design's: paper, ink, red, amber, unlit dots, off bars, the "
      "four tiles", (_PAPER_C, _INK_C, _RED_C, _AMB_C, _ft.DIM, _ft.OFF)
      == tuple(_rgb(h) for h in ("#f4f0e6", "#111111", "#d7261e", "#c98a00", "#e2dccb", "#cfc9ba"))
      and [_ft._COL[t] for _w, t in _ft.QUALITY]
      == [_rgb(h) for h in ("#d7261e", "#d9601a", "#c98a00", "#1f8a4c")]
      and [w for w, _t in _ft.QUALITY] == ["nincs", "gyenge", "közepes", "erős"])

# the right column
_clk = _rect(96, 0, 160, 15) - {_PAPER_C}
_clk_ok = _clk <= _pal16(_ft.INK, _ft.PAPER) and _ink15 in _clk
_clk_end = max(x for x in range(96, 160) for y in range(0, 15) if _px(x, y) != _PAPER_C)
_clk_base = max(y for x in range(96, 160) for y in range(0, 15) if _px(x, y) != _PAPER_C)
_up_end = max(x for x in range(96, 160) for y in range(48, 63) if _px(x, y) != _PAPER_C)
_up_base = max(y for x in range(96, 160) for y in range(48, 63) if _px(x, y) != _PAPER_C)
_rule = [_px(x, 47) for x in range(95, 160)]
check("TFT-COLUMN: the clock's baseline 14 and the upload's 62, both ending at x=158 at "
      "most, ink anti-aliased on paper; the rule at y=47 from x=96 to the edge",
      _clk_ok and _clk_base == 13 and 155 <= _clk_end < 158 and _up_base == 61 and 155 <= _up_end < 158
      and _rule[0] == _PAPER_C and set(_rule[1:]) == {_INK_C}
      and set(_px(x, 46) for x in range(96, 160)) == {_PAPER_C},
      repr((_clk_base, _clk_end, _up_base, _up_end)))

# TFT-BAT: the battery under the route (its grid's last row is 52-53, a route
# point lands on rows 4-49): an ink outline with its nub, the charge inside as
# wide as its per cent (ink; amber to 20, red to 10), the per cent, then about
# how long it lasts, in the same tone; nothing there without a battery, and
# the right column untouched


def _bat_frame(bat, left=None):
    _ft.set_state(*(_STD + (None if bat is None else (bat, left),)))
    _ft.frame()
    return {(x, y): _px(x, y) for x in range(0, 160) for y in range(0, 64)}


_bf_none, _bf76, _bf15, _bf5, _bf100 = [_bat_frame(b) for b in (None, 76, 15, 5, 100)]
_bf_l = _bat_frame(76, "2 óra")
_bf_l15 = _bat_frame(15, "45 p")
_bf_wide = _bat_frame(100, "12 óra")
_bf_out = [(4, 55), (14, 55), (4, 61), (14, 61), (15, 57), (15, 59)]
_bf_fill = lambda f: [x for x in range(6, 13) if f[(x, 58)] != _PAPER_C]
_bf_ink = lambda f, x0: [x for x in range(x0, 94) for y in range(54, 64) if f[(x, y)] != _PAPER_C]
_bf_right = lambda f: {k: v for k, v in f.items() if k[0] >= 94}
_bf_tx = 18 + _ft.width(_ft._SMALL, "76%") + _ft.BAT_SEP
check("TFT-BAT: under the route: outline and nub in ink, the charge 76 % of 7 px wide in ink, "
      "15 % amber, 5 % red; the per cent, then the time left in the battery's tone, the widest "
      "short of the right column; nothing without a battery; the right column untouched",
      all(_bf76[k] == _INK_C for k in _bf_out)
      and _bf_fill(_bf76) == list(range(6, 11)) and _bf76[(6, 58)] == _INK_C
      and _bf15[(6, 58)] == _AMB_C and _bf5[(6, 58)] == _RED_C
      and len(_bf_fill(_bf5)) == 1 and len(_bf_fill(_bf100)) == 7
      and _bf_ink(_bf76, 18) and not _bf_ink(_bf76, _bf_tx)
      and _bf_ink(_bf_l, _bf_tx) and max(_bf_ink(_bf_wide, 0)) < 92
      and _ink15 in [_bf_l[(x, y)] for x in range(_bf_tx, 92) for y in range(54, 64)]
      and _amb15 in [_bf_l15[(x, y)] for x in range(_bf_tx, 92) for y in range(54, 64)]
      and not _bf_ink(_bf_none, 0)
      and min(y for x in range(0, 90) for y in range(0, 64) if _bf_l[(x, y)] not in (_PAPER_C, _ft.DIM)) >= 54
      and _bf_right(_bf_l) == _bf_right(_bf_none) == _bf_right(_bf100),
      repr((_bf_fill(_bf76), _bf_fill(_bf5), _bf_fill(_bf100), [_bf76[k] for k in _bf_out],
            max(_bf_ink(_bf_wide, 0) or [0]), _bf_tx)))
# TFT-BAT-ROWS: the text's ink (the stem of "p" a row below its baseline)
# stays in the top zone, rows 0-63: at BAT_Y 56 the row 64 under it was the
# low zone's, the "p" cut short
_bt_f = _ft._SMALL[0]
_bt_low = []
for ch_ in "0123456789% óratp":
    i_ = _bt_f[0].find(ch_)
    if i_ < 0:
        continue
    w_ = _bt_f[1][i_]
    o_ = _bt_f[2][i_ * 2] | _bt_f[2][i_ * 2 + 1] << 8
    bpr_ = (w_ + 1) // 2
    rows_ = [r_ for r_ in range(_bt_f[4])
             if any(_bt_f[3][o_ + r_ * bpr_:o_ + (r_ + 1) * bpr_])]
    if rows_:
        _bt_low.append(_ft.BAT_Y + _ft.BAT_H - _bt_f[5] + max(rows_))
check("TFT-BAT-ROWS: every glyph of the battery's text ends above the low zone (LOW_Y)",
      _bt_low and max(_bt_low) < _ft.LOW_Y, repr((max(_bt_low or [0]), _ft.LOW_Y)))
_ft.set_state(*_STD)
_ft.frame()

# the satellites: an icon left of the count, on its baseline, in its colour
_SAT = ("...#####...", "....###....", "###..#..###", "###.###.###", "###.###.###", "###########",
        "###.###.###", "###.###.###", "###..#..###", "###..#..###", "....###....")


def _sat_at(n):
    """The icon's left edge for count n, from the font's own width."""
    return 158 - _ft.width(_ft._SATS, str(n)) - _ft.SAT_GAP - 11


def _sat_ok(n, col):
    x0 = _sat_at(n)
    return all(_px(x0 + i, 17 + j) == (col if ch == "#" else _PAPER_C)
               for j, row in enumerate(_SAT) for i, ch in enumerate(row))


_sat1 = _sat_ok(22, _INK_C)
_num1 = _rect(_sat_at(22) + 11, 17, 160, 28) - {_PAPER_C}
_sat_end = max(x for x in range(_sat_at(22) + 11, 160) for y in range(17, 28) if _px(x, y) != _PAPER_C)
_gap1 = _rect(_sat_at(22) + 11, 17, _sat_at(22) + 13, 28)
_show(fix=False, used=0, clock="--:--")
_sat2 = _sat_ok(0, _RED_C)
_num2 = _rect(_sat_at(0) + 11, 17, 160, 28) - {_PAPER_C}
_show(used=40)
_sat3 = _sat_ok(40, _INK_C)
_num40 = _ft.width(_ft._SATS, "40")
_clear = _rect(92, 14, 160, 17) | _rect(92, 28, 160, 31)
check("TFT-SAT: the icon, pixel by pixel, 11x11 on the count's baseline, left of it with a "
      "gap and no overlap, ink, red without a fix with the count; the widest count keeps "
      "clear of the clock, the bars and the km; no \"sat\" text in the font",
      _sat1 and _sat2 and _sat3 and _num1 <= _pal16(_ft.INK, _ft.PAPER)
      and _num2 <= _pal16(_ft.RED, _ft.PAPER) and _red15 in _num2 and _ink15 in _num1
      and _gap1 == {_PAPER_C} and 2 <= _ft.SAT_GAP <= 3 and _sat_end == 157
      and _clear == {_PAPER_C} and _sat_at(40) >= 96 and _num40 < 20
      and "a" not in _ff.SATS[0] and "t" not in _ff.SATS[0],
      repr((_sat1, _sat2, _sat3, _sat_end, _gap1, _clear)))

# WiFi: four rising bars
_bars = []
for _lv in (None, 0, 1, 2, 3):
    _show(level=_lv)
    _bars.append([(sum(1 for y in range(28, 47) if _px(141 + 5 * i, y) == _INK_C),
                   sum(1 for y in range(28, 47) if _px(141 + 5 * i, y) == _ft.OFF)) for i in range(4)])
_bar_w = [_px(x, 41) for x in range(138, 160)]
_bar_foot = set(_px(x, 42) for x in range(140, 160))
check("TFT-BARS: x=140, foot y=42, heights 2 5 8 11, none lit without WiFi, level 0-3 lights "
      "that many plus one; 4 wide on a pitch of 5, ending at x=158",
      _bars == [[(0, 2), (0, 5), (0, 8), (0, 11)], [(2, 0), (0, 5), (0, 8), (0, 11)],
                [(2, 0), (5, 0), (0, 8), (0, 11)], [(2, 0), (5, 0), (8, 0), (0, 11)],
                [(2, 0), (5, 0), (8, 0), (11, 0)]]
      and _bar_w == [_PAPER_C] * 2 + ([_INK_C] * 4 + [_PAPER_C]) * 4
      and _bar_foot == {_PAPER_C}, repr((_bars, _bar_w)))

# the tile and the flash's gauge
_tiles = []
for _q, (_w, _t) in enumerate(_ft.QUALITY):
    _show(quality=_q)
    _c0 = _ft._COL[_t]
    _inner = _rect(0, 64, 62, 80)
    _ws = [x for x in range(62) if any(_px(x, y) != _c0 for y in range(64, 80))]
    _tiles.append((_px(0, 64) == _c0 and _px(61, 79) == _c0 and _px(0, 63) == _PAPER_C
                   and _px(62, 70) == _PAPER_C,
                   _inner <= _pal16(_ft.PAPER, _t),
                   _ft._gs4_palette(_ft.PAPER, _t).pixel(15, 0) in _inner,
                   abs(_ws[0] + _ws[-1] - 61) <= 3))
_wmax = _ft.width(_ft._WORD, "közepes")
check("TFT-TILE: 0,64 62x16 in the quality's colour, its word centred in paper, every pixel "
      "blended against that tile; the longest word fits",
      all(all(t) for t in _tiles) and _wmax <= 60, repr((_tiles, _wmax)))

_gauge = []
for _p, _l, _len, _col, _tone in ((3, "7 nap", 2, _INK_C, _ink15), (50, "3 nap", 46, _INK_C, _ink15),
                                  (70, "44 óra", 64, _AMB_C, _amb15), (89, "9 óra", 81, _AMB_C, _amb15),
                                  (90, "8 óra", 82, _RED_C, _red15), (100, "tele", 92, _RED_C, _red15)):
    _show(store=(_p, _l))
    _g = [[_px(x, y) for x in range(66, 158)] for y in (75, 76, 77)]
    _txt = _rect(64, 64, 160, 74) - {_PAPER_C}
    _gauge.append(all(r[:_len] == [_col] * _len and r[_len:] == [_ft.DIM] * (92 - _len) for r in _g)
                  and _px(65, 76) == _PAPER_C and _px(158, 76) == _PAPER_C
                  and set(_px(x, 74) for x in range(66, 158)) == {_PAPER_C}
                  and set(_px(x, 78) for x in range(66, 158)) == {_PAPER_C}
                  and _tone in _txt)
_store_l = max(x for x in range(160) if _px(x, 70) not in (_PAPER_C, None))
_show(store=(0, "7 nap"))
_g0 = _px(66, 76) == _INK_C and _px(67, 76) == _ft.DIM
_small_base = max(y for x in range(66, 110) for y in range(64, 74) if _px(x, y) != _PAPER_C)
_show(store=None)
_none = _rect(64, 64, 160, 80) == {_PAPER_C}
check("TFT-GAUGE: 66,75 92x3 on its unlit colour, the length by the per cent (at least one "
      "pixel), the bar and the text ink, amber from 70, red from 90; unreadable: nothing",
      all(_gauge) and _g0 and _none and _small_base == 71, repr((_gauge, _g0, _none, _small_base)))

# the strings, each in its font, the longest in their slots
_str_small = ["%d%%" % p for p in (0, 5, 96, 100)] + [hl._store_left(b) for b in (
    0, 1, hl.TFT_POINT_B * 3600, hl.TFT_POINT_B * 3600 * 47, hl.TFT_POINT_B * 3600 * 48 * 9)]
_str_km = ["0,0 km", "8,6 km", "99,9 km", "100 km", "999 km", "1234567890 km"]
check("TFT-CHARS: every string the screen shows has its characters in its font",
      all(c in _ff.CLOCK[0] for c in "0123456789:-")
      and all(c in _ff.SATS[0] for c in "0123456789")
      and all(c in _ff.UP[0] for s in ("kész", "0123456789", "12k", "999k") for c in s)
      and all(c in _ff.WORD[0] for w, _t in _ft.QUALITY for c in w)
      and all(c in _ff.SMALL[0] for s in _str_small + _str_km + [_ft.ROUTE_NOTE] for c in s)
      and _ft.ROUTE_NOTE == "nincs út",
      repr(_str_small))
# a character no font has ('?' is in none): a blank half the font's height wide,
# the glyphs around it where they would be; not glyph 0 (a digit in its place)


def _band_text(s, x):
    fb = _FakeFramebuf.FrameBuffer(bytearray(160 * _ft.BAND_H * 2), 160, _ft.BAND_H, _FakeFramebuf.RGB565)
    fb.fill(_PAPER_C)
    return fb, _ft._text(fb, _ft._SATS, s, x, 12, _ft.INK)


_unk_fb, _unk_x = _band_text("1?2", 10)
_unk_gap = (_ft._SATS[0][4] + 1) // 2
_ref_fb, _ref_x = _band_text("1", 10)
_ft._text(_ref_fb, _ft._SATS, "2", 10 + _ft.width(_ft._SATS, "1") + _unk_gap, 12, _ft.INK)
_glyph0_fb, _g0 = _band_text("102", 10)
check("TFT-UNKNOWN: a character the font lacks is a blank (half the height), the "
      "string's width and the next glyph's place count it; glyph 0 is not drawn for it",
      all("?" not in f[0] for f in (_ff.CLOCK, _ff.SATS, _ff.UP, _ff.WORD, _ff.SMALL))
      and _ft._index(_ft._SATS[0], "?") == -1 and _unk_gap > 0
      and _ft.width(_ft._SATS, "1?2") == _ft.width(_ft._SATS, "1") + _unk_gap + _ft.width(_ft._SATS, "2")
      and _unk_x == 10 + _ft.width(_ft._SATS, "1?2")
      and bytes(_unk_fb.buf) == bytes(_ref_fb.buf) and bytes(_unk_fb.buf) != bytes(_glyph0_fb.buf),
      repr((_unk_gap, _unk_x, _ft.width(_ft._SATS, "1?2"))))
_sw = _ft.width
_store_room = _sw(_ft._SMALL, "100%") + _sw(_ft._SMALL, "<1 óra")
_up_room = _sw(_ft._UP, "12345")
check("TFT-FIT: the longest strings fit their slots: 100% with <1 óra over the gauge, a "
      "12345 count and --:-- in the right column",
      _store_room < 92 - 2 and _up_room < 158 - 96 and _sw(_ft._CLOCK, "--:--") < 158 - 96
      and _sw(_ft._CLOCK, "88:88") < 158 - 96, repr((_store_room, _up_room)))
_show(store=(100, "<1 óra"), up="12345", clock="--:--")
_long = (_rect(92, 48, 96, 63) == {_PAPER_C} and _px(158, 72) == _PAPER_C and _rect(158, 48, 160, 63) == {_PAPER_C})

# what goes up when: a zone of 4 bands (rows 0-62) or 2 (rows 63-79), or nothing
_show()


_zcur = {}


def _sends(**k):
    _zcur.update(k)
    _TftSpi.frames = 0
    _TftSpi.out[:] = []
    _show(**_zcur)
    return _TftSpi.frames


_z = dict(same=_sends(), same2=_sends(), up_on=_sends(up_on=True), km=_sends(km="8,7 km"),
          route=_sends(km="8,7 km", route=(bytearray(4), 2, 0, 1)),
          route_same=_sends(km="8,7 km", route=(bytearray(4), 2, 0, 1)),
          used=_sends(used=23), level=_sends(level=2), level_same=_sends(level=2),
          up=_sends(up="123"), clock=_sends(clock="11:43"),
          fix=_sends(fix=False), quality=_sends(quality=1), store=_sends(store=(6, "7 nap")))
_TftSpi.frames = 0
_show(route=None, km="", used=7, quality=2, store=(7, "6 nap"))
_both = _TftSpi.frames
_show()
_TftSpi.out[:] = []
for _i in range(20):
    _ft.frame()
_still = sum(1 for b in _TftSpi.out if len(b) > 8) == 0
check("TFT-ZONES: an unchanged state sends nothing, for 20 frames too; the route, km, "
      "satellites, WiFi level, clock, fix and upload redraw the top zone only (4 bands), "
      "quality and flash the low zone only (1 band); up_on alone nothing",
      _z == dict(same=0, same2=0, up_on=0, km=4, route=4, route_same=0, used=4, level=4,
                 level_same=0, up=4, clock=4, fix=4, quality=1, store=1)
      and _both == 5 and _still and _long, repr((_z, _both, _still, _long)))
# the low zone is rows 64-79: one whole band to the panel's rows YO+64..YO+79
# (it was rows 63-79: a 16-row band and a second one of a single row); the top
# zone's last band ends at row 63, paper in both zones
_sends()                                 # (the panel at _zcur again: _show() drew _STD)
_sends(store=(9, "5 nap"))
_low_data = [len(b) for b in _TftSpi.out if len(b) > 8]
_low_win = [bytes(b) for b in _TftSpi.out if len(b) == 4]
_sends(clock="11:44")
_top_win = [bytes(b) for b in _TftSpi.out if len(b) == 4]
_top_data = [len(b) for b in _TftSpi.out if len(b) > 8]
_rows = lambda a, b: bytes((a >> 8, a & 255, b >> 8, b & 255))   # a 0x2B window (">HH")
check("TFT-LOWBAND: the low zone goes up as one 16-row band (rows 64-79), the top "
      "zone's last band ends at row 63; no 1-row band",
      _low_data == [160 * 16 * 2] and _low_win.count(_rows(_ft.YO + 64, _ft.YO + 79)) == 1
      and _rows(_ft.YO + 48, _ft.YO + 63) in _top_win and _top_data == [160 * 16 * 2] * 4
      and _ft.LOW_Y == 64 and not hasattr(_ft, "TOP_H") and not hasattr(_ft, "TILE_Y")
      and _rect(0, 63, 160, 64) == {_PAPER_C},
      repr((_low_data, _low_win, _top_data)))

# today's route: the logger's side
M_E6 = hl._rtm._CM_E6 / 100
_rt_dir = os.path.join(diag_dir, "route")
os.makedirs(_rt_dir, exist_ok=True)
hl._rtm.ROUTE_FILE = os.path.join(_rt_dir, "route.bin")
_DAY = (hl._days(2026, 6, 15) - hl.EPOCH_DAYS) * 86400 + 36000   # 12:00 Hungarian
_Rt = hl._Rt


def _rfresh():
    _rt_rm = [hl._rtm.ROUTE_FILE, hl._rtm.ROUTE_FILE + ".tmp"]
    for _n in _rt_rm:
        try:
            os.remove(_n)
        except OSError:
            pass
    hl._rt_start()
    hl._rtm._rt_reset(-1)
    _Rt.view, _Rt.km, _Rt.tail, _Rt.drawn, _Rt.saved = None, "", None, None, None
    _Rt.hour, _Rt.moved, _Rt.unsaved, _Rt.waiting, _Rt.save_ok = None, False, False, False, True
    hl._tft = _ft
    hl._tft_t[:] = [None, None, 0, 0, 0]


def _rline(lat, lon, s, anchor=False):
    """A track line as _sample_line and _still_heartbeat write them, format 1 (an
    anchor's time noted in log["hb"], as _still_heartbeat does)."""
    tc = hl._stamp_s(s)[1]
    if anchor:
        hl.log.setdefault("hb", []).append(tc)
        return "%.6f,%.6f,,,%s\n" % (lat, lon, tc)
    return "%.6f,%.6f,120.5,1.0,%s\n" % (lat, lon, tc)


def _rfeed(*lines):
    hl._rt_feed(list(lines), len(lines))


def _rat(east_m, north_m, s, anchor=False, lat0=10.0, lon0=20.0):
    """A line that many metres from the made-up origin."""
    lat = lat0 + north_m / M_E6 / 1e6
    return _rline(lat, lon0 + east_m / M_E6 / 1e6 / math.cos(math.radians(lat0)), s, anchor)


def _rview(s=None):
    """A look at the route, the clock at s."""
    _clock[0] += hl._rtm.ROUTE_DRAW
    if s is not None:
        hl.log["clock"] = (s, hl._stamp())
    hl._rt_tick(_clock[0])
    return _Rt.view


hl.log_reset()
hl.st.update(valid=False, pos_at=None)

# A real day's route, its shape only: moved to a made-up origin and date, thinned.
# (east dm, north dm, s, an anchor point): two trips, the second starting at an anchor
# with the 44 m jump after it, as it did on the board.
_ROUTE_DAY = [
  [
    (0,0,0,0),(60,-18,2,0),(150,13,4,0),(568,207,14,0),(679,80,17,0),(1053,-592,35,0),
    (1199,-592,39,0),(1563,-458,44,0),(9705,3451,109,0),(13688,5275,138,0),(14092,5411,141,0),
    (15002,5497,148,0),(15194,5542,150,0),(15457,5653,155,0),(16011,6011,337,0),
    (16020,6056,344,0),(15957,6134,346,0),(15324,6516,355,0),(14772,7085,396,0),
    (14509,7495,403,0),(14337,7904,408,0),(14273,8171,411,0),(14238,8518,415,0),
    (14211,9816,429,0),(14115,11484,489,0),(14002,11916,493,0),(13892,12138,495,0),
    (13741,12349,497,0),(13334,12672,501,0),(8138,15990,545,0),(6494,17153,559,0),
    (6163,17426,562,0),(5037,18521,573,0),(4479,19157,579,0),(3332,20567,594,0),
    (3341,20689,597,0),(3426,20756,599,0),(4000,20811,605,0),(4447,20905,609,0),
    (4670,20989,611,0),(5387,21367,618,0),(7095,21690,644,0),(8831,21868,659,0),
    (8886,21892,660,0),(8932,21994,662,0),(8793,23044,682,0),(8762,23120,700,0),
    (8481,23164,754,0),(8274,23057,775,0),(7807,22750,820,0),(7788,22617,837,0),
    (7743,22657,855,0),(7785,22688,861,0),(7795,22535,884,0),
  ],
  [
    (7856,22230,5588,1),(8029,21825,5589,0),(6840,21696,5599,0),(6087,21558,5606,0),
    (5952,21567,5608,0),(5812,21696,5612,0),(5748,21705,5613,0),(5594,21645,5615,0),
    (4736,21100,5624,0),(4236,20922,5629,0),(3717,20878,5635,0),(2790,20878,5674,0),
    (2238,20811,5679,0),(1939,20687,5682,0),(597,19904,5696,0),(-601,19272,5709,0),
    (-898,19148,5714,0),(-1108,19139,5718,0),(-1177,19054,5720,0),(-1127,18961,5722,0),
    (4440,14838,5780,0),(4407,14753,5782,0),(1823,12183,5815,0),(1662,11907,5818,0),
    (1477,11262,5825,0),(1401,11093,5828,0),(1431,10993,5830,0),(1693,10904,5834,0),
    (3172,10572,5850,0),(3422,10497,5896,0),(3481,10452,5898,0),(3493,10370,5900,0),
    (3422,10281,5902,0),(2421,9807,5913,0),(2368,9770,5914,0),(2333,9681,5916,0),
    (3660,6676,5961,0),(3612,6605,5963,0),(1191,4844,6024,0),(1182,4766,6026,0),
    (1211,4710,6027,0),(1743,3816,6038,0),(1746,3683,6040,0),(1519,3438,6044,0),
    (-360,1993,6072,0),(-342,1855,6075,0),(467,320,6097,0),(402,229,6100,0),(79,89,6107,0),
    (346,267,6209,0),
  ],
]


def _rday():
    """The fixture's lines, trip by trip, and the km of its real lines, by hand."""
    out, m = [], 0.0
    for trip in _ROUTE_DAY:
        lines = [_rat(e / 10, n / 10, _DAY + t, a == 1) for e, n, t, a in trip]
        real = [r for r in trip if not r[3]]
        for a, b in zip(real, real[1:]):
            m += math.hypot(b[0] - a[0], b[1] - a[1]) / 10
        out.append(lines)
    return out, m


_rfresh()
_trips, _hand = _rday()
for _tr in _trips:
    _rfeed(*_tr)
_v = _rview(_DAY + 7000)
_cap_ok = _Rt.n <= hl._rtm.ROUTE_CAP and len(_Rt.pts) == 2 * hl._rtm.ROUTE_CAP and len(_Rt.xy) == 2 * hl._rtm.ROUTE_CAP + 2
_rx = [_v[0][2 * i] for i in range(_v[1])]
_ry = [_v[0][2 * i + 1] & 127 for i in range(_v[1])]
_flags = [i for i in range(_v[1]) if _v[0][2 * i + 1] & 128]
_e = [r for t in _ROUTE_DAY for r in t if not r[3]]
_real_w = (max(r[0] for r in _e) - min(r[0] for r in _e)) / 10
_real_h = (max(r[1] for r in _e) - min(r[1] for r in _e)) / 10
_sc = (max(_ry) - min(_ry)) / _real_h
check("ROUTE-REPLAY: a real day's points give 8,6 km without its anchor's 44 m, two trips, "
      "inside the buffer and the field: fitted, centred, north up, the true aspect",
      _Rt.km == "8,6 km" and abs(_Rt.cm / 100 - _hand) < 3 and _cap_ok and len(_flags) == 2
      and _flags[0] == 0 and _v[2] == _flags[1]
      and 0 <= min(_rx) and max(_rx) <= hl._rtm.ROUTE_W and 0 <= min(_ry) and max(_ry) <= hl._rtm.ROUTE_H
      and max(_ry) - min(_ry) == hl._rtm.ROUTE_H
      and abs((max(_rx) - min(_rx)) / _real_w / _sc - 1) < 0.05
      and abs(min(_rx) + max(_rx) - hl._rtm.ROUTE_W) <= 2
      and _ry[0] > _ry[_flags[1] - 1],           # the way out goes north: up
      repr((_Rt.km, _Rt.cm, _hand, _Rt.n, _flags, _v[2], min(_rx), max(_rx), min(_ry), max(_ry))))

# anchors add nothing, and neither does a false jump next to one
_rfresh()
_rfeed(_rat(0, 0, _DAY), _rat(100, 0, _DAY + 10))
_c1, _n1 = _Rt.cm, _Rt.n
_rfeed(_rat(5000, 0, _DAY + 20, True))
_c2, _n2 = _Rt.cm, _Rt.n
_rfeed(_rat(200, 0, _DAY + 30))
_c3 = _Rt.cm
check("ROUTE-ANCHOR: an anchor point 5 km off adds no km and no point, and the next real "
      "line counts from the last real one",
      abs(_c1 - 10000) < 3 and _c2 == _c1 and _n2 == _n1 and abs(_c3 - 20000) < 5, repr((_c1, _c2, _c3)))
_rfresh()
_rfeed(_rat(0, 0, _DAY))
hl._rt_trip(_DAY + 100)
_rfeed(_rat(0, 0, _DAY + 90, True), _rat(44, 0, _DAY + 100), _rat(55, 0, _DAY + 101))
check("ROUTE-JUMP: a stay's end: the anchor and the way out's first line 44 m on (158 km/h, "
      "measured) count nothing, only the way out itself; a new trip",
      abs(_Rt.cm - 1100) < 15 and _Rt.pts[2] & 1 == 1, repr((_Rt.cm, _Rt.n)))

# a fix of a second without GGA has no height and no HDOP either: it is track,
# only the logger's own anchor points (told by their time) add nothing
_rfresh()
hl.log_reset()
_rfeed(_rat(0, 0, _DAY), _rat(0, 55, _DAY + 1).replace(",120.5,1.0,", ",,,"),
       _rat(0, 110, _DAY + 2).replace(",120.5,1.0,", ",,,"), _rat(0, 165, _DAY + 3))
_rmc = (_Rt.n, _Rt.cm)
_rfeed(_rat(5000, 0, _DAY + 20, True))
check("ROUTE-RMC-ONLY: a line without height and HDOP (a second with RMC only) is a "
      "point of the route like any other, 3 x 55 m; an anchor point is told by its time",
      _rmc[0] == 4 and abs(_rmc[1] - 16500) < 20 and (_Rt.n, _Rt.cm) == _rmc
      and hl.log.get("hb") == [], repr((_rmc, _Rt.n, _Rt.cm, hl.log.get("hb"))))

# a heartbeat whose stamp would not follow the last line waits a second, not a pass
hl.log_reset()
_sl = hl.log["still"]
_sl.update(active=True, anchor=(10.5, 20.5))
hl.log["clock"] = (_DAY, hl._stamp())
hl.log["last_t"] = hl._stamp_s(_DAY + 30)[0]
hl._still_heartbeat(_clock[0])
_hb_due = hl._recent_s(_sl["hb_at"], hl.STILL_HEARTBEAT // 1000)   # (hb_at: a Stamp)
_clock[0] += 1000
_hb_wait = (len(hl.log["batch"]), _sl["hb_at"] is not None and _hb_due
            and not hl._recent_s(_sl["hb_at"], hl.STILL_HEARTBEAT // 1000))
hl.log["last_t"] = None
hl._still_heartbeat(_clock[0])
check("ROUTE-HB-WAIT: an anchor point whose time would not follow the last line is not "
      "written, and the next try is a second on, not every pass; then it is written",
      _hb_wait == (0, True) and len(hl.log["batch"]) == 1 and _sl["hb_at"] == hl._stamp(),
      repr((_hb_wait, len(hl.log["batch"]), _sl["hb_at"], hl._stamp())))
hl.log_reset()

# through the logger itself: only what flush() really wrote counts
_rfresh()
hl.log_reset()
hl.st.update(date="2026-06-15", time="10:00:00", valid=True, lat=10.0, lon=20.0, pos_at=_clock[0],
             rx=_clock[0], alt=120.5, hdop=1.0, hdop_at=_clock[0], fixtype=3)


def _rrec(east, s):
    p = (10.0, 20.0 + east / M_E6 / 1e6 / math.cos(math.radians(10.0)))
    tc = hl._stamp_s(s)[1]
    hl._record((hl._stamp_s(s)[0], hl._line("%.6f,%.6f" % p, ("120.5", "1.0"), tc)), p)


for _i in range(5):
    _rrec(_i * 20, _DAY + _i)
_held = _Rt.cm                           # in RAM only: nothing yet
hl.flush(None)
_wrote = _Rt.cm
_rrec(120, _DAY + 5)
_fgood = hl.log["file"]
hl.log["file"] = os.path.join(_rt_dir, "no", "such", "dir.trb")
hl.log["created"] = False
hl.flush(None)
_failed = (_Rt.cm, len(hl.log["batch"]))
hl.log["file"] = _fgood
hl.log["created"] = True
hl.log["wfail"] = False
hl.flush(None)
_after = _Rt.cm
# an anchor point written by the logger
_sl = hl.log["still"]
_sl.update(anchor=(10.5, 20.5), active=True)
hl.log["clock"] = (_DAY + 100, hl._stamp())
hl._still_heartbeat(_clock[0])
_hb = len(hl.log["batch"])
hl.flush(None)
_hb_cm = (_Rt.cm, _Rt.n, len(hl.log["batch"]))
hl.log["still"] = hl._still_state()
check("ROUTE-FLUSH: lines count when flush() wrote them, not when recorded nor when the "
      "write failed; the logger's own anchor point goes through and adds nothing",
      _held == 0 and abs(_wrote - 8000) < 30 and _failed == (_wrote, 1) and abs(_after - 12000) < 40
      and _hb == 1 and _hb_cm[0] == _after and _hb_cm[2] == 0,
      repr((_held, _wrote, _failed, _after, _hb, _hb_cm)))

# the drift a stay's proof drops never counted
_rfresh()
hl.log_reset()
hl.log["clock"] = (_DAY, hl._stamp())
for _i in range(10):
    _rrec(_i * 50, _DAY + _i)
for _i in range(40):                     # standing at 450 m, 20 m of drift a line
    _rrec(450 + (20 if _i % 2 else 0), _DAY + 10 + _i)
_anchor = (10.0, 20.0 + 450 / M_E6 / 1e6 / math.cos(math.radians(10.0)))
hl._still_enter(_clock[0], _anchor, hl._stamp_s(_DAY + 10)[1], 40)
hl.flush(None)
_drift_cm = _Rt.cm
hl.log["still"] = hl._still_state()
check("ROUTE-DRIFT: a stay's proof drops the drift from the track: 800 m of it adds nothing "
      "(only the way in, 450 m)", 44000 < _drift_cm < 47000, repr(_drift_cm))

# a failure here must not stop the logging
_rfresh()
hl.log_reset()
_dl0, _dw0 = [], hl._diag_write
hl._diag_write = _dl0.append
_rl0 = hl._rtm._rt_line


def _rboom(line):
    raise ValueError("route")


hl._rtm._rt_line = _rboom
_rok = []
for _i in range(hl.TFT_MAX_ERR):
    _rrec(_i * 10, _DAY + _i)
    hl.flush(None)
    _rok.append((len(hl.log["batch"]), hl.log["points"]))
hl._rtm._rt_line = _rl0
hl._diag_write = _dw0
check("ROUTE-FAIL: a route that raises leaves each line written and gone from the batch; it "
      "counts as the display's errors do: TFT_MAX_ERR in a row and the display goes dark",
      _rok == [(0, 1), (0, 2), (0, 3)] and hl._tft is None and len(_dl0) == 1
      and _dl0[0].startswith("bug tft ")
      and [p[:2] for p in _pin_levels if p[0] == 21][-1:] == [(21, 0)], repr((_rok, _dl0)))
_rfresh()
_rm0 = hl._rtm._rt_project


def _rboom2():
    raise MemoryError()


hl._rtm._rt_project = _rboom2
_rfeed(_rat(0, 0, _DAY))
_st_ok = True
try:
    hl._tft_state(_clock[0] + hl._rtm.ROUTE_DRAW)
except Exception:
    _st_ok = False
_errs = hl._tft_t[4]
hl._rtm._rt_project = _rm0
hl._tft_t[4] = 0
check("ROUTE-FAIL-TICK: a tick that raises is caught and counted, the values still come",
      _st_ok and _errs == 1, repr((_st_ok, _errs)))

# the Hungarian day
_rfresh()
_w0 = (hl._days(2026, 11, 4) - hl.EPOCH_DAYS) * 86400 + 22 * 3600 + 59 * 60 + 50   # 23:59:50 CET
_rfeed(_rat(0, 0, _w0 - 10), _rat(100, 0, _w0))
_before = _Rt.km, _Rt.cm > 0, _Rt.n
_d0 = _Rt.day
_rfeed(_rat(200, 0, _w0 + 20))           # 00:00:10
_after = _Rt.cm, _Rt.n, _Rt.day
_rfresh()
_rfeed(_rat(0, 0, _w0 - 10), _rat(100, 0, _w0))
_rview(_w0)
_stays = _Rt.cm > 0
_rview(_w0 + 20)                         # midnight: no line needed
_tick = _Rt.cm, _Rt.n, _Rt.km, _Rt.view[1]
_rfeed(_rat(100, 0, _w0))                # held over midnight: yesterday's
_old = _Rt.cm, _Rt.n
_rfresh()
_s0 = (hl._days(2026, 7, 1) - hl.EPOCH_DAYS) * 86400 + 21 * 3600 + 59 * 60 + 50    # 23:59:50 CEST
_rfeed(_rat(0, 0, _s0 - 10), _rat(100, 0, _s0))
_sum1 = _Rt.cm
_rfeed(_rat(150, 0, _s0 + 5))            # 23:59:55, no new day yet
_sum2 = _Rt.cm
_rfeed(_rat(200, 0, _s0 + 20))
_sum3 = _Rt.cm, _Rt.n
_ut = hl._rtm._rt_day(_w0) + 1 == hl._rtm._rt_day(_w0 + 20) and hl._rtm._rt_day(_s0) + 1 == hl._rtm._rt_day(_s0 + 20)
check("ROUTE-MIDNIGHT: reset at local midnight, CET and CEST (not at UTC's): a line of the "
      "new day or the clock alone, km and points gone; a held line of yesterday changes nothing",
      _after == (0, 1, _d0 + 1) and _stays and _tick == (0, 0, "0,0 km", 0) and _old == (0, 0)
      and _sum1 > 0 and _sum2 > _sum1 and _sum3 == (0, 1) and _ut and _before[1],
      repr((_before, _after, _tick, _old, _sum1, _sum2, _sum3)))

# halving: any day fits
_rfresh()
_pts0, _xy0 = _Rt.pts, _Rt.xy
_ns, _steps = [], []
_rs = _DAY
for _i in range(3000):
    _rfeed(_rat(_i * 200, (_i % 7) * 40, _rs + _i * 10))
    _ns.append(_Rt.n)
    _steps.append(_Rt.step)
_first = _Rt.pts[0] >> 1, _Rt.pts[1]
_last = _Rt.pts[2 * (_Rt.n - 1)] >> 1, _Rt.pts[2 * (_Rt.n - 1) + 1]
_want_last = _rat(2999 * 200, (2999 % 7) * 40, 0).split(",")
_want_first = _rat(0, 0, 0).split(",")
_keep = (_Rt.pts is _pts0 and _Rt.xy is _xy0 and len(_pts0) == 2 * hl._rtm.ROUTE_CAP)
_v = _rview(_rs + 30000)
_rx = [_v[0][2 * i] for i in range(_v[1])]
_mk = sum(1 for i in range(_Rt.n) if _Rt.pts[2 * i] & 1)
_rfresh()
for _i in range(hl._rtm.ROUTE_CAP):
    _Rt.pts[2 * _i] = (47000000 + _i) << 1
    _Rt.pts[2 * _i + 1] = 18000000 + _i
_Rt.n = hl._rtm.ROUTE_CAP
_Rt.pts[2 * 5] |= 1                      # a mark on a point that goes
_Rt.pts[2 * 63] |= 1                     # and on the last
_hstep = _Rt.step
hl._rtm._rt_halve()
_h = [(_Rt.pts[2 * _i] >> 1, _Rt.pts[2 * _i + 1], _Rt.pts[2 * _i] & 1) for _i in range(_Rt.n)]
_h_ok = (_Rt.n == 33 and _h[0] == (47000000, 18000000, 0) and _h[-1] == (47000063, 18000063, 1)
         and _Rt.step == 2 * _hstep and [m for _a, _b, m in _h].count(1) == 2 and _h[3] == (47000006, 18000006, 1)
         and all(_h[_i][0] == 47000000 + 2 * _i for _i in range(32)))
for _i in range(40):                     # however often: a spacing the file can hold
    _Rt.n = hl._rtm.ROUTE_CAP
    hl._rtm._rt_halve()
_h_cap = _Rt.step <= 2 * hl._rtm.ROUTE_STEP_MAX and _Rt.step > 1 << 20
_Rt.day, _Rt.last_s = 1, 1
hl._rtm._rt_save(_clock[0])
_h_cap = _h_cap and hl._rtm._rt_load()
_rfresh()
_rs2 = _DAY
_tr_marks = []
for _t in range(8):                      # short trips: their marks must outlive halving
    hl._rt_trip(_rs2)
    for _i in range(100):
        _rfeed(_rat(_t * 30000 + _i * 200, 0, _rs2))
        _rs2 += 10
_marks = [i for i in range(_Rt.n) if _Rt.pts[2 * i] & 1]
_sv = _rview(_rs2)
check("ROUTE-HALVE: never past the buffer, the same one for the whole day, the spacing "
      "doubling; the first point and the last position stay; the km still add up; the trips' "
      "marks survive, moved on to the next point kept",
      _h_ok and _h_cap and max(_ns) == hl._rtm.ROUTE_CAP and _keep and _steps[-1] > _steps[0] and _steps[-1] % hl._rtm.ROUTE_STEP == 0
      and all(b in (a, 2 * a) for a, b in zip(_steps, _steps[1:]))
      and _first == (round(float(_want_first[0]) * 1e6), round(float(_want_first[1]) * 1e6))
      and _last == (round(float(_want_last[0]) * 1e6), round(float(_want_last[1]) * 1e6))
      and _mk == 1 and min(_rx) >= 0 and max(_rx) <= hl._rtm.ROUTE_W
      and _rx[0] == min(_rx) and _rx[-1] == max(_rx) and len(_marks) == 8 and _marks[0] == 0
      and _sv[2] == _marks[-1] and abs(_Rt.cm - 8 * 99 * 20000) < 8 * 99 * 3,
      repr((_h_ok, max(_ns), _steps[-1], _first, _last, _mk, _marks, _Rt.cm)))

# trips: a stay's end, a fix gap's new file; the time between lines
_rfresh()
hl.log_reset()
_rfeed(_rat(0, 0, _DAY), _rat(100, 0, _DAY + 60))
_rfeed(_rat(200, 0, _DAY + 60 + hl.NEW_FILE_GAP))      # exactly the gap: same trip
_same = _Rt.cm, sum(_Rt.pts[2 * i] & 1 for i in range(_Rt.n))
_rfeed(_rat(5000, 0, _DAY + 61 + 2 * hl.NEW_FILE_GAP))  # past it: a new one
_new = _Rt.cm, sum(_Rt.pts[2 * i] & 1 for i in range(_Rt.n))
_sl = hl.log["still"]
_sl.update(active=True, anchor=(10.0, 20.0), aref=(10.0, 20.0), rn=0, ri=0)
_Rt.trip = None
hl.st.update(date="2026-06-15", time="11:30:00")
hl._still_leave()
_leave = _Rt.trip
_Rt.trip = None
hl.log["file"] = "x"
hl.log.update(fix=False, lost_at=hl._stamp() - hl.NEW_FILE_GAP - 1, created=True)
hl.st.update(valid=True, lat=10.0, lon=20.0, pos_at=_clock[0], rx=_clock[0])
_cf0 = hl._close_file
hl._close_file = lambda fx=None: True
hl.log["last_sample"] = _clock[0]
hl.log_tick()
_gap = _Rt.trip
hl._close_file = _cf0
hl.log_reset()
_rfresh()
hl.st.update(valid=False, pos_at=None)
check("ROUTE-TRIP: more than NEW_FILE_GAP between lines, a stay's end and the fix gap of a "
      "new file each start a trip: no km across",
      _same[1] == 1 and abs(_same[0] - 20000) < 5 and _new[1] == 2 and _new[0] == _same[0]
      and _leave == "20260615T113000Z" and _gap == "20260615T113000Z",
      repr((_same, _new, _leave, _gap)))

# the file: a reboot's little loss, and anything wrong with it ignored
_rfresh()
for _tr in _trips:
    _rfeed(*_tr)
_rview(_DAY + 7000)
_n0, _c0, _km0, _st0a = _Rt.n, _Rt.cm, _Rt.km, _Rt.step
_p0 = list(_Rt.pts)[:2 * _n0]
with open(hl._rtm.ROUTE_FILE, "rb") as f:
    _good = f.read()
_size_ok = len(_good) == 24 + 8 * _n0 + 4 and len(_good) <= 24 + 8 * hl._rtm.ROUTE_CAP + 4


def _rboot(data, clock=None):
    """A boot with this file; clock: the first fix's seconds."""
    hl._Rt.pts = None
    _rfresh()
    if data is not None:
        with open(hl._rtm.ROUTE_FILE, "wb") as f:
            f.write(data)
        try:
            hl._rtm._rt_load()
        except (ValueError, TypeError):
            return "raised"
    hl.log["clock"] = None
    if clock is not None:
        _rview(clock)
    return _Rt.n, _Rt.cm, _Rt.km


_same_day = _rboot(_good, _DAY + 7100)
_pts_back = list(_Rt.pts)[:2 * _n0] == _p0 and _Rt.step == _st0a and _Rt.view[1] == _n0
_rfeed(_rat(0, 0, _DAY + 7150))
_goes_on = _Rt.cm == _c0 and sum(_Rt.pts[2 * i] & 1 for i in range(_Rt.n)) == 3   # (long off: a new trip)
_rboot(_good, _DAY + 7100)
_last_t = max(r[2] for t in _ROUTE_DAY for r in t)
_rfeed(_rat(_ROUTE_DAY[-1][-1][0] / 10 + 100, _ROUTE_DAY[-1][-1][1] / 10, _DAY + _last_t + 60))
_short = abs(_Rt.cm - _c0 - 10000) < 15 and sum(_Rt.pts[2 * i] & 1 for i in range(_Rt.n)) == 2
_rboot(_good)
_wait = (_Rt.waiting, _Rt.view, _Rt.km)
_rview()
_wait2 = (_Rt.waiting, _Rt.view and _Rt.view[1], _Rt.km, _Rt.cm)
_old_day = _rboot(_good, _DAY + 86400)
_rboot(_good)
_rview()
_before = (_Rt.waiting, _Rt.view[1], _Rt.km, _Rt.view[3])
with open(hl._rtm.ROUTE_FILE, "rb") as _f:
    _kept = _f.read() == _good           # (a look without a fix writes nothing)
_rview(_DAY + 86400)
_after = (_Rt.waiting, _Rt.view[1], _Rt.km, _Rt.view[3] != _before[3])
_rboot(_good)
_rview()
_rview(_DAY + 7100)
_same = (_Rt.waiting, _Rt.view[1], _Rt.km, _Rt.cm)
_rboot(None)
_rview()
_no_file = (_Rt.view, _Rt.km)
check("ROUTE-BEFORE-FIX: a saved route shows at once without a fix, and writes nothing; the "
      "first fix keeps it the same day and empties it, redrawn, another day; no file: no view",
      _wait2 == (True, _n0, _km0, _c0) and _before[:3] == (True, _n0, _km0) and _kept
      and _after == (False, 0, "0,0 km", True) and _same == (False, _n0, _km0, _c0)
      and _no_file == (None, ""),
      repr((_wait2, _before, _kept, _after, _same, _no_file)))


# NTP: the clock and the route's day before the first fix
class _NtpMod:
    SOCK_DGRAM = 2
    reply = None
    echo = True                          # the answer's originate time: the request's
    addr = [(2, 2, 17, "", ("192.0.2.1", 123))]
    asked, closed, sent, wait = [], [], [], []

    @staticmethod
    def getaddrinfo(host, port, fam, typ):
        _NtpMod.asked.append((host, port, typ))
        if isinstance(_NtpMod.addr, Exception):
            raise _NtpMod.addr
        return _NtpMod.addr

    class socket:
        def __init__(self, fam, typ, proto):
            pass

        def settimeout(self, t):
            _NtpMod.wait.append(t)

        def sendto(self, b, a):
            _NtpMod.sent.append(bytes(b))

        def recv(self, n):
            r = _NtpMod.reply
            if isinstance(r, Exception):
                raise r
            if _NtpMod.echo and len(r) >= 32:
                r = r[:24] + _NtpMod.sent[-1][40:48] + r[32:]
            return r

        def close(self):
            _NtpMod.closed.append(1)


def _nreply(s, first=0x24, stratum=2, size=48):
    b = bytearray(48)
    b[0], b[1] = first, stratum
    b[40:44] = ((s + hl._NTP_2020) & 0xFFFFFFFF).to_bytes(4, "big")
    return bytes(b[:size])


def _nask(reply, addr=None):
    _NtpMod.reply = reply
    _NtpMod.addr = [(2, 2, 17, "", ("192.0.2.1", 123))] if addr is None else addr
    return hl._ntp_ask()


_n_sock, _n_build, _n_srv, _n_wifi = hl.socket, hl.FW_BUILD, hl.NTP_SERVER, hl._wf.wifi["state"]
hl.socket = _NtpMod
hl.FW_BUILD = hl.EPOCH_DAYS * 86400 + _DAY - 86400 * 30
_NtpMod.closed[:] = []
_n_good = _nask(_nreply(_DAY))
_n_query = _NtpMod.sent[-1][0] == 0x23 and len(_NtpMod.sent[-1]) == 48
_n_bad = [_nask(x) for x in (b"", _nreply(_DAY, size=47), _nreply(_DAY, first=0x23),
                             _nreply(_DAY, first=0xE4), _nreply(_DAY, stratum=0),
                             _nreply(_DAY, stratum=16), _nreply(_DAY - 86400 * 31),
                             _nreply(-hl._NTP_2020), OSError(110))]
_n_closed = len(_NtpMod.closed) == 10
hl._dns.clear()                          # (no address from before: none to fall back on)
hl._dns_bad.clear()
_n_nodns = [_nask(_nreply(_DAY), OSError(-2))]
hl._dns_bad.clear()
_n_nodns.append(_nask(_nreply(_DAY), []))
hl._dns.clear()
hl._dns_bad.clear()

# DNS-CACHE: lwIP resolves for 7 s without an answer (measured), nothing else
# runs, the UART fills. A lookup that failed slowly (DNS_SLOW) is not asked
# again on that network for DNS_RETRY or until a new IP: the address that
# network resolved before is used, or it fails at once. A fast failure (no
# such name) is only that; another network's address is never used (a LAN
# address reached with the API key on a stranger's LAN)
class _DnsUp(object):
    """A station with its IP (a slow lookup marks the network only then)."""
    def status(self, *a):
        return hl.network.STAT_GOT_IP


_dc_ssid = hl._wf.wifi["ssid"]
_dc_wl = hl._wf.wifi["wlan"]
hl._wf.wifi["wlan"] = _DnsUp()
_dc_ga = _NtpMod.getaddrinfo
_dc_slow = [0]


def _dc_getaddrinfo(host, port, fam, typ):
    _clock[0] += _dc_slow[0]
    return _dc_ga(host, port, fam, typ)


_NtpMod.getaddrinfo = staticmethod(_dc_getaddrinfo)
try:
    hl._dns.clear()
    hl._dns_bad.clear()
    hl._wf.wifi["ssid"] = "home"
    del _NtpMod.asked[:]
    _dc = [_nask(_nreply(_DAY))]                    # resolved on home: kept
    _dc.append(_nask(_nreply(_DAY), OSError(-202)))  # fast failure: only that
    _dc_slow[0] = 7000
    _dc.append(_nask(_nreply(_DAY), OSError(-202)))  # slow: home's address
    _dc_slow[0] = 0
    _dc.append(_nask(_nreply(_DAY), OSError(-202)))  # not asked again
    _dc_asked = len(_NtpMod.asked)
    hl._wf.wifi["ssid"] = "phone"
    _dc_slow[0] = 7000
    _dc.append(_nask(_nreply(_DAY), OSError(-202)))  # another net: never home's
    _dc_slow[0] = 0
    _dc.append(_nask(_nreply(_DAY)))                # phone: fails at once
    _dc_asked2 = len(_NtpMod.asked)
    hl._dns_bad.clear()                             # (a new IP: _wifi_got_ip)
    _dc.append(_nask(_nreply(_DAY)))                # asked again
    _dc_asked3 = len(_NtpMod.asked)
    _dc_src = inspect.getsource(hl._wf._wifi_got_ip)
finally:
    _NtpMod.getaddrinfo = staticmethod(_dc_ga)
    hl._wf.wifi["ssid"] = _dc_ssid
    hl._wf.wifi["wlan"] = _dc_wl
    hl._dns.clear()
    hl._dns_bad.clear()
check("DNS-CACHE: a fast failure is only that; a slow one uses that network's address and "
      "does not ask again; another network's address is never used; a new IP asks again",
      _dc == [_DAY, None, _DAY, _DAY, None, None, _DAY]
      and (_dc_asked, _dc_asked2, _dc_asked3) == (3, 4, 5)
      and "_dns_bad.pop(" in _dc_src,
      repr((_dc, _dc_asked, _dc_asked2, _dc_asked3)))
# UPL-AWAY-HTML: a 400/413/422 quarantines its batch, away too and JSON or
# not: taken as no answer away, a poison batch (Rails' own HTML 400, the
# proxy's HTML 413) held every track behind it for the whole trip
_ah_dir = tempfile.mkdtemp()
_ah = []
for home_, ct_ in ((False, "text/html"), (True, "text/html"),
                   (False, "application/json")):
    online(_ah_dir)
    _ah_p = os.path.join(_ah_dir, "20261005_160000.trk")
    make_trk(_ah_p, 10)
    gl._wf.wifi["home"] = home_
    _post_code[0] = 400
    _post_headers[0] = {"Content-Type": ct_}
    pump()
    _ah.append(os.path.exists(_ah_p + ".bad"))
_ah_state = gl.up["state"]
online(_ah_dir)
gl._wf.wifi["home"] = False
shutil.rmtree(_ah_dir, ignore_errors=True)
# a bad CA file: the radio waits out the backoff (it stayed on, 30 s retries)
gl.up["state"] = "ca err"
gl.up["next_at"] = _clock[0] + gl.BACKOFF_START
_ah_wait = gl._wf._upload_wait(_clock[0])
gl.up["state"] = "idle"
check("UPL-AWAY-HTML: a payload error quarantines its batch away and at home, JSON or not "
      "(away a non-JSON one taken as no answer held a poison batch for the whole trip); "
      "'ca err' waits out its backoff with the radio off",
      _ah == [True, True, True] and _ah_wait == gl.BACKOFF_START,
      repr((_ah, _ah_state, _ah_wait)))

# PB-PULSE: only the scan's errors are a failed pulse; what it leads to (a
# stay's end writes the track) raises on to the guarded tick (an OSError of
# that write was swallowed as a scan error, the stay never ended; anything
# else reset the board through run()'s crash path)


class _PbW(object):
    def __init__(self, fail=None):
        self.fail, self.on = fail, []

    def active(self, v=None):
        self.on.append(v)

    def scan(self):
        if self.fail:
            raise self.fail
        return [(b"ap", b"\x00" * 6, 1, -60, 3, 0)]


_pb_saved = (gl._stay_scan, gl._wf._home_seen, gl._wf._scan_empty)
_pb = []
try:
    gl._wf._scan_empty = lambda aps, k: False
    gl._wf._home_seen = lambda aps: None
    w_ = _PbW(OSError(5))                # the scan fails: no error out
    gl._wf._pb_pulse_radio(w_)
    _pb.append(w_.on)

    def _pb_boom(aps):
        raise OSError(28)                # the stay's write: ENOSPC
    gl._stay_scan = _pb_boom
    w_ = _PbW()
    diag_clear()
    try:
        gl._wf._pb_pulse_radio(w_)
        _pb.append(("said", w_.on, [ln for ln in diag_lines() if ln.startswith("bug keepalive")]))
    except OSError as e_:
        _pb.append(("raised", e_.args[0], w_.on))
finally:
    gl._stay_scan, gl._wf._home_seen, gl._wf._scan_empty = _pb_saved
import ast as _pb_ast
import textwrap as _pb_tw
_pb_src = "".join(
    '_guarded("keepalive", keepalive_tick' for n_ in _pb_ast.walk(_pb_ast.parse(
        _pb_tw.dedent(inspect.getsource(gl._loop))))
    if isinstance(n_, _pb_ast.Call) and getattr(n_.func, "id", "") == "_guarded"
    and n_.args and getattr(n_.args[0], "value", None) == "keepalive")
check("PB-PULSE: a failed scan is swallowed, the radio off; an error of what the scan led "
      "to is a diag line (was swallowed as a failed scan), not raised (a guarded pause "
      "stretched the pulses); keepalive_tick runs guarded (a call, not a comment)",
      _pb == [[True, False], ("said", [True, False], ["bug keepalive OSError(28)"])]
      and '_guarded("keepalive", keepalive_tick' in _pb_src
      and gl._guard_mem.get("keepalive") == [0, None],
      repr(_pb))

# WEB-UTC-SILENT: the GPS time goes as the position does: a silent
# receiver's last second was shown as live ("GPS time 10:00:00 UTC" under the
# GPS SILENT banner)
_wu_saved = (hl.st["rx"], hl.st.get("date"), hl.st.get("time"))
hl.st.update(date="2026-11-15", time="10:00:00")
hl.st["rx"] = _clock[0]
_wu_live = dict(hl._web_rows())["utc"]
hl.st["rx"] = _clock[0] - hl._rcv.NO_DATA - 1000
_wu_silent = dict(hl._web_rows())["utc"]
hl.st["rx"], hl.st["date"], hl.st["time"] = _wu_saved
check("WEB-UTC-SILENT: the GPS time while the receiver talks, null once it is silent",
      _wu_live is not None and _wu_silent is None, repr((_wu_live, _wu_silent)))

# GUARD-UART: the POST guard's timer runs during a blocking connect (measured:
# 13 times in a 6.7 s connect, the UART full at 8192 B meanwhile): it reads
# the UART too; read_uart is not re-entered (a call the timer lands in)
_gu_real = hl._rcv._read_uart
_gu_n = [0]
hl._rcv._read_uart = lambda: _gu_n.__setitem__(0, _gu_n[0] + 1)
try:
    hl._guard["until"] = hl.time.ticks_add(hl.time.ticks_ms(), 5000)
    hl._guard_cb(None)                   # armed: reads
    _gu_armed = _gu_n[0]
    hl._rcv._reading[0] = True           # inside a read already: left alone
    hl._guard_cb(None)
    hl._rcv.read_uart()
    _gu_inside = _gu_n[0]
    hl._rcv._reading[0] = False
    hl._guard["until"] = None
    hl._guard_cb(None)                   # not armed: nothing
    _gu_idle = _gu_n[0]
finally:
    hl._rcv._read_uart = _gu_real
    hl._rcv._reading[0] = False
    hl._guard["until"] = hl._guard["sock"] = None
check("GUARD-UART: the armed POST guard reads the UART each tick; not inside a read, not "
      "when idle", (_gu_armed, _gu_inside, _gu_idle) == (1, 1, 1),
      repr((_gu_armed, _gu_inside, _gu_idle)))
check("NTP-ASK: a good answer in seconds since 2020; short, not a server's, unsynchronised, "
      "stratum 0 or 16, before this build, an empty time, a timeout or no DNS: None; "
      "the socket always closed",
      _n_good == _DAY and _n_query and _n_bad == [None] * 9 and _n_closed
      and _n_nodns == [None, None], repr((_n_good, _n_bad, _n_closed, _n_nodns)))
_n_tx = _NtpMod.sent[-1][40:48] == _clock[0].to_bytes(4, "big") + bytes(4)
_NtpMod.echo = False
_n_stray = _nask(_nreply(_DAY))
_NtpMod.echo = True
_n_era_s = (hl._days(2037, 1, 1) - hl.EPOCH_DAYS) * 86400 + 3600
_n_fw = hl.FW_BUILD
hl.FW_BUILD = hl._days(2033, 1, 1) * 86400      # (a build of 2033: NTP_ERA reaches 2037)
_n_era = _nask(_nreply(_n_era_s))
hl.FW_BUILD = _n_fw
check("NTP-ASK-ECHO: the request carries the ticks as its transmit time; an answer whose "
      "originate time is not that (a stray or late datagram) is None; a time past the "
      "NTP era of 2036 reads as the next era (for a build of 2033, RG-4 has the rest)",
      _n_tx and _n_stray is None and _n_era == _n_era_s, repr((_n_tx, _n_stray, _n_era, _n_era_s)))

_n0a = _n0
hl._ntp[:] = [None, None, hl.NTP_RETRY // 2]     # (as at boot)
hl.log["clock"] = None
_NtpMod.asked[:] = []
_NtpMod.reply, _NtpMod.addr = OSError(110), [(2, 2, 17, "", ("192.0.2.1", 123))]
hl._wf.wifi["state"] = "sleep"
hl.ntp_tick(_clock[0])
_n_offline = len(_NtpMod.asked)
hl._wf.wifi["state"] = "connected"
hl.NTP_SERVER = None
hl.ntp_tick(_clock[0])
_n_off = len(_NtpMod.asked)
hl.NTP_SERVER = "ntp.test"
hl.ntp_tick(_clock[0])
hl.ntp_tick(_clock[0])
_n_once = len(_NtpMod.asked)
_n_w1 = hl._ntp[2]
_clock[0] += hl.NTP_RETRY * 2
hl.ntp_tick(_clock[0])
_n_w2 = hl._ntp[2]
for _i in range(12):
    _clock[0] += hl.NTP_RETRY_MAX
    hl.ntp_tick(_clock[0])
_n_cap = hl._ntp[2]
_NtpMod.reply = _nreply(_DAY)
_clock[0] += hl.NTP_RETRY_MAX
_n_lines = len(hl.log["batch"])
_n_diag = []
_n_dw = hl._diag_write
hl._diag_write = _n_diag.append
_n_tft = (hl._tft_t[0], hl._Rt.drawn)
hl._tft_t[0], hl._Rt.drawn = ("shown",), 5
hl.ntp_tick(_clock[0])
_n_redraw = (hl._tft_t[0], hl._Rt.drawn) == (None, None)
hl._tft_t[0], hl._Rt.drawn = _n_tft
hl._diag_write = _n_dw
_n_ok = hl._ntp[0] == (_DAY, hl._stamp()) and hl._ntp[2] == hl.NTP_AGAIN and _n_redraw
_n_asked = len(_NtpMod.asked)
_n_t0 = _clock[0]                        # (the try's time is a Stamp: the clock moves)
_clock[0] = _n_t0 + hl.NTP_AGAIN - 1000
hl.ntp_tick(_clock[0])
_n_held = len(_NtpMod.asked) == _n_asked
hl.log["clock"] = (_DAY, hl._stamp())
_n_url = hl.up["url"]
hl.up["url"] = "http://d.example"        # (https asks on: RN2-5)
_clock[0] = _n_t0 + hl.NTP_AGAIN * 2
hl.ntp_tick(_clock[0])
hl.up["url"] = _n_url
_n_fixed = len(_NtpMod.asked) == _n_asked
hl.log["clock"] = None
_clock[0] = _n_t0 + hl.NTP_AGAIN * 3
hl.ntp_tick(_clock[0])
_n_again = len(_NtpMod.asked) == _n_asked + 1
check("NTP-TICK: only connected, with a server and before a fix told the time; a failed try "
      "waits NTP_RETRY (it was twice that), doubling to the cap; an answer lasts NTP_AGAIN, "
      "says one diag line and writes no track line",
      _n_offline == 0 and _n_off == 0 and _n_once == 1 and _n_w1 == hl.NTP_RETRY
      and _n_w2 == 2 * hl.NTP_RETRY and _n_cap == hl.NTP_RETRY_MAX and _n_ok and _n_held
      and _n_fixed and _n_again and len(hl.log["batch"]) == _n_lines
      and _n_diag == ["clock ntp " + hl._stamp_s(_DAY)[0]],
      repr((_n_offline, _n_off, _n_once, _n_w1, _n_w2, _n_cap, _n_ok, _n_held, _n_fixed, _n_again, _n_diag)))

# (_DAY: 10:00 UTC on 2026-06-15, 12:00 in summer time)
_clock[0] += 1000
hl.st["rx"] = _clock[0]

hl._ntp[0] = (_DAY, hl._stamp())
_h_summer = _ls(None, None)
hl._ntp[0] = (_DAY - 86400 * 150, hl._stamp())
_h_winter = _ls(None, None)
_h_gps = _ls("2026-11-04", "10:42:10")
hl.st["rx"] = _clock[0] - hl._rcv.NO_DATA
hl._ntp[0] = (_DAY, hl._stamp())
_h_silent = _ls("2026-11-04", "10:42:10")
hl.st["rx"] = _clock[0]
hl._ntp[0] = (_DAY, hl._stamp() - 60)
_h_runs = _ls(None, None)
_clock_old = _clock[0]
hl._ntp[0] = None
_h_none = _ls(None, None)
check("NTP-CLOCK: before a fix the clock is NTP's in Hungarian time, summer and winter, and "
      "runs on; a fix wins; without either --:--",
      _h_summer == "12:00" and _h_winter == "11:00" and _h_gps == "11:42" and _h_silent == "12:00"
      and _h_runs == "12:01" and _h_none == "--:--",
      repr((_h_summer, _h_winter, _h_gps, _h_silent, _h_runs, _h_none)))
hl.st.update(date=None, time=None)

_rboot(_good)
_rview()
hl._ntp[0] = (_DAY + 7100, hl._stamp())
_rview()
_r_same = (_Rt.waiting, _Rt.view[1], _Rt.km, _Rt.cm)
_rboot(_good)
_rview()
hl._ntp[0] = (_DAY + 86400, hl._stamp())
_rview()
_r_next = (_Rt.waiting, _Rt.view[1], _Rt.km)
_rboot(None)
hl._ntp[0] = (_DAY, hl._stamp())
_rview()
_r_nofile = (_Rt.view[1], _Rt.km)
_rboot(_good)
hl._ntp[0] = (_DAY + 86400, hl._stamp())
hl.log["clock"] = (_DAY + 7100, hl._stamp())
_rview()
_r_fixwins = (_Rt.view[1], _Rt.km, _Rt.cm)
hl.log["clock"] = None
hl._ntp[:] = [None, None, hl.NTP_RETRY]
check("NTP-ROUTE: NTP tells the route's day before a fix: the same day kept, another emptied, "
      "no file an empty day; a fix's clock wins over it",
      _r_same == (False, _n0a, _km0, _c0) and _r_next == (False, 0, "0,0 km")
      and _r_nofile == (0, "0,0 km") and _r_fixwins == (_n0a, _km0, _c0),
      repr((_r_same, _r_next, _r_nofile, _r_fixwins)))

_e_srv = []
for _e in ({"NTP_SERVER": "ntp.lan # the router"}, {"NTP_SERVER": ""}, {}):
    hl.NTP_SERVER = "kept"
    hl._ntp_env(_e)
    _e_srv.append(hl.NTP_SERVER)
check("NTP-ENV: NTP_SERVER names the server, empty turns it off, absent keeps the default",
      _e_srv == ["ntp.lan", None, "kept"], repr(_e_srv))
hl.socket, hl.FW_BUILD, hl.NTP_SERVER, hl._wf.wifi["state"] = _n_sock, _n_build, _n_srv, _n_wifi
_rboot(None)
_flip = bytearray(_good)
_flip[40] ^= 1
_bad_n = bytearray(_good)
_bad_n[20] = 200
_badm = bytearray(_good)
_badm[0] ^= 1
_torn = [_good[:k] for k in (0, 1, 4, 23, 24, 27, 28, 40, len(_good) - 5, len(_good) - 4, len(_good) - 1)]
_junk = [bytes(_flip), bytes(_bad_n), bytes(_badm), b"\x00" * len(_good), b"\xff" * 700, _good + b"x"]
_ign = [_rboot(d, _DAY + 7100) for d in _torn + _junk]
_none_file = _rboot(None, _DAY + 7100)
check("ROUTE-FILE: saved and read back the same day whole; another day's, a torn or garbled "
      "one, or none: an empty day once a fix tells the date, nothing raised",
      _size_ok and _same_day == (_n0, _c0, _km0) and _pts_back and _wait == (True, None, "")
      and _goes_on and _short
      and _old_day == (0, 0, "0,0 km")
      and all(i == (0, 0, "0,0 km") for i in _ign) and _none_file == (0, 0, "0,0 km"),
      repr((_size_ok, _same_day, _pts_back, _wait, _wait2, _old_day, _ign, _none_file)))
_tmp_left = _rfresh() or os.path.exists(hl._rtm.ROUTE_FILE + ".tmp")
_rn0 = os.rename
_renames = []


def _rn_count(a, b):
    _renames.append((a, b))
    return _rn0(a, b)


os.rename = _rn_count
_rt_s = _DAY
_rx_ = 0
hl.log["clock"] = (_rt_s, hl._stamp())
for _m in range(60):                     # a drive of an hour: a batch a minute, 6 looks
    _rfeed(*[_rat(_rx_ + _i * 10, 0, _rt_s + _m * 60 + _i) for _i in range(60)])
    _rx_ += 600
    for _i in range(6):
        _clock[0] += hl._rtm.ROUTE_DRAW
        hl.log["clock"] = (_rt_s + _m * 60 + _i * 10, hl._stamp())
        hl._rt_tick(_clock[0])
_w_drive = len(_renames)
_via_tmp = _renames and all(a == hl._rtm.ROUTE_FILE + ".tmp" and b == hl._rtm.ROUTE_FILE for a, b in _renames)
_clock[0] += hl._rtm.ROUTE_DRAW
hl.log["clock"] = (_rt_s + 3599, hl._stamp())
hl._rt_tick(_clock[0])
_renames[:] = []
hl.log["still"]["active"] = True
_rfeed(_rat(_rx_, 0, _rt_s + 3600))
_w_stay0 = 0
for _i in range(360):                    # an hour's stay: one write at its start
    _clock[0] += hl._rtm.ROUTE_DRAW
    hl.log["clock"] = (_rt_s + 3600 + _i * 10, hl._stamp())
    hl._rt_tick(_clock[0])
    if not _i:
        _w_stay0 = len(_renames)
_w_stay = len(_renames)
_renames[:] = []
for _i in range(6 * 60 * 24):            # standing a day with nothing new: none
    _clock[0] += hl._rtm.ROUTE_DRAW
    hl.log["clock"] = (_rt_s + 3600 + _i * 10, hl._stamp())
    hl._rt_tick(_clock[0])
_w_idle = len(_renames)
hl.log["still"]["active"] = False
_open0 = builtins.open


def _ro_open(path, mode="r", *a, **k):
    if str(path).endswith(".tmp"):
        raise OSError(28)
    return _open0(path, mode, *a, **k)


_renames[:] = []
_rfeed(_rat(_rx_ + 100, 0, _rt_s + 3700))
hl.log["still"]["active"] = True
with open(hl._rtm.ROUTE_FILE, "rb") as f:
    _keep_old = f.read()
builtins.open = _ro_open
_bad_tick = 0
_s_fail = True
try:
    for _i in range(30):                 # 5 minutes of a stay on a failing flash
        _clock[0] += hl._rtm.ROUTE_DRAW
        hl.log["clock"] = (_rt_s + 3700 + _i * 10, hl._stamp())
        try:
            hl._tft_state(_clock[0])
        except Exception:
            _s_fail = False
        _bad_tick += hl._tft_t[4]
finally:
    builtins.open = _open0
os.rename = _rn0
hl.log["still"]["active"] = False
_low_ok = hl._tft is _ft
with open(hl._rtm.ROUTE_FILE, "rb") as f:
    _old_safe = f.read() == _keep_old
check("ROUTE-WRITES: at most one write per ROUTE_SAVE on a drive, one at a stay's start, none "
      "while nothing changed, by rename from a .tmp; a failing flash only retries that seldom "
      "and does not turn the display dark",
      _w_drive <= 13 and _w_stay0 == 1 and _w_stay == 1 and _w_idle == 0 and _s_fail and _low_ok
      and _bad_tick <= 2 and not _tmp_left and _via_tmp and _old_safe,
      repr((_w_drive, _w_stay0, _w_stay, _w_idle, _s_fail, _low_ok, _bad_tick, _via_tmp, _old_safe)))

# the km's text, and its room
_kt = []
for _cm in (0, 859800, 994999, 995000, 9994999, 9995000, 99949999):
    _rfresh()
    _Rt.cm = _cm
    hl._rtm._rt_project()
    _kt.append(_Rt.km)
_kw = max(_ft.width(_ft._SMALL, k) for k in _kt + ["99,9 km", "999 km"])
_show(km="999 km", level=3)
_k1 = _rect(_ft.KM_X, 31, 140, 42) - {_PAPER_C}
_k_col = _rect(_ft.KM_X + _kw, 31, 140, 42) == {_PAPER_C}
_show(km="99,9 km", level=3)
_k2 = _rect(_ft.KM_X, 31, 140, 42) - {_PAPER_C}
_k2_col = _rect(_ft.KM_X + _ft.width(_ft._SMALL, "99,9 km"), 31, 140, 42) == {_PAPER_C}
_kcomma = max(y for x in range(92, 139) for y in range(30, 47) if _px(x, y) != _PAPER_C)
_show(km="999 km", level=3)
_kbase = max(y for x in range(92, 139) for y in range(30, 47) if _px(x, y) != _PAPER_C)
_kleft = min(x for x in range(90, 139) for y in range(30, 47) if _px(x, y) != _PAPER_C)
check("ROUTE-KM: a decimal comma under 100, whole km above, rounded; at x=92 on baseline 42 "
      "in ink, and the widest texts end short of the bars",
      _kt == ["0,0 km", "8,6 km", "9,9 km", "10,0 km", "99,9 km", "100 km", "999 km"]
      and _kw < 140 - _ft.KM_X - 1 and _k_col and _k2_col and _k1 <= _pal16(_ft.INK, _ft.PAPER)
      and _kbase == 41 and 92 <= _kleft <= 93 and _k2 <= _pal16(_ft.INK, _ft.PAPER)
      and _kcomma < 47, repr((_kt, _kw, _k_col, _k2_col, _kbase, _kcomma, _kleft)))

# the route on the panel
_GRID_DOTS = [(4 + i * 8, 4 + j * 8) for j in range(7) for i in range(11)]
_show(route=None, km="", level=None)
_grid_only = all(_px(x, y) == _ft.DIM and _px(x + 1, y + 1) == _ft.DIM for x, y in _GRID_DOTS)
_paper_else = sum(1 for y in range(0, 63) for x in range(0, 92) if _px(x, y) != _PAPER_C) == 4 * len(_GRID_DOTS)
_rfresh()
_empty_v = _rview(_DAY)
_show(route=_empty_v, km=_Rt.km)
_note = [(x, y) for y in range(0, 63) for x in range(0, 92)
         if _px(x, y) not in (_PAPER_C, _ft.DIM)]
_note_ok = (_note and _empty_v[1] == 0 and min(x for x, y in _note) >= 4 and max(x for x, y in _note) <= 88
            and abs(min(x for x, y in _note) + max(x for x, y in _note) - 92) <= 3)
check("ROUTE-EMPTY: no day known yet: the grid alone, 2x2 on the 8 px pitch, nothing else in "
      "the field; a known empty day: the grid and the short note, centred; no \"--\" anywhere",
      _grid_only and _paper_else and _note_ok and "-" not in _ff.SMALL[0],
      repr((_grid_only, _paper_else, _note_ok)))


def _on_row(y, x0, x1, c):
    return all(_px(x, y) == c for x in range(x0, x1))


# one trip east, a gap, a second one: y is the middle row: 1000 m wide: 12 m a pixel
_rfresh()
_rfeed(_rat(0, 0, _DAY), _rat(400, 0, _DAY + 60))
hl._rt_trip(_DAY + 120)
_rfeed(_rat(600, 0, _DAY + 120), _rat(830, 0, _DAY + 180))
_v = _rview(_DAY + 200)
_show(route=_v, km=_Rt.km)
_y = 4 + (_v[0][1] & 127)
_ink_part = _on_row(_y, 8, 44, _INK_C) and _on_row(_y + 1, 8, 44, _INK_C)
_no_chord = _rect(46, _y, 62, _y + 2) <= {_PAPER_C, _ft.DIM}
_red_part = _on_row(_y, 66, 84, _RED_C) and _on_row(_y + 1, 66, 84, _RED_C)
_thin = _px(20, _y - 1) in (_PAPER_C, _ft.DIM) and _px(20, _y + 2) in (_PAPER_C, _ft.DIM)
_start = (_px(2, _y - 2), _px(3, _y - 2), _px(2, _y - 1), _px(7, _y + 3), _px(6, _y + 3), _px(7, _y + 2))
_end_x = 4 + _v[0][2 * (_v[1] - 1)]
_end = (_end_x, _px(_end_x - 2, _y - 2), _px(_end_x - 1, _y - 2), _px(_end_x - 2, _y - 1), _px(_end_x + 3, _y + 3),
        _px(_end_x + 2, _y + 3), _px(_end_x + 3, _y + 2))
_field_ok = _rect(0, 0, 2, 2) == {_PAPER_C}
check("ROUTE-DRAW: north up, 2x2 dots: the earlier trip ink, the latest red, no line between "
      "them; 6x6 round dots: ink at the day's start, red at the current position",
      _ink_part and _no_chord and _red_part and _thin
      and _start == (_PAPER_C, _INK_C, _INK_C, _PAPER_C, _INK_C, _INK_C)
      and _end == (87, _PAPER_C, _RED_C, _RED_C, _PAPER_C, _RED_C, _RED_C)
      and _field_ok and _v[2] == 2, repr((_ink_part, _no_chord, _red_part, _thin, _start, _end, _v[:1] and list(_v[0][:8]), _v[1:3])))
# north is up, in a band's split too: a line across all the bands
_rfresh()
_rfeed(_rat(0, 0, _DAY), _rat(0, 800, _DAY + 60))
_v = _rview(_DAY + 70)
_show(route=_v, km=_Rt.km)
_x = 4 + _v[0][0]
_col = [y for y in range(0, 63) if _px(_x + 3, y) == _RED_C or _px(_x, y) == _RED_C]
_ys = (_v[0][1] & 127, _v[0][3] & 127)
_full = all(_px(_x, y) == _RED_C for y in range(10, hl._rtm.ROUTE_H))
_start_low = _px(_x, 4 + _ys[0] + 3) == _INK_C and _px(_x, 4 + _ys[1]) == _RED_C
check("ROUTE-NORTH: a walk due north runs from the ink dot at the bottom to the red one at "
      "the top, unbroken across the bands",
      _ys == (hl._rtm.ROUTE_H, 0) and _full and _start_low, repr((_ys, _full, _start_low)))
_rfresh()
_rfeed(_rat(0, 0, _DAY), _rat(100, 0, _DAY + 60))
_v = _rview(_DAY + 70)
_wid = _v[0][2] - _v[0][0]
_rfresh()
_rfeed(_rat(0, 0, _DAY), _rat(100, 0, _DAY + 30), _rat(100, 100, _DAY + 60), _rat(0, 100, _DAY + 90))
_v2 = _rview(_DAY + 100)
_h2 = (_v2[0][3] & 127) - (_v2[0][5] & 127)
check("ROUTE-SPAN: 500 m across at the least: 100 m is 16 or 17 pixels, not the whole field, "
      "and a one-point day stays in the middle",
      16 <= _wid <= 17 and abs(_v[0][0] + _v[0][2] - hl._rtm.ROUTE_W) <= 1 and 16 <= abs(_h2) <= 17,
      repr((_wid, list(_v[0][:4]), _h2)))

# no fix: the route stays, what the rules say about a fix still holds
_rfresh()
for _tr in _trips:
    _rfeed(*_tr)
_v = _rview(_DAY + 7000)
_show(route=_v, km=_Rt.km, level=None)
_before_px = [_px(x, y) for y in range(0, 63) for x in range(0, 92)]
_show(route=_v, km=_Rt.km, fix=False, used=0, clock="--:--", quality=0, level=None)
_after_px = [_px(x, y) for y in range(0, 63) for x in range(0, 92)]
_nofix = _before_px == _after_px and _sat_ok(0, _RED_C) and _px(0, 64) == _RED_C and _px(30, 66) == _RED_C
_inks = sum(1 for p in _after_px if p == _INK_C), sum(1 for p in _after_px if p == _RED_C)
check("ROUTE-NOFIX: the route and the km stay as they were, the count goes red and the tile "
      "says nincs; both trips on screen, in their colours", _nofix and _inks[0] > 50 and _inks[1] > 50,
      repr((_nofix, _inks)))

# the current position: the line just recorded, before flush; not during a stay
_rfresh()
hl.log_reset()
_rfeed(_rat(0, 0, _DAY), _rat(400, 0, _DAY + 60))
_rv0 = _rview(_DAY + 70)
_ver0 = _rv0[3]
_rv1 = _rview(_DAY + 71)                 # nothing changed: the very same view
_same_view = _rv1 is _rv0
hl.log["prev"] = (10.0, 20.0 + 800 / M_E6 / 1e6 / math.cos(math.radians(10.0)))
hl.st.update(valid=True, date="2026-06-15", time="10:01:30", lat=10.0, lon=20.1, pos_at=_clock[0] + hl._rtm.ROUTE_DRAW,
             rx=_clock[0] + hl._rtm.ROUTE_DRAW)
_rv2 = _rview(_DAY + 72)
_tail_on = _rv2[1] == _rv0[1] + 1 and _rv2[3] > _ver0 and _Rt.cm < 45000
_tail_x = _rv2[0][2 * (_rv2[1] - 1)]
_c_tail = _rv2[1]
_tick_before = _Rt.drawn
_clock[0] += hl._rtm.ROUTE_DRAW - 1
hl.log["prev"] = (10.0, 20.0)
hl._rt_tick(_clock[0])
_gated = _Rt.view is _rv2 and _Rt.drawn == _tick_before
hl.st["pos_at"] = _clock[0] + hl._rtm.ROUTE_DRAW
hl.log["still"]["active"] = True
_rv3 = _rview(_DAY + 73)
_in_stay = _rv3[1] == _rv0[1]
hl.log["still"]["active"] = False
hl.log_reset()
hl.st.update(valid=False, pos_at=None)
check("ROUTE-TICK: an unchanged route keeps its very view (no redraw); the position just "
      "recorded leads the route without adding km; looked at only every ROUTE_DRAW; a stay's "
      "drift does not move it",
      _same_view and _tail_on and _tail_x == hl._rtm.ROUTE_W and _gated and _in_stay,
      repr((_same_view, _tail_on, _tail_x, _gated, _in_stay, _c_tail)))

hl._Rt.pts = None                        # (as on a board without the display)
hl._rtm.ROUTE_FILE = "/route.bin"
_show()
_ft.set_state(None, "", True, 22, "11:42", 3, 3, "kész", False)
_ft.frame()
_c6 = gl._Rt.pts is None and gl._rt_feed(["x"], 1) is None

# the fonts: only the rows from the first to the last with ink in any glyph, BASE counted from the first kept: put
# back, they are the bytes the tool wrote before the crop, and a string stays on
# its rows. A new font or new characters on purpose: new values here
_font_was = {  # uncropped: HEIGHT, BASE, sha256 of DATA (first 32)
    "CLOCK": (20, 15, "b5fed7c4675f1ab25a14a5ca62adc5a7"),
    "SATS": (15, 11, "0edb1e7fe3a52847b2ace6589dd4edb0"),
    "UP": (19, 14, "d343575aba74d600ad6f87e6ae21d612"),
    "WORD": (16, 12, "2c16dd844e8e8f8c15042cbd7159b776"),
    "SMALL": (13, 10, "39917aa852d8543e8ffbad6189b77108"),
}
_font_rows = (  # the rows a string's ink takes, against its baseline
    ("CLOCK", "11:42", (-11, -1)), ("CLOCK", "--:--", (-8, -1)), ("SATS", "22", (-8, -1)),
    ("UP", "kész", (-10, -1)), ("UP", "12k", (-10, -1)), ("WORD", "erős", (-9, -1)),
    ("WORD", "gyenge", (-6, 1)), ("WORD", "közepes", (-8, 1)), ("WORD", "nincs", (-8, -1)),
    ("SMALL", "<1 óra", (-7, -1)), ("SMALL", "7 nap", (-7, 1)), ("SMALL", "8,6 km", (-7, 2)),
    ("SMALL", "100%", (-7, -1)),
)


def _font_glyphs(f):
    """[(the glyph's rows, each (w + 1) // 2 bytes)]: None when OFFS or the
    size of DATA do not fit HEIGHT."""
    chars, widths, offs, data, h = f[:5]
    if len(widths) != len(chars) or len(offs) != 2 * len(chars):
        return None
    out, o = [], 0
    for i, w in enumerate(widths):
        n = (w + 1) // 2
        if offs[i * 2] | offs[i * 2 + 1] << 8 != o:
            return None
        out.append([data[o + r * n:o + (r + 1) * n] for r in range(h)])
        o += n * h
    return out if o == len(data) else None


def _font_pad(f, h0, b0):
    """f with the blank rows back as it had h0 rows, its baseline at b0."""
    top = b0 - f[5]
    pad, offs = bytearray(), bytearray()
    for i, g in enumerate(_font_glyphs(f) or ()):
        n = (f[1][i] + 1) // 2
        offs += len(pad).to_bytes(2, "little")
        pad += bytes(n * max(0, top)) + b"".join(g) + bytes(n * max(0, h0 - top - f[4]))
    return (f[0], f[1], bytes(offs), bytes(pad), h0, b0)


_fnames = ("CLOCK", "SATS", "UP", "WORD", "SMALL")
_ffonts = {n: getattr(_ff, n) for n in _fnames}
_fg = {n: _font_glyphs(f) for n, f in _ffonts.items()}
_ftight = {n: bool(_fg[n]) and all(any(any(g[r]) for g in _fg[n]) for r in (0, _ffonts[n][4] - 1))
           for n in _fnames}
check("TFT-FONT-CROP: no font keeps a row without ink above or below; OFFS and the size "
      "of DATA fit HEIGHT", all(_fg.values()) and all(_ftight.values()), repr(_ftight))
_fsha = {n: hashlib.sha256(_font_pad(_ffonts[n], *_font_was[n][:2])[3]).hexdigest()[:32] for n in _fnames}
check("TFT-FONT-BASE: BASE and HEIGHT say where the crop was: the blank rows back on that "
      "side give the uncropped bytes",
      all(_fsha[n] == _font_was[n][2] and 0 <= _font_was[n][1] - _ffonts[n][5]
          and _font_was[n][1] - _ffonts[n][5] + _ffonts[n][4] <= _font_was[n][0] for n in _fnames),
      repr((_fsha, [_ffonts[n][4:] for n in _fnames])))
_fpair = dict(zip(_fnames, (_ft._CLOCK, _ft._SATS, _ft._UP, _ft._WORD, _ft._SMALL)))
_frows = []
_band0, _ft.BAND_H = _ft.BAND_H, 64      # (one tall band: the string is on it)
for _n, _s, _want in _font_rows:
    # (the band as gps_tft has it: a string blitted at a row, read back)
    _fb = _FakeFramebuf.FrameBuffer(bytearray(160 * 64 * 2), 160, 64, _FakeFramebuf.RGB565)
    _fb.fill(_PAPER_C)
    _ft._text(_fb, _fpair[_n], _s, 2, 40, _ft.INK)
    _ink = [y - 40 for y in range(64) if any(_fb.pixel(x, y) != _PAPER_C for x in range(160))]
    _frows.append((_n, _s, (_ink[0], _ink[-1]) if _ink else None))
_ft.BAND_H = _band0
check("TFT-FONT-ROWS: a string stays on its rows against the baseline",
      _frows == list(_font_rows), repr(_frows))
_fv = (bytearray(b"\x00\x80\x50\x19"), 2, 0, 1)
_fstates = ((_fv, "8,6 km", True, 22, "11:42", None, 3, "1284", True),
            (None, "", False, 0, "--:--", 0, 0, "kész", False),
            (_fv, "99,9 km", True, 9, "09:05", 2, 2, " ", False, (70, "44 óra")),
            (_fv, "999 km", True, 40, "23:58", 3, 1, "12k", True, (96, "<1 óra")),
            ((_fv[0], 0, 0, 2), "0,0 km", True, 1, "06:37", 1, 1, "kész", False, (100, "tele")))


def _font_panels():
    out = []
    for st in _fstates:
        _ft._D.top = _ft._D.low = None
        _ft.set_state(*st)
        _ft.frame()
        out.append(dict(_TftSpi.panel))
    return out


_fp1 = _font_panels()
_fsaved = _ft._CLOCK, _ft._SATS, _ft._UP, _ft._WORD, _ft._SMALL
_ft._CLOCK, _ft._SATS, _ft._UP, _ft._WORD, _ft._SMALL = [
    (_font_pad(_ffonts[n], *_font_was[n][:2]), memoryview(_font_pad(_ffonts[n], *_font_was[n][:2])[3]))
    for n in _fnames]
_fp2 = _font_panels()
_ft._CLOCK, _ft._SATS, _ft._UP, _ft._WORD, _ft._SMALL = _fsaved
check("TFT-FONT-PANEL: the panel pixel for pixel as with the blank rows back: the route's "
      "note, km, satellites, clock, WiFi, quality words, upload and the gauge's texts",
      _fp1 == _fp2 and len(_fp1[0]) == 160 * 80,
      repr([sum(1 for k in a if a[k] != b.get(k)) for a, b in zip(_fp1, _fp2)]))
_show()
# the tool's crop, on a font small enough to read (importing it writes nothing)
_mf_path = os.path.join(ROOT, "tools", "make_tft_font.py")
with open(_mf_path, encoding="utf-8") as f:
    _mf_src = f.read()
_mf = {}
if "def crop(" in _mf_src and '__name__ == "__main__"' in _mf_src:
    exec(compile(_mf_src, _mf_path, "exec"),
         {"__name__": "make_tft_font", "__file__": _mf_path}, _mf)
_crop = _mf.get("crop")
_row0 = b"\x00"
_tiny = (_row0 + b"\x10" + b"\x20" + _row0                 # width 2: a byte a row
         + _row0 * 2 + b"\x00\x30" + b"\x40\x00" + _row0 * 2)  # width 3: two
try:
    _crop_err = _crop and _crop(b"\x02", b"\x00" * 3, 2, 1)
except ValueError:
    _crop_err = "refused"
check("TFT-FONT-TOOL: crop keeps the rows from the first to the last with ink in any "
      "glyph, a blank row between them, BASE from the first kept; all blank: one row; "
      "data of the wrong size refused; importing the tool runs nothing",
      _crop is not None
      and _crop(b"\x02\x03", _tiny + b"", 4, 3) == (b"\x00\x00\x02\x00", b"\x10\x20\x00\x30\x40\x00", 2, 2)
      and _crop(b"\x02", b"\x00\x10\x00\x20", 4, 2) == (b"\x00\x00", b"\x10\x00\x20", 3, 1)
      and _crop(b"\x02", b"\x00" * 3, 3, 2) == (b"\x00\x00", b"\x00", 1, 2)
      and _crop_err == "refused" and "main" in _mf, repr(_mf.keys()))
# what the tool writes is what is committed (needs Pillow 11.0.0, which wrote
# it: another one's FreeType anti-aliases a few pixels differently; the font
# is in tools/fonts; CI installs that Pillow)
try:
    import PIL as _mf_pil
    _mf_pv = _mf_pil.__version__
except ImportError:
    _mf_pv = None
_mf_font = bool(_mf) and os.path.exists(_mf["D"] % "Bold")
if _mf_pv != "11.0.0" or not _mf_font:
    skip_check("TFT-FONT-REGEN", "Pillow %s (not 11.0.0) or no font: %s"
               % (_mf_pv, _mf_font))
else:
    _mf_td = tempfile.mkdtemp(prefix="font-")
    _mf_r = subprocess.run([sys.executable, _mf_path, os.path.join(_mf_td, "gps_tft_font.py")],
                           cwd=_mf_td, capture_output=True, text=True)
    with open(os.path.join(ROOT, "gps_tft_font.py"), "rb") as f:
        _mf_a = f.read()
    with open(os.path.join(_mf_td, "gps_tft_font.py"), "rb") as f:
        _mf_b = f.read()
    shutil.rmtree(_mf_td, True)
    check("TFT-FONT-REGEN: tools/make_tft_font.py writes the committed gps_tft_font.py",
          _mf_r.returncode == 0 and _mf_a == _mf_b, _mf_r.stderr[-200:])

# a panel gone wrong: dark, and each action counted when it runs
hl._tft = _ft
hl._tft_t[:] = [None, None, 0, 0, 0]
_TftSpi.fail = True
_dl, _dw = [], hl._diag_write
hl._diag_write = _dl.append
_ft._D.top = None
_pin_levels[:] = []
for _i in range(hl.TFT_MAX_ERR):
    _clock[0] += hl.TFT_FRAME
    hl.tft_tick(_clock[0])               # the frame fails
    if _i < hl.TFT_MAX_ERR - 1:
        hl.tft_tick(_clock[0] + 1)       # nothing due: must not clear the count
hl._diag_write = _dw
_TftSpi.fail = False
_dark = _pin_levels and [p[:2] for p in _pin_levels if p[0] == 21][-1:] == [(21, 0)]
check("TFT-FAIL: TFT_MAX_ERR failed frames in a row, with idle ticks between, turn the "
      "display dark for the boot (nothing frozen stays lit), said once, nothing leaves tft_tick",
      hl._tft is None and len(_dl) == 1 and _dl[0].startswith("bug tft ") and _dark,
      repr((hl._tft, _dl, _dark)))
_st0 = hl._tft_state
hl._tft = _ft
hl._tft_t[:] = [None, None, 0, 0, 0]
hl._tft_state = lambda now: (_ for _ in ()).throw(ValueError("state"))
hl._diag_write = lambda l: None
_pin_levels[:] = []
for _i in range(hl.TFT_MAX_ERR):
    _clock[0] += hl.TFT_STATE
    hl.tft_tick(_clock[0])               # a good frame between must not clear it
hl._tft_state, hl._diag_write = _st0, _dw
check("TFT-FAIL-STATE: values failing keep counting though frames succeed: no old state "
      "redrawn for ever", hl._tft is None
      and [p[:2] for p in _pin_levels if p[0] == 21][-1:] == [(21, 0)], repr(hl._tft))
_ft_seen = []
gl._tft = None
gl._rt_start, _rs0 = (lambda: _ft_seen.append("route")), gl._rt_start
sys.modules["gps_tft"] = types.SimpleNamespace(start=lambda *a: _ft_seen.append("start(%d, %d)" % a))
gl._tft_start()
gl._tft_start()                           # (started: not again)
sys.modules["gps_tft"] = _ft
gl._tft, gl._rt_start = None, _rs0
with open(os.path.join(ROOT, "gps_logger.py")) as f:
    _lsrc = f.read()
_runs = _lsrc[_lsrc.index("def run():"):]
_loops = _lsrc[_lsrc.index("def _loop("):]
check("TFT-WIRING: run() starts it, once, at TFT_LIGHT and the backlight pin (HELTEC_TFT_BL), "
      "after .env is read (TFT_LIGHT / TFT_IDLE: no glow at a level of 0) and before the first GPS "
      "setup; the loop ticks it",
      _ft_seen == ["start(%d, %d)" % (gl.TFT_LIGHT, gl.HELTEC_TFT_BL), "route"]
      and _runs.index("_boot_env(said)") < _runs.index("_tft_env(env)")
      < _runs.index("_tft_start()") < _runs.index("gps_setup()")
      and "tft_tick(now)" in _loops, repr(_ft_seen))

# --- the backlight: PWM, dark in a stay, full after the USER button (2026-11-08)
_Pwm.live.clear()
_pin_levels[:] = []
_ft._D.pwm = None
_ft.light(30)
_pw = _Pwm.live.get(21)
_l30 = _pw is not None and (_pw.freq, _pw.duty) == (2000, 30 * 65535 // 100)
_ft.light(100)
_l100 = _pw.duty == 65535
_ft.light(0)
_l0 = _pw.duty == 0
_ft.off()
_loff = _pw.duty == 0 and [p[:2] for p in _pin_levels if p[0] == 21][-1:] == [(21, 0)]
_Pwm.fail, _ft._D.pwm = True, None
_pin_levels[:] = []
_ft.light(30)
_ft.light(0)
_lpin = [p[:2] for p in _pin_levels if p[0] == 21]
_Pwm.fail, _ft._D.pwm = False, None
check("TFT-LIGHT: the backlight is a PWM at 2 kHz, pct per cent of the duty (30, 100, 0), off() "
      "is duty 0; without PWM it is on for any pct and off for 0, as before",
      _l30 and _l100 and _l0 and _loff and _lpin == [(21, True), (21, False)],
      repr((_l30, _l100, _l0, _loff, _lpin)))
_ft._D.btn = None
_pin_levels[:] = []
_b0 = _ft.pressed()                       # (the stub pin reads 1: up)
_bn = getattr(_ft._D.btn, "n", None)
_ft._D.btn = types.SimpleNamespace(value=lambda: 0)
_b1 = _ft.pressed()
_ft._D.btn = None
Pin.fail = (0,)
_b2 = _ft.pressed()
_bf = _ft._D.btn
Pin.fail = ()
_ft._D.btn = None
check("TFT-BUTTON: the USER button is GPIO0, pulled up, low is pressed; a pin that cannot be had "
      "reads as never pressed (once tried)",
      _b0 is False and _bn == 0 and _b1 is True and _b2 is False and _bf is False,
      repr((_b0, _bn, _b1, _b2, _bf)))


class _LightTft(object):
    """The display as the light logic sees it: the levels it was given."""
    def __init__(self):
        self.lv = []
    def light(self, p):
        self.lv.append(p)
    def pressed(self):
        return False


_dl, _dw = [], hl._diag_write
hl._diag_write = _dl.append
_t0 = hl._tft
hl._tft = _lt = _LightTft()
_g0 = (hl.TFT_LIGHT, hl.TFT_IDLE, hl.TFT_WAKE)
hl.TFT_LIGHT, hl.TFT_IDLE, hl.TFT_WAKE = 30, 300000, 60000
hl._tft_l[:] = [None, None, None]
_sl = hl.log["still"]
_sl["active"] = False
_T = 1000000
_seq = []
def _lv(dt):
    hl._tft_light(_T + dt)
    _seq.append(_lt.lv[-1])
_lv(0)                                    # day: the dim level
_sl["active"] = True
_lv(1000)                                 # a stay begins
_lv(1000 + 299000)                        # not yet 300 s old
_lv(1000 + 300000)                        # 300 s: dark
hl._tft_l[2] = _T + 400000                # the USER button
_lv(400000 + 59000)                       # full light
_lv(400000 + 60000)                       # 60 s: dark again (still in the stay)
_sl["active"] = False
_lv(500000)                               # moving: dim again
_stay = list(_seq)
_dln = list(_dl)
hl.TFT_IDLE = 0                           # never dark
_sl["active"] = True
_lv(600000)
_lv(600000 + 86400000 // 2)
_never = list(_seq[-2:])
hl.TFT_IDLE = 300000
hl.TFT_LIGHT = 0                          # the display dark by choice, the button still lights it
_sl["active"] = False
hl._tft_l[:] = [None, None, None]
_lt.lv[:] = []
hl._tft_light(_T)
hl._tft_l[2] = _T + 1000
hl._tft_light(_T + 2000)
hl._tft_light(_T + 1000 + 60000)
_zero = list(_lt.lv)
hl.TFT_LIGHT, hl.TFT_IDLE, hl.TFT_WAKE = _g0
hl._tft = _t0
_sl["active"] = False
check("TFT-LIGHT-LOGIC: dim by day (TFT_LIGHT), dark TFT_IDLE into a stay, full for TFT_WAKE after "
      "the USER button (even in the dark), dim again when it moves; every change is in the diag, "
      "the first setting is not; TFT_IDLE 0 never goes dark; TFT_LIGHT 0 is dark, the button lights it",
      _stay == [30, 30, 30, 0, 100, 0, 30]
      and _dln == ["tft light 0", "tft light 100", "tft light 0", "tft light 30"]
      and _never == [30, 30] and _zero == [0, 100, 0],
      repr((_stay, _dln, _never, _zero)))
_pressed0 = _ft.pressed
_pr = [True]
_ft.pressed = lambda: _pr[0]
hl._tft, hl._tft_l[:] = _ft, [None, None, None]
hl._diag_write = _dl.append
_ft._D.pwm = None
_pin_levels[:] = []
hl._tft_t[:] = [_T, None, 0, 0, 0]        # the state was made just now: not due for 1 s
hl._tft_l[0] = 30
_cl = _T + 100
hl.tft_tick(_cl)
_tap1 = (hl._tft_l[2], hl._tft_t[0], [p[:2] for p in _pin_levels if p[0] == 21][-1:])
_pr[0] = False
_ft.pressed = _pressed0
hl._tft_l[:] = [None, None, None]
hl._tft, hl._diag_write = _t0, _dw
_ft._D.pwm = None
check("TFT-LIGHT-TAP: a press is seen on the tick it happens in (a tap is short) and lights the "
      "display at once, not up to TFT_STATE later",
      _tap1[0] == _cl and _tap1[2] == [(21, 65535)] and _tap1[1] == _cl, repr(_tap1))
_g1 = (hl.TFT_LIGHT, hl.TFT_IDLE)
hl._tft_env({"TFT_LIGHT": "55", "TFT_IDLE": "120"})
_e1 = (hl.TFT_LIGHT, hl.TFT_IDLE)
hl._tft_env({"TFT_LIGHT": "101", "TFT_IDLE": "x"})       # bad: kept
hl._tft_env({"TFT_LIGHT": "-1", "TFT_IDLE": "86401"})
_e2 = (hl.TFT_LIGHT, hl.TFT_IDLE)
hl._tft_env({"TFT_LIGHT": "0", "TFT_IDLE": "0"})
_e3 = (hl.TFT_LIGHT, hl.TFT_IDLE)
hl._tft_env({})
_e4 = (hl.TFT_LIGHT, hl.TFT_IDLE)
hl.TFT_LIGHT, hl.TFT_IDLE = _g1
check("TFT-LIGHT-ENV: TFT_LIGHT 0-100 and TFT_IDLE 0-86400 s read from .env; out of range or not a "
      "number keeps what was; 0 is allowed for both",
      _e1 == (55, 120000) and _e2 == (55, 120000) and _e3 == (0, 0) and _e4 == (0, 0),
      repr((_e1, _e2, _e3, _e4)))

# --- review 2026-11-08b: GPS/TFT (RG-n) --------------------------------------
_rg_td = tempfile.mkdtemp(prefix="rg-")
_rg_saved = (hl.LOG_DIR, hl.DIAG_FILE, hl.DIAG_OLD, hl._diag_write)
hl.LOG_DIR = os.path.join(_rg_td, "trk")
hl.DIAG_FILE, hl.DIAG_OLD = os.path.join(_rg_td, "diag"), os.path.join(_rg_td, "diag.1")
os.makedirs(hl.LOG_DIR)
_rg_k = [0]


def _rg_reset():
    hl._rcv.reset()
    hl.log_reset()
    hl._wf.wifi_reset()
    hl.up_reset()
    hl._wf.wifi.update(state="offline", home=False)
    hl._rcv.uart = _UcUart()
    _uart_rx[:] = b""
    hl.st["settled"] = True
    _clock[0] = (_clock[0] // 1000 + 1) * 1000
    _rg_k[0] = 0
    try:
        os.remove(hl.DIAG_FILE)
    except OSError:
        pass


def _rg_sec(t, date="041126", tg=None):
    """One second of a moving fix (about 4 m a second) through the parser and
    log_tick; tg: the time the GGA says (a corrupt one), its position 18 m off."""
    _rg_k[0] += 1
    r = "4711.%04d" % (_rg_k[0] * 20)
    g = "4711.%04d" % (_rg_k[0] * 20 + (100 if tg else 0))
    _uc_feed(hl, _nmea("GNRMC,%s,A,%s,N,01825.6160,E,5.0,,%s,,,A,V" % (t, r, date)),
             _nmea("GNGGA,%s,%s,N,01825.6160,E,1,14,0.80,120.5,M,40.0,M,," % (tg or t, g)))
    hl.log_tick()
    _clock[0] += 1000


def _rg_times():
    return [l[-17:-1] for l in hl.log["batch"]]


def _rg_diag():
    try:
        with open(hl.DIAG_FILE) as f:
            return f.read()
    except OSError:
        return ""


# RG-1: a corrupt digit past the checksum that is a real time, 50 min ahead (the
# minutes of a GGA): its fix was recorded and became last_t, and nothing was
# written until the real time caught up (TIME_BACK was an hour)
_rg_reset()
for _i in range(50):
    _rg_sec("1200%02d.00" % _i, tg="125003.00" if _i == 3 else None)
_rg_tt = _rg_times()
_rg_dg = _rg_diag()
check("RG-1: a fix 50 min ahead (a corrupt digit past the checksum) lets go after "
      "TIME_BACK_N fixes: the track goes on, the false line is gone, a diag line says so",
      hl.TIME_BACK <= 60 and hl.log["last_t"] == "2026-11-04T12:00:48Z"
      and "20261104T125003Z" not in _rg_tt and "20261104T120048Z" in _rg_tt
      and len(_rg_tt) >= 50 - hl.TIME_BACK_N - 3 and "time back" in _rg_dg,
      repr((hl.log["last_t"], len(_rg_tt), _rg_dg[-120:])))
# ... and a fix some seconds behind (jitter, a step of the clock) never counts
_rg_reset()
hl.st.update(date="2026-11-04", time="12:00:00")
hl.log["last_t"] = "2026-11-04T12:00:50Z"
for _i in range(30):
    hl._time_back("2026-11-04T12:00:00Z", hl.log["last_t"])
_rg_b0 = (hl.log["last_t"], hl.log["back"])
hl.log["last_t"] = "2026-11-04T12:01:01Z"
for _i in range(hl.TIME_BACK_N - 1):
    hl._time_back("2026-11-04T12:00:00Z", hl.log["last_t"])
_rg_b1 = hl.log["last_t"]
hl._time_back("2026-11-04T12:00:00Z", hl.log["last_t"])
check("RG-1: 50 s behind never lets go (the clock may step), 61 s behind does after "
      "TIME_BACK_N fixes in a row, not before",
      _rg_b0 == ("2026-11-04T12:00:50Z", 0) and _rg_b1 == "2026-11-04T12:01:01Z"
      and hl.log["last_t"] is None, repr((_rg_b0, _rg_b1, hl.log["last_t"])))

# RG-2: no real time (month 13, day 32, hour 25, minute 61) is no time
_rg_dts = [hl._dt_s(d, t) for d, t in (
    ("2026-13-32", "12:00:00"), ("2026-11-04", "25:00:00"), ("2026-11-04", "12:61:00"),
    ("2026-11-04", "12:00:61"), ("2026-02-29", "00:00:00"), ("2027-02-29", "00:00:00"),
    ("2026-04-31", "00:00:00"), ("2019-12-31", "23:59:59"), ("2100-01-01", "00:00:00"),
    ("2026-11-0x", "12:00:00"), ("", "12:00:00"))]
_rg_ok = (hl._dt_s("2028-02-29", "23:59:59"), hl._dt_s("2026-11-04", "12:00:05"),
          hl._dt_s("2026-11-04T12:00:05Z", "2026-11-04T12:00:05Z", 11))
check("RG-2: _dt_s is None for a date or a time that does not exist (and outside 2020-2099), "
      "as _kb_time says; real ones are as before",
      _rg_dts == [None] * 11 and _rg_ok == (
          calendar.timegm((2028, 2, 29, 23, 59, 59)) - calendar.timegm((2020, 1, 1, 0, 0, 0)),
          calendar.timegm((2026, 11, 4, 12, 0, 5)) - calendar.timegm((2020, 1, 1, 0, 0, 0)),
          calendar.timegm((2026, 11, 4, 12, 0, 5)) - calendar.timegm((2020, 1, 1, 0, 0, 0))),
      repr((_rg_dts, _rg_ok)))
_rg_reset()
for _i in range(20):
    if _i == 2:
        _rg_sec("120002.00", date="321326")          # day 32, digits only
    elif _i == 8:
        _rg_sec("256100.00")                         # hour 25, minute 61
    else:
        _rg_sec("1200%02d.00" % _i)
_rg_tt = _rg_times()
check("RG-2: a second whose time does not exist is skipped alone: no line, no clock, "
      "no 10 s gap (the sentences are not errors: the checksum held); one whose "
      "date does not exist is dateless (RCV-DATE-RANGE): the day's date it had",
      len(_rg_tt) == 18 and hl.log["last_t"] == "2026-11-04T12:00:18Z"
      and "20261104T120002Z" in _rg_tt
      and hl.st["err"] == 0 and hl.log["clock"][0] == hl._dt_s("2026-11-04", "12:00:18")
      and not any(x[4:6] == "13" or x[9:11] == "25" for x in _rg_tt),
      repr((len(_rg_tt), hl.log["last_t"], hl.st["err"], hl.log["clock"])))

# RG-3: the display goes dark though the PWM cannot be set; start() twice
class _RgBadPwm(object):
    def duty_u16(self, d=None):
        raise ValueError("pwm")


_ft._D.bl, _ft._D.pwm = 21, _RgBadPwm()
_pin_levels[:] = []
_rg_oe = None
try:
    _ft.off()
except Exception as e:
    _rg_oe = e
_rg_off = ([p[:2] for p in _pin_levels if p[0] == 21][-1:], _ft._D.pwm, _rg_oe)
_Pwm.live.clear()
try:
    _ft.start(30, 21)
    _rg_p1 = _Pwm.live.get(21)
    _ft.start(30, 21)                     # again: a PWM made anew, at the level
    _rg_p2 = _Pwm.live.get(21)
except Exception:
    _rg_p1 = _rg_p2 = None
_rg_st = (_rg_p1 is not None and _rg_p2 is not _rg_p1 and _rg_p2.duty == 30 * 65535 // 100
          and _ft._D.pwm is _rg_p2)
_ft._D.pwm = None
check("RG-3: off() ends with the pin low when the PWM raises (taken back as an output, "
      "the PWM forgotten); start() again makes the PWM anew at the level it is given",
      _rg_off == ([(21, 0)], None, None) and _rg_st, repr((_rg_off, _rg_st)))
_rg_t0, _rg_p0, _rg_d0 = hl._tft, _ft.pressed, hl._diag_write
hl._tft = _ft
hl._tft_t[:] = [None, None, 0, 0, 0]
hl._tft_l[:] = [None, None, None]
hl._diag_write = lambda l: None


def _rg_boom():
    raise ValueError("pin")


_ft.pressed = _rg_boom
_rg_e = None
try:
    hl.tft_tick(_clock[0])
    hl.tft_tick(_clock[0] + 1)
except Exception as e:
    _rg_e = e
_rg_ok3 = (_rg_e, hl._tft is _ft, hl._tft_t[2:])
_ft.pressed = _rg_p0
hl._tft, hl._diag_write = _rg_t0, _rg_d0
hl._tft_t[:] = [None, None, 0, 0, 0]
check("RG-3: a button that raises leaves tft_tick quietly, the display and its counts are "
      "as they were (nothing leaves tft_tick)",
      _rg_ok3 == (None, True, [0, 0, 0]), repr(_rg_ok3))

# RG-4: the next NTP era only for a young build
class _RgNtpSock(object):
    reply, ev = 0, []
    SOCK_DGRAM = 2

    def __init__(self, *a):
        self.q = None

    @staticmethod
    def getaddrinfo(*a):
        _RgNtpSock.ev.append("dns")
        return [(2, 2, 0, "", ("192.0.2.1", 123))]

    def settimeout(self, x):
        pass

    def sendto(self, q, a):
        self.q = bytes(q)

    def recv(self, n):
        r = bytearray(48)
        r[0], r[1] = 0x24, 2
        r[24:32] = self.q[40:48]
        r[40:44] = _RgNtpSock.reply.to_bytes(4, "big")
        return bytes(r)

    def close(self):
        pass
