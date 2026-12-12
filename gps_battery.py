"""The battery: the cell's voltage through the Heltec's divider (HELTEC_VBAT),
its per cent and time left, the battery lines in the diag, the cutoff's
deep sleep and the wake/brownout checks at boot, the RTC memory they keep.
Frozen with the logger; split out of gps_logger.py, which calls it as
_bat.<name> and binds L (bind).

What it uses of the logger (the VBAT_* settings, its log and diag, the
clock, machine, Pin, the display, the stays) it reads through L, the logger
module, at call time: a test that sets gl.VBAT_CUTOFF or gl.esp32 sets it
here too, and each copy of the logger a test loads binds its own. Its own
names are patched on gl._bat (tests: the logger calls them through it)."""

L = None                                 # the logger module (gps_logger binds it)


def bind(logger):
    """Binds the logger module, at its import: L, and what is worked out of
    its settings once (_VB_MV)."""
    global L
    L = logger
    _VB_MV[:] = [_mv(x) for x in logger.VBAT_OCV]

_vb = [None, None, None, None, None, 0]  # (V, spread V, Stamp, ADC, battery or
                                         # not, contrary measurements in a row)
_vb_err = [0, 0]                         # ADC errors since boot (status.json),
                                         # failed reads in a row (the last one
                                         # failed: not 0)
_vb_bo_go = [None]                       # mV of the first measurement of a
                                         # brownout's boot (0: none) that went
                                         # on (_vbat_boot), until its run held
                                         # BOOT_OK_MS (_boot_ok): in RTC memory
                                         # ("bo <mV>", _vb_chg_store, before
                                         # the GNSS's rail is on), the next
                                         # brownout's boot takes a wake's line
                                         # (VBAT_BO_KNEE); the boot line says it
_vb_bug = [None]                         # a wake's or a brownout boot's failed
                                         # read's bug line and kind, not said
                                         # (_vbat_read): run() says it once
                                         # the board boots
_vb_left = [None]                        # _vbat_fit of the last sample
_vb_low = [0]                            # measurements in a row on the battery
                                         # under VBAT_CUTOFF (the last one's V
                                         # is _vb[0]: they turn the verdict)
_vb_chg = [None]                         # mV of the boot's first measurement
                                         # when its rise let it start (the
                                         # charger, VBAT_BOOT_RISE; a lift
                                         # wake's last low wake), or None: so
                                         # too once the cell read the cutoff
                                         # + VBAT_BOOT_RISE (_vbat)
_vb_kept = [0, None]                     # the low count the cutoff last went by
                                         # (_vb_low: once a measurement) and why
                                         # it first did not sleep in this run
                                         # of them (said once)

def _vbat_read(say=True):
    """One measurement: (median V, 10th-90th percentile spread V) of
    VBAT_N reads, or (None, None) without an ADC (a host's tests) or after
    a failed read (counted, a diag line a kind, the ADC made again next
    time; not say: the line kept in _vb_bug, a wake or a brownout's boot
    writes nothing)."""
    adc = getattr(L.machine, "ADC", None)
    if adc is None:
        return None, None
    try:
        if _vb[3] is None:
            _vb[3] = adc(L.Pin(L.HELTEC_VBAT), atten=adc.ATTN_2_5DB)
        r = sorted(_vb[3].read_uv() for _ in range(L.VBAT_N))
    except (OSError, ValueError) as e:
        _vb_err[0] += 1
        _vb_err[1] += 1
        _vb[3] = None
        b = ("bug vbat %s" % repr(e)[:60], ("vbat", type(e)))
        if say:
            L._bug_once(*b)
        else:
            _vb_bug[0] = b
        return None, None
    _vb_err[1] = 0
    k = L.VBAT_N // 10
    return (round(r[L.VBAT_N // 2] * L.VBAT_DIV / 1e6, 2),
            round((r[-1 - k] - r[k]) * L.VBAT_DIV / 1e6, 2))

def _vbat():
    """The battery: (median V, 10th-90th percentile spread V) of VBAT_N
    reads, at most every 30 s (the page asks every WEB_REFRESH, the diag
    line every DIAG, the display every TFT_STATE). (None, None) without an
    ADC (a host's tests) or after a failed read: counted (vbat_err), a diag
    line a kind, the ADC made again next time. A measurement that turns the
    verdict (battery: spread up to VBAT_SWING, or none) counts only as the
    VBAT_AGAIN-th in a row: one stray one keeps the values before. A
    failed read keeps them too, counted apart (_vb_err[1]: it is no
    measurement, of either verdict; in the stray ones' count one stray one
    next to it turned the verdict, or it was "battery none" itself, the
    history, the time left and the charger's hold gone): VBAT_AGAIN in a
    row are none ("battery none, read failed" in the log). Each
    measurement on the battery under VBAT_CUTOFF counts in _vb_low (any
    other ends the count), the next one then VBAT_CUT_GAP s on. One on the
    battery at VBAT_CUTOFF + VBAT_BOOT_RISE or over ends the charging
    boot's wait (_vb_chg): the charge proven, the cell's next fall under
    the line is the cell's (not ended at the line itself: the noise there
    while it charges)."""
    if L._recent_s(_vb[2], L.VBAT_CUT_GAP if _vb_low[0] else 30):
        return _vb[0], _vb[1]
    _vb[2] = L._stamp()
    e = _vb_err[0]
    v, w = _vbat_read()
    if v is None:
        if _vb_err[0] != e and _vb[0] is not None and _vb_err[1] < L.VBAT_AGAIN:
            return _vb[0], _vb[1]        # (failed: the low count goes on)
        _vb[0] = _vb[1] = None
        _vb_low[0] = 0
        return None, None
    ok = w <= L.VBAT_SWING
    if ok and v < L.VBAT_CUTOFF:
        _vb_low[0] += 1
    else:
        _vb_low[0] = 0
        if (ok and _vb_chg[0] is not None
                and _mv(v) >= _mv(L.VBAT_CUTOFF) + _mv(L.VBAT_BOOT_RISE)):
            _vb_chg[0] = None
            _vb_chg_store()
    if _vb[4] is None or ok == _vb[4] or _vb[5] + 1 >= L.VBAT_AGAIN or _vb[0] is None:
        _vb[0], _vb[1], _vb[4], _vb[5] = v, w, ok, 0
    else:
        _vb[5] += 1
    return _vb[0], _vb[1]

def _vb_at(x, xs, ys):
    """ys at x on xs, both falling (VBAT_OCV and VBAT_PCT, either way
    round), linear between, the ends held."""
    if x >= xs[0]:
        return ys[0]
    for i in range(1, len(xs)):
        if x >= xs[i]:
            return ys[i] + (ys[i - 1] - ys[i]) * (x - xs[i]) / (xs[i - 1] - xs[i])
    return ys[-1]

def _vbat_pct(v):
    """What is left of the battery at v V, 0-100 % (VBAT_OCV at VBAT_PCT,
    linear between)."""
    return round(_vb_at(v, L.VBAT_OCV, L.VBAT_PCT))

def _vbat_v(p):
    """The voltage VBAT_OCV gives p % (_vbat_pct's inverse, linear between)."""
    return _vb_at(p, L.VBAT_PCT, L.VBAT_OCV)

def _mv(v):
    """V in whole mV."""
    return int(v * 1000 + 0.5)

_VB_MV = []                              # VBAT_OCV in mV (bind: the logger's)

def _vbat_mv(p):
    """VBAT_OCV at a whole p % in whole mV, what a jump is measured in: each
    row of _VB_MV is a whole number of mV a point from the next, so every
    term is whole and the quotient exact, the device's single precision as
    the tests' double (in V the device took 20 of the 32 pairs exactly 45
    mV apart for a jump, the host 2)."""
    return int(_vb_at(p, L.VBAT_PCT, _VB_MV))

_vb_hist = []                            # [(uptime s, %)] on the battery

def _vb_ref():
    """What a sample is measured against for a jump: the median of the last
    3 kept (the last one alone: a noisy one made the normal ones after it
    look like jumps, 6 resets in 6 h at 8 mV of noise)."""
    h = _vb_hist
    if len(h) < 3:
        return h[-1][1]
    a, b, c = h[-3][1], h[-2][1], h[-1][1]
    return max(min(a, b), min(max(a, b), c))

_vb_rise = [None, 0]                     # uptime s of the charger's last
                                         # lift, the mV before it
_vb_jump = [0, None]                     # samples in a row that jumped (over
                                         # VBAT_JUMP_MV off _vb_ref), the last
                                         # one's uptime
_vb_said = {}                            # _vb_say's kind: [uptime s said, lines
                                         # not said since, the last of them or
                                         # None, its uptime s]
_vb_said_held = [False]                  # the hold as the last line said it

def _vb_say(line, t, held):
    """A change of the time left's state in the diag log (in the field the
    hold, the jumps and the history started again were seen only as a
    vbat_left_s gone): one line of a kind (its second word) per
    VBAT_SAY_GAP, the ones between counted into the next, but always one
    that turns the hold (held: the time left held after it) from what the
    last line said, so the log's last word is the state (a top-up of 6 min:
    its unplug, "jump" as the plug-in, was only counted, the line before it
    saying held). One only counted is kept and said once its gap is over
    (_vb_flush) unless the next of its kind comes first: one counted with
    none after it was never said (the discharge of 2026-11-28: its last
    knee, 3.00 V, only counted, the log's last word the knee at 3.27 V
    before it). Only on a change, so a few writes a charge; but off the
    top on USB at rest flaps (4.05 V of 4.06-4.07 at 6.5 mV of noise, a
    sample in 16): up to a line a VBAT_SAY_GAP there, 70-90 a day
    (simulated), a few per cent of the status lines'."""
    k = line.split(" ", 2)[1].rstrip(",")
    s = _vb_said.get(k)
    if (s is not None and t - s[0] < L.VBAT_SAY_GAP
            and held == _vb_said_held[0]):
        s[1] += 1
        s[2], s[3] = line, t
        return
    n = s[1] if s is not None else 0
    if s is not None:
        s[2] = None                      # (this one says it, counted)
    _vb_flush(t, True)                   # (the kept ones came before it)
    _vb_said[k] = [t, 0, None, 0]
    _vb_said_held[0] = held
    L._say(line + (" (+%d more)" % n if n else ""))

def _vb_flush(t, now=False):
    """The lines _vb_say kept (counted, none of their kind after them) said,
    in the order they came, once the gap of one of them is over (now: at
    once, before a line said or the cutoff's sleep); all of them, so the
    log keeps that order and its last line is the last change."""
    p = sorted((s[3], k) for k, s in _vb_said.items() if s[2] is not None)
    if not p or not (now or any(t - _vb_said[k][0] >= L.VBAT_SAY_GAP
                                for _, k in p)):
        return
    for _, k in p:
        s = _vb_said[k]
        n = s[1] - 1                     # (the others counted with it)
        L._say(s[2] + (" (+%d more)" % n if n else ""))
        _vb_said[k] = [t, 0, None, 0]

def vbat_tick(now):
    """Every VBAT_EVERY s a sample of what is left, and _vbat_fit once (the
    display asks every TFT_STATE). No battery starts the history again, so
    does a jump of more than VBAT_JUMP_MV (against the median of the
    last 3 kept, _vb_ref, both back in mV: _vbat_mv) that holds VBAT_AGAIN
    samples in a row: put on the charger (it lifts the voltage) or taken off
    it (the lift gone at once: the samples on the charger made a steep
    line, half the time left for 25 min). One sample off alone is let go:
    a noisy reading started the samples again
    (simulated: at 8 mV of noise the time left was known a quarter of the
    time). First the cutoff: VBAT_AGAIN measurements in a row on the
    battery under VBAT_CUTOFF sleep (_vbat_cut; _vbat measures every 30
    s, VBAT_CUT_GAP after a low one), unless _vbat_kept, asked once a
    measurement (its reason said once a run of them). Each change of the
    state in the diag log (_vb_say): the hold set and ended, a jump, one
    down let go under VBAT_KNEE, the history started again."""
    _vbat()
    n = _vb_low[0] if L.VBAT_CUTOFF else 0
    if n < L.VBAT_AGAIN:
        _vb_kept[0], _vb_kept[1] = 0, None
    elif n != _vb_kept[0]:
        _vb_kept[0] = n
        why = _vbat_kept(_vb[0])
        if why is None:
            _vbat_cut(_vb[0])
        elif _vb_kept[1] is None:
            # once a run (its first reason): at the line between the two
            # (the charging start + 30 mV, the ADC's 10 mV steps and 6.5 mV
            # of noise) a line on each turn wrote one every 5 s
            _vb_kept[1] = why
            L._diag_write("battery empty %.2f V, %s, not sleeping" % (_vb[0], why))
    t = L.uptime_s(now)
    last = _vb_jump[1] if _vb_jump[1] is not None else (
        _vb_hist[-1][0] if _vb_hist else None)
    if last is not None and t - last < L.VBAT_EVERY:
        return
    _vb_sample(t)
    _vb_flush(t)                         # (a line kept, its gap over)

def _vb_restart(t, line, held, up=None):
    """_vb_sample's history started again at uptime t s (no battery, off
    the top, a jump), the jumps with it: up the charger's lift (the mV
    before it, the hold set at t, line said with "time left held"), or no
    hold after it (line said with "hold ended" when held was one)."""
    del _vb_hist[:]
    _vb_jump[0], _vb_jump[1] = 0, None
    if up is None:
        _vb_rise[0] = None
        _vb_say(line + (", hold ended" if held else ""), t, False)
    else:
        _vb_rise[0], _vb_rise[1] = t, up
        _vb_say(line + ", time left held", t, True)

def _vb_sample(t):
    """vbat_tick's sample at uptime t s: the history, the jumps, the hold,
    the time left."""
    p = _vbat_now()
    held = _vb_rise[0] is not None
    if p is None:
        if _vb_hist or held:             # (else none to start again)
            # (read failed: the failures the none, VBAT_AGAIN in a row; one
            # after the charger's swing turned it keeps the swing, _vbat)
            _vb_restart(t, "battery none%s, samples again" % (
                ", read failed" if _vb_err[1] and _vb[0] is None else ""), held)
        _vb_left[0] = None
        return
    if held and t - _vb_rise[0] >= L.VBAT_RISE_HOLD:
        # (over: ended here, said once; _vbat_fit goes by _vb_rise alone)
        _vb_rise[0] = None
        held = False
        _vb_say("battery hold ended after %d min" % (L.VBAT_RISE_HOLD // 60), t,
                False)
    if p < 99 and _vb_hist and _vb_hist[-1][1] >= 99:
        # off the top: everything from VBAT_OCV[0] up reads 100 %, the
        # charger's plateau and a full cell just off it alike, so the unplug
        # can be no step at all; the plateau kept made the time left a day
        # for 20 min (and a quarter of the true one on the old curve). Off
        # the charger the hold after its lift ends too (VBAT_RISE_HOLD is
        # for the settling on USB: kept, the time left was gone for an hour
        # from the plug-in, 50 min after the unplug, 2026-11-28)
        _vb_restart(t, "battery off the top %.2f V, samples again" % _vbat_v(p),
                    held)
        held = False
    r = _vb_ref() if _vb_hist else None
    d = _vbat_mv(p) - _vbat_mv(r) if r is not None else 0
    if d < -L.VBAT_JUMP_MV and r <= L.VBAT_KNEE:
        # down at the knee is the cell: under VBAT_KNEE it falls 40-100
        # mV a minute, and a point is 16-105 mV, so a sample's whole per
        # cent is up to 52 mV off; read as the unplug, the samples started
        # again and the time left was gone in the last 5 min. No charger
        # takes the voltage down; one put on lifts it, a jump up still
        _vb_say("battery knee %.2f V, a jump down %d mV kept: the cell's fall"
                % (_vbat_v(p), -d), t, held)
    elif abs(d) > L.VBAT_JUMP_MV:
        _vb_jump[0] += 1
        _vb_jump[1] = t
        if _vb_jump[0] < L.VBAT_AGAIN:
            return
        # put on the charger (its lift held from the mV before it), or off
        _vb_restart(t, "battery jump %s %d mV, %.2f V, samples again" % (
            "up" if d > 0 else "down", abs(d), _vbat_v(p)), held,
            _vbat_mv(r) if d > 0 else None)
        held = d > 0
    _vb_jump[0], _vb_jump[1] = 0, None
    _vb_hist.append((t, p))
    if len(_vb_hist) > L.VBAT_HIST:
        del _vb_hist[0]
    k = L.VBAT_RISE_N
    m = [_vbat_mv(x) for _, x in _vb_hist[-2 * k:]]
    ls, ln = sum(m[-k:]), len(m[-k:])    # the last k (fewer at the start)
    up = ls - sum(m[:-k]) if len(m) == 2 * k else None
    if up is not None and up >= L.VBAT_RISE_MV * k:   # (over the k before)
        b = (ls - up) // k               # topped up, under VBAT_JUMP_MV
        if held:
            b = min(b, _vb_rise[1])      # (the same lift still climbing)
        else:
            _vb_say("battery rise %d mV, %.2f V, time left held"
                    % (up // k, _vbat_v(p)), t, True)
        _vb_rise[0], _vb_rise[1] = t, b
    elif held and ls < _vb_rise[1] * ln:
        # under where it was before the lift: no charger. A settling after
        # a top-up falls 2-3 points itself (VBAT_DROP would end the hold
        # there), but the charger holds it over its start (on USB at rest
        # 4.06-4.07 V); a load's step up is gone at the cell's fall
        _vb_rise[0] = None
        _vb_say("battery hold ended: %d mV, under %d mV where the lift began"
                % (ls // ln, _vb_rise[1]), t, False)
    _vb_left[0] = _vbat_fit()

def _rtc_mem():
    """RTC memory up to a NUL as [the boot-fail count's line, the rest after
    its line break, b"" without]: main.py and gps_boot read the count up to
    it and keep the rest. Raises without RTC memory."""
    m = L.machine.RTC().memory().split(b"\x00", 1)[0].split(b"\n", 1)
    return m if len(m) == 2 else [m[0], b""]

def _rtc_write(n=None, t=None):
    """RTC memory: the boot-fail count n (None: the one there kept), then t
    (bytes) after its line (None: what is there kept; b"": nothing after
    it). Raises without RTC memory."""
    m = _rtc_mem()
    c = m[0] if n is None else b"%d" % n
    t = m[1] if t is None else t
    L.machine.RTC().memory(c + b"\n" + t if t else c)

def _rtc_tail(tag, n):
    """The n whole numbers (none under 0) after tag on RTC memory's line
    after the boot-fail count's, or None (none, not its form, no RTC
    memory)."""
    try:
        f = _rtc_mem()[1].split()
        if len(f) == n + 1 and f[0] == tag:
            r = tuple(int(x) for x in f[1:])
            if min(r) >= 0:
                return r
    except Exception:
        pass
    return None

def _vb_rtc():
    """The cutoff's state in RTC memory, the line after the boot-fail
    count's (_vbat_sleep writes it; RTC memory is kept through deep sleep
    and resets, not a power-off): (cutoff mV, mV at the cut, low wakes
    since, s of the sleep it woke from, mV of the last low wake or 0), or
    None (none, not its form, no RTC memory). A sixth number is _vb_bo's."""
    r = _rtc_tail(b"vbat", 5) or _rtc_tail(b"vbat", 6)
    return r[:5] if r and r[0] and r[3] else None

def _vb_bo():
    """The brownout boots _vbat_boot slept at since the last full boot
    (_vbat_sleep: the sixth number on the cutoff's line, written only when
    not 0; _diag_boot says it), 0 without."""
    r = _rtc_tail(b"vbat", 6)
    return r[5] if r else 0

def _vb_chg_store():
    """_vb_chg into RTC memory after the boot-fail count's line ("chg
    <mV>"), or taken off (None): a reset while it runs (an OTA install, a
    memory reboot, a crash, the watchdog) is no power-on, and its boot's
    two measurements on a steady charge rise no VBAT_BOOT_RISE: it slept on
    the charger, the first wake's line the full resume (half an hour at
    least, the installed build asleep before its first check). _vbat_boot
    reads it (_vb_chg_load). Without it a brownout's boot that went on
    ("bo <mV>", _vb_bo_go: none has one) until its run held BOOT_OK_MS.
    Never raises."""
    try:
        _rtc_write(t=b"chg %d" % _vb_chg[0] if _vb_chg[0] is not None
                   else b"" if _vb_bo_go[0] is None else b"bo %d" % _vb_bo_go[0])
    except Exception:
        pass

def _vb_chg_load():
    """The charging start a reset kept (_vb_chg_store), mV, or None (none,
    not its form, no RTC memory)."""
    r = _rtc_tail(b"chg", 1)
    return r[0] if r and r[0] else None

def _vbat_sleep(r, bo=0):
    """The cutoff's state r into RTC memory (_vb_rtc: the wake reads it;
    bo brownout boots slept at, _vb_bo, after it when not 0),
    the GNSS's rail off (Vext: the receiver, its LNA, the TFT), held so
    through the sleep (the import keeps it off on the wake and on a
    brownout's boot, _dark; run() turns it on once _vbat_boot let the
    board boot), then deep sleep for r's s: the
    wake is a boot (cause DEEPSLEEP, _vbat_boot). Never returns on the
    board."""
    try:
        _rtc_write(t=b"vbat %d %d %d %d %d" % r + (b" %d" % bo if bo else b""))
    except Exception:
        pass
    try:
        L.Pin(L.HELTEC_VEXT, L.Pin.OUT, value=0, hold=True)
    except Exception:
        pass
    L.machine.deepsleep(r[3] * 1000)

def _usb_host():
    """A USB host on the socket: the SOF frame number (USB_FRAME_REG) moved
    over USB_FRAME_GAP ms. False when it did not (a wall charger, a
    suspended host, none), None where it cannot be read (not an ESP32-S3,
    no machine.mem32: a host's tests)."""
    m = getattr(L.machine, "mem32", None)
    if m is None or not L._USB_SOF:
        return None
    try:
        a = m[L.USB_FRAME_REG] & 0x7FF
        L.time.sleep_ms(L.USB_FRAME_GAP)
        return m[L.USB_FRAME_REG] & 0x7FF != a
    except Exception:
        return None

def _vb_over(v, c):
    """Whether v V is more than VBAT_BOOT_RISE over c mV (the charger: the
    boot's rise, its start kept in _vb_chg); False when c is None."""
    return c is not None and _mv(v) - c > _mv(L.VBAT_BOOT_RISE)

def _vbat_kept(v):
    """Why the cutoff does not sleep at v V under the line, or None:
    "charging", the cell still over the boot's first measurement +
    VBAT_BOOT_RISE after that rise let it start (_vb_chg, a lift wake's
    last low wake; until the cell read the cutoff + VBAT_BOOT_RISE on the
    battery, _vbat), or "on USB", a host's SOFs (_usb_host)."""
    if _vb_over(v, _vb_chg[0]):
        return "charging"
    if _usb_host():
        return "on USB"
    return None

def _vbat_sign(t, ms=None, pct=100):
    """The empty battery on the TFT (gps_tft.empty), at pct per cent light
    for ms (VBAT_SIGN), then dark: t the running display, or None to start
    one (a power-on or a reset's boot, before it: Vext is on). Never
    raises: no TFT, an old gps_tft, a dead bus sleep all the same, the
    failure printed and a diag line a kind (the sign gone without a word
    otherwise)."""
    try:
        if t is None:
            import gps_tft as t
            t.start(0, L.HELTEC_TFT_BL)    # (dark until drawn: its random RAM)
        t.empty()
        t.light(pct)
        L.feed()
        L.time.sleep_ms(L.VBAT_SIGN if ms is None else ms)
        t.off()
    except Exception as e:
        try:
            print("tft sign", repr(e))
            L._bug_once("bug tft sign %s" % repr(e)[:60], ("tft sign", type(e)))
        except Exception:
            pass

def _vbat_cut(v):
    """The battery is empty while running: the open track flushed and
    closed (it uploads after the charge), a status line (_diag_final: the
    next boot's prev_up, as every deliberate reset), one diag line, the
    radio off, the empty battery on the TFT while it runs (_vbat_sign),
    then _vbat_sleep for VBAT_WAKE, the cutoff and v kept. What a stay
    still being proven holds is let go first, as HOLD_RELEASE lets it go
    (at home the drift near the last fix dropped, the rest written): the
    run ends here and no stay proves it, and the close kept it in RAM for
    the sleep, the end of a trip with it (27 s of a drive's last window,
    simulated). A close that failed (False, or what it raised) is in that
    line with the batch's lines the sleep loses (the write's own error
    line, one per WERR_EVERY, need not be there, and says nothing of the
    sleep); it raises nothing: the board sleeps all the same. A drop at
    home that raised (_hold_drop, _still_held: a line it cannot read) is
    in that line too (`hold release failed`), the hold let go all the same:
    the rest is written. The time left's lines _vb_say kept go first
    (_diag_final)."""
    rel = None
    sl = L.log.get("still")                # (None: no log yet, nothing held)
    if sl is not None and not sl["active"]:
        try:
            if sl["last_home"] and L._wf.at_home():
                L._hold_drop(sl, L._still_held(sl))
        except Exception as e:
            rel = e
        sl.update(win_at=None, prev=None, hold_tc=None)
    try:
        ok = L._close_file()
    except Exception as e:
        ok = e
    n = len(L.log.get("batch") or ())     # (RAM: gone asleep)
    L._diag_final()                        # (_vb_say's kept lines first)
    L._diag_write("battery empty %.2f V, sleeping%s%s%s" % (
        v, "" if rel is None else ", hold release failed %r" % (rel,),
        "" if ok is True else ", close failed" + (
            "" if ok is False else " %r" % (ok,)),
        ", %d lines lost" % n if n else ""))
    try:
        L._wf.wifi_stop()
    except Exception:
        pass
    if L._tft is not None:
        _vbat_sign(L._tft)
    _vbat_sleep((_mv(L.VBAT_CUTOFF), _mv(v), 0, L.VBAT_WAKE, 0))

def _vbat_boot(woke, r):
    """At boot, first (run(): right after the watchdog, before any other
    init or flash access): VBAT_AGAIN measurements VBAT_BOOT_GAP ms apart,
    all on the battery (spread up to VBAT_SWING: never USB without one) and
    under the line, sleep again (_vbat_sleep). A boot's line is VBAT_CUTOFF
    (run() read .env for it); under it one diag line and the empty battery
    on the TFT (_vbat_sign: VBAT_SIGN_BOOT, dim). A brownout's (a power-on
    _brownout finds one; the import kept the GNSS's rail off, _dark) whose
    first measurement on the battery is under VBAT_BO_KNEE (or the cutoff,
    when higher), or that follows one that went on before its run held
    BOOT_OK_MS (_vb_bo_go, in RTC memory), is a wake's first: the cell
    rests back up off the load that browned it out, a run over the cutoff
    browned out again before the running cutoff's measurements, writing;
    under it nothing written, no sign, its failed read kept (_vb_bug; the
    load and the write could brown it out again, each boot a line), the
    brownouts counted in RTC memory (_vb_bo: the full boot's line says
    them). At the knee or over it is a power-on's (a glitch, not the cell:
    it slept with its charge left), its first measurement kept (_vb_bo_go:
    run() marks it in RTC memory). A wake
    from the cutoff's sleep (cause DEEPSLEEP) takes the cutoff from RTC
    memory (_vb_rtc: .env not read, nothing written; without it .env's):
    its line is that + VBAT_RESUME, at most VBAT_RESUME_MAX (under a full
    cell at rest), and at most VBAT_WAKE_LIFT over the last low wake's
    reading (the charger under the line: both read at rest, the GNSS off),
    that one never under the cutoff + VBAT_BOOT_RISE (under the running
    cutoff's line it was cut seconds on), and the last low wake's reading
    then kept for the running cutoff (_vb_chg: charging while over it).
    Still low, the wake is counted and its reading kept, the next sleep
    twice the last, VBAT_WAKE_MAX at most. One measurement over the line,
    or none (no ADC; VBAT_AGAIN failed reads in a row), boots (a reset's
    charging start kept), and so do VBAT_AGAIN in a row over VBAT_SWING
    (USB without a battery): one failed read, or one such, is measured
    again VBAT_BOOT_GAP on, as the running cutoff lets one go (_vbat; it
    booted, the charging start dropped, a wake's state with the running
    cutoff's first sleep). A wake's failed read is not written (_vb_bug:
    run() says it once it boots), nor a brownout's. Under it, it boots too
    on a power-on
    whose last measurement rose VBAT_BOOT_RISE over its first (the
    charger: _vb_chg keeps the first for the running cutoff), not a
    brownout's (_brownout: the cell rests back up off the load, and the
    boot browned out again), nor a reset's (it goes by the start kept
    alone), and on a USB host's SOFs (_usb_host, after the measurements: a
    second and more into the boot, a host's enumeration of a woken board
    is done by then, estimated). A reset that is neither a power-on nor a
    wake (an OTA install, a memory reboot, a crash, the watchdog) takes
    the charging start the run before kept (_vb_chg_load) as a rise's
    first: the cell more than VBAT_BOOT_RISE over it starts, it kept. -> the diag line of
    such a start, said by run() (a wake writes nothing first), or None.
    woke and r as run() read them (_woke, _vb_rtc: .env read when r is
    None)."""
    _vb_chg[0] = None
    pwr = not woke and L._cause() == getattr(L.machine, "PWRON_RESET", 1)
    bo = pwr and L._brownout()
    _vb_bo_go[0] = 0 if bo else None
    c = None if woke or pwr else _vb_chg_load()
    cut = _mv(L.VBAT_CUTOFF) if r is None else r[0]
    if not cut:
        return None
    again = bo and _rtc_tail(b"bo", 1) is not None
    lim = top = cut
    if woke:
        lim = top = min(cut + _mv(L.VBAT_RESUME), _mv(L.VBAT_RESUME_MAX))
        if r is not None and r[4]:
            lim = min(lim, max(r[4] + _mv(L.VBAT_WAKE_LIFT),
                               cut + _mv(L.VBAT_BOOT_RISE)))
    v = v0 = None
    n = f = s = 0                        # measurements, failed reads and
    while n < L.VBAT_AGAIN:                # ones over VBAT_SWING in a row
        if n or f or s:
            L.time.sleep_ms(L.VBAT_BOOT_GAP)
            L.feed()
        e = _vb_err[0]
        x, w = _vbat_read(not (woke or bo))
        if x is None:
            f += 1
            if _vb_err[0] == e or f >= L.VBAT_AGAIN:   # (no ADC: a host's)
                _vb_chg[0] = c           # (a reset's start kept)
                return None
            continue
        f = 0
        if w > L.VBAT_SWING:               # (USB without a battery: again)
            s += 1
            if s >= L.VBAT_AGAIN:
                return None
            continue
        s = 0
        if bo and v0 is None:
            _vb_bo_go[0] = _mv(x)
            if again or _mv(x) < max(cut, _mv(L.VBAT_BO_KNEE)):
                lim = top = min(cut + _mv(L.VBAT_RESUME), _mv(L.VBAT_RESUME_MAX))
        if _mv(x) >= lim:
            if _mv(x) < top:
                _vb_chg[0] = r[4]        # (the lift: the charger)
            elif _vb_over(x, c):
                _vb_chg[0] = c           # (still charging: kept)
            return None
        if v0 is None:
            v0 = x
        v = x
        n += 1
    if _vb_over(v, c):
        _vb_chg[0] = c
        return ("battery empty %.2f V at boot, charging since %.2f V, not sleeping"
                % (v, c / 1000))
    if pwr and not bo and _vb_over(v, _mv(v0)):
        _vb_chg[0] = _mv(v0)
        return "battery empty %.2f -> %.2f V at boot, charging, not sleeping" % (v0, v)
    if _usb_host():
        return "battery empty %.2f V at boot, on USB, not sleeping" % v
    if r is None:
        r = (cut, _mv(v), 0, L.VBAT_WAKE, 0)
        if not woke and not bo:
            L._diag_write("battery empty %.2f V at boot, sleeping" % v)
            _vbat_sign(None, L.VBAT_SIGN_BOOT, L.TFT_LIGHT)
    if woke:
        r = (r[0], r[1], r[2] + 1, min(r[3] * 2, L.VBAT_WAKE_MAX), _mv(v))
    _vbat_sleep(r, _vb_bo() + (1 if bo else 0))
    return None

def _boot_env(said):
    """.env read at boot, the settings the battery check and the diag
    need first (DIAG, VBAT_CUTOFF), its lines and their refusals into
    said."""
    env = L.load_env(L.ENV_FILE, said)
    L._diag_env(env, said)                 # (first: the other readers' .env
    _vbat_env(env, said)                 # mistakes go to the diag, _env_refused)
    return env

def _vbat_env(env, said=None):
    """VBAT_CUTOFF=<V> in .env: 0 turns the cutoff off, otherwise
    VBAT_CUT_RANGE; anything else keeps the default (the refusal into said
    when given, _env_refused)."""
    v = L._plain(env.get("VBAT_CUTOFF"))
    if not v:
        return
    try:
        n = float(v)
    except ValueError:
        n = -1.0
    if n == 0:
        L.VBAT_CUTOFF = 0
    elif L.VBAT_CUT_RANGE[0] <= n <= L.VBAT_CUT_RANGE[1]:
        L.VBAT_CUTOFF = n
    else:
        L._env_refused("VBAT_CUTOFF", "not 0 or %.1f-%.1f V" % L.VBAT_CUT_RANGE,
                     "%.2f V" % L.VBAT_CUTOFF if L.VBAT_CUTOFF else "off", said)

def _vbat_left():
    """About how long the battery lasts, s (_vbat_fit at the last sample),
    or None."""
    return _vb_left[0]

def _vbat_fit():
    """The least-squares slope of the samples (VBAT_HIST, the last 30 min)
    carried down to 0 %, s, a minute at least. None until they span
    VBAT_SPAN and the fit falls VBAT_DROP points over them (on the charger,
    or too short to tell), at 99 % and up (the charger's lift), and for
    VBAT_RISE_HOLD after the charger lifted it (_vb_rise: on USB a top-up
    94 -> 99 % fell back to 96 % over 30 min, read as ~15 h left while it
    drew 0.13 % an hour, 2026-11-23), until it falls under where it was
    before the lift."""
    h = _vb_hist
    n = len(h)
    if n < 2 or h[-1][0] - h[0][0] < L.VBAT_SPAN or h[-1][1] >= 99:
        return None
    if _vb_rise[0] is not None:          # (_vb_sample ends it at its age)
        return None
    mt = sum(t for t, _ in h) / n
    mp = sum(p for _, p in h) / n
    sxx = sum((t - mt) ** 2 for t, _ in h)
    k = sum((t - mt) * (p - mp) for t, p in h) / sxx   # %/s
    if -k * (h[-1][0] - h[0][0]) < L.VBAT_DROP:
        return None
    return max(60, int(max(0, mp + k * (h[-1][0] - mt)) / -k))

def _left_text(secs):
    """'~45 min', '~2 h 10 min' (to 10 min from an hour), no-break spaces
    (a phone broke the line inside it)."""
    m = (secs + 30) // 60
    if m < 60:
        return "~%d\u00a0min" % m
    m = (m + 5) // 10 * 10
    return "~%d\u00a0h\u00a0%02d\u00a0min" % (m // 60, m % 60)

def _vbat_now():
    """What is left of the battery, %, or None without one (or an ADC)."""
    v, w = _vbat()
    return None if v is None or w is None or w > L.VBAT_SWING else _vbat_pct(v)

def _tft_bat():
    """The display's battery: (per cent, about how long it lasts: "2 óra"
    (rounded), "45 p" under an hour, None until _vbat_left knows), or None
    without one."""
    p = _vbat_now()
    if p is None:
        return None
    s = _vbat_left()
    if s is not None:
        s = "%d óra" % ((s + 1800) // 3600) if s >= 3570 else "%d p" % max(1, (s + 30) // 60)
    return p, s

def _battery(v, w, left=None):
    """The page's text: "76 % (3.95 V)", with the time left "76 % (3.95
    V), ~2 h 10 min left", "none, on USB" (the charger's swing without a
    battery), None without a measurement."""
    return None if v is None or w is None else (
        "none, on USB" if w > L.VBAT_SWING
        else "%d %% (%.2f V)%s" % (_vbat_pct(v), v, "" if left is None
                                   else ", %s left" % _left_text(left)))

