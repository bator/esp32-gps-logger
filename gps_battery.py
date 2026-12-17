"""The battery: the cell's voltage through the Heltec's divider (HELTEC_VBAT),
its per cent and time left, the battery lines in the diag, the cutoff's
deep sleep and the wake/brownout checks at boot, the RTC memory they keep;
and the idle sleep (_sl_*: a stay's hour or the USER button held, woken by
that button or the reset button, the gap's anchor points after the wake).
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

def _run_end():
    """The run ends in a deep sleep (_vbat_cut, _sl_go): what a stay still
    being proven holds let go as HOLD_RELEASE lets it go (at home the drift
    near the last fix dropped, the rest written), the open track flushed
    and closed (it uploads after the wake), then a status line
    (_diag_final: the next boot's prev_up). -> what the sleep's diag line
    adds: a drop that raised (`hold release failed`), a close that failed
    (False, or what it raised) with the batch's lines the sleep loses, ""
    when all went. Raises nothing."""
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
    return "%s%s%s" % (
        "" if rel is None else ", hold release failed %r" % (rel,),
        "" if ok is True else ", close failed" + (
            "" if ok is False else " %r" % (ok,)),
        ", %d lines lost" % n if n else "")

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
    L._diag_write("battery empty %.2f V, sleeping%s" % (v, _run_end()))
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


# --- The idle sleep ------------------------------------------------------------
# After SLEEP_AFTER s of a stay, or the USER button held SLEEP_HOLD ms: deep
# sleep until the USER button (ext0: GPIO0 low) or the reset button (EN: a
# power-on). Its start (the UTC time, the place) goes into SLEEP_FILE; the
# wake fills the gap with an anchor point every SLEEP_GHOST s at that place,
# in a track file of its own, once a fix or NTP tells the time (sleep_tick).

_sl_st = [None, None, False, None]       # Stamp the stay began (for the sleep),
                                         # Stamp the upload wait began, "on
                                         # USB" said, Mark of the last look
_sl_p = [None, None, False]              # Marks: the button down since, read
                                         # last; a hold refused (stuck, not
                                         # now): the next counts after a release
_sl_pin = [None]                         # the USER button without a display
_sl_rec = [None]                         # the gap still to fill: (UTC s since
                                         # 2020 or -1, lat, lon (None: none),
                                         # board clock s or -1, why)
_sl_est = [None]                         # UTC s of the wake by the board clock
_sl_try = [None]                         # Stamp of a fill that failed
_sl_t0 = [None]                          # Stamp of the boot (_sl_boot)
_sl_base = [None]                        # (lat, lon, UTC at uptime 0 or None):
                                         # the last known place (SLEEP_PLACE)
_sl_seen = [None]                        # Stamp of the last look at it awake
SLEEP_NOTE = 60                          # s between those looks
_sl_dirty = [False]                      # SLEEP_PLACE's last write failed
SLEEP_NO_CLOCK = 9999999999              # the board clock's field of a place
                                         # with no time (older firmware reads
                                         # it as a clock gone back: refused)
SLEEP_CHECK = 5000                       # ms between the stay's looks (pending()
                                         # lists the flash)


def _open(path, mode):
    """open(), or the logger's own one where a test set it (gl.open)."""
    return getattr(L, "open", open)(path, mode)

def _sl_env(env):
    """SLEEP_AFTER=<0-SLEEP_AFTER_MAX> s of a stay before the idle sleep,
    0: never (the button's SLEEP_HOLD still sleeps); anything else keeps
    the default."""
    v = L._plain(env.get("SLEEP_AFTER"))
    if not v:
        return
    try:
        n = int(v)
    except ValueError:
        n = -1
    if 0 <= n <= L.SLEEP_AFTER_MAX:
        L.SLEEP_AFTER = n
    else:
        L._env_refused("SLEEP_AFTER", "not 0-%d s" % L.SLEEP_AFTER_MAX,
                       L.SLEEP_AFTER)

def _sl_rtc_s():
    """The board clock in seconds since 2020, or None (not set: before
    2020, no RTC)."""
    try:
        t = L.machine.RTC().datetime()
        if t[0] < 2020:
            return None
        return ((L._days(t[0], t[1], t[2]) - L.EPOCH_DAYS) * 86400
                + t[4] * 3600 + t[5] * 60 + t[6])
    except Exception:
        return None

def _sl_load():
    """SLEEP_FILE's gap (_sl_rec's form), or None: none there; one not of
    its form is taken off."""
    try:
        with _open(L.SLEEP_FILE, "r") as f:
            w = f.read(200).split()
    except OSError:
        return None
    try:
        lat = None if w[1] == "-" else float(w[1])
        lon = None if w[2] == "-" else float(w[2])
        if lat is not None and not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError
        return int(w[0]), lat, lon, int(w[3]), w[4]
    except (ValueError, IndexError, TypeError):
        _sl_drop()
        return None

def _sl_drop():
    _sl_rec[0] = _sl_est[0] = None
    try:
        L.os.remove(L.SLEEP_FILE)
    except OSError:
        pass

def _sl_boot(idle, saved=False):
    """At boot: a gap SLEEP_FILE kept (the idle sleep's) is to be filled
    (_sl_ghosts, from sleep_tick). idle: the wake from that sleep (its
    mark in RTC memory, cause DEEPSLEEP: the USER button), whose board
    clock ran on through it: the wake's UTC by it kept (_sl_est) for when
    no fix tells the time in SLEEP_CLOCK_WAIT, if this sleep saved the
    GPS-set board clock. Otherwise a power-on
    (the reset button, or the cell empty and charged) or another reset:
    the board clock starts again, the time waits for a fix. One
    diag line. Never raises."""
    _sl_st[:] = [None, None, False, None]
    _sl_p[:] = [None, None, False]
    _sl_est[0] = None
    _sl_t0[0] = L._stamp()
    _sl_seen[0] = None
    k = _sl_base[0] = _sl_place()        # (now: no NTP has set the clock yet)
    if k is not None and k[2] is None and not _sl_keep(k[:2], -1):
        _sl_off()                        # (no time the clock cannot vouch for)
    try:
        r = _sl_rec[0] = _sl_load()
        if r is None:
            return
        how = "button" if idle else (
            "reset" if L._cause() == getattr(L.machine, "PWRON_RESET", 1)
            else "boot %s" % L._cause())
        if idle and saved and r[3] >= 0:
            t = _sl_rtc_s()
            e = None if t is None or r[0] < 0 else r[0] + t - r[3] - L._stamp()
            if e is not None and e > r[0]:
                _sl_est[0] = e
                if r[1] is not None:     # (the latest sleep's: over the file)
                    _sl_base[0] = (r[1], r[2], e)
        L._diag_write("sleep woke: %s%s" % (
            how, "" if _sl_est[0] is None
            else ", %s asleep by the board clock" % L._hms(_sl_est[0] - r[0])))
    except Exception as e:
        L._bug_once("bug sleep boot %s" % repr(e)[:60], ("sleep boot", type(e)))

def _sl_ghosts(r, end, src, drop=True):
    """The gap of r (_sl_rec) up to end (UTC s since 2020: the wake) as a
    track file of anchor points every SLEEP_GHOST s from its start (not at
    it: the stay's own points are there), SLEEP_GHOST_MAX of it at most,
    "lat,lon,,,time" as _still_heartbeat writes them: a .trk named after
    the first (the next second while one of that name is there), written
    as .tmp and renamed, so the upload never takes half of it. None for a
    gap without a start time or a place, or under SLEEP_GHOST. Then
    SLEEP_FILE goes, a diag line says it. A write that failed (a full
    flash: MIN_FREE kept) raises: the gap is kept, sleep_tick tries again."""
    s0, lat, lon = r[0], r[1], r[2]
    g = L.SLEEP_GHOST
    n = 0
    if s0 >= 0 and lat is not None and end > s0:
        n = (min(end, s0 + L.SLEEP_GHOST_MAX) - s0 - 1) // g
    if n > 0:
        fr = L.free()
        if fr is not None and fr < L.MIN_FREE + 48 * n + 1024:
            raise OSError(28, "no room for the sleep's %d points" % n)
        try:
            L.os.mkdir(L.LOG_DIR)
        except OSError:
            pass
        t1 = s0 + g
        name = L._tcn(L._stamp_s(t1)[1])
        for i in range(60):
            p = L.LOG_DIR + "/" + name
            if L._size_or_gone(p + ".trk") is None and \
                    L._size_or_gone(p + L.TRB) is None:
                break
            name = L._tcn(L._stamp_s(t1 + i + 1)[1])
        tmp = p + ".trk.tmp"
        c = "%.6f,%.6f,,," % (lat, lon)
        with _open(tmp, "w") as f:
            f.write("#TRK1\n")
            for k in range(n):
                f.write(c + L._stamp_s(t1 + k * g)[1] + "\n")
                if k % 100 == 99:
                    L.feed()
            f.write(L.FOOTER)
        L.os.rename(tmp, p + ".trk")
        L.up["left"] += n                # (up_reset counted the files before)
    L._diag_write("sleep gap %s %s: %d points (%s)" % (
        "-" if s0 < 0 else L._stamp_s(s0)[0],
        "-" if end is None or s0 < 0 else L._hms(max(0, end - s0)), n, src)
        + ("" if lat is not None else ", no place"))
    if drop:
        _sl_drop()

def _sl_ghost_tick():
    """The gap's end, once known: the wake's UTC by a fix's clock
    (its time now less the uptime), else after SLEEP_CLOCK_WAIT by the
    board clock (_sl_est: a wake from the idle sleep only)."""
    r = _sl_rec[0]
    if r is None or L._recent_s(_sl_try[0], 60):
        return
    c = L.log.get("clock")
    src = "gps"
    if c is not None:
        end = L._utc_s(c) - L._stamp()
    elif _sl_est[0] is not None and L._age_s(_sl_t0[0]) >= L.SLEEP_CLOCK_WAIT:
        end, src = _sl_est[0], "board clock"
    else:
        return
    try:
        _sl_ghosts(r, end, src)
    except Exception as e:               # (kept: again in a minute)
        _sl_try[0] = L._stamp()
        L._bug_once("bug sleep gap %s" % repr(e)[:60], ("sleep gap", type(e)))

def _sl_note():
    """SLEEP_PLACE kept at the last recorded place while awake: a reset or a
    power cut runs no sleep's save, and the next sleep without a fix starts
    from it. A look every SLEEP_NOTE s, written only past STILL_RADIUS from
    the kept one (or when that one has no time). Never raises."""
    if L._recent_s(_sl_seen[0], SLEEP_NOTE):
        return
    c = L.log.get("clock")
    sl = L.log.get("still") or {}
    pos = (sl.get("anchor") if sl.get("active") else None) or L.log.get("prev")
    if c is None or pos is None:
        return
    _sl_seen[0] = L._stamp()
    k = _sl_base[0]
    if (not _sl_dirty[0] and k is not None and k[2] is not None
            and L._dist(k[0], k[1], pos[0], pos[1]) <= L.STILL_RADIUS):
        return
    s0 = L._utc_s(c)
    _sl_base[0] = (pos[0], pos[1], s0 - L._stamp())
    _sl_keep(pos, s0)

def _sl_pressed():
    """The USER button is down (the display's pin, or one of its own
    without a display). Never raises."""
    try:
        t = L._tft
        if t is not None:
            return t.pressed()
        p = _sl_pin[0]
        if p is None:
            p = _sl_pin[0] = L.Pin(L.HELTEC_USER, L.Pin.IN, L.Pin.PULL_UP)
        return not p.value()
    except Exception:
        return False

def _sl_still():
    """Require a stay without recent departure evidence for automatic sleep."""
    sl = L.log["still"]
    recent = L._recent_s(sl["last_at"], L.STILL_GAP // 1000)
    if sl["active"]:
        # The heartbeat already checks for a way out, including receding
        # fixes before STILL_EXIT. An old fix gap alone is not movement.
        return not ((recent and L._beat_held(sl, capped=False))
                    or L._recent_s(sl["far_at"], L.STILL_BACK // 1000)
                    or L._recent_s(sl["veto_at"], L.STILL_HOME_HOLD // 1000))
    now = L.time.ticks_ms()
    return (L._wf.at_home() and not recent
            and not (L.has_fix(now) and L._usable(now)))

def _sl_busy():
    """Why the board must not sleep now, or None: the boot not proven yet
    (BOOT_OK_MS), an update pending its health check (a deep sleep's wake
    is a reset: the bootloader rolls a pending image back) or being
    fetched."""
    if not L._boot_ok_done:
        return "booting"
    o = L.ota
    if o.get("pend") is not None and not o.get("confirmed"):
        return "update pending"
    if o.get("state") in ("checking", "downloading"):
        return "update"
    return None

def sleep_tick(now):
    """The gap of a sleep before filled once its end is known
    (_sl_ghost_tick). The USER button held SLEEP_HOLD ms (read on each
    pass, its last read under a second before: a pass that blocked, a POST,
    starts the count again) sleeps (_sl_go); refused, the next hold counts
    once it was let go (a stuck button: one line, not one every
    SLEEP_HOLD + SLEEP_RELEASE). Every SLEEP_CHECK: a stay
    SLEEP_AFTER s old sleeps (not on a USB host's SOFs, a computer: said
    once a stay), on WiFi first the track closed and what waits for upload
    sent, SLEEP_UP_WAIT s at most."""
    _sl_ghost_tick()
    _sl_note()
    p = _sl_p
    if _sl_pressed():
        if p[2]:
            return
        if p[0] is None or p[1] is None or L._age(now, p[1]) > 1000:
            p[0] = now
        p[1] = now
        if L._age(now, p[0]) >= L.SLEEP_HOLD:
            p[0] = p[1] = None
            p[2] = True                  # (back: the sleep refused)
            _sl_go("button")
        return
    p[0] = p[1] = None
    p[2] = False
    s = _sl_st
    if not L.SLEEP_AFTER or L._recent(now, s[3], SLEEP_CHECK):
        return
    s[3] = now
    if not _sl_still():
        s[0] = s[1] = None
        s[2] = False
        return
    if s[0] is None:
        s[0] = L._stamp()
        return
    if L._age_s(s[0]) < L.SLEEP_AFTER or _sl_busy() is not None:
        return
    if _usb_host():
        if not s[2]:
            s[2] = True
            L._diag_write("sleep kept: on USB")
        return
    if L._wf.wifi["state"] == "connected":
        if s[1] is None:
            if L.log["file"] is not None or L.pending():
                s[1] = L._stamp()
                L._close_file()
                return
        elif L._age_s(s[1]) < L.SLEEP_UP_WAIT and L.pending():
            return
    _sl_go("idle")

def _sl_wake_src():
    """The USER button (GPIO0, low when pressed) wakes the deep sleep:
    ext0, whose pad the RTC keeps on. Raises when it cannot be (no esp32
    module: a host's tests)."""
    e = L.esp32
    e.wake_on_ext0(L.Pin(L.HELTEC_USER, L.Pin.IN, L.Pin.PULL_UP),
                   e.WAKEUP_ALL_LOW)

def _sl_lora():
    """The SX1262 (on the board, never used: ~0.6 mA in the standby it
    powers up in) to its cold sleep (SetSleep 0x84 0x00, 160 nA) over a
    SoftSPI, BUSY waited for 20 ms at most, NSS then held high through the
    deep sleep (its falling edge would wake it). -> whether it went; never
    raises. Not measured on the board."""
    try:
        nss, sck, mosi, miso, busy = L.HELTEC_LORA
        cs = L.Pin(nss, L.Pin.OUT, value=1)
        b = L.Pin(busy, L.Pin.IN)
        spi = L.machine.SoftSPI(baudrate=1000000, polarity=0, phase=0,
                                sck=L.Pin(sck), mosi=L.Pin(mosi),
                                miso=L.Pin(miso))
        t = L.time.ticks_ms()
        while b.value() and L.time.ticks_diff(L.time.ticks_ms(), t) < 20:
            L.time.sleep_ms(1)
        cs(0)
        spi.write(b"\x84\x00")
        cs(1)
        L.Pin(nss, L.Pin.OUT, value=1, hold=True)
        return True
    except Exception:
        return False

def _sl_save(why):
    """The gap's start (now, the last time awake) into SLEEP_FILE: UTC by a
    fix (-1 without), the stay's anchor (else the last point; "-" without),
    the board clock if GPS set it (-1 otherwise) and why. Without a fix
    this boot, the last sleep's place, its time run on from there
    (_sl_base). A gap not filled yet whose wake is known (a fix's clock,
    else the board clock) is filled first, its record standing until the
    new one replaces it; one without is kept: the next one's fill starts
    from it. SLEEP_PLACE becomes this sleep's place. -> the line, or
    None."""
    c = L.log.get("clock")
    filled = _sl_rec[0] is not None
    if filled:
        end = _sl_est[0] if c is None else L._utc_s(c) - L._stamp()
        if end is None:
            return None
        _sl_ghosts(_sl_rec[0], end, "board clock" if c is None else "gps",
                   drop=False)
    s0 = L._utc_s(c) if c is not None else -1
    sl = L.log.get("still") or {}
    pos = (sl.get("anchor") if sl.get("active") else None) or L.log.get("prev")
    rtc = (_sl_rtc_s() if c is not None and L._rtc_set[0]
           and L._rtc_ntp[0] is None else None)
    k = _sl_base[0]
    if k is not None and (pos is None or s0 < 0):
        pos = pos or k[:2]
        if s0 < 0 and k[2] is not None:
            s0, rtc = k[2] + L._stamp(), _sl_rtc_s()
    line = "%d %s %s %d %s\n" % (
        s0, "-" if pos is None else "%.6f" % pos[0],
        "-" if pos is None else "%.6f" % pos[1],
        -1 if rtc is None else rtc, why)
    tmp = L.SLEEP_FILE + ".tmp"
    try:
        with _open(tmp, "w") as f:
            f.write(line)
        L.os.rename(tmp, L.SLEEP_FILE)
    except Exception:
        if filled:                       # (its points are written: never
            _sl_drop()                   # again, though this sleep's start
        raise                            # is lost with it)
    _sl_rec[0] = _sl_est[0] = None
    if not _sl_keep(pos, s0):            # (the gap is saved either way)
        _sl_off()                        # (an older sleep's place: none)
    return line

def _sl_off():
    """SLEEP_PLACE taken off. Never raises."""
    try:
        L.os.remove(L.SLEEP_PLACE)
    except OSError:
        pass

def _sl_keep(pos, s0):
    """SLEEP_PLACE anew: pos at UTC s0, against the board clock as it is now
    (only the time since counts); without s0 (-1) or a board clock the place
    alone; without pos, off. Written beside it and renamed over it: a failed
    write leaves the last complete one (_sl_dirty: _sl_note tries again).
    -> True once written. Never raises."""
    try:
        if pos is None:
            _sl_off()
        else:
            t = _sl_rtc_s()
            if s0 < 0 or t is None:
                s0, t = -1, SLEEP_NO_CLOCK
            tmp = L.SLEEP_PLACE + ".tmp"
            with _open(tmp, "w") as f:
                f.write("%.6f %.6f %d %d\n" % (pos[0], pos[1], s0, t))
            L.os.rename(tmp, L.SLEEP_PLACE)
        _sl_dirty[0] = False
        return True
    except Exception as e:
        _sl_dirty[0] = True
        L._bug_once("bug sleep place %s" % repr(e)[:60],
                    ("sleep place", type(e)))
        return False

def _sl_rtc_set():
    """The board clock was set (an NTP answer, a fix): SLEEP_PLACE's pair was
    measured on the old one. Again from the base (GPS's time run on by the
    uptime), the place alone without a time, or off (also when it cannot be
    written): a step must not move the time it keeps."""
    k = _sl_base[0]
    if k is None:
        _sl_off()
    elif not _sl_keep(k[:2], -1 if k[2] is None else k[2] + L._stamp()):
        _sl_off()

def _sl_place():
    """(lat, lon, UTC at uptime 0 or None) by SLEEP_PLACE, the last known
    place, or None. Its time only where the board clock ran on since it was
    written: never after a power-on, which cleared that clock (NTP may set it
    again: never taken for UTC here)."""
    try:
        with _open(L.SLEEP_PLACE, "r") as f:
            w = f.read(100).split()
        lat, lon, s0, rtc = float(w[0]), float(w[1]), int(w[2]), int(w[3])
    except (OSError, ValueError, IndexError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    t = (None if L._cause() == getattr(L.machine, "PWRON_RESET", 1)
         else _sl_rtc_s())
    if t is None or s0 < 0 or t < rtc:
        return lat, lon, None
    return lat, lon, s0 + t - rtc - L._stamp()

def _sl_go(why):
    """Into the idle sleep (why: "idle", "button"), unless _sl_busy (a diag
    line; the stay's hour starts again). The display dark at once (what the
    button shows), then the button's release waited for (held, ext0 fires
    at once): held past SLEEP_RELEASE it is stuck, no sleep. Then the ext0
    wake (none to be had: no sleep), the run's end (_run_end), the gap's
    start (_sl_save), one diag line, the radio off, the display off, the
    mark in RTC memory (_idle_woke: the wake boots as a reset), the
    SX1262, the battery's divider and the GNSS's rail (Vext: the receiver,
    its LNA, the TFT) off and held, deep sleep with no timer. Never returns
    on the board."""
    b = _sl_busy()
    if b is not None:
        L._diag_write("sleep %s: not now, %s" % (why, b))
        _sl_st[0] = L._stamp()
        return
    t = L._tft
    if t is not None:
        try:
            t.light(0)
            L._tft_l[0] = 0              # (lit again by _tft_light if not)
        except Exception:
            pass
    t0 = L.time.ticks_ms()
    while _sl_pressed():
        L.feed()
        L.time.sleep_ms(50)
        if L._age(L.time.ticks_ms(), t0) >= L.SLEEP_RELEASE:
            L._diag_write("sleep %s: the button stays down, not sleeping" % why)
            _sl_st[0] = L._stamp()
            return
    L.time.sleep_ms(50)                  # (its bounce)
    if why == "idle" and not _sl_still():
        _sl_st[:3] = [None, None, False]
        return
    try:
        _sl_wake_src()
    except Exception as e:
        L._diag_write("sleep %s: no button wake %s, not sleeping"
                      % (why, repr(e)[:60]))
        _sl_st[0] = L._stamp()
        return
    st = _sl_st[0]
    end = _run_end()
    mark = b"idle"
    try:
        rec = _sl_save(why)
        if rec is not None:
            mark = b"idle saved"        # the RTC baseline belongs to this sleep
    except Exception as e:
        rec = "failed %r" % (e,)
    lora = _sl_lora()
    L._diag_write("sleep %s%s%s, gap %s%s" % (
        why, "" if st is None or why != "idle"
        else " after %s still" % L._hms(L._age_s(st)), end,
        "kept" if rec is None else rec.strip(),
        "" if lora else ", lora sleep failed"))
    try:
        L._wf.wifi_stop()
    except Exception:
        pass
    if t is not None:
        try:
            t.off()
        except Exception:
            pass
    try:
        _rtc_write(t=mark)
    except Exception:
        pass
    for pin in (L.HELTEC_VBAT_CTL, L.HELTEC_VEXT):
        try:
            L.Pin(pin, L.Pin.OUT, value=0, hold=True)
        except Exception:
            pass
    L.machine.deepsleep()
