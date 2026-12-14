# The idle sleep (gps_battery: _sl_*): an hour of a stay, or the USER button
# held SLEEP_HOLD ms, deep sleep until the button (ext0) or the reset button;
# a timer wake every SLEEP_GHOST s writes an anchor point and sleeps again,
# the button's wake fills the rest of the gap

class _SlEsp32(object):
    """esp32.wake_on_ext0 as MicroPython 1.29's: (pin, level)."""
    WAKEUP_ALL_LOW = False
    WAKEUP_ANY_HIGH = True

    def __init__(self):
        self.ext0 = []

    def wake_on_ext0(self, pin, level):
        self.ext0.append((pin.n, level))


class _SlSpi(object):
    made = []

    def __init__(self, **k):
        self.k, self.out = k, []
        _SlSpi.made.append(self)

    def write(self, b):
        self.out.append(bytes(b))


def _sl_setup(active=True, anchor=(47.5, 19.05), clock_s=220000000):
    """A fresh run in a stay at anchor, the GPS clock clock_s (s since
    2020) now, the boot proven, the esp32 module there."""
    gl.log_reset()
    gl._wf.wifi_reset()
    gl.ota.update(pend=None, state="off")
    sl = gl.log["still"]
    sl["active"] = active
    sl["anchor"] = anchor
    gl.log["clock"] = None if clock_s is None else (clock_s, gl._stamp())
    gl._ntp[0] = None
    gl._boot_ok_done = True
    gl._bat._sl_boot(False)
    gl._bat._sl_rec[0] = None
    _sl_rm()
    RTC.mem = b"0"
    del _pin_holds[:]


def _sl_rm():
    for p_ in (gl.SLEEP_FILE, gl.SLEEP_PLACE):
        try:
            os.remove(p_)
        except OSError:
            pass


def _sl_read():
    try:
        with open(gl.SLEEP_FILE) as f:
            return f.read()
    except OSError:
        return None


def _sl_ticks(ms, step=20):
    """sleep_tick every step ms for ms; -> "slept" once deepsleep ran."""
    end = _clock[0] + ms
    while _clock[0] < end:
        _clock[0] += step
        try:
            gl._bat.sleep_tick(_clock[0])
        except SystemExit as e:
            if str(e) == "machine.deepsleep":
                return "slept"
            raise
    return None


machine_mod = sys.modules["machine"]
_sl_saved = dict(esp32=gl.esp32, diag=gl._diag_write, after=gl.SLEEP_AFTER,
                 pressed=gl._bat._sl_pressed, usb=gl._bat._usb_host,
                 log_dir=gl.LOG_DIR, softspi=getattr(machine_mod, "SoftSPI", None),
                 boot_ok=gl._boot_ok_done, cause=_reset_cause[0], rtc=RTC.mem,
                 rtc_dt=RTC.dt, rtc_set=gl._rtc_set[0], rtc_ntp=gl._rtc_ntp[0])
_sl_lines = []
_sl_dir = tempfile.mkdtemp(prefix="sleep-")
_sl = {}
try:
    gl._diag_write = _sl_lines.append
    gl.LOG_DIR = _sl_dir
    gl.esp32 = _SlEsp32()
    machine_mod.SoftSPI = _SlSpi
    gl._bat._usb_host = lambda: None

    # SLEEP-WOKE: the idle sleep's mark tells its wake from the cutoff's
    _sl["woke"] = []
    for mem_, cause_ in ((b"0\nidle", 4), (b"0\nvbat 3000 2950 0 600 0", 4),
                         (b"0", 4), (b"0\nidle", 1)):
        RTC.mem, _reset_cause[0] = mem_, cause_
        _sl["woke"].append((gl._woke(), gl._idle_woke(), gl._dark()))
    _reset_cause[0] = 1
    check("SLEEP-WOKE: a deep sleep wake with the idle sleep's mark in RTC "
          "memory is no cutoff wake (the GNSS on at once, the cutoff's line), "
          "one with the cutoff's state or none is",
          _sl["woke"] == [(False, True, False), (True, False, True),
                          (True, False, True), (False, True, False)],
          repr(_sl["woke"]))

    # SLEEP-ENV
    _sl["env"] = []
    for v_ in ("0", "7200", "abc", "-5", str(gl.SLEEP_AFTER_MAX + 1)):
        gl.SLEEP_AFTER = 3600
        del _sl_lines[:]
        gl._bat._sl_env({"SLEEP_AFTER": v_})
        _sl["env"].append(gl.SLEEP_AFTER)
    gl.SLEEP_AFTER = 3600
    check("SLEEP-ENV: SLEEP_AFTER 0 is off, 0-SLEEP_AFTER_MAX s taken, "
          "anything else keeps the default",
          _sl["env"] == [0, 7200, 3600, 3600, 3600], repr(_sl["env"]))

    # SLEEP-IDLE: an hour of a stay sleeps: no timer, the ext0 wake on the
    # USER button, the mark in RTC memory, the rails off and held, the gap's
    # start on flash
    _sl_setup()
    del _sl_lines[:]
    _SlSpi.made[:] = []
    gl.esp32.ext0[:] = []
    n_ = len(_deepsleeps)
    _sl["early"] = _sl_ticks(3590 * 1000, step=1000)
    _sl["idle"] = _sl_ticks(30 * 1000, step=1000)
    _sl["rec"] = _sl_read()
    _sl["holds"] = sorted(set(_pin_holds))
    check("SLEEP-IDLE: a stay SLEEP_AFTER old sleeps (not before): deep sleep "
          "without a timer, woken by GPIO0 low (ext0), the idle mark in RTC "
          "memory, the divider, Vext and the SX1262's NSS held, its SetSleep "
          "sent, the gap's start (UTC, the anchor) on flash, one diag line",
          _sl["early"] is None and _sl["idle"] == "slept"
          and _deepsleeps[n_:] == [None]
          and gl.esp32.ext0 == [(gl.HELTEC_USER, False)]
          and RTC.mem == b"0\nidle saved"
          and (gl.HELTEC_VBAT_CTL, 0, True) in _sl["holds"]
          and (gl.HELTEC_VEXT, 0, True) in _sl["holds"]
          and (gl.HELTEC_LORA[0], 1, True) in _sl["holds"]
          and [s_.out for s_ in _SlSpi.made] == [[b"\x84\x00"]]
          and _sl["rec"] is not None
          and _sl["rec"].split()[1:3] == ["47.500000", "19.050000"]
          and _sl["rec"].split()[3:] == ["-1", "idle"]
          and 220000000 + 3600 <= int(_sl["rec"].split()[0]) <= 220000000 + 3700
          and any(l_.startswith("sleep idle after 1 h")
                  and not l_.endswith("lora sleep failed") for l_ in _sl_lines),
          repr((_sl, _sl_lines, _deepsleeps[n_:], gl.esp32.ext0, RTC.mem)))

    # SLEEP-OFF / SLEEP-BUSY / SLEEP-USB: no idle sleep with SLEEP_AFTER 0,
    # before the boot is proven, with an update pending, on a USB host
    _sl["kept"] = []
    for case_ in ("off", "boot", "pend", "usb", "moving"):
        _sl_setup(active=case_ != "moving")
        del _sl_lines[:]
        if case_ == "off":
            gl.SLEEP_AFTER = 0
        elif case_ == "boot":
            gl._boot_ok_done = False
        elif case_ == "pend":
            gl.ota["pend"] = "b123"
        elif case_ == "usb":
            gl._bat._usb_host = lambda: True
        _sl["kept"].append((case_, _sl_ticks(2 * 3600 * 1000, step=1000),
                            [l_ for l_ in _sl_lines if l_.startswith("sleep")]))
        gl.SLEEP_AFTER = 3600
        gl._bat._usb_host = lambda: None
        gl.ota["pend"] = None
    check("SLEEP-KEPT: no idle sleep with SLEEP_AFTER 0, before BOOT_OK_MS, "
          "with an update pending (its wake would roll it back), on a USB "
          "host (said once), nor out of a stay",
          _sl["kept"] == [("off", None, []), ("boot", None, []),
                          ("pend", None, []),
                          ("usb", None, ["sleep kept: on USB"]),
                          ("moving", None, [])], repr(_sl["kept"]))

    # SLEEP-UPLOAD: on WiFi the track is closed and what waits is sent first,
    # SLEEP_UP_WAIT at most
    _sl_setup()
    gl._wf.wifi["state"] = "connected"
    _sl_up = os.path.join(_sl_dir, "20261201_100000.trk")
    with open(_sl_up, "w") as f_:
        f_.write("#TRK1\n47.5,19.05,,,20261201T100000Z\n#END\n")
    _sl_closes = []
    _sl_cf = gl._close_file
    gl._close_file = lambda fx=None: _sl_closes.append(1) or True
    try:
        _sl["up1"] = _sl_ticks(3600 * 1000 + 6000, step=1000)
        _sl["up_closes"] = len(_sl_closes)
        _sl["up2"] = _sl_ticks((gl.SLEEP_UP_WAIT - 30) * 1000, step=1000)
        os.remove(_sl_up)                # (uploaded)
        _sl["up3"] = _sl_ticks(6000, step=1000)
    finally:
        gl._close_file = _sl_cf
    _sl_setup()
    gl._wf.wifi["state"] = "connected"
    with open(_sl_up, "w") as f_:
        f_.write("#TRK1\n47.5,19.05,,,20261201T100000Z\n#END\n")
    gl._close_file = lambda fx=None: True
    try:
        _sl["up4"] = _sl_ticks((3600 + gl.SLEEP_UP_WAIT + 20) * 1000, step=1000)
    finally:
        gl._close_file = _sl_cf
        os.remove(_sl_up)
    check("SLEEP-UPLOAD: on WiFi the stay's hour closes the track and waits "
          "while files wait for upload, asleep once they went, or after "
          "SLEEP_UP_WAIT",
          _sl["up1"] is None and _sl["up_closes"] == 1 and _sl["up2"] is None
          and _sl["up3"] == "slept" and _sl["up4"] == "slept", repr(_sl))
    gl._wf.wifi["state"] = "off"

    # SLEEP-BUTTON: the USER button held SLEEP_HOLD sleeps (out of a stay
    # too, SLEEP_AFTER 0 too), after its release; a pass that blocked starts
    # the count again; held on past SLEEP_RELEASE is stuck: no sleep
    def _sl_press(until):
        return lambda: _clock[0] < until
    _sl_setup(active=False)
    gl.SLEEP_AFTER = 0
    del _sl_lines[:]
    _sl_rel = _clock[0] + gl.SLEEP_HOLD + 2500
    gl._bat._sl_pressed = _sl_press(_sl_rel)
    _sl["b_early"] = _sl_ticks(gl.SLEEP_HOLD - 100)
    _sl["b_go"] = _sl_ticks(300)
    _sl["b_after_release"] = _clock[0] >= _sl_rel
    _sl["b_line"] = [l_ for l_ in _sl_lines if l_.startswith("sleep")]
    _sl["b_rec"] = (_sl_read() or "").split()[3:]
    # a blocked pass (a POST) between two reads
    _sl_setup(active=False)
    gl._bat._sl_pressed = lambda: True
    _clock[0] += 20
    gl._bat.sleep_tick(_clock[0])
    _clock[0] += 5000                    # (blocked 5 s)
    gl._bat.sleep_tick(_clock[0])
    _sl["b_gap"] = _sl_ticks(gl.SLEEP_HOLD - 200)
    # stuck: never released
    _sl_setup(active=False)
    del _sl_lines[:]
    gl._bat._sl_pressed = lambda: True
    _sl["b_stuck"] = _sl_ticks(3 * (gl.SLEEP_HOLD + gl.SLEEP_RELEASE))
    _sl["b_stuck_line"] = [l_ for l_ in _sl_lines if l_.startswith("sleep")]
    # an update pending: not now
    _sl_setup(active=False)
    del _sl_lines[:]
    gl.ota["pend"] = "b9"
    gl._bat._sl_pressed = _sl_press(_clock[0] + gl.SLEEP_HOLD + 500)
    _sl["b_pend"] = _sl_ticks(gl.SLEEP_HOLD + 1000)
    _sl["b_pend_line"] = [l_ for l_ in _sl_lines if l_.startswith("sleep")]
    gl.ota["pend"] = None
    gl._bat._sl_pressed = _sl_saved["pressed"]
    gl.SLEEP_AFTER = 3600
    check("SLEEP-BUTTON: the USER button held SLEEP_HOLD sleeps once it is "
          "let go (out of a stay, SLEEP_AFTER 0); a blocked pass starts the "
          "count again; held past SLEEP_RELEASE (stuck) or with an update "
          "pending it does not, a diag line each",
          _sl["b_early"] is None and _sl["b_go"] == "slept"
          and _sl["b_after_release"]
          and len(_sl["b_line"]) == 1 and _sl["b_line"][0].startswith("sleep button")
          and _sl["b_rec"] == ["-1", "button"]
          and _sl["b_gap"] is None
          and _sl["b_stuck"] is None
          and _sl["b_stuck_line"] == ["sleep button: the button stays down, not sleeping"]
          and _sl["b_pend"] is None
          and _sl["b_pend_line"] == ["sleep button: not now, update pending"],
          repr((_sl, _sl_lines)))

    # SLEEP-NOWAKE: without an ext0 wake (no esp32 module) it does not sleep
    _sl_setup()
    gl.esp32 = None
    del _sl_lines[:]
    _sl["nowake"] = _sl_ticks(3610 * 1000, step=1000)
    gl.esp32 = _SlEsp32()
    check("SLEEP-NOWAKE: no ext0 wake to be had, no sleep: a diag line, the "
          "stay's hour again",
          _sl["nowake"] is None and _sl_read() is None
          and len([l_ for l_ in _sl_lines if "no button wake" in l_]) == 1,
          repr((_sl["nowake"], _sl_lines)))

    # SLEEP-GAP: the wake (the reset button: a power-on) waits for a fix's
    # clock, then writes the gap's anchor points every SLEEP_GHOST s from its
    # start, a .trk of its own the upload reads; SLEEP_FILE goes
    _sl_setup(clock_s=None)
    _sl_s0 = 220000000
    with open(gl.SLEEP_FILE, "w") as f_:
        f_.write("%d 47.500000 19.050000 -1 idle\n" % _sl_s0)
    del _sl_lines[:]
    _reset_cause[0] = 1
    gl._bat._sl_boot(False)
    _sl["g_woke"] = list(_sl_lines)
    gl._ntp[0] = (_sl_s0 + 86400, gl._stamp())
    _sl_ticks(60 * 1000, step=1000)
    _sl["g_wait"] = sorted(os.listdir(_sl_dir))
    check("SLEEP-GAP-NTP: provisional NTP leaves the saved gap intact",
          _sl["g_wait"] == [] and _sl_read() ==
          "%d 47.500000 19.050000 -1 idle\n" % _sl_s0, repr(_sl_read()))
    _sl_end = _sl_s0 + 3 * 3600 + 125    # (the wake)
    gl.log["clock"] = (_sl_end + gl._stamp(), gl._stamp())
    _sl_left0 = gl.up["left"] or 0
    _sl_ticks(1000, step=1000)
    _sl["g_files"] = sorted(os.listdir(_sl_dir))
    _sl_n = (3 * 3600 + 125 - 1) // gl.SLEEP_GHOST
    _sl_first = gl._tcn(gl._stamp_s(_sl_s0 + gl.SLEEP_GHOST)[1])
    _sl_p = os.path.join(_sl_dir, _sl_first + ".trk")
    with open(_sl_p) as f_:
        _sl["g_text"] = f_.read().splitlines()
    _sl["g_batch"] = gl.read_batch(_sl_p)[:2]
    _sl["g_pending"] = _sl_p in gl.pending()
    _sl["g_left"] = gl.up["left"] - _sl_left0
    check("SLEEP-GAP: the reset button's wake waits for a fix's clock, then "
          "one anchor point every SLEEP_GHOST s of the gap (not at its start, "
          "none at the wake) in a .trk of its own the upload reads, named "
          "after the first, counted as waiting; SLEEP_FILE gone, diag lines",
          _sl["g_woke"] == ["sleep woke: reset"] and _sl["g_wait"] == []
          and _sl["g_files"] == [_sl_first + ".trk"]
          and _sl["g_text"][0] == "#TRK1" and _sl["g_text"][-1] == "#END"
          and _sl["g_text"][1:-1] == ["47.500000,19.050000,,,%s"
                                      % gl._stamp_s(_sl_s0 + gl.SLEEP_GHOST * (k_ + 1))[1]
                                      for k_ in range(_sl_n)]
          and _sl_n == 18 and _sl["g_batch"] == (18, 18) and _sl["g_pending"]
          and _sl["g_left"] == 18
          and _sl_read() is None and gl._bat._sl_rec[0] is None
          and any(l_.startswith("sleep gap ") and l_.endswith("18 points (gps)")
                  for l_ in _sl_lines), repr((_sl, _sl_lines)))
    os.remove(_sl_p)

    _sl_setup(clock_s=None)
    gl._rtc_ntp[0] = gl._ntp[0] = (220000000, gl._stamp())
    gl._rtc_set[0] = True
    RTC.dt = (2026, 12, 12, 5, 20, 0, 0, 0)
    sl_provisional = gl._bat._sl_save("idle").split()
    gl.log["clock"] = (220000000, gl._stamp())
    sl_gps_start = gl._bat._sl_save("idle").split()
    check("SLEEP-SAVE-NTP: use no provisional start or NTP-set board clock",
          (sl_provisional[0], sl_provisional[3], sl_gps_start[0], sl_gps_start[3])
          == ("-1", "-1", "220000000", "-1"), repr((sl_provisional, sl_gps_start)))
    _sl_rm()
    gl._rtc_set[0], gl._rtc_ntp[0] = _sl_saved["rtc_set"], _sl_saved["rtc_ntp"]

    # SLEEP-GAP-CLOCK: the button's wake (the idle mark) without a fix
    # takes the board clock's time of the wake after SLEEP_CLOCK_WAIT; a
    # gap past SLEEP_GHOST_MAX is filled up to it; a name taken goes on a
    # second
    _sl_setup(clock_s=None)
    RTC.dt = (2026, 12, 12, 5, 20, 0, 0, 0)
    _sl_now = gl._bat._sl_rtc_s()
    _sl_s0 = _sl_now - 30 * 86400
    _sl_up0 = gl._stamp()                # (the harness's uptime: the board's
                                         # is seconds at the boot)
    with open(gl.SLEEP_FILE, "w") as f_:
        f_.write("%d 47.500000 19.050000 %d idle\n" % (_sl_s0, _sl_s0 - _sl_up0))
    _sl_taken = os.path.join(_sl_dir, gl._tcn(gl._stamp_s(_sl_s0 + gl.SLEEP_GHOST)[1]) + ".trb")
    open(_sl_taken, "w").close()
    del _sl_lines[:]
    _reset_cause[0] = 4
    RTC.mem = b"0\nidle saved"
    gl._bat._sl_boot(True, gl._idle_woke(saved=True))
    _sl["c_woke"] = list(_sl_lines)
    gl._ntp[0] = (_sl_s0 + 86400, gl._stamp())
    _sl_ticks((gl.SLEEP_CLOCK_WAIT - 70) * 1000, step=1000)
    _sl["c_wait"] = sorted(os.listdir(_sl_dir))
    _sl_ticks(80 * 1000, step=1000)
    _sl["c_files"] = sorted(os.listdir(_sl_dir))
    _sl_second = gl._tcn(gl._stamp_s(_sl_s0 + gl.SLEEP_GHOST + 1)[1]) + ".trk"
    try:
        with open(os.path.join(_sl_dir, _sl_second)) as f_:
            _sl["c_n"] = len(f_.read().splitlines()) - 2
    except OSError:
        _sl["c_n"] = None
    check("SLEEP-GAP-CLOCK: the button's wake without a fix fills the "
          "gap by the board clock after SLEEP_CLOCK_WAIT, SLEEP_GHOST_MAX of "
          "it at most; a track of the first point's name there: the next "
          "second's",
          len(_sl["c_woke"]) == 1
          and _sl["c_woke"][0] == "sleep woke: button, %s asleep by the board "
          "clock" % gl._hms(30 * 86400)
          and _sl["c_wait"] == [os.path.basename(_sl_taken)]
          and _sl["c_files"] == sorted([os.path.basename(_sl_taken), _sl_second])
          and _sl["c_n"] == (gl.SLEEP_GHOST_MAX - 1) // gl.SLEEP_GHOST
          and any(l_.endswith("points (board clock)") for l_ in _sl_lines),
          repr((_sl, _sl_lines)))
    for n_ in os.listdir(_sl_dir):
        os.remove(os.path.join(_sl_dir, n_))
    _reset_cause[0] = 1

    # SLEEP-GAP-NONE: a gap without a place, without a start time, under
    # SLEEP_GHOST, or a SLEEP_FILE not of its form writes no points
    _sl["none"] = []
    for rec_ in ("220000000 - - -1 button\n", "-1 47.5 19.05 -1 button\n",
                 "220000000 47.5 19.05 -1 idle\n", "garbage\n"):
        _sl_setup(clock_s=None)
        with open(gl.SLEEP_FILE, "w") as f_:
            f_.write(rec_)
        gl._bat._sl_boot(False)
        gl.log["clock"] = (220000000 + 300 + gl._stamp(), gl._stamp())
        _sl_ticks(2000, step=1000)
        _sl["none"].append((os.listdir(_sl_dir), _sl_read()))
    check("SLEEP-GAP-NONE: no place, no start time, a gap under SLEEP_GHOST "
          "or a damaged SLEEP_FILE: no points, the file gone",
          _sl["none"] == [([], None)] * 4, repr(_sl["none"]))

    # SLEEP-KEEP: a gap not filled yet (no time since the wake) is kept by
    # the next sleep: the fill starts from the first
    _sl_setup(clock_s=None)
    _sl_kept = "220000000 47.500000 19.050000 220000000 idle\n"
    with open(gl.SLEEP_FILE, "w") as f_:
        f_.write(_sl_kept)
    gl._bat._sl_boot(False)
    gl._bat._sl_pressed = _sl_press(_clock[0] + gl.SLEEP_HOLD + 200)
    _sl["k"] = _sl_ticks(gl.SLEEP_HOLD + 500)
    gl._bat._sl_pressed = _sl_saved["pressed"]
    check("SLEEP-KEEP: a sleep before its gap was filled keeps that gap's "
          "start", _sl["k"] == "slept" and _sl_read() == _sl_kept,
          repr((_sl["k"], _sl_read())))
    RTC.dt = (2027, 1, 12, 1, 20, 0, 0, 0)
    gl._bat._sl_boot(True, gl._idle_woke(saved=True))
    _sl_ticks((gl.SLEEP_CLOCK_WAIT + 1) * 1000, step=1000)
    check("SLEEP-KEPT-RTC: a retained gap cannot use the newer sleep's RTC",
          _sl_read() == _sl_kept and gl._bat._sl_est[0] is None
          and os.listdir(_sl_dir) == [], repr((_sl_read(), RTC.mem)))
    # The stay filter has not yet seen enough fixes to end the stay, but
    # automatic sleep must already refuse to turn off tracking.
    def _sl_departing():
        gl._rcv.reset()
        _sl_setup(anchor=(47.5, 19.0))
        gl._wf.wifi.update(state="sleep", sleep_home=True)
        gl.log["still"]["home"] = True
        _sl_ticks(3599 * 1000, step=1000)
        for east_ in (60, 70, 80):
            sv_fix(east_, 0, speed=20.0)

    _sl_departing()
    n_ = len(_deepsleeps)
    try:
        gl._bat._sl_go("idle")
    except SystemExit as e_:
        if str(e_) != "machine.deepsleep":
            raise
    check("SLEEP-DEPARTURE: the final idle-sleep decision refuses a "
          "recent departure even while the home stay is active",
          gl.log["still"]["active"] and len(_deepsleeps) == n_
          and _sl_read() is None)
    _sl_departing()
    n_ = len(_deepsleeps)
    _sl["motion"] = _sl_ticks(10 * 1000, step=1000)
    check("SLEEP-DEPARTURE: the periodic check cannot put the logger to "
          "sleep during the departure",
          _sl["motion"] is None and len(_deepsleeps) == n_)
    # SLEEP-TIMER: with a GPS-set board clock the sleep also has a timer, for
    # the next point; SLEEP_PLACE keeps the place and both clocks
    _sl_setup()
    for n_ in os.listdir(_sl_dir):
        os.remove(os.path.join(_sl_dir, n_))
    gl._rtc_set[0], gl._rtc_ntp[0] = True, None
    RTC.dt = (2026, 12, 14, 0, 8, 0, 0, 0)
    _sl_rtc0 = gl._bat._sl_rtc_s()
    n_ = len(_deepsleeps)
    try:
        gl._bat._sl_go("button")
    except SystemExit as e_:
        if str(e_) != "machine.deepsleep":
            raise
    with open(gl.SLEEP_PLACE) as f_:
        _sl["place"] = f_.read().split()
    check("SLEEP-TIMER: a sleep with a GPS-set board clock wakes on a timer "
          "for the next point (SLEEP_GHOST on), its place and clocks kept",
          _deepsleeps[n_:] == [(gl.SLEEP_GHOST + 5) * 1000]
          and RTC.mem.endswith(b"idle saved")
          and _sl["place"] == ["47.500000", "19.050000", "220000000",
                               str(_sl_rtc0)],
          repr((_deepsleeps[n_:], RTC.mem, _sl["place"])))

    # SLEEP-BEAT: the timer's wake writes the points due at that place,
    # moves the gap's start past them, tries the upload and sleeps again
    RTC.dt = (2026, 12, 14, 0, 8, 20, 10, 0)          # 1210 s on
    _reset_cause[0] = 4
    gl._wf.wifi_reset()
    gl._bat._sl_boot(True, True)
    gl._bat._sl_pressed = lambda: False
    n_, t_ = len(_deepsleeps), _clock[0]
    try:
        gl._bat._sl_beat({}, True)
    except SystemExit as e_:
        if str(e_) != "machine.deepsleep":
            raise
    _sl["beat_files"] = sorted(os.listdir(_sl_dir))
    with open(os.path.join(_sl_dir, _sl["beat_files"][0])) as f_:
        _sl["beat_trk"] = f_.read().splitlines()
    check("SLEEP-BEAT: a timer wake 1210 s on writes 2 points, moves the gap's "
          "start 1200 s on (both clocks) and sleeps until the next is due; "
          "without a network it gives up after SLEEP_BEAT_NOWIFI",
          len(_sl["beat_files"]) == 1 and len(_sl["beat_trk"]) == 4
          and _sl["beat_trk"][1] == "47.500000,19.050000,,," +
          gl._stamp_s(220000600)[1]
          and _sl_read() == "220001200 47.500000 19.050000 %d button\n"
          % (_sl_rtc0 + 1200)
          and _deepsleeps[n_:] == [(gl.SLEEP_GHOST - 10 + 5) * 1000]
          and RTC.mem.endswith(b"idle saved")
          and (gl.SLEEP_BEAT_NOWIFI - 1) * 1000 <= _clock[0] - t_
          < gl.SLEEP_BEAT_MAX * 1000,
          repr((_sl["beat_files"], _sl["beat_trk"], _sl_read(),
                _deepsleeps[n_:], _clock[0] - t_)))

    # SLEEP-BEAT-BUTTON: the button or a computer's USB: the boot goes on
    n_ = len(_deepsleeps)
    gl._bat._sl_pressed = lambda: True
    _sl["b_pressed"] = gl._bat._sl_beat({}, True)
    gl._bat._sl_pressed = lambda: False
    gl._bat._usb_host = lambda: True
    _sl["b_usb"] = gl._bat._sl_beat({}, True)
    gl._bat._usb_host = lambda: None
    gl._bat._sl_pressed = _sl_saved["pressed"]
    check("SLEEP-BEAT-BUTTON: with the button down or on a computer's USB a "
          "timer wake boots on", _sl["b_pressed"] is None
          and _sl["b_usb"] is None and len(_deepsleeps) == n_)

    # SLEEP-CARRY: a sleep without a fix in its boot takes the last one's
    # place, its time by the board clock that ran on; not after a power-on
    gl._bat._sl_drop()
    gl.log_reset()
    gl._rtc_set[0] = False
    RTC.dt = (2026, 12, 14, 0, 9, 0, 0, 0)            # 3600 s after the save
    _sl["carry"] = gl._bat._sl_save("button").split()
    gl._bat._sl_rec[0] = None
    os.remove(gl.SLEEP_FILE)
    RTC.dt = (2000, 1, 1, 5, 0, 0, 0, 0)
    _sl["cold"] = gl._bat._sl_save("button").split()
    check("SLEEP-CARRY: without a fix the last sleep's place, the time by the "
          "board clock since; a power-on (no clock) none",
          _sl["carry"][:4] == ["220003600", "47.500000", "19.050000",
                               str(_sl_rtc0 + 3600)]
          and _sl["cold"][:4] == ["-1", "-", "-", "-1"],
          repr((_sl["carry"], _sl["cold"])))
    for n_ in os.listdir(_sl_dir):
        os.remove(os.path.join(_sl_dir, n_))
    _reset_cause[0] = 1
    gl._rtc_set[0] = _sl_saved["rtc_set"]
    _sl_rm()

finally:
    gl.esp32 = _sl_saved["esp32"]
    gl._diag_write = _sl_saved["diag"]
    gl.SLEEP_AFTER = _sl_saved["after"]
    gl._bat._sl_pressed = _sl_saved["pressed"]
    gl._bat._usb_host = _sl_saved["usb"]
    gl.LOG_DIR = _sl_saved["log_dir"]
    if _sl_saved["softspi"] is None:
        if hasattr(machine_mod, "SoftSPI"):
            del machine_mod.SoftSPI
    else:
        machine_mod.SoftSPI = _sl_saved["softspi"]
    gl._boot_ok_done = _sl_saved["boot_ok"]
    _reset_cause[0] = _sl_saved["cause"]
    RTC.mem, RTC.dt = _sl_saved["rtc"], _sl_saved["rtc_dt"]
    gl._rtc_set[0] = _sl_saved["rtc_set"]
    gl._bat._sl_rec[0] = None
    _sl_rm()
    gl.log_reset()
    gl._wf.wifi_reset()
    shutil.rmtree(_sl_dir, ignore_errors=True)

# An untrusted clock does not classify history dates. Under storage pressure,
# even a GPS bound that predates every file must leave a day on disk.
with tempfile.TemporaryDirectory() as _ht_dir:
    _ht_saved = gl.HIST_DIR, gl.free, gl.log["clock"], gl._ntp[0]
    _ht_names = ["20261113.trb", "20261114.trk", "20261115.trb", "20261115.trk"]
    _ht_early = (gl._kb_time(b"20261101T120000Z", 0), gl._stamp())
    try:
        gl.HIST_DIR = _ht_dir
        gl.log["clock"], gl._ntp[0] = None, _ht_early
        _ht_left = []
        for _ht_gps, _ht_want in ((None, 1), (None, 10), (_ht_early, 10)):
            gl.log["clock"] = _ht_gps
            gl.free = lambda: len(_ht_names) - len(os.listdir(_ht_dir))
            for _ht_name in _ht_names:
                with builtins.open(os.path.join(_ht_dir, _ht_name), "wb") as _ht_f:
                    _ht_f.write(b"x")
            gl._hist_trim(_ht_want)
            _ht_left.append(sorted(os.listdir(_ht_dir)))
        check("HIST-KEEP-DAY: NTP-only cleanup stops once there is room; "
              "if space is still short, both formats of the newest day "
              "stay even when all files are beyond the GPS bound",
              _ht_left == [_ht_names[1:], _ht_names[2:], _ht_names[2:]],
              repr(_ht_left))
    finally:
        gl.HIST_DIR, gl.free, gl.log["clock"], gl._ntp[0] = _ht_saved
