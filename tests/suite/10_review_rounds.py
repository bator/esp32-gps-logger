# Part 10 of the suite (tests/test_gps_logger.py runs it): see
# tests/suite/README.md. Run in the runner's namespace, in order.



_RgNtpSock.socket = _RgNtpSock
_rg_u = lambda y, mo, d: calendar.timegm((y, mo, d, 0, 0, 0))
_rg_v = lambda u: (u + 2208988800) % (1 << 32)       # NTP seconds, 32 bits
_rg_s = hl.socket, hl.FW_BUILD, hl.feed
hl.socket = _RgNtpSock
hl.feed = lambda: _RgNtpSock.ev.append("feed")


def _rg_ask(v, build):
    _RgNtpSock.reply, hl.FW_BUILD = v, build
    return hl._ntp_ask()


_rg_ev = None
_rg_a = [_rg_ask(_rg_v(_rg_u(2026, 11, 20)), _rg_u(2026, 11, 8)),
         _rg_ask(10, _rg_u(2026, 11, 8)),                     # 1900: not 2036
         _rg_ask(10 + 3 * 86400, _rg_u(2026, 11, 8)),
         _rg_ask(1000000000, _rg_u(2026, 11, 8)),             # 1931: not 2067
         _rg_ask(_rg_v(_rg_u(2037, 6, 1)), _rg_u(2033, 1, 1)),  # a real 2037
         _rg_ask(_rg_v(_rg_u(2037, 6, 1)), _rg_u(2026, 11, 8)),  # an old build
         _rg_ask(0, _rg_u(2033, 1, 1))]
_RgNtpSock.ev[:] = []
_rg_ask(_rg_v(_rg_u(2026, 11, 20)), _rg_u(2026, 11, 8))
_rg_ev = list(_RgNtpSock.ev)
hl.socket, hl.FW_BUILD, hl.feed = _rg_s
_rg_d20 = lambda u: u - _rg_u(2020, 1, 1)
check("RG-4: _ntp_ask believes the next era only within NTP_ERA of the build (1900 and 1931 "
      "are no 2036 and 2067; a real 2037 is, for a build of 2033); feed() before and "
      "after the name lookup",
      _rg_a == [_rg_d20(_rg_u(2026, 11, 20)), None, None, None, _rg_d20(_rg_u(2037, 6, 1)),
                None, None] and _rg_ev == ["feed", "dns", "feed"], repr((_rg_a, _rg_ev)))

# RG-5: a board on a desk without a usable fix goes dark too; no stamp ages past 2**30 ms
_lt = _LightTft()
_rg_t0, _rg_g, _rg_d0 = hl._tft, (hl.TFT_LIGHT, hl.TFT_IDLE, hl.TFT_WAKE), hl._diag_write
hl._tft, hl._diag_write = _lt, lambda l: None
hl.TFT_LIGHT, hl.TFT_IDLE, hl.TFT_WAKE = 30, 300000, 60000
_rg_reset()
hl._tft_l[:] = [None, None, None]
_rg_sl = hl.log["still"]
hl._wf.wifi.update(state="connected", home=True)
_T = 7000000
_rg_d = []
for _dd in (0, 299000, 301000):
    hl._tft_light(_T + _dd)
    _rg_d.append(_lt.lv[-1])
_rg_sl["last_at"] = hl._stamp()                # a usable fix: not a stay
hl._tft_light(_T + 302000)
_rg_d.append(_lt.lv[-1])
_rg_sl["last_at"] = None
hl._tft_light(_T + 303000)                 # no fix again: a stay, TFT_IDLE from now
_rg_d.append(_lt.lv[-1])
hl._tft_light(_T + 303000 + 301000)
_rg_d.append(_lt.lv[-1])
hl._wf.wifi.update(state="offline", home=False)   # away without a fix: lit (in a bag, a tunnel)
hl._tft_light(_T + 700000)
_rg_d.append(_lt.lv[-1])
hl._tft_light(_T + 700000 + 3600000)
_rg_d.append(_lt.lv[-1])
check("RG-5: at home on the home network with no usable fix for STILL_GAP counts as a stay "
      "(dark after TFT_IDLE); a usable fix, or being away, does not",
      _rg_d == [30, 30, 0, 30, 30, 0, 30, 30], repr(_rg_d))
# 13 days of stay and one press of the button, one tick every 30 s, on a wrapping clock
_wrap = 1 << 30
_td0, _ta0 = time.ticks_diff, time.ticks_add
time.ticks_diff = lambda a, b: (a - b + (_wrap >> 1)) % _wrap - (_wrap >> 1)
time.ticks_add = lambda a, b: (a + b) % _wrap
_rg_reset()
hl._wf.wifi.update(state="offline", home=False)
hl.log["still"]["active"] = True
_lt.lv[:] = []
hl._tft_l[:] = [None, None, None]
_n = 0
try:
    hl._tft_l[2] = 5000
    for _n in range(13 * 86400 // 30 + 40):
        hl._tft_light((5000 + _n * 30000) % _wrap)
finally:
    time.ticks_diff, time.ticks_add = _td0, _ta0
_rg_w = list(_lt.lv)
hl.log["still"]["active"] = False
hl._tft, hl._diag_write = _rg_t0, _rg_d0
hl.TFT_LIGHT, hl.TFT_IDLE, hl.TFT_WAKE = _rg_g
hl._tft_l[:] = [None, None, None]
check("RG-5: after 13 days of stay (12.4 d is 2**30 ms) the display is still dark, and the "
      "button of day 0 does not light it again",
      _rg_w == [100, 30, 0], repr(_rg_w))

# RG-7: the history trims whole days; a GSA without a system id
_rg_h = os.path.join(_rg_td, "hist")
os.makedirs(_rg_h)
_rg_hs = hl.HIST_DIR, hl.free
hl.HIST_DIR = _rg_h
for _n in ("20261101.trb", "20261101.trk", "20261102.trb", "20261103.trb"):
    with open(os.path.join(_rg_h, _n), "w") as f:
        f.write("x")
hl.free = lambda: 0 if len(os.listdir(_rg_h)) > 3 else 1 << 30
hl._hist_trim(1000)
_rg_a1 = sorted(os.listdir(_rg_h))
hl.free = lambda: 0
hl._hist_trim(1000)
_rg_a2 = sorted(os.listdir(_rg_h))
shutil.rmtree(_rg_h)
os.makedirs(_rg_h)
for _n in ("20261103.trb", "20261103.trk"):
    with open(os.path.join(_rg_h, _n), "w") as f:
        f.write("x")
hl._hist_trim(1000)
_rg_a3 = sorted(os.listdir(_rg_h))
hl.HIST_DIR, hl.free = _rg_hs
check("RG-7: _hist_trim drops a day at a time (a day's .trb and .trk go together) and keeps "
      "the newest day whole, whatever it holds",
      _rg_a1 == ["20261102.trb", "20261103.trb"] and _rg_a2 == ["20261103.trb"]
      and _rg_a3 == ["20261103.trb", "20261103.trk"], repr((_rg_a1, _rg_a2, _rg_a3)))
_rg_u2 = []
for _tk, _bd in (("GP", "GPGSA,A,3,01,02,03,,,,,,,,,,1.5,0.9,1.2"),
                 ("GL", "GLGSA,A,3,65,66,,,,,,,,,,,1.5,0.9,1.2"),
                 ("GN", "GNGSA,A,3,01,02,,,,,,,,,,,1.5,0.9,1.2"),
                 ("GN", "GNGSA,A,3,07,08,,,,,,,,,,,1.5,0.9,1.2,3")):
    hl._rcv._uc_sv["gsa"] = hl._rcv._uc_sv["gt"] = None   # a new round each
    _uc_feed(hl, _nmea(_bd))
    _rg_u2.append(list(hl._rcv._uc_sv["used"]))
check("RG-7: a GSA before NMEA 4.10 (no system id) counts for its talker's system, a GN one "
      "for none; with the id (4.10) as before",
      _rg_u2 == [[1, 2, 3], [6 << 8 | 65, 6 << 8 | 66], [], [2 << 8 | 7, 2 << 8 | 8]],
      repr(_rg_u2))
hl.LOG_DIR, hl.DIAG_FILE, hl.DIAG_OLD, hl._diag_write = _rg_saved
shutil.rmtree(_rg_td, ignore_errors=True)

# OTA: each board only its own firmware
_mf = {"build": 5, "commit": "abc1234", "size": 9, "sha256": "0" * 64,
       "url": "x.bin", "files": []}
_mfs = dict(_mf, board="GPS_LOGGER_S3")
check("OTA-BOARD: the board takes only a manifest naming it, and the name is signed",
      hl._ota_manifest_ok(_mfs) and not hl._ota_manifest_ok(_mf)
      and not hl._ota_manifest_ok(dict(_mf, board="GPS_LOGGER_C6"))
      and hl._ota_signed(_mfs) == hl._ota_signed(_mf) + b"|board=GPS_LOGGER_S3")
_uart_rx[:] = b""

# --- 2026-11 review: robustness (RB-n) and guards the suite did not notice
# being removed (GD-n) ---------------------------------------------------------
gl = _reload_logger()
_rb_dir = tempfile.mkdtemp(prefix="rb-")
gl.LOG_DIR = os.path.join(_rb_dir, "gpx")
gl.HIST_DIR = os.path.join(_rb_dir, "hist")
os.makedirs(gl.LOG_DIR)
os.makedirs(gl.HIST_DIR)
gl._rcv.reset()
gl.log_reset()
gl._wf.wifi_reset()
gl.up_reset()


class _RbConn(object):
    """An accepted client: what it asked for, what it got."""
    def __init__(self, req=b""):
        self.req, self.sent, self.closed = req, bytearray(), False
    def settimeout(self, t):
        pass
    def recv(self, n):
        out, self.req = self.req[:n], self.req[n:]
        return out
    def write(self, b):
        self.sent.extend(b)
        return len(b)
    def send(self, b):
        self.sent.extend(b)
        return len(b)
    sendall = send
    def close(self):
        self.closed = True


class _RbListen(object):
    """The listening socket: bind/listen as asked, failing at the name in
    oom with a MemoryError, accept what waits, EAGAIN otherwise."""
    oom = None
    made = []
    def __init__(self):
        self.waiting, self.accepts, self.closed = [], 0, False
        _RbListen.made.append(self)
    def _oom(self, name):
        if _RbListen.oom == name:
            raise MemoryError("memory allocation failed")
    def setsockopt(self, *a):
        pass
    def bind(self, a):
        self._oom("bind")
    def listen(self, n):
        self._oom("listen")
    def setblocking(self, b):
        pass
    def accept(self):
        self._oom("accept")
        self.accepts += 1
        if not self.waiting:
            raise OSError(11)
        return self.waiting.pop(0), ("1.2.3.4", 5)
    def close(self):
        self.closed = True


class _RbSockMod(object):
    AF_INET, SOCK_STREAM, SOL_SOCKET, SO_REUSEADDR = 2, 1, 1, 4
    @staticmethod
    def socket(*a):
        if _RbListen.oom == "socket":
            raise MemoryError("memory allocation failed")
        return _RbListen()
    @staticmethod
    def getaddrinfo(host, port):
        return [(2, 1, 0, "", (host, port))]


def _gm_zero():
    """Every guarded MemoryError count to 0 (one list entry before RN-3)."""
    gm = gl._guard_mem
    for k in (gm if isinstance(gm, dict) else range(len(gm))):
        gm[k] = [0, None] if isinstance(gm[k], list) else 0


def _gm_set(name, n):
    """A tick's guarded MemoryError count n, the last one just now."""
    gl._guard_mem[name] = [n, gl.time.ticks_ms()]


def _rb_web(home=True, away=False):
    """The server closed, WEB on, connected; home and WEB_AWAY as asked
    (home by default: off home without WEB_AWAY nothing is served)."""
    gl._web_close()
    gl.socket = _RbSockMod
    gl.WEB, gl.WEB_AWAY = True, away
    gl._wf.wifi_reset()
    gl._wf.wifi.update(state="connected", ip="192.168.1.60", home=home)
    del _RbListen.made[:]
    _RbListen.oom = None
    gl.ota["pend"] = None
    gl._tick_bug.clear()
    _gm_zero()


_rb_socket = gl.socket

# RB-WEB-NET: the page has no password: off home it is served only with
# WEB_AWAY=1 (which also keeps the radio on for it there). Before, a
# hotspot or a friend's network got the live position, the 7-day track and
# the diag log's SSIDs whenever the radio was up for the uploads
_rb_rows = []
for _h, _a in ((True, False), (False, False), (False, True)):
    _rb_web(_h, _a)
    gl.web_tick()
    _made = len(_RbListen.made)
    _c = _RbConn(b"GET /nope HTTP/1.1\r\nHost: 192.168.1.60\r\n\r\n")
    if _made:
        _RbListen.made[-1].waiting.append(_c)
    gl.web_tick()
    _s1 = bytes(_c.sent[:12])
    gl._wf.wifi["state"] = "sleep"           # (asleep, on any network: closed)
    gl.web_tick()
    _rb_rows.append((_made, _s1, gl._web_sock is None))
_rb_web(True, False)                     # open at home, then on another
gl.web_tick()                            # network (a roam): closed there
gl._wf.wifi["home"] = False
gl.web_tick()
_rb_rows.append((len(_RbListen.made), _RbListen.made[-1].closed,
                 gl._web_sock is None))
check("RB-WEB-NET: at home the page answers, off home only with WEB_AWAY "
      "(without it no socket, or the open one closed); with the radio "
      "asleep the socket is closed",
      _rb_rows == [(1, b"HTTP/1.0 404", True), (0, b"", True),
                   (1, b"HTTP/1.0 404", True), (1, True, True)],
      repr(_rb_rows))

# RB-OOM: one MemoryError in the page's accept()/socket setup or a status
# line went through run()'s crash branch: a reset, a boot-fail and, an OTA
# pending, /ota.mark "crash" blaming a good build


def _rb_loop(n=5):
    """n passes of _loop; "ran" or what left it (run()'s crash branch)."""
    k = [0]
    def _sl(ms):
        _clock[0] += ms
        k[0] += 1
        if k[0] >= n:
            raise KeyboardInterrupt
    # (ntp_tick too: the real one asked NTP once due, and what these
    # checks saw depended on how far the clock had got)
    saved = (gl.time.sleep_ms, gl._wf.wifi_tick, gl.upload_tick, gl.ota_tick,
             gl.log_tick, gl._rcv.gps_check, gl._wf.keepalive_tick, gl.tft_tick,
             gl._boot_ok, gl._rcv.read_uart, gl.ntp_tick)
    gl.time.sleep_ms = _sl
    gl._wf.wifi_tick = gl.upload_tick = gl.log_tick = lambda: None
    gl._boot_ok = gl._rcv.read_uart = lambda: None
    gl.ota_tick = gl._rcv.gps_check = gl._wf.keepalive_tick = gl.tft_tick = lambda now: None
    gl.ntp_tick = lambda now: None
    gl._wdt = None
    try:
        gl._loop()
        return "returned"
    except KeyboardInterrupt:
        return "ran"
    except Exception as e:
        return repr(e)
    finally:
        (gl.time.sleep_ms, gl._wf.wifi_tick, gl.upload_tick, gl.ota_tick,
         gl.log_tick, gl._rcv.gps_check, gl._wf.keepalive_tick, gl.tft_tick,
         gl._boot_ok, gl._rcv.read_uart, gl.ntp_tick) = saved


def _rb_oom(*a):
    raise MemoryError("memory allocation failed")


_rb_marks = []
_rb_saved = (gl._ota_mark, gl._rcv.sv_seen, gl._temp, gl.DIAG, gl.STATUS)
gl._ota_mark = _rb_marks.append
_rb_res = {}
try:
    for _p in (None, 200):
        gl.DIAG = 0
        _rb_web()
        gl.web_tick()                    # (the listener, for accept)
        gl.ota["pend"] = _p
        _RbListen.oom = "accept"
        _rb_res["accept", _p] = _rb_loop()
        for _at in ("socket", "bind", "listen"):
            _rb_web()
            gl.ota["pend"] = _p
            _RbListen.oom = _at
            _rb_res[_at, _p] = (_rb_loop(), gl._web_sock is None,
                                all(s.closed for s in _RbListen.made))
        _rb_web()
        gl.WEB = False
        gl.ota["pend"] = _p
        gl.DIAG = 1
        gl._rcv.sv_seen = _rb_oom
        _rb_res["diag", _p] = _rb_loop()
        gl._rcv.sv_seen = _rb_saved[1]
        gl.DIAG = 0
        gl.STATUS = 1
        gl._tick_bug.clear()
        gl._temp = _rb_oom
        _rb_res["status", _p] = _rb_loop()
        gl._temp = _rb_saved[2]
        gl.STATUS = _rb_saved[4]
finally:
    gl.ota["pend"] = None
    _RbListen.oom = None
    gl._ota_mark, gl._rcv.sv_seen, gl._temp, gl.DIAG, gl.STATUS = _rb_saved
_rb_want = {}
for _p in (None, 200):
    _rb_want["accept", _p] = _rb_want["diag", _p] = _rb_want["status", _p] = "ran"
    for _at in ("socket", "bind", "listen"):
        _rb_want[_at, _p] = ("ran", True, True)
check("RB-OOM: a MemoryError in accept(), _web_open (its socket closed), _diag or "
      "_status stays in the loop, also with an OTA pending: no crash branch, no "
      "/ota.mark", _rb_res == _rb_want and not _rb_marks, repr((_rb_res, _rb_marks)))

# RB-OOM-RULES: _guarded's other rules, as they were: a pending image's real
# bug still rolls it back; the page sits out TICK_PAUSE; memory reboots count
_rb_web()
gl.ota["pend"] = 200
_rb_saved = (gl._temp, gl.STATUS)
gl.STATUS = 1
gl._temp = lambda: (_ for _ in ()).throw(TypeError("bug"))
_rb_bug = _rb_loop()
gl._temp, gl.STATUS = _rb_saved
gl.ota["pend"] = None
gl.WEB = True
_rb_web()
gl.web_tick()
_RbListen.oom = "accept"
_rb_acc = []
_rb_real = _RbListen.accept
def _rb_counted(self):
    _rb_acc.append(_clock[0])
    return _rb_real(self)
_RbListen.accept = _rb_counted
_rb_r1 = _rb_loop(int(gl.TICK_PAUSE // 20) + 50)
_RbListen.accept = _rb_real
_RbListen.oom = None
_rb_gap = _rb_acc[1] - _rb_acc[0] if len(_rb_acc) > 1 else None
check("RB-OOM-RULES: an OTA pending, a real bug in a status line still leaves the "
      "loop; a page out of memory waits TICK_PAUSE, no retry every pass",
      "TypeError" in _rb_bug and _rb_r1 == "ran" and len(_rb_acc) == 2
      and _rb_gap is not None and gl.TICK_PAUSE <= _rb_gap <= gl.TICK_PAUSE + 100,
      repr((_rb_bug, _rb_r1, _rb_acc)))

_rb_reboots = []
_rb_saved = (gl._mem_reboot, gl._mem_reboot_soon, gl._bug_once)
gl._mem_reboot = _rb_reboots.append
gl._mem_reboot_soon = lambda: False
_gm = gl._guard_mem
try:
    gl._tick_bug.clear()
    _gm_set("web", gl.GUARD_MEM_MAX - 2)
    gl._guarded("web", lambda: None)
    _rb_kept = _gm["web"][0]        # a page tick running through: no proof
    gl.ota["pend"] = 200
    _gm_set("web", gl.GUARD_PEND_MAX - 1)
    try:                            # (a persistent one with an image pending
        gl._guarded("web", _rb_oom)  # raises: RN2-1; no memory reboot, a
        _rb_pend = "swallowed"      # reset would abort the image)
    except MemoryError:
        _rb_pend = "raised"
    _rb_pend = (_rb_pend, list(_rb_reboots))
    gl.ota["pend"] = None
    gl._tick_bug.clear()
    _gm_set("web", gl.GUARD_MEM_MAX - 1)
    gl._guarded("web", _rb_oom)
    _rb_due = list(_rb_reboots)
    gl._tick_bug.clear()
    _gm_set("wifi", 3)
    gl._guarded("wifi", lambda: None)
    _rb_clear = _gm["wifi"][0]           # (a pass clears no count: RN2-1)
    # the telling allocates too: out of memory it stays quiet, in the loop
    gl._tick_bug.clear()
    gl._bug_once = _rb_oom
    _rb_tell = "ok"
    try:
        gl._guarded("diag", _rb_oom, 1)
    except MemoryError:
        _rb_tell = "raised"
finally:
    gl.ota["pend"] = None
    gl._mem_reboot, gl._mem_reboot_soon, gl._bug_once = _rb_saved
    _gm_zero()
    gl._tick_bug.clear()
check("RB-OOM-COUNT: a tick that runs through clears no count of a lasting "
      "MemoryError, no memory reboot with an image pending (it raises at "
      "GUARD_PEND_MAX), one at GUARD_MEM_MAX without; a MemoryError in the "
      "telling stays in",
      _rb_kept == gl.GUARD_MEM_MAX - 2 and _rb_pend == ("raised", [])
      and _rb_due == ["guarded memory web"] and _rb_clear == 3
      and _rb_tell == "ok",
      repr((_rb_kept, _rb_pend, _rb_due, _rb_clear, _rb_tell)))

# RB-KB-FEED: _kb_seek from the start of a long .trb, on no feed
_rb_p = os.path.join(gl.LOG_DIR, "feed.trb")
_rb_lines = _tb_drive(2000, 2)
_rb_body = gl.HEADERB.encode() + _kb_encode(_rb_lines, len(_rb_lines), None)
with open(_rb_p, "wb") as f:
    f.write(_rb_body)
_rb_s = list(gl._ks)
gl._wdt = WDT(timeout=120000)
gl._wdt.fed = 0
with builtins.open(_rb_p, "rb") as f:    # (this file's open decodes a .trb)
    _rb_k = gl._kb_seek(f, len(_rb_body), -1, _rb_s)
_rb_fed = gl._wdt.fed
gl._wdt = None
check("RB-KB-FEED: _kb_seek feeds the WDT every 64 records (a day's file from its "
      "start), and still finds the end",
      _rb_k is not None and _rb_fed >= 2000 // 64 - 1, repr((_rb_k, _rb_fed)))

# RB-UART: read_uart has a budget: a UART that never empties must not hold
# the loop, its feed() and the logging. In normal use nothing is lost


class _RbUart(object):
    """data as it would wait in the UART's buffer; flood: never empty."""
    def __init__(self, data=b"", flood=False):
        self.data, self.flood, self.reads = bytearray(data), flood, 0
    def any(self):
        return 1 if self.flood else len(self.data)
    def readinto(self, mv):
        self.reads += 1
        if self.flood:
            if self.reads > 20000:       # (the old endless loop: ends the test)
                self.flood = False
            mv[:6] = b"$junk\n"
            return 6
        k = min(len(mv), len(self.data))
        mv[:k] = self.data[:k]
        del self.data[:k]
        return k


_rb_saved = (gl._rcv.uart, gl._rcv.handle)
_rb_seen = []
gl._rcv.handle = lambda b, a, e: _rb_seen.append(bytes(b[a:e]))
try:
    gl._rcv.reset()
    gl._rcv._rx_n = gl._rcv._rx_s = 0
    gl._rcv.uart = _RbUart(flood=True)
    gl._rcv.read_uart()
    _rb_flood = gl._rcv.uart.reads
    # a full 8 KB buffer (the Heltec's): one pass takes all of it, in order
    gl._rcv._rx_n = gl._rcv._rx_s = 0
    del _rb_seen[:]
    _rb_ln = [b"$GNGGA,%05d,47.1,N,18.4,E,1,12,0.9,100,M,40,M,,*00" % i for i in range(160)]
    _rb_8k = b"\n".join(_rb_ln) + b"\n"
    gl._rcv.uart = _RbUart(_rb_8k)
    gl._rcv.read_uart()
    _rb_one = (len(_rb_8k) >= 8192, gl._rcv.uart.any(), _rb_seen == _rb_ln)
    # more than a pass takes: the rest waits there, no byte lost or doubled
    gl._rcv._rx_n = gl._rcv._rx_s = 0
    del _rb_seen[:]
    _rb_ln = [b"$GNGGA,%05d,47.1,N,18.4,E,1,12,0.9,100,M,40,M,,*00" % i for i in range(1500)]
    gl._rcv.uart = _RbUart(b"\n".join(_rb_ln) + b"\n")
    _rb_n = 0
    while gl._rcv.uart.any() and _rb_n < 100:
        gl._rcv.read_uart()
        _rb_n += 1
    _rb_many = (_rb_n > 1, _rb_seen == _rb_ln)
finally:
    gl._rcv.uart, gl._rcv.handle = _rb_saved
    gl._rcv._rx_n = gl._rcv._rx_s = 0
    gl._rcv.reset()
check("RB-UART: a UART never empty: read_uart returns after its budget",
      _rb_flood <= getattr(gl._rcv, "RX_READS", 0) and _rb_flood > 0, repr(_rb_flood))
check("RB-UART-NOLOSS: a full 8 KB buffer goes in one pass (a pass is ~25 ms at "
      "2.3 KB/s); more waits in the UART for the next pass, nothing lost or doubled",
      _rb_one == (True, 0, True) and _rb_many == (True, True),
      repr((_rb_one, _rb_many)))

# RB-POLL: no client: a poll that allocates nothing, no accept() raising
# EAGAIN (~96 B, ~40 times a second). tests/web_loopback.py and
# tests/mpy_unix_logger.py run the real one on the unix port


class _RbPoll(object):
    def __init__(self):
        self.reg, self.timeouts = [], []
    def register(self, s, ev):
        self.reg.append((s, ev))
    def ipoll(self, t=-1):
        self.timeouts.append(t)
        return iter([(s, 1) for s, _e in self.reg if s.waiting])


class _RbSelect(object):
    POLLIN = 1
    @staticmethod
    def poll():
        return _RbPoll()


_rb_saved = gl.select
gl.select = _RbSelect
try:
    _rb_web()
    gl.web_tick()
    _rb_l = _RbListen.made[-1]
    for _i in range(50):
        gl.web_tick()
    _rb_idle = _rb_l.accepts
    _rb_c = _RbConn(b"GET /nope HTTP/1.1\r\n\r\n")
    _rb_l.waiting.append(_rb_c)
    gl.web_tick()
    _rb_pl = getattr(gl, "_web_poll", None)
    _rb_tmo = set(_rb_pl.timeouts) if _rb_pl is not None else None
    gl._wf.wifi["state"] = "sleep"
    gl.web_tick()
    _rb_gone = getattr(gl, "_web_poll", 1)
finally:
    gl.select = _rb_saved
check("RB-POLL: no accept() with nobody waiting, a zero-timeout poll; a client is "
      "served; the poll goes with the socket",
      _rb_idle == 0 and _rb_c.sent[:12] == b"HTTP/1.0 404" and _rb_tmo == {0}
      and _rb_gone is None, repr((_rb_idle, bytes(_rb_c.sent[:12]), _rb_tmo, _rb_gone)))
# ... and where poll has no ipoll (CPython): accept() as before
_rb_web()
gl.web_tick()
_rb_l = _RbListen.made[-1]
_rb_c = _RbConn(b"GET /nope HTTP/1.1\r\n\r\n")
_rb_l.waiting.append(_rb_c)
gl.web_tick()
check("RB-POLL-NONE: no usable poll: accept() asks, as before",
      getattr(gl, "_web_poll", None) is None and _rb_c.sent[:12] == b"HTTP/1.0 404",
      repr(bytes(_rb_c.sent[:12])))
gl._web_close()
gl.socket, gl.WEB, gl.WEB_AWAY = _rb_socket, False, False
gl._wf.wifi_reset()

# RB-Q: no new list on each pass without a fix when the queue is empty
gl._rcv.reset()
gl.log_reset()
_rb_q = gl.st["q"]
gl.log_tick()
_rb_same = gl.st["q"] is _rb_q
gl.st["q"] = [("stale",)]
gl.log_tick()
check("RB-Q: without a fix an empty seconds queue keeps its list (a new one every "
      "pass was garbage), a stale second still goes",
      _rb_same and gl.st["q"] == [], repr(gl.st["q"]))

# RB-CELL: a comprehension over skip made it a cell, allocated at every
# upload_tick (32 B, ~40 times a second: tests/mpy_unix_logger.py measures)
import ast as _ast
_rb_cells = [n for n in _ast.walk(_ast.parse(inspect.getsource(gl.upload_tick)))
             if isinstance(n, _ast.ListComp)
             and any(isinstance(x, _ast.Name) and x.id == "skip" for x in _ast.walk(n))]
check("RB-CELL: upload_tick's skip is no cell", not _rb_cells, repr(len(_rb_cells)))

# RB-TFT: _text blits nothing outside the band, the panel stays as it was
_ft_saved = _ft._text


def _ft_all(fb, font, s, x, base, tone, bg=_ft.PAPER):
    """_text as it was: every glyph, into every band (blit clips)."""
    f, mv = font
    p = _ft._gs4_palette(tone, bg)
    y = base - f[5]
    h = f[4]
    for ch in s:
        i = _ft._index(f, ch)
        w = f[1][i]
        o = f[2][i * 2] | f[2][i * 2 + 1] << 8
        fb.blit((mv[o:o + (w + 1) // 2 * h], w, h, _FakeFramebuf.GS4_HMSB), x, y, _ft._COL[bg], p)
        x += w
    return x


_rb_states = [(_fv, "8,6 km", True, 22, "11:42", 3, 3, "1284", True, (42, "7 nap")),
              (None, "", False, 0, "--:--", None, 0, "", False, None),
              (_fv, "99,9 km", True, 9, "23:59", 0, 1, "kész", False, (100, "tele")),
              ((_fv[0], 0, 0, 2), "0,0 km", True, 12, "00:00", 1, 2, "99999", True, (75, "<1 óra"))]


def _rb_panel(text):
    _ft._text = text
    out = []
    try:
        for s in _rb_states:
            _ft._D.top = _ft._D.low = None
            _ft.set_state(*s)
            _ft.frame()
            out.append(dict(_TftSpi.panel))
    finally:
        _ft._text = _ft_saved
    return out


_TftSpi.fail = False
_ft.start(100, 21)
_rb_new = _rb_panel(_ft_saved)
_ft.start(100, 21)
_rb_old = _rb_panel(_ft_all)
_rb_diff = [i for i in range(len(_rb_old)) if _rb_old[i] != _rb_new[i]]


class _RbFb(object):
    """The band, counting the glyphs blitted wholly outside it."""
    def __init__(self, fb):
        self.fb, self.out, self.n = fb, 0, 0
    def blit(self, src, x, y, key=-1, pal=None):
        h = src[2] if isinstance(src, tuple) else 0
        if isinstance(src, tuple) and src[3] == _FakeFramebuf.GS4_HMSB:
            self.n += 1
            if y >= _ft.BAND_H or y + h <= 0:
                self.out += 1
        self.fb.blit(src, x, y, key, pal)
    def __getattr__(self, k):
        return getattr(self.fb, k)


# ... and at the band's very edges, one row in and just out: each font's every
# glyph, and one inked to its first and last row (the fonts' may be blank there)
_rb_edge = []
_rb_ink = ("X", b"\x04", b"\x00\x00", b"\xff" * 12, 6, 5)
for _fnt in _ft._FONTS + [(_rb_ink, memoryview(_rb_ink[3]))]:
    _f = _fnt[0]
    _hh = _f[4]
    for _y in (-_hh, 1 - _hh, _ft.BAND_H - 1, _ft.BAND_H):
        _ft._D.fb.fill(_PAPER_C)
        _ft_saved(_ft._D.fb, _fnt, _f[0], 0, _y + _f[5], _ft.INK)
        _a1 = bytes(_ft._D.buf)
        _ft._D.fb.fill(_PAPER_C)
        _ft_all(_ft._D.fb, _fnt, _f[0], 0, _y + _f[5], _ft.INK)
        if _a1 != bytes(_ft._D.buf):
            _rb_edge.append((_hh, _y))
_rb_fb0 = _ft._D.fb
_ft._D.fb = _RbFb(_rb_fb0)
_ft._D.top = _ft._D.low = None
_ft.set_state(*_rb_states[0])
_ft.frame()
_rb_blit = (_ft._D.fb.n, _ft._D.fb.out)
_rb_x = (_ft._text(_ft._D.fb, _ft._SATS, "12", 7, 500, _ft.INK), 7 + _ft.width(_ft._SATS, "12"))
_ft._D.fb = _rb_fb0
check("RB-TFT: no glyph blitted outside its band; x still follows; the panel "
      "pixel-identical to blitting every glyph into every band",
      not _rb_diff and not _rb_edge and _rb_blit[0] > 0 and _rb_blit[1] == 0
      and _rb_x[0] == _rb_x[1] and len(_rb_new[0]) == 160 * 80,
      repr((_rb_diff, _rb_edge, _rb_blit, _rb_x)))

# RB-HITS: an OTA download the guard aborted raises the same counter: the
# next failed POST said "upload aborted" though nothing of it was


def _rb_guard_hit():
    """As _raw_get's guard fires: the deadline over, its socket closed."""
    gl._guard_start(_RbConn(), 100)
    _clock[0] += 200
    gl._guard_cb(None)
    gl._guard_stop()


gl.DIAG = 60000
diag_clear()
gl.up["url"], gl.up["key"] = "https://x", "k"
_rb_hits0 = gl._guard["hits"]
_rb_guard_hit()
_post_raise[0] = OSError(-202)
gl._http_post(10)
_rb_l1 = [l for l in diag_lines() if l.startswith("upload")]
diag_clear()
# a POST the guard did abort still says so
_rb_saved = gl.HTTP_POST
def _rb_aborted(url, data, headers, timeout):
    gl._guard["hits"] += 1
    raise OSError(9)
gl.HTTP_POST = _rb_aborted
_post_raise[0] = None
gl._http_post(10)
gl.HTTP_POST = _rb_saved
_rb_l2 = [l for l in diag_lines() if l.startswith("upload aborted")]
check("RB-HITS: an aborted OTA download is no 'upload aborted' for the next failed "
      "POST; a POST the guard aborted is",
      gl._guard["hits"] > _rb_hits0 + 1 and _rb_l1 == ["upload err OSError(-202)"]
      and len(_rb_l2) == 1, repr((_rb_l1, _rb_l2)))
diag_clear()

# GD-GC: the early, frequent collection (a heap grown into the IDF heap
# starves TLS: see gps_logger.py). The unix port checks the real gc too
_rb_th = []
_rb_saved = sys.modules["gc"].threshold
sys.modules["gc"].threshold = lambda *a: _rb_th.append(a)
_heltec_logger()
sys.modules["gc"].threshold = _rb_saved
check("GD-GC: importing the logger sets gc.threshold(8192)", _rb_th == [(8192,)],
      repr(_rb_th))

# GD-HIST: /hist's day is a date, not a path (d=../gpx/<name> served any file)
with open(os.path.join(gl.LOG_DIR, "x.trk"), "w") as f:
    f.write("SECRET-TRACK\n")
with open(os.path.join(gl.LOG_DIR, "somelongername.trk"), "w") as f:
    f.write("SECRET-TRACK\n")
with open(os.path.join(gl.HIST_DIR, "20261001.trk"), "w") as f:
    f.write("TODAY-LINE\n")
_rb_hist = []
for _d in (b"../gpx/x", b"../gpx/somelongername", b"20261001"):
    _c = _RbConn()
    gl._web_end[0] = None
    gl._web_reply(_c, b"GET /hist?d=" + _d + b"&o=0 HTTP/1.1\r\nX-GPS: 1\r\n\r\n")
    _rb_hist.append((bytes(_c.sent[:12]), b"SECRET" in _c.sent, b"TODAY" in _c.sent))
check("GD-HIST: a /hist day that is no 8-digit date is a 404 (d=../gpx/<name>), a "
      "real day is served",
      _rb_hist == [(b"HTTP/1.0 404", False, False)] * 2 + [(b"HTTP/1.0 200", False, True)],
      repr(_rb_hist))

# GD-CA: only a missing CA_FILE means "no CA": any other error (a failing
# flash) must not turn into an unverified POST
_rb_saved = (gl.CA_FILE, os.stat)
gl.CA_FILE = os.path.join(_rb_dir, "no-such-ca.der")
_rb_none = gl._ca_size()
_rb_real_stat = os.stat
def _rb_stat(p, *a, **k):
    if p == gl.CA_FILE:
        raise OSError(5, "EIO")
    return _rb_real_stat(p, *a, **k)
os.stat = _rb_stat
gl._tls_ctx[0] = None
_rb_ca = []
try:
    for _fn in (gl._ca_size, gl._tls_context):
        try:
            _fn()
            _rb_ca.append("no error")
        except OSError as e:
            _rb_ca.append(e.args[0])
finally:
    os.stat = _rb_real_stat
    gl.CA_FILE = _rb_saved[0]
    gl._tls_ctx[0] = None
check("GD-CA: _ca_size: ENOENT is None, any other error raises, and the TLS context "
      "is not made without the CA (no unverified POST)",
      _rb_none is None and _rb_ca == [5, 5], repr((_rb_none, _rb_ca)))

# GD-IDLE: the radio does not sleep off home while a new firmware still has to
# read the manifest: a sleep is no retry, a rollback at OTA_HEALTH
_rb_saved = (gl._wf._radio_idle_ok, set(WLAN.ok))
_rb_idle = []
for _p in (200, None):
    gl.WEB = False
    gl._wf.wifi_reset()
    _w = gl.network.WLAN(gl.network.STA_IF)
    _w.active(True)
    WLAN.ok = {"phone"}
    _w.connect("phone", "x")
    gl._wf.wifi.update(wlan=_w, state="connected", home=False, ssid="phone", ip="1.2.3.4")
    gl._wf.wifi["idle_at"] = gl._stamp()
    gl.ota["pend"] = _p
    gl._wf._radio_idle_ok = lambda: True
    _clock[0] += gl.WIFI_IDLE
    gl._wf.wifi_tick()
    _rb_idle.append(gl._wf.wifi["state"])
gl.ota["pend"] = None
gl._wf._radio_idle_ok, WLAN.ok = _rb_saved
gl._wf.wifi_reset()
check("GD-IDLE: connected off home with all uploaded: the radio sleeps, but not "
      "while a firmware waits to confirm", _rb_idle == ["connected", "sleep"],
      repr(_rb_idle))

# GD-DIAG-RES: the log never takes the flash reserve kept for the tracks
_rb_saved = (gl.free, gl.DIAG)
gl.DIAG = 60000
diag_clear()
gl.free = lambda: gl.MIN_FREE - 1
gl._diag_write("under the reserve")
_rb_d1 = os.path.exists(gl.DIAG_FILE)
gl.free = lambda: gl.MIN_FREE
gl._diag_write("at the reserve")
_rb_d2 = diag_lines()
gl.free = lambda: None
gl._diag_write("no statvfs")
_rb_d3 = diag_lines()
gl.free, gl.DIAG = _rb_saved
diag_clear()
check("GD-DIAG-RES: under MIN_FREE free no diag line is written (the tracks keep the "
      "reserve), at it or with free unknown one is",
      _rb_d1 is False and _rb_d2 == ["at the reserve"]
      and _rb_d3 == ["at the reserve", "no statvfs"], repr((_rb_d1, _rb_d2, _rb_d3)))

# GD-HOLD: a held stay keeps at most HOLD_MAX lines: a long drive must not
# reach MAX_BATCH (which drops the oldest)


def _rb_batch(n):
    return ["47.500000,19.000000,100.0,2,0.0,20261031T%02d%02d%02dZ\n"
            % (i // 3600, i // 60 % 60, i % 60) for i in range(n)]


gl._rcv.reset()
gl.log_reset()
gl.free = lambda: 10 ** 9
gl.log["file"] = os.path.join(gl.LOG_DIR, "hold.trk")
gl.log["created"] = False
_rb_b = _rb_batch(gl.HOLD_MAX + 5)
gl.log["batch"][:] = _rb_b
gl.flush("20261031T000000Z")         # all newer than the hold
_rb_h1 = list(gl.log["batch"])
gl.log["batch"][:] = _rb_batch(gl.HOLD_MAX)
_rb_sz = gl._file_size(gl.log["file"])
gl.flush("20261031T000000Z")
_rb_h2 = (len(gl.log["batch"]), gl._file_size(gl.log["file"]) == _rb_sz)
check("GD-HOLD: flush(hold) lets the oldest lines over HOLD_MAX go to the file, up "
      "to HOLD_MAX it holds them all",
      _rb_h1 == _rb_b[5:] and _rb_h2 == (gl.HOLD_MAX, True), repr((len(_rb_h1), _rb_h2)))

# GD-TRIM: at the reserve an older history day goes before any track line:
# the drawing yields to the points
_rb_days = [os.path.join(gl.HIST_DIR, d + ".trk") for d in ("20261002", "20261003")]
for _f in _rb_days:
    with open(_f, "w") as f:
        f.write("x\n")
gl.free = lambda: 10 ** 9 if not os.path.exists(os.path.join(gl.HIST_DIR, "20261001.trk")) else gl.MIN_FREE - 1
gl._rcv.reset()
gl.log_reset()
gl.log["file"] = os.path.join(gl.LOG_DIR, "trim.trk")
gl.log["created"] = False
gl.log["fix"] = True
_rb_b = _rb_batch(3)
gl.log["batch"][:] = _rb_b
gl.flush()
_rb_tr = (gl.log["full"], gl.log["batch"], os.path.exists(gl.log["file"]),
          os.path.exists(os.path.join(gl.HIST_DIR, "20261001.trk")), os.path.exists(_rb_days[-1]))
check("GD-TRIM: flush at the flash reserve removes older history days and writes the "
      "lines; the newest day stays",
      _rb_tr == (False, [], True, False, True), repr(_rb_tr))
gl.free = lambda: 10 ** 9

# GD-POS-NL: a .trk offset not after a newline is inside a line (a damaged
# .pos): from 0, not half a line up
_rb_p = os.path.join(gl.LOG_DIR, "pos.trk")
_rb_body = b"#head\n" + b"".join(l.encode() for l in _rb_batch(3))
with open(_rb_p, "wb") as f:
    f.write(_rb_body)
_rb_nl = _rb_body.index(b"\n") + 1
gl.write_offset(_rb_p, _rb_nl)
_rb_pos1 = gl.read_pos(_rb_p)
gl.write_offset(_rb_p, _rb_nl + 5)
_rb_pos2 = gl.read_pos(_rb_p)
check("GD-POS-NL: a .trk .pos after a newline is kept, one inside a line reads as 0",
      _rb_pos1 == (_rb_nl, None) and _rb_pos2 == (0, None), repr((_rb_pos1, _rb_pos2)))

# GD-WDT-COUNT: main.py counts a WDT reset before it decides to start: a
# logger hanging at boot must end in the REPL, not in a reset loop for ever
_rb_main = {"Pin": Pin, "RTC": RTC, "machine": sys.modules["machine"], "time": time,
            "__name__": "boot_helpers"}
with open(os.path.join(ROOT, "main.py")) as f:
    exec(compile(f.read(), "main.py", "exec"), _rb_main)
_rb_main["gps_boot"] = None
_rb_ran = []
_rb_fake = types.ModuleType("gps_logger")
_rb_fake.run = lambda: _rb_ran.append(1)
_rb_real_gl = sys.modules.get("gps_logger")
sys.modules["gps_logger"] = _rb_fake
_rb_rc = _reset_cause[0], RTC.mem
try:
    _reset_cause[0] = 3                  # WDT_RESET
    RTC.mem = b"%d" % (_rb_main["BOOT_FAIL_MAX"] - 1)
    _rb_main["_boot_start"]()
    _rb_wdt = (list(_rb_ran), _rb_main["_boot_fail_get"]())
    del _rb_ran[:]
    _reset_cause[0] = 1
    RTC.mem = b"%d" % (_rb_main["BOOT_FAIL_MAX"] - 1)
    _rb_main["_boot_start"]()
    _rb_pwr = (list(_rb_ran), _rb_main["_boot_fail_get"]())
finally:
    _reset_cause[0], RTC.mem = _rb_rc
    if _rb_real_gl is not None:
        sys.modules["gps_logger"] = _rb_real_gl
check("GD-WDT-COUNT: _boot_start counts a WDT reset first: the last one allowed does "
      "not start the logger again; any other reset does",
      _rb_wdt == ([], 5) and _rb_pwr == ([1], 4), repr((_rb_wdt, _rb_pwr)))
shutil.rmtree(_rb_dir, ignore_errors=True)

# --- 2026-11-08 review: network, OTA and guard fixes (RN-n) -----------------
_rn_dir = tempfile.mkdtemp(prefix="rn-")
_rn_saved = (gl.esp32, gl.HTTP_GET, gl.OTA_URL, gl.OTA_KEY, gl.FW_BUILD,
             gl.FW_COMMIT, gl.OTA_PENDING, gl.OTA_BAD, gl.machine.reset,
             gl.DIAG, gl.OTA_TRIES, gl.OTA_PAGES, gl.OTA_MARK, gl.OTA_SHADOW,
             gl._mem_reboot, gl._mem_reboot_soon, _ota_dir)
_ota_dir = _rn_dir
gl.esp32, gl.HTTP_GET = _FakeEsp32, _ota_get
gl.OTA_URL, gl.OTA_KEY = "http://ota.lan/gps/manifest.json", b"secret"
gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
for _k in ("PENDING", "BAD", "TRIES", "MARK"):
    setattr(gl, "OTA_" + _k, os.path.join(_rn_dir, "ota." + _k.lower()))
gl.OTA_PAGES = (os.path.join(_rn_dir, "web.html.gz"),)
gl.OTA_SHADOW = (os.path.join(_rn_dir, "gps_logger.mpy"),)
gl.machine.reset = lambda: _ota_log.append(("reset",))
gl.DIAG = 60000
_rn_reb = []
gl._mem_reboot = lambda why: _rn_reb.append(why)
gl._mem_reboot_soon = lambda: False
try:
    gl._wf.wifi_reset()
    gl.log_reset()
    gl.up_reset()
    _gm_zero()
    # RN-1: a MemoryError in a guarded tick while an image is pending is no
    # crash (it went to run()'s crash branch: /ota.mark, the build bad for
    # good, for a low heap in its first minutes); a real bug still is
    gl.ota["pend"] = 200
    rn1 = []
    for exc in (MemoryError(), ValueError("bug")):
        gl._tick_bug.clear()
        try:
            gl._guarded("upload", lambda e=exc: (_ for _ in ()).throw(e))
            rn1.append(("swallowed", "upload" in gl._tick_bug))
        except Exception as e:
            rn1.append(type(e).__name__)
    rn1 += [_gm["upload"][0], list(_rn_reb)]
    gl.ota["pend"] = None
    check("RN-1: a MemoryError in any guarded tick while an OTA image is "
          "pending is gc + TICK_PAUSE, not a crash that blames the build; a "
          "bug still raises",
          rn1 == [("swallowed", True), "ValueError", 1, []], repr(rn1))
    # RN-3: GUARD_MEM_MAX MemoryErrors of one tick in a row reboot although
    # the other ticks run through meanwhile (every pass of the loop: the
    # one count was cleared by any of them, the reboot never came)
    gl._tick_bug.clear()
    _gm_zero()
    del _rn_reb[:]
    for _ in range(gl.GUARD_MEM_MAX):
        gl._tick_bug.clear()
        gl._guarded("upload", lambda: (_ for _ in ()).throw(MemoryError()))
        gl._guarded("wifi", lambda: None)
    rn3 = (list(_rn_reb), _gm["upload"][0], _gm["wifi"][0])
    check("RN-3: a tick's MemoryErrors are counted per tick: GUARD_MEM_MAX of "
          "the upload's in a row reboot while the WiFi tick runs through",
          rn3 == (["guarded memory upload"], 0, 0), repr(rn3))
    gl._tick_bug.clear()
    # RN-2: the image download cut short (a network error, a short body)
    # waits OTA_RETRY like a bad image; it was downloaded again (2 MB, the
    # loop blocked) every OTA_CHECK, with no "failed" note
    _ota_reset()
    _serve(_manifest(200))
    gl.log["clock"] = (1000000, gl._stamp())
    _rn_img = "http://ota.lan/gps/micropython.bin"
    _rn_n = [0]

    def _rn_get(url, sink, limit):
        if url == _rn_img:
            _rn_n[0] += 1
            raise OSError(110)
        return _ota_get(url, sink, limit)
    gl.HTTP_GET = _rn_get
    gl._wf.wifi.update(state="connected", home=True)
    gl.up.update(state="idle", left=0, files=0)
    gl.ota["boot_at"] = gl._stamp() - gl.OTA_FIRST // 1000
    gl.ota_tick(_clock[0])
    rn2 = [gl.ota["state"], gl.ota["failed"], _rn_n[0]]
    _clock[0] += gl.OTA_CHECK + 1
    gl.ota_tick(_clock[0])
    rn2 += [gl.ota["state"], _rn_n[0]]
    _clock[0] += gl.OTA_RETRY
    gl.ota_tick(_clock[0])
    rn2.append(_rn_n[0])
    gl.log["clock"] = None
    gl.HTTP_GET = _ota_get
    check("RN-2: an image download that fails notes the build as failed: "
          "the next check reads the manifest only, the download comes again "
          "after OTA_RETRY",
          rn2[0] == "err" and rn2[1] is not None and rn2[1][0] == 200
          and rn2[1][2] == "download err" and rn2[2:] == [1, "download err",
                                                           1, 2], repr(rn2))
    # RN-4: with no GEO_URL / API_KEY ("no .env") the points on the flash
    # never go up and "left" never falls: the update check was held back
    # for OTA_STUCK (24 h) and then came as "uploads stuck"
    _ota_reset()
    _rn_calls = []
    _rn_sc = gl._ota_check
    gl._ota_check = lambda: _rn_calls.append(1)
    try:
        gl.up.update(state="no .env", left=5, files=0)
        gl.ota["boot_at"] = gl._stamp() - gl.OTA_FIRST // 1000
        gl.ota_tick(_clock[0])
        rn4 = [len(_rn_calls), gl.ota.get("stuck")]
        gl.up.update(state="idle")       # with a GEO_URL the points hold it
        gl.ota["at"] = gl._stamp() - gl.OTA_CHECK // 1000
        gl.ota_tick(_clock[0])
        rn4.append(len(_rn_calls))
    finally:
        gl._ota_check = _rn_sc
    check("RN-4: points waiting with no GEO_URL / API_KEY do not hold the "
          "update check back (they would for good); with one they do",
          rn4 == [1, False, 1], repr(rn4))
    # RN-9: an /ota.pending that is there but cannot be read or parsed is
    # reported as (None, "?", []) by _ota_pending; what ota_boot does with
    # it is RN2-7 (dropped, the running image confirmed once)
    _ota_reset()
    gl.FW_BUILD = 200
    with open(gl.OTA_PENDING, "wb") as f:
        f.write(b"\xff\xfe garbage\n")
    rn9 = [gl._ota_pending()]
    os.remove(gl.OTA_PENDING)
    rn9.append(gl._ota_pending())
    gl.FW_BUILD = 100
    check("RN-9: a damaged /ota.pending reads as an unknown build, a missing "
          "one as none", rn9 == [(None, "?", []), None], repr(rn9))
    # RN-5: a head over HTTP_LINES pieces is an error, not the rest of the
    # head read as the body (a GET's Content-Length missed: the manifest no
    # JSON, the image's sha256 wrong at every check, no clue); a POST keeps
    # its status (the head is read for Retry-After and Content-Type only)
    _rn_hdrs = b"".join(b"X-Pad-%d: y\r\n" % i for i in range(gl.HTTP_LINES + 6))
    _rn_saved2 = (gl.socket, gl._rcv.read_uart)
    _rn_out = bytearray()
    gl.socket, gl._rcv.read_uart = _gsock, lambda: None
    try:
        _gs[0] = _GetSock(b"HTTP/1.0 200 OK\r\n" + _rn_hdrs
                          + b"Content-Length: 4\r\n\r\nBODY")
        try:
            rn5 = gl._raw_get("http://h/x", _rn_out.extend, 100000)
        except OSError as e:
            rn5 = ("OSError", str(e))
    finally:
        gl.socket, gl._rcv.read_uart = _rn_saved2

    class _RnSock(RvSock):
        def settimeout(self, t):
            self.tos = getattr(self, "tos", []) + [t]
    rv_sock[0] = _RnSock(b"HTTP/1.0 201 Created\r\n" + _rn_hdrs + b"\r\n",
                         polls=0)
    gl.socket, gl.select = fake_sockmod, fake_sel
    sys.modules["tls"] = RvTls
    tls_ctx_reset()
    try:
        rn5b = gl._raw_post("https://d.example/x", b"{}", {}, 15)
        # RN-8: after POLLIN the status line waits what is left of
        # HTTP_WAIT on the raw socket (a TLS 1.3 server's session tickets
        # are the first POLLIN; the answer then had the 15 s connect
        # timeout only), not the connect timeout
        rv_sock[0] = _RnSock(b"HTTP/1.0 204 No Content\r\n\r\n", polls=3)
        rn8a = gl._raw_post("https://d.example/x", b"{}", {}, 15)
        rn8 = rv_sock[0].tos
    finally:
        gl.socket, gl.select = real_mods[0], real_mods[1]
        sys.modules["tls"] = real_mods[2]
        tls_ctx_reset()
    check("RN-5: an answer head over HTTP_LINES pieces raises in a GET (no "
          "body from the head), a POST keeps its status",
          rn5 == ("OSError", "head over %d lines" % gl.HTTP_LINES)
          and not _rn_out and rn5b == (201, None, None), repr((rn5, rn5b)))
    check("RN-8: the status line's timeout is what is left of HTTP_WAIT "
          "after the poll, set on the raw socket",
          rn8a == (204, None, b"") and len(rn8) == 2 and rn8[0] == 15
          and gl.HTTP_WAIT // 1000 - 1 <= rn8[1] <= gl.HTTP_WAIT // 1000,
          repr((rn8a, rn8)))
    # RN-6: with /ca.der and no fix since the boot (indoors, at home) every
    # verified POST failed the certificate's dates until the first fix: the
    # NTP answer sets the clock meanwhile, a fix sets it again when it
    # differs (the fix wins), and an answer a week old a week on (an Anchor
    # does not go stale: its Stamp does not wrap)
    _rn_st = dict((k, gl.st.get(k)) for k in ("valid", "date", "time", "lat",
                                              "pos_at"))
    _rn_ntp = list(gl._ntp)
    try:
        gl.st.update(valid=False)
        RTC.dt, RTC.sets[:] = (2000, 1, 1, 5, 0, 0, 0, 0), []
        gl._rtc_set[0] = False
        wd = _dt.date(2026, 10, 31).weekday()
        secs = ((_dt.date(2026, 10, 31) - _dt.date(2020, 1, 1)).days * 86400
                + 12 * 3600)
        diag_clear()
        gl._ntp[0] = (secs, gl._stamp() - 5)
        gl._rtc_sync(_clock[0])
        gl._rtc_sync(_clock[0])          # set already: nothing
        rn6 = [RTC.sets[:], [l for l in diag_lines() if l.startswith("clock")]]
        gl.st.update(valid=True, date="2026-10-31", time="12:00:25", lat=47.1,
                     pos_at=_clock[0])
        gl._rtc_sync(_clock[0])          # a fix 20 s off: the fix wins
        rn6.append(RTC.sets[1:])
        gl.st.update(valid=False)
        RTC.sets[:] = []
        gl._rtc_set[0] = False
        gl._ntp[0] = (secs, gl._stamp() - 7 * 86400)
        gl._rtc_sync(_clock[0])
        rn6.append(RTC.sets[:])
    finally:
        gl.st.update(_rn_st)
        gl._ntp[:] = _rn_ntp
        gl._rtc_set[0] = False
        RTC.sets[:] = []
        diag_clear()
    check("RN-6: no fix since boot: the clock is set from NTP's answer once "
          "(clock set ... ntp), a fix later sets it again, an answer a week old "
          "a week on",
          rn6 == [[(2026, 10, 31, wd, 12, 0, 5, 0)],
                  ["clock set 2026-10-31T12:00:05Z ntp"],
                  [(2026, 10, 31, wd, 12, 0, 25, 0)],
                  [(2026, 11, 7, _dt.date(2026, 11, 7).weekday(), 12, 0, 0, 0)]],
          repr(rn6))
    # RN-7: Accept-Encoding read like Host (a bare-LF head too), a gzip
    # token with q=0 is no gzip (the bare-LF client got the page inflated,
    # ~5 KB of heap at a bad moment)
    rn7 = [gl._web_gzip(r) for r in (
        b"GET / HTTP/1.1\nHost: x\nAccept-Encoding: gzip\n\n",
        b"GET / HTTP/1.1\r\nAccept-Encoding: deflate, gzip;q=0.5\r\n\r\n",
        b"GET / HTTP/1.1\r\nAccept-Encoding: gzip;q=0\r\n\r\n",
        b"GET / HTTP/1.1\r\nAccept-Encoding: gzip; q=0.000, deflate\r\n\r\n",
        b"GET / HTTP/1.1\r\nAccept-Encoding: identity\r\nX-Gzip: gzip\r\n\r\n",
        b"GET /?gzip HTTP/1.1\r\n\r\n")]
    check("RN-7: gzip in Accept-Encoding in a bare-LF head too, q=0 refuses it",
          rn7 == [True, True, False, False, False, False], repr(rn7))
    # RN-10: the cleanups: wifi_reset's down_* keys, a non-UTF-8 flag value
    # is no flag, _wifi_off takes the wake, the page's ages
    gl._wf.wifi_reset()

    class _RnWlan(object):
        def disconnect(self):
            pass

        def active(self, on=None):
            return False
    rn10 = [gl._wf.wifi["down_home"], gl._wf.wifi["down_ssid"], gl._wf.wifi["down_at"] is not None,
            gl._truthy(b"\xff1"), gl._truthy("1 # on")]
    gl._wf._wifi_off(_RnWlan(), "sleep", 12345)
    rn10 += [gl._wf.wifi["state"], gl._wf.wifi["wake_at"]]
    gl._wf.wifi_reset()
    _rn_rx = gl.st["rx"]
    gl.st["rx"] = _clock[0] - 3000
    rn10.append(dict(gl._web_rows())["rx_age_s"])
    gl.st["rx"] = _rn_rx
    check("RN-10: wifi_reset's down_*, _truthy on bytes, _wifi_off's wake_at, "
          "the page's ages",
          rn10 == [True, None, True, None, True, "sleep", 12345, 3], repr(rn10))
finally:
    (gl.esp32, gl.HTTP_GET, gl.OTA_URL, gl.OTA_KEY, gl.FW_BUILD,
     gl.FW_COMMIT, gl.OTA_PENDING, gl.OTA_BAD, gl.machine.reset,
     gl.DIAG, gl.OTA_TRIES, gl.OTA_PAGES, gl.OTA_MARK, gl.OTA_SHADOW,
     gl._mem_reboot, gl._mem_reboot_soon, _ota_dir) = _rn_saved
    _gm_zero()
    gl._tick_bug.clear()
    gl.ota["pend"] = None
    gl._wf.wifi_reset()
    gl.log_reset()
    gl.up_reset()
    diag_clear()
    shutil.rmtree(_rn_dir, ignore_errors=True)

# --- review 2026-11-08b: net/OTA (RN2-n) ------------------------------------
_n2_dir = tempfile.mkdtemp(prefix="rn2-")
_n2_saved = (gl.esp32, gl.HTTP_GET, gl.OTA_URL, gl.OTA_KEY, gl.FW_BUILD,
             gl.FW_COMMIT, gl.OTA_PENDING, gl.OTA_BAD, gl.machine.reset,
             gl.DIAG, gl.OTA_TRIES, gl.OTA_PAGES, gl.OTA_MARK, gl.OTA_SHADOW,
             gl._mem_reboot, gl._mem_reboot_soon, _ota_dir, gl._diag_write,
             gl.NTP_SERVER, gl._ntp_ask, gl.up["url"], gl._wf._wifi_begin_round,
             gl._wf._try_roam_home, gl.socket, gl._rcv.read_uart, gl.feed,
             gl._rtc_sync, gl._tls_wrap, gl._ota_promote, gl._rm,
             gl._wf.wifi["wlan"])
_n2_log = dict((k, gl.log.get(k)) for k in ("clock",))
_n2_ntp = list(gl._ntp)
_n2_st = dict((k, gl.st.get(k)) for k in ("valid", "date", "time", "lat",
                                          "pos_at"))
_ota_dir = _n2_dir
gl.esp32, gl.HTTP_GET = _FakeEsp32, _ota_get
gl.OTA_URL, gl.OTA_KEY = "http://ota.lan/gps/manifest.json", b"secret"
gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
for _k in ("PENDING", "BAD", "TRIES", "MARK"):
    setattr(gl, "OTA_" + _k, os.path.join(_n2_dir, "ota." + _k.lower()))
_n2_page = os.path.join(_n2_dir, "web.html.gz")
gl.OTA_PAGES = (_n2_page,)
gl.OTA_SHADOW = (os.path.join(_n2_dir, "gps_logger.mpy"),)
gl.machine.reset = lambda: _ota_log.append(("reset",))
gl.DIAG = 60000
_n2_reb = []
gl._mem_reboot = lambda why: _n2_reb.append(why)
gl._mem_reboot_soon = lambda: False


def _n2_oom(*a):
    raise MemoryError("memory allocation failed")


def _n2_pending(build=100):
    """A pending image as _ota_check leaves it, health due."""
    _ota_reset()
    with open(_n2_page + ".new", "wb") as f:
        f.write(_page)
    with open(gl.OTA_PENDING, "w") as f:
        f.write("%d abc%04d\n%s" % (build, build, _n2_page))
    with open(gl.OTA_TRIES, "w") as f:
        f.write("%d 1\n" % build)
    with open(gl.OTA_MARK, "w") as f:
        f.write("stop")
    with open(gl.OTA_SHADOW[0] + ".ota-old", "w") as f:
        f.write("old module")
    gl._wf.wifi["state"] = "connected"
    gl.ota.update(pend=build, pend_at=_clock[0] - gl.OTA_VALID_AFTER - 1,
                  wifi_seen=True, probed=True, paths=[_n2_page],
                  state="pending")


def _n2_flash():
    """What is left on flash of a pending image, as a sorted list."""
    return sorted(os.path.basename(f) for f in (
        gl.OTA_PENDING, gl.OTA_TRIES, gl.OTA_MARK, _n2_page + ".new",
        gl.OTA_SHADOW[0] + ".ota-old", _n2_page) if os.path.exists(f))


try:
    # RN2-1: a tick's MemoryErrors count within GUARD_MEM_QUIET of each
    # other: a pass that runs through between them (an upload in its
    # backoff, an idle WiFi or OTA tick) clears nothing, so a lasting one
    # reaches the memory reboot; ones further apart than the window are
    # sporadic and never add up (a page, status or diag tick once a day)
    gl._wf.wifi_reset()
    gl.ota["pend"] = None
    gl._tick_bug.clear()
    _gm_zero()
    del _n2_reb[:]
    for _ in range(gl.GUARD_MEM_MAX):
        _clock[0] += gl.TICK_PAUSE
        gl._guarded("upload", _n2_oom)
        _clock[0] += gl.TICK_PAUSE
        gl._guarded("upload", lambda: None)
    n2_1 = [list(_n2_reb), gl._guard_mem["upload"][0]]
    del _n2_reb[:]
    _gm_zero()
    for name in ("status", "web", "wifi"):
        for _ in range(3 * gl.GUARD_MEM_MAX):
            _clock[0] += gl.GUARD_MEM_QUIET + 1000
            gl._guarded(name, _n2_oom)
            gl._guarded(name, lambda: None)
    n2_1 += [list(_n2_reb), gl._guard_mem["status"][0]]
    check("RN2-1: a tick's guarded MemoryErrors count within GUARD_MEM_QUIET "
          "of each other, a pass between them clears nothing: GUARD_MEM_MAX "
          "reboot; further apart they never add up",
          n2_1 == [["guarded memory upload"], 0, [], 1], repr(n2_1))

    # RN2-2: an image pending: a MemoryError is gc + TICK_PAUSE and counted;
    # GUARD_PEND_MAX of one tick raise (the build crashes, is rolled back
    # and marked bad: a persistent one is its defect); no memory reboot;
    # sporadic ones (further apart than the window) never raise
    gl.ota["pend"] = 200
    gl._tick_bug.clear()
    _gm_zero()
    del _n2_reb[:]
    n2_2 = []
    for i in range(gl.GUARD_PEND_MAX):
        _clock[0] += gl.TICK_PAUSE
        try:
            gl._guarded("upload", _n2_oom)
            n2_2.append("swallowed")
        except MemoryError:
            n2_2.append("raised")
    n2_2.append(list(_n2_reb))
    _gm_zero()
    gl._tick_bug.clear()
    r_ = 0
    for i in range(3 * gl.GUARD_PEND_MAX):
        _clock[0] += gl.GUARD_MEM_QUIET + 1000
        try:
            gl._guarded("upload", _n2_oom)
        except MemoryError:
            r_ += 1
    n2_2.append(r_)
    gl.ota["pend"] = None
    check("RN2-2: with an image pending a MemoryError is swallowed and "
          "counted, GUARD_PEND_MAX of one tick raise (no memory reboot); "
          "sporadic ones never do",
          n2_2 == ["swallowed"] * (gl.GUARD_PEND_MAX - 1) + ["raised", [], 0],
          repr(n2_2))
    gl._tick_bug.clear()
    _gm_zero()

    # RN2-3: the pending state ends after the confirmation steps. A
    # MemoryError in _ota_promote (swallowed by the guard) left the RAM
    # state "done" over the note, the staged page, OTA_TRIES and .ota-old
    # on flash, and ota_tick never came back to finish; now the next tick
    # runs the steps again. One in the closing diag line changes nothing
    _real_promote = gl._ota_promote
    n2_boom = [1]

    def _n2_promote(paths):
        if n2_boom[0]:
            n2_boom[0] = 0
            raise MemoryError("m")
        _real_promote(paths)
    gl._ota_promote = _n2_promote
    _n2_pending()
    gl._tick_bug.clear()
    gl._guarded("ota", gl.ota_tick, _clock[0])
    n2_3 = [gl.ota["pend"], gl.ota["state"], _n2_flash()]
    _clock[0] += gl.TICK_PAUSE
    gl._guarded("ota", gl.ota_tick, _clock[0])
    with open(_n2_page, "rb") as f:
        n2_3 += [gl.ota["pend"], gl.ota["state"], _n2_flash(), f.read() == _page]
    gl._ota_promote = _real_promote
    _n2_pending()
    _real_dw = gl._diag_write
    gl._diag_write = lambda line: (_ for _ in ()).throw(MemoryError("m"))
    gl._tick_bug.clear()
    try:
        gl._guarded("ota", gl.ota_tick, _clock[0])
    finally:
        gl._diag_write = _real_dw
    n2_3 += [gl.ota["pend"], gl.ota["state"], _n2_flash()]
    # run again (a retry): the page is up already, no "not put up" line
    diag_clear()
    gl._ota_promote([_n2_page])
    n2_3.append([l for l in diag_lines() if "not put up" in l])
    check("RN2-3: _ota_health ends the pending state after the steps: a "
          "MemoryError in one leaves it (and the flash) as it was, the next "
          "tick finishes; in the closing diag line nothing is left over; "
          "_ota_promote can run twice",
          n2_3 == [100, "pending",
                   ["gps_logger.mpy.ota-old", "ota.mark", "ota.pending",
                    "ota.tries", "web.html.gz.new"],
                   None, "ok", ["web.html.gz"], True,
                   None, "ok", ["web.html.gz"], []], repr(n2_3))

    # RN2-4: the clock a fix gave this boot sets the board clock when the
    # fix is gone and no POST has set it yet (it was NTP's, or nothing: a
    # board that had a fix outdoors, indoors at home, failed every verified
    # POST's dates); it wins over NTP's answer, a stale one sets nothing
    gl.st.update(valid=False)
    wd = _dt.date(2026, 10, 31).weekday()
    secs = ((_dt.date(2026, 10, 31) - _dt.date(2020, 1, 1)).days * 86400
            + 12 * 3600)
    RTC.dt, RTC.sets[:] = (2000, 1, 1, 5, 0, 0, 0, 0), []
    gl._rtc_set[0] = False
    diag_clear()
    gl._ntp[0] = (secs + 3600, gl._stamp() - 1)
    gl.log["clock"] = (secs, gl._stamp() - 30)
    gl._rtc_sync(_clock[0])
    n2_4 = [RTC.sets[:], [l for l in diag_lines() if l.startswith("clock")]]
    RTC.sets[:] = []
    gl._rtc_set[0] = False
    gl.log["clock"] = (secs, gl._stamp() - 7 * 86400)
    gl._ntp[0] = None
    gl._rtc_sync(_clock[0])
    n2_4.append(RTC.sets[:])
    check("RN2-4: no fix now, none set the board clock yet: the last fix's "
          "clock run on by the uptime sets it (over NTP's answer), one a week "
          "old a week on",
          n2_4 == [[(2026, 10, 31, wd, 12, 0, 30, 0)],
                   ["clock set 2026-10-31T12:00:30Z gps"],
                   [(2026, 11, 7, _dt.date(2026, 11, 7).weekday(), 12, 0, 0, 0)]],
          repr(n2_4))
    gl._rtc_set[0] = False
    RTC.sets[:] = []
    diag_clear()

    # RN2-5: a fix told the time, the board clock is not set yet and https
    # is in use (GEO_URL or OTA_URL): NTP is asked on (it was never again
    # after a fix); an http board, or one with the clock set, is not asked
    asked = []
    gl._ntp_ask = lambda: asked.append(1)
    gl.NTP_SERVER = "ntp.test"
    gl._wf.wifi["state"] = "connected"
    gl.log["clock"] = (secs, gl._stamp())
    n2_5 = []
    for url, ota_url, rtc_set, clk in (
            ("https://d.example", "http://ota.lan/m.json", False, True),
            ("http://d.example", "http://ota.lan/m.json", False, True),
            ("http://d.example", "https://ota.lan/m.json", False, True),
            ("https://d.example", "https://ota.lan/m.json", True, True),
            ("http://d.example", "http://ota.lan/m.json", False, False)):
        gl.up["url"], gl.OTA_URL = url, ota_url
        gl._rtc_set[0] = rtc_set
        gl.log["clock"] = (secs, gl._stamp()) if clk else None
        gl._ntp[:] = [None, None, gl.NTP_RETRY]
        del asked[:]
        RTC.sets[:] = []
        gl.ntp_tick(_clock[0])
        n2_5.append((len(asked), len(RTC.sets)))
    check("RN2-5: after a fix NTP is not asked (its answer is never used): "
          "the fix's clock sets the board clock while it is not set and "
          "https is used (GEO_URL or OTA_URL); not for http, not once set; "
          "before a fix NTP is asked as before",
          n2_5 == [(0, 1), (0, 0), (0, 1), (0, 0), (1, 0)], repr(n2_5))
    RTC.sets[:] = []
    gl.OTA_URL = "http://ota.lan/gps/manifest.json"
    gl._rtc_set[0] = False

    # RN2-6: an https GET (the OTA's) sets the board clock first, as a POST
    # does; an http one does not
    class _N2Sock(_GetSock):
        ev = []
        def connect(self, a):
            _N2Sock.ev.append("connect")
    gl.socket, gl._rcv.read_uart = _gsock, lambda: None
    gl._rtc_sync = lambda now: _N2Sock.ev.append("rtc")
    gl._tls_wrap = lambda s, h: s
    n2_6 = []
    try:
        for u in ("https://h/x", "http://h/x"):
            del _N2Sock.ev[:]
            _gs[0] = _N2Sock(b"HTTP/1.0 404 Not Found\r\n\r\n")
            gl._raw_get(u, bytearray().extend, 100)
            n2_6.append(list(_N2Sock.ev))
        # RN2-8 (the answers): no status line, one token, a long head
        n2_8 = []
        for resp in (b"", b"HTTP/1.0\r\n\r\n"):
            _gs[0] = _GetSock(resp)
            try:
                gl._raw_get("http://h/x", bytearray().extend, 100)
                n2_8.append("ok")
            except OSError:
                n2_8.append("OSError")
        hdrs = b"".join(b"X-Pad-%d: y\r\n" % i for i in range(gl.HTTP_LINES + 6))
        _gs[0] = _GetSock(b"HTTP/1.0 404 Not Found\r\n" + hdrs + b"\r\n")
        n2_8.append(gl._raw_get("http://h/x", bytearray().extend, 100))
        # the DNS lookup is fed around
        fed = []
        gl.feed = lambda: fed.append("feed")
        _gsock.getaddrinfo = lambda h, p, a=0, b=0: (
            fed.append("dns") or [(2, 1, 6, "", (h, p))])
        _gs[0] = _GetSock(b"HTTP/1.0 404 Not Found\r\n\r\n")
        gl._http_open("GET", "http://h/x")
        n2_6.append(fed)
    finally:
        gl.feed = _n2_saved[25]
        gl._rtc_sync = _n2_saved[26]
        gl._tls_wrap = _n2_saved[27]
        gl.socket, gl._rcv.read_uart = _n2_saved[23], _n2_saved[24]
    check("RN2-6: an https GET sets the board clock before it connects, an "
          "http one not; getaddrinfo is fed around",
          n2_6 == [["rtc", "connect"], ["connect"], ["feed", "dns", "feed"]],
          repr(n2_6))
    # RN2-8: _raw_get: a closed connection or a short status line is an
    # OSError (it was an IndexError, outside what _ota_check noted), a non-200
    # answer with a head over HTTP_LINES pieces still gives its status
    gl.HTTP_GET = _ota_get
    _ota_reset()
    _serve(_manifest(200))
    n2_dl = []
    gl.log["clock"] = (1000000, gl._stamp())
    for exc in (IndexError("x"), MemoryError("m"), OSError(104)):
        _ota_reset()
        _serve(_manifest(200))

        def _n2_get(url, sink, limit, exc=exc):
            if url.endswith("micropython.bin"):
                raise exc
            return _ota_get(url, sink, limit)
        gl.HTTP_GET = _n2_get
        try:
            gl._ota_check()
        except Exception:
            pass
        f_ = gl.ota.get("failed")
        n2_dl.append(f_ and f_[0::2])
    gl.HTTP_GET = _ota_get
    check("RN2-8: _raw_get gives an OSError for no or a short status line "
          "and the status of a non-200 answer with a long head; a download "
          "that raises anything is noted as failed (OTA_RETRY)",
          n2_8 == ["OSError", "OSError", 404]
          and n2_dl == [(200, "download err")] * 3, repr((n2_8, n2_dl)))

    # RN2-7: an unreadable /ota.pending: its build is not known (this
    # image or the old one after a rollback). Held as the running build's it
    # kept the radio on, blocked the memory reboots and, away from WiFi,
    # reset after OTA_HEALTH and counted a try (or a bad mark) against a
    # build that may be the good old one, for ever if the note would not go.
    # Dropped, with the staged page, and the running image confirmed once
    n2_7 = []
    for fwb in (200, 100):
        _ota_reset()
        gl.FW_BUILD = fwb
        with open(gl.OTA_PENDING, "wb") as f:
            f.write(b"\xff\xfe garbage\n")
        with open(gl.OTA_MARK, "w") as f:
            f.write("crash")
        with open(_n2_page + ".new", "wb") as f:
            f.write(_page)
        diag_clear()
        gl.ota_boot()
        n2_7.append((gl.ota["pend"], _n2_flash(), ("valid",) in _ota_log,
                     os.path.exists(gl.OTA_TRIES), os.path.exists(gl.OTA_BAD),
                     gl._wf._ota_wants_radio(),
                     [l for l in diag_lines() if "unreadable" in l]))
    # the note cannot be removed: still no pending state, no reset
    _ota_reset()
    with open(gl.OTA_PENDING, "wb") as f:
        f.write(b"\xff\xfe garbage\n")
    gl._rm = lambda path: None
    try:
        gl.ota_boot()
        gl.ota_tick(_clock[0] + gl.OTA_HEALTH * 2)
    finally:
        gl._rm = _n2_saved[29]
    n2_7.append((gl.ota["pend"], ("reset",) in _ota_log, gl._wf._ota_wants_radio()))
    gl.FW_BUILD = 100
    check("RN2-7: an unreadable /ota.pending is dropped with the staged page "
          "and the running image confirmed once: no pending state, no radio "
          "held, no try or bad mark, no reset even if it cannot be removed",
          n2_7 == [(None, [], True, False, False, False,
                    ["ota note unreadable, dropped (running abc0100)"])] * 2
          + [(None, False, False)], repr(n2_7))
    _ota_reset()
    gl.ota["pend"] = None

    # RN2-9: gps_boot and the zero tick. unshadow: a remove of the stale
    # .ota-old that fails must not fall into the rename that puts it over
    # the module deployed since; crash(): only a note naming the running
    # build is blamed (the old firmware failing after a rollback is not the
    # new build's fault, nor is an unreadable note); a tick of 0 is a time
    import gps_boot as gb
    gb_saved = (gb.OTA_PENDING, gb.OTA_MARK, gb.OTA_SHADOW,
                sys.modules.get("gps_frozen"), os.remove)
    n2_9 = []
    try:
        gb.OTA_PENDING, gb.OTA_MARK = gl.OTA_PENDING, gl.OTA_MARK
        gb.OTA_SHADOW = (os.path.join(_n2_dir, "m.mpy"),)
        fz = sys.modules["gps_frozen"] = types.ModuleType("gps_frozen")
        fz.BUILD = 100
        _ota_reset()
        with open(gb.OTA_PENDING, "w") as f:
            f.write("200 abc0200\n")
        for fresh in (True, False):
            for q in (gb.OTA_SHADOW[0], gb.OTA_SHADOW[0] + ".ota-old"):
                try:
                    os.remove(q)
                except OSError:
                    pass
            with open(gb.OTA_SHADOW[0] + ".ota-old", "w") as f:
                f.write("stale")
            if fresh:
                with open(gb.OTA_SHADOW[0], "w") as f:
                    f.write("fresh")
            real_rm = os.remove

            def _n2_rm(path, real_rm=real_rm):
                if path.endswith(".ota-old"):
                    raise OSError(5, "EIO")
                real_rm(path)
            os.remove = _n2_rm
            try:
                gb.unshadow()
            finally:
                os.remove = real_rm
            with open(gb.OTA_SHADOW[0]) as f:
                n2_9.append(f.read())
        # crash(): note of the running build, of another, unreadable
        for note in (b"100 abc0100\n", b"200 abc0200\n", b"\xff garbage"):
            _ota_reset()
            with open(gb.OTA_PENDING, "wb") as f:
                f.write(note)
            gb.crash()
            n2_9.append(gl._ota_mark_get())
    finally:
        (gb.OTA_PENDING, gb.OTA_MARK, gb.OTA_SHADOW, fzm, os.remove) = gb_saved
        if fzm is None:
            del sys.modules["gps_frozen"]
        else:
            sys.modules["gps_frozen"] = fzm
    check("RN2-9: unshadow keeps the module deployed since when the remove "
          "of .ota-old fails (and puts it back when there is none); crash() "
          "blames the build only when the note names the running one",
          n2_9 == ["fresh", "stale", "crash", None, None], repr(n2_9))

    class _N2W(object):
        def status(self, *a):
            return gl.network.STAT_CONNECTING
        def disconnect(self):
            pass
        def active(self, *a):
            return True
    gl._wf.wifi_reset()
    gl._wf.wifi.update(wlan=_N2W(), state="lost", try_at=0, home=False)
    gl._wf._wifi_begin_round = lambda w: gl._wf.wifi.update(state="round")
    _clock[0] = max(_clock[0], gl.LOST_GRACE + 5000)
    gl._wf.wifi_tick()
    n2_0 = [gl._wf.wifi["state"]]
    # connected away from home, roam_at 0, due: the roam is tried
    called = []
    gl._wf._try_roam_home = lambda w, arrival=False: called.append(1)
    gl._wf.wifi_reset()
    gl._wf.wifi.update(wlan=_N2W(), state="connected", home=False, roam_at=0,
                   nets=[{"ssid": "h", "pw": "", "home": True,
                          "hidden": False, "bssid": None, "ip": None}],
                   idle_at=gl._stamp(), last_check=gl._stamp())
    _N2W.status = lambda self, *a: gl.network.STAT_GOT_IP
    gl._wf.wifi_tick()
    n2_0.append(len(called))
    check("RN2-9b: a tick of 0 is a time: a lost link past LOST_GRACE gives "
          "up, a roam due from roam_at 0 is tried (both read 0 as unset)",
          n2_0 == ["round", 1], repr(n2_0))
finally:
    (gl.esp32, gl.HTTP_GET, gl.OTA_URL, gl.OTA_KEY, gl.FW_BUILD,
     gl.FW_COMMIT, gl.OTA_PENDING, gl.OTA_BAD, gl.machine.reset,
     gl.DIAG, gl.OTA_TRIES, gl.OTA_PAGES, gl.OTA_MARK, gl.OTA_SHADOW,
     gl._mem_reboot, gl._mem_reboot_soon, _ota_dir, gl._diag_write,
     gl.NTP_SERVER, gl._ntp_ask, gl.up["url"], gl._wf._wifi_begin_round,
     gl._wf._try_roam_home, gl.socket, gl._rcv.read_uart, gl.feed,
     gl._rtc_sync, gl._tls_wrap, gl._ota_promote, gl._rm,
     gl._wf.wifi["wlan"]) = _n2_saved
    gl.log.update(_n2_log)
    gl._ntp[:] = _n2_ntp
    gl.st.update(_n2_st)
    gl._rtc_set[0] = False
    RTC.sets[:] = []
    _gm_zero()
    gl._tick_bug.clear()
    gl.ota["pend"] = None
    gl._wf.wifi_reset()
    gl.log_reset()
    gl.up_reset()
    diag_clear()
    shutil.rmtree(_n2_dir, ignore_errors=True)

# --- RV14: the review of 2026-11-14 --------------------------------------------

_r3_dir = tempfile.mkdtemp(prefix="gpxlog-rv3-")
_r3_saved = (gl.LOG_DIR, gl.DIAG)
_r3_sec = [8 * 3600]
_R3_M = 1 / 111195.0                     # degrees per metre (lat)


def _r3_reset():
    gl._rcv.reset()
    gl.log_reset()
    gl._wf.wifi_reset()
    gl.up_reset()
    gl._wf.wifi.update(state="offline", home=False)
    gl.st["settled"] = True
    for n in os.listdir(_r3_dir):
        os.remove(os.path.join(_r3_dir, n))


def _r3_fix(east, north, speed=3.0, hdop=1.0):
    _clock[0] += 1000
    _r3_sec[0] += 1
    s = _r3_sec[0]
    gl.st.update(valid=True, date="2026-10-18",
                 time="%02d:%02d:%02d" % (s // 3600 % 24, s // 60 % 60, s % 60),
                 lat=47.5 + north * _R3_M,
                 lon=19.0 + east * _R3_M / 0.6755, alt=100.0,
                 pos_at=_clock[0], hdop=hdop, hdop_at=_clock[0], status="A",
                 quality=1, fixtype=3, speed=speed)
    gl.log_tick()


try:
    gl.LOG_DIR = _r3_dir
    gl.DIAG = 0
    _r3_reset()
    _r3_rnd = random.Random(3)
    # arrive: a drive, 20 s at the door, 40 s of HDOP 9, then indoors one
    # usable fix every 40 s for an hour, 60-100 m off and wandering
    for i in range(120):
        _r3_fix(-1200 + i * 10, 0, speed=36)
    for i in range(20):
        _r3_fix(_r3_rnd.uniform(-5, 5), _r3_rnd.uniform(-5, 5))
    for k in range(91):
        for i in range(39):
            _r3_fix(0, 0, hdop=9)
        _r3_fix(80 + _r3_rnd.uniform(-25, 25), _r3_rnd.uniform(-25, 25))
    r3_1 = (len(gl.log["batch"]), gl.log["still"]["hold_tc"],
            gl.log["still"]["active"])
    check("RV14-1: sparse windows that time out release the drift hold: after "
          "an hour of fixes 40 s apart indoors (no stay proven) the lines do "
          "not wait in RAM only",
          r3_1[0] <= 10 and r3_1[1] is None and not r3_1[2], repr(r3_1))

    # RV14-2: upload errors on another network do not delay this one
    class _R3W(object):
        def ifconfig(self):
            return ("192.168.1.5", "", "", "")
        def status(self, *a):
            return -60
    _r3_reset()
    r3_2 = []
    for st0, es, ssid in (("err net", "hot", "home"), ("err net", "home", "home"),
                          ("err 401", "hot", "home"), ("err 503", None, "home")):
        gl.up_reset()
        now = time.ticks_ms()
        gl.up.update(state=st0, err_ssid=es, backoff=gl.BACKOFF_MAX,
                     next_at=time.ticks_add(now, gl.BACKOFF_MAX))
        gl._wf.wifi.update(ssid=ssid)
        gl._wf._wifi_got_ip(_R3W())
        r3_2.append((gl.up["backoff"] == gl.BACKOFF_START,
                     time.ticks_diff(gl.up["next_at"], now) <= 0))
    check("RV14-2: WiFi up on another network than the upload errors came "
          "from: the backoff starts over and the batch is due now; the same "
          "network, a 401 or no error keep the backoff",
          r3_2 == [(True, True), (False, False), (False, False),
                   (False, False)], repr(r3_2))

    # RV14-3: a scan reads the UART first and counts as a keep-alive pulse
    _r3_ev = []
    class _R3S(object):
        def scan(self):
            _r3_ev.append("scan")
            return []
        def active(self, *a):
            return True
    _r3_ru = gl._rcv.read_uart
    try:
        gl._rcv.read_uart = lambda *a: _r3_ev.append("uart")
        gl._wf.wifi_reset()
        gl._wf.wifi.update(state="not found", wlan=_R3S())
        _clock[0] += gl.PB_KEEPALIVE + 1000
        gl._wf.wifi["pb_at"] = time.ticks_add(time.ticks_ms(), -gl.PB_KEEPALIVE - 1)
        gl._wf._scan_known(gl._wf.wifi["wlan"])
        r3_3b = list(_r3_ev)
        n_scan = _r3_ev.count("scan")
        gl._wf.keepalive_tick(time.ticks_ms())
        r3_3 = (_r3_ev[:2], n_scan, _r3_ev.count("scan"),
                gl._wf.wifi["pb_scans"])
    finally:
        gl._rcv.read_uart = _r3_ru
        gl._wf.wifi_reset()
    check("RV14-3: a round's scan reads the UART before it and counts as the "
          "keep-alive load: no second scan right after it in the same pass",
          r3_3 == (["uart", "scan"], 1, 1, 0), repr(r3_3))
    # RV14-3b: and again after it: the scan takes ~2 s, the connect or the
    # clear after it up to 500 ms more, and the 8 KB buffer holds ~3.5 s.
    # (Safe with _drain_q giving each queued Fix its own seq)
    check("RV14-3b: a round's scan reads the UART after it too",
          r3_3b == ["uart", "scan", "uart"], repr(r3_3b))

    # RV14-4: TLS 1.3 tickets are the first POLLIN: the wait goes on,
    # reading the UART, until the answer's first byte
    class _R3Eagain(RvSock):
        def read(self, n=-1):
            if getattr(self, "eagain", 0):
                self.eagain -= 1
                raise OSError(11)
            return RvSock.read(self, n)
    _r3_ru = gl._rcv.read_uart
    _r3_n = [0]
    r3_4 = []
    gl.socket, gl.select = fake_sockmod, fake_sel
    sys.modules["tls"] = RvTls
    tls_ctx_reset()
    try:
        gl._rcv.read_uart = lambda *a: _r3_n.__setitem__(0, _r3_n[0] + 1)
        for kind in ("none", "eagain"):
            sk = _R3Eagain(b"HTTP/1.0 201 Created\r\n\r\n", polls=0)
            if kind == "none":
                sk.early = [None] * 20
            else:
                sk.eagain = 20
            rv_sock[0] = sk
            _r3_n[0] = 0
            r = gl._raw_post("https://d.example/x", b"{}", {}, 15)
            r3_4.append((r[0], _r3_n[0] >= 20, sk.blocking is False))
        # tickets past HTTP_WAIT: a timeout, not a block
        sk = _R3Eagain(b"HTTP/1.0 201 Created\r\n\r\n", polls=0)
        sk.early = [None] * (gl.HTTP_WAIT // 200 + 5)
        rv_sock[0] = sk
        try:
            gl._raw_post("https://d.example/x", b"{}", {}, 15)
            r3_4.append("no timeout")
        except OSError as e:
            r3_4.append(e.args[0])
    finally:
        gl._rcv.read_uart = _r3_ru
        gl.socket, gl.select = real_mods[0], real_mods[1]
        sys.modules["tls"] = real_mods[2]
        tls_ctx_reset()
    check("RV14-4: a POLLIN that is only TLS 1.3 session tickets (a read "
          "gives None or EAGAIN) does not end the wait: the UART is read "
          "until the answer comes, HTTP_WAIT still ends it",
          r3_4 == [(201, True, True), (201, True, True), 110], repr(r3_4))

    # RV14-5: the NTP backoff after an answer and on a new connection
    _r3_na, _r3_ns, _r3_ntp = gl._ntp_ask, gl.NTP_SERVER, gl._ntp[:]
    try:
        gl.NTP_SERVER = "ntp.test"
        gl._ntp_ask = lambda: None
        gl.log_reset()
        gl._wf.wifi_reset()
        gl._wf.wifi["state"] = "connected"
        gl._ntp[:] = [(1000, gl._stamp()), None, gl.NTP_AGAIN]
        gl.ntp_tick(_clock[0])
        r3_5 = [gl._ntp[2]]
        gl.ntp_tick(_clock[0])           # not yet due
        gl._ntp[1] = None
        gl.ntp_tick(_clock[0])
        r3_5.append(gl._ntp[2])
        gl._ntp[:] = [None, gl._stamp(), gl.NTP_RETRY_MAX]
        gl._wf.wifi.update(ssid="home")
        gl._wf._wifi_got_ip(_R3W())
        r3_5.append((gl._ntp[1], gl._ntp[2]))
    finally:
        gl._ntp_ask, gl.NTP_SERVER = _r3_na, _r3_ns
        gl._ntp[:] = _r3_ntp
        gl._wf.wifi_reset()
    check("RV14-5: the first NTP failure after an answer retries in "
          "NTP_RETRY (it was an hour), and doubles from there; a new "
          "connection with no answer yet starts the backoff over (its first retry in "
          "NTP_RETRY, as a failure doubles the wait first)",
          r3_5 == [gl.NTP_RETRY, 2 * gl.NTP_RETRY, (None, gl.NTP_RETRY // 2)],
          repr(r3_5))

    # RV14-6: asleep after the home link, the home AP's bar is SEEN_MIN_RSSI
    class _R3H(object):
        def __init__(self, rssi):
            self.r = rssi
        def scan(self):
            return [(b"h", b"\x01\x02\x03\x04\x05\x06", 6, self.r, 3, False)]
        def active(self, *a):
            return True
    r3_6 = []
    for sh, rssi in ((True, -78), (False, -78), (True, -90), (False, -70)):
        gl._wf.wifi_reset()
        gl._wf.wifi.update(wlan=_R3H(rssi), state="sleep", sleep_home=sh,
                       nets=[{"ssid": "h", "pw": "", "home": True,
                              "hidden": False, "bssid": None, "ip": None}])
        r3_6.append(gl._wf.home_in_range())
    gl._wf.wifi_reset()
    check("RV14-6: asleep after the home link (sleep_home) a home AP at "
          "-78 dBm is in range, as it is connected; otherwise the scan's bar "
          "stays ROAM_MIN_RSSI",
          r3_6 == [True, False, False, True], repr(r3_6))
    # RV14-6b: the same bar for a hidden home (one of its learned BSSIDs):
    # _blank_home_ok and the scan's own-BSSID pick kept ROAM_MIN_RSSI, so
    # asleep after it a learned AP at -78 dBm was out of range, and a
    # stranger's blank AP at -70 dBm took its place
    _r3_ours, _r3_strange = b"\x01\x02\x03\x04\x05\x06", b"\x09" * 6

    class _R3HH(_R3H):
        def __init__(self, rssi, other):
            self.r, self.o = rssi, other
        def scan(self):
            aps = [(b"", _r3_ours, 6, self.r, 3, True)]
            if self.o is not None:
                aps.append((b"", _r3_strange, 6, self.o, 3, True))
            return aps
    r3_6b = []
    for sh, rssi, other in ((True, -78, None), (True, -78, -70),
                            (False, -78, None), (True, -90, -70),
                            (False, -70, None)):
        gl._wf.wifi_reset()
        gl._wf.wifi.update(wlan=_R3HH(rssi, other), state="sleep", sleep_home=sh,
                       home_aps=[_r3_ours],
                       nets=[{"ssid": "h", "pw": "", "home": True,
                              "hidden": True, "bssid": None, "ip": None}])
        r3_6b.append(gl._wf.home_in_range())
    gl._wf.wifi_reset()
    check("RV14-6b: asleep after a hidden home, its learned BSSID at -78 dBm "
          "is in range (a stranger's stronger blank AP beside it too); "
          "otherwise the bar stays ROAM_MIN_RSSI",
          r3_6b == [True, True, False, False, True], repr(r3_6b))

    # RV14-7: a wake whose round raises is kept, the radio off again
    class _R3R(object):
        def __init__(self):
            self.on = True
        def status(self, *a):
            return gl.network.STAT_IDLE
        def disconnect(self):
            pass
        def active(self, *a):
            if a:
                self.on = a[0]
            return self.on
        def isconnected(self):
            return False
    _r3_br = gl._wf._wifi_begin_round
    try:
        def _r3_boom(w):
            w.active(True)
            raise MemoryError("round")
        gl._wf._wifi_begin_round = _r3_boom
        gl._wf.wifi_reset()
        rw = _R3R()
        gl._wf.wifi.update(wlan=rw, state="sleep", wake=True,
                       nets=[{"ssid": "h", "pw": "", "home": True,
                              "hidden": False, "bssid": None, "ip": None}])
        try:
            gl._wf.wifi_tick()
            r3_7 = "no raise"
        except MemoryError:
            r3_7 = (gl._wf.wifi["wake"], gl._wf.wifi["state"], rw.on)
    finally:
        gl._wf._wifi_begin_round = _r3_br
        gl._wf.wifi_reset()
    check("RV14-7: a wake's round that raises (MemoryError) keeps the wake "
          "for the next tick and turns the radio off again",
          r3_7 == (True, "sleep", False), repr(r3_7))

    # RV14-8: CPU_MHZ under 80 is raised to 80 while the radio is used
    _r3_cpu = (gl.CPU_MHZ, gl.CPU_MHZ_UPLOAD, gl.PB_KEEPALIVE, gl._wf._wifi_make)
    r3_8 = []
    try:
        gl._wf._wifi_make = lambda: None
        for env in ({"CPU_MHZ": "40", "CPU_MHZ_UP": "20", "SSID": "h",
                     "WPA2": "pw"},
                    {"CPU_MHZ": "40", "CPU_MHZ_UP": "20", "KEEPALIVE": "0"},
                    {"CPU_MHZ": "40", "KEEPALIVE": "30"}):
            gl.CPU_MHZ, gl.CPU_MHZ_UPLOAD = 80, 160
            gl._wf.wifi_reset()
            gl._wf.wifi_start(env)
            r3_8.append((gl.CPU_MHZ, gl.CPU_MHZ_UPLOAD))
    finally:
        (gl.CPU_MHZ, gl.CPU_MHZ_UPLOAD, gl.PB_KEEPALIVE,
         gl._wf._wifi_make) = _r3_cpu
        gl._set_freq(gl.CPU_MHZ)
        gl._wf.wifi_reset()
        gl.up_reset()
    check("RV14-8: CPU_MHZ / CPU_MHZ_UP under 80 become 80 with a network "
          "or the keep-alive's scans; a board with the radio never on keeps "
          "them",
          r3_8 == [(80, 80), (40, 20), (80, 160)], repr(r3_8))

    # RV14-9: the board pins the bootloader rollback; gps_boot's copies of
    # the OTA note paths are gps_logger's
    with builtins.open(os.path.join(ROOT, "boards", "GPS_LOGGER_S3",
                                    "sdkconfig.board")) as f:
        r3_sdk = f.read()
    r3_paths = []
    for mod in ("gps_logger.py", "gps_boot.py"):
        with builtins.open(os.path.join(ROOT, mod)) as f:
            src_ = f.read()
        r3_paths.append(tuple(
            (re.search(r'^%s = "([^"]+)"' % k, src_, re.M) or [None, None])[1]
            for k in ("OTA_PENDING", "OTA_MARK")))
    check("RV14-9: sdkconfig.board sets CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE; "
          "gps_boot.py's OTA_PENDING and OTA_MARK are gps_logger.py's",
          re.search(r"^CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE=y$", r3_sdk, re.M)
          is not None and r3_paths[0] == r3_paths[1]
          and None not in r3_paths[0], repr(r3_paths))

    # RV14-10: a 2xx that is no JSON is no Dawarich answer
    _r3_hp = gl.HTTP_POST
    r3_10 = []
    try:
        gl.up_reset()
        gl.up.update(url="https://d.example", key="k")
        diag_clear()
        _r3_dg, gl.DIAG = gl.DIAG, 60000
        for ans in ((204, None, None), (200, None, b"text/plain"),
                    (200, None, b"text/html; charset=utf-8"),
                    (201, None, b"application/json; charset=utf-8"),
                    (201, None, None), (200, None, b""),
                    (503, None, None)):
            gl.HTTP_POST = lambda *a, _r=ans: _r
            r3_10.append(gl._http_post(2)[0])
        r3_10d = [l for l in diag_lines() if l.startswith("upload err")]
        gl.DIAG = _r3_dg
    finally:
        gl.HTTP_POST = _r3_hp
        gl.up_reset()
        diag_clear()
    check("RV14-10: a 204, a plain-text or HTML 2xx is no Dawarich answer "
          "(a failed POST, the batch kept); only a JSON 2xx is a success",
          r3_10[:4] == [None, None, None, 201], repr(r3_10))
    # UPL-JSON: a 2xx whose head was not read whole (no Content-Type known)
    # or a whole head without a Content-Type is a failed POST with a diag
    # line, not a commit (a portal's bare 200 deleted the track); a 503
    # with no head read stays a 503
    check("UPL-JSON: a 2xx with no head read or no Content-Type is a failed "
          "POST and a diag line; other codes keep theirs",
          r3_10[4:] == [None, None, 503]
          and r3_10d[-2:] == ["upload err head not read 201",
                              "upload err not json 200 (captive portal?)"],
          repr((r3_10, r3_10d)))

    # RV14-11: a hold that ran out goes, whichever list is due
    gl.up_reset()
    now = time.ticks_ms()
    gl.up["hold"].update({"/a.trb": time.ticks_add(now, -1000),
                          "/gone.trb": time.ticks_add(now, -5),
                          "/b.trb": time.ticks_add(now, 60000)})
    r3_11 = (gl._due(["/a.trb", "/b.trb", "/c.trb"], gl.up["hold"], now),
             sorted(gl.up["hold"]))
    gl.up_reset()
    check("RV14-11: holds that ran out are dropped (a deleted track's too), "
          "a running one still holds its file",
          r3_11 == (["/a.trb", "/c.trb"], ["/b.trb"]), repr(r3_11))

    # RV14-12: "GET " without a path gets no reply (not the whole page)
    r3_12 = []
    for rq in (b"GET ", b"GET \r\n", b"GET \r\n\r\n"):
        c_ = RvConn(b"")
        gl._web_reply(c_, rq)
        r3_12.append(len(c_.sent))
    c_ = RvConn(b"")
    gl._web_reply(c_, b"GET /status.json\r\n")   # HTTP/0.9 still answered
    r3_12.append(c_.sent.startswith(b"HTTP/1.") and b" 200 " in c_.sent[:20])
    check("RV14-12: a request of only 'GET ' is cut off: no reply; "
          "'GET /path' alone is still answered",
          r3_12 == [0, 0, 0, True], repr(r3_12))

    # RV14-13: a route day ahead of the fix's clock (a false date) is
    # corrected; a second's step back at midnight and NTP's clock are not
    _r3_rt = dict((k, v) for k, v in vars(hl._Rt).items()
                  if not k.startswith("__"))
    _r3_hc = (hl.log["clock"], hl._ntp[0])
    r3_13 = []
    try:
        if hl._Rt.pts is None:
            hl._rt_start()
        today = 2400 * 86400 + 12 * 3600          # noon UTC
        tday = hl._rtm._rt_day(today)
        mid = today
        while hl._rtm._rt_day(mid + 3600) == tday:
            mid += 3600                  # the UTC hour local midnight is in
        mid += 3600
        for clk_s, rday, src in ((today, tday + 1, "gps"),
                                 # a second before local midnight, the
                                 # route already on the new day
                                 (mid - 1, tday + 1, "gps"),
                                 (today, tday + 3, "ntp")):
            hl._rtm._rt_reset(rday)
            hl._Rt.waiting = False
            hl._Rt.drawn = None
            if src == "gps":
                hl.log["clock"], hl._ntp[0] = (clk_s, hl._stamp()), None
            else:
                hl.log["clock"], hl._ntp[0] = None, (clk_s, hl._stamp())
            _clock[0] += hl._rtm.ROUTE_DRAW
            hl._rt_tick(_clock[0])
            r3_13.append(hl._Rt.day == hl._rtm._rt_day(clk_s))
    finally:
        for k, v in _r3_rt.items():
            setattr(hl._Rt, k, v)
        hl.log["clock"], hl._ntp[0] = _r3_hc
    check("RV14-13: the fix's clock a day behind the route's day resets the "
          "route to today (a false future date froze it until a reboot); a "
          "second's step back at midnight or NTP's clock alone do not",
          r3_13 == [True, False, False], repr(r3_13))

    # RV-RELOAD: a false date a day ahead empties the route (a new day); the
    # clock back on today brings today's route back from the file the reset
    # did not write over (it was empty until the next save)
    _rr_rt = dict((k, v) for k, v in vars(hl._Rt).items() if not k.startswith("__"))
    _rr_saved = (hl.log["clock"], hl._ntp[0], hl._rtm.ROUTE_FILE, hl.free)
    _rr_dir = tempfile.mkdtemp()
    rr = []
    try:
        hl._rtm.ROUTE_FILE = os.path.join(_rr_dir, "route.bin")
        hl.free = lambda: 10 ** 7
        if hl._Rt.pts is None:
            hl._rt_start()
        today = 2400 * 86400 + 12 * 3600
        tday = hl._rtm._rt_day(today)
        hl._rtm._rt_reset(tday)
        for i_, (la_, lo_) in enumerate(((47500000, 19000000), (47501000, 19001000),
                                         (47502000, 19002000))):
            hl._Rt.pts[2 * i_] = (la_ << 1) | (1 if i_ == 0 else 0)
            hl._Rt.pts[2 * i_ + 1] = lo_
        hl._Rt.n, hl._Rt.cm = 3, 123400
        hl._rtm._rt_save(_clock[0])
        hl._Rt.waiting = False
        hl._ntp[0] = None
        for clk_ in (today + 86400, today):
            hl.log["clock"] = (clk_, hl._stamp())
            hl._Rt.drawn = None
            _clock[0] += hl._rtm.ROUTE_DRAW
            hl._rt_tick(_clock[0])
            rr.append((hl._Rt.day - tday, hl._Rt.n, hl._Rt.cm))
    finally:
        for k, v in _rr_rt.items():
            setattr(hl._Rt, k, v)
        hl.log["clock"], hl._ntp[0], hl._rtm.ROUTE_FILE, hl.free = _rr_saved
        shutil.rmtree(_rr_dir, ignore_errors=True)
    check("RV-RELOAD: a false date a day ahead empties the route; back on today it comes "
          "back from the saved file (3 points, 1,2 km)",
          rr == [(1, 0, 0), (0, 3, 123400)], repr(rr))

    # RV14-14: trk2gpx says when a file gives no point, and names a track
    # by cutting the suffix only
    _r3_t = os.path.join(_r3_dir, "my.trip.trk")
    with builtins.open(_r3_t, "wb") as f:
        f.write(HEADER.encode().replace(b"\n", b"\r\n")
                + trk_line(47.5, 19.0, "2026-10-18T08:00:00Z").encode()
                .replace(b"\n", b"\r\n"))
    _r3_ok = os.path.join(_r3_dir, "2026.track1.trk")
    with builtins.open(_r3_ok, "wb") as f:
        f.write(HEADER.encode()
                + trk_line(47.5, 19.0, "2026-10-18T08:00:00Z").encode())
    r3_14 = []
    for p_ in (_r3_t, _r3_ok):
        r_ = subprocess.run([sys.executable,
                             os.path.join(ROOT, "tools", "trk2gpx.py"), p_],
                            capture_output=True, text=True)
        r3_14.append((r_.returncode, "no valid points" in r_.stderr,
                      "CRLF" in r_.stderr,
                      re.search(r"<name>([^<]*)</name>", r_.stdout).group(1),
                      r_.stdout.count("<trkpt")))
    check("RV14-14: trk2gpx warns on stderr when a non-empty file gives no "
          "point (CRLF line ends named) and exits 1; the track's name loses only the "
          "suffix",
          r3_14 == [(1, True, True, "my.trip", 0),
                    (0, False, False, "2026.track1", 1)], repr(r3_14))

    # T2G-EDGES: a parked .bad (.trk.bad.err, .trb.bad.err: text) is taken;
    # a longitude that rounds to 180.000000 is written -180.000000 (GPX 1.1:
    # under 180); the name has no control character, no surrogate (a file
    # name that is not UTF-8) and no directory (a Windows path); a line over
    # LINE_MAX is skipped as the logger skips it; an empty file exits 1;
    # after a damaged .trb record the next keyframe starts a segment
    _t2 = []
    for nm_, body_ in (("a.trb.bad.err", HEADER + trk_line(47.5, 179.9999997, "2026-10-18T08:00:00Z")),
                       ("b\x01c.trk", HEADER + trk_line(47.5, 19.0, "2026-10-18T08:00:01Z")
                        + "47.5,19.0," + "0" * 600 + ",1.5,20261018T080002Z\n")):
        p_ = os.path.join(_r3_dir, nm_)
        with builtins.open(p_, "w") as f:
            f.write(body_)
        r_ = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "trk2gpx.py"), p_],
                            capture_output=True, text=True)
        _t2.append((r_.returncode, r_.stdout.count("<trkpt"),
                    re.findall(r'lon="([^"]+)"', r_.stdout),
                    (re.search(r"<name>([^<]*)</name>", r_.stdout) or [None, None])[1]))
    _t2_nu = os.path.join(os.fsencode(_r3_dir), b"x\xff.trk")
    with builtins.open(_t2_nu, "wb") as f:
        f.write((HEADER + trk_line(47.5, 19.0, "2026-10-18T08:00:03Z")).encode())
    r_ = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "trk2gpx.py"),
                         _t2_nu], capture_output=True)
    _t2.append((r_.returncode, b"<name>x?</name>" in r_.stdout))
    _t2_e = os.path.join(_r3_dir, "empty.trk")
    builtins.open(_t2_e, "w").close()
    _t2.append(subprocess.run([sys.executable, os.path.join(ROOT, "tools", "trk2gpx.py"),
                               _t2_e], capture_output=True, text=True).returncode)
    # a .trb: keyframe, deltas, a damaged record, the next keyframe
    _t2_lines = [trk_line(47.5 + k * 1e-5, 19.0, "2026-10-18T08:%02d:%02dZ" % (k // 60, k % 60))
                 for k in range(3 * gl.KEY_EVERY)]
    gl._kb_start()
    _t2_b = bytearray()
    while True:                          # (KB_CHUNK at a time, as flush)
        _t2_b += gl._kb_part(_t2_lines, len(_t2_lines), [])
        if gl._kq[0] >= len(_t2_lines):
            break
    _t2_hit = next(i_ for i_ in range(5, len(_t2_b)) if _t2_b[i_] >= 0x80 and _t2_b[i_ - 1] < 0x80)
    _t2_b[_t2_hit] = 0x41                      # a flag byte below 0x80: damaged
    _t2_out = list(trk2gpx.trb_lines(bytes(_t2_b), "surrogateescape"))
    _t2_seg = "-\n" in _t2_out[1:]
    # T2G-NUM: a number field the upload sends as "%.1f" prints it ("118.63"
    # as 118.6, "123" as 123.0) went into the GPX as written: they disagreed
    _tn = [trk2gpx._num(x_) for x_ in ("118.63", "100.0", "123", "0100.5", "-0.04", "1e3", "",
                                        "0.85", "0.15", "3.15", "12.35")]
    check("T2G-NUM: ele / hdop / acc / speed as the upload has them (rounded in single "
          "precision, as the board rounds them)",
          _tn == ["118.6", "100.0", "123.0", "100.5", "-0.0", "1000.0", "",
                  "0.9", "0.2", "3.2", "12.4"], repr(_tn))
    check("T2G-EDGES: .trb.bad.err taken, lon 180 written -180, a control character and a "
          "non-UTF-8 byte out of the name, an over-long line skipped, an empty file exits 1, a "
          "segment after a damaged record",
          _t2[0][:3] == (0, 1, ["-180.000000"]) and _t2[1] == (0, 1, ["19.000000"], "b?c")
          and _t2[2] == (0, True) and _t2[3] == 1 and _t2_seg,
          repr((_t2, _t2_seg, _t2_out[:3])))

    # FW-MANIFEST-FIELDS: firmware.py refuses a commit or a board the
    # board's _ota_manifest_ok refuses (a 22-character hash with
    # core.abbrev: signed, published, "bad manifest" on every board for
    # good, and the publish removed the previous build's files)
    _fm = []
    for c_, b_ in (("abcdef0123456789abcdef", "GPS_LOGGER_S3"), ("ABC1234", "GPS_LOGGER_S3"),
                   ("abc1234", ""), ("abc1234", "A|B"), ("abc1234", "GPS_LOGGER_C6"),
                   ("abc1234-dirty", "GPS_LOGGER_S3")):
        try:
            _fw.manifest(_r3_dir, "/nonexistent", 1, c_, b_)
            _fm.append("written")
        except ValueError:
            _fm.append("refused")
        except OSError:
            _fm.append("os")
    check("FW-MANIFEST-FIELDS: a commit over 20 hex, uppercase, an empty board or one with "
          "a | is refused before anything is signed; a good pair gets past it (no .bin here)",
          _fm == ["refused"] * 5 + ["os"], repr(_fm))

    # F32-FIELDS: MicroPython's float() reads ".", "+." and ".e1" as 0.0 (a
    # ghost point at the equator went up); a single-precision float rounds
    # 90.000003 onto 90.0 (past the limit, uploaded)
    _ff = []
    for txt_ in (b".", b"+.", b".e1", b"-", b"47.5", b"e1", b"+e1", b"-.e5", b"5e1"):
        gl._rbuf[0:len(txt_)] = txt_
        _ff.append(gl._fnum(0, len(txt_)))
    _fp = []
    for txt_, lim_ in ((b"90.000003", 90), (b"90.000000", 90), (b"90", 90),
                       (b"-180.000007", 180), (b"180.0", 180), (b"900000001e-7", 90),
                       (b"89.999999", 90), (b"179.999999", 180), (b"-179.999995", 180),
                       (b"0180.5", 180), (b"181", 180)):
        gl._rbuf[0:len(txt_)] = txt_
        _fp.append(gl._past(0, len(txt_), lim_))
    check("F32-FIELDS: a field without a digit is no number; a digit past the point of a "
          "value on its limit is past it, a value under it is not (single precision "
          "reads 179.999999 as 180.0); the CPython half of it, the mpy smoke the rest",
          _ff == [None, None, None, None, 47.5, None, None, None, 50.0]
          and _fp == [True, False, False, True, False, True, False, False, False,
                      True, True],
          repr((_ff, _fp)))
finally:
    gl.LOG_DIR, gl.DIAG = _r3_saved
    gl._wf.wifi_reset()
    gl.log_reset()
    gl.up_reset()
    gl._rcv.reset()
    diag_clear()
    shutil.rmtree(_r3_dir, ignore_errors=True)

# DNS-NET: the slow failure marks the network, not the host name: a silent
# resolver blocked the loop 7 s once per name (GEO_URL, NTP, OTA: 21 s)
_dn_ssid = hl._wf.wifi["ssid"]
_dn_wl = hl._wf.wifi["wlan"]
hl._wf.wifi["wlan"] = _DnsUp()
_dn_sock = hl.socket
_dn_had = "getaddrinfo" in vars(_dn_sock)
_dn_ga = getattr(_dn_sock, "getaddrinfo", None)
_dn_asked = []


def _dn_getaddrinfo(host, port, fam, typ):
    _dn_asked.append(host)
    _clock[0] += 7000
    raise OSError(-202)


_dn_sock.getaddrinfo = (staticmethod(_dn_getaddrinfo) if isinstance(_dn_sock, type)
                        else _dn_getaddrinfo)
_dn = []
try:
    hl._dns.clear()
    hl._dns_bad.clear()
    hl._wf.wifi["ssid"] = "hot"
    for h_ in ("geo.example", "pool.ntp.org", "ota.example"):
        try:
            hl._resolve(h_, 443, 1)
            _dn.append("ok")
        except OSError:
            _dn.append("err")
finally:
    if _dn_had:
        _dn_sock.getaddrinfo = (staticmethod(_dn_ga) if isinstance(_dn_sock, type)
                                else _dn_ga)
    else:
        del _dn_sock.getaddrinfo
    hl._wf.wifi["ssid"] = _dn_ssid
    hl._wf.wifi["wlan"] = _dn_wl
    hl._dns.clear()
    hl._dns_bad.clear()
check("DNS-NET: one slow failure on a network: no other host name is asked there",
      _dn == ["err", "err", "err"] and _dn_asked == ["geo.example"],
      repr((_dn, _dn_asked)))
# DNS-SAMEIP: the slow-failure mark went on every reconnect, the same IP
# too: a flaky link on a network whose resolver does not answer blocked
# 7 s at each one. Only a new IP asks again


class _DsW(object):
    ip = "192.168.1.8"

    def ifconfig(self):
        return (self.ip, "255.255.255.0", "192.168.1.1", "192.168.1.1")

    def status(self, *a):
        return -60


_ds_w = _DsW()
_ds_saved = (hl._wf.wifi["ssid"], hl._wf.wifi["ip"])
hl._dns_bad.clear()
hl._wf.wifi["ssid"], hl._wf.wifi["ip"] = "hot", "192.168.1.8"
hl._dns_bad["hot"] = (hl._stamp(), "192.168.1.8")
hl._dns_bad["other"] = (hl._stamp(), "10.0.0.2")
try:
    hl._wf._wifi_got_ip(_ds_w)
    _ds_same = sorted(hl._dns_bad)
    _ds_w.ip = "192.168.1.9"
    hl._wf._wifi_got_ip(_ds_w)
    _ds_new = sorted(hl._dns_bad)
finally:
    hl._wf.wifi["ssid"], hl._wf.wifi["ip"] = _ds_saved
    hl._dns_bad.clear()
    hl._wf.wifi_reset()
check("DNS-SAMEIP: a reconnect with the same IP keeps the network's mark, a new IP drops "
      "only its own", _ds_same == ["hot", "other"] and _ds_new == ["other"],
      repr((_ds_same, _ds_new)))

# RAW-NETWORK-STATE: profiles that share a display name must not share
# upload, DNS, or NTP state; the raw SSID is the network identity.
_rn_saved = (hl._wf.wifi["ssid"], hl._wf.wifi.get("ssid_key"),
             list(hl._wf.wifi["nets"]), dict(hl._dns_bad),
             hl.up.get("err_ssid"), hl.up.get("backoff"), list(hl._ntp_net))
try:
    hl._wf.wifi["nets"] = [
        {"ssid": "cafe", "raw": b"caf\xe9"},
        {"ssid": "cafe", "raw": b"caf\xc3\xa9"},
    ]
    hl._wf.wifi.update(ssid="cafe", ssid_key=b"caf\xe9")
    _rn_a = hl._wf._network_key()
    hl._wf.wifi["ssid_key"] = b"caf\xc3\xa9"
    _rn_b = hl._wf._network_key()
    hl._dns_bad.clear()
    hl._dns_bad[_rn_a] = (hl._stamp(), "192.168.1.8")
    hl.up.update(err_ssid=_rn_a, backoff=hl.BACKOFF_MAX,
                 state="err net")
    hl._up_net_new(_rn_b)
    _rn_up_foreign = (hl.up["err_ssid"], hl.up["backoff"])
    hl._up_net_new(_rn_a)
    _rn_up_same = (hl.up["err_ssid"], hl.up["backoff"])
    hl._ntp_net[0] = _rn_a
    _rn_ntp_foreign = hl._ntp_net[0] != _rn_b
    _rn_dns_separate = _rn_a in hl._dns_bad and _rn_b not in hl._dns_bad
finally:
    hl._wf.wifi["ssid"], hl._wf.wifi["ssid_key"] = _rn_saved[0], _rn_saved[1]
    hl._wf.wifi["nets"] = _rn_saved[2]
    hl._dns_bad.clear()
    hl._dns_bad.update(_rn_saved[3])
    hl.up["err_ssid"], hl.up["backoff"] = _rn_saved[4], _rn_saved[5]
    hl._ntp_net[:] = _rn_saved[6]
check("RAW-NETWORK-STATE: the same display name keeps raw-SSID keys separate "
      "for DNS, upload backoff, and NTP",
      _rn_a != _rn_b
      and _rn_up_foreign == (None, hl.BACKOFF_START)
      and _rn_up_same == (None, hl.BACKOFF_START)
      and _rn_ntp_foreign and _rn_dns_separate,
      repr((_rn_a, _rn_b, _rn_up_foreign, _rn_up_same,
            _rn_ntp_foreign, _rn_dns_separate)))
# WIFI-LOST-MEM: a MemoryError formatting "wifi lost" left the drop half
# recorded: no sleep_home, so a home stay through a router restart read as
# away (anchor points at home) for the whole outage
_wl = []
for inject_ in (False, True):
    _wl_dir = tempfile.mkdtemp()
    write_env(_wl_dir, "SSID=home\nWPA2=pw\n")
    reset_wlan()
    WLAN.scan_aps = [("home", -60)]
    WLAN.ok = {"home"}
    gl.LOG_DIR = _wl_dir
    gl.log_reset()
    gl._wf.wifi_reset()
    gl.up_reset()
    gl._wf.wifi_start()
    for _ in range(3):
        _clock[0] += 100
        gl._wf.wifi_tick()
    gl.log["still"]["active"] = True
    gl.log["still"]["home"] = True
    _wl_w = gl._wf.wifi["wlan"]
    _wl_real = gl._wf._wifi_diag

    def _wl_bad(kind, line):
        if kind == "lost":
            raise MemoryError("format")
        return _wl_real(kind, line)

    if inject_:
        gl._wf._wifi_diag = _wl_bad
    try:
        WLAN.scan_aps = []
        WLAN.ok = set()
        _wl_w._status = 0
        _wl_w._requested = False
        _clock[0] += 20
        gl._guarded("wifi", gl._wf.wifi_tick)
    finally:
        gl._wf._wifi_diag = _wl_real
    _wl_home = 0
    for _ in range(30):
        _clock[0] += 10000
        gl._guarded("wifi", gl._wf.wifi_tick)
        _wl_home += bool(gl._wf.at_home())
    _wl.append(_wl_home)
    shutil.rmtree(_wl_dir, ignore_errors=True)
check("WIFI-LOST-MEM: a home stay stays at home through a drop, a MemoryError in its "
      "diag line or not", _wl == [30, 30], repr(_wl))
# WIFI-ROUND-MEM: a MemoryError in a round from "not found" left the radio
# on (KEEPALIVE=0: until the next round, 10 min with the backoff capped)
_wr_dir = tempfile.mkdtemp()
write_env(_wr_dir, "SSID=home\nWPA2=pw\nKEEPALIVE=0\n")
reset_wlan()
WLAN.scan_aps = [("other", -60)]
gl.LOG_DIR = _wr_dir
gl.log_reset()
gl._wf.wifi_reset()
gl.up_reset()
gl.log["batch"] = ["x"]
gl._wf.wifi_start()
for _ in range(40):
    _clock[0] += 20
    gl._wf.wifi_tick()
_wr_w = gl._wf.wifi["wlan"]
gl._wf.wifi["backoff"] = gl.WIFI_BACKOFF_MAX
gl._wf.wifi.update(state="not found", last_check=gl._stamp() - 4000, wake=True, idle_at=None)
_wr_w.active(False)
_wr_real = gl._wf._candidate_order


def _wr_boom(w_):
    w_.scan()
    raise MemoryError("dict copies")


gl._wf._candidate_order = _wr_boom
try:
    gl._guarded("wifi", gl._wf.wifi_tick)
finally:
    gl._wf._candidate_order = _wr_real
_wr_on = _wr_w._active
gl.log["batch"] = []
reset_wlan()
gl._wf.wifi_reset()
gl.up_reset()
shutil.rmtree(_wr_dir, ignore_errors=True)
check("WIFI-ROUND-MEM: a round from 'not found' that raises turns the radio off again",
      _wr_on is False, repr(_wr_on))
# WIFI-START-GUARD: the boot's first round ran outside _guarded: a bug or a
# MemoryError in it went to run()'s crash branch (a reset, a boot failure)
_ws_dir = tempfile.mkdtemp()
write_env(_ws_dir, "SSID=home\nWPA2=pw\n")
reset_wlan()
WLAN.scan_aps = [("home", -60)]
gl.LOG_DIR = _ws_dir
gl.log_reset()
gl._wf.wifi_reset()
gl.up_reset()
_ws_real = gl._wf._candidate_order
gl._wf._candidate_order = lambda w_: (_ for _ in ()).throw(RuntimeError("bug"))
try:
    gl._wf.wifi_start()
    _ws = ("ok", "wifi" in gl._tick_bug)
except RuntimeError:
    _ws = ("raised", None)
finally:
    gl._wf._candidate_order = _ws_real
    gl._tick_bug.pop("wifi", None)
    reset_wlan()
    gl._wf.wifi_reset()
    shutil.rmtree(_ws_dir, ignore_errors=True)
diag_clear()
check("WIFI-START-GUARD: a bug in the boot's first WiFi round is a guarded tick's, not a crash",
      _ws == ("ok", True), repr(_ws))
# CUT-MEM: a MemoryError in a later chunk of a flush left part of the batch
# after the old footer (the close went through); the hold moved the batch
# on while the footer cut failed too (the heap still short): the old file
# was read to its end, the same lines from both files
_cm_dir = tempfile.mkdtemp()
gl.LOG_DIR = _cm_dir
gl.log_reset()
_cm_free = gl.free
gl.free = lambda: 10 ** 8
_cm_hold = [None]
_cm_sh = gl._still_hold
gl._still_hold = lambda: _cm_hold[0]
_cm_sec = [0]


def _cm_rec(n):
    for _ in range(n):
        _cm_sec[0] += 1
        s_ = _cm_sec[0]
        t_ = "2026-11-16T10:%02d:%02dZ" % (s_ // 60, s_ % 60)
        gl._record((t_, trk_line(47.5 + s_ * 3e-5, 19.0 + s_ * 7e-5, t_,
                                 ele="%.1f" % (100 + s_ % 7), hdop="1.%d" % (s_ % 9))), (0, 0))


gl.start_file("20261116_100001")
_cm_rec(20)
gl.flush()
_cm_rec(60)
_cm_kp, _cm_n = gl._kb_part, [0]


def _cm_kp2(lines, k, seg):
    _cm_n[0] += 1
    if _cm_n[0] == 2:
        raise MemoryError("chunk 2")
    return _cm_kp(lines, k, seg)


gl._kb_part = _cm_kp2
try:
    gl.flush()
finally:
    gl._kb_part = _cm_kp
_cm_hold[0] = gl.log["batch"][0][-17:-1]
gl.open = lambda p_, m_="r", *a_: ((_ for _ in ()).throw(MemoryError("cut open"))
                                    if m_ == "r+b" else _open3(p_, m_, *a_))
try:
    _cm_closed = gl._close_file()
finally:
    del gl.open
_cm_hold[0] = None
gl.flush()
_cm_all = []
for n_ in sorted(os.listdir(_cm_dir)):
    with _open3(os.path.join(_cm_dir, n_), "rb") as f_:
        _cm_all += [x for x in trk2gpx.trb_lines(f_.read()) if "," in x]
gl._still_hold = _cm_sh
gl.free = _cm_free
gl.log_reset()
shutil.rmtree(_cm_dir, ignore_errors=True)
check("CUT-MEM: a footer cut that fails keeps the file open: every line once",
      _cm_closed is False and len(_cm_all) == 80 and len(set(_cm_all)) == 80,
      repr((_cm_closed, len(_cm_all), len(set(_cm_all)))))
# CUT-EQ: a failed append that landed the footer's bytes at most left the
# size: _cut_to_footer took that as nothing to cut (sz <= good), the footer
# stayed damaged; one still in place is not written again
_ce_dir = tempfile.mkdtemp()
_ce_p = os.path.join(_ce_dir, "t.trb")
with _open3(_ce_p, "wb") as f_:
    f_.write(b"HEADER\n" + b"x" * 40 + gl.FOOTER.encode())
_ce_good = os.path.getsize(_ce_p)
with _open3(_ce_p, "r+b") as f_:
    f_.seek(_ce_good - 5)
    f_.write(b"\x82\xc8")                    # 2 bytes of the next record
_ce_r = gl._cut_to_footer(_ce_p, _ce_good, _ce_good)
with _open3(_ce_p, "rb") as f_:
    _ce_end = f_.read()[-len(gl.FOOTER):]
_ce_w = []


class _CeF(object):
    def __init__(self, f):
        self.f = f

    def write(self, b):
        _ce_w.append(b)
        return self.f.write(b)

    def __getattr__(self, k):
        return getattr(self.f, k)
