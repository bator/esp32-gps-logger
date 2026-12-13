# Part 4 of the suite (tests/test_gps_logger.py runs it): see
# tests/suite/README.md. Run in the runner's namespace, in order.



_vfl_cs = (gl._diag_write, gl._wf.wifi_stop, getattr(_vb_m, "ADC", None), RTC.mem)
_vfl_cut = {}
try:
    _vb_m.ADC = _VbAdc
    gl._diag_write = lambda ln: _vfl_cut.setdefault("ev", []).append(ln)
    gl._wf.wifi_stop = lambda: None
    _vfl_cut["clean"] = _vfl_replay()
    _vfl_cut["clean_ev"] = _vfl_cut.pop("ev", [])
    _vfl_cut["noisy"] = []
    for k_ in range(8):
        _vfl_cut["noisy"].append(_vfl_replay(_vfl_random.Random(1128 + k_)))
except Exception as e_:
    _vfl_cut["bug"] = repr(e_)
    import traceback
    traceback.print_exc()
finally:
    gl._diag_write, gl._wf.wifi_stop, _a, RTC.mem = _vfl_cs
    if _a is None:
        if hasattr(_vb_m, "ADC"):
            del _vb_m.ADC
    else:
        _vb_m.ADC = _a
    _deepsleeps[:] = []
_vfl_row = dict((r_[1], s_) for s_, r_ in reversed(list(zip(_vfl_s, _vfl_rows))))
_vfl_c = _vfl_cut.get("clean") or (None, [], [], [], None)
_vfl_low1 = [m_ for m_ in _vfl_c[3] if m_[2]]   # (the second: asleep in its tick)
_vfl_ev = [ln_.split(" ", 1)[0] for ln_ in _vfl_cut.get("clean_ev", [])
           if not ln_.startswith("battery ") or ln_.startswith("battery empty")]
                                         # (the time left's own lines left out)
check("VBAT-FULL: through the ADC, vbat_tick and the running cutoff the board "
      "sleeps VBAT_CUT_GAP s after its first measurement under VBAT_CUTOFF (2.93 "
      "V at 17:58Z: 3.00 V is not under it), the 2.83 V row never read: the "
      "status line, one diag line, VBAT_WAKE; the time left known at the end; "
      "at 6.5 mV of noise at the 3.00 or 2.93 V row, never before",
      "bug" not in _vfl_cut and gl.VBAT_CUTOFF == gl.VBAT_OCV[-1] == 3.0
      and _vfl_c[0] is not None
      and len(_vfl_low1) == 1 and _vfl_low1[0][1] == 2.93
      and _vfl_row[2.93] <= _vfl_low1[0][0] < _vfl_row[2.93] + 30
      and _vfl_c[0] == _vfl_low1[0][0] + gl.VBAT_CUT_GAP < _vfl_row[2.83]
      and _vfl_ev == ["up", "battery"]
      and _vfl_cut["clean_ev"][-1] == "battery empty 2.93 V, sleeping"
      and _vfl_c[2] == [gl.VBAT_WAKE * 1000]
      and _vfl_c[4] is not None and _vfl_c[4] <= 5 * 60
      and all(n_[0] is not None and _vfl_row[3.0] <= n_[0] < _vfl_row[2.83]
              and n_[2] == [gl.VBAT_WAKE * 1000] for n_ in _vfl_cut["noisy"]),
      repr(_vfl_cut.get("bug") or (_vfl_c[0], _vfl_low1, _vfl_cut.get("clean_ev"), _vfl_c[2],
                                   _vfl_c[4], _vfl_row.get(2.93),
                                   [n_[0] for n_ in _vfl_cut["noisy"]])))
_vfl_sleep = _vfl_c[0]
_vfl_saved = (gl.uptime_s, gl._bat._vbat_now)
_vfl_up = [0]
gl.uptime_s = lambda now=None: _vfl_up[0]
_vfl_dev, _vfl_resets, _vfl_known, _vfl_err, _vfl_over = [], [], [], [], []
_vfl_ran = []                            # the rows' V up to the cutoff's sleep
try:
    _vb_reset()
    for r_ in _vfl_rows:
        s_ = int(r_[0][9:11]) * 3600 + int(r_[0][11:13]) * 60 + int(r_[0][13:15])
        if _vfl_sleep is not None and s_ >= _vfl_sleep:
            break                        # (asleep: no time left past it)
        _vfl_ran.append(r_[1])
        t_ = (s_ - (14 * 3600 + 2 * 60)) / 60.0
        _vfl_up[0] = s_
        gl._bat._vbat_now = lambda v_=r_[1]: gl._bat._vbat_pct(v_)
        n0_ = len(gl._bat._vb_hist)
        gl._bat.vbat_tick(0)
        if len(gl._bat._vb_hist) < n0_ or (n0_ > 1 and len(gl._bat._vb_hist) == 1):
            _vfl_resets.append(t_)
        if 0 <= t_ <= 235.1:
            _vfl_dev.append(abs(gl._bat._vbat_pct(r_[1]) - (100 - 100 * t_ / 235.1)))
        l_ = gl._bat._vbat_left()
        if l_ is not None and t_ >= 0:
            _vfl_known.append(t_)
            rem_ = (235.1 - t_) * 60
            if 30 <= t_ <= 200:
                _vfl_err.append((abs(l_ - rem_) / rem_, t_))
            elif 200 < t_ <= 220:
                _vfl_err.append((abs(l_ - rem_) / rem_, t_))
            elif 220 < t_ <= 235.1:
                _vfl_over.append(((l_ - rem_) / 60.0, t_))
finally:
    gl.uptime_s, gl._bat._vbat_now = _vfl_saved
    _vb_reset()
check("VBAT-FULL: the full discharge of 2026-11-28 reads in proportion to the time "
      "(within 6 points a minute, 100 % at the unplug, 0 % at 3.00 V), one new "
      "history, at the unplug, the time left known from 15 min on to the cutoff's "
      "sleep (its 2.93 V row the last), within 25 % from 1 h to 220 min (35 % from "
      "30 min), at most 2.5 min over in the last 15 min",
      len(_vfl_rows) == 239 and len(_vfl_dev) >= 230 and max(_vfl_dev) <= 6
      and _vfl_ran[-1:] == [2.93] and len(_vfl_ran) == 238
      and len(_vfl_resets) == 1 and _vfl_resets[0] <= 6
      and _vfl_known and _vfl_known[0] <= 16 and _vfl_known[-1] >= 235
      and len(_vfl_over) >= 14 and max(_vfl_over)[0] <= 2.5
      and all(e_ <= (0.25 if t_ >= 60 else 0.35) for e_, t_ in _vfl_err),
      repr((len(_vfl_rows), max(_vfl_dev) if _vfl_dev else None, _vfl_resets,
            _vfl_known[:1], _vfl_known[-1:], _vfl_ran[-2:],
            max(_vfl_err) if _vfl_err else None,
            max(_vfl_over) if _vfl_over else None)))

# VBAT-UNPLUG-HOLD: the charger's lift holds the time left back for
# VBAT_RISE_HOLD (the settling on USB is no discharge), but it held on after
# the unplug too: on 2026-11-28 (tests/vbat_charge_2026-11-28.json, on into
# tests/vbat_discharge_2026-11-28.json) the charger started at 13:53Z, the
# USB came off at ~14:01Z, and the time left would have come only at
# 14:54Z, an hour after the plug-in. On VBAT_OCV of 2026-11-28 the USB at
# rest (4.06-4.07 V) and the cell's first 4 min off the charge (4.08-4.06
# V) read 99-100 %, and the lift is no jump (99 -> 100 %, 16 mV): leaving
# 99 % starts the history at 14:06Z (as in VBAT-FULL), the time left is
# known from 14:16Z and stays known to 15:02Z. A lift under 99 % (made up:
# 3.80 -> 3.98 V, 76 -> 94 %, 10 min on the charger, off at 3.83 V) holds
# it, and the jump down off the charger ends the hold: the time left is
# known 10 min later. The real day's half sets no hold on this table (it
# passes without ff5a0e4): "top" does, a lift from 76 % to the plateau
# (3.80 -> 4.12 V, 100 %), held there, then off to 4.00 V (95 %, 5 mV a
# minute): leaving
# 99 % ends the hold, the time left known 10 min later (kept, it was gone
# for VBAT_RISE_HOLD)
with open(os.path.join(ROOT, "tests", "vbat_charge_2026-11-28.json")) as f:
    _vh_rows = json.load(f)["rows"]
with open(os.path.join(ROOT, "tests", "vbat_discharge_2026-11-28.json")) as f:
    _vh_more = [r_[:2] for r_ in json.load(f)["rows"]
                if "1415" < r_[0][9:13] <= "1502"]
_vh_saved = (gl.uptime_s, gl._bat._vbat_now)
_vh_up = [0]
gl.uptime_s = lambda now=None: _vh_up[0]
_vh = {}
try:
    _vb_reset()
    known_ = []
    for r_ in _vh_rows + _vh_more:
        hm_ = int(r_[0][9:11]) * 60 + int(r_[0][11:13])
        _vh_up[0] = hm_ * 60 + int(r_[0][13:15])
        gl._bat._vbat_now = lambda v_=r_[1]: gl._bat._vbat_pct(v_)
        gl._bat.vbat_tick(0)
        if hm_ >= 14 * 60 + 2:
            known_.append((r_[0][9:13], gl._bat._vbat_left() is not None))
    _vh["day"] = known_
    _vb_reset()
    cut_ = []
    seq_ = ([3.80 - 0.0024 * k_ for k_ in range(20)] + [3.98] * 10
            + [3.83 - 0.0024 * k_ for k_ in range(25)])
    for i_, v_ in enumerate(seq_):
        _vh_up[0] = 60 * i_
        gl._bat._vbat_now = lambda v_=round(v_, 2): gl._bat._vbat_pct(v_)
        gl._bat.vbat_tick(0)
        if i_ in (29, 30 + 10, 30 + 11, 30 + 24):
            cut_.append((gl._bat._vbat_left(), gl._bat._vb_rise[0]))
    _vh["cut"] = cut_
    _vb_reset()
    top_ = []
    seq_ = ([3.80 - 0.0024 * k_ for k_ in range(20)] + [4.12] * 10
            + [4.00 - 0.005 * k_ for k_ in range(25)])
    for i_, v_ in enumerate(seq_):
        _vh_up[0] = 60 * i_
        gl._bat._vbat_now = lambda v_=round(v_, 2): gl._bat._vbat_pct(v_)
        gl._bat.vbat_tick(0)
        if i_ in (29, 30, 30 + 11, 30 + 24):
            top_.append((gl._bat._vbat_left(), gl._bat._vb_rise[0]))
    _vh["top"] = top_
finally:
    gl.uptime_s, gl._bat._vbat_now = _vh_saved
    _vb_reset()
_vh_first = next((hm_ for hm_, k_ in _vh["day"] if k_), None)
check("VBAT-UNPLUG-HOLD: off the charger the hold after its lift ends: on 2026-11-28 "
      "the time left is known from 14 min after the unplug (not an hour after the "
      "plug-in) and stays known; a jump down off the charger under 99 % ends it, "
      "and so does leaving 99 % off the charger's plateau, the time left known "
      "10 min later",
      len(_vh_rows) == 56 and len(_vh_more) == 47 and _vh_first is not None
      and _vh_first <= "1416" and _vh["day"][-1] == ("1502", True)
      and all(k_ for hm_, k_ in _vh["day"] if hm_ >= _vh_first)
      and len(_vh["cut"]) == 4 and _vh["cut"][0] == (None, 21 * 60)
      and _vh["cut"][1] == (None, None)
      and all(l_ is not None and r_ is None for l_, r_ in _vh["cut"][2:])
      and len(_vh["top"]) == 4 and _vh["top"][0] == (None, 21 * 60)
      and _vh["top"][1] == (None, None)
      and all(l_ is not None and r_ is None for l_, r_ in _vh["top"][2:]),
      repr((_vh_first, _vh["day"][-3:], _vh["cut"], _vh["top"])))

# VBAT-RISE-LOAD: the hold after a top-up (VBAT_RISE_HOLD) came from a rise
# of 3 points, and from 40 to 20 % 3 points are 12-15 mV: a lasting 15-20 mV
# step up on the battery (less load: the display dark, the WiFi off) at 35 %
# hid the time left for an hour. In mV (VBAT_RISE_MV) it sets none, the time
# left known again once the step is out of the 30 min. A step up that does
# set it (4 x 15 mV, VBAT_RISE_MV; 60 mV, a jump) ends once the cell has
# fallen under where it was before (the measured 2.4 mV a minute there). The
# charger's lift of 2026-11-25 (tests/vbat_discharge_2026-11-25.json, 3.42 ->
# 3.60 V at 17 %, on the charger 2 mV a minute up after it, made up) still
# sets it, from its second sample, and it holds all along
with open(os.path.join(ROOT, "tests", "vbat_discharge_2026-11-25.json")) as f:
    _vr_tail = [r_[1] for r_ in json.load(f)["rows"]][-40:]
_vr_saved = (gl.uptime_s, gl._bat._vbat_now)
_vr_up = [0]
gl.uptime_s = lambda now=None: _vr_up[0]
_vr = {}


def _vr_run(seq):
    """seq's volts through vbat_tick a minute apart: [(_vb_rise[0], the
    time left)] a sample."""
    _vb_reset()
    out = []
    for i_, v_ in enumerate(seq):
        _vr_up[0] = 60000 + 60 * i_
        gl._bat._vbat_now = lambda v_=round(v_, 2): gl._bat._vbat_pct(v_)
        gl._bat.vbat_tick(0)
        out.append((gl._bat._vb_rise[0], gl._bat._vbat_left()))
    return out


try:
    for s_ in (0.015, 0.02):
        _vr[s_] = _vr_run([3.515 - 0.001 * i_ + (s_ if i_ >= 20 else 0)
                           for i_ in range(65)])
    _vr["climb"] = _vr_run([3.515 - 0.0024 * i_ + 0.015 * max(0, min(4, i_ - 19))
                            for i_ in range(70)])
    _vr["jump"] = _vr_run([3.515 - 0.0024 * i_ + (0.06 if i_ >= 20 else 0)
                           for i_ in range(70)])
    _vr["charger"] = _vr_run(_vr_tail + [3.60 + 0.002 * k_ for k_ in range(40)])
finally:
    gl.uptime_s, gl._bat._vbat_now = _vr_saved
    _vb_reset()


def _vr_end(o):
    """The sample at which the hold set in o has ended, or None."""
    on = [i_ for i_, (r_, _) in enumerate(o) if r_ is not None]
    return on[-1] + 1 if on and on[-1] + 1 < len(o) else None


_vr_ch = _vr["charger"][39:]
check("VBAT-RISE-LOAD: a lasting 15 or 20 mV step up at 35 % sets no charger's "
      "hold, the time left known again 32 min on (not an hour)",
      all(r_ is None for s_ in (0.015, 0.02) for r_, _ in _vr[s_])
      and all(_vr[s_][52][1] is not None for s_ in (0.015, 0.02)),
      repr(([(i_, x_) for i_, x_ in enumerate(_vr[0.015]) if x_[0] is not None][:2],
            [(i_, x_) for i_, x_ in enumerate(_vr[0.02]) if x_[0] is not None][:2],
            _vr[0.015][52], _vr[0.02][52])))
check("VBAT-RISE-LOAD: a step up on the battery that sets the hold (a climb of "
      "60 mV, a jump of as much) ends once the cell falls under where it was, "
      "the time left known again",
      _vr["climb"][25][0] is not None and _vr_end(_vr["climb"]) is not None
      and _vr_end(_vr["climb"]) <= 25 + 30 and _vr["climb"][-1][1] is not None
      and _vr["jump"][21][0] == 60000 + 60 * 21 and _vr_end(_vr["jump"]) is not None
      and _vr_end(_vr["jump"]) <= 21 + 30 and _vr["jump"][-1][1] is not None,
      repr((_vr["climb"][24:27], _vr_end(_vr["climb"]), _vr["climb"][-1],
            _vr["jump"][20:22], _vr_end(_vr["jump"]), _vr["jump"][-1])))
check("VBAT-RISE-LOAD: the charger's lift of 2026-11-25 (+180 mV at 17 %) holds "
      "the time left back from its second sample, all along on the charger",
      _vr_ch[0][0] is None and _vr_ch[1][0] == 60000 + 60 * 40
      and all(r_ == _vr_ch[1][0] and l_ is None for r_, l_ in _vr_ch[1:]),
      repr((_vr_ch[:3], _vr_ch[-1])))

# VBAT-SAY: the time left's state in the diag log. In the field only V and
# its spread were there: the charger's hold set or ended, a jump, one down
# let go under VBAT_KNEE, the history started again off the top or without
# a battery were all a vbat_left_s gone, the reason not written. Now a line
# each change (_vb_say), one of a kind per VBAT_SAY_GAP (the ones between
# counted into the next, "(+N more)"), so the flash is written rarely: a
# whole measured discharge (2026-11-28, 235 min) writes 3 lines, the charge
# day of 2026-11-28 (plug-in, top, unplug) a few. One that turns the hold
# from what the last line said is always written: a top-up of 6 min had its
# unplug ("jump" as the plug-in) only counted, the log's last word "time
# left held" with the hold ended. One counted with none of its kind after it
# is said once its gap is over, the ones kept before a line said first: it
# was never said (the discharge's last knee, 3.00 V; no battery again 5 min
# after the last, the log's last word the line before it). The figures are
# the inputs' (V on VBAT_OCV, back in mV: _vbat_mv), not the output's
with open(os.path.join(ROOT, "tests", "vbat_discharge_2026-11-28.json")) as f:
    _vs_dis = [r_[1] for r_ in json.load(f)["rows"]]
_vs_saved = (gl.uptime_s, gl._bat._vbat_now, gl._say)
_vs_up = [0]
_vs_said = []
gl.uptime_s = lambda now=None: _vs_up[0]
gl._say = lambda l: _vs_said.append((_vs_up[0], l))
_vs = {}


def _vs_run(seq, t0=60000):
    """seq's volts (None: no battery) through vbat_tick a minute apart from
    t0 s: [(uptime s, line)] said."""
    _vb_reset()
    del _vs_said[:]
    for i_, v_ in enumerate(seq):
        _vs_up[0] = t0 + 60 * i_
        gl._bat._vbat_now = (lambda: None) if v_ is None else (
            lambda v_=round(v_, 3): gl._bat._vbat_pct(v_))
        gl._bat.vbat_tick(0)
    return [(t_ - t0, l_) for t_, l_ in _vs_said]


def _vs_mv(v):
    """v V as a sample keeps it (its per cent) back in mV, as a jump is
    measured."""
    return gl._bat._vbat_mv(gl._bat._vbat_pct(round(v, 3)))


def _vs_v(v):
    """v V as a line says it (its per cent on VBAT_OCV)."""
    return "%.2f" % gl._bat._vbat_v(gl._bat._vbat_pct(round(v, 3)))


def _vs_off(seq, t, again=None, since=0):
    """The mV seq's sample at t s is off the median of the kept ones before
    the first of again (VBAT_AGAIN; a knee's: 1) off in a row, up to 3 of
    them from since (the history started again there)."""
    i_ = t // 60
    j_ = i_ - (gl.VBAT_AGAIN if again is None else again) + 1
    r_ = sorted(_vs_mv(x_) for x_ in seq[max(since, j_ - 3):j_])
    return _vs_mv(seq[i_]) - (r_[1] if len(r_) == 3 else r_[-1])


def _vs_knees(seq, since):
    """[(t s, its line)] of seq's samples from since on (none started the
    history again) a jump down under VBAT_KNEE: off the median of the 3
    before by more than VBAT_JUMP_MV, that median at VBAT_KNEE or under."""
    p_ = [gl._bat._vbat_pct(round(x_, 3)) for x_ in seq]
    out_ = []
    for i_ in range(since + 3, len(seq)):
        d_ = _vs_off(seq, 60 * i_, again=1, since=since)
        if d_ < -gl.VBAT_JUMP_MV and sorted(p_[i_ - 3:i_])[1] <= gl.VBAT_KNEE:
            out_.append((60 * i_, "battery knee %s V, a jump down %d mV kept: "
                         "the cell's fall" % (_vs_v(seq[i_]), -d_)))
    return out_


def _vs_rise(seq, t):
    """At t s of seq (no history started again before): (the mean's rise of
    the last VBAT_RISE_N over the VBAT_RISE_N before them, the mean of the
    last VBAT_RISE_N, the lowest mean before a rise up to t: where the lift
    began), all in mV."""
    k_ = gl.VBAT_RISE_N
    m_ = [_vs_mv(x_) for x_ in seq[:t // 60 + 1]]
    base_ = None
    for i_ in range(2 * k_, len(m_) + 1):
        w_ = m_[i_ - 2 * k_:i_]
        if sum(w_[k_:]) - sum(w_[:k_]) >= gl.VBAT_RISE_MV * k_:
            b_ = sum(w_[:k_]) // k_
            base_ = b_ if base_ is None else min(base_, b_)
    w_ = m_[-2 * k_:]
    return (sum(w_[k_:]) - sum(w_[:k_])) // k_, sum(w_[k_:]) // k_, base_


_vs_seq = {
    "jump": [3.70] * 12 + [3.88] * 15 + [3.70] * 5,
    "topup": [3.70] * 12 + [3.88] * 6 + [3.70] * 4 + [3.88] * 6 + [3.70] * 3,
    "climb": [3.515 - 0.0024 * i_ + 0.015 * max(0, min(4, i_ - 19))
              for i_ in range(70)],
    "over": _vr_tail + [3.60 + 0.001 * k_ for k_ in range(75)],
    "top": [3.80 - 0.0024 * k_ for k_ in range(20)] + [4.12] * 10
           + [4.00 - 0.005 * k_ for k_ in range(5)],
    "none_end": [3.70] * 5 + [None] * 3 + [3.70] * 2 + [None] + [3.70] * 6,
    "none_then": [3.70] * 5 + [None] * 3 + [3.70] * 2 + [None] + [3.70] * 2
                 + [3.88] * 2,
    "day": [r_[1] for r_ in _vh_rows + _vh_more],
}
try:
    for k_ in ("jump", "topup", "climb", "over", "top"):
        _vs[k_] = _vs_run(_vs_seq[k_])
    _vs["none"] = _vs_run([3.70] * 5 + [None] * 3 + [3.70] * 2 + [None])
    _vs["none_more"] = getattr(gl._bat, "_vb_said", {}).get("none")
    _vs["flap"] = _vs_run([4.08, 4.05] * 15)
    _vs["flap_more"] = getattr(gl._bat, "_vb_said", {}).get("off")
    _vs["dis"] = _vs_run(_vs_dis)
    _vs["dis_left"] = gl._bat._vbat_left()
    _vs["day"] = _vs_run(_vs_seq["day"])
    _vs["none_end"] = _vs_run(_vs_seq["none_end"])
    _vs["none_then"] = _vs_run(_vs_seq["none_then"])
finally:
    gl.uptime_s, gl._bat._vbat_now, gl._say = _vs_saved
    _vb_reset()
_vs_n = [1 + int((re.search(r"\(\+(\d+) more\)$", l_) or [0, 0])[1])
         for _, l_ in _vs["flap"]]
_vs_s = _vs_seq
_vs_c = _vs_rise(_vs_s["climb"], 1500)
_vs_ce = _vs_rise(_vs_s["climb"], 2700)
check("VBAT-SAY: a jump the charger made, up and down, in the diag log (how "
      "far, where, the hold set and ended); a rise that sets the hold and its "
      "end under where the lift began",
      _vs["jump"] == [(780, "battery jump up %d mV, %s V, samples again, "
                            "time left held" % (_vs_off(_vs_s["jump"], 780),
                                                _vs_v(3.88))),
                      (1680, "battery jump down %d mV, %s V, samples again, "
                             "hold ended" % (-_vs_off(_vs_s["jump"], 1680, since=13),
                                             _vs_v(3.70)))]
      and _vs["climb"] == [(1500, "battery rise %d mV, %s V, time left held"
                            % (_vs_c[0], _vs_v(_vs_s["climb"][25]))),
                           (2700, "battery hold ended: %d mV, under %d mV "
                                  "where the lift began" % _vs_ce[1:])]
      and _vs_c[0] >= gl.VBAT_RISE_MV and _vs_ce[1] < _vs_ce[2],
      repr((_vs["jump"], _vs["climb"], _vs_c, _vs_ce)))
_vs_tu = [(780, "up", 0), (1140, "down", 13), (1380, "up", 19), (1740, "down", 23)]
check("VBAT-SAY: a top-up of 6 min, then again 4 min later: each plug-in and "
      "unplug in the log within VBAT_SAY_GAP (each turns the hold), so its last "
      "line is the state, not the plug-in's 'time left held'",
      _vs["topup"] == [(t_, "battery jump %s %d mV, %s V, samples again, %s" % (
          w_, abs(_vs_off(_vs_s["topup"], t_, since=n_)),
          _vs_v(_vs_s["topup"][t_ // 60]),
          "time left held" if w_ == "up" else "hold ended")) for t_, w_, n_ in _vs_tu]
      and _vs["topup"][-1][0] - _vs["topup"][0][0] < 2 * gl.VBAT_SAY_GAP,
      repr(_vs["topup"]))
check("VBAT-SAY: the hold's hour over on the charger said once; off the top "
      "(the hold ended with it) and no battery start the history again, said",
      _vs["over"] == [(2400, "battery jump up %d mV, %s V, samples again, "
                             "time left held" % (_vs_off(_vs_s["over"], 2400),
                                                 _vs_v(_vs_s["over"][40]))),
                      (6000, "battery hold ended after %d min"
                       % (gl.VBAT_RISE_HOLD // 60))]
      and _vs["top"] == [(1260, "battery jump up %d mV, %s V, samples again, "
                                "time left held" % (_vs_off(_vs_s["top"], 1260),
                                                    _vs_v(4.12))),
                         (1800, "battery off the top %s V, samples again, "
                                "hold ended" % _vs_v(_vs_s["top"][30]))]
      and _vs["none"] == [(300, "battery none, samples again")]
      and _vs["none_more"] is not None and _vs["none_more"][1] == 1,
      repr((_vs["over"], _vs["top"], _vs["none"], _vs["none_more"])))
check("VBAT-SAY: one only counted with none of its kind after it is said once "
      "its gap is over (no battery again 5 min after the last); the ones kept "
      "go before a line said, in the order they came",
      _vs["none_end"] == [(300, "battery none, samples again"),
                          (900, "battery none, samples again")]
      and _vs["none_then"] == [
          (300, "battery none, samples again"),
          (840, "battery none, samples again"),
          (840, "battery jump up %d mV, %s V, samples again, time left held"
           % (_vs_off(_vs_s["none_then"], 840, since=11), _vs_v(3.88)))],
      repr((_vs["none_end"], _vs["none_then"])))
_vs_k = _vs_knees(_vs_dis, _vs["dis"][0][0] // 60 if _vs["dis"] else 0)
check("VBAT-SAY: the measured discharge of 2026-11-28 writes 3 lines (off the "
      "top, the first jump down let go under VBAT_KNEE, the last of those, the "
      "3.00 V row's, VBAT_SAY_GAP after the first with the ones between "
      "counted: the time left kept to the end), the charge day 1; off the top "
      "flapping on USB a line per VBAT_SAY_GAP, the 15 counted",
      len(_vs["dis"]) == 3
      and _vs["dis"][0][1] == "battery off the top %s V, samples again" % _vs_v(
          _vs_dis[_vs["dis"][0][0] // 60])
      and len(_vs_k) >= 3 and _vs_k[-1][0] - _vs_k[0][0] < gl.VBAT_SAY_GAP
      and _vs_dis[_vs_k[-1][0] // 60] == 3.0
      and _vs["dis"][1:] == [_vs_k[0], (_vs_k[0][0] + gl.VBAT_SAY_GAP,
                                        _vs_k[-1][1] + " (+%d more)" % (len(_vs_k) - 2))]
      and _vs["dis_left"] is not None
      and _vs["day"] == [(2760, "battery off the top %s V, samples again"
                          % _vs_v(_vs_s["day"][46]))]
      and len(_vs["flap"]) == 3
      and all(b_[0] - a_[0] >= gl.VBAT_SAY_GAP
              for a_, b_ in zip(_vs["flap"], _vs["flap"][1:]))
      and _vs["flap_more"] is not None
      and sum(_vs_n) + _vs["flap_more"][1] == 15,
      repr((_vs["dis"], _vs_k, _vs["dis_left"], _vs["day"], _vs["flap"],
            _vs["flap_more"])))

# VBAT-FLAT: where the cell holds out, 3.56 -> 3.40 V at the measured 2.4
# mV/min, a point is 4-5 mV: 4 points (the jump's old size) were 16 mV, under
# 3 sigma of the board's 6.5 mV of noise, and started the history again up to
# 3 times an hour, the time left gone at the end of the charge. In volts
# (VBAT_JUMP_MV): ten seeds of 12 mV noise, no reset in 65 min, the time left
# known from 10 min on (the noise can flatten the first fit for a minute)
import random as _vf_random
_vf_saved = (gl.uptime_s, gl._bat._vbat_now)
_vf_up = [1000]
gl.uptime_s = lambda now=None: _vf_up[0]
_vf = []
try:
    for seed_ in range(1, 11):
        rnd_ = _vf_random.Random(seed_)
        _vb_reset()
        n_ = k_ = 0
        for i_ in range(65):
            _vf_up[0] = 1000 + 60 * i_
            v_ = 3.56 - 0.0024 * i_ + rnd_.gauss(0, 0.012)
            gl._bat._vbat_now = lambda v_=v_: gl._bat._vbat_pct(round(v_, 2))
            m_ = len(gl._bat._vb_hist)
            gl._bat.vbat_tick(0)
            n_ += len(gl._bat._vb_hist) == 1 and m_ > 1
            k_ += i_ >= 11 and gl._bat._vbat_left() is not None
        _vf.append((n_, k_))
finally:
    gl.uptime_s, gl._bat._vbat_now = _vf_saved
    _vb_reset()
check("VBAT-FLAT: 12 mV of noise where a point is 4-5 mV starts no new history "
      "(ten seeds, 65 min), the time left known from 10 min on",
      all(n_ == 0 and k_ >= 52 for n_, k_ in _vf), repr(_vf))

# VBAT-INVERSE: _vbat_v, what a jump is measured in, is _vbat_pct's inverse:
# every per cent back and forth is itself, the table strictly falls, 100 %
# and over is its top, 0 % and under its bottom
_vi = [gl._bat._vbat_v(p_) for p_ in range(101)]
check("VBAT-INVERSE: _vbat_v(p) back through _vbat_pct is p for 0-100 %, "
      "VBAT_OCV strictly falls, the ends clamp; every whole per cent is a whole mV "
      "(_vbat_mv, what a jump is measured in)",
      [gl._bat._vbat_pct(round(v_, 4)) for v_ in _vi] == list(range(101))
      and all(a_ < b_ for a_, b_ in zip(_vi, _vi[1:]))
      and all(a_ > b_ for a_, b_ in zip(gl.VBAT_OCV, gl.VBAT_OCV[1:]))
      and gl._bat._vbat_v(100) == gl._bat._vbat_v(130) == gl.VBAT_OCV[0]
      and gl._bat._vbat_v(0) == gl._bat._vbat_v(-5) == gl.VBAT_OCV[-1]
      and abs(gl._bat._vbat_v(95) - 4.000) < 1e-9
      and [gl._bat._vbat_mv(p_) for p_ in range(101)] == [int(round(v_ * 1000)) for v_ in _vi]
      and all(type(gl._bat._vbat_mv(p_)) is int for p_ in range(101))
      and all(abs(v_ * 1000 - round(v_ * 1000)) < 1e-6 for v_ in _vi),
      repr(_vi[::10]))

# NMEA-DIGITS: a time or date digit flipped past the checksum (two flipped
# bits pass the XOR) makes the sentence bad, as a bad number does. Before, the
# line "20A6-10-29T12:00:01Z" went into the track and became last_t, which no
# real time ever sorted above: no line and no anchor point until a reboot.
gl._rcv.reset()
gl.log_reset()
_nd_ld, gl.LOG_DIR = gl.LOG_DIR, os.path.join(diag_dir, "nd")
settled()
_nd_k = [0]


def _nd_sec(t, date):
    """One second of RMC + GGA, ~37 m north of the one before, then the tick."""
    _nd_k[0] += 1
    lat = "4728.%04d" % (_nd_k[0] * 20)
    _clock[0] += 1000
    gl._rcv.handle(rv_nmea("GNRMC,%s,A,%s,N,01900.0000,E,0.1,,%s,,,A,V" % (t, lat, date)))
    gl._rcv.handle(rv_nmea("GNGGA,%s,%s,N,01900.0000,E,1,12,0.9,100.0,M,40.0,M,," % (t, lat)))
    gl.log_tick()


_nd_sec("120000.00", "291026")
_nd_e0 = gl.st["err"]
_nd_sec("120001.00", "2910A6")           # the RMC bad, its GGA still a fix
_nd_sec("120002.00", "291026")
_nd_e1 = gl.st["err"]
_nd_sec("1B0003.00", "291026")           # both bad: no second started
_nd_e2 = gl.st["err"]
for _i in range(4, 12):
    _nd_sec("1200%02d.00" % _i, "291026")
_nd_lt, _nd_n, _nd_d = gl.log["last_t"], len(gl.log["batch"]), gl.st["date"]
gl.st["date"] = "20A6-10-29"            # (st set by hand: _sample alone)
_clock[0] += 1000
_nd_c = gl.log["clock"]
gl._sample(_clock[0])
check("NMEA-DIGITS: a non-digit in the time or the date makes the sentence bad, "
      "nothing of it used; the track goes on (10 lines of 11 good seconds, "
      "last_t the last one); _sample writes nothing without a readable date",
      _nd_e1 == _nd_e0 + 1 and _nd_e2 == _nd_e1 + 2 and _nd_d == "2026-10-29"
      and _nd_lt == "2026-10-29T12:00:10Z" and _nd_n == 10
      and len(gl.log["batch"]) == 10 and gl.log["clock"] == _nd_c,
      repr((_nd_e0, _nd_e1, _nd_e2, _nd_d, _nd_lt, _nd_n, len(gl.log["batch"]))))
gl.LOG_DIR = _nd_ld
gl._rcv.reset()
gl.log_reset()

# SETUP-LATE: a receiver that answers late (overrun, still booting): the setup
# ends at the first silent command, UC_ACK_WAIT later, not 10-30 s; what is
# read meanwhile goes through the parser, the banner too, and its late answers
# after that are no answer to anything
late = []
real_write, real_any = _UcUart.write, UART.any


def late_write(self, data):
    data = bytes(data)
    _uart_tx.append(data)
    late.append((_clock[0] + 1500, b"$OK*04\r\n"))
    return len(data)


def late_any(self):
    late.sort()
    while late and late[0][0] <= _clock[0]:
        _uart_rx.extend(late.pop(0)[1])
    return len(_uart_rx)


gl._rcv.reset()
_uart_rx[:] = []
_uart_tx[:] = []
late.append((_clock[0] + 100, b"FWVer R6.0.0.0Build3700\r\n"))
late.append((_clock[0] + 150, rv_nmea(
    "GNRMC,120500.00,V,,,,,,,171026,,,N") + b"\r\n"))
_UcUart.write, UART.any = late_write, late_any
t0 = _clock[0]
try:
    gl._rcv.gps_setup()
    took = _clock[0] - t0
    sl_ok = gl.st["setup_ok"]
    sl_n = setup_cmds()
    _clock[0] += 2000
    gl._rcv.read_uart()
    sl_oks = gl.st["uc_ok"]
finally:
    _UcUart.write, UART.any = real_write, real_any
    late[:] = []
check("SETUP-LATE: late answers block one UC_ACK_WAIT per command sent, the rest "
      "not sent; they are counted, no answer to anything after",
      took <= 2 * gl._rcv.UC_ACK_WAIT + 100 and sl_ok is False and sl_n == 1
      and sl_oks == 2, "ms=%d ok=%r cmds=%d oks=%d" % (took, sl_ok, sl_n, sl_oks))
check("SETUP-LATE: NMEA read during the setup is parsed (banner = restart)",
      gl.st["gps_boots"] == 1 and gl.st["ok"] >= 1 and gl.st["extra"] == 1,
      "boots=%d ok=%d extra=%d" % (gl.st["gps_boots"], gl.st["ok"],
                                   gl.st["extra"]))
_uart_rx[:] = []

# SETUP-CHECK: an acknowledged setup that did not take (still one fix a
# second, or no GST: GPS_MAX_STD silently off) is sent again after
# GPS_VERIFY; one that took (GPS_HZ fixes and GST) is left alone


def verify_run(fixes, gst):
    gl._rcv.reset()
    _uart_rx[:] = []
    gl._rcv.gps_setup()
    _uart_tx[:] = []
    for k in range(12):
        for f in range(fixes):
            t = "1206%02d.%02d" % (k, f * 20)
            _uart_rx.extend(rv_nmea("GNGGA,%s,4730.000,N,01900.000,E,1,08,1.0,"
                                    "100.0,M,40.0,M,," % t) + b"\r\n")
            _uart_rx.extend(rv_nmea("GNRMC,%s,A,4730.000,N,01900.000,E,0.1,90.0,"
                                    "171026,,,A" % t) + b"\r\n")
        if gst:
            _uart_rx.extend(rv_nmea("GNGST,1206%02d.00,20,,,,3.0,2.5,6.0" % k)
                            + b"\r\n")
        gl._rcv.read_uart()
        _clock[0] += 1000
        gl._rcv.gps_check(_clock[0])
    return setup_cmds()


v_slow = verify_run(1, True)
v_good = verify_run(gl._rcv.GPS_HZ, True)
v_nogst = verify_run(gl._rcv.GPS_HZ, False)
check("SETUP-CHECK: answered but still 1 fix/s, or no GST -> set up again",
      v_slow > 0 and v_nogst > 0 and v_good == 0,
      "slow=%d nogst=%d good=%d" % (v_slow, v_nogst, v_good))

# SETUP-CHECK-RESTART: a receiver restart within GPS_VERIFY (back at 1 Hz,
# its own setup comes) is no verdict on the setup before it in the NMEA
# mode either: it was "not taken: 1 fix/s", a diag line and the
# GPS_NOT_TAKEN_SAY throttle started
gl._rcv.reset()
_uart_rx[:] = []
gl._rcv.gps_setup()
sr_pre = (gl.st["setup_ok"], gl.st["checked"])
_clock[0] += 2000
gl._rcv.handle(b"FWVer R6.0.0.0Build3700")
sr_extra = gl.st["extra"]
for k in range(12):
    _clock[0] += 1000
    t = "1200%02d.00" % k
    gl._rcv.handle(rv_nmea("GPRMC,%s,A,4730.000,N,01900.000,E,0.1,,021126,,,A" % t))
    gl._rcv.handle(rv_nmea("GPGGA,%s,4730.000,N,01900.000,E,1,08,1.0,100.0,M,"
                      "40.0,M,," % t))
    gl._rcv.handle(rv_nmea("GPGST,%s,1.0,2.0,1.0,0.0,1.5,1.2,2.0" % t))
gl._rcv._setup_check(_clock[0])
check("SETUP-CHECK-RESTART: a restart within GPS_VERIFY is no 'not taken'",
      sr_pre == (True, False) and gl.st["checked"] is False
      and gl.st["nt_said"] is None and gl.st["extra"] == sr_extra == 1,
      repr((sr_pre, gl.st["checked"], gl.st["nt_said"], gl.st["extra"])))
gl._rcv.reset()

# RATE-NAK: a rate refused ($FAIL) is an answer: it must not read as silence
# (setup_ok False, set up again and again). The rest of the setup goes on, the
# receiver stays at its rate (1 fix/s is then no "not taken" verdict), a diag
# line says so


def rate_nak_run():
    said = []
    saved_dw = gl._diag_write
    gl._diag_write = said.append
    gl._rcv.uart.bad = ("CFGNAV",)
    try:
        n = verify_run(1, True)
        state = (gl.st["setup_ok"], gl.st["rate_nak"], gl.st["checked"],
                 gl.st["extra"])
    finally:
        gl._rcv.uart.bad = ()
        gl._diag_write = saved_dw
    return n, state, [ln for ln in said if "refused" in ln]


rn1 = rate_nak_run()
check("RATE-NAK: the rate refused -> set up once more (one FAIL may be a hit "
      "line), then setup ok at 1 Hz, refused, said once",
      0 < rn1[0] <= 12 and rn1[1][:2] == (True, True) and rn1[1][3] == 0
      and rn1[2] == ["gps refused CFGNAV,%d,%d,1000" % (1000 // gl._rcv.GPS_HZ,
                                                        1000 // gl._rcv.GPS_HZ)],
      repr(rn1))

# SETUP-NOFIX: a setup before the first fix (at boot, indoors) got its one
# verdict GPS_VERIFY later with no valid second to tell by: "taken", the
# backoff reset, and a receiver left at 1 Hz (a stale RATE ACK) was never
# set up again. Now no verdict before 3 valid seconds (up to
# GPS_VERIFY_MAX), and taken only with GPS_HZ fixes and GST


def nofix_setup():
    gl._rcv.reset()
    _uart_rx[:] = []
    gl._rcv.gps_setup()
    gl.st["ack_n"] = 2                   # a backoff that is running
    _uart_tx[:] = []


def nofix_secs(k0, n, fix=False, gst_every=0, step=1):
    for k in range(k0, k0 + n, step):
        t = "12%02d%02d.00" % (k // 60 % 60, k % 60)
        ls = []
        if fix:
            ls.append("GNGGA,%s,4730.000,N,01900.000,E,1,08,1.0,"
                      "100.0,M,40.0,M,," % t)
            ls.append("GNRMC,%s,A,4730.000,N,01900.000,E,0.1,90.0,"
                      "171026,,,A" % t)
        else:
            ls.append("GNRMC,%s,V,,,,,,,171026,,,N" % t)
            ls.append("GNGGA,%s,,,,,0,00,99.99,,,,,," % t)
        if gst_every and k % gst_every == 0:
            ls.append("GNGST,%s,,,,,,," % t)
        for s_ in ls:
            _uart_rx.extend(rv_nmea(s_) + b"\r\n")
        gl._rcv.read_uart()
        _clock[0] += 1000 * step
        gl._rcv.gps_check(_clock[0])
        gl._rcv.read_uart()                   # (the answers of a setup it sent)


cfgs = setup_cmds


nofix_setup()
nofix_secs(0, 12, gst_every=5)
nf_wait = (gl.st["checked"], gl.st["ack_n"], cfgs())
nofix_secs(12, 30, fix=True)
nf_again = (cfgs(), gl.st["ack_n"])
check("SETUP-NOFIX: no verdict before a fix, then 1 fix/s -> set up again",
      nf_wait == (False, 2, 0) and nf_again[0] > 0 and nf_again[1] >= 2,
      "wait=%r again=%r" % (nf_wait, nf_again))
# GPS_VERIFY_MAX without a fix closed the verdict for good: a receiver that
# answered but stayed at 1 Hz (CFGNAV ignored) was never caught once a fix
# came. Now it is said once and the verdict still waits
nofix_setup()
nm_said = []
nm_print = builtins.print
builtins.print = lambda *a, **k: nm_said.append(" ".join(str(x) for x in a))
try:
    nm_k = getattr(gl._rcv, "GPS_VERIFY_MAX", 1800000) // 1000 + 20
    nofix_secs(0, nm_k + 600, gst_every=5, step=10)
    nm_wait = (gl.st["checked"], gl.st["ack_n"], cfgs(), gl.st["extra"])
    nofix_secs(nm_k + 600, 30, fix=True)
finally:
    builtins.print = nm_print
nm_un = [ln for ln in nm_said if "unverified" in ln]
check("SETUP-NOFIX: no fix for GPS_VERIFY_MAX -> said once, no verdict; a 1 fix/s "
      "fix after it is still set up again",
      nm_wait == (False, 2, 0, 0) and nm_un == ["gps setup unverified: no fix"]
      and cfgs() > 0, "%r %r %d" % (nm_wait, nm_un, cfgs()))

# NO-GST-NOFIX: without a fix (indoors) no verdict from _setup_check, GST or not:
# "no GST" was a verdict once, and indoor stretches were set up again and again.
# The UC6580 sends GST with or without a fix once it is on, so none at all for
# UC_GST_LOST is a restart whose banner was lost (_uc_watch): once, then its usual
# backoff, not a verdict
nofix_setup()
nofix_secs(0, 70, gst_every=5)
check("NO-GST-NOFIX: no fix with GST coming -> no verdict, not set up again",
      cfgs() == 0 and gl.st["checked"] is False and not gl.st["extra"],
      "cfg=%d checked=%r extra=%r" % (cfgs(), gl.st["checked"],
                                      gl.st["extra"]))
nofix_setup()
nofix_secs(0, gl._rcv.UC_GST_LOST // 1000 - 2)
ng_before = (cfgs(), gl.st["checked"], gl.st["extra"])
nofix_secs(40, 10)
check("NO-GST-NOFIX: no fix, no GST: no verdict; only UC_GST_LOST sets it up again",
      ng_before == (0, False, 0) and cfgs() > 0 and gl.st["nt_said"] is None,
      "before=%r cfg=%d" % (ng_before, cfgs()))

# SETUP-NOT-TAKEN: a session left at 1 Hz was silent in diag.log; now a
# line per GPS_NOT_TAKEN_SAY, the verdicts between counted
saved_d = gl.DIAG
gl.DIAG = 60000
try:
    os.remove(gl.DIAG_FILE)
except OSError:
    pass
gl._rcv.reset()
for k in range(12):                      # a verdict every 70 s
    gl.st.update(checked=False, setup_at=_clock[0] - gl._rcv.GPS_VERIFY, hz1=3,
                 hz5=0)
    gl._rcv._setup_check(_clock[0])
    _clock[0] += 70000
try:
    with open(gl.DIAG_FILE) as f:
        nt = [ln for ln in f.read().splitlines()
              if ln.startswith("gps setup not taken")]
except OSError:
    nt = []
gl.DIAG = saved_d
check("SETUP-NOT-TAKEN: a diag line per GPS_NOT_TAKEN_SAY, the rest counted",
      nt == ["gps setup not taken: 1 fix/s",
             "gps setup not taken: 1 fix/s (8 more)"], repr(nt))

# SETUP-BACKOFF: a receiver that answers every setup but keeps sending
# the sentences it turns off: GPS_RETRY, then doubling up to a cap
gl._rcv.reset()
_uart_rx[:] = []
_uart_tx[:] = []
gl._rcv.gps_setup()
times = []
for _ in range(200):
    _clock[0] += 1500
    gl._rcv.handle(rv_nmea("GPVTG,,T,,M,0.0,N,0.0,K,A"))
    n0 = setup_cmds()
    gl._rcv.gps_check(_clock[0])
    if setup_cmds() > n0:
        times.append(_clock[0])
gaps = [(b2 - a2) // 1000 for a2, b2 in zip(times, times[1:])]
cap = getattr(gl._rcv, "GPS_IGNORED_MAX", 60000) // 1000
check("SETUP-BACKOFF: acknowledged but ignored -> retries double to a cap",
      len(gaps) >= 4 and gaps[0] <= gl._rcv.GPS_RETRY // 1000 + 2
      and gaps == sorted(gaps) and cap <= gaps[-1] <= cap + 2,
      "gaps=%s" % gaps)
gl._rcv.handle(b"FWVer R6.0.0.0Build3700")
check("SETUP-BACKOFF: a receiver restart starts the backoff afresh",
      gl.st.get("ack_n") == 0 and gl.st["setup_wait"] == gl._rcv.GPS_RETRY,
      "%r %r" % (gl.st.get("ack_n"), gl.st["setup_wait"]))
# SETUP-BACKOFF-CAP: ack_n grows for as long as the receiver keeps ignoring
# (a retry a minute: 43200 after a month), and GPS_RETRY << (n - 1) grew
# with it, a long int per setup (5 KB at 43200) on a ~15 KB free heap. A
# count no receiver reaches shows it here (CPython: too many digits)
cap_waits = []
for n_ in (2, 4, 5, 43200, 1 << 70):
    gl._rcv.reset()
    _uart_rx[:] = []
    gl.st["ack_n"] = n_
    try:
        gl._rcv.gps_setup()
        _uart_rx[:] = []
        cap_waits.append(gl.st["setup_wait"])
    except (OverflowError, MemoryError) as e_:
        cap_waits.append(repr(e_))
check("SETUP-BACKOFF-CAP: the shift is capped, the wait GPS_IGNORED_MAX",
      cap_waits == [2 * gl._rcv.GPS_RETRY, 8 * gl._rcv.GPS_RETRY]
      + [gl._rcv.GPS_IGNORED_MAX] * 3, repr(cap_waits))


# GPS-19: the rotation's first line is no status line: look in diag.1
diag_clear()
with open(gl.DIAG_OLD, "w") as f:
    f.write("boot cause 1 prev_up - mhz 80 mem 1\n"
            "up 3494 utc 20261028T125942Z nmea 1/0\n")
with open(gl.DIAG_FILE, "w") as f:
    f.write("gps setup not taken: no GST\n")
gl._diag_prev()
check("GPS-19: previous run found in diag.1 behind a non-status line",
      gl.prev_run["up"] == 3494 and gl.prev_run["how"] == "status",
      repr(gl.prev_run))
diag_clear()
# DIAG-PREV-DEEP: diag.1's tail was read with diag.log's and searched from
# the end: 8 event lines after the run's last status line gave the end of a
# run days before, in diag.1. diag.1 only when diag.log was read whole;
# further back in diag.log first; past that the run is unknown
_dp_old = "".join("up %d utc 20261101T0%d0000Z nmea 1/0\n" % (3600 * k, k)
                  for k in range(1, 6))
_dp_cur = ("up 400000 utc 20261110T120000Z x\n"
           "boot cause 1 prev_up 400000 mhz 80 mem 1\n"
           "up 3600 utc 20261114T100000Z x\n"
           "up 7200 utc 20261114T110000Z x\n")
_dp_ev = "".join("wifi fail home status 201 after 3000 ms %d\n" % k
                 for k in range(9))
_dp = []
for _dp_text in (_dp_cur + _dp_ev, _dp_cur + _dp_ev * 6, _dp_ev):
    diag_clear()
    with open(gl.DIAG_OLD, "w") as f:
        f.write(_dp_old)
    with open(gl.DIAG_FILE, "w") as f:
        f.write(_dp_text)
    gl._diag_prev()
    _dp.append((gl.prev_run["up"], gl.prev_run["end"]))
diag_clear()
check("DIAG-PREV-DEEP: the last status line 9 event lines back in diag.log is "
      "the run's end (not diag.1's older one); 54 back it is unknown; a "
      "diag.log read whole without one goes on in diag.1",
      _dp == [(7200, "2026-11-14 11:00:00Z"), (None, None),
              (18000, "2026-11-01 05:00:00Z")], repr(_dp))

# DIAG-TAIL: status lines are ~180 B, so 160 B a line gave the page 13 of
# WEB_DIAG lines, and right after a rotation only one; now the page takes
# the rest from diag.1, and the tail is read in small pieces (one big read
# needs a free block that big)
def st_line(k):
    return ("up %d utc 20261031T0530%02dZ nmea 99999/12 gpsboots 0 loops 0 "
            "sats 21/13 fix 3D_fix hdop 0.88199996 points 40000 sent 39990 "
            "wifi connected pulses 0 mem 27000 idf 157/20 heap 124" % (
                60 * k, k % 60))


diag_clear()
with open(gl.DIAG_OLD, "w") as f:
    f.write("".join(st_line(k) + "\n" for k in range(40)))
with open(gl.DIAG_FILE, "w") as f:
    f.write("".join(st_line(k) + "\n" for k in range(40, 80)))
reads = []
real_open = open


class ReadLog(object):
    def __init__(self, f):
        self.f = f

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.f.close()

    def read(self, n=-1):
        reads.append(n)
        return self.f.read(n)

    def __getattr__(self, k):
        return getattr(self.f, k)


gl.open = lambda *a, **k: ReadLog(real_open(*a, **k))
try:
    tail = gl._diag_tail(gl.DIAG_FILE, gl.WEB_DIAG)
finally:
    del gl.open
with open(gl.DIAG_FILE, "w") as f:
    f.write("gps setup not taken: no GST\n")
page = gl._web_diag()
check("DIAG-TAIL: WEB_DIAG lines of ~180 B, read in small pieces",
      len(st_line(79)) > 175 and tail == [st_line(k) for k in range(65, 80)]
      and reads and all(0 < n <= 1024 for n in reads),
      "%d lines, reads %r" % (len(tail), reads))
check("DIAG-TAIL: just after a rotation the page fills up from diag.1",
      len(page) == gl.WEB_DIAG and page[-1].startswith("gps setup not taken")
      and page[0] == st_line(26) and page[-2] == st_line(39),
      "%d %r" % (len(page), page[:1]))

# DIAG-TAIL-EDGE: a window that starts right at a line start dropped that
# whole line as a partial one (lines of DIAG_LINE - 1 B: 7 of 8); every
# line wholly in the window is kept


def tail_ref(data, n):
    start = max(len(data) - gl.DIAG_LINE * n, 0)
    out, off = [], 0
    for ln in data.split(b"\n"):
        if off >= start and ln:
            try:
                out.append(ln.decode())
            except UnicodeError:
                pass
        off += len(ln) + 1
    return out[-n:]


with open(gl.DIAG_FILE, "w") as f:
    f.write("".join("%03d" % k + "x" * (gl.DIAG_LINE - 4) + "\n"
                    for k in range(20)))
edge = gl._diag_tail(gl.DIAG_FILE, 8)
import random
t_rnd = random.Random(5)
t_bad = 0
for _ in range(300):
    t_data = b"\n".join(
        bytes(t_rnd.choice(b"ab \xff") for _ in range(t_rnd.choice(
            (0, 1, 50, 179, 219, 220, 221, 511, 512, 513))))
        for _ in range(t_rnd.randrange(0, 30)))
    if t_rnd.random() < 0.8:
        t_data += b"\n"
    with open(gl.DIAG_FILE, "wb") as f:
        f.write(t_data)
    t_n = t_rnd.choice((1, 8, 15))
    if gl._diag_tail(gl.DIAG_FILE, t_n) != tail_ref(t_data, t_n):
        t_bad += 1
check("DIAG-TAIL-EDGE: a line starting right at the window is not dropped",
      len(edge) == 8 and edge[0].startswith("012") and t_bad == 0,
      "%d lines, first %r, %d of 300 random files differ" % (
          len(edge), edge[:1] and edge[0][:3], t_bad))
diag_clear()

# DIAG-24H: the two diag files hold a day of status lines (~220 B a minute
# at most): the page's Event log aggregates all of it
check("DIAG-24H: DIAG_FILE + DIAG_OLD hold 24 h of 220 B status lines",
      2 * gl.DIAG_MAX >= 24 * 60 * 220 and gl.DIAG_MAX <= 256 * 1024,
      repr(gl.DIAG_MAX))


# DIAG-WEB: /diag?f=<0|1>&o=<n>: the raw bytes of DIAG_FILE (f=0) or
# DIAG_OLD (f=1) from byte n, HIST_REPLY at most a reply, an exact
# Content-Length and X-Diag-Size (the file's size: the page reloads both
# once DIAG_FILE is smaller than where it got to); streamed in WEB_CHUNK
# pieces, the UART read between them; a missing file, a bad f or o a 404,
# a foreign Host a 403
class _DConn(object):
    def __init__(self):
        self.sent, self.sends = b"", []

    def settimeout(self, t):
        pass

    def sendall(self, b):
        self.sends.append(len(b))
        self.sent += bytes(b)


def _dget(q, host=b""):
    c = _DConn()
    gl._web_reply(c, b"GET /diag?" + q + b" HTTP/1.1\r\nX-GPS: 1\r\n" + host + b"\r\n")
    head, _, body = c.sent.partition(b"\r\n\r\n")
    hs = head.split(b"\r\n")
    hd = {}
    for h in hs[1:]:
        k, _, v = h.partition(b": ")
        hd[k.decode()] = v.decode()
    return hs[0], hd, body, c.sends


diag_clear()
dw_old = b"".join((st_line(k) + "\n").encode() for k in range(120))
dw_cur = (b"wifi fail caf\xc3\xa9 status 201 after 12000 ms\n"
          + b"".join((st_line(k) + "\n").encode() for k in range(120, 230)))
with open(gl.DIAG_OLD, "wb") as f:
    f.write(dw_old)
with open(gl.DIAG_FILE, "wb") as f:
    f.write(dw_cur)
dw_uart = [0]
dw_real_uart = gl._rcv.read_uart


def _dw_uart():
    dw_uart[0] += 1


gl._rcv.read_uart = _dw_uart
try:
    dw_pages, dw_ok = {}, True
    for fn, want in ((1, dw_old), (0, dw_cur)):
        o, got = 0, b""
        for _ in range(50):
            st_, hd, body, sends = _dget(b"f=%d&o=%d" % (fn, o))
            dw_ok = (dw_ok and st_ == b"HTTP/1.0 200 OK"
                     and hd.get("Content-Length") == str(len(body))
                     and hd.get("X-Diag-Size") == str(len(want))
                     and len(body) <= gl.HIST_REPLY
                     and max(sends) <= gl.WEB_CHUNK)
            got += body
            o += len(body)
            if not body or o >= int(hd.get("X-Diag-Size", 0)):
                break
        dw_pages[fn] = (got == want, o)
    dw_past = _dget(b"f=0&o=999999")
    dw_mid = _dget(b"f=0&o=100")
    uart_n = dw_uart[0]
    dw_bad = [_dget(q)[0] for q in (b"f=2&o=0", b"f=x&o=0", b"f=0&o=-1",
                                    b"f=0&o=x", b"o=0", b"f=0&o=1x")]
    dw_host = _dget(b"f=0&o=0", b"Host: evil.example\r\n")[0]
    dw_xold = [_dget(b"f=0&o=999999")[1].get("X-Diag-Old"),
               _dget(b"f=1&o=0")[1].get("X-Diag-Old")]
    os.remove(gl.DIAG_OLD)
    dw_missing = _dget(b"f=1&o=0")[0]
    dw_xold.append(_dget(b"f=0&o=0")[1].get("X-Diag-Old"))
finally:
    gl._rcv.read_uart = dw_real_uart
check("DIAG-WEB: /diag?f=1 and f=0 paged from o are the files byte for "
      "byte (a UTF-8 SSID too), HIST_REPLY a reply at most, exact "
      "Content-Length, X-Diag-Size the file's size, WEB_CHUNK sends, the "
      "UART read between them",
      dw_ok and dw_pages == {1: (True, len(dw_old)), 0: (True, len(dw_cur))}
      and len(dw_old) > gl.HIST_REPLY and uart_n > 0
      and dw_mid[2] == dw_cur[100:100 + gl.HIST_REPLY],
      repr((dw_ok, dw_pages, len(dw_old), uart_n)))
check("DIAG-WEB: an o past the end is a 200 without bytes and the size "
      "(the page sees a rotation by it)",
      dw_past[0] == b"HTTP/1.0 200 OK" and dw_past[2] == b""
      and dw_past[1].get("Content-Length") == "0"
      and dw_past[1].get("X-Diag-Size") == str(len(dw_cur)),
      repr(dw_past[:3]))
check("DIAG-WEB: a bad f or o, or a missing file, is a 404; a foreign Host "
      "a 403",
      dw_bad == [b"HTTP/1.0 404 Not Found"] * 6
      and dw_missing == b"HTTP/1.0 404 Not Found"
      and dw_host == b"HTTP/1.0 403 Forbidden",
      repr((dw_bad, dw_missing, dw_host)))
check("DIAG-WEB-OLD: f=0 also says X-Diag-Old, diag.1's size (0 without "
      "one): a rotation the page missed while its diag.log grew past the "
      "page's offset again is seen by it; f=1 has none",
      dw_xold == [str(len(dw_old)), None, "0"], repr(dw_xold))
diag_clear()

# GPS-20: a cut-off sentence glued to a whole one keeps the whole one
gl._rcv.reset()
gl._rcv.handle(b"$GNGGA,120000.80,4728.0" + rv_nmea(
    "GNRMC,120001.00,A,4728.0000,N,01900.0000,E,0.1,,291026,,,A,V"))
check("GPS-20: the whole sentence after a cut-off one is parsed",
      gl.st["ok"] == 1 and gl.st["err"] == 0 and gl._rcv.ep["r"] is not None
      and gl._rcv.ep["date"] == "2026-10-29",
      "%d %d" % (gl.st["ok"], gl.st["err"]))

# HDOP-HOLD: a second with RMC only (its GGA lost) set hdop None, and an
# unknown HDOP passes _usable: the MAX_HDOP gate was off for that second.
# Now it keeps the last GGA HDOP and its stamp, for STALE ms (_fresh_hdop)
gl._rcv.reset()
settled()
hh_t0 = _clock[0]
gl._rcv.handle(rv_nmea("GPGGA,120000.00,4730.000,N,01900.000,E,1,08,9.0,100.0,M,"
                  "40.0,M,,"))
hh = []
for k in range(1, 4):
    _clock[0] = hh_t0 + 1000 * k
    gl._rcv.handle(rv_nmea("GPRMC,1200%02d.00,A,4730.000,N,01900.000,E,0.1,,"
                      "021126,,,A" % k))
    hh.append((gl.st["time"], gl.st["hdop"], gl._usable(gl.st["pos_at"])))
check("HDOP-HOLD: an RMC-only second keeps the last GGA HDOP for STALE ms",
      hh == [("12:00:00", 9.0, False), ("12:00:01", 9.0, False),
             ("12:00:02", None, True)]
      and gl._rcv.STALE == 2000, repr(hh))
gl._rcv.reset()

# NMEA-RANGE: a checksum-valid corrupt sentence (the XOR misses two flipped
# bits) put what float() takes in st: minutes 60+, lat 91, lon 181, "e"
# exponents (lat 5e32), nan / inf. Now such a sentence is bad (counted, none
# of it used); the edges and the plain forms are read as before
nr_bad = ("GPGGA,120001.00,4760.000,N,01900.000,E,1,08,1.0,100.0,M,,M,,",
          "GPGGA,120001.00,9100.000,N,01900.000,E,1,08,1.0,100.0,M,,M,,",
          "GPGGA,120001.00,4730.000,N,18100.000,E,1,08,1.0,100.0,M,,M,,",
          "GPGGA,120001.00,4730.0000e33,N,01900.000,E,1,08,1.0,100.0,M,,M,,",
          "GPGGA,120001.00,47e30.000,N,01900.000,E,1,08,1.0,100.0,M,,M,,",
          "GPGGA,120001.00,-4730.000,N,01900.000,E,1,08,1.0,100.0,M,,M,,",
          "GPGGA,120001.00,4730.000,X,01900.000,E,1,08,1.0,100.0,M,,M,,",
          "GPGGA,120001.00,4730.000,N,01900.000,N,1,08,1.0,100.0,M,,M,,",
          "GPGGA,120001.00,4730.000,N,01900.000,E,1,08,1.0,001.0e9,M,,M,,",
          "GPGGA,120001.00,4730.000,N,01900.000,E,1,08,nan,100.0,M,,M,,",
          "GPGGA,120001.00,4730.000,N,01900.000,E,1,08,1.0,inf,M,,M,,",
          "GPRMC,120001.00,A,4730.000,N,01900.000,E,inf,,021126,,,A",
          "GPRMC,120001.00,A,4730.000,N,01900.000,E,1e3,,021126,,,A",
          "GPRMC,120001.00,A,4730.000,N,1900.0.00,E,0.1,,021126,,,A",
          "GPGST,120001.00,1.0,2.0,1.0,0.0,nan,1.2,2.0")
nr_ok = (("GPGGA,120001.00,8959.9999,S,17959.9999,W,1,08,1.0,-12.5,M,,M,,",
          (-89.99999833, -179.99999833)),
         ("GPGGA,120001.00,9000.0000,N,18000.0000,E,1,08,1.0,1.0,M,,M,,",
          (90.0, 180.0)),
         ("GPRMC,120001.00,A,0000.000,N,00000.000,E,0.1,,021126,,,A",
          (0.0, 0.0)),
         ("GPRMC,120001.00,A,4730,N,1900.5,E,0.1,,021126,,,A",
          (47.5, 19.00833333)))
nr_got = []
for body in nr_bad:
    gl._rcv.reset()
    gl._rcv.handle(rv_nmea(body))
    gl._rcv.handle(rv_nmea("GPRMC,120002.00,V,,,,,,,021126,,,N"))
    nr_got.append((body, gl.st["err"], gl.st["valid"], gl.st["lat"],
                   gl.st["alt"], gl.st["hdop"], gl.st["speed"],
                   gl.st["std"], gl._rcv.ep["spd"]))
nr_fail = [g for g in nr_got
           if g[1:] != (1, False, None, None, None, None, None, None)]
nr_okgot = []
for body, want in nr_ok:
    gl._rcv.reset()
    gl._rcv.handle(rv_nmea(body))
    gl._rcv.handle(rv_nmea("GPRMC,120002.00,V,,,,,,,021126,,,N"))
    nr_okgot.append((gl.st["err"], gl.st["valid"],
                     gl.st["lat"] is not None
                     and round(gl.st["lat"], 6) == round(want[0], 6)
                     and round(gl.st["lon"], 6) == round(want[1], 6)))
gl._rcv.reset()
check("NMEA-RANGE: minutes 60+, |lat| > 90, |lon| > 180, exponents, signs, "
      "bad hemispheres, nan / inf -> the sentence is bad, nothing kept",
      not nr_fail, repr(nr_fail[:3]))
check("NMEA-RANGE: 90 / 180 degrees, 0, no fraction still read",
      nr_okgot == [(0, True, True)] * len(nr_ok), repr(nr_okgot))

# GPS-21: uptime sums tick differences across a ticks_ms wrap
TPW = 1 << 30
saved_t = (time.ticks_ms, time.ticks_diff)
time.ticks_diff = lambda a, b: ((a - b + TPW // 2) & (TPW - 1)) - TPW // 2
try:
    _gck._up[:] = [0, TPW - 1000, 0]
    ups = []
    for k in range(1, 15):
        ups.append(gl.uptime_s((TPW - 1000 + k * 86400000) & (TPW - 1)))
finally:
    time.ticks_ms, time.ticks_diff = saved_t
check("GPS-21: uptime keeps counting past the 12.4-day ticks wrap",
      ups == [k * 86400 for k in range(1, 15)], repr(ups[-3:]))

# CLOCK-MOD: the date maths and the test of a real UTC time live in gps_clock.py
# (frozen/deployed beside the logger); the logger's names are its functions
import gps_clock as _gc
import gps_boot as _gb
check("CLOCK-MOD: the logger uses gps_clock's functions, not copies; the OTA shadow list "
      "names gps_clock beside gps_logger, the same in gps_boot",
      (gl._days, gl._civil, gl._ymd_ok, gl._tc_ok, gl._dt_s, gl._stamp_s)
      == (_gc.days, _gc.civil, _gc.ymd_ok, _gc.tc_ok, _gc.dt_s, _gc.stamp_s)
      and (gl.EPOCH_DAYS, gl.FIX_S_END) == (_gc.EPOCH_DAYS, _gc.FIX_S_END)
      and "/gps_clock.mpy" in gl.OTA_SHADOW and "/gps_clock.py" in gl.OTA_SHADOW
      and "/gps_receiver.mpy" in gl.OTA_SHADOW and "/gps_receiver.py" in gl.OTA_SHADOW
      and tuple(_gb.OTA_SHADOW) == tuple(gl.OTA_SHADOW), repr(gl.OTA_SHADOW))
_cm_rt = all(_gc.civil(_gc.days(y, m, d)) == (y, m, d)
             for y in (2020, 2024, 2026, 2099, 2100) for m in range(1, 13)
             for d in (1, 28, 31 if m in (1, 3, 5, 7, 8, 10, 12) else 28 if m == 2 else 30))
_cm_leap = (_gc.civil(_gc.days(2024, 2, 29)) == (2024, 2, 29)
            and _gc.civil(_gc.days(2100, 2, 28) + 1) == (2100, 3, 1))
_cm_s = _gc.dt_s("2026-11-10", "12:34:56")
check("CLOCK-MOD: days/civil round-trip across leap years; EPOCH_DAYS is 2020-01-01; "
      "dt_s and stamp_s are inverse, an ISO time is both date and time",
      _cm_rt and _cm_leap and _gc.days(2020, 1, 1) == _gc.EPOCH_DAYS
      and _cm_s == (_gc.days(2026, 11, 10) - _gc.EPOCH_DAYS) * 86400 + 45296
      and _gc.stamp_s(_cm_s) == ("2026-11-10T12:34:56Z", "20261110T123456Z")
      and _gc.dt_s("2026-11-10T12:34:56Z", "2026-11-10T12:34:56Z", 11) == _cm_s,
      repr((_cm_rt, _cm_leap, _cm_s)))
check("CLOCK-MOD: ymd_ok / tc_ok / dt_s refuse what is no UTC time (month 13, hour 25, "
      "Feb 29 of 2100, April 31, 2019, 2100) and take the real ones (Feb 29 of 2024)",
      _gc.ymd_ok(2024, 2, 29, 0, 0, 0) and _gc.ymd_ok(2099, 12, 31, 23, 59, 59)
      and not _gc.ymd_ok(2026, 13, 1, 0, 0, 0) and not _gc.ymd_ok(2026, 11, 10, 25, 0, 0)
      and not _gc.ymd_ok(2100, 2, 29, 0, 0, 0) and not _gc.ymd_ok(2019, 12, 31, 0, 0, 0)
      and not _gc.ymd_ok(2100, 1, 1, 0, 0, 0) and not _gc.ymd_ok(2026, 4, 31, 0, 0, 0)
      and _gc.tc_ok(b"x20261110T123456Z", 1) and not _gc.tc_ok(b"20261310T123456Z", 0)
      and _gc.dt_s("2026-13-10", "12:34:56") is None and _gc.dt_s("abc", "12:34:56") is None,
      "")
# TIME-VECTORS: one file of real and not real UTC times (tests/time_vectors.json)
# that every check of one agrees on: gps_clock's ymd_ok, tc_ok and dt_s, the
# logger's _kb_time, trk2gpx's _iso (and web.html's evUtc, PAGE-TIME-VECTORS)
with open(os.path.join(ROOT, "tests", "time_vectors.json")) as f:
    _tv = json.load(f)["vectors"]
_tv_bad = []
for _v in _tv:
    _c, _ok = _v["tc"], _v["ok"]
    _got = {"_iso": trk2gpx._iso(_c) is not None,
            "_kb_time": gl._kb_time((_c + "\n").encode(), 0) is not None}
    if _v.get("shape", True):
        _y = tuple(int(x) for x in (_c[0:4], _c[4:6], _c[6:8], _c[9:11], _c[11:13], _c[13:15]))
        _got["ymd_ok"] = _gc.ymd_ok(*_y)
        _got["tc_ok"] = bool(_gc.tc_ok(_c.encode(), 0))
        _got["dt_s"] = _gc.dt_s("%s-%s-%s" % (_c[0:4], _c[4:6], _c[6:8]),
                                "%s:%s:%s" % (_c[9:11], _c[11:13], _c[13:15])) is not None
    for _k, _g in _got.items():
        if _g != (_v.get("kb", _ok) if _k == "_kb_time" else _ok):
            _tv_bad.append((_c, _k, _g))
check("TIME-VECTORS: ymd_ok, tc_ok, dt_s, _kb_time and trk2gpx's _iso agree on %d times "
      "(leap days, month 13, hour 24, second 60, 2019 / 2100, a letter for a digit)" % len(_tv),
      len(_tv) >= 20 and not _tv_bad, repr(_tv_bad))

# GPS-22: the satellite-list skip window is GSV_EVERY long; one left over
# from 7 days ago (past 2**29 ms on the wrapping clock) skips nothing
saved_t = (time.ticks_diff, time.ticks_add, _clock[0], dict(gl._rcv._uc_sv))
time.ticks_diff = lambda a, b: ((a - b + TPW // 2) & (TPW - 1)) - TPW // 2
time.ticks_add = lambda a, b: (a + b) & (TPW - 1)
try:
    _clock[0] = 5000
    gl._rcv._uc_sv["until"] = time.ticks_add(5000, 2000)
    skip_fresh = gl._rcv._uc_gsv_skip()
    _clock[0] = (5000 + 7 * 86400000) & (TPW - 1)
    skip_stale = gl._rcv._uc_gsv_skip()
    cleared = gl._rcv._uc_sv["until"] is None
finally:
    time.ticks_diff, time.ticks_add, _clock[0] = saved_t[:3]
    gl._rcv._uc_sv.update(saved_t[3])
check("GPS-22: a GSV skip window 7 days old is over and cleared, a fresh one skips",
      skip_fresh and not skip_stale and cleared, "%r %r %r" % (skip_fresh, skip_stale, cleared))

# GPS: used from the satellite list (GGA stops at 12), a banner across reads
gl._rcv.reset()
gl.st["used"] = 12
gl.st["svs"] = [(k, 30, 40, 100, True, False, 0, 30, 0) for k in range(1, 17)]
gl.st["svs_at"] = _clock[0]
used_list = gl._rcv.sv_used()
gl.st["svs_at"] = _clock[0] - 3 * gl._rcv.SV_POLL
used_old = gl._rcv.sv_used()
check("GPS: used from a fresh satellite list, else GGA",
      used_list == 16 and used_old == 12, "%r %r" % (used_list, used_old))
gl.st["view"] = {"GP": 5, "GA": 2}
gl.st["svs_at"] = _clock[0]
seen_list = gl._rcv.sv_seen()
gl.st["svs_at"] = _clock[0] - 2 * gl._rcv.SV_POLL
seen_old = gl._rcv.sv_seen()
check("GPS-SEEN-AGE: seen from a satellite list younger than two SV_POLL (as "
      "used), else GSV's count: a list no round closes is stale",
      seen_list == 16 and seen_old == 7, "%r %r" % (seen_list, seen_old))
gl._rcv.reset()
_uart_rx[:] = []
ban = b"FWVer R6.0.0.0Build3700\r\n"
_uart_rx.extend(b"x" * 10 + b"\r\n")     # a cut-off line before it
gl._rcv.read_uart()
_uart_rx.extend(ban[:12])
gl._rcv.read_uart()
_uart_rx.extend(ban[12:])
gl._rcv.read_uart()
check("GPS: a start-up banner split across two reads is one restart",
      gl.st["gps_boots"] == 1, gl.st["gps_boots"])


# RXBUF: lines are read in place from one preallocated buffer (a bytes buffer
# grown per read and sliced per line copied ~1 KB at a time); a line split over
# reads, a line after it and junk still work
gl._rcv.reset()
_uart_rx[:] = []
rmcs = b"".join(rv_nmea("GNRMC,1207%02d.00,V,,,,,,,171026,,,N" % k) + b"\r\n"
                for k in range(3))
data = rmcs + rmcs
for k in range(0, len(data), 7):
    _uart_rx.extend(data[k:k + 7])
    gl._rcv.read_uart()
rx_ok = (gl.st["ok"], gl.st["err"])
_uart_rx.extend(b"\x00" * 300)               # junk: no newline in sight
gl._rcv.read_uart()
_uart_rx.extend(rmcs)
gl._rcv.read_uart()
check("RXBUF: a preallocated buffer, lines across 7-byte reads, junk dropped",
      isinstance(getattr(gl._rcv, "_rx", None), bytearray)
      and rx_ok == (6, 0) and gl.st["ok"] == 9,
      "%r ok=%d" % (rx_ok, gl.st["ok"]))
# RXBUF-JUNK: a whole buffer of junk (RX_LINE + RX_READ bytes, no newline) is
# dropped: without it the buffer stayed full, every readinto read nothing and
# no sentence was read again
gl._rcv.reset()
_uart_rx[:] = []
_uart_rx.extend(b"\x00" * (gl._rcv.RX_LINE + gl._rcv.RX_READ + 88) + rmcs)
gl._rcv.read_uart()
_uart_rx.extend(rmcs)
gl._rcv.read_uart()
check("RXBUF-JUNK: RX_LINE + RX_READ bytes without a newline are dropped, the "
      "sentences after them read, the buffer empty again",
      gl.st["ok"] == 6 and gl.st["err"] == 0 and gl._rcv._rx_n == 0
      and not _uart_rx, repr((gl.st["ok"], gl.st["err"], gl._rcv._rx_n, len(_uart_rx))))
gl._rcv.reset()
_uart_rx[:] = []
gl._rcv._rx_n = gl._rcv._rx_s = 0



# RX-B562: nothing is framed. A garbled stream can hold 0xB5 0x62 by chance (it
# has no meaning to a UC6580): before a sentence it is what ran into it, with a
# plausible "length" behind it it holds nothing back, in a sentence that one
# sentence is bad and no other
gl._rcv.reset()
gl._rcv._rx_n = gl._rcv._rx_s = 0
_uart_rx[:] = []
_uart_rx.extend(b"\xff\xb5\x62\x01\x02\x40\x00" + rmcs)
gl._rcv.read_uart()
b62_a = (gl.st["ok"], gl.st["err"], gl._rcv._rx_n)
gl._rcv.reset()
_uart_rx.extend(b"\xb5\x62\x01\x07\xff\x03" + rmcs)
gl._rcv.read_uart()
b62_b = (gl.st["ok"], gl.st["err"], gl._rcv._rx_n)
gl._rcv.reset()
_uart_rx.extend(b"$GNRMC,120700.00,V,\xb5\x62\x01\x07\xff\x03,,,,171026,,,N*00\r\n" + rmcs)
gl._rcv.read_uart()
b62_c = (gl.st["ok"], gl.st["err"], gl._rcv._rx_n)
check("RX-B562: 0xB5 0x62 in junk is not a frame: no sentence lost or held back",
      b62_a == (3, 0, 0) and b62_b == (3, 0, 0) and b62_c == (3, 1, 0),
      repr((b62_a, b62_b, b62_c)))

# RX-TORN: however the UART cuts the stream, each line reaches handle() whole and
# in order, also across a junk drop; the buffer's bounds hold
import random as _rnd2
_tr = _rnd2.Random(7)
_tr_real = gl._rcv.handle
_tr_bad = []
_tr_max = [0]
for _ in range(120):
    _ls = [rv_nmea("GNRMC,12%04d.00,V,,,,,,,171026,,,N" % _tr.randrange(9999))
           for _k in range(_tr.randrange(1, 40))]
    _d = b"\r\n".join(_ls) + b"\r\n"
    _seen = []
    gl._rcv.handle = lambda b, a, e: _seen.append(bytes(b[a:e]))
    gl._rcv._rx_n = gl._rcv._rx_s = 0
    _uart_rx[:] = []
    _o = 0
    while _o < len(_d):
        _s = _tr.choice((1, 2, 3, 13, 63, 64, 255, 256, 257, 700))
        _uart_rx.extend(_d[_o:_o + _s])
        _o += _s
        gl._rcv.read_uart()
        _tr_max[0] = max(_tr_max[0], gl._rcv._rx_n)
    if _seen != _ls or gl._rcv._rx_n or gl._rcv._rx_s:
        _tr_bad.append((_seen[:2], _ls[:2]))
gl._rcv.handle = _tr_real
gl._rcv._rx_n = gl._rcv._rx_s = 0
gl._rcv.reset()
check("RX-TORN: lines whole and in order across any reads, the buffer within its "
      "RX_LINE + RX_READ", not _tr_bad and _tr_max[0] <= gl._rcv.RX_LINE
      and len(gl._rcv._rx) == gl._rcv.RX_LINE + gl._rcv.RX_READ, repr((_tr_bad[:1], _tr_max)))

# RXBUF-FIND: line ends are found with bytearray.find
# (C), not a Python loop over every byte (~0.17 us/B on the unix port)
class IdxCount(bytearray):
    n = 0

    def __getitem__(self, k):
        IdxCount.n += 1
        return bytearray.__getitem__(self, k)


saved_rx = (gl._rcv._rx, gl._rcv._rxv)
ic = IdxCount(len(gl._rcv._rx))
gl._rcv._rx, gl._rcv._rxv = ic, memoryview(ic)
gl._rcv._rx_n = gl._rcv._rx_s = 0
try:
    gl._rcv.reset()
    _uart_rx[:] = []
    f_data = (b"".join(rv_nmea("GPRMC,1210%02d.00,V,,,,,,,171026,,,N" % k)
                       + b"\r\n" for k in range(40))
              + (b"FWVer R6.0.0.0Build3700\r\n") * 2)
    _uart_rx.extend(f_data)
    gl._rcv.read_uart()
finally:
    gl._rcv._rx, gl._rcv._rxv = saved_rx
    gl._rcv._rx_n = gl._rcv._rx_s = 0
check("RXBUF-FIND: no per-byte Python loop over what the UART delivers",
      IdxCount.n < len(f_data) // 20 and gl.st["ok"] == 40
      and gl.st["gps_boots"] == 2,
      "%d indexings for %d B, ok=%d restarts=%d" % (
          IdxCount.n, len(f_data), gl.st["ok"], gl.st["gps_boots"]))

# NMEA-INPLACE: handle() reads a sentence in the buffer (read_uart's bounds,
# no copy) and decodes only the types it reads; it counts and parses as the
# copying one did (here as it was, the reference) on random sentences: bad
# checksums, odd hex, junk and blanks around, unknown types, other address
# lengths, bytes over 0x7F


def old_handle(line):
    line = line.strip()
    i = line.rfind(b"$")
    if i > 0:
        line = line[i:]
    if not line:
        return
    star = line.rfind(b"*")
    ok = line.startswith(b"$") and star >= 0
    if ok:
        c = 0
        for b in memoryview(line)[1:star]:
            c ^= b
        t = line[star + 1:]               # exactly two hex digits
        ok = (len(t) == 2 and all(x in b"0123456789abcdefABCDEF" for x in t)
              and c == int(t, 16))
    if not ok:
        gl.st["err"] += 1
        return
    gl.st["good"] = time.ticks_ms()
    try:
        f = line[1:line.rfind(b"*")].decode().split(",")
        fn = gl._rcv.HANDLERS.get(f[0][2:])
        if fn:
            fn(f[0][:2], f)
        gl.st["ok"] += 1
    except (ValueError, IndexError, UnicodeError):
        gl.st["err"] += 1


ip_rnd = random.Random(29)
ip_bodies = ("GPRMC,120000.00,A,4730.000,N,01900.000,E,0.1,90.0,171026,,,A",
             "GNGGA,120000.20,4730.000,N,01900.000,E,1,08,1.0,100.0,M,,M,,",
             "GPGSA,A,3,01,02,,,,,,,,,,,1.5,0.9,1.2", "GLGSV,3,1,12,01,40,083,46",
             "GPGST,120000.00,20,,,,3.0,2.5,6.0", "GPVTG,,T,,M,0.0,N,0.0,K,A",
             "GPTXT,01,01,02,u-blox ag", "GPZDA,120000.00,17,10,2026,00,00",
             "PUBX,00,120000", "GPRMCX,1,2", "GPRM", "GPRMC", "GPGGA,1",
             "GP\xe9MC,1,A", "GPRMC,12\xe90000.00,A,,,,,,,171026,,,N",
             "\xe9GRMC,120000.00,A,4730.000,N,01900.000,E,0.1,,171026,,,A",
             "\xe9GGSV,3,1,12,01,40,083,46")
ip_keys = ("ok", "err", "good", "valid", "lat", "time", "date", "quality", "used",
           "fixtype", "dim", "view", "extra", "speed", "seq")
ip_bad = []
for n_ in range(1500):
    body = ip_rnd.choice(ip_bodies).encode()
    if ip_rnd.random() < 0.3:
        k = ip_rnd.randrange(len(body))
        body = body[:k] + bytes((ip_rnd.randrange(256),)) + body[k + 1:]
    c = 0
    for ch in body:
        c ^= ch
    ck = ip_rnd.choice(("%02X" % c, "%02x" % c, "%02X" % (c ^ 1), "%X" % c,
                        "", " %X" % c, "%02X\r" % c, "%02Xzz" % c, "+%X" % c))
    line = b"$" + body + b"*" + ck.encode()
    if ip_rnd.random() < 0.2:
        line = ip_rnd.choice((b"  ", b"\xb5b\x01", b"$GPGG", b"\t")) + line
    if ip_rnd.random() < 0.2:
        line += ip_rnd.choice((b" ", b"\r", b"*", b"$"))
    pad = bytearray(b"xx\n" + line + b"\r\n12")
    got = []
    for run in range(2):
        gl._rcv.reset()
        gl.st["setup_at"] = _clock[0] - 5000
        if run:
            gl._rcv.handle(pad, 3, 3 + len(line))
        else:
            old_handle(line)
        gl._rcv.handle(rv_nmea("GPRMC,120001.00,V,,,,,,,171026,,,N"))
        got.append([gl.st[k_] for k_ in ip_keys])
    if got[0] != got[1]:
        ip_bad.append((line, got))
check("NMEA-INPLACE: in place it counts and parses as the copying handle()",
      not ip_bad, "%d differ, first %r" % (len(ip_bad), ip_bad[:1]))

# NMEA-CK-STRICT: the checksum is exactly two hex digits after the "*" and
# nothing else: the int(..., 16) fallback took "*+F", "* 5", "*5" and
# "*5Azz" (a checksum of 5 that a corrupt line matches more easily)
cs_c = 0                                  # (field 10, the variation, not
for ch in b"GPRMC,120000.00,A,4730.000,N,01900.000,E,0.1,,021126,,,A":
    cs_c ^= ch                            # read: a checksum under 16)
cs_x = [x for x in range(0x30, 0x7B) if chr(x).isalnum() and cs_c ^ x < 16]
cs_body = "GPRMC,120000.00,A,4730.000,N,01900.000,E,0.1,,021126,%s,,A" % (
    chr(cs_x[0]))
cs_c ^= cs_x[0]
cs_got = []
for ck_ in ("+%X", " %X", "%X", "%02Xzz", "%02X*", "-%X", "%02X", "%02x"):
    gl._rcv.reset()
    gl._rcv.handle(("$%s*%s\r\n" % (cs_body, ck_ % cs_c)).encode())
    cs_got.append((gl.st["ok"], gl.st["err"]))
gl._rcv.reset()
check("NMEA-CK-STRICT: only two hex digits after '*' (not '+F', ' 5', '5')",
      cs_c < 16 and cs_got == [(0, 1)] * 6 + [(1, 0)] * 2,
      repr((cs_c, cs_got)))


# RXBUF-DROP: the rest moves to the front in one slice store (MicroPython
# copies it with memmove), not in non-overlapping pieces
class SetCount(object):
    def __init__(self, mv):
        self.mv, self.sets = mv, 0

    def __getitem__(self, k):
        return self.mv[k]

    def __setitem__(self, k, v):
        self.sets += 1
        self.mv[k] = v


saved_rxv = gl._rcv._rxv
gl._rcv._rx[:500] = bytes(range(256)) + bytes(range(244))
d_want = bytes(gl._rcv._rx[100:500])
sc = SetCount(memoryview(gl._rcv._rx))
gl._rcv._rxv, gl._rcv._rx_n = sc, 500
try:
    gl._rcv._rx_drop(100)
    dropped = (bytes(gl._rcv._rx[:400]) == d_want, gl._rcv._rx_n, sc.sets)
finally:
    gl._rcv._rxv = saved_rxv
    gl._rcv._rx_n = gl._rcv._rx_s = 0
check("RXBUF-DROP: the rest moves to the front in one slice store",
      dropped == (True, 400, 1), repr(dropped))

# RXBUF-COMMIT: _rx_n was set before the loop, the drop of what was read
# only after it: an exception in a handler (MemoryError while publishing)
# left the buffer uncommitted and the next read_uart handled the same
# sentences again (queued seconds 10, 11, 10, 11, 12). Now a handler's
# error counts the line bad and read_uart always commits what it read
rc_list = [rv_nmea("GPGGA,%02d0000.00,4730.0000,N,01900.0000,E,1,08,1.0,"
                   "100.0,M,40.0,M,," % (10 + i)) + b"\r\n" for i in range(4)]
rc_lines = b"".join(rc_list)
rc_got = []
for rc_err in (MemoryError, RuntimeError):
    gl._rcv.reset()
    _uart_rx[:] = []
    gl._rcv._rx_n = gl._rcv._rx_s = 0
    rc_calls = [0]
    rc_gga = gl._rcv.HANDLERS["GGA"]

    def rc_boom(t, f, err=rc_err):
        rc_calls[0] += 1
        if rc_calls[0] == 3:
            raise err("in a handler")
        rc_gga(t, f)
    gl._rcv.HANDLERS["GGA"] = rc_boom
    _uart_rx.extend(rc_lines)
    try:
        try:
            gl._rcv.read_uart()
            rc_raised = None
        except Exception as e:
            rc_raised = type(e).__name__
        gl._rcv.read_uart()
    finally:
        gl._rcv.HANDLERS["GGA"] = rc_gga
    rc_got.append((rc_raised, rc_calls[0], [s[9] for s in gl.st["q"]],
                   gl.st["err"] + gl.st.get("bug", 0), gl._rcv._rx_n))
gl._rcv.reset()
gl._rcv._rx_n = gl._rcv._rx_s = 0
_uart_rx[:] = []
check("RXBUF-COMMIT: a handler's error counts the line, nothing handled twice",
      rc_got == [(None, 4, ["10:00:00", "11:00:00"], 1, 0)] * 2, repr(rc_got))

# NMEA-BUG: a handler's programming error (TypeError, KeyError) was booked as
# a bad sentence (st["err"]), silently and for ever. A MemoryError stays a bad
# line; any other exception counts in st["bug"] and writes one diag line per
# exception type a boot
nb_lines, nb_dw = [], gl._diag_write
gl._diag_write = nb_lines.append
gl._rcv._bugs[:] = []
nb_got = []
for nb_err in (MemoryError, TypeError, TypeError, KeyError):
    gl._rcv.reset()
    _uart_rx[:] = []
    gl._rcv._rx_n = gl._rcv._rx_s = 0
    nb_rmc = gl._rcv.HANDLERS["RMC"]

    def nb_boom(t, f, err=nb_err):
        raise err("x")
    gl._rcv.HANDLERS["RMC"] = nb_boom
    try:
        _uart_rx.extend(rv_nmea("GPRMC,100000.00,V,,,,,,,171026,,,N") + b"\r\n")
        gl._rcv.read_uart()
    finally:
        gl._rcv.HANDLERS["RMC"] = nb_rmc
    nb_got.append((gl.st["err"], gl.st.get("bug")))
gl._diag_write = nb_dw
gl._rcv._bugs[:] = []
gl._rcv.reset()
_uart_rx[:] = []
check("NMEA-BUG: a handler's TypeError / KeyError counts as a bug, not bad NMEA, "
      "one diag line a type; a MemoryError is still a bad line",
      nb_got == [(1, 0), (0, 1), (0, 1), (0, 1)]
      and nb_lines == ["bug nmea RMC TypeError('x')", "bug nmea RMC KeyError('x')"],
      repr((nb_got, nb_lines)))


# SECONDS: 5 Hz epochs, one point a second; midnight; seconds queued behind a
# blocking call
def sec_epochs(hhmmss, date="311026", n=5, lat="4730.0000"):
    """n epochs of one second, 0.2 s apart, as the receiver sends them."""
    out = b""
    for k in range(n):
        t = "%s.%02d" % (hhmmss, k * 20)
        out += (rv_nmea("GNRMC,%s,A,%s,N,01900.0000,E,0.05,,%s,,,A,V"
                        % (t, lat, date)) + b"\r\n"
                + rv_nmea("GNGGA,%s,%s,N,01900.0000,E,1,14,1.0,100.0,M,40.0,M,,"
                          % (t, lat)) + b"\r\n")
    return out


gl._rcv.reset()
_uart_rx[:] = []
_uart_rx.extend(sec_epochs("235959", date="181026", lat="4730.0002"))
gl._rcv.read_uart()
mid0 = gl.st["seq"]
_uart_rx.extend(sec_epochs("000000", date="191026", lat="4736.0000"))
gl._rcv.read_uart()
mid1 = (gl.st["time"], gl.st["date"], gl.st["seq"], gl.st["epochs"])
_uart_rx.extend(sec_epochs("000001", date="191026", n=1))
gl._rcv.read_uart()
mid2 = (gl.st["time"], gl.st["date"], gl.st["seq"], gl.st["epochs"],
        round(gl.st["lat"], 6))
check("SECONDS: 5 epochs a second publish once; across midnight dated",
      mid0 == 0 and mid1 == ("23:59:59", "2026-10-18", 1, 5)
      and mid2 == ("00:00:00", "2026-10-19", 2, 5, 47.6),
      repr((mid0, mid1, mid2)))
q_td = tempfile.mkdtemp(prefix="secq-")
saved_dir = gl.LOG_DIR
try:
    gl.LOG_DIR = q_td
    gl._rcv.reset()
    gl.log_reset()
    settled()
    _uart_rx[:] = []
    for s_ in range(4):                   # read after a blocking POST
        _uart_rx.extend(sec_epochs("12000%d" % s_, lat="4730.%04d" % (s_ * 6)))
    gl._rcv.read_uart()
    queued = len(gl.st["q"])
    gl.log_tick()
    q_lines = list(gl.log["batch"])
finally:
    gl.LOG_DIR = saved_dir
    shutil.rmtree(q_td, ignore_errors=True)
check("SECONDS: seconds published in one read are each a point",
      queued == 3 and len(q_lines) == 3
      and q_lines[0] == "47.500000,19.000000,100.0,1.0,20261031T120000Z\n"
      and q_lines[2].startswith("47.500020,19.000000,"), repr(q_lines))
# SECONDS-THIN: a POST blocking 40 s (a weak hotspot while driving) left 40
# seconds published with no log_tick: the queue kept the newest
# SECONDS_Q, so the first 32 seconds were a gap in the track with no
# segment break. Full, it drops the second whose neighbours are closest:
# the same SECONDS_Q seconds spread over the whole block, start and end
# kept, in order, the thinned ones counted
th_td = tempfile.mkdtemp(prefix="secthin-")
saved_dir = gl.LOG_DIR
try:
    gl.LOG_DIR = th_td
    gl._rcv.reset()
    gl.log_reset()
    settled()
    _uart_rx[:] = []
    for s_ in range(41):
        _uart_rx.extend(sec_epochs("1200%02d" % s_, lat="4730.%04d" % (s_ * 12)))
    while gl._rcv.uart.any():                 # (RX_READS a call, no log_tick between)
        gl._rcv.read_uart()
    th_n = gl.st.get("q_thin")
    gl.log_tick()
    th_lines = list(gl.log["batch"])
finally:
    gl.LOG_DIR = saved_dir
    shutil.rmtree(th_td, ignore_errors=True)
th_t = [l.rstrip().rsplit(",", 1)[1] for l in th_lines]
check("SECONDS-THIN: 40 s published without log_tick keep SECONDS_Q seconds "
      "spread over all of them, not the newest only",
      len(th_lines) == gl._rcv.SECONDS_Q and th_t[0] == "20261031T120000Z"
      and th_t[-1] == "20261031T120039Z" and th_t == sorted(th_t)
      and th_n == 40 - gl._rcv.SECONDS_Q, repr((th_n, th_t)))
th_rows = dict(gl._web_rows())
check("SECONDS-THIN: status.json counts thinned seconds, lost points and track "
      "write errors", th_rows.get("q_thin") == 40 - gl._rcv.SECONDS_Q
      and "track_drop" in th_rows and "write_errs" in th_rows,
      repr({k: th_rows.get(k) for k in ("q_thin", "track_drop",
                                        "write_errs")}))

# TRK2: older tracks (a "#TRK2" file of the earlier board's NAV-PVT fixes, its
# .bad copy) still wait on a flash that came along: readers take TRK1 and TRK2
t2_td = tempfile.mkdtemp(prefix="trk2-")
saved_dir = gl.LOG_DIR
try:
    gl.LOG_DIR = t2_td
    gl._rcv.reset()
    gl.log_reset()
    path2 = os.path.join(t2_td, "20261031_120000.trk")
    with open(path2, "w") as f:
        f.write("#TRK2\n"
                "47.497912,19.040246,123.5,2,1.4,20261031T120000Z\n"
                "47.497932,19.040246,123.5,2,1.4,20261031T120001Z\n"
                "47.497952,19.040246,123.5,2,1.4,20261031T120002Z\n"
                "47.466667,19.000000,99.0,6.0,,20261031T120004Z\n"
                "47.466667,19.000000,99.0,6.0,,20261031T120005Z\n#END\n")
    path1 = os.path.join(t2_td, "20261031_130000.trk")
    with open(path1, "w") as f:
        f.write("#TRK1\n47.466667,19.000000,99.0,1.2,20261031T130000Z\n"
                "47.466778,19.000000,100.0,0.8,20261031T130002Z\n#END\n")
    n2, ok2, size2, _o, eof2 = gl.read_batch(path2, 0)
    locs2 = json.loads(bytes(gl._body[:size2]))["locations"]
    body2 = bytes(gl._body[:size2])
    n1, ok1, size1, _o, eof1 = gl.read_batch(path1, 0)
    locs1 = json.loads(bytes(gl._body[:size1]))["locations"]
    cnt = gl.count_points()
    gl._append_bad(path2, 0, os.path.getsize(path2))
    with open(path2 + ".bad") as f:
        bad2 = f.read()
    nb, okb, sizeb, _o, _e = gl.read_batch(path2 + ".bad", 0)
    locsb = json.loads(bytes(gl._body[:sizeb]))["locations"]
finally:
    gl.LOG_DIR = saved_dir
    gl.log_reset()
    shutil.rmtree(t2_td, ignore_errors=True)
check("TRK2: upload JSON - accuracy from acc, speed in m/s, altitude",
      (n2, ok2, eof2) == (5, 5, True)
      and locs2[0]["geometry"]["coordinates"] == [19.040246, 47.497912]
      and locs2[0]["properties"] == {
          "timestamp": "2026-10-31T12:00:00Z", "altitude": 123.5,
          "horizontal_accuracy": 2.0, "speed": 1.4,
          "device_id": gl.DEVICE_ID}
      and locs2[4]["properties"]["horizontal_accuracy"] == 6.0
      and "speed" not in locs2[4]["properties"]
      and b'"horizontal_accuracy":2.0,"speed":1.4,"device_id"' in body2,
      repr(body2[:300]))
check("TRK2: TRK1 lines still read as before (hdop * HDOP_M, no speed)",
      (n1, ok1, eof1) == (2, 2, True)
      and locs1[0]["properties"]["horizontal_accuracy"] == 6.0
      and locs1[1]["properties"]["horizontal_accuracy"] == 4.0
      and "speed" not in locs1[1]["properties"], json.dumps(locs1)[:300])
check("TRK2: count_points and the .bad copy take TRK2 lines",
      cnt == 7 and bad2.count("\n") == 5 and not bad2.startswith("#")
      and (nb, okb) == (5, 5) and locsb[0]["properties"]["speed"] == 1.4,
      "cnt=%d bad=%r" % (cnt, bad2[:80]))
# TRK2-READ: odd fields of a TRK2 line are dropped or the point skipped as
# they are on TRK1 lines; a 6th comma is no point line
rb2 = tempfile.mkdtemp(prefix="trk2r-")
try:
    p_ = os.path.join(rb2, "20261031_120000.trk")
    with open(p_, "wb") as f:
        f.write(b"#TRK2\n"
                b"47.5,19.0,,1.25,inf,20261031T120000Z\n"
                b"47.5,19.0,,,,20261031T120001Z\n"
                b"47.5,19.0,,\xff,,20261031T120002Z\n"
                b"47.5,19.0,,1.0,2.0,,20261031T120003Z\n"
                b"47.5,19.0,,x,02.50,20261031T120004Z\n#END\n")
    nr, okr, sizer, _o, _e = gl.read_batch(p_, 0)
    locr = json.loads(bytes(gl._body[:sizer]))["locations"]
finally:
    shutil.rmtree(rb2, ignore_errors=True)
check("TRK2-READ: canonical numbers, empty/inf/text fields left out, a bad "
      "byte or a 6th comma skips the line",
      (nr, okr) == (4, 3)
      and locr[0]["properties"].get("horizontal_accuracy") == 1.2
      and "speed" not in locr[0]["properties"]
      and "horizontal_accuracy" not in locr[1]["properties"]
      and locr[2]["properties"].get("speed") == 2.5
      and "horizontal_accuracy" not in locr[2]["properties"],
      repr((nr, okr, locr)))
t2g = trk2gpx.convert(["#TRK2\n",
                       "47.497912,19.040246,123.5,1.2,1.4,20261031T120000Z\n",
                       "47.5,19.0,,,,20261031T120001Z\n",
                       "47.5,19.0,10.0,0.9,20261031T120002Z\n"], "x")
check("TRK2: trk2gpx reads TRK2 lines (acc and speed as extensions)",
      'xmlns:esp="' in t2g
      and '<trkpt lat="47.497912" lon="19.040246"><ele>123.5</ele><time>'
          '2026-10-31T12:00:00Z</time><extensions><esp:acc>1.2</esp:acc>'
          '<esp:speed>1.4</esp:speed></extensions></trkpt>' in t2g
      and '<time>2026-10-31T12:00:01Z</time></trkpt>' in t2g
      and '<hdop>0.9</hdop></trkpt>' in t2g, t2g)
check("TRK2: trk2gpx output of TRK1 lines unchanged (no extension namespace)",
      "xmlns:esp" not in trk2gpx.convert(
          ["47.5,19.0,10.0,0.9,20261031T120002Z\n"], "x"))
# T2G-DAMAGE: a .trb's delta record end scan ran to the end of a 0xFF run
# for each of its bytes (16 KB took ~12 s, 256 KB ~2 h); a keyframe "=#END"
# ended the track (the logger's _rd_footer takes the raw footer only); a
# binary .trb with no point got the "(CRLF line ends?)" hint
_t2g_kf = b"=47.500000,19.000000,120.0,0.9,20261101T100000Z\n"
_t2g_t0 = time.perf_counter()
_t2g_ff = len(list(trk2gpx.read_points(trk2gpx.trb_lines(
    b"#TRKB\n" + _t2g_kf + b"\xff" * 16384 + b"\n" * 40 + _t2g_kf + bytes([0x80]) + b"#END\n"))))
_t2g_dt = time.perf_counter() - _t2g_t0
_t2g_end = len(list(trk2gpx.read_points(trk2gpx.trb_lines(
    b"#TRKB\n" + _t2g_kf + b"=#END\n" + _t2g_kf.replace(b"100000Z", b"100005Z")
    + b"#END\n"))))
_t2g_td = tempfile.mkdtemp(prefix="t2g-")
_t2g_p = os.path.join(_t2g_td, "x.trb")
with builtins.open(_t2g_p, "wb") as f:
    f.write(b"#TRKB\n=bad\n" + bytes([0x86, 0x0D, 0x0A]) + b"#END\n")
_t2g_r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "trk2gpx.py"),
                         _t2g_p], capture_output=True, text=True)
shutil.rmtree(_t2g_td, True)
check("T2G-DAMAGE: trk2gpx reads past a 16 KB 0xFF run in well under 1.5 s "
      "(both keyframes and the delta kept); a keyframe \"=#END\" is no footer; a "
      "binary .trb without points gets no CRLF hint",
      _t2g_ff == 3 and _t2g_dt < 1.5 and _t2g_end == 2
      and "no valid points" in _t2g_r.stderr and "CRLF" not in _t2g_r.stderr,
      repr((_t2g_ff, round(_t2g_dt, 2), _t2g_end, _t2g_r.stderr[-200:])))

# RING-LINE: the way out rebuilt from the departure ring is the line
# _sample_line writes (single precision: mpy_unix_logger)
def ring_nmea():
    gl._rcv.reset()
    gl.log_reset()
    gl.log["still"] = sl = gl._still_state()
    sl.update(active=True, anchor=(47.5, 19.0), aref=(47.5, 19.0), n=10)
    want = []
    for k in range(gl.STILL_DEP_MAX + 7):
        tm = "10:%02d:%02d" % (k // 60, k % 60)
        gl.st.update(valid=True, date="2026-10-31", time=tm, fixtype=3,
                     lat=47.49791234567 + k * 0.0000271828,
                     lon=-0.31415 - k * 0.0000314159,
                     alt=-0.04 if k % 3 else 123.45 + k,
                     hdop=1.25 + k % 3 if k % 5 else None, hdop_at=_clock[0],
                     std=None)
        want.append(gl._sample_line(_clock[0], None, None)[1])
        gl._ring_add(sl, _clock[0], (gl.st["lat"], gl.st["lon"]), 10.0 + k)
    gl.log["batch"] = []
    gl.log["file"] = "/nonexistent/x.trb"
    gl._still_leave()
    got = list(gl.log["batch"])
    gl.log_reset()
    return want[-gl.STILL_DEP_MAX:], got


w1, g1 = ring_nmea()
check("RING-LINE: the way out is the line _sample_line writes",
      w1 == g1 and len(g1) == gl.STILL_DEP_MAX and g1[1].count(",") == 4
      and g1[1].startswith("47.498130,-0.314401,"),
      repr([(a, b) for a, b in zip(w1, g1) if a != b][:2]))
gl._rcv.reset()

# HIST: the day history the status page draws - each point once it is
# uploaded, appended to HIST_DIR/<UTC day>.trb (the track file is deleted
# then), the newest HIST_DAYS days kept, served by /hist?d=&o= as its text
# lines. A day begun as text (.trk, older firmware) stays text.
import tempfile as _tf
_hist_saved = (gl.HIST_DIR, gl.LOG_DIR, gl.HIST_REPLY)
_hd = _tf.mkdtemp(prefix="hist-")
gl.HIST_DIR = os.path.join(_hd, "hist")
gl.LOG_DIR = _hd


def _hl(day, hms, lat=47.185):
    return "%.6f,18.427300,100.0,2,1.4,%sT%sZ\n" % (lat, day, hms)


def _hraw(day, ext=".trb"):
    try:
        with builtins.open(os.path.join(gl.HIST_DIR, day + ext), "rb") as f:
            return f.read()
    except OSError:
        return None


def _hpts(data):
    """The point lines a day file's bytes hold: a .trb decoded by trk2gpx
    (apart from the logger's own decoder), a .trk as it is."""
    if data is None:
        return None
    if not data.startswith(b"#TRKB\n"):
        return data.decode()
    return "".join(x for x in trk2gpx.trb_lines(data)
                   if x[:1] != "#" and x != "-\n")


def _hread(day):
    return _hpts(_hraw(day))


def _hkb(ls):
    """The .trb records a flush writes for the text lines ls."""
    return bytes(_kb_encode(ls, len(ls), None))


def _drive(day, n, t0=36000, fmt=2, seed=1):
    """n lines of a drive on the UTC day (YYYYMMDD) from t0 s into it, as
    _sample_line writes them: 1 Hz (now and then a second skipped), ~45
    km/h with turns and stops, ele/acc/speed changing as a receiver's do.
    fmt 2: lat,lon,ele,acc,speed; 1: lat,lon,ele,hdop."""
    import random
    r = random.Random(seed)
    t = (gl._days(int(day[:4]), int(day[4:6]), int(day[6:]))
         - gl.EPOCH_DAYS) * 86400 + t0
    la, lo, el, hd, v, acc = 471853560, 184269340, 1203, 0.6, 12.0, 21
    out = []
    for i in range(n):
        v = min(max(v + r.uniform(-1.2, 1.2), 0.0), 25.0)
        if i % 300 > 280:
            v = max(v - 3, 0.0)          # (a stop at a light)
        hd += r.uniform(-0.08, 0.08)
        la += int(v * math.cos(hd) * 89.8)
        lo += int(v * math.sin(hd) * 132.1)
        el += r.choice((-1, 0, 0, 0, 1))
        if r.random() < 0.2:
            acc = min(max(acc + r.choice((-1, 1)), 9), 60)
        s = gl._stamp_s(t)[1]
        if fmt == 2:
            out.append("%s,%s,%.1f,%.1f,%.1f,%s\n" % (
                _i7(la), _i7(lo), el / 10, acc / 10, v * 3.6, s))
        else:
            out.append("%s,%s,%.1f,%.1f,%s\n" % (
                _i7(la), _i7(lo), el / 10, acc / 10, s))
        t += 2 if r.random() < 0.03 else 1
    return out


class _HConn:
    def __init__(self):
        self.sent = b""

    def settimeout(self, t):
        pass

    def sendall(self, b):
        self.sent += bytes(b)


def _hget(q):
    """-> (status line, {header: value}, body) of GET /hist?q."""
    c = _HConn()
    gl._web_reply(c, b"GET /hist?" + q + b" HTTP/1.1\r\nX-GPS: 1\r\n\r\n")
    head, _, body = c.sent.partition(b"\r\n\r\n")
    hs = head.split(b"\r\n")
    hd = {}
    for h in hs[1:]:
        k, _, v = h.partition(b": ")
        hd[k.decode()] = v.decode()
    return hs[0], hd, body


def _hpage(day, o=0, most=10000):
    """Page through a day as the page does: from o, then from each reply's
    X-Hist-Next while it is short of X-Hist-End -> (the text, the replies:
    (o, next, end, body length, Content-Length))."""
    text, reps = b"", []
    for _ in range(most):
        st_, hd, body = _hget(b"d=%s&o=%d" % (day.encode(), o))
        if st_ != b"HTTP/1.0 200 OK" or "X-Hist-Next" not in hd:
            reps.append((o, None, None, len(body), None))
            break
        nx, end = int(hd["X-Hist-Next"]), int(hd["X-Hist-End"])
        reps.append((o, nx, end, len(body), int(hd["Content-Length"])))
        text += body
        if nx >= end or nx <= o:
            break
        o = nx
    return text.decode("latin-1"), reps


def _hok(line):
    """A line the page draws (histParse): 5+ fields, a 16-char time last,
    numbers first."""
    f = line.rstrip("\n").split(",")
    try:
        return len(f) >= 5 and len(f[-1]) == 16 and f[0] != "" and (
            float(f[0]) == float(f[0]) and float(f[1]) == float(f[1]))
    except ValueError:
        return False


try:
    lines = [_hl("20261030", "235958"), _hl("20261030", "235959"),
             _hl("20261031", "000000"), _hl("20261031", "000001")]
    hist_add(lines + ["not written\n"], 4)
    hist_add([_hl("20261031", "000002")], 1)
    h30, h31 = _hread("20261030"), _hread("20261031")
    check("HIST: lines go to their own UTC day's .trb, appended, only "
          "lines[:k]",
          h30 == "".join(lines[:2])
          and h31 == "".join(lines[2:]) + _hl("20261031", "000002")
          and _hraw("20261031", ".trk") is None, repr((h30, h31)))
    check("HIST: a day file is a .trb track: the header, each append the "
          "records a flush writes (a keyframe first: any append start is a "
          "decode start), one footer at the end (overwritten by the next)",
          _hraw("20261031") == b"#TRKB\n" + _hkb(lines[2:4])
          + _hkb([_hl("20261031", "000002")]) + b"#END\n",
          repr(_hraw("20261031")))
    for d_ in range(1, 10):               # 9 old (text) days, then a new one
        with open(os.path.join(gl.HIST_DIR, "202610%02d.trk" % d_), "w") as f:
            f.write(_hl("202610%02d" % d_, "120000"))
    with open(os.path.join(gl.HIST_DIR, "20261031.trk"), "w") as f:
        f.write(_hl("20261031", "120000"))   # (a day as text and .trb: one day)
    hist_add([_hl("20261101", "080000")], 1)
    kept = sorted(os.listdir(gl.HIST_DIR))
    check("HIST: a new day's file drops the days beyond HIST_DAYS (.trk "
          "and .trb alike; a day written as both counts once)",
          len(kept) == gl.HIST_DAYS + 1 and kept[-1] == "20261101.trb"
          and kept[0] == "20261006.trk" and "20261030.trb" in kept
          and "20261031.trk" in kept and "20261031.trb" in kept,
          repr(kept))
    os.remove(os.path.join(gl.HIST_DIR, "20261031.trk"))
    free_saved = gl.free
    gl.free = lambda: gl.MIN_FREE
    try:
        hist_add([_hl("20261101", "080001")], 1)
    finally:
        gl.free = free_saved
    check("HIST: nothing written while the flash is nearly full",
          _hread("20261101") == _hl("20261101", "080000"))
    # flush: a .trb's points are on the flash once, in the track file; the
    # history gets them when they are up (they were written twice, and a
    # day offline filled the flash twice as fast)
    online(_hd)
    gl.LOG_DIR = _hd
    h0 = _hread("20261101")
    gl.log["file"] = os.path.join(_hd, "20261101_090000" + gl.TRB)
    fl = [_hl("20261101", "090000"), _hl("20261101", "090001", 47.186)]
    gl.log["batch"] = list(fl)
    gl.flush()
    check("HIST: flush writes the track, not the day history",
          _hread("20261101") == h0
          and gl.log["batch"] == [] and gl.log["points"] == 2,
          repr(_hread("20261101")))
    gl.log["file"] = None                 # (closed: pending)
    _post_code[0] = 500
    pump()
    check("HIST: a failed upload adds nothing",
          _hread("20261101") == h0, repr(_hread("20261101")))
    _post_code[0] = 201
    pump()
    check("HIST: a .trb's uploaded points go to the day history, once, as its records",
          _hread("20261101") == h0 + "".join(fl)
          and not os.path.exists(os.path.join(_hd, "20261101_090000" + gl.TRB))
          and _hraw("20261101").endswith(_hkb(fl) + b"#END\n"),
          repr(_hraw("20261101")))
    pump()
    check("HIST: ... and not again", _hread("20261101") == h0 + "".join(fl))
    # a .trk from older firmware: its points went when written, not again
    h0 = _hread("20261101")
    with builtins.open(os.path.join(_hd, "20261101_090100.trk"), "wb") as f:
        f.write((HEADER + "".join(fl) + gl.FOOTER).encode())
    pump()
    check("HIST: an uploaded .trk adds nothing (older firmware's: in the history "
          "already)", _hread("20261101") == h0
          and not os.path.exists(os.path.join(_hd, "20261101_090100.trk")),
          repr(_hread("20261101")))
    os.remove(os.path.join(gl.HIST_DIR, "20261101.trb"))
    hist_add([_hl("20261101", "080000")], 1)
    gl.log_reset()

    # an uploaded batch across midnight: each day's file gets its part,
    # each part a keyframe first
    mb = os.path.join(_hd, "mid.trb")
    ml = _drive("20261102", 6, t0=86397)
    with builtins.open(mb, "wb") as f:
        f.write(b"#TRKB\n" + _hkb(ml) + b"#END\n")
    gl._hist_batch(mb, 0, os.path.getsize(mb), None)
    os.remove(mb)
    ma = [x for x in ml if x[-17:-9] == "20261102"]
    check("HIST: a batch across midnight goes to both days' files, each "
          "part a keyframe first",
          0 < len(ma) < len(ml)
          and _hraw("20261102") == b"#TRKB\n" + _hkb(ma) + b"#END\n"
          and _hraw("20261103") == b"#TRKB\n" + _hkb(ml[len(ma):])
          + b"#END\n",
          repr((_hraw("20261102"), _hraw("20261103"))))

    full = _hread("20261101").encode()
    a = _hget(b"d=20261101&o=0")
    end = _hget(b"d=20261101&o=99999")
    bad = [_hget(q)[0] for q in (b"d=2026110&o=0", b"d=../../x&o=0",
                                 b"d=20261101&o=-1", b"d=20261101&o=x",
                                 b"d=20250101&o=0")]
    rw = _hraw("20261101")
    check("HIST-WEB: /hist?d=&o= sends the day's .trb as its text lines "
          "(Content-Length), X-Hist-Next where to ask from next, X-Hist-End "
          "where its records end (the footer's start); an o past it: none",
          a[0] == b"HTTP/1.0 200 OK" and a[2] == full
          and a[1].get("Content-Length") == str(len(full))
          and a[1].get("X-Hist-Next") == a[1].get("X-Hist-End")
          == str(len(rw) - 5) and end[0] == b"HTTP/1.0 200 OK"
          and end[2] == b"" and end[1].get("X-Hist-Next") == str(len(rw) - 5),
          repr((a, end)))
    nob = _hget(b"d=20250101&o=0")
    badt = [_hget(b"d=20261101&o=0&t=" + q)[0]
            for q in (b"99", b"240000", b"126000", b"12000x", b"")]
    check("HIST-WEB: a bad day, offset or t is a 404; a day without a file "
          "a 204 with no body (the page asks for today's before its first "
          "point: a 404 was a console error every minute)",
          bad[:4] == [b"HTTP/1.0 404 Not Found"] * 4
          and bad[4] == nob[0] == b"HTTP/1.0 204 No Content"
          and nob[2] == b"" and badt == [b"HTTP/1.0 404 Not Found"] * 5,
          repr((bad, nob, badt)))

    # a realistic day: 1 Hz drives uploaded in batches of UPLOAD_BATCH, a
    # TRK1 track among them, and lines the encoder keeps as keyframes (no
    # number as it prints, more than 9 digits): the replies together are
    # exactly the text history, each line once
    day = "20261104"
    dl = (_drive(day, 1500, t0=25200) + _drive(day, 130, t0=40000, fmt=1)
          + ["47.1850000,18.4273,100.00,2,1.4,20261104T120000Z\n",
             "47.1234567891,18.4,1,2,3,20261104T120001Z\n",
             "-0.000001,-0.000001,,1.2,20261104T120002Z\n"]
          + _drive(day, 900, t0=61200, seed=2))
    for i in range(0, len(dl), gl.UPLOAD_BATCH):
        hist_add(dl[i:i + gl.UPLOAD_BATCH],
                     len(dl[i:i + gl.UPLOAD_BATCH]))
    raw = _hraw(day)
    txt, reps = _hpage(day)
    gl.HIST_REPLY = 2000
    try:
        txt2, reps2 = _hpage(day)
    finally:
        gl.HIST_REPLY = _hist_saved[2]
    big = 65 * max(len(x) for x in dl)
    check("HIST-WEB: a day read reply by reply is exactly its text lines, "
          "each once (16 KB replies and 2 KB ones)",
          txt == txt2 == "".join(dl) == _hread(day) and len(reps) > 5
          and len(reps2) > 40, repr((len(txt), len(txt2), len(reps))))
    check("HIST-WEB: each reply stops before a keyframe once HIST_REPLY "
          "bytes are out (the last one at X-Hist-End), its Content-Length "
          "what it sent",
          all(n_ == cl and (raw[nx:nx + 1] == b"=" or nx == e_)
              and (nx == e_ or HIST_REPLY_ <= n_ <= HIST_REPLY_ + big)
              for HIST_REPLY_, rr in ((16384, reps), (2000, reps2))
              for o_, nx, e_, n_, cl in rr)
          and reps[-1][1] == reps[-1][2] == len(raw) - 5,
          repr((reps[:3], reps2[:3])))

    # HIST-SEEK: /hist?t=HHMMSS finds where the points from that UTC time
    # on begin by the keyframes' text alone (a local day east of UTC asks
    # only for its UTC day before's last hour), then the page reads on
    def _hsec(x):
        return int(x[-8:-6]) * 3600 + int(x[-6:-4]) * 60 + int(x[-4:-2])
    seek_bad = []
    for hms in ("000000", "065959", "070000", "071000", "090000",
                "113000", "120001", "163000", "170500", "235959"):
        q = hms.encode()
        sk = _hget(b"d=%s&o=0&t=%s" % (day.encode(), q))
        off = int(sk[1].get("X-Hist-Next", -1))
        tx_, _ = _hpage(day, off)
        t_ = int(hms[:2]) * 3600 + int(hms[2:4]) * 60 + int(hms[4:])
        want = [x for x in dl if _hsec(x) >= t_]
        got = [x for x in tx_.splitlines(True) if _hsec(x) >= t_]
        if not (sk[0] == b"HTTP/1.0 200 OK" and sk[2] == b""
                and sk[1].get("Content-Length") == "0"
                and sk[1].get("X-Hist-Seek") == "0"
                and (off == 0 or raw[off:off + 1] == b"=")
                and got == want
                and (t_ < 25200 + 600 or off > 0)
                and len(tx_) <= len("".join(dl))):
            seek_bad.append((hms, off, len(got), len(want)))
    s1 = _hget(b"d=%s&o=0&t=163000" % day.encode())
    gl.HIST_SEEK_MS = -1                 # (out of time after 64 records)
    try:
        o_, steps = 0, 0
        while steps < 500:
            r_ = _hget(b"d=%s&o=%d&t=163000" % (day.encode(), o_))
            steps += 1
            o_ = int(r_[1]["X-Hist-Next"])
            if r_[1]["X-Hist-Seek"] == "0":
                break
    finally:
        gl.HIST_SEEK_MS = 1500
    check("HIST-SEEK: /hist?t= answers no lines and the last keyframe at or "
          "before t (X-Hist-Next), from which every point from t on is "
          "read; out of time: X-Hist-Seek 1, asked again from there, the "
          "same place in the end",
          not seek_bad and int(s1[1]["X-Hist-Next"]) > len(raw) // 2
          and o_ == int(s1[1]["X-Hist-Next"]) and steps > 3,
          repr((seek_bad, s1[1], o_, steps)))
    # a late append (an earlier batch uploaded after a later one): the seek
    # stops at the keyframe that goes back in time, nothing after it lost
    lday = "20261109"
    la_ = _drive(lday, 200, t0=36000)
    lb_ = _drive(lday, 200, t0=82800, seed=5)
    lc_ = _drive(lday, 200, t0=79200, seed=6)
    for part in (la_, lb_, lc_):
        hist_add(part, len(part))
    lsk = _hget(b"d=%s&o=0&t=230000" % lday.encode())
    ltx, _ = _hpage(lday, int(lsk[1]["X-Hist-Next"]))
    lwant = [x for x in la_ + lb_ + lc_ if _hsec(x) >= 82800]
    check("HIST-SEEK: a late append's earlier points after a later batch: "
          "every point from t on still read",
          [x for x in ltx.splitlines(True) if _hsec(x) >= 82800] == lwant
          and int(lsk[1]["X-Hist-Next"]) > 0, repr(lsk[1]))
    # HIST-SPAN: each day's first and last point (s into the UTC day) for
    # the page's day picker: one day read a call, kept with its size
    gl._hsp.clear()
    gl._hd[1] = None
    sp1 = gl._hist_spans()
    sp2 = gl._hist_spans()
    for _ in range(12):
        sp3 = gl._hist_spans()
    want_sp = [min(_hsec(x) for x in dl), max(_hsec(x) for x in dl)]
    lsp = [min(_hsec(x) for x in la_), max(_hsec(x) for x in la_ + lb_ + lc_),
           1]
    n_before = len(sp3)
    hist_add([_hl(day, "231500")], 1)
    sp4 = gl._hist_spans()
    js_ = json.loads(_web_json())
    check("HIST-SPAN: status.json day_span: a .trb day's first and last "
          "point, one day read a call, read again when its file grows (a "
          "late append: exact, and a third item 1)",
          len(sp1) == 1 and len(sp2) == 2 and sp3.get(day) == want_sp
          and sp3.get(lday) == lsp
          and n_before >= 3
          and sp4.get(day) == [want_sp[0], 23 * 3600 + 900]
          and js_.get("day_span", {}).get(day) == [want_sp[0], 23 * 3600 + 900],
          repr((sp1, sp2, sp3, sp4, js_.get("day_span"))))
    # HIST-SPAN-LATE: the first append is not the earliest (a 23:10 UTC
    # drive uploaded first, the morning's held back): the earliest keyframe
    # is the first point, the latest one's deltas the last, though later
    # (earlier-timed) keyframes follow it in the file. Before: the first in
    # the file and the last one's deltas (the morning's local day was not
    # offered by the picker)
    l2 = "20261127"
    l2a = _drive(l2, 200, t0=83400, seed=7)
    l2b = _drive(l2, 200, t0=28800, seed=8)
    for part in (l2a, l2b):
        hist_add(part, len(part))
    gl._hsp.clear()
    gl._hd[1] = None
    for _ in range(12):
        sp7 = gl._hist_spans()
    l2want = [min(_hsec(x) for x in l2a + l2b),
              max(_hsec(x) for x in l2a + l2b), 1]
    # (/hist says whether the file as it is now is in time order: the page
    # stops a past day early on a 0 only; none for a file not scanned at
    # this size)
    xl_ = [_hget(b"d=%s&o=0" % d_.encode())[1].get("X-Hist-Late") for d_ in (l2, day)]
    hist_add([_hl(l2, "235000")], 1)
    xl_.append(_hget(b"d=%s&o=0" % l2.encode())[1].get("X-Hist-Late"))
    check("HIST-LATE-HEAD: /hist's X-Hist-Late: 1 for a file out of time order, "
          "0 in order, none once the file grew (not scanned at this size)",
          xl_ == ["1", "0", None], repr(xl_))
    # (a day scanned in order, then grown by a late append: the scan goes on
    # from its old end, pk carried, and marks it late)
    l3 = "20261128"
    l3a = _drive(l3, 120, t0=36000, seed=9)
    hist_add(l3a, len(l3a))
    gl._hd[1] = None
    for _ in range(12):
        sp8 = gl._hist_spans().get(l3)
    l3b = _drive(l3, 120, t0=28800, seed=10)
    hist_add(l3b, len(l3b))
    gl._hd[1] = None
    _l3_at, _l3_open = [], gl._rd_open
    try:
        gl._rd_open = lambda o_: (_l3_at.append(o_), _l3_open(o_))
        for _ in range(12):
            sp9 = gl._hist_spans().get(l3)
    finally:
        gl._rd_open = _l3_open
    check("HIST-SPAN-LATE-GROWN: a day in order grown by a late append is "
          "scanned on from its old end and marked late",
          sp8 == [min(_hsec(x) for x in l3a), max(_hsec(x) for x in l3a)]
          and sp9 == [min(_hsec(x) for x in l3b), max(_hsec(x) for x in l3a), 1]
          and _l3_at and 0 not in _l3_at, repr((sp8, sp9, _l3_at[:3])))
    # (a batch drawn again under its own keyframe, a reset between the draw
    # and its commit: the shorter copy after the longer, or the longer
    # after the shorter; the last point the longer one's either way)
    tie_ = []
    for d_, ks_ in (("20261123", (60, 30)), ("20261124", (30, 60))):
        p_ = _drive(d_, 60, t0=36000, seed=11)
        for k_ in ks_:
            hist_add(p_, k_)
        gl._hd[1] = None
        for _ in range(12):
            sp_ = gl._hist_spans().get(d_)
        tie_.append(sp_ == [min(_hsec(x) for x in p_), max(_hsec(x) for x in p_), 1])
    check("HIST-SPAN-TIE: a batch drawn again under the same keyframe: the "
          "longer copy's last point, marked late", tie_ == [True, True], repr(tie_))
    for d_ in (l2, l3, "20261123", "20261124"):
        os.remove(gl.HIST_DIR + "/" + d_ + gl.TRB)   # (the day lists after: as before)
        gl._hsp.pop(d_, None)
    gl._hd[1] = None
    check("HIST-SPAN-LATE: a late append whose first append is not the "
          "earliest: the earliest keyframe and the latest point (not the "
          "file's first keyframe, nor the last keyframe's deltas), marked 1",
          sp7.get(l2) == l2want and sp7.get(day) == [want_sp[0], 23 * 3600 + 900],
          repr((sp7.get(l2), l2want)))
    # HIST-SPAN-RESUME: a scan HIST_SEEK_MS cuts short goes on at the next
    # call from where it got to, and a grown day is read from its old end
    # only (before: a long day had no span for good, a growing one was read
    # from 0 at each poll)
    _hs_ms, _hs_open = gl.HIST_SEEK_MS, gl._rd_open
    _hs_at = []
    try:
        gl.HIST_SEEK_MS = -1             # out after every 64 records
        gl._rd_open = lambda o: (_hs_at.append(o), _hs_open(o))
        gl._hsp.clear()
        gl._hd[1] = None
        calls = 0
        while calls < 400 and day not in gl._hist_spans():
            calls += 1
        sp5 = gl._hist_spans().get(day)
        starts = sorted(set(o for o in _hs_at if o))
        gl.HIST_SEEK_MS = _hs_ms
        old_end = gl._hsp[day][5]
        hist_add([_hl(day, "234500")], 1)
        del _hs_at[:]
        sp6 = gl._hist_spans().get(day)
        first_open = _hs_at[0] if _hs_at else None
    finally:
        gl.HIST_SEEK_MS, gl._rd_open = _hs_ms, _hs_open
    check("HIST-SPAN-RESUME: a day scan cut short by HIST_SEEK_MS goes on "
          "where it stopped until the span is there; a grown day is scanned "
          "from its old end on",
          sp5 == [want_sp[0], 23 * 3600 + 900] and calls > 3
          and len(starts) >= calls - 1
          and sp6 == [want_sp[0], 23 * 3600 + 2700]
          and first_open == old_end and old_end > 0,
          repr((sp5, sp6, calls, len(starts), first_open, old_end)))
    # the page asks from where it got to while a batch is added; then a
    # minute later only for what is new (from X-Hist-End: the new append's
    # keyframe overwrote the footer there)
    day = "20261105"
    pl = _drive(day, 400, t0=30000)
    hist_add(pl[:200], 200)
    gl.HIST_REPLY = 2000
    try:
        st1, h1, b1 = _hget(b"d=%s&o=0" % day.encode())
        hist_add(pl[200:300], 100)
        t2, r2 = _hpage(day, int(h1["X-Hist-Next"]))
        e2 = r2[-1][2]
        st3, h3, b3 = _hget(b"d=%s&o=%d" % (day.encode(), e2))
        hist_add(pl[300:], 100)
        t4, r4 = _hpage(day, e2)
    finally:
        gl.HIST_REPLY = _hist_saved[2]
    check("HIST-WEB: an append while the page reads the day: no line lost "
          "or twice; at the end only what is new",
          b1.decode() + t2 + b3.decode() + t4 == "".join(pl)
          and int(h1["X-Hist-Next"]) < int(h1["X-Hist-End"])
          and b3 == b"" and h3["X-Hist-Next"] == str(e2)
          and t4 == "".join(pl[300:]),
          repr((len(b1), len(t2), len(b3), len(t4))))

    # a cut last append (ENOSPC mid-write, power gone before the footer):
    # the next append starts after HIST_SEP (it ends any record cut there:
    # its first varint is no keyframe's "=") and is read whole; the cut
    # record and the half keyframe are no points, none made up
    day = "20261106"
    ca = _drive(day, 130, t0=30000)
    cb = _drive(day, 20, t0=40000, seed=3)
    for i in range(0, 130, 50):
        hist_add(ca[i:i + 50], len(ca[i:i + 50]))
    craw = _hraw(day)
    last = len(b"#TRKB\n" + _hkb(ca[:50]) + _hkb(ca[50:100]))
    cpath = os.path.join(gl.HIST_DIR, day + ".trb")
    bad_cuts = []
    for cut in range(last, len(craw)):
        with builtins.open(cpath, "wb") as f:
            f.write(craw[:cut])
        pre = _hpts(craw[:cut])          # (trk2gpx: what the cut part holds)
        k = pre.count("\n")
        t0_, r0_ = _hpage(day)           # (the page, before the next append)
        hist_add(cb, len(cb))
        t1_, r1_ = _hpage(day)
        tn_, _ = _hpage(day, r0_[-1][1])
        t1v = "".join(x for x in t1_.splitlines(True) if _hok(x))
        tnv = "".join(x for x in tn_.splitlines(True) if _hok(x))
        hist_add(ca[:2], 2)          # (the next append: no HIST_SEP)
        ok = (pre == "".join(ca[:k]) and k >= 100
              and "".join(x for x in t0_.splitlines(True) if _hok(x)) == pre
              and t1v == pre + "".join(cb) and tnv == "".join(cb)
              and _hraw(day).endswith(_hkb(cb) + _hkb(ca[:2]) + b"#END\n")
              and _hraw(day).count(gl.HIST_SEP) == (cut < len(craw)))
        if not ok:
            bad_cuts.append(cut)
    with builtins.open(cpath, "wb") as f:
        f.write(craw)
    check("HIST-CUT: an append cut at any byte of the last one: the next "
          "append and every point before the cut are read, nothing made up "
          "(%d cuts)" % (len(craw) - last), not bad_cuts, repr(bad_cuts[:8]))

    # an erased block (0xFF) in a day: no keyframe for 40 KB. A reply still
    # stops after HIST_REPLY / 4 bytes of the file (anywhere while no
    # keyframe holds: nothing decodes there) and the lines after it are read
    day = "20261107"
    el_ = _drive(day, 120, t0=30000)
    hist_add(el_[:60], 60)
    with builtins.open(os.path.join(gl.HIST_DIR, day + ".trb"), "r+b") as f:
        f.seek(-5, 2)
        f.write(b"\xff" * 40000)         # (no footer: the next append's
    hist_add(el_[60:], 60)           # HIST_SEP ends the block)
    te, re_ = _hpage(day)
    check("HIST-WEB: an erased block of 40 KB in a day is read in "
          "HIST_REPLY / 4 steps, the lines around it whole",
          te == "".join(el_) and len(re_) >= 10
          and all(nx - o_ <= gl.HIST_REPLY // 4 + 64
                  for o_, nx, e_, n_, cl in re_),
          repr(re_))

    # a long day: one reply reads about HIST_REPLY of text whatever the
    # day's length, feeding the WDT as it goes (a 6 h drive: 21600 points)
    day = "20261108"
    ll = _drive(day, 21600, t0=21600, seed=4)
    for i in range(0, len(ll), 600):
        hist_add(ll[i:i + 600], 600)
    dog = WDT(timeout=gl.WDT_TIMEOUT)
    gl._wdt = dog
    try:
        import tracemalloc
        tracemalloc.start()
        rl = _hget(b"d=%s&o=0" % day.encode())
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        fed = dog.fed
        tl_, rr_ = _hpage(day)
    finally:
        gl._wdt = None
    check("HIST-WEB: a 6 h day: a reply is ~HIST_REPLY (the WDT fed as it "
          "decodes, no list of the day in RAM), every point once over all",
          16384 <= len(rl[2]) <= 16384 + big and fed >= 2 * 330 // 64
          and peak < 64 * 1024 and tl_ == "".join(ll)
          and len(_hraw(day)) < 9 * len(ll),
          repr((len(rl[2]), fed, peak, len(_hraw(day)) / len(ll))))
    # the flash it takes: an uploaded .trb's batches (UPLOAD_BATCH points)
    # are the appends, a keyframe each
    sz_t = sum(len(x) for x in ll)
    sz_b = len(_hraw(day))
    sz_u = 11 + sum(len(_hkb(ll[i:i + gl.UPLOAD_BATCH]))
                    for i in range(0, len(ll), gl.UPLOAD_BATCH))
    print("HIST-SIZE: a 1 Hz drive's day history: %.1f B a point as text, "
          "%.1f as .trb in %d-point appends, %.1f in 600-point ones" % (
              sz_t / len(ll), sz_u / len(ll), gl.UPLOAD_BATCH,
              sz_b / len(ll)))
    check("HIST-SIZE: a 1 Hz drive's day history is under a sixth of its "
          "text as .trb (uploaded in UPLOAD_BATCH appends)",
          sz_u * 6 < sz_t and sz_b < sz_u, repr((sz_t, sz_u, sz_b)))

    # older firmware's text days: listed with the .trb ones, served as
    # they are (no X-Hist-Next: the page counts bytes), and an append to
    # such a day stays text (no second file for a day, no conversion)
    gl._hd[1] = None
    tday = "20261103"
    with open(os.path.join(gl.HIST_DIR, "20261009.trk"), "w") as f:
        f.write(_hl("20261009", "120000"))
    ot = _hraw("20261009", ".trk")
    hist_add([_hl("20261009", "120001")], 1)
    ta = _hget(b"d=20261009&o=0")
    tb2 = _hget(b"d=20261009&o=10")
    days_ = gl._hist_days()
    check("HIST-MIGRATE: a .trk day (older firmware) is listed with the "
          ".trb days, served as text from byte o without X-Hist-Next, and "
          "appended to as text",
          ta[2] == ot + _hl("20261009", "120001").encode()
          and "X-Hist-Next" not in ta[1] and tb2[2] == ta[2][10:]
          and ta[1].get("Content-Length") == str(len(ta[2]))
          and _hraw("20261009") is None and _hraw(tday) is not None
          and "20261009" in days_ and tday in days_
          and days_ == sorted(set(days_)), repr((ta, days_)))
finally:
    gl.HIST_DIR, gl.LOG_DIR, gl.HIST_REPLY = _hist_saved
    shutil.rmtree(_hd, ignore_errors=True)
    gl._rcv.reset()

# HIST-FUTURE: the day history's "today" is the clock's UTC day, not the
# newest name: a line whose time leapt ahead (a digit flipped past the
# checksum) gets no day file, and under flash pressure a day after the
# clock's goes first while today's stays (it was the other way round).
_hf_dir = tempfile.mkdtemp()
_hf_saved = (gl.HIST_DIR, gl.log["clock"], gl.free, gl._ntp[0])
gl.HIST_DIR = os.path.join(_hf_dir, "hist")
os.mkdir(gl.HIST_DIR)
try:
    gl.log["clock"] = (gl._kb_time(b"20261115T120000Z", 0), gl._stamp())
    hf_today = gl._hist_today()
    hf_ = [None, False, False, None]
    for ln_ in (b"47.500000,19.000000,10.0,,20261125T120000Z\n",
                b"47.500000,19.000000,10.0,,20261115T115900Z\n"):
        gl._rbuf[0:len(ln_)] = ln_
        gl._hist_put(hf_, 0, len(ln_))
    gl._hist_close(hf_)
    hf_put = sorted(os.listdir(gl.HIST_DIR))
    for n_ in ("20261113.trb", "20261125.trb"):
        with builtins.open(os.path.join(gl.HIST_DIR, n_), "wb") as f:
            f.write(b"x")
    # Before a fix, a provisional clock behind the history must not
    # change which days are reclaimed when there is room after one day.
    _hf_gps = gl.log["clock"]
    gl.log["clock"] = None
    gl._ntp[0] = (gl._kb_time(b"20261113T120000Z", 0), gl._stamp())
    gl.free = lambda: (0 if os.path.exists(gl.HIST_DIR + "/20261113.trb")
                       else 10 ** 6)
    gl._hist_trim(10 ** 6)
    hf_provisional = sorted(os.listdir(gl.HIST_DIR))
    check("HIST-NTP: trim in date order without treating newer days as future",
          hf_provisional == ["20261115.trb", "20261125.trb"], repr(hf_provisional))
    for n_ in ("20261113.trb", "20261125.trb"):
        with builtins.open(os.path.join(gl.HIST_DIR, n_), "wb") as f:
            f.write(b"x")
    gl.log["clock"] = _hf_gps
    gl.free = lambda: 0                  # never enough: as far as it goes
    gl._hist_trim(10 ** 6)
    hf_trim = sorted(os.listdir(gl.HIST_DIR))
    # the HIST_DAYS window: a day past the clock's does not push a real old
    # day out of it when a new day's file is closed
    for n_ in os.listdir(gl.HIST_DIR):
        os.remove(os.path.join(gl.HIST_DIR, n_))
    _hf_days = ["202611%02d" % (15 - k_) for k_ in range(gl.HIST_DAYS)]
    for d_ in _hf_days + ["20261130"]:
        with builtins.open(os.path.join(gl.HIST_DIR, d_ + ".trb"), "wb") as f:
            f.write(b"x")
    gl.free = _hf_saved[2]
    os.remove(os.path.join(gl.HIST_DIR, "20261115.trb"))
    hf_w = [None, False, False, None]
    ln_ = b"47.500000,19.000000,10.0,,20261115T115900Z\n"
    gl._rbuf[0:len(ln_)] = ln_
    gl._hist_put(hf_w, 0, len(ln_))
    gl._hist_close(hf_w)
    hf_window = sorted(n_[:8] for n_ in os.listdir(gl.HIST_DIR))
finally:
    gl.HIST_DIR, gl.log["clock"], gl.free, gl._ntp[0] = _hf_saved
    shutil.rmtree(_hf_dir, ignore_errors=True)
