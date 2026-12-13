# Part 11 of the suite (tests/test_gps_logger.py runs it): see
# tests/suite/README.md. Run in the runner's namespace, in order.



gl.open = lambda p_, m_="r", *a_: _CeF(_open3(p_, m_, *a_)) if "+" in m_ else _open3(p_, m_, *a_)
try:
    _ce_r2 = gl._cut_to_footer(_ce_p, _ce_good, _ce_good)
finally:
    del gl.open
shutil.rmtree(_ce_dir, ignore_errors=True)
check("CUT-EQ: a damaged footer at the same size is written back; one in place is not",
      _ce_r is True and _ce_end == gl.FOOTER.encode() and _ce_r2 is True and _ce_w == [],
      repr((_ce_r, _ce_end, _ce_r2, _ce_w)))
# BAD-RESERVE / BAD-POS-STALE: on a flash under MIN_FREE (the recording
# stopped, the one track pending) a poison batch could not be quarantined
# and held the track for good; a new .bad of a track whose last .bad's .pos
# was not removed read on from that offset (lines skipped)
_bp_dir = tempfile.mkdtemp()
_bp_p = os.path.join(_bp_dir, "20261001_120000.trk")
make_trk(_bp_p, 5)
_bp_sz = os.path.getsize(_bp_p)
_bp_free = gl.free
gl.free = lambda: gl.MIN_FREE
try:
    _bp_rec = gl._append_bad(_bp_p, 0, _bp_sz)   # recording: the whole reserve stays
    gl.log["full"] = True                        # stopped for want of space
    _bp_r = gl._append_bad(_bp_p, 0, _bp_sz)
    gl.log["full"] = False
    _bp_lines = pts_in(_bp_p + ".bad") if os.path.exists(_bp_p + ".bad") else 0
    if os.path.exists(_bp_p + ".bad"):
        os.remove(_bp_p + ".bad")
    with _open3(_bp_p + ".bad.pos", "w") as f_:
        f_.write("344\n")
    gl.free = lambda: 10 ** 8
    gl._append_bad(_bp_p, 0, _bp_sz)
    _bp_pos = os.path.exists(_bp_p + ".bad.pos")
finally:
    gl.free = _bp_free
    shutil.rmtree(_bp_dir, ignore_errors=True)
check("BAD-RESERVE: once the recording stopped for want of space, a rejected batch is "
      "quarantined in the second half of the flash reserve (it held the only track for "
      "good); while it records, not (flush then dropped new points under MIN_FREE)",
      _bp_rec == "flash" and _bp_r is None and _bp_lines == 5,
      repr((_bp_rec, _bp_r, _bp_lines)))
check("BAD-POS-STALE: a new .bad drops a .pos left from the track's last one",
      _bp_pos is False, repr(_bp_pos))
# WIFI-GOTIP-MEM: _wifi_got_ip set "connected" first; a MemoryError on the
# way (the diag line formatted) left the rest undone for good: the upload
# in the other network's backoff (30 min), the failed try kept
_gi = []
for where_ in ("diag", "up", "diag always"):
    _gi_dir = tempfile.mkdtemp()
    reset_wlan()
    gl.LOG_DIR = _gi_dir
    gl.log_reset()
    gl._wf.wifi_reset()
    gl.up_reset()
    write_env(_gi_dir, "SSID=home\nWPA2=pw\nSSID2=hot\nWPA2_2=p\n"
              "GEO_URL=https://x.example\nAPI_KEY=k\n")
    WLAN.scan_aps = [("home", -60, b"\x01" * 6, 1)]
    WLAN.ok = {"home"}
    gl._wf.wifi_start(gl.load_env(gl.ENV_FILE))
    gl.up.update(err_ssid="hot", backoff=gl.BACKOFF_MAX,
                 next_at=_clock[0] + 1500000)
    for w_ in WLAN.instances:
        w_._status = 5
        w_._requested = True
    _clock[0] += 100
    gl._wf.wifi_tick()
    gl._wf.wifi["failed"]["home"] = gl._stamp()
    _gi_diag, _gi_up = gl._wf._wifi_diag, gl._up_net_new
    _gi_n = [0]

    def _gi_boom(*a_):
        _gi_n[0] += 1
        if _gi_n[0] == 1 or where_ == "diag always":
            raise MemoryError("memory allocation failed")
        return (_gi_up if where_ == "up" else _gi_diag)(*a_)

    if where_ != "up":
        gl._wf._wifi_diag = _gi_boom
    else:
        gl._up_net_new = _gi_boom
    try:
        for w_ in WLAN.instances:
            w_._status = 3
            w_._recover = 0
        for i_ in range(4):
            _clock[0] += 6000
            gl._guarded("wifi", gl._wf.wifi_tick)
    finally:
        gl._wf._wifi_diag, gl._up_net_new = _gi_diag, _gi_up
    _gi.append((where_, gl._wf.wifi["state"], gl.up["err_ssid"], gl.up["backoff"]
                == gl.BACKOFF_START, "home" in gl._wf.wifi["failed"]))
    shutil.rmtree(_gi_dir, ignore_errors=True)
reset_wlan()
gl._wf.wifi_reset()
gl.up_reset()
check("WIFI-GOTIP-MEM: a MemoryError getting the IP leaves nothing undone",
      [g_[2:] for g_ in _gi] == [(None, True, False)] * 3
      and all(g_[1] in ("connected", "sleep") for g_ in _gi), repr(_gi))

# HIST-EIO / START-EIO: any stat error was "not there": one EIO on the day
# file's stat made the next append a "wb" over the whole day's history; on a
# new track's name, a "wb" over a pending track of that name
_he_dir = tempfile.mkdtemp()
_he_saved = (gl.HIST_DIR, gl.log["clock"], gl.os, gl.LOG_DIR)
gl.HIST_DIR = os.path.join(_he_dir, "hist")
os.mkdir(gl.HIST_DIR)
_he_day = os.path.join(gl.HIST_DIR, "20261115.trb")
with builtins.open(_he_day, "wb") as f:
    f.write(b"x" * 500)
_he_eio = set()


def _he_stat(p_):
    if p_ in _he_eio:
        raise OSError(5)
    return os.stat(p_)


_he_os = types.SimpleNamespace(**{k_: getattr(os, k_) for k_ in dir(os) if not k_.startswith("__")})
_he_os.stat = _he_stat
try:
    gl.log["clock"] = (gl._kb_time(b"20261115T120000Z", 0), gl._stamp())
    gl.os = _he_os
    _he_eio.add(_he_day)
    _he_err0 = gl.log["herr"]
    hf_ = [None, False, False, None]
    ln_ = b"47.500000,19.000000,10.0,,20261115T115900Z\n"
    gl._rbuf[0:len(ln_)] = ln_
    try:
        gl._hist_put(hf_, 0, len(ln_))
        _he_put = "ok"
    except OSError:
        _he_put = "raised"
    gl._hist_close(hf_, False)
    _he_size = os.path.getsize(_he_day)
    gl.LOG_DIR = os.path.join(_he_dir, "trk")
    os.mkdir(gl.LOG_DIR)
    _he_trk = os.path.join(gl.LOG_DIR, "20261115_120000.trb")
    with builtins.open(_he_trk, "wb") as f:
        f.write(b"pending")
    _he_eio.add(_he_trk)
    gl.start_file("20261115_120000")
    _he_name = gl.log["file"][-19:]
finally:
    gl.HIST_DIR, gl.log["clock"], gl.os, gl.LOG_DIR = _he_saved
    gl.log_reset()
    shutil.rmtree(_he_dir, ignore_errors=True)
check("HIST-EIO: a stat error on the day file is no new day: the day's history stays "
      "(500 B), the batch's drawing goes",
      _he_put == "raised" and _he_size == 500, repr((_he_put, _he_size)))
check("START-EIO: a stat error on a new track's name takes the next name, not a 'wb' over it",
      _he_name == "20261115_120001.trb", repr(_he_name))
# HIST-CLOSE-ERR / HIST-TRIM-MEM / HIST-ROOM-MEM: a failed close of the day
# file was silent (hist_errs 0, the points lost); a MemoryError in the new
# day's trim, or in the room check before it, escaped _hist_batch after a
# 2xx: the batch not committed, sent and drawn again
_hc = []


class _HcF(object):
    def __init__(self):
        self.closed = False

    def write(self, b):
        return len(b)

    def close(self):
        raise OSError(5)


_hc_err = gl.log["herr"]
gl._hist_close([_HcF(), False, True, None], True)
_hc.append(gl.log["herr"] - _hc_err)
_hc_names, _hc_free = gl._hist_names, gl.free
gl._hist_names = lambda: (_ for _ in ()).throw(MemoryError("listdir"))
try:
    try:
        gl._hist_close([None, True, False, None], True)
        _hc.append("ok")
    except MemoryError:
        _hc.append("escaped")
    gl.free = lambda: (_ for _ in ()).throw(MemoryError("statvfs"))
    try:
        gl._hist_batch("x.trb", 0, 10, None)
        _hc.append("ok")
    except MemoryError:
        _hc.append("escaped")
finally:
    gl._hist_names, gl.free = _hc_names, _hc_free
check("HIST-CLOSE-ERR: a failed close is counted (hist_errs); a MemoryError in the day "
      "trim or the room check stays in _hist_batch", _hc == [1, "ok", "ok"], repr(_hc))

# WFAIL-CUT: flush's switch to a new file after WFAIL_SWITCH failures went
# on with the old file not cut back to its footer (the cut failed on the
# same block): the tail up twice. It waits for a cut now, up to
# WFAIL_SWITCH more failures, then switches anyway (a file that fails for good)
_wc_dir = tempfile.mkdtemp()
gl.LOG_DIR = _wc_dir
gl.log_reset()
_wc_free = gl.free
gl.free = lambda: 10 ** 8
gl.start_file("20261116_140000")
_wc_l = [trk_line(47.5 + i * 1e-4, 19.0, "2026-11-16T14:00:%02dZ" % i) for i in range(30)]
gl.log["batch"] += _wc_l[:10]
gl.flush()
_wc_cut = gl._cut_to_footer
gl._cut_to_footer = lambda *a_: False


class _WcW(object):
    def __init__(self, f):
        self.f = f

    def write(self, b):
        self.f.write(bytes(b)[:40])
        raise OSError(28)

    def __getattr__(self, k):
        return getattr(self.f, k)


gl.open = lambda p_, m_="r", *a_: _WcW(_open3(p_, m_, *a_)) if "+" in m_ else _open3(p_, m_, *a_)
_wc = []
try:
    gl.log["batch"] += _wc_l[10:]
    for _ in range(gl.WFAIL_SWITCH):
        gl.flush()
    _wc.append(gl.log["file"][-19:])
    for _ in range(gl.WFAIL_SWITCH):
        gl.flush()
    _wc.append(gl.log["file"][-19:])
finally:
    del gl.open
    gl._cut_to_footer = _wc_cut
    gl.free = _wc_free
    gl.log_reset()
    shutil.rmtree(_wc_dir, ignore_errors=True)
check("WFAIL-CUT: no switch while the old file's tail is not cut; WFAIL_SWITCH more "
      "failures and it switches anyway",
      _wc[0] == "20261116_140000.trb" and _wc[1] != "20261116_140000.trb", repr(_wc))

# RCV-EP-OVER: the open second waited for the next second's first sentence:
# at a silence the logger had broken the segment (STALE) before it came,
# the last point before the gap in the new segment (a line over it), and
# after GPS_SILENT dropped with the queue. Published EP_OVER after the last byte
gl._rcv.reset()
_uart_rx[:] = []
_eo_q0 = gl.st["seq"]
_uart_rx.extend(_rf_nm("GNRMC,120000.00,A,4730.00000,N,01903.00000,E,0.1,,151126,,,A,V") + b"\r\n"
                + _rf_nm("GNGGA,120000.00,4730.00000,N,01903.00000,E,1,20,0.8,100.0,M,40.0,M,,")
                + b"\r\n")
gl._rcv.read_uart()
gl._rcv.gps_check(_clock[0])
_eo_now = [f_[gl._rcv.F_TIME] for f_ in gl._rcv.drain(_eo_q0)]
_clock[0] += gl._rcv.EP_OVER + 100
gl._rcv.gps_check(_clock[0])
_eo_later = [(f_[gl._rcv.F_DATE], f_[gl._rcv.F_TIME]) for f_ in gl._rcv.drain(_eo_q0)]
gl._rcv.reset()
check("RCV-EP-OVER: an open second goes out EP_OVER after the last byte, with its date, "
      "not with the next second's first sentence",
      _eo_now == [] and _eo_later == [("2026-11-15", "12:00:00")], repr((_eo_now, _eo_later)))
# RCV-GSV-BAD: a GSV whose later field fails was counted bad but had
# opened the round and put its first satellites in (the sky shown)
gl._rcv.reset()
gl._rcv._sec[0] = "120000"
_gb_err = gl.st["err"]
gl._rcv.handle(_rf_nm("GPGSV,1,1,02,01,45,120,40,02,4x,200,35,1"))
_gb = (gl.st["err"] - _gb_err, dict(gl._rcv._uc_sv["new"]), gl._rcv._uc_sv["open"])
gl._rcv.reset()
check("RCV-GSV-BAD: a GSV counted bad leaves the round as it was",
      _gb == (1, {}, False), repr(_gb))
# SCAN-UART: count_points and the track scans fed the WDT every 64 records
# but read no UART: a scan of a full flash went past what the UART holds
# (3.5 s), and the bytes after it were taken for the end of a silence
_su_dir = tempfile.mkdtemp()
_su_saved = (gl.LOG_DIR, gl._rcv.read_uart)
_su_n = [0]
try:
    gl.LOG_DIR = _su_dir
    make_trk(os.path.join(_su_dir, "20261001_120000.trk"), 200)
    make_trb(os.path.join(_su_dir, "20261002_120000.trb"), 200)
    gl._rcv.read_uart = lambda: _su_n.__setitem__(0, _su_n[0] + 1)
    _su_pts = gl.count_points()
finally:
    gl.LOG_DIR, gl._rcv.read_uart = _su_saved
    shutil.rmtree(_su_dir, ignore_errors=True)
check("SCAN-UART: count_points reads the UART as it feeds the WDT",
      _su_pts == 400 and _su_n[0] >= 4, repr((_su_pts, _su_n[0])))

# READ-ERR-RESET: up["read_err"] counted a track's read errors over the
# whole boot: READ_ERR_MAX transient ones between good reads parked a good
# track as .err (its .pos gone, the rest never sent)
_re_dir = tempfile.mkdtemp()
online(_re_dir)
_re_saved = (gl.HIST_DAYS, gl.UPLOAD_BATCH, gl.read_batch)
gl.HIST_DAYS, gl.UPLOAD_BATCH = 0, 5
_re_p = os.path.join(_re_dir, "20261005_120000.trk")
make_trk(_re_p, 60)
_re_fail = [False]


def _re_rb(*a_, **k_):
    if _re_fail[0]:
        raise OSError(5)
    return _re_saved[2](*a_, **k_)


gl.read_batch = _re_rb
try:
    for i_ in range(9):
        _re_fail[0] = i_ in (0, 3, 6)
        _clock[0] += 3600 * 1000
        gl.up["next_at"] = _clock[0]
        gl.up["hold"].clear()
        gl.upload_tick()
    _re_files = sorted(os.listdir(_re_dir))
finally:
    gl.HIST_DAYS, gl.UPLOAD_BATCH, gl.read_batch = _re_saved
    gl.up_reset()
    shutil.rmtree(_re_dir, ignore_errors=True)
check("READ-ERR-RESET: read errors with good reads between do not park the track",
      not any(n_.endswith(".err") for n_ in _re_files), repr(_re_files))
# WIFI-ERR-ROUND: the round after the interface came up again (state
# "error" at boot) ran without the radio-off on an exception, the state
# still "error": the radio on, not associated, until the doubled backoff
_er_dir = tempfile.mkdtemp()
write_env(_er_dir, "SSID=home\nWPA2=pw\nKEEPALIVE=0\n")
reset_wlan()
WLAN.scan_aps = [("other", -60)]
gl.LOG_DIR = _er_dir
gl.log_reset()
gl._wf.wifi_reset()
gl.up_reset()
gl.log["batch"] = ["x"]
_er_net = sys.modules["network"]
_er_W = _er_net.WLAN
_er_net.WLAN = lambda *a_: (_ for _ in ()).throw(OSError(-1))
try:
    gl._wf.wifi_start()
finally:
    _er_net.WLAN = _er_W
_er_co = gl._wf._candidate_order
_er_n = [0]


def _er_boom(w_):
    _er_n[0] += 1
    if _er_n[0] == 1:
        w_.scan()
        raise MemoryError("dict copies")
    return _er_co(w_)


gl._wf._candidate_order = _er_boom
try:
    _clock[0] += gl._wf.wifi["backoff"] + 2000
    gl._guarded("wifi", gl._wf.wifi_tick)
    _er_w = gl._wf.wifi["wlan"]
    _er = (gl._wf.wifi["state"], bool(_er_w and _er_w._active))
finally:
    gl._wf._candidate_order = _er_co
    gl._tick_bug.pop("wifi", None)
    gl.log["batch"] = []
    reset_wlan()
    gl._wf.wifi_reset()
    shutil.rmtree(_er_dir, ignore_errors=True)
check("WIFI-ERR-ROUND: the interface back after an error: a round that raises turns the "
      "radio off, the state no longer 'error'", _er == ("offline", False), repr(_er))
# HR-EMPTY: home_in_range's scan counted in the rounds' empty count: its
# empty scan made the next round's the second ("no APs here"), and that
# round tried no network
_hr_dir = tempfile.mkdtemp()
write_env(_hr_dir, "SSID=home\nWPA2=pw\nKEEPALIVE=0\n")
reset_wlan()
WLAN.scan_aps = [("neigh", -60)]
gl.LOG_DIR = _hr_dir
gl.log_reset()
gl._wf.wifi_reset()
gl.up_reset()
gl._wf.wifi_start()
gl._wf.wifi.update(state="not found", empty=0)
WLAN.scan_aps = []
gl._wf.home_in_range()
_hr = gl._wf.wifi["empty"]
reset_wlan()
gl._wf.wifi_reset()
shutil.rmtree(_hr_dir, ignore_errors=True)
check("HR-EMPTY: home_in_range's empty scan is not the rounds' (their count stays 0)",
      _hr == 0, repr(_hr))
# DNS-KEEP: 3 networks x GEO_URL, NTP and OTA are 9 addresses: the 9th
# cleared every network's fallback (DNS_KEEP 8)
_dk_ssid = hl._wf.wifi["ssid"]
_dk_sock = hl.socket
_dk_had = "getaddrinfo" in vars(_dk_sock)
_dk_ga = getattr(_dk_sock, "getaddrinfo", None)
_dk_fn = lambda h_, p_, f_, t_: [(2, t_, 0, "", ("192.0.2.1", p_))]
_dk_sock.getaddrinfo = staticmethod(_dk_fn) if isinstance(_dk_sock, type) else _dk_fn
try:
    hl._dns.clear()
    for net_ in ("home", "phone", "cabin"):
        hl._wf.wifi["ssid"] = net_
        for h_ in ("geo.example", "pool.ntp.org", "ota.example"):
            hl._resolve(h_, 443, 1)
    _dk = len(hl._dns)
finally:
    if _dk_had:
        _dk_sock.getaddrinfo = staticmethod(_dk_ga) if isinstance(_dk_sock, type) else _dk_ga
    else:
        del _dk_sock.getaddrinfo
    hl._wf.wifi["ssid"] = _dk_ssid
    hl._dns.clear()
check("DNS-KEEP: 3 networks' 3 hosts all kept", _dk == 9, repr(_dk))

# GAP-*: what a single revert of the second round's fixes left unseen
# (the engineering review's mutation pass)
# GAP-RAW-GET: a head cut short (no blank line) went on as a whole one
gl.socket, gl.select = fake_sockmod, fake_sel
sys.modules["tls"] = RvTls
_gg_ru = gl._rcv.read_uart
gl._rcv.read_uart = lambda: None
try:
    rv_sock[0] = RvSock(b"HTTP/1.1 200 OK\r\nContent-Length: 5\r\n", polls=0)
    try:
        gl._raw_get("http://ota.example/m.json", bytearray().extend, 100)
        _gg = "no error"
    except OSError as e_:
        _gg = e_.args[0]
    except Exception as e_:
        _gg = repr(e_)
finally:
    gl._rcv.read_uart = _gg_ru
    gl.socket, gl.select = real_mods[0], real_mods[1]
    if real_mods[2] is None:
        sys.modules.pop("tls", None)
    tls_ctx_reset()
check("GAP-RAW-GET: a head cut short is OSError 5, not an empty body", _gg == 5, repr(_gg))
# GAP-STOP: a disconnect that raised left active(True)


class _GsW(object):
    act = None

    def disconnect(self):
        raise OSError(-1)

    def active(self, x=None):
        self.act = x


_gs_w = _GsW()
_gs_saved = gl._wf.wifi["wlan"]
gl._wf.wifi["wlan"] = _gs_w
try:
    gl._wf.wifi_stop()
finally:
    gl._wf.wifi["wlan"] = _gs_saved
    gl._wf.wifi_reset()
check("GAP-STOP: wifi_stop turns the radio off when the disconnect fails", _gs_w.act is False,
      repr(_gs_w.act))
# GAP-CLOSE-RM: a create that failed and could not be removed was left for
# the new file to take the same lines
_gc_dir = tempfile.mkdtemp()
gl.LOG_DIR = _gc_dir
gl.log_reset()
gl.start_file("20261116_150000")
with _open3(gl.log["file"], "wb") as f_:
    f_.write(b"partial create")
gl.log["batch"] += [trk_line(47.5, 19.0, "2026-11-16T15:00:%02dZ" % i_) for i_ in range(5)]
gl.log.update(wfail=True, created=False)
_gc_sh, _gc_rm = gl._still_hold, gl._rm
gl._still_hold = lambda: gl.log["batch"][0][-17:-1]
gl._rm = lambda p_: None
try:
    _gc = gl._close_file()
finally:
    gl._still_hold, gl._rm = _gc_sh, _gc_rm
    gl.log_reset()
    shutil.rmtree(_gc_dir, ignore_errors=True)
check("GAP-CLOSE-RM: a failed create that cannot be removed keeps the file open", _gc is False,
      repr(_gc))
# GAP-COMMIT-MEM / GAP-QUAR-MEM: a MemoryError in commit_offset after a 2xx
# or a quarantine escaped upload_tick (no schedule, no state)
_gm = []
for code_ in (201, 422):
    _gm_dir = tempfile.mkdtemp()
    online(_gm_dir)
    _gm_p = os.path.join(_gm_dir, "20261005_130000.trk")
    make_trk(_gm_p, 5)
    _gm_co = gl.commit_offset
    gl.commit_offset = lambda *a_, **k_: (_ for _ in ()).throw(MemoryError("pos"))
    _post_code[0] = code_
    try:
        _clock[0] += 60000
        gl.up["next_at"] = _clock[0]
        gl.upload_tick()
        _gm.append((code_, "ok", gl.up["state"]))
    except MemoryError:
        _gm.append((code_, "escaped", gl.up["state"]))
    finally:
        gl.commit_offset = _gm_co
        _post_code[0] = 201
        gl.up_reset()
        shutil.rmtree(_gm_dir, ignore_errors=True)
check("GAP-COMMIT-MEM: a MemoryError committing a 2xx or a quarantine stays in upload_tick "
      "('low mem')", _gm == [(201, "ok", "low mem"), (422, "ok", "low mem")], repr(_gm))
# GAP-HALFLINE: the half line left before a silence was joined to the bytes
# after it (a sentence of before the silence read as of now)
gl._rcv.reset()
_uart_rx[:] = []
_gh_q0 = gl.st["seq"]
_gh_full = _rf_nm("GNGGA,120000.00,4730.00000,N,01903.00000,E,1,20,0.8,100.0,M,40.0,M,,") + b"\r\n"
_uart_rx.extend(_gh_full[:25])                # cut: no newline yet
gl._rcv.read_uart()
_clock[0] += gl._rcv.GPS_SILENT + 1000
_uart_rx.extend(_gh_full[25:])               # its rest after the silence
gl._rcv.read_uart()
_clock[0] += gl._rcv.EP_OVER + 100
gl._rcv.gps_check(_clock[0])
_gh = [f_[gl._rcv.F_TIME] for f_ in gl._rcv.drain(_gh_q0)]
gl._rcv.reset()
_uart_rx[:] = []
check("GAP-HALFLINE: half a sentence before a silence is not joined to the bytes after it",
      "12:00:00" not in _gh, repr(_gh))

# VBAT-NOISE: a jump was measured against the last sample alone, 2 points
# (~20 mV): at 8 mV of noise the history started again 5 times in 6 h, the
# time left known a third of the time. Against the median of the last 3,
# VBAT_JUMP_MV: 6 h of a 0.8 mV/min discharge at 12 mV of noise, no reset
# (0.8 mV/min is 0.067 %/min at 4.0 V on the measured curve, VBAT_DROP in 30
# min, and 0.078 %/min over the 6 h: about what 0.6 was on the old one)
import random as _vn_random
_vn_rnd = _vn_random.Random(1)
_vn_saved = (gl.uptime_s, gl._bat._vbat_now)
_vn_up = [1000]
gl.uptime_s = lambda now=None: _vn_up[0]
_vn_resets = _vn_known = 0
try:
    _vb_reset()
    for i_ in range(6 * 60):
        _vn_up[0] = 1000 + 60 * i_
        v_ = 4.0 - 0.0008 * i_ + _vn_rnd.gauss(0, 0.012)
        gl._bat._vbat_now = lambda v_=v_: gl._bat._vbat_pct(round(v_, 2))
        n0_ = len(gl._bat._vb_hist)
        gl._bat.vbat_tick(0)
        _vn_resets += len(gl._bat._vb_hist) == 1 and n0_ > 1
        _vn_known += i_ > 30 and gl._bat._vb_left[0] is not None
finally:
    gl.uptime_s, gl._bat._vbat_now = _vn_saved
    _vb_reset()
check("VBAT-NOISE: 12 mV of noise starts no new history in 6 h; the time left known "
      "over half the time", _vn_resets == 0 and _vn_known > (6 * 60 - 31) // 2,
      repr((_vn_resets, _vn_known)))

# DNS-LINK: a slow lookup the link dropped under marked the network for
# DNS_RETRY, and a reconnect with the same IP kept the mark: only with the
# station still up is it a silent resolver
_dl_sock = hl.socket
_dl_had = "getaddrinfo" in vars(_dl_sock)
_dl_ga = getattr(_dl_sock, "getaddrinfo", None)


def _dl_slow(h_, p_, f_, t_):
    _clock[0] += 7000
    raise OSError(-202)


class _DlDown(object):
    def status(self, *a):
        return hl.network.STAT_CONNECTING


_dl_sock.getaddrinfo = staticmethod(_dl_slow) if isinstance(_dl_sock, type) else _dl_slow
_dl_saved = (hl._wf.wifi["ssid"], hl._wf.wifi["wlan"])
_dl = []
try:
    for w_ in (_DlDown(), _DnsUp()):
        hl._dns_bad.clear()
        hl._wf.wifi.update(ssid="hot", wlan=w_)
        try:
            hl._resolve("geo.example", 443, 1)
        except OSError:
            pass
        _dl.append("hot" in hl._dns_bad)
finally:
    if _dl_had:
        _dl_sock.getaddrinfo = staticmethod(_dl_ga) if isinstance(_dl_sock, type) else _dl_ga
    else:
        del _dl_sock.getaddrinfo
    hl._wf.wifi["ssid"], hl._wf.wifi["wlan"] = _dl_saved
    hl._dns_bad.clear()
check("DNS-LINK: a slow failure marks the network only while the station has its IP",
      _dl == [False, True], repr(_dl))
# HTTP-CT-FIRST: of two Content-Type headers the last won (a text/html one
# and then an application/json one committed the batch)


class _CtS(object):
    def __init__(self, lines):
        self.lines = list(lines)

    def readline(self, n=-1):
        return self.lines.pop(0) if self.lines else b""


_ct_got = [None]
_ct_ok = gl._http_head(_CtS([b"Content-Type: text/html\r\n",
                             b"Content-Type: application/json\r\n", b"\r\n"]),
                       (b"content-type",), _ct_got)
check("HTTP-CT-FIRST: the first Content-Type decides", _ct_ok and _ct_got == [b"text/html"],
      repr((_ct_ok, _ct_got)))
# ENV-UNDERSCORE: a LAN / Docker name with "_" (dawarich_app) was "no .env"
# for the whole boot
check("ENV-UNDERSCORE: GEO_URL may name a host with '_'",
      gl._env_bad("http://dawarich_app:3000", "k") is None
      and gl._env_bad("http://a b", "k") is not None, "")
# DIAG-REENTER: the POST guard's timer said a line inside a diag write:
# its rotation between the remove and the rename was undone by the outer
# one; a line said inside one now waits and goes after it
_dr_dir = tempfile.mkdtemp()
_dr_saved = (gl.DIAG_FILE, gl.DIAG_OLD, gl.DIAG_MAX, gl._rm, gl.DIAG)
gl.DIAG = 60000
gl.DIAG_FILE = os.path.join(_dr_dir, "diag.log")
gl.DIAG_OLD = os.path.join(_dr_dir, "diag.1")
gl.DIAG_MAX = 15                             # (the 21 B there rotate, the next two do not)
with builtins.open(gl.DIAG_FILE, "w") as f:
    f.write("x" * 20 + "\n")
_dr_inner = [True]


def _dr_rm(p_):
    if _dr_inner[0]:
        _dr_inner[0] = False
        gl._diag_write("inner line")         # (the timer's, inside the rotation)
    _dr_saved[3](p_)


gl._rm = _dr_rm
try:
    gl._diag_write("outer line")
    with builtins.open(gl.DIAG_FILE) as f:
        _dr_new = f.read()
    with builtins.open(gl.DIAG_OLD) as f:
        _dr_old = f.read()
finally:
    gl.DIAG_FILE, gl.DIAG_OLD, gl.DIAG_MAX, gl._rm, gl.DIAG = _dr_saved
    shutil.rmtree(_dr_dir, ignore_errors=True)
check("DIAG-REENTER: a line said inside a diag write goes after it; the rotation holds",
      _dr_new == "outer line\ninner line\n" and _dr_old.startswith("x" * 20),
      repr((_dr_new, _dr_old[:30])))

# SEG-SILENCE (logger and receiver): the last second before a receiver
# silence went out only with the next second's first sentence: after a
# 5 s silence it opened the new segment (a line over the gap), after 70 s
# it was dropped with the queue, after 400 s lost with the closed file. It
# is the old segment's last point now, whatever the silence


def _sg_nm(body):
    c_ = 0
    for ch_ in body.encode():
        c_ ^= ch_
    return ("$%s*%02X\r\n" % (body, c_)).encode()


def _sg_run(sil):
    d_ = tempfile.mkdtemp()
    saved_ = gl.LOG_DIR
    gl.LOG_DIR = d_
    gl._rcv.reset()
    gl.log_reset()
    gl.st["checked"] = True
    settled()
    _uart_rx[:] = []
    sec0_ = 12 * 3600

    def epoch_(ms):
        s_, f_ = ms // 1000, ms % 1000
        hh_ = "%02d%02d%02d.%02d" % (s_ // 3600, s_ // 60 % 60, s_ % 60, f_ // 10)
        m_ = 47.5 * 60 + (s_ + f_ / 1000.0 - sec0_) * 0.0075
        la_ = "%02d%08.5f" % (m_ // 60, m_ % 60)
        _uart_rx.extend(_sg_nm("GPRMC,%s,A,%s,N,01900.00000,E,27.0,0.0,151126,,,A" % (hh_, la_)))
        _uart_rx.extend(_sg_nm("GPGGA,%s,%s,N,01900.00000,E,1,12,0.8,100.0,M,40.0,M,,"
                               % (hh_, la_)))
        _uart_rx.extend(_sg_nm("GPGST,%s,1.0,1.0,1.0,0.0,1.0,1.0,1.5" % hh_))

    utc_ = nxt_ = sec0_ * 1000
    q0_, q1_ = (sec0_ + 60) * 1000 + 600, (sec0_ + 60) * 1000 + 600 + sil
    try:
        while utc_ < q1_ + 15000:
            while nxt_ <= utc_:
                if not q0_ <= nxt_ < q1_:
                    epoch_(nxt_)
                nxt_ += 200
            gl._rcv.read_uart()
            gl._rcv.gps_check(_clock[0])
            gl.log_tick()
            utc_ += 40
            _clock[0] += 40
        gl._close_file()
        gl.flush(None)
        out_ = []
        for n_ in sorted(os.listdir(d_)):
            with _open3(os.path.join(d_, n_), "rb") as f_:
                out_.append([x_[-8:-2] if "," in x_ else x_.strip()
                             for x_ in trk2gpx.trb_lines(f_.read()) if x_[:1] != "#"])
        return out_
    finally:
        gl.LOG_DIR = saved_
        gl._rcv.reset()
        gl.log_reset()
        _uart_rx[:] = []
        shutil.rmtree(d_, ignore_errors=True)


_sg = {}
for sil_ in (5000, 70000, 400000):
    files_ = _sg_run(sil_)
    where_ = [(i_, j_) for i_, f_ in enumerate(files_) for j_, x_ in enumerate(f_) if x_ == "120100"]
    if not where_:
        _sg[sil_] = "120100 missing"
        continue
    i_, j_ = where_[0]
    after_ = files_[i_][j_ + 1:j_ + 2]
    _sg[sil_] = "ok" if after_ in ([], ["-"]) else "then %r in its segment" % after_
check("SEG-SILENCE: the last second before a 5 s, 70 s and 400 s receiver silence is the "
      "old segment's last point", all(v_ == "ok" for v_ in _sg.values()), repr(_sg))

# UPLOAD-LEFT-FUZZ: up["left"] (it holds the OTA back) stays what
# count_points() says, tick for tick, through 201 / 422 / 500 answers,
# batches of 3 to 50, .trk and .trb tracks of several flushes, damaged
# bytes too; every track is gone at the end (a liveness check: holds and
# backoff let go without being forced)
import random as _lf_random
_lf_saved = (gl.HIST_DAYS, gl.UPLOAD_BATCH)
_post_headers[0] = {}
_lf_bad = []
try:
    for run_ in range(16):
        rnd_ = _lf_random.Random(7000 + run_)
        d_ = tempfile.mkdtemp()
        online(d_)
        for k_ in range(rnd_.randint(1, 3)):
            trb_ = rnd_.random() < 0.7
            p_ = os.path.join(d_, "2026100%d_120000%s" % (k_ + 1, ".trb" if trb_ else ".trk"))
            n_ = rnd_.randint(1, 120)
            ls_ = [trk_line(52.5 + i_ * 1e-4, 13.4 + i_ * 1e-4,
                            "2026-10-0%dT%02d:%02d:%02dZ" % (k_ + 1, i_ // 3600, i_ // 60 % 60, i_ % 60),
                            ele="%.1f" % (rnd_.random() * 100)) for i_ in range(n_)]
            if trb_:
                out_ = bytearray(gl.HEADERB.encode())
                cuts_ = sorted(rnd_.sample(range(1, n_), min(rnd_.randint(0, 5), n_ - 1))) + [n_]
                a_ = 0
                for c_ in cuts_:
                    out_ += bytes(_kb_encode(ls_[a_:c_], c_ - a_, None))
                    a_ = c_
                out_ += gl.FOOTER.encode()
            else:
                out_ = bytearray(HEADER.encode() + "".join(ls_).encode() + gl.FOOTER.encode())
            if run_ % 2:
                for _ in range(rnd_.randint(0, 3)):
                    out_[rnd_.randrange(len(out_))] = rnd_.choice([0xFF, 0x0A, 0x2C, 0x3D, 0x80])
            with _open3(p_, "wb") as f_:
                f_.write(out_)
        gl.up["left"] = gl.count_points()
        gl.HIST_DAYS = 0
        gl.UPLOAD_BATCH = rnd_.choice([3, 10, 50])
        drift_ = None
        for step_ in range(3000):
            _clock[0] += rnd_.choice([1000, 60000, 1900000])
            r_ = rnd_.random()
            _post_code[0] = 201 if step_ > 1500 or r_ < 0.7 else (422 if r_ < 0.85 else 500)
            gl.upload_tick()
            c_ = gl.count_points()
            if c_ != gl.up["left"] and drift_ is None:
                drift_ = (step_, gl.up["left"], c_)
            if not [x_ for x_ in os.listdir(d_) if x_.endswith((".trb", ".trk"))]:
                break
        left_ = [x_ for x_ in os.listdir(d_) if x_.endswith((".trb", ".trk"))]
        if drift_ or left_:
            _lf_bad.append((run_, drift_, left_))
        gl.up_reset()
        shutil.rmtree(d_, ignore_errors=True)
finally:
    gl.HIST_DAYS, gl.UPLOAD_BATCH = _lf_saved
    _post_code[0] = 201
check("UPLOAD-LEFT-FUZZ: 'left' equals count_points every tick and every track goes "
      "(16 runs of mixed answers, damaged files too)", _lf_bad == [], repr(_lf_bad[:3]))

# VBAT-UNPLUG-TOP: off the charger's plateau the samples start again. On the
# 2026-11-25 curve (100 % at 4.13 V) a top-up cut at 96 % was 4.09 V, 44 mV
# under VBAT_JUMP_MV, and the plateau kept made the time left 1-2 days for
# 15-20 min. On the 2026-11-28 one (100 % at 4.08 V, 16 mV a point at the
# top) 4.09 V is 100 % and a step under VBAT_JUMP_MV is a cut at 98 %: 4.05
# V, 32 mV (96 % is 4.02 V, 64 mV: the jump would catch it). Off a full
# charge (40 min at 4.19 V, then the cell's own 4.08 V at 0.41 %/min) there is
# no step at all. Leaving 99 % starts the history: at the first sample under
# it (a slow fall off 4.09 V: 4.05 V 59 min in; the cut at 98 %), and off the
# full charge the time left is within a quarter of the true one 20 and 25 min
# after the unplug (simulated at 6.5 mV of noise too: 10 seeds, 81-104 %)
_vu_saved = (gl.uptime_s, gl._bat._vbat_now)
_vu_up = [1000]
gl.uptime_s = lambda now=None: _vu_up[0]
_vu = {}
try:
    for name_, seq_ in (
            ("old", [4.20] * 30 + [4.09 - 0.0006 * i_ for i_ in range(90)]),
            ("cut", [4.20] * 30 + [4.05 - 0.0008 * i_ for i_ in range(30)])):
        _vb_reset()
        first_ = None
        for i_, v_ in enumerate(seq_):
            _vu_up[0] = 1000 + 60 * i_
            gl._bat._vbat_now = lambda v_=v_: gl._bat._vbat_pct(round(v_, 2))
            gl._bat.vbat_tick(0)
            if first_ is None and i_ >= 30 and gl._bat._vbat_pct(round(v_, 2)) < 99:
                first_ = (i_, len(gl._bat._vb_hist))
        _vu[name_] = first_
    _vb_reset()
    full_ = []
    for i_ in range(40 + 30):
        _vu_up[0] = 1000 + 60 * i_
        m_ = i_ - 40
        v_ = 4.19 if m_ < 0 else round(gl._bat._vbat_v(100 - 0.41 * m_), 2)
        gl._bat._vbat_now = lambda v_=v_: gl._bat._vbat_pct(v_)
        gl._bat.vbat_tick(0)
        if m_ in (20, 25):
            full_.append((gl._bat._vbat_left(), (100 - 0.41 * m_) / 0.41 * 60))
    _vu["full"] = full_
finally:
    gl.uptime_s, gl._bat._vbat_now = _vu_saved
    _vb_reset()
check("VBAT-UNPLUG-TOP: off the charger's plateau the samples start again at the "
      "first sample under 99 % (a cut at 98 %, 4.05 V; a slow fall off 4.09 V); off a "
      "full charge (no step: 4.19 -> 4.08 V, both 100 %) the time left is within a quarter of "
      "the true one 20 and 25 min after the unplug",
      _vu["cut"] == (30, 1) and _vu["old"] is not None and _vu["old"][1] == 1
      and len(_vu["full"]) == 2
      and all(l_ is not None and abs(l_ - t_) < 0.25 * t_ for l_, t_ in _vu["full"]),
      repr(_vu))
# VBAT-NOISE-SEEDS: ten noise seeds at 12 mV, at most one reset each in 6 h
_vs_saved = (gl.uptime_s, gl._bat._vbat_now)
_vs_up = [1000]
gl.uptime_s = lambda now=None: _vs_up[0]
_vs = []
try:
    for seed_ in range(1, 11):
        rnd_ = _vn_random.Random(seed_)
        _vb_reset()
        n_ = 0
        for i_ in range(6 * 60):
            _vs_up[0] = 1000 + 60 * i_
            v_ = 4.0 - 0.0008 * i_ + rnd_.gauss(0, 0.012)
            gl._bat._vbat_now = lambda v_=v_: gl._bat._vbat_pct(round(v_, 2))
            k_ = len(gl._bat._vb_hist)
            gl._bat.vbat_tick(0)
            n_ += len(gl._bat._vb_hist) == 1 and k_ > 1
        _vs.append(n_)
finally:
    gl.uptime_s, gl._bat._vbat_now = _vs_saved
    _vb_reset()
check("VBAT-NOISE-SEEDS: ten seeds of 12 mV noise, at most one reset in 6 h each",
      max(_vs) <= 1, repr(_vs))
# DIAG-PEND-LEFT: a line left waiting by an earlier call goes before the next one
_dp_dir = tempfile.mkdtemp()
_dp_saved = (gl.DIAG_FILE, gl.DIAG, gl.free)
gl.DIAG = 60000
gl.DIAG_FILE = os.path.join(_dp_dir, "diag.log")
gl.free = lambda: 10 ** 8
try:
    gl._diag_pend.append("left waiting")
    gl._diag_write("next")
    with builtins.open(gl.DIAG_FILE) as f:
        _dp = f.read()
finally:
    gl.DIAG_FILE, gl.DIAG, gl.free = _dp_saved
    del gl._diag_pend[:]
    shutil.rmtree(_dp_dir, ignore_errors=True)
check("DIAG-PEND-LEFT: a waiting line goes out before the next one", _dp == "left waiting\nnext\n",
      repr(_dp))


# --- fourth review (2026-11-16d) --------------------------------------------
_rv_td = tempfile.mkdtemp(prefix="rv16d-")
_rv_saved = (gl.DIAG, gl.DIAG_FILE, gl.DIAG_OLD, gl.free, gl.DIAG_MAX)
gl.DIAG = 60000
gl.DIAG_FILE = os.path.join(_rv_td, "diag.log")
gl.DIAG_OLD = os.path.join(_rv_td, "diag.1")
gl.free = lambda: 10 ** 8


def _rv_os(**kw):
    """gl.os with some calls replaced (the rest the real os)."""
    ns = types.SimpleNamespace(**{k: getattr(os, k) for k in dir(os)
                                  if not k.startswith("__")})
    for k, v in kw.items():
        setattr(ns, k, v)
    return ns


def _rv_diag():
    return diag_lines(gl.DIAG_FILE)


# TLS-HOME: UPLOAD_UNVERIFIED's default (0) posts no unverified TLS at
# home either (a flat LAN: any host can answer for the server, take the
# Bearer key, and its 2xx removed tracks it never kept); the new key's
# values and the old UPLOAD_AWAY_UNVERIFIED's (1: everywhere, 0: home)
th_dir = os.path.join(_rv_td, "tlshome")
os.makedirs(th_dir)
th_tls = sys.modules.get("tls")
sys.modules["tls"] = RvTls
th = []
try:
    gl.CA_FILE = os.path.join(th_dir, "ca.der")      # (none)
    online(th_dir)
    tls_ctx_reset()
    gl._tls_context()
    for env_ in ({}, {"UPLOAD_AWAY_UNVERIFIED": "1"},
                 {"UPLOAD_AWAY_UNVERIFIED": "0"}, {"UPLOAD_UNVERIFIED": "HOME"},
                 {"UPLOAD_UNVERIFIED": "x"},
                 {"UPLOAD_UNVERIFIED": "1", "UPLOAD_AWAY_UNVERIFIED": "0"}):
        gl.UPLOAD_UNVERIFIED = "0"
        gl._up_env(env_)
        th.append(gl.UPLOAD_UNVERIFIED)
    gl.UPLOAD_UNVERIFIED = "0"
    th_p = os.path.join(th_dir, "20261116_100000.trk")
    make_trk(th_p, 3)
    gl._wf.wifi["home"] = True
    _posts[:] = []
    pump()
    th.append((len(_posts), gl.up["state"], os.path.exists(th_p)))
    gl.UPLOAD_UNVERIFIED = "home"
    pump()
    th.append((len(_posts), os.path.exists(th_p)))
finally:
    gl.UPLOAD_UNVERIFIED = "1"
    gl.CA_FILE = "/ca.der"
    gl._wf.wifi["home"] = False
    if th_tls is None:
        sys.modules.pop("tls", None)
    else:
        sys.modules["tls"] = th_tls
    tls_ctx_reset()
check("TLS-HOME: by default no unverified POST at home either; HOME/home, "
      "1, the old key's 1 (everywhere) and 0 (home) are read, a bad value "
      "keeps the setting; home then posts it",
      th == ["0", "1", "home", "home", "0", "1", (0, "err unverified", True),
             (1, False)], repr(th))

# OTA-DONE-RM: a .ota-old (or the pending note) that cannot be removed
# fails the confirmed image's steps: no "ota ok", the note stays, the next
# tick runs them again (a left .ota-old went back over the new frozen
# module at the next boot, gps_boot.unshadow, under "ok")
od_dir = os.path.join(_rv_td, "otadone")
os.makedirs(od_dir)
od_saved = (gl.OTA_SHADOW, gl.OTA_PENDING, gl.OTA_TRIES, gl.OTA_MARK, gl.os,
            dict(gl.ota))
od = []
try:
    gl.OTA_SHADOW = (os.path.join(od_dir, "gps_logger.mpy"),)
    gl.OTA_PENDING = os.path.join(od_dir, "ota.pending")
    gl.OTA_TRIES = os.path.join(od_dir, "ota.tries")
    gl.OTA_MARK = os.path.join(od_dir, "ota.mark")
    for p_ in (gl.OTA_SHADOW[0] + ".ota-old", gl.OTA_PENDING, gl.OTA_MARK):
        with open(p_, "w") as f:
            f.write("x")
    gl.ota.update(pend=300, valid=True, confirmed=True, paths=())
    diag_clear()

    def _od_rm(p):
        if p.endswith(".ota-old"):
            raise OSError(5, "EIO")
        os.remove(p)
    gl.os = _rv_os(remove=_od_rm)
    try:
        gl._ota_done()
        od.append("no raise")
    except OSError as e:
        od.append(e.args[0])
    od.append((os.path.exists(gl.OTA_PENDING), gl.ota["pend"],
               [l for l in _rv_diag() if " ok" in l]))
    gl.os = od_saved[4]
    gl._ota_done()
    od.append((os.path.exists(gl.OTA_PENDING),
               os.path.exists(gl.OTA_SHADOW[0] + ".ota-old"), gl.ota["pend"],
               gl.ota["state"]))
finally:
    (gl.OTA_SHADOW, gl.OTA_PENDING, gl.OTA_TRIES, gl.OTA_MARK, gl.os) = od_saved[:5]
    gl.ota.clear()
    gl.ota.update(od_saved[5])
check("OTA-DONE-RM: a .ota-old that cannot be removed raises before the "
      "note goes (no 'ota ok', pending kept); the next run finishes",
      od == [5, (True, 300, []), (False, False, None, "ok")], repr(od))

# POS-WR: a batch that went up (2xx) and whose .pos write failed was sent
# again each retry without an end, each time into the day history again,
# nothing in the diag: the history once, counted, at READ_ERR_MAX a diag
# line and the track held (the newer ones go)
pw_dir = os.path.join(_rv_td, "poswr")
os.makedirs(pw_dir)
pw_saved = (gl.write_offset, gl._hist_batch)
pw_hist = []
pw = []
try:
    online(pw_dir)
    pw_p = os.path.join(pw_dir, "20261116_110000.trk")
    make_trk(pw_p, gl.UPLOAD_BATCH + 20)

    def _pw_wo(*a, **k):
        raise OSError(5, "EIO")
    gl.write_offset = _pw_wo
    gl._hist_batch = lambda *a: pw_hist.append(a[:3])
    diag_clear()
    for i_ in range(gl.READ_ERR_MAX):
        gl.up["hold"].pop(pw_p, None)
        pump()
    pw.append((len(_posts), len(pw_hist), gl.up["pos_wr"][pw_p][1],
               pw_p in gl.up["hold"],
               len([l for l in _rv_diag() if ".pos not written" in l])))
    gl.write_offset = pw_saved[0]
    gl.up["hold"].pop(pw_p, None)
    pump()
    pw.append((len(pw_hist), gl.up["pos_wr"]))
    # two tracks failing: each keeps its own count (one slot: they reset
    # each other's, the history written again each round)
    online(pw_dir)
    gl.write_offset = _pw_wo
    pw_q = os.path.join(pw_dir, "20261116_110500.trk")
    make_trk(pw_p, gl.UPLOAD_BATCH + 20)
    make_trk(pw_q, gl.UPLOAD_BATCH + 20)
    pw_hist[:] = []
    for i_ in range(2 * gl.READ_ERR_MAX):  # (A to its hold, then B)
        pump()
    gl.up["hold"].clear()
    pump()                               # A again: its own count goes on
    pw.append((sorted(v_[1] for v_ in gl.up["pos_wr"].values()), len(pw_hist)))
finally:
    gl.write_offset, gl._hist_batch = pw_saved
check("POS-WR: a .pos write failing after a 2xx: the batch into the history "
      "once, a diag line and a hold at READ_ERR_MAX, cleared once it is "
      "written",
      pw == [(gl.READ_ERR_MAX, 1, gl.READ_ERR_MAX, True, 1), (1, {}),
             ([gl.READ_ERR_MAX, gl.READ_ERR_MAX + 1], 2)],
      repr(pw))

# READ-POS-EIO: a stat or the alignment read failing with EIO raises (the
# caller holds the track): read as offset 0 it resent the whole file
rp_dir = os.path.join(_rv_td, "readpos")
os.makedirs(rp_dir)
rp_p = os.path.join(rp_dir, "20261116_120000.trk")
make_trk(rp_p, 5)
with open(rp_p, "rb") as f:
    rp_len = len(f.read())
with open(rp_p + ".pos", "w") as f:
    f.write("%d" % rp_len)
rp = [gl.read_pos(rp_p)[0] == rp_len]
rp_os = gl.os
try:
    def _rp_stat(p):
        if p == rp_p:
            raise OSError(5, "EIO")
        return os.stat(p)
    gl.os = _rv_os(stat=_rp_stat)
    try:
        rp.append(gl.read_pos(rp_p))
    except OSError as e:
        rp.append(("raised", e.args[0]))
    gl.os = rp_os
    rp_open = builtins.open

    def _rp_o(p, mode="r", *a):
        if p == rp_p and "b" in mode:
            raise OSError(5, "EIO")
        return rp_open(p, mode, *a)
    gl.open = _rp_o
    try:
        rp.append(gl.read_pos(rp_p))
    except OSError as e:
        rp.append(("raised", e.args[0]))
finally:
    gl.os = rp_os
    if "open" in vars(gl):
        del gl.open
check("READ-POS-EIO: an EIO on the track's stat or read raises, not offset 0",
      rp == [True, ("raised", 5), ("raised", 5)], repr(rp))

# DIAG-ROT-FAIL: the rotation's rename failing dropped every later line
# (the full file stayed, the rotation tried again each time)
dr = []
dr_os = gl.os
try:
    diag_clear()
    gl.DIAG_MAX = 50
    with open(gl.DIAG_FILE, "w") as f:
        f.write("old line\n" * 10)

    def _dr_ren(a, b):
        raise OSError(5, "EIO")
    gl.os = _rv_os(rename=_dr_ren)
    e0 = gl._diag_errs[0]
    gl._diag_write("after the failed rename")
    dr.append(_rv_diag())
    dr.append(gl._diag_errs[0] - e0)
    # neither the rename nor the remove: no write past DIAG_MAX (it grew
    # into the tracks' flash), counted
    with open(gl.DIAG_FILE, "w") as f:
        f.write("old line\n" * 10)

    def _dr_rm(p):
        if p == gl.DIAG_FILE:
            raise OSError(5, "EIO")
        os.remove(p)
    gl.os = _rv_os(rename=_dr_ren, remove=_dr_rm)
    gl._diag_write("not written")
    dr.append((len(_rv_diag()), gl._diag_errs[0] - e0))
finally:
    gl.os = dr_os
    gl.DIAG_MAX = _rv_saved[4]
check("DIAG-ROT-FAIL: a rename that fails at the rotation still writes the "
      "line (the full file removed)",
      dr == [["bug diag rotate failed OSError(5, 'EIO'), 0 KB dropped",
              "after the failed rename"], 1, (10, 2)], repr(dr))

# OTA-GET-DEADLINE: a manifest or page GET gets OTA_GET_SMALL, the image
# OTA_MAX (a dripping server held the loop 300 s for a 4 KB manifest)
check("OTA-GET-DEADLINE: the manifest's limit gets the short deadline, the "
      "image the long one",
      gl._get_deadline(gl.OTA_MANIFEST_MAX) == gl.OTA_GET_SMALL < gl.OTA_MAX
      and gl._get_deadline(2 * 1024 * 1024) == gl.OTA_MAX,
      repr((gl._get_deadline(gl.OTA_MANIFEST_MAX), gl.OTA_GET_SMALL)))

# WEB-LISTEN-BACKOFF: a listen socket that keeps failing was tried each
# loop pass (a socket every ~20 ms); now once a WEB_RETRY, with a diag line
wl = []
wl_saved = (gl.socket, gl.WEB, dict(gl._wf.wifi), gl._web_sock)
try:
    wl_n = [0]

    def _wl_sock(*a):
        wl_n[0] += 1
        raise OSError(23, "ENFILE")
    gl.socket = types.SimpleNamespace(socket=_wl_sock, AF_INET=2, SOCK_STREAM=1,
                                      SOL_SOCKET=1, SO_REUSEADDR=2,
                                      getaddrinfo=lambda *a: [[("0.0.0.0", 80)]])
    gl.WEB = True
    gl._web_sock = None
    gl._web_fail_at[0] = None
    gl._wf.wifi.update(state="connected", home=True)
    diag_clear()
    gl._bugs.clear()
    gl.web_tick()
    gl.web_tick()
    wl.append(wl_n[0])
    _clock[0] += gl.WEB_RETRY
    gl.web_tick()
    wl.append(wl_n[0])
    wl.append(len([l for l in _rv_diag() if l.startswith("web error listen")]))
finally:
    gl.socket, gl.WEB = wl_saved[0], wl_saved[1]
    gl._wf.wifi.clear()
    gl._wf.wifi.update(wl_saved[2])
    gl._web_sock = wl_saved[3]
    gl._web_fail_at[0] = None
check("WEB-LISTEN-BACKOFF: a failing listen is tried again after WEB_RETRY, "
      "not each pass; one diag line", wl == [1, 2, 1], repr(wl))

# HOME-APS-ATOMIC: a write error saving the BSSIDs keeps the old file (the
# "wb" over it left it empty: the hidden home gone after the next boot)
ha = []
ha_saved = (gl.HOME_APS_FILE, list(gl._wf.wifi.get("home_aps") or []))
try:
    gl.HOME_APS_FILE = os.path.join(_rv_td, "home_aps")
    with open(gl.HOME_APS_FILE, "w") as f:
        f.write("aabbccddeeff\n")
    gl._wf.wifi["home_aps"] = [b"\x01\x02\x03\x04\x05\x06"]
    ha_open = builtins.open

    class _HaF:
        def write(self, b):
            raise OSError(28, "ENOSPC")

        def close(self):
            pass

    def _ha_o(p, mode="r", *a):
        if p == gl.HOME_APS_FILE + ".tmp":
            ha_open(p, "w").close()
            return _HaF()
        return ha_open(p, mode, *a)
    gl.open = _ha_o
    diag_clear()
    gl._bugs.clear()
    gl._wf._home_aps_save()
    del gl.open
    with open(gl.HOME_APS_FILE) as f:
        ha.append(f.read())
    ha.append(os.path.exists(gl.HOME_APS_FILE + ".tmp"))
    ha.append(len([l for l in _rv_diag() if "home aps not saved" in l]))
    gl._wf._home_aps_save()
    with open(gl.HOME_APS_FILE) as f:
        ha.append(f.read())
finally:
    if "open" in vars(gl):
        del gl.open
    gl.HOME_APS_FILE = ha_saved[0]
    gl._wf.wifi["home_aps"] = ha_saved[1]
check("HOME-APS-ATOMIC: a failed save keeps the old file (no .tmp left, a "
      "diag line); a good one replaces it",
      ha == ["aabbccddeeff\n", False, 1, "010203040506\n"], repr(ha))

# ENV-EIO: a read error in the middle of .env is said (it was "no .env",
# the rest of the keys silently missing); none at all says nothing
ee = []
ee_p = os.path.join(_rv_td, "env")
with open(ee_p, "wb") as f:
    f.write(b"SSID=a\nWPA2=b\nGEO_URL=https://x\n")


class _EeF:
    def __init__(self):
        self.n = 0

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def __iter__(self):
        return self

    def __next__(self):
        self.n += 1
        if self.n == 1:
            return b"SSID=a\n"
        raise OSError(5, "EIO")


try:
    diag_clear()
    gl.open = lambda p, mode="r", *a: _EeF() if p == ee_p else builtins.open(p, mode, *a)
    ee.append(sorted(gl.load_env(ee_p)))
    del gl.open
    ee.append([l for l in _rv_diag() if "env read stopped" in l])
    diag_clear()
    ee.append(gl.load_env(os.path.join(_rv_td, "no-env")))
    ee.append(_rv_diag())
finally:
    if "open" in vars(gl):
        del gl.open
check("ENV-EIO: an EIO in .env keeps what was read and says so; no .env is "
      "silent",
      ee == [["SSID"], ["env read stopped by OSError 5, the rest skipped"],
             {}, []], repr(ee))

# FILE-COUNTS-ERR: a log directory that cannot be listed is unknown on the
# page ("-"), not 0 files / 0 bad cached as real
fc_saved = (gl.LOG_DIR, list(gl._fc))
try:
    gl.LOG_DIR = os.path.join(_rv_td, "no", "dir")
    gl._fc[2] = None
    fc = [gl._file_counts()]
    fc_os = gl.os

    def _fc_ls(p):
        raise OSError(5, "EIO")
    gl.os = _rv_os(listdir=_fc_ls)
    gl._fc[2] = None
    try:
        fc.append(gl._file_counts())
    finally:
        gl.os = fc_os
finally:
    gl.LOG_DIR = fc_saved[0]
    gl._fc[:] = fc_saved[1]
check("FILE-COUNTS-ERR: no log directory is none waiting; one that cannot be "
      "listed (EIO) is unknown, not 0",
      fc == [(0, 0), (None, None)], repr(fc))

# BOOT-SAFE-TIMER: the REPL's diag line comes after the retry timer: one
# that could not be made promised a start in 30 min that never came
import gps_boot as _bst_gb
bst = []
bst_timer = _bst_gb.machine.Timer
try:
    def _bst_t(*a):
        raise OSError(19, "no timer")
    _bst_gb.machine.Timer = _bst_t
    if os.path.exists(_bst_gb.DIAG_FILE):
        os.remove(_bst_gb.DIAG_FILE)
    _bst_gb._safe(5, "")
    _bst_gb.machine.Timer = bst_timer
    del _timers[:]
    _bst_gb._safe(5, "")
    with open(_bst_gb.DIAG_FILE) as f:
        bst = f.read().splitlines()
finally:
    _bst_gb.machine.Timer = bst_timer
    del _timers[:]
check("BOOT-SAFE-TIMER: no timer: the diag says so; with one: the retry",
      len(bst) == 2 and "no retry timer" in bst[0] and "in 30 min" not in bst[0]
      and bst[1].endswith("one more start in 30 min"), repr(bst))

# BOOT-START-WDT: the frozen path's start(): a WDT reset counts (it never
# reaches an except), at BOOT_FAIL_MAX the REPL and its retry, no run; the
# bypass pin low starts nothing
bsw = []
bsw_prev = sys.modules.get("gps_logger")
bsw_val = Pin.value
try:
    bsw_fl = types.ModuleType("gps_logger")
    bsw_runs = []
    bsw_fl.run = lambda: bsw_runs.append("run")
    sys.modules["gps_logger"] = bsw_fl
    del _timers[:]
    _reset_cause[0] = 3
    RTC.mem = b"%d" % (_bst_gb.BOOT_FAIL_MAX - 1)
    _bst_gb.start()
    bsw.append((RTC.mem, list(bsw_runs),
                [t.period for t in _timers if t.callback]))
    _reset_cause[0] = 1
    RTC.mem = b"0"
    del _timers[:]
    Pin.value = lambda self, v=None: 0 if v is None else None
    _bst_gb.start()
    bsw.append((RTC.mem, list(bsw_runs), len(_timers)))
finally:
    Pin.value = bsw_val
    _reset_cause[0] = 1
    RTC.mem = b""
    del _timers[:]
    if bsw_prev is None:
        sys.modules.pop("gps_logger", None)
    else:
        sys.modules["gps_logger"] = bsw_prev
check("BOOT-START-WDT: a WDT reset at BOOT_FAIL_MAX-1 is counted to the REPL "
      "(retry timer, no run); the bypass pin low runs nothing",
      bsw == [(b"%d" % _bst_gb.BOOT_FAIL_MAX, [], [_bst_gb.BOOT_RETRY_MS]),
              (b"0", [], 0)], repr(bsw))

# OTA-HELD-FUTURE: a hold start later than the clock (a fix dated in the
# future, a clock that went back) begins again now, not held for the error
oh = []
oh_saved = (gl.OTA_TRIES, gl.log["clock"])
try:
    gl.OTA_TRIES = os.path.join(_rv_td, "ota.tries")
    now_ = 2 * 10 ** 8
    gl.log["clock"] = (now_, gl._stamp())
    n_ = gl.OTA_TRIES_MAX
    with open(gl.OTA_TRIES, "w") as f:
        f.write("200 %d %d" % (n_, now_ + 10 ** 8))
    oh.append(gl._ota_held(200) == gl._ota_hold_s(n_))
    with open(gl.OTA_TRIES) as f:
        oh.append(f.read().split()[2] == str(now_))
finally:
    gl.OTA_TRIES, gl.log["clock"] = oh_saved
check("OTA-HELD-FUTURE: a hold that starts in the future starts again now",
      oh == [True, True], repr(oh))

# RCV-GST-NAK: a receiver refusing GST: said once a receiver boot (each
# setup said it, ~1400 lines a day), and no "no GST" verdict for it (the
# setup came again for good)
gr_ = gl._rcv
gn = []
gn_saved = (gr_._uc_cmd, gr_._say)
try:
    gn_said = []
    gr_._say = lambda line: gn_said.append(line)
    gr_._uc_cmd = lambda cmd: None if cmd.startswith("CFGMSG,0,7,") else True
    gr_.st["naks"] = None
    gr_.st["gps_ver"] = "x"
    for _ in range(3):
        gr_.st["gst_nak"] = False
        gr_._uc_setup()
    gn.append(([l for l in gn_said if "refused" in l], gr_.st["gst_nak"]))
    now_ = time.ticks_ms()
    gr_.st.update(checked=False, setup_at=now_ - gr_.GPS_VERIFY - 1, extra=0,
                  hz1=0, hz5=5, gst_at=None, rate_nak=False, ack_n=3)
    gr_.st["set_boots"] = gr_.st["gps_boots"]
    gr_.st["set_ok"] = gr_.st["ok"] - 20
    gr_._setup_check(now_)
    gn.append((gr_.st["extra"], gr_.st["ack_n"]))
    gr_.st.update(checked=False, gst_nak=False, extra=0, ack_n=3)
    gr_._setup_check(now_)
    gn.append(gr_.st["extra"])
    gr_._gps_restarted()
    gn.append(gr_.st["naks"])
finally:
    gr_._uc_cmd, gr_._say = gn_saved
    gr_.st["gst_nak"] = False
check("RCV-GST-NAK: a refused GST is said once (three setups), counts as "
      "taken; without the refusal no GST is 'not taken'; a restart forgets it",
      gn == [(["gps refused CFGMSG,0,7,%d" % gr_.GPS_HZ], True), (0, 0), 1, None],
      repr(gn))

# RCV-VIEW-MAX: a second's GSV sets per signal (L1, then L5, each its own
# count): the constellation's is the largest, not the last (L5's)
vm = []
try:
    gr_.st["view"].clear()
    gr_._view_at.clear()
    for n_, sig_ in (("09", "1"), ("03", "8")):
        gr_.gsv("GP", ["GPGSV", "1", "1", n_, "01", "40", "100", "30", sig_])
    vm.append(gr_.st["view"].get("GP"))
    _clock[0] += gr_.GSV_SET_MS
    gr_.gsv("GP", ["GPGSV", "1", "1", "07", "01", "40", "100", "30", "1"])
    vm.append(gr_.st["view"].get("GP"))
finally:
    gr_.st["view"].clear()
    gr_._view_at.clear()
check("RCV-VIEW-MAX: L1 9 then L5 3 in a second is 9; the next second's 7 "
      "is 7", vm == [9, 7], repr(vm))

# WEB-KEY: /hist and /diag need an X-GPS header (a page of another site
# cannot send one without a preflight: its no-cors loop of decodes); with
# WEB_TOKEN every data route needs it to be the token, the page itself not
wk = []
wk_saved = gl.WEB_TOKEN


def _wk(req):
    c_ = _HConn()
    gl._web_reply(c_, req)
    return c_.sent.split(b"\r\n", 1)[0].decode()


try:
    gl.WEB_TOKEN = None
    wk.append(_wk(b"GET /hist?d=20261116&o=0 HTTP/1.1\r\n\r\n"))
    wk.append(_wk(b"GET /diag?f=0&o=0 HTTP/1.1\r\n\r\n"))
    wk.append(gl._web_key_ok(b"GET /status.json HTTP/1.1\r\n\r\n", False))
    wk.append(gl._web_key_ok(b"GET /hist?d=1 HTTP/1.1\r\nx-gps: 1\r\n\r\n", True))
    gl._wf.wifi["ip"] = "192.168.1.60"
    wk.append(gl._web_key_ok(b"GET /hist?d=1 HTTP/1.1\r\nReferer: http://192.168.1.60/\r\n\r\n", True))
    wk.append(gl._web_key_ok(b"GET /hist?d=1 HTTP/1.1\r\nReferer: http://evil.example/x\r\n\r\n", True))
    gl._web_env({"WEB_TOKEN": "s3cret-token"})
    wk.append(gl.WEB_TOKEN)
    wk.append(_wk(b"GET /status.json HTTP/1.1\r\n\r\n"))
    wk.append(_wk(b"GET /status.json HTTP/1.1\r\nX-GPS: wrong!\r\n\r\n"))
    wk.append(gl._web_key_ok(b"GET /status.json HTTP/1.1\r\nX-GPS: s3cret-token\r\n\r\n", False))
    for bad_ in ("has space", "short", "x" * 65, "a&b%c-long"):
        gl._web_env({"WEB_TOKEN": bad_})
        wk.append((gl.WEB_TOKEN, gl._web_tok_bad[0],
                   gl._web_key_ok(b"GET /status.json HTTP/1.1\r\nX-GPS: 1\r\n\r\n", False)))
finally:
    gl.WEB_TOKEN = wk_saved
    gl._web_tok_bad[0] = False
check("WEB-KEY: /hist and /diag without X-GPS are 403 (the board's own page's "
      "Referer passes, another site's not), status.json is not; with WEB_TOKEN a "
      "missing or wrong one is 403, the right one passes; a token with a space, "
      "too short, too long or of other characters is refused and closes every "
      "data route",
      wk == ["HTTP/1.0 403 Forbidden", "HTTP/1.0 403 Forbidden", True, True,
             True, False,
             "s3cret-token", "HTTP/1.0 403 Forbidden", "HTTP/1.0 403 Forbidden",
             True] + [(None, True, False)] * 4, repr(wk))
_wk_page = _slurp(os.path.join(ROOT, "web.html"))
check("WEB-KEY-PAGE: the page sends X-GPS on status.json, /hist and /diag",
      _wk_page.count("own(x);") == 3 and 'try { x.setRequestHeader("X-GPS", k || "1"); } catch' in _wk_page,
      "")

# OTA-FRESH: a manifest needs its end under hmac2 ("hmac" stays the string
# older boards check): none, a forged one and an expired one (with a
# clock) are refused; without GNSS this check can only apply the build floor
of = []
of_saved = (gl.OTA_KEY, gl.log["clock"])
try:
    gl.OTA_KEY = b"k"
    m_ = {"build": 300, "commit": "abc1234", "size": 10, "sha256": "a" * 64,
          "url": "m.bin", "files": [], "board": gl.OTA_BOARD,
          "expires": 2 * 10 ** 8}
    gl._ota_sign(gl.OTA_KEY, m_)
    gl.log["clock"] = None
    of.append(gl._ota_fresh(m_))
    gl.log["clock"] = (2 * 10 ** 8 - 5, gl._stamp())
    of.append(gl._ota_fresh(m_))
    gl.log["clock"] = (2 * 10 ** 8 + 5, gl._stamp())
    of.append(gl._ota_fresh(m_))
    gl.log["clock"] = None
    of.append(gl._ota_fresh(dict(m_, expires=3 * 10 ** 8)))
    of.append(gl._ota_fresh({k: v for k, v in m_.items() if k != "hmac2"}))
    of.append(gl._hmac_hex(b"k", gl._ota_signed(m_)) == m_["hmac"])
    # no clock: this firmware's build time is the floor (a replayed
    # manifest that ended before it was built)
    of_fb = gl.FW_BUILD
    gl.FW_BUILD = gl.EPOCH_2020 + 2 * 10 ** 8 + 10
    of.append(gl._ota_fresh(m_))
    gl.FW_BUILD = of_fb
finally:
    gl.OTA_KEY, gl.log["clock"] = of_saved
check("OTA-FRESH: fresh, before its end fine; past it (a clock) expired; a "
      "moved end or none refused; hmac is the old string",
      of == [None, None, "expired", "bad hmac2", "no expiry", True, "expired"],
      repr(of))
# OTA-FRESH-TOOL: tools/firmware.py writes the same expires/hmac2
_of_td = tempfile.mkdtemp(dir=_rv_td)
with open(os.path.join(_of_td, "micropython-abc1234.bin"), "wb") as f:
    f.write(b"BIN")
with open(os.path.join(_of_td, "web-abc1234.html.gz"), "wb") as f:
    f.write(b"GZ")
_of_key = os.path.join(_of_td, "k")
with open(_of_key, "w") as f:
    f.write("0123456789abcdef0123456789abcdef\n")
_of_r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "firmware.py"),
                        "manifest", _of_td, _of_key, "300", "abc1234", gl.OTA_BOARD],
                       capture_output=True, text=True)
try:
    with open(os.path.join(_of_td, "manifest.json")) as f:
        _of_m = json.load(f)
except (OSError, ValueError):
    _of_m = {}
_of_save = gl.OTA_KEY, gl.log["clock"]
try:
    gl.OTA_KEY = b"0123456789abcdef0123456789abcdef"
    gl.log["clock"] = (int(time.time()) - gl.EPOCH_2020, gl._stamp())
    _of_ok = _of_m and gl._ota_fresh(_of_m)
finally:
    gl.OTA_KEY, gl.log["clock"] = _of_save
check("OTA-FRESH-TOOL: firmware.py's manifest has an end ~90 days on, its "
      "hmac2 the board's",
      _of_r.returncode == 0 and _of_ok is None
      and 80 * 86400 < _of_m.get("expires", 0) - (time.time() - 1577836800) < 100 * 86400,
      repr((_of_r.returncode, _of_r.stderr[-200:], _of_ok)))

# DEPLOY-SWAP / BUILD-TOOLS: deploy.sh swaps main.py last and only after
# every .dpl is there (the fallback removed the live file first), checks
# mpy-cross's version and sends ca.der; build_firmware.sh defaults to
# /dev/ttyACM0, checks the toolchain's tags, sources untracked too, and
# its ssh/scp do not prompt or hang
_dp_src = _slurp(os.path.join(ROOT, "deploy.sh"))
_bf_src = _slurp(os.path.join(ROOT, "tools", "build_firmware.sh"))
_dp_lists = [l_ for l_ in re.findall(r'^\s*FILES="([^"]*)"', _dp_src, re.M)
             if "$" not in l_]
check("DEPLOY-SWAP: every FILES list ends in main.py; the swap stats each "
      ".dpl first; mpy-cross 1.29 is checked; ca.der goes up when there is one",
      len(_dp_lists) == 3 and all(l.split()[-1] == "main.py" for l in _dp_lists)
      and "if $1:\n    for n in F:\n        os.stat(n + '.dpl')\n    open('deploy.cut', 'w').close()\n    print('preflight ok')\nelse:" in _dp_src
      and "os.stat(n + '.dpl')\n        print('removing', n)\n        os.remove(n)" in _dp_src
      and "1.29.*) ;;" in _dp_src and 'FILES="ca.der $FILES"' in _dp_src
      and "ca.der" in _slurp(os.path.join(ROOT, ".gitignore")), repr(_dp_lists))
check("BUILD-TOOLS: PORT defaults to /dev/ttyACM0; MicroPython v1.29.0 and "
      "ESP-IDF v5.5.2 are checked; untracked sources make it dirty; ssh and "
      "scp run with BatchMode and a connect timeout; a failed otadata erase "
      "says what to run",
      "PORT=${PORT:-/dev/ttyACM0}" in _bf_src
      and 'tool_tag "$MPY_DIR" v1.29.0' in _bf_src and 'tool_tag "$IDF_DIR" v5.5.2' in _bf_src
      and "git status --porcelain -- $SRC_FILES" in _bf_src
      and "SSHO=(-o BatchMode=yes -o ConnectTimeout=10" in _bf_src
      and _bf_src.count('"${SSHO[@]}"') >= 4
      and "otadata (0xd000) is not erased" in _bf_src, "")

# TLS-HOLD-DIAG: a held upload says so once a boot, naming what to set (a
# board updated over the air with no /ca.der waited for good, unsaid); an
# http GEO_URL is said at the start too
hd_dir = os.path.join(_rv_td, "holddiag")
os.makedirs(hd_dir)
hd_tls = sys.modules.get("tls")
sys.modules["tls"] = RvTls
hd = []
try:
    gl.CA_FILE = os.path.join(hd_dir, "ca.der")
    online(hd_dir)
    tls_ctx_reset()
    gl._tls_context()
    gl.UPLOAD_UNVERIFIED = "0"
    gl._unv_said[0] = False
    diag_clear()
    make_trk(os.path.join(hd_dir, "20261116_130000.trk"), 3)
    gl._wf.wifi["home"] = True
    pump()
    pump()
    hd.append(len([l for l in _rv_diag() if l.startswith("upload err unverified")]))
    gl.up["url"] = "http://d.example"
    diag_clear()
    gl._up_env({})
    hd.append([l for l in _rv_diag() if "http" in l])
finally:
    gl.UPLOAD_UNVERIFIED = "1"
    gl._unv_said[0] = False
    gl.CA_FILE = "/ca.der"
    gl._wf.wifi["home"] = False
    if hd_tls is None:
        sys.modules.pop("tls", None)
    else:
        sys.modules["tls"] = hd_tls
    tls_ctx_reset()
check("TLS-HOLD-DIAG: a held upload is one diag line a boot; http is said at "
      "the start",
      hd == [1, ["upload GEO_URL http: in the clear, uploads off"]], repr(hd))

# OTA-DONE-GIVEUP: a remove that keeps failing ends the pending state after
# OTA_DONE_MAX (it held the radio on, the memory reboot and any later
# update for good); the note stays for the next boot
og_dir = os.path.join(_rv_td, "otagiveup")
os.makedirs(og_dir)
og_saved = (gl.OTA_SHADOW, gl.OTA_PENDING, gl.OTA_TRIES, gl.OTA_MARK, gl.os,
            dict(gl.ota))
og = []
try:
    gl.OTA_SHADOW = (os.path.join(og_dir, "gps_logger.mpy"),)
    gl.OTA_PENDING = os.path.join(og_dir, "ota.pending")
    gl.OTA_TRIES = os.path.join(og_dir, "ota.tries")
    gl.OTA_MARK = os.path.join(og_dir, "ota.mark")
    for p_ in (gl.OTA_SHADOW[0] + ".ota-old", gl.OTA_PENDING):
        with open(p_, "w") as f:
            f.write("x")
    gl.ota.update(pend=300, valid=True, confirmed=True, paths=(), done_err=0)
    diag_clear()

    def _og_rm(p):
        if p.endswith(".ota-old"):
            raise OSError(5, "EIO")
        os.remove(p)
    gl.os = _rv_os(remove=_og_rm)
    for i_ in range(gl.OTA_DONE_MAX):
        try:
            gl._ota_done()
            og.append("returned")
        except OSError:
            og.append("raised")
    og.append((gl.ota["pend"], gl.ota["state"], os.path.exists(gl.OTA_PENDING),
               len([l for l in _rv_diag() if "pending ended" in l])))
finally:
    (gl.OTA_SHADOW, gl.OTA_PENDING, gl.OTA_TRIES, gl.OTA_MARK, gl.os) = og_saved[:5]
    gl.ota.clear()
    gl.ota.update(og_saved[5])
check("OTA-DONE-GIVEUP: OTA_DONE_MAX failed runs end the pending state (one "
      "diag line), the note left for the next boot",
      og == ["raised"] * (gl.OTA_DONE_MAX - 1) + ["returned",
             (None, "ok (leftover)", True, 1)], repr(og))

# RCV-GST-WATCH: a receiver that refused GST is not "setup lost: no GST"
# either (the watch set it up again every ~40 s)
gw = []
gw_saved = dict(gr_.st)
try:
    now_ = time.ticks_ms()
    for nak_ in (True, False):
        gr_.st.update(setup_ok=True, setup_at=now_ - gr_.UC_GST_LOST - 1,
                      extra=0, gst_at=None, rx=now_, rx_back=None,
                      gst_nak=nak_, gst_said=None)
        gr_._uc_watch(now_)
        gw.append(gr_.st["extra"])
finally:
    gr_.st.clear()
    gr_.st.update(gw_saved)
check("RCV-GST-WATCH: no GST after a refused GST is no lost setup; without "
      "the refusal it is", gw == [0, 1], repr(gw))

check("DEPLOY-CA: a CA_DER given and not there stops the deploy, a relative "
      "one is the caller's; the DER check reads the long length too; a cut "
      "swap leaves the board stopped, not reset onto a mixed set",
      'echo "CA_DER=$CA_DER: no such file" >&2' in _dp_src
      and "CA_DER=$PWD/$CA_DER" in _dp_src
      and _dp_src.index("CA_DER=$PWD/$CA_DER") < _dp_src.index('cd "$(dirname "$0")"')
      and '"$CA_HEAD" != 3082' in _dp_src and "print('swapped', n)" in _dp_src
      and "Swap FAILED part way" in _dp_src, "")
check("BUILD-TOOLS-2: the toolchain tags through a function (a path with a "
      "space), ssh keeps the link alive, a failed listing warns, the sources' "
      "sum is taken before the copies, the resume checks its files and end",
      "tool_tag \"$MPY_DIR\" v1.29.0" in _bf_src
      and "ServerAliveInterval=10" in _bf_src
      and _bf_src.count("could not list $OTA_DEST") == 2
      and _bf_src.index("SRC_SUM=$(src_sum)") < _bf_src.index('cp gps_logger.py "$OUT')
      and "a file it names is missing" in _bf_src
      and "it ends in under a week" in _bf_src, "")

# CA-MULTI: CA_FILE with several DER roots one after the other loads each
# with its own call (mbedtls parses one DER a call; at home the LAN proxy's
# Let's Encrypt root, away the CDN's); positional (modtls takes no keyword);
# anything that is not such a run goes whole, for modtls to judge
cm = []
cm_saved = (sys.modules.get("tls"), gl.CA_FILE)


class _CmTls:
    PROTOCOL_TLS_CLIENT, CERT_NONE, CERT_REQUIRED = 2, 0, 2

    class SSLContext:
        def __init__(self, proto):
            self.verify_mode, self.cas = None, []

        def load_verify_locations(self, cadata, /):
            self.cas.append(bytes(cadata))


def _cm_der(n, fill):
    body = bytes([fill]) * n
    return (b"\x30\x81" + bytes([n]) if n < 256 else
            b"\x30\x82" + bytes([n >> 8, n & 255])) + body


try:
    sys.modules["tls"] = _CmTls
    gl.CA_FILE = os.path.join(_rv_td, "ca.der")
    a_, b_ = _cm_der(300, 1), _cm_der(200, 2)
    for data_ in (a_ + b_, a_, a_ + b"\x00junk"):
        with open(gl.CA_FILE, "wb") as f:
            f.write(data_)
        tls_ctx_reset()
        try:
            ctx_ = gl._tls_context()
            cm.append([len(c_) for c_ in ctx_.cas])
        except ValueError:
            cm.append("ca err")
finally:
    if cm_saved[0] is None:
        sys.modules.pop("tls", None)
    else:
        sys.modules["tls"] = cm_saved[0]
    gl.CA_FILE = cm_saved[1]
    tls_ctx_reset()
check("CA-MULTI: two DER roots are two loads, one is one, junk after a "
      "root is ca err (not the first root alone)",
      cm == [[304, 203], [304], "ca err"], repr(cm))


# --- fifth review (2026-11-16e) ---------------------------------------------

# CA-TAIL: a newline (or \r\n) after the last DER root is dropped; anything
# else after a whole root raises ("ca err"): given whole, mbedtls loaded the
# first root alone and the away server's root was gone without a word; no
# DER at all (PEM) goes whole to modtls
ct = []
for b_ in (_cm_der(300, 1) + _cm_der(200, 2) + b"\r\n",
           _cm_der(300, 1) + b"\n",
           b"-----BEGIN CERTIFICATE-----\nx\n",
           _cm_der(300, 1) + _cm_der(200, 2) + b"\x00junk"):
    try:
        ct.append([len(c_) for c_ in gl._der_certs(b_)])
    except ValueError as e:
        ct.append("ValueError" if "after certificate 2" in str(e) else repr(e))
check("CA-TAIL: white space after the roots is dropped, junk after a whole "
      "root is ca err (not the first root alone), PEM goes whole",
      ct == [[304, 203], [304], [len(b"-----BEGIN CERTIFICATE-----\nx\n")], "ValueError"],
      repr(ct))

# UNV-ENV: UPLOAD_UNVERIFIED (or the old key) not one of its values is said
# in the diag (a print only: in the field the uploads stopped without a
# word); a CA_FILE there that cannot be read is "ca err" (_tls_ready says
# so), not "put it on the board"
ue = []
ue_saved = (gl.UPLOAD_UNVERIFIED, gl._tls_state)
try:
    diag_clear()
    gl.UPLOAD_UNVERIFIED = "0"
    gl._up_env({"UPLOAD_UNVERIFIED": "always"})
    gl._up_env({"UPLOAD_AWAY_UNVERIFIED": "sometimes"})
    ue.append((gl.UPLOAD_UNVERIFIED,
               len([l for l in _rv_diag() if l.startswith("env UPLOAD_UNVERIFIED not 0/home/1")]),
               len([l for l in _rv_diag() if l.startswith("env UPLOAD_AWAY_UNVERIFIED not 1/0")])))
    for ts_ in ("ca err", "unverified", "verified"):
        gl._tls_state = lambda ts_=ts_: ts_
        ue.append(gl._away_unverified())
finally:
    gl.UPLOAD_UNVERIFIED, gl._tls_state = ue_saved
check("UNV-ENV: a bad UPLOAD_UNVERIFIED / UPLOAD_AWAY_UNVERIFIED is a diag "
      "line; ca err is not held as 'unverified'",
      ue == [("0", 1, 1), False, True, False], repr(ue))

# WEB-AWAY-TOKEN / ENV-PARTIAL-TOKEN: WEB_AWAY=1 without WEB_TOKEN is
# refused (the position and the track to a foreign network); a .env read
# part way (EIO) without a WEB_TOKEN in the part read closes the data
# routes (the token may be in the rest: they were left open)
wa = []
wa_saved = (gl.WEB_AWAY, gl.WEB_TOKEN, gl._web_tok_bad[0], gl._env_partial[0])
try:
    diag_clear()
    gl.WEB_TOKEN, gl.WEB_AWAY = None, False
    gl._env_partial[0] = False
    gl._web_env({"WEB_AWAY": "1"})
    wa.append((gl.WEB_AWAY, [l for l in _rv_diag() if "WEB_AWAY" in l]))
    gl._web_env({"WEB_AWAY": "1", "WEB_TOKEN": "abcdefgh"})
    wa.append(gl.WEB_AWAY)
    gl.WEB_TOKEN, gl._web_tok_bad[0] = None, False
    gl.open = lambda p, mode="r", *a: _EeF() if p == ee_p else builtins.open(p, mode, *a)
    env_ = gl.load_env(ee_p)
    del gl.open
    gl._web_env(env_)
    wa.append((gl._env_partial[0], gl.WEB_TOKEN, gl._web_tok_bad[0],
               gl._web_key_ok(b"GET /status.json HTTP/1.0\r\nX-GPS: 1\r\n\r\n", False)))
    env_ = gl.load_env(ee_p)             # read whole: no refusal from it
    gl._web_tok_bad[0] = False
    gl._web_env(env_)
    wa.append((gl._env_partial[0], gl._web_tok_bad[0]))
finally:
    if "open" in vars(gl):
        del gl.open
    gl.WEB_AWAY, gl.WEB_TOKEN, gl._web_tok_bad[0], gl._env_partial[0] = wa_saved
check("WEB-AWAY-TOKEN: WEB_AWAY=1 without WEB_TOKEN is refused (said), with "
      "one it holds; a .env read part way closes every data route",
      wa == [(False, ["env WEB_AWAY 1 without WEB_TOKEN, using 0"]), True,
             (True, None, True, False), (False, False)], repr(wa))

# HOME-APS-EIO: a BSSID file that cannot be read (EIO) is not saved over
# that boot: the next learnt BSSID wrote the part read as the whole list
ha = []
ha_saved = (gl.HOME_APS_FILE, list(gl._wf.wifi.get("home_aps") or []))
try:
    gl.HOME_APS_FILE = os.path.join(_rv_td, "home_aps")
    with open(gl.HOME_APS_FILE, "wb") as f:
        f.write(b"aabbccddeeff\n112233445566\n")
    real_open_ = builtins.open

    def _ha_open(p, mode="r", *a):
        if p == gl.HOME_APS_FILE and "r" in mode:
            raise OSError(5, "EIO")
        return real_open_(p, mode, *a)
    diag_clear()
    gl._bugs.clear()
    gl.open = _ha_open
    gl._wf._home_aps_load()
    del gl.open
    gl._wf.wifi["home_aps"] = [b"\x01\x02\x03\x04\x05\x06"]
    gl._wf._home_aps_save()
    with open(gl.HOME_APS_FILE, "rb") as f:
        ha.append(f.read())
    ha.append((gl._wf._home_aps_ro[0], len([l for l in _rv_diag() if "home aps not read" in l])))
    gl._wf._home_aps_load()                  # read whole: saved again
    ha.append((gl._wf._home_aps_ro[0], len(gl._wf.wifi["home_aps"])))
finally:
    if "open" in vars(gl):
        del gl.open
    gl.HOME_APS_FILE = ha_saved[0]
    gl._wf.wifi["home_aps"] = ha_saved[1]
    gl._wf._home_aps_ro[0] = False
check("HOME-APS-EIO: an unreadable BSSID file is kept as it is that boot "
      "(said once); one read whole is saved again",
      ha == [b"aabbccddeeff\n112233445566\n", (True, 1), (False, 2)], repr(ha))

# DIAG-STAT-EIO: a stat EIO on the diag file is counted and writes nothing
# (taken for "not there", the line went on a full file past DIAG_MAX)
ds = []
ds_saved = (gl.os, gl._diag_errs[0])
try:
    diag_clear()
    with open(gl.DIAG_FILE, "w") as f:
        f.write("x" * 10 + "\n")

    def _ds_stat(p):
        if p == gl.DIAG_FILE:
            raise OSError(5, "EIO")
        return os.stat(p)
    gl.os = _rv_os(stat=_ds_stat)
    e0_ = gl._diag_errs[0]
    gl._diag_write("one more")
    gl.os = ds_saved[0]
    ds.append((gl._diag_errs[0] - e0_, _rv_diag()))
finally:
    gl.os = ds_saved[0]
check("DIAG-STAT-EIO: a diag file whose stat fails takes no line, counted",
      ds == [(1, ["x" * 10])], repr(ds))

# WEB-ACCEPT-BROKEN: an accept error other than EAGAIN (a netif reset under
# the listen socket) closes it and opens it again after WEB_RETRY; each
# pass returned on it, the page dead for good. EAGAIN keeps it
wb = []
wb_saved = (gl.WEB, dict(gl._wf.wifi), gl._web_sock, gl._web_poll)


class _WbSock:
    def __init__(self, err):
        self.err, self.closed = err, False

    def accept(self):
        raise OSError(self.err, "x")

    def close(self):
        self.closed = True


import errno as _errno
try:
    gl.WEB = True
    gl._wf.wifi.update(state="connected", home=True)
    for err_ in (_errno.EAGAIN, _errno.ECONNABORTED, _errno.ENOTCONN, _errno.EBADF):
        diag_clear()
        gl._bugs.clear()
        s_ = _WbSock(err_)
        gl._web_sock, gl._web_poll = s_, None
        gl._web_fail_at[0] = None
        gl._web_acc_err[0] = 0
        for k_ in range(gl.WEB_BROKEN_N):
            if gl._web_sock is s_:
                gl.web_tick()
        wb.append((gl._web_sock is s_, s_.closed, gl._web_fail_at[0] is not None,
                   len([l for l in _rv_diag() if l.startswith("web error listen socket")])))
finally:
    gl.WEB = wb_saved[0]
    gl._wf.wifi.clear()
    gl._wf.wifi.update(wb_saved[1])
    gl._web_sock, gl._web_poll = wb_saved[2], wb_saved[3]
    gl._web_fail_at[0] = None
check("WEB-ACCEPT-BROKEN: EAGAIN, a client gone (ECONNABORTED, ENOTCONN: the "
      "board's numbers) keep the listen socket; WEB_BROKEN_N other errors in a "
      "row close it (said) and open it after WEB_RETRY",
      wb == [(True, False, False, 0)] * 3 + [(False, True, True, 1)], repr(wb))

# NTP-AHEAD / RTC-NTP-AGAIN: an NTP answer over NTP_AHEAD past the build is
# refused (2040 from whoever is on the path made every certificate look
# expired); a newer answer corrects the board clock an older one set (a
# wrong one stayed for the run)
na = []
na_saved = (hl.socket, hl.FW_BUILD)
try:
    hl.socket = _NtpMod
    hl.FW_BUILD = hl._days(2026, 11, 1) * 86400
    b20_ = (hl._days(2026, 11, 1) - hl.EPOCH_DAYS) * 86400
    na.append(_nask(_nreply(b20_ + 86400)) == b20_ + 86400)
    na.append(_nask(_nreply(b20_ + hl.NTP_AHEAD + 86400)))
finally:
    hl.socket, hl.FW_BUILD = na_saved
rn_saved = (list(gl._ntp), gl._rtc_set[0], gl._rtc_ntp[0], gl.st.get("valid"),
            gl.log.get("clock"))
try:
    gl.st["valid"] = False
    gl.log["clock"] = None
    RTC.dt, RTC.sets[:] = (2000, 1, 1, 5, 0, 0, 0, 0), []
    gl._rtc_set[0] = False
    s1_ = (_dt.date(2026, 11, 16) - _dt.date(2020, 1, 1)).days * 86400 + 12 * 3600
    gl._ntp[0] = (s1_ + 10 * 86400, gl._stamp())     # a wrong first answer
    gl._rtc_sync(_clock[0])
    gl._rtc_sync(_clock[0])              # the same answer: nothing
    gl._ntp[0] = (s1_, gl._stamp())      # the next one
    gl._rtc_sync(_clock[0])
    na.append([t_[:3] for t_ in RTC.sets])
finally:
    gl._ntp[:] = rn_saved[0]
    gl._rtc_set[0], gl._rtc_ntp[0] = rn_saved[1], rn_saved[2]
    gl.st["valid"] = rn_saved[3]
    gl.log["clock"] = rn_saved[4]
check("NTP-AHEAD: an answer past NTP_AHEAD after the build is None; a newer "
      "NTP answer corrects the clock an older one set",
      na == [True, None, [(2026, 11, 26), (2026, 11, 16)]], repr(na))

# OTA-SEEN: the newest signed, fresh build the board could install is kept
# (OTA_SEEN): an older build after it is refused (a replay of a manifest the
# server replaced, signed and fresh still); its build time floors the clock,
# with a clock too (an NTP answer of the build's time made every old signed
# manifest fresh); one it cannot install (held) is no record
os_ = []
os_saved = (gl.OTA_SEEN, gl.OTA_KEY, gl.FW_BUILD, gl.HTTP_GET, gl._ota_held,
            gl._ntp[0], gl.log.get("clock"), dict(gl.ota), gl.OTA_URL, gl.esp32,
            gl._ota_dl_begin)
try:
    gl.OTA_SEEN = os.path.join(_rv_td, "ota.seen")
    gl.OTA_KEY = b"0123456789abcdef0123456789abcdef"
    gl.FW_BUILD = 1700000000
    gl.OTA_URL = "http://ota.example/s3/manifest.json"
    gl.esp32 = _FakeEsp32
    gl._ntp[0] = None
    gl.log["clock"] = None
    gl.ota.pop("seen", None)
    held_ = [False]
    gl._ota_held = lambda b: held_[0]
    dl_ = []
    gl._ota_dl_begin = lambda b: dl_.append(b)    # (stops before the download)
    e_far = 1700000000 - gl.EPOCH_2020 + 90 * 86400

    def _os_man(build, e):
        m = {"build": build, "commit": "abc%04d" % (build % 10000), "size": 10,
             "sha256": "0" * 64, "url": "micropython-x.bin", "files": [],
             "board": gl.OTA_BOARD, "expires": e}
        return json.dumps(gl._ota_sign(gl.OTA_KEY, m)).encode()

    def _os_check(build, e):
        body_ = _os_man(build, e)
        gl.HTTP_GET = lambda url, cb, mx: (cb(body_), 200)[1]
        gl._ota_check()
        return gl.ota["state"]
    gl.log["clock"] = (1700000000 - gl.EPOCH_2020 + 1000, gl._stamp())
    held_[0] = True
    os_.append((_os_check(1700000500, e_far), os.path.exists(gl.OTA_SEEN)))
    held_[0] = False
    _os_check(1700000300, e_far)
    _os_check(1700000200, e_far)
    os_.append((list(dl_), gl.ota["state"]))
    with open(gl.OTA_SEEN) as f:
        os_.append(f.read())
    gl.ota.pop("seen", None)             # (a reboot: read from the file)
    gl.log["clock"] = None
    # ended before the newest seen was built: expired without a clock, and
    # with an NTP answer of this firmware's build time
    os_.append(_os_check(1700000400, 1700000300 - gl.EPOCH_2020 - 100))
    gl._ntp[0] = (gl.FW_BUILD - gl.EPOCH_2020, gl._stamp())
    os_.append(_os_check(1700000400, 1700000300 - gl.EPOCH_2020 - 100))
finally:
    (gl.OTA_SEEN, gl.OTA_KEY, gl.FW_BUILD, gl.HTTP_GET, gl._ota_held,
     gl._ntp[0]) = os_saved[:6]
    gl.log["clock"] = os_saved[6]
    gl.ota.clear()
    gl.ota.update(os_saved[7])
    gl.OTA_URL, gl.esp32, gl._ota_dl_begin = os_saved[8:11]
check("OTA-SEEN: a held build is no record; after build B an older signed "
      "one is superseded; the record survives a reboot and B's build time "
      "floors the clock (NTP's answer too)",
      os_ == [("rolled back", False), ([1700000300], "superseded"),
              "1700000300\n", "expired", "expired"], repr(os_))

# HIST-DONE: a batch that went up and into the history, its .pos not
# written, then a reboot: the note on the flash keeps it out of the history
# the second time (pos_wr was in RAM only); the note goes with the commit
hd = []
hd_dir = os.path.join(_rv_td, "histdone")
os.makedirs(hd_dir)
hd_saved = (gl.write_offset, gl._hist_batch)
hd_hist = []
try:
    online(hd_dir)
    hd_p = os.path.join(hd_dir, "20261116_120000.trk")
    make_trk(hd_p, gl.UPLOAD_BATCH + 20)

    def _hd_wo(*a, **k):
        raise OSError(5, "EIO")
    gl.write_offset = _hd_wo
    gl._hist_batch = lambda *a: hd_hist.append(a[:2])
    pump()
    hd.append((len(hd_hist), os.path.exists(hd_p + gl.HIST_DONE)))
    gl.write_offset = hd_saved[0]
    gl.up_reset()                        # (the reboot: up anew, the dir read)
    gl.up.update(url="https://dawarich.example.com", key="secret-key")
    gl._wf.wifi.update(state="connected", ssid="home")
    pump()
    hd.append((len(hd_hist), os.path.exists(hd_p + gl.HIST_DONE), gl.up["hd"]))
finally:
    gl.write_offset, gl._hist_batch = hd_saved
check("HIST-DONE: a batch whose .pos failed is not drawn again after a "
      "reboot; its note goes once the .pos is written",
      hd == [(1, True), (1, False, set())], repr(hd))

# HIST-DONE-QUAR: a 422'd batch copied to .bad and into the history, its
# .pos not written: the next 422 of the same batch draws it no second time
# (the 2xx path's HIST_DONE guard; before, every retry added its points)
hq = []
hq_dir = os.path.join(_rv_td, "histdoneq")
os.makedirs(hq_dir)
hq_saved = (gl.write_offset, gl._hist_batch, gl.MAX_GLOBAL_PAYLOAD)
hq_hist = []
try:
    online(hq_dir)
    gl.MAX_GLOBAL_PAYLOAD = 99           # (the retry after its hold, not
                                         # the global payload backoff)
    hq_p = os.path.join(hq_dir, "20261116_130000.trk")
    make_trk(hq_p, gl.UPLOAD_BATCH + 20)
    _post_code[0] = 422

    def _hq_wo(*a, **k):
        raise OSError(28, "ENOSPC")
    gl.write_offset = _hq_wo
    gl._hist_batch = lambda *a: hq_hist.append(a[:2])
    pump()
    hq.append((len(hq_hist), os.path.exists(hq_p + gl.HIST_DONE)))
    gl.write_offset = hq_saved[0]
    gl.up["hold"].clear()                # (its BACKOFF_MAX hold over)
    gl.up["pos_wr"].clear()              # (a reboot between: RAM's gone,
    pump()                               # the note on the flash holds it)
    hq.append((len(hq_hist), os.path.exists(hq_p + gl.HIST_DONE),
               gl.up["state"]))
finally:
    gl.write_offset, gl._hist_batch, gl.MAX_GLOBAL_PAYLOAD = hq_saved
    _post_code[0] = 201
check("HIST-DONE-QUAR: a quarantined batch whose .pos failed is not drawn "
      "again at the next 422; the note goes with the commit",
      hq == [(1, True), (1, False, "quarantine")], repr(hq))
# (the note not written either, the flash that took no .pos: RAM's pos_wr
# keeps it out of the history, as on the 2xx path)
hq2 = []
hq2_dir = os.path.join(_rv_td, "histdoneq2")
os.makedirs(hq2_dir)
hq2_saved = (gl.write_offset, gl._hist_batch, gl.MAX_GLOBAL_PAYLOAD, gl._hist_done_note)
hq2_hist = []
try:
    online(hq2_dir)
    gl.MAX_GLOBAL_PAYLOAD = 99
    hq2_p = os.path.join(hq2_dir, "20261116_140000.trk")
    make_trk(hq2_p, gl.UPLOAD_BATCH + 20)
    _post_code[0] = 422

    def _hq2_wo(*a, **k):
        raise OSError(5, "EIO")
    gl.write_offset = _hq2_wo
    gl._hist_done_note = lambda *a: None
    gl._hist_batch = lambda *a: hq2_hist.append(a[:2])
    pump()
    gl.write_offset = hq2_saved[0]
    gl.up["hold"].clear()
    pump()
    hq2.append((len(hq2_hist), gl.up["state"], hq2_p in gl.up["pos_wr"]))
finally:
    (gl.write_offset, gl._hist_batch, gl.MAX_GLOBAL_PAYLOAD,
     gl._hist_done_note) = hq2_saved
    _post_code[0] = 201
check("HIST-DONE-QUAR-RAM: no note on the flash either: the batch is drawn "
      "once (pos_wr), its entry gone with the commit",
      hq2 == [(1, "quarantine", False)], repr(hq2))

# RCV-GST-NAK2: GST is "refused" only twice in a row (one FAIL: a hit line,
# a late answer, took GST and the watch off until a restart); an OK clears it
gq = []
gq_saved = (gr_._uc_cmd, gr_._say, dict(gr_.st))
try:
    gr_._say = lambda line: None
    gr_.st.update(gps_ver="x", gst_fails=0, gst_nak=False, naks=None)
    ans_ = [None]
    gr_._uc_cmd = lambda cmd: ans_[0] if cmd.startswith("CFGMSG,0,7,") else True
    gr_._uc_setup()
    gq.append(gr_.st["gst_nak"])
    gr_._uc_setup()
    gq.append(gr_.st["gst_nak"])
    ans_[0] = True
    gr_._uc_setup()
    gq.append((gr_.st["gst_nak"], gr_.st["gst_fails"]))
finally:
    gr_._uc_cmd, gr_._say = gq_saved[:2]
    gr_.st.clear()
    gr_.st.update(gq_saved[2])
check("RCV-GST-NAK2: one refused GST is not 'no GST', two in a row are; "
      "an OK clears it", gq == [False, True, (False, 0)], repr(gq))

# RCV-HZ-WATCH: with GST refused the watch looks at the rate: valid seconds
# at one fix for UC_GST_LOST (GPS_HZ lost with a lost restart banner) set it
# up again; seconds of GPS_HZ fixes do not
hw = []
hw_saved = (dict(gr_.st), gr_.GPS_HZ)
try:
    gr_.GPS_HZ = 5
    now_ = time.ticks_ms()
    # (a run of 31 s at one fix; each case after it breaks one guard only:
    # a run just begun, too few seconds at one fix in it, a second of 5
    # fixes a second ago)
    for run_, n1_, ep5_ in ((now_ - gr_.UC_GST_LOST - 1000, 31, None),
                            (now_ - 5000, 31, None),
                            (now_ - gr_.UC_GST_LOST - 1000, 1, None),
                            (now_ - gr_.UC_GST_LOST - 1000, 31, now_ - 1000)):
        diag_clear()
        gr_.st.update(setup_ok=True, setup_at=now_ - gr_.UC_GST_LOST - 1, extra=0,
                      gst_nak=True, rate_nak=False, ep_at=now_ - 500, ep5_at=ep5_,
                      ep_run=run_, ep1_n=n1_, rx=now_, rx_back=None, gst_said=None)
        gr_._uc_watch(now_)
        hw.append((gr_.st["extra"], [l for l in _rv_diag() if "setup lost" in l]))
finally:
    gr_.st.clear()
    gr_.st.update(hw_saved[0])
    gr_.GPS_HZ = hw_saved[1]
check("RCV-HZ-WATCH: GST refused, a run of UC_GST_LOST at one fix is a lost "
      "setup; a run just begun (a fix regained) or GPS_HZ fixes are not",
      hw == [(1, ["gps setup lost: 1 fix/s"]), (0, []), (0, []), (0, [])], repr(hw))

# RCV-VIEW-TAIL: the GSV skip window ending inside a second skips the rest of
# that second (its L1 sets were skipped, its L5 read: the view counted L5's
# fewer); the next second is read
vt = []
vt_saved = (dict(gr_._uc_sv), list(gr_._sec))
try:
    now_ = time.ticks_ms()
    gr_._sec[0] = 120000
    gr_._uc_sv.update(until=time.ticks_add(now_, 10), sec=None)
    vt.append(gr_._uc_gsv_skip())        # in the window
    _clock[0] += 20
    vt.append(gr_._uc_gsv_skip())        # past it, the same second
    gr_._sec[0] = 120001
    vt.append((gr_._uc_gsv_skip(), gr_._uc_sv["until"]))
finally:
    gr_._uc_sv.update(vt_saved[0])
    gr_._sec[:] = vt_saved[1]
check("RCV-VIEW-TAIL: the skip window's last second is skipped whole, the "
      "next one read", vt == [True, True, (False, None)], repr(vt))

# RCV-CNT-MASK: the sentence counts wrap at CNT_MASK (a small int; past
# 2**30 each += made a long, ~40 a second)
cm2 = []
cm2_saved = (gr_.st["ok"], gr_.st["err"])
try:
    src_ = _slurp(os.path.join(ROOT, "gps_receiver.py"))
    cm2.append((src_.count('st["ok"] += 1'), src_.count('st["err"] += 1'),
                src_.count("& CNT_MASK")))
    gr_.st["ok"] = gr_.CNT_MASK          # (the next one wraps to 0)
    gr_.handle(nmea("GPRMC,120002.00,V,,,,,,,171026,,,N"))
    cm2.append(gr_.st["ok"])
finally:
    gr_.st["ok"], gr_.st["err"] = cm2_saved
check("RCV-CNT-MASK: every ok/err count wraps at CNT_MASK",
      cm2 and cm2[0][:2] == (0, 0) and cm2[0][2] >= 9 and cm2[1] == 0, repr(cm2))

# RCV-SYS-AGAIN: after a restart of its own (a power dip: back at the
# default mask) GPS_SYS is asked and sent again; not after the restart the
# mask itself makes (UC_SYS_SETTLE), at most UC_SYS_MAX a boot
sa = []
sa_saved = dict(gr_.st)
try:
    now_ = time.ticks_ms()
    for at_ in (now_ - gr_.UC_SYS_SETTLE - 1, now_ - 1000):
        gr_.st.update(uc_sys_sent=True, uc_sys=5, uc_sys_at=at_)
        gr_._gps_restarted()
        sa.append((gr_.st["uc_sys_sent"], gr_.st["uc_sys"]))
finally:
    gr_.st.clear()
    gr_.st.update(sa_saved)
check("RCV-SYS-AGAIN: a restart of its own asks GPS_SYS again, the mask's "
      "own restart does not; UC_SYS_MAX a boot",
      sa == [(False, None), (True, 5)] and gr_.UC_SYS_MAX >= 1
      and 'st["uc_sys_n"] < UC_SYS_MAX' in _slurp(os.path.join(ROOT, "gps_receiver.py")),
      repr(sa))

# DEPLOY-SWAP-CUT / -FAIL / -RESET / KEEP-TFT: a swap cut by a signal or a
# failed rename is finished (the rest swapped in) before any reset: the trap
# reset a mixed set (the old main.py over new modules); one that cannot be
# finished leaves the board stopped and says so; a reset that fails after a
# whole swap is a warning, not "Swap FAILED"; a frozen firmware without the
# display's code keeps its gps_tft .mpy files
dp_td = tempfile.mkdtemp(prefix="deploy5-")   # (the first one is gone by now)
dk = []
for env_ in ({"FAKE_RENAME_MAX": "1", "FAKE_SWAP_KILL": "1", "FAKE_FROZEN": "full"},
             {"FAKE_RENAME_MAX": "1", "FAKE_FROZEN": "full"},
             {"FAKE_RENAME_MAX": "0", "FAKE_RENAME_ALL": "1", "FAKE_FROZEN": "full"},
             {"FAKE_RESET_FAIL": "1", "FAKE_FROZEN": "full"}):
    rc, out, err, dev, calls = deploy_run(env_)
    left_ = sorted(n for n in os.listdir(dev) if n.endswith(".dpl"))
    lg_ = dev_logger(dev)
    dk.append((rc == 0, dev_file(dev, "main.py") != b"old main", left_,
               lg_[-1:] == ["reset"], "Swap FAILED" in err,
               "WARNING: every file is in" in err))
for fz_, keep_ in (("sha-only", True), ("full", False)):
    rc, out, err, dev, calls = deploy_run({"FAKE_FROZEN": fz_, "FAKE_DEV_TFT": "1"})
    dk.append((rc == 0, (dev_file(dev, "gps_tft.mpy") is not None) == keep_))
check("DEPLOY-SWAP-CUT: a swap cut by a signal or a rename is finished before "
      "the reset; one that cannot be leaves the board stopped (said); a "
      "failed reset after a whole swap is a warning; a frozen firmware "
      "without the display's code keeps its gps_tft.mpy",
      dk == [(False, True, [], True, False, False),
             (True, True, [], True, False, False),
             (False, False, ["main.py.dpl", "web.html.gz.dpl"], False, True, False),
             (True, True, [], True, False, True),
             (True, True), (True, True)], repr(dk))

# BUILD-RESUME-SUM / BUILD-TMP-AGE: the published build again is a cleanup
# only when its files' sums are the manifest's (a cut republish of the same
# commit left a new image under the old manifest: every board failed its
# sum); a .tmp under an hour old is another publish's, it stays
if shutil.which("bash") and web_min:
    br = []
    key5_ = os.path.join(tempfile.mkdtemp(dir=dp_td), "ota.key")
    with open(key5_, "w") as f:
        f.write("0123456789abcdef0123456789abcdef\n")
    os.chmod(key5_, 0o600)
    dest_s = tempfile.mkdtemp(dir=dp_td)
    s_env = {"OTA_KEY_FILE": key5_, "OTA_DEST": "fakehost:" + dest_s,
             "FAKE_CT": "1700000400"}
    br.append(build_run(["--publish"], s_env)[0])
    bin_ = [n for n in os.listdir(dest_s) if n.endswith(".bin")][0]
    with open(os.path.join(dest_s, bin_), "wb") as f:
        f.write(b"another build's image")
    with open(os.path.join(dest_s, "web-x.html.gz.tmp"), "w") as f:
        f.write("another publish, uploading")
    rc_, out_, err_, _w, c_ = build_run(["--publish"], s_env)
    with open(os.path.join(dest_s, "manifest.json")) as f:
        man_ = json.load(f)
    with open(os.path.join(dest_s, bin_), "rb") as f:
        got_ = hashlib.sha256(f.read()).hexdigest()
    br.append((rc_, "not the ones its manifest signs" in out_,
               len([c for c in c_ if c[0] == "scp"]), got_ == man_.get("sha256"),
               os.path.exists(os.path.join(dest_s, "web-x.html.gz.tmp"))))
    rc_, out_, err_, _w, c_ = build_run(["--publish"], s_env)
    br.append((rc_, "already published" in out_))
    check("BUILD-RESUME-SUM: a live image that is not its manifest's is "
          "published again (not a cleanup); then it is a cleanup; a young "
          ".tmp stays", br == [0, (0, True, 3, True, True), (0, True)], repr(br))
else:
    skip_check("BUILD-RESUME-SUM", "no bash or web_min")


# --- sixth review (2026-11-16f) ---------------------------------------------

# ENV-TOKEN-ANSI: a WEB_TOKEN that is not UTF-8 (an ANSI .env) was skipped
# and the data routes stayed open; a key line not UTF-8 may be it too
et = []
et_saved = (gl.WEB_TOKEN, gl._web_tok_bad[0])
try:
    for body_ in (b"SSID=a\nWPA2=b\nWEB_TOKEN=abcd\xe9fghij\n",
                  b"SSID=a\nWPA2=b\nWEB_T\xd6KEN=abcdefghij\n",
                  b"SSID=a\nWPA2=b\n"):
        p_ = os.path.join(_rv_td, "env-ansi")
        with open(p_, "wb") as f:
            f.write(body_)
        gl.WEB_TOKEN, gl._web_tok_bad[0] = None, False
        gl._web_env(gl.load_env(p_))
        et.append(gl._web_tok_bad[0])
finally:
    gl.WEB_TOKEN, gl._web_tok_bad[0] = et_saved
check("ENV-TOKEN-ANSI: a WEB_TOKEN not UTF-8 closes the data routes, so does "
      "a key that is not UTF-8 (it may be WEB_TOKEN: the read is not whole); "
      "no token leaves them as they are",
      et == [True, True, False], repr(et))

# ENV-PARTIAL-NETS: a .env read part way drops an SSID whose WPA2 was not
# read (tried open, an open twin of the home SSID was home)
en = []
en_saved = gl._env_partial[0]
try:
    gl._env_partial[0] = True
    en.append([n["ssid"] for n in gl._load_nets({"SSID": "home", "SSID2": "cafe",
                                                 "WPA2_2": "x"})])
    gl._env_partial[0] = False
    en.append([n["ssid"] for n in gl._load_nets({"SSID": "home"})])
finally:
    gl._env_partial[0] = en_saved
check("ENV-PARTIAL-NETS: read part way, an SSID without its WPA2 is dropped; "
      "read whole it is an open network as before",
      en == [["cafe"], ["home"]], repr(en))

# NTP-FLOOR / NTP-DOUBT: an NTP answer before the newest signed build seen is
# refused (the floor), and a verified POST's handshake failing with the board
# clock from NTP asks NTP again (once an answer); another network asks again
nf = []
nf_saved = (hl.socket, hl.FW_BUILD, dict(hl.ota), hl.OTA_SEEN)
try:
    hl.socket = _NtpMod
    hl.FW_BUILD = hl._days(2026, 11, 1) * 86400
    hl.OTA_SEEN = os.path.join(_rv_td, "ota.seen.hl")
    hl.ota["seen"] = hl._days(2026, 11, 10) * 86400
    b20_ = (hl._days(2026, 11, 5) - hl.EPOCH_DAYS) * 86400
    nf.append(_nask(_nreply(b20_)))
    nf.append(_nask(_nreply(b20_ + 10 * 86400)) == b20_ + 10 * 86400)
finally:
    hl.socket, hl.FW_BUILD, hl.OTA_SEEN = nf_saved[0], nf_saved[1], nf_saved[3]
    hl.ota.clear()
    hl.ota.update(nf_saved[2])
nd_saved = (list(gl._ntp), gl._rtc_ntp[0], gl._ntp_doubted[0])
try:
    a_ = (100, gl._stamp())
    gl._ntp[0], gl._ntp[1] = a_, gl._stamp()
    gl._rtc_ntp[0] = a_
    gl._ntp_doubted[0] = None
    gl._ntp_doubt()
    nf.append(gl._ntp[1])
    gl._ntp[1] = gl._stamp()
    gl._ntp_doubt()                      # (the same answer: once)
    nf.append(gl._ntp[1] is not None)
finally:
    gl._ntp[:] = nd_saved[0]
    gl._rtc_ntp[0], gl._ntp_doubted[0] = nd_saved[1], nd_saved[2]
_nf_src = _slurp(os.path.join(ROOT, "gps_logger.py"))
check("NTP-FLOOR: an NTP answer before the newest signed build seen is None; "
      "a TLS handshake failure on NTP's clock asks again once; another network "
      "asks again",
      nf == [None, True, None, True]
      and 'if _post_phase[0] == "tls":\n            _ntp_doubt()' in _nf_src
      and 'elif L._ntp_net[0] != wifi["ssid"]:'
      in _slurp(os.path.join(ROOT, "gps_wifi.py")), repr(nf))

# HIST-DONE-MEM: a MemoryError at the commit, then an OSError: the batch's
# note is on the flash (a reboot drew it again)
hm = []
hm_dir = os.path.join(_rv_td, "histmem")
os.makedirs(hm_dir)
hm_saved = (gl.commit_offset, gl._hist_batch)
try:
    online(hm_dir)
    hm_p = os.path.join(hm_dir, "20261116_130000.trk")
    make_trk(hm_p, gl.UPLOAD_BATCH + 20)
    errs_ = [MemoryError(), OSError(5, "EIO")]

    def _hm_co(*a, **k):
        raise errs_.pop(0)
    gl.commit_offset = _hm_co
    hm_n = []
    gl._hist_batch = lambda *a: hm_n.append(1)
    pump()
    gl.up["skip"] = None
    pump()
    hm.append((len(hm_n), os.path.exists(hm_p + gl.HIST_DONE)))
finally:
    gl.commit_offset, gl._hist_batch = hm_saved
check("HIST-DONE-MEM: a MemoryError then an OSError at the commit: drawn "
      "once, the note written", hm == [(1, True)], repr(hm))

# RCV-RATE-NAK2 / RCV-SYS-MAX / RCV-STAMPS / RCV-GST-ONCE: the rate is
# "refused" only twice in a row too (an OK clears it); the mask's last send
# is said; a restart of its own asks the mask anew even when none was sent;
# the new times are wrap-checked; the first GST refusal says so
rr = []
rr_saved = (gr_._uc_cmd, gr_._say, dict(gr_.st), gr_.UC_SYS)
try:
    gr_._say = lambda line: None
    gr_.st.update(gps_ver="x", rate_fails=0, rate_nak=False, naks=None)
    ans_ = [None]
    gr_._uc_cmd = lambda cmd: ans_[0] if cmd.startswith("CFGNAV") else True
    gr_._uc_setup()
    rr.append(gr_.st["rate_nak"])
    gr_._uc_setup()
    rr.append(gr_.st["rate_nak"])
    ans_[0] = True
    gr_._uc_setup()
    rr.append(gr_.st["rate_nak"])
    diag_clear()
    gr_.UC_SYS = 5
    gr_.st.update(uc_sys_sent=False, uc_sys_n=gr_.UC_SYS_MAX, sys_said=False)
    gr_._uc_setup()
    gr_._uc_setup()
    rr.append(len([l for l in _rv_diag() if "GPS_SYS sent" in l]))
    gr_.st.update(uc_sys_sent=False, uc_sys=5, uc_sys_at=None)
    gr_._gps_restarted()
    rr.append(gr_.st["uc_sys"])
    rr.append(all(k_ in gr_._STAMPS for k_ in ("ep_at", "ep5_at", "ep_run", "uc_sys_at")))
    now_ = time.ticks_ms()
    diag_clear()
    gr_.st.update(setup_ok=True, setup_at=now_ - gr_.UC_GST_LOST - 1, extra=0,
                  gst_at=None, rx=now_, rx_back=None, gst_nak=False, gst_fails=1,
                  gst_said=None)
    gr_._uc_watch(now_)
    rr.append([l for l in _rv_diag() if "setup lost" in l])
finally:
    gr_._uc_cmd, gr_._say = rr_saved[:2]
    gr_.st.clear()
    gr_.st.update(rr_saved[2])
    gr_.UC_SYS = rr_saved[3]
check("RCV-RATE-NAK2: a refused rate twice in a row, an OK clears it; the "
      "mask's limit is said once; a restart of its own asks the mask anew; the "
      "new times are wrap-checked; a first GST refusal says so",
      rr == [False, True, False, 1, None, True,
             ["gps setup lost: GST refused once, asked again"]], repr(rr))

# DEPLOY-PREFLIGHT / -RESET2 / -PEND-CUT / -SEEN: a .dpl gone before the swap
# swaps nothing (the old install stays, no roll forward of the rest); a reset
# that fails twice is said; a cut swap with an OTA pending is finished and
# the logger run, no reset; OTA_SEEN_RESET=1 removes /ota.seen; the trap
# ignores a second Ctrl-C
dp = []
rc, out, err, dev, calls = deploy_run({"FAKE_DPL_GONE": "main.py", "FAKE_FROZEN": "full"})
dp.append((rc != 0, "Swap refused" in err, dev_file(dev, "main.py") == b"old main",
           dev_file(dev, "web.html.gz") is None))
rc, out, err, dev, calls = deploy_run({"FAKE_RESET_FAIL": "2", "FAKE_FROZEN": "full"})
dp.append((rc != 0, "WARNING: the reset failed: power" in err,
           dev_file(dev, "main.py") != b"old main"))
rc, out, err, dev, calls = deploy_run({"FAKE_OTA_PENDING": "1", "FORCE_PENDING": "1",
                                       "FAKE_RENAME_MAX": "1", "FAKE_FROZEN": "full"})
lg_ = dev_logger(dev)
dp.append((dev_file(dev, "main.py") != b"old main",
           sorted(n for n in os.listdir(dev) if n.endswith(".dpl")),
           lg_[-1:] == ["run import gps_logger; gps_logger.run()"],
           not [l for l in lg_ if l.startswith("reset")]))
rc, out, err, dev, calls = deploy_run({"OTA_SEEN_RESET": "1", "FAKE_DEV_SEEN": "1",
                                       "FAKE_FROZEN": "full"})
dp.append((rc == 0, dev_file(dev, "ota.seen")))
_dp6 = _slurp(os.path.join(ROOT, "deploy.sh"))
dp.append(_dp6.index("trap '' INT TERM HUP") < _dp6.index('if [ "${SWAPPING:-0}" = 1 ]'))
check("DEPLOY-PREFLIGHT: a .dpl gone swaps nothing (old install kept); a twice "
      "failed reset is said; a cut swap with an OTA pending is finished, the "
      "logger run, no reset; OTA_SEEN_RESET=1 removes /ota.seen; the trap "
      "ignores a second signal",
      dp == [(True, True, True, True), (True, True, True),
             (True, [], True, True), (True, None), True], repr(dp))

# BUILD-TMP-OLD: through a symlinked OTA_DEST a .tmp an hour old goes, a
# young one stays (find without -H read the link alone: none went)
if shutil.which("bash") and web_min:
    bt = []
    real_ = tempfile.mkdtemp(dir=dp_td)
    link_ = real_ + "-link"
    os.symlink(real_, link_)
    t_env = {"OTA_KEY_FILE": key5_, "OTA_DEST": "fakehost:" + link_,
             "FAKE_CT": "1700000500"}
    bt.append(build_run(["--publish"], t_env)[0])
    for n_, age_ in (("old.bin.tmp", 7200), ("young.bin.tmp", 60)):
        with open(os.path.join(real_, n_), "w") as f:
            f.write("x")
        t_ = time.time() - age_
        os.utime(os.path.join(real_, n_), (t_, t_))
    bt.append(build_run(["--publish"], t_env)[0])
    bt.append(sorted(n for n in os.listdir(real_) if n.endswith(".tmp")))
    _bf6 = _slurp(os.path.join(ROOT, "tools", "build_firmware.sh"))
    check("BUILD-TMP-OLD: a .tmp an hour old goes through a symlinked OTA_DEST, "
          "a young one stays; unreadable sums are said as such; FORCE=1 warns "
          "of superseded",
          bt == [0, 0, ["young.bin.tmp"]]
          and "sums could not be read" in _bf6 and "OTA_SEEN_RESET=1" in _bf6, repr(bt))
else:
    skip_check("BUILD-TMP-OLD", "no bash or web_min")

# --- seventh review (2026-11-16g) -------------------------------------------

# OTA-SEEN-EIO: /ota.seen that cannot be read (not ENOENT) refuses the update
# that boot and is not written over: taken for "no file", a replayed older
# manifest passed and its build replaced the newer record for good; read
# again at the next check
oe = []
oe_saved = (gl.OTA_SEEN, gl.OTA_KEY, gl.FW_BUILD, gl.HTTP_GET, gl._ota_held,
            gl._ntp[0], gl.log.get("clock"), dict(gl.ota), gl.OTA_URL, gl.esp32,
            gl._ota_dl_begin)
try:
    oe_dir = os.path.join(_rv_td, "seen-eio")
    os.makedirs(oe_dir)                  # (open() of a folder: EISDIR)
    gl.OTA_SEEN = oe_dir
    gl.OTA_KEY = b"0123456789abcdef0123456789abcdef"
    gl.FW_BUILD = 1700000000
    gl.OTA_URL = "http://ota.example/s3/manifest.json"
    gl.esp32 = _FakeEsp32
    gl._ntp[0] = None
    gl.log["clock"] = None
    gl.ota.pop("seen", None)
    gl._ota_held = lambda b: False
    oe_dl = []
    gl._ota_dl_begin = lambda b: oe_dl.append(b)
    e_far = 1700000000 - gl.EPOCH_2020 + 90 * 86400
    oe.append((_os_check(1700000200, e_far), oe_dl[:], gl._clock_floor()
               == gl.FW_BUILD - gl.EPOCH_2020))
    oe_f = os.path.join(_rv_td, "seen-eio.ok")
    with open(oe_f, "w") as f:
        f.write("1700000300\n")
    gl.OTA_SEEN = oe_f                   # (readable again)
    oe.append((_os_check(1700000200, e_far), oe_dl[:]))
    with open(oe_f) as f:
        oe.append(f.read())
finally:
    (gl.OTA_SEEN, gl.OTA_KEY, gl.FW_BUILD, gl.HTTP_GET, gl._ota_held,
     gl._ntp[0]) = oe_saved[:6]
    gl.log["clock"] = oe_saved[6]
    gl.ota.clear()
    gl.ota.update(oe_saved[7])
    gl.OTA_URL, gl.esp32, gl._ota_dl_begin = oe_saved[8:11]
