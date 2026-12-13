# Part 8 of the suite (tests/test_gps_logger.py runs it): see
# tests/suite/README.md. Run in the runner's namespace, in order.


# --- second review (R2-n) ---------------------------------------------------
_r2_dir = tempfile.mkdtemp()
gl._wf.wifi_reset()
gl.LOG_DIR = _r2_dir
gl.log_reset()
gl.up_reset()

# R2-3: the WFAIL_SWITCH file change keeps the queued segment breaks
gl.start_file("20261101_120000")
gl.log["batch"].extend(trk_line(47.1, 18.4, "2026-11-01T12:00:%02dZ" % i)
                       for i in range(2))
gl.flush()
f_old = gl.log["file"]
_o3 = builtins.open
def _bad3(name, mode="r", *a, **k):
    if name == f_old and mode != "rb":
        raise OSError(5)
    return _o3(name, mode, *a, **k)
builtins.open = _bad3
try:
    for r in range(gl.WFAIL_SWITCH):
        if r == 1:
            gl._seg_break()              # a fix loss while writes fail
        gl._record((r, trk_line(47.2, 18.4, "2026-11-01T12:05:%02dZ" % r)),
                   (47.2, 18.4))
        gl.flush()
finally:
    builtins.open = _o3
gl.flush()
with open(gl.log["file"]) as f:
    seg3 = f.read()
check("R2-3: a file change after failed writes keeps a fix loss as a "
      "segment break in the new file",
      gl.log["file"] != f_old and "-\n" in seg3
      and seg3.index("120500Z") < seg3.index("-\n") < seg3.index("120501Z"),
      repr(seg3))
gl.log_reset()

# R2-7: v1.29's [] is a failed scan once; the next empty ones in a row are a
# place without APs (no every-network round each time; a stay counts them)
class _EmptyW(object):
    def scan(self):
        return []
    def active(self, x=None):
        return True
gl._wf.wifi_reset()
gl._wf.wifi["nets"] = [{"ssid": "home", "pw": "x", "home": True,
                    "hidden": False, "bssid": None, "ip": None}]
stays = []
_ss = gl._stay_scan
gl._stay_scan = lambda aps, fx=None: stays.append(len(aps))
try:
    e7 = [gl._wf._scan_known(_EmptyW()), gl._wf._scan_known(_EmptyW())]
    gl._wf.wifi["empty"] = 0
    gl._wf._pb_pulse_radio(_EmptyW())
    first_pulse = list(stays)
    gl._wf._pb_pulse_radio(_EmptyW())
finally:
    gl._stay_scan = _ss
check("R2-7: one empty scan is a failed one, two in a row a place without "
      "APs (same rule for the keep-alive scans)",
      e7 == [None, []] and first_pulse == [0] and stays == [0, 0],
      repr((e7, first_pulse, stays)))
gl._wf.wifi_reset()



# R2-PORTAL: an HTML 2xx (a captive portal) does not count as sent
online(_r2_dir)
pp = os.path.join(_r2_dir, "20261101_130000.trk")
make_trk(pp, 3)
_post_headers[0] = {"Content-Type": "text/html; charset=utf-8"}
_post_code[0] = 200
diag_clear()
_dg = gl.DIAG
gl.DIAG = 60000
try:
    pump()
finally:
    gl.DIAG = _dg
portal = (os.path.exists(pp), gl.up["sent"],
          any("captive portal" in l for l in diag_lines()))
_post_headers[0] = {"Content-Type": "application/json"}
_post_code[0] = 201
gl.up["next_at"] = _clock[0]
pump()
check("R2-PORTAL: an HTML 200 keeps the track (not sent); a JSON 201 sends "
      "it", portal == (True, 0, True) and not os.path.exists(pp)
      and gl.up["sent"] == 3, repr((portal, gl.up["sent"])))
_post_headers[0] = {}
diag_clear()

# R2-HIST: the day history yields to the tracks: older days go (today's
# stays) when the flash runs low, also before a batch would be dropped
_hd2 = gl.HIST_DIR
gl.HIST_DIR = os.path.join(_r2_dir, "hist")
os.makedirs(gl.HIST_DIR, exist_ok=True)
for d in ("20261029.trk", "20261030.trb", "20261031.trk", "20261101.trb"):
    with open(os.path.join(gl.HIST_DIR, d), "w") as f:
        f.write("x" * 100)
_fr = gl.free
gl.free = lambda: 2000000 - 400000 * len(os.listdir(gl.HIST_DIR))
try:
    room = gl._hist_trim(1000000)
    left = sorted(os.listdir(gl.HIST_DIR))
    gl.free = lambda: 1000
    room2 = gl._hist_trim(10 ** 9)
    left2 = sorted(os.listdir(gl.HIST_DIR))
finally:
    gl.free = _fr
    gl.HIST_DIR = _hd2
check("R2-HIST: oldest days go until enough is free (.trk and .trb), "
      "today's file stays",
      left == ["20261031.trk", "20261101.trb"] and room == 1200000
      and left2 == ["20261101.trb"], repr((left, room, left2)))

# R2-RM: a file that cannot be deleted after its upload is parked as .err
# after READ_ERR_MAX tries (its last batch went up each time)
pr = os.path.join(_r2_dir, "20261101_140000.trk")
make_trk(pr, 2)
_rmr = os.remove
os.remove = lambda path, *a: (_ for _ in ()).throw(OSError(5)) \
    if path == pr else _rmr(path, *a)
res = []
try:
    for _ in range(gl.READ_ERR_MAX):
        try:
            gl._rm_done(pr)
            res.append("ok")
        except OSError:
            res.append("raised")
finally:
    os.remove = _rmr
check("R2-RM: raises READ_ERR_MAX-1 times, then parks the file as .err",
      res == ["raised"] * (gl.READ_ERR_MAX - 1) + ["ok"]
      and os.path.exists(pr + ".err") and not os.path.exists(pr),
      repr(res))

# R2-LOST: a radio turned off on purpose clears lost_at ("back after"
# measures a reconnect, not an hour of sleep)
class _OffW(object):
    def disconnect(self):
        pass
    def active(self, x=None):
        return False
gl._wf.wifi_reset()
gl.log_reset()
gl._wf.wifi["lost_at"] = gl._stamp()
gl._wf._wifi_off(_OffW(), "sleep")
check("R2-LOST: _wifi_off clears lost_at", gl._wf.wifi["lost_at"] is None)

# R2-POLL: a failure status other than the one the clear left fails the try
# at once (the radio stayed on CONNECT_TIMEOUT for every absent network)
class _PollW(object):
    def __init__(self, s):
        self.s = s
    def status(self, arg=None):
        return self.s
gl._wf.wifi_reset()
fails = []
_wf = gl._wf._wifi_failed
gl._wf._wifi_failed = lambda w, s, el: fails.append((s, el)) or False
try:
    gl._wf.wifi.update(state="connecting", try_at=_clock[0], prev_status=0)
    _clock[0] += 500
    gl._wf._wifi_poll(_PollW(201))
    fast = list(fails)
    gl._wf.wifi.update(try_at=_clock[0], prev_status=201)
    _clock[0] += 500
    gl._wf._wifi_poll(_PollW(201))
    held = list(fails)
finally:
    gl._wf._wifi_failed = _wf
    gl._wf.wifi_reset()
check("R2-POLL: a new failure status fails at once; the one the clear left "
      "waits for CONNECT_TIMEOUT",
      fast == [(201, 500)] and held == fast, repr((fast, held)))

# R2-WEB: a bug on a page request is caught (no reset), counted, closed
class _Cli(object):
    closed = False
    def settimeout(self, t):
        pass
    def close(self):
        _Cli.closed = True
class _Lsn(object):
    def accept(self):
        return _Cli(), ("1.2.3.4", 5)
_wsaved = (gl._web_sock, gl._web_read, gl._web_reply, gl.WEB)
gl._web_sock, gl.WEB = _Lsn(), True
gl._web_read = lambda c: b"GET / HTTP/1.0\r\n\r\n"
gl._web_reply = lambda c, r: (_ for _ in ()).throw(TypeError("bug"))
gl._wf.wifi_reset()
gl._wf.wifi.update(state="connected", home=True)
gl._web_errs[0] = 0
try:
    gl.web_tick()
    r_web = "ok"
except Exception as e:
    r_web = repr(e)
finally:
    gl._web_sock, gl._web_read, gl._web_reply, gl.WEB = _wsaved
    gl._wf.wifi_reset()
check("R2-WEB: a TypeError on a page request does not escape web_tick",
      r_web == "ok" and gl._web_errs[0] == 1 and _Cli.closed, r_web)
shutil.rmtree(_r2_dir, ignore_errors=True)

# --- web review (WEBR-n) ------------------------------------------------------
_wr_dir = tempfile.mkdtemp(prefix="wr-")
_wr_saved = (gl.DIAG, gl.DIAG_FILE, gl.DIAG_OLD, gl._web_rows, gl.WEB_PAGE)
gl.DIAG = 60000
gl.DIAG_FILE = os.path.join(_wr_dir, "diag.log")
gl.DIAG_OLD = os.path.join(_wr_dir, "diag.old")


def _wr_bugs(prefix):
    return [x for x in diag_lines() if x.startswith(prefix)]


# WEBR-2: status.json builds its rows before the 200: a bug in one is a 500
# with the error (it was a 200 with a cut JSON: the page said OFFLINE),
# counted in web_errs and logged once per kind (only the first error since
# boot reached diag)
def _wr_row_bug():
    raise TypeError("row bug")


gl._web_errs[0] = 0
gl._bugs.clear()
gl._wf.wifi_reset()
gl._web_rows = _wr_row_bug
c, c2 = RvConn(b""), RvConn(b"")
try:
    for c_ in (c, c2):
        try:
            gl._web_reply(c_, b"GET /status.json HTTP/1.1\r\n\r\n")
        except Exception as e:           # (web_tick's catch, after the 200)
            print("web error", repr(e))
finally:
    gl._web_rows = _wr_saved[3]
w2_head, _, w2_body = c.sent.partition(b"\r\n\r\n")
check("WEBR-2: a bug building status.json is a 500 with the error, not a "
      "200 with a cut JSON",
      w2_head.startswith(b"HTTP/1.0 500") and b"TypeError" in w2_body
      and b"row bug" in w2_body and c2.sent.startswith(b"HTTP/1.0 500"),
      repr(c.sent[:200]))
_wsaved = (gl._web_sock, gl._web_read, gl._web_reply, gl.WEB)
gl._web_sock, gl.WEB = _Lsn(), True
gl._web_read = lambda c: b"GET / HTTP/1.0\r\n\r\n"
gl._wf.wifi.update(state="connected", home=True)
try:
    for e_ in (KeyError("k"), KeyError("k"), ValueError("v")):
        gl._web_reply = lambda c, r, e_=e_: (_ for _ in ()).throw(e_)
        gl.web_tick()
finally:
    gl._web_sock, gl._web_read, gl._web_reply, gl.WEB = _wsaved
    gl._wf.wifi_reset()
try:
    w2_errs = json.loads(_web_json()).get("web_errs")
except ValueError:
    w2_errs = "bad json"
check("WEBR-2: every new kind of web error reaches diag once (a repeat does "
      "not); status.json has web_errs",
      _wr_bugs("web error") == ["web error TypeError('row bug')",
                                "web error KeyError('k')",
                                "web error ValueError('v')"]
      and gl._web_errs[0] == 5 and w2_errs == 5,
      repr((_wr_bugs("web error"), gl._web_errs[0], w2_errs)))
gl._web_errs[0] = 0

# WEBR-5: the DNS-rebinding guard matches Host in any case, a bare-LF head
# too, and a head cut at WEB_REQ_MAX (its Host maybe after the cut) is no
# "no Host"
gl._wf.wifi["ip"] = "192.168.1.40"
w5_hn = gl.HOSTNAME
w5 = [gl._web_host_ok(r) for r in (
    b"GET / HTTP/1.1\r\nHOST: evil.example\r\n\r\n",
    b"GET / HTTP/1.1\r\nhOsT: evil.example\r\n\r\n",
    b"GET / HTTP/1.1\nHost: evil.example\n\n",
    gl._web_read(RvConn(b"GET /" + b"a" * 2600
                        + b" HTTP/1.1\r\nHost: evil.example\r\n\r\n")),
    b"GET / HTTP/1.1\r\nHost: 192.168.1.4",
    b"GET / HTTP/1.1\r\nHOST: " + w5_hn.upper().encode() + b".LOCAL:80\r\n\r\n",
    b"GET / HTTP/1.1\nhost: 192.168.1.40\n\n",
    b"GET / HTTP/1.0\r\nUser-Agent: curl\r\n\r\n",
    b"GET /status.json\r\n")]
gl._wf.wifi_reset()
check("WEBR-5: Host any case, bare LF, a cut head: a foreign name or an "
      "unknown Host is refused; the board's names and no Host pass",
      w5 == [False, False, False, False, False, True, True, True, True],
      repr(w5))


# WEBR-6: a bare-LF head (\n\n) and an HTTP/0.9 request line end the head:
# they waited for more until the timeout and got nothing
class RvHold(RvConn):
    """A client that sent its request and waits: recv times out."""
    def recv(self, n):
        if not self.req:
            raise OSError(110)
        return RvConn.recv(self, n)


w6 = []
for r_ in (b"GET /status.json HTTP/1.0\n\n", b"GET /status.json\r\n",
           b"GET /\n", b"GET / HTTP/1.1\r\nHost: x\r\n\r\n"):
    try:
        w6.append(gl._web_read(RvHold(r_)) == r_)
    except OSError as e:
        w6.append(repr(e))
try:
    gl._web_read(RvHold(b"GET / HTTP/1.1\r\nHost: x\r\n"))
    w6.append("no wait")
except OSError:
    w6.append("waits")
gl.WEB_PAGE = os.path.join(ROOT, "web.html")
c = RvConn(b"")
gl._web_reply(c, b"GET /\r\n")
c_lf = RvConn(b"")
gl._web_reply(c_lf, b"GET / HTTP/1.0\nAccept: */*\n\n")
gl.WEB_PAGE = _wr_saved[4]
check("WEBR-6: a bare-LF or HTTP/0.9 head is read without waiting for more "
      "and answered; an unfinished head still waits",
      w6 == [True, True, True, True, "waits"]
      and c.sent.startswith(b"HTTP/1.0 200 OK")
      and b"<html" in c.sent[:2000]
      and c_lf.sent.startswith(b"HTTP/1.0 200 OK"),
      repr((w6, c.sent[:60], c_lf.sent[:60])))

# WEBR-9: a bug in the upload, OTA or WiFi tick is logged (once a kind) and
# the loop goes on, the tick paused WR_PAUSE (no hot retry), after a
# MemoryError a gc.collect: it escaped into run()'s crash branch, a reset
# and a boot-fail count, and a persistent one left the board in the REPL
# after BOOT_FAIL_MAX boots, logging nothing. log_tick is not guarded,
# nor is anything while an OTA image is pending (its crash rolls it back)
_w9_saved = (gl.upload_tick, gl.ota_tick, gl._wf.wifi_tick, gl.log_tick,
             gl.time.sleep_ms, gl.gc.collect, gl._wdt, gl._boot_ok)
w9 = {"log": 0, "up": 0, "ota": 0, "wifi": 0, "mem": 0, "gc": 0}


def _w9_up():
    w9["up"] += 1
    raise ValueError("bad batch")


def _w9_ota(now):
    w9["ota"] += 1
    w9["mem"] += 1
    raise MemoryError()


def _w9_wifi():
    w9["wifi"] += 1
    raise TypeError("wifi bug")


def _w9_log():
    w9["log"] += 1


def _w9_gc():
    if w9["mem"]:
        w9["mem"] -= 1
        w9["gc"] += 1
    return real_gc.collect()


_w9_n = [0, 600]


def _w9_sleep(ms):
    _clock[0] += ms
    _w9_n[0] += 1
    if _w9_n[0] >= _w9_n[1]:
        raise KeyboardInterrupt


def _w9_run(n):
    _w9_n[:] = [0, n]
    gl._wdt = None
    try:
        gl._loop()
        return "returned"
    except KeyboardInterrupt:
        return "ki"
    except Exception as e:
        return repr(e)


gl.upload_tick, gl.ota_tick, gl._wf.wifi_tick = _w9_up, _w9_ota, _w9_wifi
gl.log_tick, gl.time.sleep_ms, gl.gc.collect = _w9_log, _w9_sleep, _w9_gc
gl._boot_ok = lambda: None
gl._wf.wifi_reset()
gl.ota["pend"] = None
gl._tick_bug.clear()
diag_clear()
try:
    w9_r = _w9_run(600)                  # 12 s of loop
    w9_calls = dict(w9)
    w9_fed = gl._wdt.fed if gl._wdt is not None else 0
    _clock[0] += 10000                   # past the pause
    gl._wf.wifi_tick = lambda: None
    gl.ota["pend"] = 123                 # a new image runs pending
    w9_pend = _w9_run(5)
    gl.ota["pend"] = None
    gl.upload_tick = lambda: None
    gl.log_tick = lambda: (_ for _ in ()).throw(RuntimeError("log bug"))
    w9_log = _w9_run(5)
finally:
    (gl.upload_tick, gl.ota_tick, gl._wf.wifi_tick, gl.log_tick,
     gl.time.sleep_ms, gl.gc.collect, gl._wdt, gl._boot_ok) = _w9_saved
    gl.ota["pend"] = None
    gl._wf.wifi_reset()
check("WEBR-9: an upload / OTA / WiFi tick that raises: the loop goes on "
      "(the WDT fed), one diag line a kind, the tick paused (not every "
      "20 ms), gc.collect after a MemoryError",
      w9_r == "ki" and w9_calls["log"] == 600 and w9_fed >= 600
      and all(2 <= w9_calls[k] <= 4 for k in ("up", "ota", "wifi"))
      and w9_calls["gc"] == w9_calls["ota"]
      and sorted(_wr_bugs("bug ")) == ["bug ota MemoryError()",
                                      "bug upload ValueError('bad batch')",
                                      "bug wifi TypeError('wifi bug')"],
      repr((w9_r, w9_calls, w9_fed, _wr_bugs("bug "))))
check("WEBR-9: a pending OTA image and a log_tick bug still crash (run()'s "
      "branch resets; the bootloader rolls the image back)",
      w9_pend == "ValueError('bad batch')"
      and w9_log == "RuntimeError('log bug')", repr((w9_pend, w9_log)))
# GUARD-INT: the guard against the other fixes. (1) an upload bug after the
# POST, before the commit: the guard swallowed it with nothing scheduled,
# the same batch went up again every TICK_PAUSE, its points into the day
# history each time; the upload is now backed off (_schedule) and the
# history copy is best effort (any error). (2) a tick that ends the
# pending state and then raises (the OTA health reset's own path): the
# guard read ota["pend"] after the call, None, and swallowed it: no reset,
# the image ran unconfirmed. (3) a MemoryError that keeps coming: the
# crash reset was its recovery; GUARD_MEM_MAX in a row are a memory reboot
gi_saved = (gl._mem_reboot, gl._mem_reboot_soon, gl._track_lines,
            gl.HIST_DAYS)
gi_reb = []
gl._mem_reboot = lambda why: gi_reb.append(why)
gl._mem_reboot_soon = lambda: False
try:
    gl._tick_bug.clear()
    gl.ota["pend"] = None
    gl.up["next_at"], gl.up["backoff"] = None, gl.BACKOFF_START
    gl._guarded("upload", lambda: (_ for _ in ()).throw(ValueError("x")))
    gi_sched = gl.up["next_at"] is not None and gl._waiting(
        _clock[0], gl.up["next_at"], gl.UP_WAIT_MAX)
    gl.HIST_DAYS = 7
    gl._track_lines = lambda *a: (_ for _ in ()).throw(TypeError("y"))
    gi_tr = os.path.join(tempfile.mkdtemp(prefix="gi-"), "20261102_100000.trb")
    with open(gi_tr, "wb") as f:
        f.write(b"x")
    try:
        gl._hist_batch(gi_tr, 0, 1, 0)
        gi_hist = "ok"
    except Exception as e:
        gi_hist = repr(e)

    def _gi_end():
        gl.ota["pend"] = None            # (as _ota_health does)
        raise ValueError("health bug")   # (a MemoryError is no crash: RN-1)
    gl._tick_bug.clear()
    gl.ota["pend"] = 123
    try:
        gl._guarded("ota", _gi_end)
        gi_pend = "swallowed"
    except ValueError:
        gi_pend = "raised"
    gl.ota["pend"] = None
    for _ in range(gl.GUARD_MEM_MAX):
        gl._tick_bug.clear()
        gl._guarded("wifi", lambda: (_ for _ in ()).throw(MemoryError()))
    gi_mem = list(gi_reb)
finally:
    (gl._mem_reboot, gl._mem_reboot_soon, gl._track_lines,
     gl.HIST_DAYS) = gi_saved
    gl._tick_bug.clear()
    gl.up["next_at"], gl.up["backoff"] = None, gl.BACKOFF_START
check("GUARD-INT: an upload bug backs the upload off, the history copy "
      "takes any error, a tick that ends the pending state still raises, "
      "GUARD_MEM_MAX MemoryErrors in a row reboot",
      gi_sched and gi_hist == "ok" and gi_pend == "raised"
      and len(gi_mem) == 1, repr((gi_sched, gi_hist, gi_pend, gi_mem)))
# TICK-BUGS: a guarded tick's bug that goes on every TICK_PAUSE had one diag
# line a boot (rotated out in a day or two), and a message that varies
# filled BUG_KINDS with one bug, so a later one was never logged. The kind
# is the tick and the exception type now, written again every BUG_AGAIN
# while it goes on; status.json and the diag line count them per tick
getattr(gl, "_tick_errs", {}).clear()
gl._bugs.clear()
gl._tick_bug.clear()
diag_clear()


def _tb_raise(e):
    def f():
        raise e
    return f


try:
    for i_ in range(10):                 # an index that changes each time
        gl._tick_bug.clear()
        gl._guarded("ntp", _tb_raise(IndexError("index %d" % i_)))
    gl._tick_bug.clear()
    gl._guarded("wifi", _tb_raise(TypeError("w")))
    tb_first = _wr_bugs("bug ")
    _clock[0] += 60000                   # a minute on: not again
    gl._tick_bug.clear()
    gl._guarded("ntp", _tb_raise(IndexError("index 10")))
    tb_min = _wr_bugs("bug ")
    _clock[0] += gl.BUG_AGAIN * 1000 if hasattr(gl, "BUG_AGAIN") else 3600000
    gl._tick_bug.clear()
    gl._guarded("ntp", _tb_raise(IndexError("index 11")))
    tb_hour = _wr_bugs("bug ")
    tb_row = dict(gl._web_rows()).get("tick_bugs")
    diag_clear()
    gl._diag(_clock[0])
    tb_line = (diag_lines() or [""])[-1]
finally:
    gl._tick_bug.clear()
    getattr(gl, "_tick_errs", {}).clear()
    gl._bugs.clear()
check("TICK-BUGS: a bug whose message varies is one kind (the tick and the "
      "type), so a later kind is still logged",
      tb_first == ["bug ntp IndexError('index 0')", "bug wifi TypeError('w')"],
      repr(tb_first))
check("TICK-BUGS: a kind that keeps happening is written again after "
      "BUG_AGAIN (an hour), not before",
      tb_min == tb_first
      and tb_hour == tb_first + ["bug ntp IndexError('index 11')"],
      repr((tb_min, tb_hour)))
check("TICK-BUGS: status.json's tick_bugs and the diag status line count "
      "each tick's bugs, the last one in the JSON",
      tb_row == "ntp:12 IndexError('index 11'), wifi:1 TypeError('w')"
      and tb_line.startswith("up ") and tb_line.endswith(" bugs ntp:12,wifi:1"),
      repr((tb_row, tb_line[-60:])))

# LOOP-WIRING: one _loop pass runs every tick, in this order, the ones that
# take it with this pass's ticks; the status and diag lines when due
_lw_names = ("log_tick", "wifi_tick", "keepalive_tick", "upload_tick",
             "web_tick", "ota_tick", "ntp_tick", "tft_tick", "_status",
             "_diag", "_set_freq", "_boot_ok")
_lw_saved = ({k_: getattr(_own(gl, k_), k_) for k_ in _lw_names},
             gl._rcv.read_uart, gl._rcv.gps_check, gl.time.sleep_ms,
             gl._wdt, gl.STATUS, gl.DIAG, gl._boot_ok_done)
_lw_ev = []


def _lw_rec(name, arg=False):
    if arg:
        return lambda a: _lw_ev.append((name, a))
    return lambda: _lw_ev.append(name)


_lw_n = [0, 2]


def _lw_sleep(ms):
    _clock[0] += ms
    _lw_n[0] += 1
    _lw_ev.append("sleep")
    if _lw_n[0] >= _lw_n[1]:
        raise KeyboardInterrupt


try:
    for k_ in _lw_names:
        setattr(_own(gl, k_), k_, _lw_rec(k_, k_ in ("keepalive_tick", "ota_tick",
                                          "ntp_tick", "tft_tick", "_diag",
                                          "_set_freq")))
    gl._rcv.read_uart = _lw_rec("read_uart")
    gl._rcv.gps_check = _lw_rec("gps_check", True)
    gl.time.sleep_ms = _lw_sleep
    gl.STATUS = gl.DIAG = 20             # due in the second pass
    gl._boot_ok_done = True
    gl._tick_bug.clear()
    gl._wdt = None
    _lw_t0 = _clock[0]
    try:
        gl._loop()
    except KeyboardInterrupt:
        pass
finally:
    for k_, v_ in _lw_saved[0].items():
        setattr(_own(gl, k_), k_, v_)
    (gl._rcv.read_uart, gl._rcv.gps_check, gl.time.sleep_ms, gl._wdt,
     gl.STATUS, gl.DIAG, gl._boot_ok_done) = _lw_saved[1:]


def _lw_pass(t):
    return ["read_uart", ("gps_check", t), "log_tick", "wifi_tick",
            ("keepalive_tick", t), ("ntp_tick", t), "upload_tick", "web_tick",
            ("ota_tick", t), ("tft_tick", t)]


_lw_want = (_lw_pass(_lw_t0) + ["sleep"] + _lw_pass(_lw_t0 + 20)
            + ["_status", ("_set_freq", gl.CPU_MHZ), ("_diag", _lw_t0 + 20),
               "sleep"])
check("LOOP-WIRING: a _loop pass calls the UART read, gps_check, log, WiFi, "
      "keep-alive, NTP (before the upload: the board clock for TLS), upload, page, OTA "
      "and display ticks in order (with "
      "this pass's ticks), then the due status line, the CPU clock and the "
      "diag line",
      _lw_ev == _lw_want, repr(_lw_ev))

# LOOP-WRAP: the loop started 3 s before ticks_ms wraps at 2**30 (12.4 days
# after boot): every deadline and timer that is a tick Mark still ends on
# time after the wrap. The default fake ticks_diff (a - b) never wraps, so
# these lines never ran across one: the status and diag timers, the WiFi
# connect timeout, the upload deadline (_upload_wait, _waiting), the page's
# request deadline, the POST guard, the Ctrl-C keep-alive limit, a tick's
# TICK_PAUSE (_age), the receiver's settle minute and its GSV window
_lp_w = 1 << 30
_lp_saved = (time.ticks_diff, time.ticks_add, time.ticks_ms, list(_gck._up),
             _clock[0], {k_: getattr(_own(gl, k_), k_) for k_ in _lw_names},
             gl._rcv.read_uart, gl._rcv.gps_check, gl.time.sleep_ms, gl._wdt,
             gl.STATUS, gl.DIAG, gl._boot_ok_done, gl._wf._wifi_failed,
             gl.KEEPALIVE_MAX, gl._keep, gl._keep_from, gl._running,
             gl._rcv.UC_SETTLE, dict(gl._guard), gl._web_end[0],
             dict(gl._rcv._uc_sv),
             {k_: gl.up[k_] for k_ in ("state", "next_at", "hold")},
             {k_: gl._rcv.st.get(k_) for k_ in ("settled", "fix_first", "speed")},
             gl.pending)
_lp = {"status": [], "diag": [], "fail": [], "wait": [], "waiting": [], "held": [],
       "web": [], "close": [], "deinit": [], "ntp": [], "settled": [],
       "gsv": [], "fed": []}


class _LpW(object):
    def status(self, *a):
        return gl.network.STAT_CONNECTING


class _LpSock(object):
    def close(self):
        _lp["close"].append(_lp_off())


class _LpConn(object):
    def settimeout(self, t):
        pass


class _LpTimer(object):
    def deinit(self):
        _lp["deinit"].append(_lp_off())


def _lp_off():
    return (_clock[0] - _lp_t0) % _lp_w


def _lp_wifi():
    if not _lp["fail"]:
        gl._wf._wifi_poll(_lp_cw)


def _lp_up():
    now = time.ticks_ms()
    _lp["wait"].append((_lp_off(), gl._wf._upload_wait(now)))
    _lp["waiting"].append((_lp_off(), gl._waiting(now, gl.up["next_at"],
                                                  gl.UP_WAIT_MAX)))
    gl.up["state"] = "idle"              # (every waiting track held back)
    _lp["held"].append((_lp_off(), gl._wf._upload_wait(now)))
    gl.up["state"] = "err 503"


def _lp_web():
    try:
        gl._web_left(_LpConn())
    except OSError:
        _lp["web"].append(_lp_off())
    _lp["gsv"].append((_lp_off(), gl._rcv._uc_gsv_skip()))


def _lp_ntp(now):
    _lp["ntp"].append(_lp_off())
    if len(_lp["ntp"]) == 1:
        raise ValueError("before the wrap")   # paused TICK_PAUSE


def _lp_keep(now):
    if gl._keep is not None:
        gl._keep_cb(None)


def _lp_ota(now):
    if not gl._rcv.unsettled(now) and not _lp["settled"]:
        _lp["settled"].append(_lp_off())


def _lp_sleep(ms):
    _clock[0] += ms
    fed = gl._wdt.fed
    gl._guard_cb(None)                   # (its timer: a second; here a pass)
    if gl._guard["until"] is not None and gl._wdt.fed > fed:
        _lp["fed"].append(_lp_off())
    if _lp_off() >= 15000:
        raise KeyboardInterrupt


_lp_cw = _LpW()
try:
    time.ticks_diff = lambda a, b: (a - b + (_lp_w >> 1)) % _lp_w - (_lp_w >> 1)
    time.ticks_add = lambda a, b: (a + b) % _lp_w
    time.ticks_ms = lambda: _clock[0] % _lp_w
    _clock[0] = _lp_w - 3000
    _lp_t0 = _clock[0]
    _gck._up[:] = [0, None, 0]
    gl._stamp()
    for k_ in _lw_names:
        setattr(_own(gl, k_), k_, _lw_rec(k_, k_ in ("keepalive_tick", "ota_tick",
                                          "ntp_tick", "tft_tick", "_diag",
                                          "_set_freq")))
    gl._status = lambda: _lp["status"].append(_lp_off())
    gl._diag = lambda now: _lp["diag"].append(_lp_off())
    gl._wf.wifi_tick, gl.upload_tick, gl.web_tick = _lp_wifi, _lp_up, _lp_web
    gl.ntp_tick, gl._wf.keepalive_tick, gl.ota_tick = _lp_ntp, _lp_keep, _lp_ota
    gl._rcv.read_uart = lambda *a: None
    gl._rcv.gps_check = lambda now: None
    gl.time.sleep_ms = _lp_sleep
    gl.STATUS, gl.DIAG = 4000, 5000
    gl._boot_ok_done = True
    gl._tick_bug.clear()
    gl._wdt = None
    gl._wf.wifi_reset()
    gl._wf.wifi.update(state="connecting", try_at=None, prev_status=None)
    gl._wf._wifi_failed = lambda w, s, el: _lp["fail"].append((_lp_off(), el))
    now_ = time.ticks_ms()
    gl.up["state"], gl.up["next_at"] = "err 503", time.ticks_add(now_, 6000)
    gl.up["hold"] = {"t.trb": time.ticks_add(now_, 6500)}
    gl.pending = lambda: ["t.trb"]
    gl._web_end[0] = time.ticks_add(now_, 5000)
    gl._guard.update(until=time.ticks_add(now_, 7000), sock=_LpSock())
    gl.KEEPALIVE_MAX, gl._keep_from, gl._keep = 8000, now_, _LpTimer()
    gl._running = False
    gl._rcv.UC_SETTLE = 6000
    gl._rcv.st.update(settled=False, fix_first=now_, speed=0)
    gl._rcv._uc_sv["until"] = time.ticks_add(now_, 4000)
    try:
        gl._loop()
        _lp_r = "returned"
    except KeyboardInterrupt:
        _lp_r = "ki"
finally:
    (time.ticks_diff, time.ticks_add, time.ticks_ms, _lp_up_s, _clock[0],
     _lp_fns, gl._rcv.read_uart, gl._rcv.gps_check, gl.time.sleep_ms, gl._wdt,
     gl.STATUS, gl.DIAG, gl._boot_ok_done, gl._wf._wifi_failed, gl.KEEPALIVE_MAX,
     gl._keep, gl._keep_from, gl._running, gl._rcv.UC_SETTLE, _lp_g,
     gl._web_end[0], _lp_sv, _lp_upd, _lp_std, gl.pending) = _lp_saved
    _gck._up[:] = _lp_up_s
    for k_, v_ in _lp_fns.items():
        setattr(_own(gl, k_), k_, v_)
    gl._guard.clear()
    gl._guard.update(_lp_g)
    gl._rcv._uc_sv.clear()
    gl._rcv._uc_sv.update(_lp_sv)
    gl.up.update(_lp_upd)
    gl._rcv.st.update(_lp_std)
    gl._tick_bug.clear()
    getattr(gl, "_tick_errs", {}).clear()
    gl._bugs.clear()
    gl._wf.wifi_reset()


def _lp_first(k, v):
    """Offset of the first pass whose result was v (None: none)."""
    return next((o for o, r in _lp[k] if r == v), None)


def _lp_until(k, v, end):
    """Every result before end was v."""
    return all(r == v for o, r in _lp[k] if o < end)


check("LOOP-WRAP: the status and diag lines are due 4 / 5 s on, after the "
      "2**30 ticks wrap 3 s into the loop",
      _lp_r == "ki" and _lp["status"] == [4000, 8000, 12000]
      and _lp["diag"] == [5000, 10000], repr((_lp_r, _lp["status"],
                                              _lp["diag"])))
check("LOOP-WRAP: the WiFi connect timeout (12 s), the upload deadline "
      "(6 s: _upload_wait, _waiting), a held track's (6.5 s) and the page's "
      "request deadline (5 s) end on time across the wrap, not at once and "
      "not never",
      _lp["fail"] == [(gl.CONNECT_TIMEOUT, gl.CONNECT_TIMEOUT)]
      and _lp_first("wait", 0) == 6000 and _lp_until("wait", 6000, 20)
      and all(0 < r <= 6000 for o, r in _lp["wait"] if o < 6000)
      and _lp_first("waiting", False) == 6000
      and _lp_until("waiting", True, 6000)
      and _lp_first("held", 0) == 6500
      and all(0 < r <= 6500 for o, r in _lp["held"] if o < 6500)
      and (_lp["web"] or [None])[0] == 5000,
      repr((_lp["fail"], _lp["wait"][:2], _lp_first("wait", 0),
            _lp_first("waiting", False), _lp["web"][:1])))
check("LOOP-WRAP: the POST guard feeds the WDT and closes the socket at its "
      "7 s deadline, the Ctrl-C keep-alive stops after KEEPALIVE_MAX, across "
      "the wrap",
      _lp["close"] == [7000] and _lp["fed"][:1] == [20]
      and _lp["fed"][-1] == 6980 and _lp["deinit"] == [8020],
      repr((_lp["close"], _lp["fed"][:1], _lp["fed"][-1:], _lp["deinit"])))
check("LOOP-WRAP: a tick that raised 3 s before the wrap sits out "
      "TICK_PAUSE, the receiver's settle minute (6 s here) and its GSV "
      "window (4 s) end on time after it",
      _lp["ntp"][:2] == [0, gl.TICK_PAUSE] and _lp["settled"] == [6000]
      and _lp_first("gsv", False) == 4000 and _lp_until("gsv", True, 4000),
      repr((_lp["ntp"][:2], _lp["settled"], _lp_first("gsv", False))))
# HIST-ERR: a day history write error (log["herr"]) goes to the diag log, the
# first at once, then one per WERR_EVERY, and status.json has the count: it
# was shown nowhere, and a bug in the copy (it takes any error) only printed
gl.log_reset()
diag_clear()
gi_saved = (gl._track_lines, gl.HIST_DAYS)
gl.HIST_DAYS = 7
gl._track_lines = lambda *a: (_ for _ in ()).throw(TypeError("hist bug"))
gi_n = []
try:
    for r in range(3):
        if r == 2:
            _clock[0] += gl.WERR_EVERY
        gl._hist_batch(gi_tr, 0, 1, 0)
        gi_n.append(len([x for x in diag_lines()
                         if x.startswith("track hist error")]))
finally:
    gl._track_lines, gl.HIST_DAYS = gi_saved
gi_rows = dict(gl._web_rows())
check("HIST-ERR: the first day history write error goes to the diag log with "
      "the error, then one per 10 min; status.json has hist_errs",
      gi_n == [1, 1, 2] and gl.log["herr"] == 3 and gi_rows.get("hist_errs") == 3
      and any("hist bug" in x for x in diag_lines()),
      repr((gi_n, gl.log["herr"], gi_rows.get("hist_errs"), diag_lines()[-2:])))
gl.log_reset()
diag_clear()
# WEB-JSON-TAIL: an error after the 200 (reading the diag tail, a
# satellite) still cut the JSON (the page: OFFLINE). The parts after the
# rows end the JSON instead, the error counted
wj_saved = gl._web_diag


def _wj_diag():
    yield "first line"
    raise OSError(5)


gl._web_diag = _wj_diag
try:
    wj_text = "".join(gl._web_json_parts(gl._web_rows(), gl._sv_list(),
                                         True))
    try:
        wj = json.loads(wj_text)
        wj_ok = (wj["diag"] == ["first line"] and "satellites" in wj)
    except ValueError as e:
        wj_ok = repr(e)
finally:
    gl._web_diag = wj_saved
check("WEB-JSON-TAIL: an error while streaming the diag lines still ends "
      "a valid JSON", wj_ok is True, repr((wj_ok, wj_text[-120:])))
(gl.DIAG, gl.DIAG_FILE, gl.DIAG_OLD, gl._web_rows, gl.WEB_PAGE) = _wr_saved
shutil.rmtree(_wr_dir, ignore_errors=True)

# WEB-MEMERR: no RAM while building status.json (the rows, the diag tail,
# the satellites) is no bug: it was booked as one ("Caught bug" on the page
# for a day, web_errs up); it goes to web_tick, which drops the client
_me_saved = (gl._web_rows, gl._web_diag, gl._sv_list, gl._web_errs[0],
             list(gl._bugs))
_me_calls = []


def _me_raise(*a):
    raise MemoryError("memory allocation failed")


def _me_diag():
    _me_calls.append(1)
    return ["a line"]


class _MeSv(object):
    def __iter__(self):
        raise MemoryError("memory allocation failed")


def _me_try(f):
    try:
        f()
        return "no raise"
    except MemoryError:
        return "MemoryError"
    except Exception as e:
        return repr(e)[:60]


_me_res = []
try:
    gl._web_rows = _me_raise
    _me_res.append(_me_try(lambda: gl._web_status(_DConn())))
    gl._web_rows = _me_saved[0]
    gl._web_diag = _me_raise
    _me_res.append(_me_try(lambda: "".join(gl._web_json_parts([], [], True))))
    gl._web_diag = _me_diag
    _me_res.append(_me_try(lambda: "".join(gl._web_json_parts([], _MeSv()))))
    "".join(gl._web_json_parts([], []))  # (no diag asked: none read)
    _me_res.append((gl._web_errs[0] - _me_saved[3],
                    [b for b in gl._bugs if b not in _me_saved[4]],
                    len(_me_calls)))
finally:
    gl._web_rows, gl._web_diag, gl._sv_list = _me_saved[:3]
check("WEB-MEMERR: a MemoryError building status.json (its rows, the diag "
      "tail, the satellites) goes up to web_tick, not booked as a web bug; "
      "without ?diag the diag log is not read",
      _me_res == ["MemoryError", "MemoryError", "MemoryError", (0, [], 0)],
      repr(_me_res))

# SV-STALE: the satellite list two SV_POLL old is none for the page (as
# sv_used): a silent receiver's last list showed in the Sky box as live
_sv_saved = (gl.st["svs"], gl.st["svs_at"])
try:
    gl.st["svs"] = [(16, 26, 0, 90, True, False, 0, 26, 21)]
    _sv_now = gl.time.ticks_ms()
    gl.st["svs_at"] = gl.time.ticks_add(_sv_now, -(2 * gl._rcv.SV_POLL - 5000))
    _sv_res = [len(gl._sv_list())]
    gl.st["svs_at"] = gl.time.ticks_add(_sv_now, -2 * gl._rcv.SV_POLL)
    _sv_res += [gl._sv_list(), json.loads(_web_json())["satellites"]]
finally:
    gl.st["svs"], gl.st["svs_at"] = _sv_saved
check("SV-STALE: a satellite list under 2 SV_POLL old is listed, one older "
      "is none (the page's empty state, not a stale sky shown as live)",
      _sv_res == [1, [], []], repr(_sv_res))

# CLOCK-STAMP: a Stamp is whole seconds of uptime that do not wrap: 13 days of
# 30 s steps on a 2**30 ms clock (12.4 days), a Stamp of day 0 is 13 days old
_cs_w = 1 << 30
_cs_save = (time.ticks_diff, time.ticks_add, time.ticks_ms, list(_gck._up), _clock[0])
time.ticks_diff = lambda a, b: (a - b + (_cs_w >> 1)) % _cs_w - (_cs_w >> 1)
time.ticks_add = lambda a, b: (a + b) % _cs_w
time.ticks_ms = lambda: _clock[0]
try:
    _gck._up[:] = [0, None, 0]
    _clock[0] = 5000
    _cs0 = _gck.stamp()
    _cs_ages, _cs_rec = [], []
    for _n in range(1, 13 * 86400 // 30 + 1):
        _clock[0] = (5000 + _n * 30000) % _cs_w
        if _n % 2880 == 0:               # once a day
            _cs_ages.append(_gck.age_s(_cs0) // 86400)
    _cs_rec = (_gck.recent_s(_cs0, 12 * 86400), _gck.recent_s(_cs0, 14 * 86400))
    _cs_e = [gl._diag_write]
    _cs_said = []
    gl._diag_write = _cs_said.append
    gl.log["err_at"] = None
    gl._werr("t")                        # the first error goes to the diag
    _clock[0] += 1000
    gl._werr("t")                        # one second later: not again
    _clock[0] += gl.WERR_EVERY + 1000
    gl._werr("t")                        # WERR_EVERY later: again
    _cs_werr = len(_cs_said)
    # a Stamp of a first error, then 13 days of running: the next goes out
    _cs_said[:] = []
    gl.log["err_at"] = _gck.stamp()
    for _n in range(1, 13 * 86400 // 30 + 1):
        _clock[0] = (_clock[0] + 30000) % _cs_w
        _gck.stamp()
    gl._werr("t")
    _cs_after = len(_cs_said)
finally:
    gl._diag_write = _cs_e[0]
    time.ticks_diff, time.ticks_add, time.ticks_ms, _cs_up, _clock[0] = _cs_save
    _gck._up[:] = _cs_up
check("CLOCK-STAMP: a Stamp is 1..13 days old, day by day, across the 12.4-day ticks "
      "wrap; recent_s says 12 d no, 14 d yes; None is NEVER and never recent",
      _cs_ages == list(range(1, 14)) and _cs_rec == (False, True)
      and _gck.age_s(None) == _gck.NEVER and not _gck.recent_s(None, 1 << 28),
      repr((_cs_ages, _cs_rec)))
check("CLOCK-STAMP: _werr (log['err_at'] a Stamp) logs the first error, holds the next "
      "for WERR_EVERY, and after 13 days on the wrapping clock logs again",
      _cs_werr == 2 and _cs_after == 1, repr((_cs_werr, _cs_after)))

# CLOCK-STAMP-WEB: wifi down_at is a Stamp: 12.4 days and 10 min after a drop
# (a tick Mark read that as 10 min: the page searched again for WEB_SEARCH)
# the drop is long over
_cw_save = (time.ticks_diff, time.ticks_add, time.ticks_ms, list(_gck._up), _clock[0],
            gl.WEB, gl.WEB_AWAY)
time.ticks_diff = lambda a, b: (a - b + (_cs_w >> 1)) % _cs_w - (_cs_w >> 1)
time.ticks_add = lambda a, b: (a + b) % _cs_w
time.ticks_ms = lambda: _clock[0]
try:
    _gck._up[:] = [0, None, 0]
    _clock[0] = 5000
    gl._wf.wifi_reset()
    gl.WEB, gl.WEB_AWAY = True, True
    gl._wf.wifi.update(down_home=False, down_at=_gck.stamp())
    _cw_fresh = gl._wf._web_search(_clock[0])
    _cw_end = 5000 + _cs_w + 600000      # 12.4 days and 10 min later
    _t = 5000
    while _t < _cw_end:
        _t = min(_t + 30000, _cw_end)
        _clock[0] = _t % _cs_w
        _gck.stamp()
    _cw_stale = gl._wf._web_search(_clock[0])
finally:
    (time.ticks_diff, time.ticks_add, time.ticks_ms, _cw_up, _clock[0],
     gl.WEB, gl.WEB_AWAY) = _cw_save
    _gck._up[:] = _cw_up
    gl._wf.wifi_reset()
check("CLOCK-STAMP-WEB: a fresh drop searches for the page; 12.4 days and 10 min later "
      "it does not (a tick mark read that as 10 min)",
      _cw_fresh is True and _cw_stale is False, repr((_cw_fresh, _cw_stale)))

# CLOCK-STAMP-STAY: the stay's last_at is a Stamp: lines held back for a stay
# window are let go HOLD_RELEASE after the last usable fix, also when that fix
# was 12.4 days and a minute ago (a tick Mark read that as a minute: held on)
_ch_save = (time.ticks_diff, time.ticks_add, time.ticks_ms, list(_gck._up), _clock[0])
time.ticks_diff = lambda a, b: (a - b + (_cs_w >> 1)) % _cs_w - (_cs_w >> 1)
time.ticks_add = lambda a, b: (a + b) % _cs_w
time.ticks_ms = lambda: _clock[0]
try:
    _gck._up[:] = [0, None, 0]
    _clock[0] = 5000
    gl.log_reset()
    _ch = gl.log["still"]
    _ch.update(last_at=_gck.stamp(), hold_tc="20261110T120000Z")
    _clock[0] = 65000                     # a minute on
    _ch_fresh = gl._still_hold()
    _t = 65000
    _ch_end = 65000 + _cs_w
    while _t < _ch_end:
        _t = min(_t + 30000, _ch_end)
        _clock[0] = _t % _cs_w
        _gck.stamp()
    _ch_stale = gl._still_hold()
finally:
    time.ticks_diff, time.ticks_add, time.ticks_ms, _ch_up, _clock[0] = _ch_save
    _gck._up[:] = _ch_up
    gl.log_reset()
check("CLOCK-STAMP-STAY: a minute after the last usable fix the stay window still "
      "holds its lines; 12.4 days and a minute after, they are let go",
      _ch_fresh == "20261110T120000Z" and _ch_stale is None, repr((_ch_fresh, _ch_stale)))

# CLOCK-STAMP-WIFI: a blank AP blamed for a failed hidden-home try is skipped
# for BLANK_BAD_HOLD, and 12.4 days and a minute later it is not (a tick Mark
# read that as a minute: our own router shut out for another hour)
_cb_save = (time.ticks_diff, time.ticks_add, time.ticks_ms, list(_gck._up), _clock[0])
time.ticks_diff = lambda a, b: (a - b + (_cs_w >> 1)) % _cs_w - (_cs_w >> 1)
time.ticks_add = lambda a, b: (a + b) % _cs_w
time.ticks_ms = lambda: _clock[0]
try:
    _gck._up[:] = [0, None, 0]
    _clock[0] = 5000
    gl._wf.wifi_reset()
    gl._wf.wifi["blank_bad"] = [(b"\x02" * 6, _gck.stamp())]
    gl._wf.wifi["failed"][b"home"] = _gck.stamp()
    _clock[0] = 65000                     # a minute on
    _cb_fresh = (gl._wf._blank_bad(b"\x02" * 6),
                 gl._recent_s(gl._wf.wifi["failed"][b"home"], gl.FAIL_HOLD // 1000))
    _t, _cb_end = 65000, 65000 + _cs_w
    while _t < _cb_end:
        _t = min(_t + 30000, _cb_end)
        _clock[0] = _t % _cs_w
        _gck.stamp()
    _cb_stale = (gl._wf._blank_bad(b"\x02" * 6),
                 gl._recent_s(gl._wf.wifi["failed"][b"home"], gl.FAIL_HOLD // 1000))
finally:
    time.ticks_diff, time.ticks_add, time.ticks_ms, _cb_up, _clock[0] = _cb_save
    _gck._up[:] = _cb_up
    gl._wf.wifi_reset()
check("CLOCK-STAMP-WIFI: a minute after a failed try the blank AP is skipped and the "
      "network demoted; 12.4 days and a minute later neither",
      _cb_fresh == (True, True) and _cb_stale == (False, False),
      repr((_cb_fresh, _cb_stale)))

# CLOCK-STAMP-OTA: the update check's last time is a Stamp: a check a minute
# ago holds the next one back for OTA_CHECK, one 12.4 days and a minute ago does
# not (a tick Mark read that as a minute)
_co_save = (time.ticks_diff, time.ticks_add, time.ticks_ms, list(_gck._up), _clock[0],
            gl.OTA_URL, gl.esp32, gl._ota_check)
time.ticks_diff = lambda a, b: (a - b + (_cs_w >> 1)) % _cs_w - (_cs_w >> 1)
time.ticks_add = lambda a, b: (a + b) % _cs_w
time.ticks_ms = lambda: _clock[0]
_co_calls = []
try:
    _gck._up[:] = [0, None, 0]
    _clock[0] = 5000
    gl._wf.wifi_reset()
    gl.log_reset()
    gl.up_reset()
    gl._wf.wifi.update(state="connected", home=True)
    gl.OTA_URL, gl.esp32 = "https://ota.example.com/s3", object()
    gl._ota_check = lambda: _co_calls.append(_clock[0])
    gl.ota.update(at=_gck.stamp(), pend=None, held_at=None)
    _clock[0] = 65000                     # a minute on
    gl.ota_tick(_clock[0])
    _co_fresh = len(_co_calls)
    _t, _co_end = 65000, 65000 + _cs_w
    while _t < _co_end:
        _t = min(_t + 30000, _co_end)
        _clock[0] = _t % _cs_w
        _gck.stamp()
    gl.ota_tick(_clock[0])
    _co_stale = len(_co_calls)
finally:
    (time.ticks_diff, time.ticks_add, time.ticks_ms, _co_up, _clock[0],
     gl.OTA_URL, gl.esp32, gl._ota_check) = _co_save
    _gck._up[:] = _co_up
    gl.ota.update(at=None, held_at=None)
    gl._wf.wifi_reset()
    gl.up_reset()
check("CLOCK-STAMP-OTA: a minute after an update check none is due; 12.4 days and a "
      "minute after, one is",
      _co_fresh == 0 and _co_stale == 1, repr((_co_fresh, _co_stale)))

# CLOCK-ANCHOR: an Anchor (UTC seconds, Stamp) runs on with the uptime
_ca_s = _gck.stamp()
check("CLOCK-ANCHOR: utc_s of an Anchor is its time plus its Stamp's age; None without one",
      _gck.utc_s(None) is None and _gck.utc_s((1000, _ca_s - 5)) == 1005
      and _gck.utc_s((1000, _ca_s)) == 1000, "")

# RX-DRAIN: queued seconds come out of the Receiver as Fixes, oldest first and
# only those not seen; st stays the latest second while each one is sampled
# (it was swapped to each queued one and back, and left on an old one when a
# sample raised)
_rd = gl._rcv
check("RX-DRAIN: a Fix's field indexes are _SNAP's order",
      [_rd._SNAP[i] for i in (_rd.F_SEQ, _rd.F_LAT, _rd.F_LON, _rd.F_ALT, _rd.F_HDOP,
                              _rd.F_HDOP_AT, _rd.F_STD, _rd.F_STD_AT, _rd.F_POS_AT,
                              _rd.F_TIME, _rd.F_DATE, _rd.F_VALID, _rd.F_EPOCHS,
                              _rd.F_FIXTYPE)]
      == list(_rd._SNAP), "")
_rd.reset()
gl.log_reset()
_rd_q = []
for _k in range(1, 5):
    gl.st.update(seq=_k, lat=47.5 + _k * 0.001, lon=19.0, alt=100.0, hdop=1.0,
                 hdop_at=_clock[0], std=None, std_at=None, pos_at=_clock[0] + _k,
                 time="12:00:%02d" % _k, date="2026-11-10", valid=True, epochs=5)
    _rd_q.append(_rd._snap())
gl.st["q"] = list(_rd_q)
gl.log["seq"] = 1                        # the first was sampled already
_rd_seen, _rd_saved = [], gl._sample
gl._sample = lambda now, fx=None: _rd_seen.append((now, fx[_rd.F_SEQ], gl.st["seq"],
                                                  gl.st["lat"], fx[_rd.F_LAT]))
try:
    gl._drain_q()
finally:
    gl._sample = _rd_saved
_rd_left = (gl.st["q"], gl.log["seq"])
check("RX-DRAIN: seconds 2-4 sampled in order as their own Fix at their ticks, st the "
      "latest (seq 4) all the while, the queue emptied",
      [x[1] for x in _rd_seen] == [2, 3, 4]
      and [x[0] for x in _rd_seen] == [_clock[0] + 2, _clock[0] + 3, _clock[0] + 4]
      and all(x[2] == 4 and x[3] == _rd_q[3][_rd.F_LAT] for x in _rd_seen)
      and [x[4] for x in _rd_seen] == [q[_rd.F_LAT] for q in _rd_q[1:]]
      and _rd_left == ([], 4), repr((_rd_seen, _rd_left)))
# a second published while one is sampled (read_uart() under _sample: the WiFi
# scan of _home_veto) is sampled on the next pass: log["seq"] went to st["seq"]
# after the loop and marked it seen
gl.st["q"] = list(_rd_q[:2])
gl.st["seq"], gl.log["seq"] = 2, 0
_rd_seen = []
def _rd_pub(now, fx=None):
    _rd_seen.append(fx[_rd.F_SEQ])
    if fx[_rd.F_SEQ] == 1:
        gl.st["q"] = gl.st["q"] + [_rd_q[2]]
        gl.st["seq"] = 3
gl._sample = _rd_pub
try:
    gl._drain_q()
    _rd_mid = list(_rd_seen)
    gl._drain_q()
finally:
    gl._sample = _rd_saved
check("RX-DRAIN: a second published while an earlier one is sampled is sampled on the "
      "next pass, not marked seen",
      _rd_mid == [1, 2] and _rd_seen == [1, 2, 3] and gl.log["seq"] == 3,
      repr((_rd_mid, _rd_seen, gl.log["seq"])))
gl.st["q"] = list(_rd_q)
gl.st["seq"] = 4
gl.log["seq"] = 0
def _rd_boom(now, fx=None):
    raise MemoryError("memory allocation failed")
gl._sample = _rd_boom
try:
    try:
        gl._drain_q()
        _rd_raised = False
    except MemoryError:
        _rd_raised = True
finally:
    gl._sample = _rd_saved
check("RX-DRAIN: a sample that raises leaves st on the latest second, not a queued one",
      _rd_raised and gl.st["seq"] == 4 and gl.st["time"] == "12:00:04"
      and gl.st["lat"] == _rd_q[3][_rd.F_LAT], repr((gl.st["seq"], gl.st["time"])))
_rd.reset()
gl.log_reset()

# RX-FIXTYPE: a queued Fix's altitude is judged by its own fix type (GSA's when
# it was published), not by st's now: a 3D second queued behind a POST lost
# its altitude once a 2D one came, a 2D one got one after a 3D
_rd.reset()
gl.st.update(seq=1, lat=47.5, lon=19.0, alt=100.0, hdop=1.0, hdop_at=_clock[0],
             std=None, std_at=None, pos_at=_clock[0], time="12:00:01",
             date="2026-11-10", valid=True, epochs=5, fixtype=3, dim=3)
_ft3 = _rd._snap()
gl.st.update(seq=2, fixtype=2, dim=2)
_ft2 = _rd._snap()
_ft_e3 = gl._fields(_clock[0], _ft3)[0]
gl.st["fixtype"] = gl.st["dim"] = 3
_ft_e2 = gl._fields(_clock[0], _ft2)[0]
check("RX-FIXTYPE: a queued Fix's elevation by its own fix type, not st's now",
      _ft_e3 == "100.0" and _ft_e2 == "", repr((_ft_e3, _ft_e2)))
_rd.reset()

# RX-TTFF: the time to the first fix is a Stamp difference: from a whole-boot
# Mark it read negative after 6.2 days (ticks_ms wraps at 2**30)
_tt_saved = (time.ticks_diff, time.ticks_add, _clock[0], list(_gck._up))
time.ticks_diff = lambda a, b: ((a - b + TPW // 2) & (TPW - 1)) - TPW // 2
time.ticks_add = lambda a, b: (a + b) & (TPW - 1)
try:
    _clock[0] &= TPW - 1
    _gck.stamp()
    _rd.reset()
    for _k in range(7):                  # a week without a fix
        _clock[0] = (_clock[0] + 86400000) & (TPW - 1)
        _gck.stamp()
    _rd.handle(rv_nmea("GPGGA,120000.00,4730.000,N,01900.000,E,1,08,1.0,"
                       "100.0,M,40.0,M,,"))
    _rd.handle(rv_nmea("GPRMC,120001.00,V,,,,,,,171026,,,N"))
    _tt = gl.st["ttff"]
finally:
    time.ticks_diff, time.ticks_add, _clock[0] = _tt_saved[:3]
    _gck._up[:] = _tt_saved[3]
_rd.reset()
check("RX-TTFF: a first fix a week after boot has a TTFF of a week, not a "
      "negative one", _tt == 7 * 86400, repr(_tt))

# RX-STATUS: st is the Receiver's: the logger reads it and never writes into it
# (it set settled and dropped the queue itself)
import ast as _ast
_rw = []
for _n in _ast.walk(_ast.parse(_slurp(os.path.join(ROOT, "gps_logger.py")))):
    _tg = _n.targets if isinstance(_n, _ast.Assign) else (
        [_n.target] if isinstance(_n, (_ast.AugAssign, _ast.AnnAssign)) else [])
    for _t in _tg:
        for _x in _ast.walk(_t):
            if (isinstance(_x, _ast.Subscript) and isinstance(_x.value, _ast.Name)
                    and _x.value.id == "st") or (isinstance(_x, _ast.Name) and _x.id == "st"):
                _rw.append(_n.lineno)
    if (isinstance(_n, _ast.Call) and isinstance(_n.func, _ast.Attribute)
            and isinstance(_n.func.value, _ast.Name) and _n.func.value.id == "st"
            and _n.func.attr in ("update", "pop", "clear", "setdefault", "popitem")):
        _rw.append(_n.lineno)
check("RX-STATUS: gps_logger.py writes nothing into st (only the Receiver does)",
      _rw == [], repr(_rw))

# FW-RECIPE: tools/firmware.py is the one recipe for build_firmware.sh and
# deploy.sh: the manifest string it signs is the one the board checks
# (_ota_signed), and stale() names the first frozen source that differs
_fw_spec = importlib.util.spec_from_file_location("fw_recipe", os.path.join(ROOT, "tools", "firmware.py"))
_fw = importlib.util.module_from_spec(_fw_spec)
_fw_spec.loader.exec_module(_fw)
_fw_ms = [
    {"build": 1793557995, "commit": "abc1234", "size": 1, "sha256": "0" * 64, "url": "m.bin"},
    {"build": 2, "commit": "d", "size": 3, "sha256": "f" * 64, "url": "u", "board": "GPS_LOGGER_S3",
     "files": [{"path": "/web.html.gz", "size": 5, "sha256": "a" * 64, "url": "w.gz"}]},
    {"build": 3, "commit": "e", "size": 4, "sha256": "b" * 64, "url": "v", "board": "X",
     "files": [{"path": "/a", "size": 1, "sha256": "c" * 64, "url": "a"},
               {"path": "/b", "size": 2, "sha256": "d" * 64, "url": "b"}]}]
_fw_sig = [(_fw.signed(m), gl._ota_signed(m).decode()) for m in _fw_ms]
_fw_now = [_fw.digest(names, ROOT) for _, names, _ in _fw.MARKER]
_fw_st = [_fw.stale(_fw_now, ROOT)]
for _i in range(len(_fw_now)):
    _v = list(_fw_now)
    _v[_i] = "0" * 64
    _fw_st.append(_fw.stale(_v, ROOT))
_fw_old = (_fw.stale([_fw_now[0], "-", "", "-"], ROOT), _fw.stale(["-"] + _fw_now[1:], ROOT))
with open(os.path.join(ROOT, "gps_tft.py"), "rb") as f:
    _fw_tft = f.read()
with open(os.path.join(ROOT, "gps_tft_font.py"), "rb") as f:
    _fw_tft += f.read()
check("FW-RECIPE: tools/firmware.py signs what the board's _ota_signed checks; its "
      "marker holds TFT/BOOT/CLOCK/RX/ROUTE/BAT/WIFI; stale() names the first differing source, skips "
      "fields an older marker lacks, a marker without SHA is stale",
      all(a == b for a, b in _fw_sig)
      and _fw.marker_lines(ROOT)[0] == 'TFT = "%s"' % hashlib.sha256(_fw_tft).hexdigest()
      and [x.split(" = ")[0] for x in _fw.marker_lines(ROOT)] == ["TFT", "BOOT", "CLOCK", "RX", "ROUTE",
                                                                     "BAT", "WIFI"]
      and _fw_st == [None, "gps_logger.py", "gps_tft.py / gps_tft_font.py", "gps_boot.py",
                     "gps_clock.py", "gps_receiver.py", "gps_route.py", "gps_battery.py",
                     "gps_wifi.py"]
      and _fw_old == (None, "gps_logger.py"),
      repr((_fw_sig, _fw_st, _fw_old)))

# MEM-RULE: every memory reboot goes through one rule (_reboot_for_memory): not
# with an OTA image pending, not again within LOWIDF_REBOOT_GAP, the upload's
# reasons at home only; TLS and low-heap reboot only past their own counts
_mr_save = (gl._mem_reboot, gl._mem_reboot_soon, gl._wf.at_home, gl.ota["pend"], gl.up.get("enomem"))
_mr_reb, _mr_soon, _mr_home = [], [False], [True]
gl._mem_reboot = _mr_reb.append
gl._mem_reboot_soon = lambda: _mr_soon[0]
gl._wf.at_home = lambda: _mr_home[0]
_mr = []
try:
    def _mr_case(home, pend, soon, home_rule=True):
        _mr_home[0], _mr_soon[0] = home, soon
        gl.ota["pend"] = 123 if pend else None
        del _mr_reb[:]
        r = gl._reboot_for_memory("x", home=home_rule)
        return r, list(_mr_reb)
    _mr.append(_mr_case(True, False, False))          # at home: reboots
    _mr.append(_mr_case(False, False, False))         # away, an upload reason: no
    _mr.append(_mr_case(False, False, False, False))  # away, a tick's: yes
    _mr.append(_mr_case(True, True, False))           # an OTA image pending: no
    _mr.append(_mr_case(True, True, False, False))
    _mr.append(_mr_case(True, False, True))           # one a short while ago: no
    _mr_home[0], _mr_soon[0], gl.ota["pend"] = True, False, None
    gl.up["enomem"] = gl.TLS_REBOOT_N - 1
    del _mr_reb[:]
    _mr.append((gl._tls_reboot(), list(_mr_reb)))     # under TLS_REBOOT_N: no
    gl.up["enomem"] = gl.TLS_REBOOT_N
    _mr.append((gl._tls_reboot(), list(_mr_reb)))
    del _mr_reb[:]
    _mr.append((gl._low_reboot("idf %d KB", 20, gl.LOWIDF_WAIT - 1), list(_mr_reb)))
    _mr.append((gl._low_reboot("idf %d KB", 20, gl.LOWIDF_WAIT), list(_mr_reb)))
finally:
    (gl._mem_reboot, gl._mem_reboot_soon, gl._wf.at_home, gl.ota["pend"], _mr_e) = _mr_save
    gl.up["enomem"] = _mr_e or 0
_mr_want = [(True, ["x"]), (False, []), (True, ["x"]), (False, []), (False, []), (False, []),
            (False, []), (True, ["tls memory %d" % gl.TLS_REBOOT_N]),
            (False, []), (True, ["low idf 20 KB %d s" % (gl.LOWIDF_WAIT // 1000)])]
check("MEM-RULE: a memory reboot at home, or away for a tick's MemoryError; never with an "
      "OTA image pending or within the gap; TLS from TLS_REBOOT_N, low heap from LOWIDF_WAIT",
      _mr == _mr_want, repr(_mr))

# R2-UPTIME: uptime counts from boot (ticks at import), not from the import
gl = _reload_logger()
gl.uptime_s()                            # (the first call: the ticks count from boot)
check("R2-UPTIME: _up starts at the ticks of the first call (boot), not at 0",
      _gck._up[0] * 1000 + _gck._up[2] == _gck._up[1] and 0 <= _gck._up[2] < 1000,
      repr(list(_gck._up)))

# OTA-RETRY: checks every OTA_CHECK (10 min); a download that failed its
# sha256 is not downloaded again before OTA_RETRY; one diag line per kind
# of error (a server down every 10 min filled the log)
_ota_dir2 = tempfile.mkdtemp()
_or_saved = (gl.esp32, gl.HTTP_GET, gl.OTA_URL, gl.OTA_KEY, gl.FW_BUILD,
             gl.FW_COMMIT, gl.OTA_PENDING, gl.OTA_BAD, gl.machine.reset,
             gl.DIAG, gl.OTA_TRIES, gl.OTA_PAGES)
_ota_dir = _ota_dir2
gl.esp32, gl.HTTP_GET = _FakeEsp32, _ota_get
gl.OTA_URL, gl.OTA_KEY = "http://ota.lan/gps/manifest.json", b"secret"
gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
gl.OTA_PENDING = os.path.join(_ota_dir2, "ota.pending")
gl.OTA_BAD = os.path.join(_ota_dir2, "ota.bad")
gl.OTA_TRIES = os.path.join(_ota_dir2, "ota.tries")
gl.OTA_PAGES = (os.path.join(_ota_dir2, "web.html.gz"),)
gl.OTA_MARK = os.path.join(_ota_dir2, "ota.mark")
gl.OTA_DL = os.path.join(_ota_dir2, "ota.dl")
gl.OTA_SHADOW = (os.path.join(_ota_dir2, "gps_logger.mpy"),)
gl.machine.reset = lambda: _ota_log.append(("reset",))
gl.DIAG = 60000
try:
    _ota_reset()
    gl.log["clock"] = (1000000, gl._stamp())
    gl.ota["failed"] = None
    _serve(_manifest(200), img=_img[:-1] + b"x")
    gl._ota_check()
    w1 = _slots[1].writes
    s1 = gl.ota["state"]
    _clock[0] += gl.OTA_CHECK
    gl._ota_check()
    w2 = _slots[1].writes
    _clock[0] += gl.OTA_RETRY
    _serve(_manifest(200))
    gl._ota_check()
    retried = (_slots[1].writes > w2, list(_ota_log))
    # errors: the same one twice is one diag line, a new one another
    _ota_reset()
    gl.ota.update(last_err=None, failed=None)
    gl._wf.wifi_reset()
    gl.log_reset()
    gl.up_reset()
    gl._wf.wifi.update(state="connected", home=True)
    def _boom():
        raise OSError(113)
    _sc = gl._ota_check
    gl._ota_check = _boom
    try:
        for k in range(3):
            gl.ota["at"] = gl._stamp() - gl.OTA_CHECK // 1000
            gl.ota_tick(_clock[0])
    finally:
        gl._ota_check = _sc
    errs = [l for l in diag_lines() if l.startswith("ota error")]
finally:
    (gl.esp32, gl.HTTP_GET, gl.OTA_URL, gl.OTA_KEY, gl.FW_BUILD,
     gl.FW_COMMIT, gl.OTA_PENDING, gl.OTA_BAD, gl.machine.reset,
     gl.DIAG, gl.OTA_TRIES, gl.OTA_PAGES) = _or_saved
    gl._wf.wifi_reset()
    gl.log_reset()
    diag_clear()
    shutil.rmtree(_ota_dir2, ignore_errors=True)
check("OTA-RETRY: OTA_CHECK is 10 min; a bad download waits OTA_RETRY "
      "before the next try; the same error is one diag line",
      gl.OTA_CHECK == 600000 and s1 == "bad image" and w2 == w1
      and retried == (True, [("boot", "ota_1"), ("reset",)])
      and errs == ["ota error OSError(113)"],
      repr((s1, w1, w2, retried, errs)))

# --- TRKB: binary delta tracks (.trb) ----------------------------------------
# The same text lines, each stored as its difference from the line before:
# the upload JSON, the .bad copy and the day history are the text lines
# byte for byte; a point takes ~2-8 bytes instead of ~46-51.
import random as _rnd
gl._rcv.reset()
_tb_saved = (gl.LOG_DIR, gl.HIST_DIR, gl.UPLOAD_BATCH)
_tb = tempfile.mkdtemp(prefix="trb-")
gl.HIST_DIR = os.path.join(_tb, "hist")


def _tb_drive(n, fmt, seed=1, lat=47.185356, lon=18.426934, step=1,
              gaps=True):
    """n text lines: a 1 Hz drive (fmt 2: older NAV-PVT tracks, ints, acc and
    speed; fmt 1: as _line writes them, NMEA floats and hdop)."""
    r = _rnd.Random(seed)
    out = []
    t = 1793520000 - gl.EPOCH_DAYS * 86400     # 2026-11-01
    li, lo = int(lat * 1e7), int(lon * 1e7)
    ele, hd, spd, head = 120.0, 1.2, 13.0, 0.4
    for i in range(n):
        t += step if r.random() > 0.05 else r.randint(2, 40)
        head += r.uniform(-0.08, 0.08)
        spd = max(0.0, min(36.0, spd + r.uniform(-0.6, 0.6)))
        li += int(spd * 90 * math.cos(head))   # ~1e-7 deg per 1.1 cm
        lo += int(spd * 133 * math.sin(head))
        ele += r.uniform(-0.3, 0.3)
        if r.random() < 0.1:
            hd = round(max(0.6, min(4.0, hd + r.uniform(-0.3, 0.3))), 1)
        tc = gl._stamp_s(t)[1]
        e = "%.1f" % ele if not gaps or r.random() > 0.01 else ""
        if fmt == 2:
            c = _i7(li) + "," + _i7(lo)
            out.append("%s,%s,%d,%s,%s\n" % (c, e, max(1, int(hd * 2)),
                                             "%.1f" % spd, tc))
        else:
            c = "%.6f,%.6f" % (li / 1e7, lo / 1e7)
            out.append("%s,%s,%s,%s\n" % (c, e, "%.1f" % hd, tc))
    return out


def _tb_write(path, lines, per=60, fmt=None):
    """lines through flush() into path, per lines a flush (as the logger
    writes a drive: FLUSH every 60 s). A .trk: the text track of older firmware
    with the same lines (its writer is gone)."""
    gl.log_reset()
    if path.endswith(".trk"):
        with builtins.open(path, "wb") as f:
            f.write(("#TRK2\n" if lines[0].count(",") == 5 else HEADER).encode()
                    + "".join(lines).encode() + gl.FOOTER.encode())
        return
    gl.log["file"] = path
    for i in range(0, len(lines), per):
        gl.log["batch"] = list(lines[i:i + per])
        gl.flush()
    gl.log["file"] = None


def _tb_bodies(path):
    """Every read_batch body of path, offset by offset as the upload goes."""
    out, off, key = [], 0, None
    for _ in range(10000):
        n, ok, size, new_off, eof = gl.read_batch(path, off, key)
        out.append((n, ok, bytes(gl._body[:size])))
        key = gl._rk[0]
        if eof:
            break
        off = new_off
    return out


def _tb_keys(path):
    """The records of a .trb in order: "=" keyframe, "d" delta, "-", "#"."""
    out = []
    with builtins.open(path, "rb") as f:
        gl._rd_open(0)
        while gl._rd_rec(f):
            c = gl._rbuf[gl._rd[1]]
            out.append("d" if c >= 128 else chr(c))
    return "".join(out)


def _tb_raw(path):
    with builtins.open(path, "rb") as f:
        return f.read()


try:
    gl.LOG_DIR = _tb
    sizes = {}
    same = {}
    for fmt in (1, 2):
        lines = _tb_drive(1500, fmt, seed=fmt)
        pt = os.path.join(_tb, "20261101_08000%d.trk" % fmt)
        pb = os.path.join(_tb, "20261101_08000%d.trb" % fmt)
        _tb_write(pt, lines)
        _tb_write(pb, lines)
        raw = _tb_raw(pb)
        sizes[fmt] = (len(raw) - len(gl.HEADERB) - len(gl.FOOTER)) / len(lines)
        dec = list(trk2gpx.trb_lines(raw))
        same[fmt] = (dec[1:-1] == lines, _tb_bodies(pt) == _tb_bodies(pb),
                     gl.count_points() if False else None)
        rs = _tb_keys(pb)
        same[fmt] += (rs.startswith("#=") and rs.endswith("d#"),
                      rs.count("="), os.path.getsize(pt) / len(lines))
        pk = os.path.join(_tb, "20261101_08100%d.trb" % fmt)
        _tb_write(pk, _tb_drive(400, fmt, seed=fmt, gaps=False), per=400)
        same[fmt] += (sum(1 for a_, b_ in zip(lines, lines[1:])
                          if (",," in a_) != (",," in b_)),)
        rk = _tb_keys(pk)[1:-1]
        same[fmt] += (rk == ("=" + "d" * gl.KEY_EVERY) * 6 + "=" + "d" * 9,)
    print("TRKB bytes/point", sizes, "text", same[1][5], same[2][5])
    g_t = trk2gpx.convert(open(pt), "x")
    g_b = trk2gpx.convert(trk2gpx.trb_lines(_tb_raw(pb)), "x")
    _so = sys.stdout
    sys.stdout = io.StringIO()
    try:
        rc_ = trk2gpx.main(["trk2gpx.py", pb])
        g_m = sys.stdout.getvalue()
    finally:
        sys.stdout = _so
    check("TRKB: trk2gpx converts a .trb to the GPX of its .trk",
          g_b == g_t and rc_ == 0 and g_m == g_b.replace(
              "<name>x</name>", "<name>20261101_080002</name>")
          and g_t.count("<trkpt") == 1500, repr((rc_, len(g_b), len(g_t))))
    check("TRKB: a flushed drive decodes to the very text lines (trk2gpx), "
          "TRK1 and TRK2",
          same[1][0] and same[2][0])
    check("TRKB: read_batch sends byte-identical Overland JSON, batch for "
          "batch, as from the .trk",
          same[1][1] and same[2][1])
    check("TRKB: under 10 bytes a point on a 1 Hz drive (TRK1 ~46, TRK2 ~51)",
          sizes[1] < 10 and sizes[2] < 10, repr(sizes))
    check("TRKB: each flush starts with a keyframe, then one every "
          "KEY_EVERY deltas",
          same[1][3] and same[2][3] and same[1][7] and same[2][7]
          and 25 <= same[1][4] <= 25 + same[1][6]
          and 25 <= same[2][4] <= 25 + same[2][6],
          repr((same[1][3:], same[2][3:])))

    # lines no delta can stand for are keyframes, kept as written
    odd = ["47.500000,19.000000,100.0,1.2,20261101T090000Z\n",
           "47.500010,19.000000,-0.0,1.2,20261101T090001Z\n",   # -0.0
           "47.500020,19.000000,05,1.2,20261101T090002Z\n",     # 05
           "47.500030,19.000000,1e3,1.2,20261101T090003Z\n",    # 1e3
           "47.500040,19.000000,100.0,1.2,20261101T090003Z\n",  # same s
           "47.500050,19.000000,100.0,1.2,20261101T090002Z\n",  # back
           "47.50006,19.000000,100.0,1.2,20261101T090005Z\n",   # decimals
           "47.500070,19.000000,,1.2,20261101T090006Z\n",       # no ele
           "47.500080,19.000000,,,20261101T090007Z\n",          # no hdop
           "47.500090,19.000000,,,20261101T090008Z\n",
           "47.500100,19.000000,100.0,1.2,4,20261101T090009Z\n",  # TRK2
           "47.500110,19.000000,100.0,1.2,4,20261101T090010Z\n",
           "-47.500110,-19.000001,-12.5,3,0.0,20261101T090011Z\n",
           "-47.500100,-19.000002,-12.4,3,0.0,20261101T090012Z\n",
           "-0.000001,0.000000,0.0,3,0.0,20261101T090013Z\n",
           "0.000001,-0.000001,0.0,3,0.0,20261101T090014Z\n",
           "47.5,19.0,1.0,2,1.0,20261131T000000Z\n",           # 31 Nov
           "47.5,19.0,1.0,2,1.0,20261130T000000Z\n",
           "47.5,19.0,1.0,2,1.0,20281231T235959Z\n",           # far
           "47.5,19.0,1.0,2,1.0,20290101T000000Z\n",
           "179.999999,179.999999,9999.9,999,99.9,20290101T000001Z\n"]
    po = os.path.join(_tb, "20261101_090000.trb")
    pot = os.path.join(_tb, "20261101_090000.trk")
    _tb_write(po, odd, per=7, fmt=2)
    _tb_write(pot, odd, per=7, fmt=2)
    raw = _tb_raw(po)
    dec = list(trk2gpx.trb_lines(raw))
    nkey = _tb_keys(po).count("=")
    check("TRKB: odd lines (-0.0, 05, 1e3, a second twice or back, other "
          "decimals, empty fields, TRK1/TRK2 mixed, negative, a day that "
          "does not exist) round-trip as keyframes",
          dec[1:-1] == odd and _tb_bodies(po) == _tb_bodies(pot)
          and nkey >= 12, repr((nkey, [(a, b) for a, b in zip(dec[1:-1], odd)
                                      if a != b][:2])))
    rec = [0, 0]
    g = gl._ks
    gl._kb_parse(odd[0].encode(), 0, len(odd[0]) - 1, g)
    chk = (g[0] is not None and g[1] == 47500000 and g[6] == 6
           and g[3] == 1000 and g[8] == 1 and g[11] == 4)
    for bad_ in ("05", "-0", "-0.0", "1.", ".5", "1e3", "+1", "1234567890",
                 "nan", " 1", "1-"):
        ln = ("47.5,19.0,%s,1.2,20261101T090000Z" % bad_).encode()
        gl._kb_parse(ln, 0, len(ln), g)
        rec[0] += g[0] is None
    for ok_ in ("0", "-1", "0.5", "-0.5", "123456789", "-12.34"):
        ln = ("47.5,19.0,%s,1.2,20261101T090000Z" % ok_).encode()
        gl._kb_parse(ln, 0, len(ln), g)
        rec[1] += g[0] is not None
    check("TRKB: only numbers written as they print are deltas (no -0, "
          "leading zero, exponent, over 9 digits)",
          chk and rec == [11, 6], repr((chk, rec)))

    # segment breaks stay "-" lines, before the line recorded after them
    sl = _tb_drive(30, 2, seed=5)
    ps = os.path.join(_tb, "20261101_100000.trb")
    gl.log_reset()
    gl.log["file"] = ps
    gl.log["fmt"] = 2
    gl.log["batch"] = list(sl[:20])
    gl.log["new_seg"] = True
    gl.log["seg_tc"] = [sl[12][-17:-1]]
    gl.flush()
    gl.log["batch"] = list(sl[20:])
    gl.log["new_seg"] = True
    gl.log["seg_tc"] = [sl[20][-17:-1]]
    gl.flush()
    dec = list(trk2gpx.trb_lines(_tb_raw(ps)))
    check("TRKB: segment breaks are '-' lines where the text has them",
          dec[1:-1] == sl[:12] + ["-\n"] + sl[12:20] + ["-\n"] + sl[20:],
          repr(dec[10:16]))

    # the upload: resumed from the .pos (offset and keyframe) after every
    # batch, across a reboot each time; each point up once, in order
    online(_tb)
    gl.LOG_DIR = _tb
    rl = _tb_drive(400, 2, seed=7)
    pr = os.path.join(_tb, "20261101_110000.trb")
    _tb_write(pr, rl)
    left0 = gl.count_points()
    poss = []
    for _ in range(20):
        if not os.path.exists(pr):
            break
        pump()
        if os.path.exists(pr + ".pos"):
            with builtins.open(pr + ".pos") as f:
                poss.append(f.read())
        gl.up_reset()                    # a reboot: the .pos only
        gl.up["url"] = "https://dawarich.example.com"
        gl.up["key"] = "secret-key"
    sent = locations()
    want = []
    for ln in rl:
        f_ = ln[:-1].split(",")
        want.append((round(float(f_[1]), 6), round(float(f_[0]), 6),
                     "%s-%s-%sT%s:%s:%sZ" % (f_[5][0:4], f_[5][4:6],
                                             f_[5][6:8], f_[5][9:11],
                                             f_[5][11:13], f_[5][13:15])))
    got = [(x["geometry"]["coordinates"][0], x["geometry"]["coordinates"][1],
            x["properties"]["timestamp"]) for x in sent]
    check("TRKB: uploaded in batches across reboots from the .pos "
          "'offset keyframe': every point once, in order",
          got == want and left0 == 400 and len(_posts) == 8
          and not os.path.exists(pr) and not os.path.exists(pr + ".pos")
          and all(len(x.split()) == 2 for x in poss),
          repr((len(got), len(want), left0, len(_posts), poss[:2])))

    # a .pos without (or with a wrong) keyframe resends from 0: nothing lost
    for posv in ("%d\n", "%d 3\n", "%d 99999999\n", "%d -2\n"):
        online(_tb)
        gl.LOG_DIR = _tb
        _tb_write(pr, rl[:120])
        n, ok, size, off1, eof = gl.read_batch(pr, 0)
        k1 = gl._rk[0]
        with builtins.open(pr + ".pos", "w") as f:
            f.write(posv % off1 if "%" in posv else posv)
        o2, k2 = gl.read_pos(pr)
        for _ in range(10):
            if os.path.exists(pr):
                pump()
        ts = [x["properties"]["timestamp"] for x in locations()]
        check("TRKB: a .pos %r resends from the start, nothing lost"
              % posv.strip(),
              (o2, k2) == (0, None) and len(set(ts)) == 120
              and k1 is not None, repr((o2, k2, len(ts), len(set(ts)))))

    # UPL-8: a .pos "offset -1" (no keyframe before it) is checked from the
    # start of the file: a corrupt one inside a record resends from 0 (it
    # was read from there, misframed); at a record start the records
    # before it are read again for the state, nothing lost
    u8 = []
    for d_ in (1, 0):
        online(_tb)
        gl.LOG_DIR = _tb
        _tb_write(pr, rl[:120])
        n, ok, size, off1, eof = gl.read_batch(pr, 0)
        with builtins.open(pr + ".pos", "w") as f:
            f.write("%d -1\n" % (off1 + d_))
        left_ = gl.count_points()
        for _ in range(10):
            if os.path.exists(pr):
                pump()
        ts = [x["properties"]["timestamp"] for x in locations()]
        u8.append((left_, len(ts), len(set(ts))))
    check("UPL-8: a .pos 'offset -1' inside a record resends from 0; at a "
          "record start the rest goes up whole",
          u8 == [(120, 120, 120), (70, 70, 70)], repr(u8))

    # a misaligned offset (not on a record) with a good keyframe: from 0
    online(_tb)
    gl.LOG_DIR = _tb
    _tb_write(pr, rl[:120])
    n, ok, size, off1, eof = gl.read_batch(pr, 0)
    k1 = gl._rk[0]
    gl.write_offset(pr, off1 + 1, k1)
    for _ in range(10):
        if os.path.exists(pr):
            pump()
    ts = [x["properties"]["timestamp"] for x in locations()]
    check("TRKB: an offset inside a record resends from 0",
          len(set(ts)) == 120, repr(len(ts)))

    # count_points counts the records left from the .pos
    online(_tb)
    gl.LOG_DIR = _tb
    _tb_write(pr, rl[:130])
    gl.UPLOAD_BATCH = 50
    n, ok, size, off1, eof = gl.read_batch(pr, 0)
    gl.commit_offset(pr, n, off1, eof, gl._rk[0])
    check("TRKB: count_points counts the points after the .pos",
          gl.count_points() == 80, repr(gl.count_points()))

    # count_points from a .pos whose offset is inside a record (its
    # keyframe good): counts the file from the start, as read_batch then
    # reads it (it counted misframed bytes: a wrong 'left' held the OTA)
    online(_tb)
    gl.LOG_DIR = _tb
    _tb_write(pr, rl[:130])
    n, ok, size, off1, eof = gl.read_batch(pr, 0)
    gl.write_offset(pr, off1 + 1, gl._rk[0])
    check("TRKB: count_points from an offset inside a record counts the "
          "whole file", gl.count_points() == 130, repr(gl.count_points()))

    # the encoder and the decoder share the time range: lines dated 2088
    # or later (past FIX_S_END) are keyframes, all read back (the encoder
    # wrote deltas the decoder dropped)
    far = ["47.5000%02d,19.000000,1.0,2,1.0,20900101T0000%02dZ\n" % (i, i)
           for i in range(6)]
    pf = os.path.join(_tb, "20900101_000000.trb")
    with builtins.open(pf, "wb") as f:
        f.write(gl.HEADERB.encode() + _kb_encode(far, len(far), None)
                + gl.FOOTER.encode())
    n_f, ok_f = gl.read_batch(pf, 0)[:2]
    check("TRKB: lines past FIX_S_END are keyframes, every one read back",
          (n_f, ok_f) == (6, 6) and _tb_keys(pf).count("=") == 6,
          repr((n_f, ok_f, _tb_keys(pf))))

    # 422: the batch goes to <file>.trb.bad as text lines, read as a .trk
    online(_tb)
    gl.LOG_DIR = _tb
    _tb_write(pr, rl[:70])
    _post_code[0] = 422
    pump()
    _post_code[0] = 201
    bad = pr + ".bad"
    with builtins.open(bad) as f:
        btxt = f.read()
    hist_q = []
    for d in os.listdir(gl.HIST_DIR):
        with open(os.path.join(gl.HIST_DIR, d)) as f:   # (a .trb as text)
            hist_q.append(f.read())
    check("TRKB: a rejected batch is parked as text lines in .trb.bad "
          "(listed as a .bad, read as text)",
          btxt == "".join(rl[:50]) and gl.pending_bad() == [bad]
          and not bad.endswith(gl.TRB)
          and "".join(rl[:50]) in "".join(hist_q),
          repr(btxt[:80]))
    for _ in range(10):
        pump()
    ts = [x["properties"]["timestamp"] for x in locations()]
    check("TRKB: ... the rest of the track and then the .bad go up",
          not os.path.exists(pr) and not os.path.exists(bad)
          and len(set(ts)) == 70, repr((len(ts), os.listdir(_tb))))

    # a file cut off mid-record (a damaged end): the points before it go up
    online(_tb)
    gl.LOG_DIR = _tb
    _tb_write(pr, rl[:90], per=90)
    raw = _tb_raw(pr)
    with builtins.open(pr, "wb") as f:
        f.write(raw[:len(raw) - len(gl.FOOTER) - 1])
    for _ in range(10):
        if os.path.exists(pr):
            pump()
    ts = [x["properties"]["timestamp"] for x in locations()]
    check("TRKB: a file cut off inside its last record uploads the points "
          "before it",
          len(ts) == 89 and not os.path.exists(pr), repr(len(ts)))

    # a damaged delta drops points only up to the next keyframe
    online(_tb)
    gl.LOG_DIR = _tb
    _tb_write(pr, rl[:120], per=60)
    raw = bytearray(_tb_raw(pr))
    i = raw.index(b"\n", 7) + 1          # the first delta record
    raw[i] = 0xC1                        # bit 6: no such field
    with builtins.open(pr, "wb") as f:
        f.write(raw)
    for _ in range(10):
        if os.path.exists(pr):
            pump()
    ts = [x["properties"]["timestamp"] for x in locations()]
    want = [x[2] for x in [(0, 0, "%s-%s-%sT%s:%s:%sZ" % (
        l[-17:-13], l[-13:-11], l[-11:-9], l[-8:-6], l[-6:-4], l[-4:-2]))
        for l in rl[:120]]]
    check("TRKB: a damaged record loses the points up to the next "
          "keyframe, none after it, no wrong ones",
          ts == [want[0]] + want[60:], repr((len(ts), ts[:2])))

    # the end of a .trb not where the last write left it: no guessing at a
    # record boundary, the batch goes on in a new file
    online(_tb)
    gl.LOG_DIR = _tb
    pw = os.path.join(_tb, "20261101_120000.trb")
    gl.log_reset()
    gl.log["file"] = pw
    gl.log["fmt"] = 2
    gl.log["batch"] = list(rl[:30])
    gl.flush()
    raw = _tb_raw(pw)
    with builtins.open(pw, "wb") as f:
        f.write(raw[:-len(gl.FOOTER)] + b"\x83\x05\n\x01")   # no footer
    gl.log["good_size"] = None
    gl.log["batch"] = list(rl[30:40])
    gl.flush()
    gl.log["batch"] = list(rl[40:50]) if gl.log["batch"] == [] else \
        gl.log["batch"]
    nf = gl.log["file"]
    if gl.log["batch"]:
        gl.flush()
    check("TRKB: a .trb whose footer is gone is not appended to: the "
          "batch goes to a new file",
          nf != pw and _tb_raw(pw) == raw[:-len(gl.FOOTER)] + b"\x83\x05\n\x01"
          and nf.endswith(gl.TRB) and gl.log["batch"] == []
          and list(trk2gpx.trb_lines(_tb_raw(nf)))[1:-1]
          == rl[30:30 + gl.log["points"]],
          repr((nf, gl.log["points"], len(gl.log["batch"]))))
    gl.log_reset()

    # no keyframe in the first batch (its "=" damaged): the upload goes on
    # from the .pos "offset -1", it does not send the same batch forever
    # (UPLOAD_SCAN 0: the empty batch ends at UPLOAD_BATCH records, before
    # the next keyframe, so the "-1" is what is committed)
    online(_tb)
    gl.LOG_DIR = _tb
    _tb_write(pr, rl[:120], per=120)
    raw = bytearray(_tb_raw(pr))
    raw[len(gl.HEADERB)] = 0x3E          # "=" -> ">"
    with builtins.open(pr, "wb") as f:
        f.write(raw)
    poss = []
    _tb_scan, gl.UPLOAD_SCAN = gl.UPLOAD_SCAN, 0
    try:
        for _ in range(6):
            if os.path.exists(pr):
                pump()
                if os.path.exists(pr + ".pos"):
                    with builtins.open(pr + ".pos") as f:
                        poss.append(f.read().split())
    finally:
        gl.UPLOAD_SCAN = _tb_scan
    ts = [x["properties"]["timestamp"] for x in locations()]
    check("TRKB: a first batch without a keyframe is passed ('offset -1'), "
          "the rest goes up once",
          not os.path.exists(pr) and poss and poss[0][1] == "-1"
          and len(_posts) == 2
          and len(ts) == len(set(ts)) == 120 - 1 - gl.KEY_EVERY,
          repr((poss, len(_posts), len(ts))))

    # framing lost inside a record (its flag byte damaged below 0x80): the
    # records read from inside it are dropped, never decoded as points
    online(_tb)
    gl.LOG_DIR = _tb
    _tb_write(pr, rl[:120], per=60)
    raw = bytearray(_tb_raw(pr))
    gl._rd_open(0)
    offs = []
    with builtins.open(pr, "rb") as f:
        while gl._rd_rec(f):
            offs.append(gl._rd[0] + gl._rd[1])
    raw[offs[12]] = 0x30                 # a "0": a text line up to a 0x0A
    with builtins.open(pr, "wb") as f:
        f.write(raw)
    for _ in range(10):
        if os.path.exists(pr):
            pump()
    got = [(x["geometry"]["coordinates"][1], x["properties"]["timestamp"])
           for x in locations()]
    want = {}
    for ln in rl[:120]:
        f_ = ln.split(",")
        want["%s-%s-%sT%s:%s:%sZ" % (f_[5][0:4], f_[5][4:6], f_[5][6:8],
                                     f_[5][9:11], f_[5][11:13],
                                     f_[5][13:15])] = round(float(f_[0]), 6)
    wrong = [g for g in got if want.get(g[1]) != g[0]]
    check("TRKB: a record damaged below 0x80 drops the points up to the "
          "next keyframe, no wrong ones",
          not wrong and 60 <= len(got) < 120, repr((len(got), wrong[:2])))

    # a delta stream that keeps growing (damaged data): the state goes
    # invalid before a line outgrows the 96 bytes past the read buffer
    s_ = gl._ks
    ln = b"=1.000000,1.000000,1.0,1.0,1.0,20261101T000000Z\n"
    gl._rbuf[0:len(ln)] = ln
    gl._kb_rec(0, len(ln), s_)
    big = bytes([0x80, 0x80, 0x80, 0x80, 0x02])     # zigzag 2^29: +2^28
    rec = bytes([0xBE]) + big * 5
    gl._rbuf[0:len(rec)] = rec
    res = []
    try:
        for _ in range(8):
            r_ = gl._kb_rec(0, len(rec), s_)
            res.append((gl._kr[0], gl._kr[1]) if r_ > 0 else (0, 0))
    except Exception as e:
        res.append(repr(e))
    over = bytes([0x82, 0x80, 0x80, 0x80, 0x80, 0x04])  # 2^30: too big
    gl._rbuf[0:len(ln)] = ln
    gl._kb_rec(0, len(ln), s_)
    gl._rbuf[0:len(over)] = over
    r_over = (0, 0) if gl._kb_rec(0, len(over), s_) == 0 else "point"
    check("TRKB: deltas that keep growing (damaged data) make the state "
          "invalid before a line outgrows the decode buffer",
          all(isinstance(r, tuple) for r in res)
          and all(r[1] - gl._SCR <= 96 for r in res if r[1])
          and res[3] == (0, 0) and res[2][1] and res[4:] == [(0, 0)] * 4
          and r_over == (0, 0) and s_[0] is None,
          repr((res[:5], r_over)))

    # trk2gpx is the second decoder (the checks read .trb files through
    # it): the point lines it decodes from damaged bytes are the logger's
    # (_track_lines), and neither raises
    def _tb_pt(x):
        return x.endswith("\n") and x[:1] != "#" and 4 <= x.count(",") <= 5

    def _tb_fw(data):
        out = []
        gl._track_lines(io.BytesIO(data), "x.trb", 0, len(data), None,
                        lambda a, b: out.append(bytes(gl._rbuf[a:b]).decode(
                            "utf-8", "replace")))
        return [x for x in out if _tb_pt(x)]

    def _tb_py(data):
        try:
            return [x for x in trk2gpx.trb_lines(data) if _tb_pt(x)]
        except Exception as e:
            return repr(e)

    # an unknown text record (not "=", "-" or "#": a damaged one) makes the
    # state not valid, as _kb_rec: the deltas after it are no points
    ul = _tb_drive(40, 2, seed=11)
    ub = bytearray(gl.HEADERB.encode() + _kb_encode(ul, len(ul), None)
                   + gl.FOOTER.encode())
    gl._rd_open(0)
    uo = []
    with io.BytesIO(bytes(ub)) as f:
        while gl._rd_rec(f):
            uo.append((gl._rd[0] + gl._rd[1], gl._rd[0] + gl._rd[2]))
    a_, b_ = uo[6]                       # a delta read as a text line
    ub[a_:b_] = b"0" * (b_ - a_ - 1) + b"\n"
    up_, uf_ = _tb_py(bytes(ub)), _tb_fw(bytes(ub))
    check("TRKB: trk2gpx drops the deltas after an unknown text record "
          "(no points from a stale state), as the logger",
          up_ == uf_ == ul[:5], repr((len(up_), len(uf_),
                                      [x for x in up_ if x not in ul][:2])))

    # the logger's bounds on a delta: a varint over 5 bytes, a value over
    # 2 * _KB_MAX, a field past 9 digits, a time from FIX_S_END on; a
    # keyframe dated past it or with second 60 starts no deltas
    def _tb_case(kf, recs):
        return (gl.HEADERB + "=" + kf + "\n").encode() + bytes(recs) \
            + gl.FOOTER.encode()

    k0 = "1.000000,1.000000,1.0,1.0,1.0,20261101T000000Z"
    v29 = [0x80, 0x80, 0x80, 0x80, 0x02]           # 2^29 = 2 * _KB_MAX
    bnd = [_tb_case(k0, [0x82, 0x80, 0x80, 0x80, 0x80, 0x80, 0x01]),
           _tb_case(k0, [0x81] + [0xFF] * 9 + [0x01]),
           _tb_case(k0, [0x81] + v29 + [0x81] + v29 + [0x81] + v29
                    + [0x81] + v29),
           _tb_case(k0, [0x82, 0x81, 0x80, 0x80, 0x80, 0x02, 0x80]),
           _tb_case(k0, [0x82] + v29 + [0x82] + v29 + [0x82] + v29
                    + [0x82] + v29 + [0x80]),
           _tb_case("1.000000,1.000000,1.0,1.0,1.0,20871231T235959Z",
                    [0x80, 0x80]),
           _tb_case("1.000000,1.000000,1.0,1.0,1.0,20900101T000000Z",
                    [0x80, 0x80]),
           _tb_case("1.000000,1.000000,1.0,1.0,1.0,20261101T000060Z",
                    [0x80, 0x80]),
           _tb_case(k0, list(b"#" + b"x" * gl.LINE_MAX + b"\n") + [0x80])]
    bp = [_tb_py(x) for x in bnd]
    bf = [_tb_fw(x) for x in bnd]
    check("TRKB: trk2gpx applies the logger's bounds (varint length, value, "
          "9 digits, FIX_S_END, a keyframe's time, a line over LINE_MAX): "
          "the same points, no error",
          bp == bf and [len(x) for x in bf] == [1, 1, 4, 1, 4, 1, 1, 1, 1],
          repr([(len(a), len(b)) if a == b else (a, b)
                for a, b in zip(bp, bf)])[:600])

    # UPL-6: a keyframe whose time is no UTC time (month 13, hour 24:
    # _kb_parse rejects it, no deltas from it) is no point either, in the
    # upload and in trk2gpx (it went up as month 13)
    k6 = os.path.join(_tb, "20261101_150000.trb")
    k6_res = []
    for kf_ in ("47.1,19.1,1.0,1.0,1.0,20261301T000000Z",
                "47.1,19.1,1.0,1.0,1.0,20261101T240000Z",
                "47.1,19.1,1.0,1.0,1.0,20261101T235959Z"):
        with builtins.open(k6, "wb") as f:
            f.write(_tb_case(kf_, [0x80]))
        n6, ok6 = gl.read_batch(k6, 0)[:2]
        g6 = trk2gpx.convert(trk2gpx.trb_lines(_tb_raw(k6)), "x")
        k6_res.append((n6, ok6, g6.count("<trkpt")))
    os.remove(k6)
    check("UPL-6: a .trb keyframe dated out of range is no point (upload "
          "and trk2gpx), a good one and its delta are",
          k6_res == [(2, 0, 0), (2, 0, 0), (2, 2, 2)], repr(k6_res))

    # fuzz: single damaged bytes (a flipped bit, a random byte, a flag
    # byte's top bit cleared) in a TRK1 and a TRK2 drive, a fixed seed
    fr = _rnd.Random(7)
    fz = {}
    for fmt in (1, 2):
        fl = _tb_drive(100, fmt, seed=20 + fmt)
        fz[fmt] = (gl.HEADERB.encode() + _kb_encode(fl, len(fl), None)
                   + gl.FOOTER.encode())
    fbad = []
    for it in range(400):
        d_ = bytearray(fz[1 + it % 2])
        kind = fr.choice(("flip", "byte", "clear7"))
        p_ = fr.randrange(len(gl.HEADERB), len(d_) - len(gl.FOOTER))
        if kind == "flip":
            d_[p_] ^= 1 << fr.randrange(8)
        elif kind == "byte":
            d_[p_] = fr.randrange(256)
        else:
            while p_ < len(d_) - len(gl.FOOTER) - 1 and d_[p_] < 0x80:
                p_ += 1
            d_[p_] &= 0x7F
        try:
            fw_ = _tb_fw(bytes(d_))
        except Exception as e:
            fw_ = repr(e)
        py_ = _tb_py(bytes(d_))
        if fw_ != py_:
            fbad.append((it, kind, p_, fw_ if isinstance(fw_, str) else
                         len(fw_), py_ if isinstance(py_, str) else len(py_)))
    check("TRKB: fuzz - 400 single damaged bytes: trk2gpx decodes the very "
          "point lines of the logger, neither raises",
          not fbad, "%d differ: %r" % (len(fbad), fbad[:4]))

    # UPL-2: a flag byte followed by more bytes of 0x80 or more than a
    # record can hold (an erased flash block reads 0xFF) is a damaged
    # record of 1 byte. It ended where the read buffer did, so where it
    # ended depended on where the reading started: a .pos (offset,
    # keyframe) committed in it was no record start when read from its
    # keyframe ("pos misaligned", resent from 0, the same .pos again, for
    # ever: every later track blocked)
    def _tb_starts(data, at=0):
        out = []
        gl._rd_open(at)
        with io.BytesIO(data) as f:
            f.seek(at)
            while gl._rd_rec(f):
                out.append(gl._rd[0] + gl._rd[1])
        return out

    u2_base = fz[1]
    u2_d = [i_ for i_ in _tb_starts(u2_base) if u2_base[i_] >= 0x80]
    u2_bad = []
    for L_ in (31, 32, 40, 200, 600):
        for q_ in (u2_d[5], u2_d[40], u2_d[-3]):
            d_ = bytearray(u2_base)
            d_[q_ + 1:q_ + 1 + L_] = b"\xff" * L_
            d_ = bytes(d_)
            all_ = _tb_starts(d_)
            for s_ in all_[::3]:
                tail = _tb_starts(d_, s_)
                if tail != all_[all_.index(s_):]:
                    u2_bad.append((L_, q_, s_, "starts"))
                    break
            if _tb_fw(d_) != _tb_py(d_):
                u2_bad.append((L_, q_, "trk2gpx"))
    check("UPL-2: a run of bytes >= 0x80 after a flag byte: records start "
          "where they do whatever the read starts from, trk2gpx the same",
          not u2_bad, repr(u2_bad[:6]))

    # ... end to end: a track ending in an erased block goes up once
    online(_tb)
    gl.LOG_DIR = _tb
    _tb_write(pr, rl[:200], per=200)
    raw = _tb_raw(pr)
    q_ = [i_ for i_ in _tb_starts(raw) if raw[i_] >= 0x80][-5]
    with builtins.open(pr, "wb") as f:
        f.write(raw[:q_ + 1] + b"\xff" * 600)
    left_ = gl.up["left"] = gl.count_points()
    for _ in range(40):
        if os.path.exists(pr):
            pump()
    ts = [x["properties"]["timestamp"] for x in locations()]
    check("UPL-2: a .trb ending in a long run of 0xFF uploads once, its "
          "points all up, the file gone",
          not os.path.exists(pr) and len(ts) == len(set(ts))
          and len(ts) >= 190 and gl.up["left"] == 0,
          repr((os.path.exists(pr), len(ts), len(set(ts)), left_,
                gl.up["left"])))

    # UPL-SCAN: an erased block inside a .trb (a damaged 1-byte record each
    # byte) went UPLOAD_BATCH bytes an upload round: ~160 rounds for 8 KB,
    # a .pos write and UPLOAD_GAP each. While no point is valid a batch
    # reads on to UPLOAD_SCAN bytes, and the next round follows at once
    online(_tb)
    gl.LOG_DIR = _tb
    _tb_write(pr, rl[:200], per=200)
    raw = _tb_raw(pr)
    q_ = [i_ for i_ in _tb_starts(raw) if raw[i_] >= 0x80][20]
    with builtins.open(pr, "wb") as f:
        f.write(raw[:q_] + b"\xff" * 8192 + raw[q_:])
    _posts[:] = []
    us_w = []
    us_wo = gl.write_offset

    def _us_wo(path, off, key=None):
        us_w.append(off)
        return us_wo(path, off, key)
    gl.write_offset = _us_wo
    us_gap = []
    try:
        for _ in range(600):
            if not os.path.exists(pr):
                break
            n0_, w0_ = len(_posts), len(us_w)
            gl.upload_tick()
            if len(us_w) > w0_ and len(_posts) == n0_:   # no POST: a commit
                us_gap.append(gl.up["next_at"] - _clock[0])  # of nothing
            _clock[0] += 1000
    finally:
        gl.write_offset = us_wo
    ts = [x["properties"]["timestamp"] for x in locations()]
    check("UPL-SCAN: an 8 KB erased block in a .trb takes 2-3 rounds "
          "without a POST (not ~160), each followed at once; the points "
          "around it up once",
          not os.path.exists(pr) and 2 <= len(us_gap) <= 3
          and all(g_ == 0 for g_ in us_gap) and len(ts) == len(set(ts))
          and len(ts) >= 100, repr((os.path.exists(pr), us_gap, len(ts))))

    # UPL-LEFT: flush adds the points it wrote to "left", a commit takes
    # its batch's off again: a track written and uploaded ends at 0
    online(_tb)
    gl.LOG_DIR = _tb
    gl.up["left"] = 0
    _tb_write(pr, rl[:120], per=40)
    ul = [gl.up["left"]]
    pump()
    ul.append(gl.up["left"])
    for _ in range(5):
        if os.path.exists(pr):
            pump()
    ul.append(gl.up["left"])
    check("UPL-LEFT: three flushes of 40 make 'left' 120, a 50-point batch "
          "takes 50 off, the last one leaves 0",
          ul == [120, 70, 0] and not os.path.exists(pr), repr(ul))

    # UPL-POS0: a .pos whose offset is inside a record (its keyframe good)
    # is read from 0: the day history and a quarantine take the batch from
    # 0 too (from the bad offset they got none of its lines: an empty .bad
    # and the batch dropped)
    p0 = []
    p0_hd, p0_days = gl.HIST_DIR, gl.HIST_DAYS
    try:
        for code_ in (201, 422):
            online(_tb)
            gl.LOG_DIR = _tb
            gl.HIST_DIR = tempfile.mkdtemp(prefix="pos0h-")
            gl.HIST_DAYS = 7
            _tb_write(pr, rl[:40], per=40)
            raw = _tb_raw(pr)
            st_ = _tb_starts(raw)
            k_ = [i_ for i_ in st_ if raw[i_:i_ + 1] == b"="][0]
            o_ = [a_ + 1 for a_, b_ in zip(st_, st_[1:])
                  if a_ > k_ and b_ - a_ >= 2 and raw[a_] >= 0x80][3]
            with builtins.open(pr + ".pos", "w") as f:
                f.write("%d %d\n" % (o_, k_))
            _post_code[0] = code_
            pump()
            _post_code[0] = 201
            hist_n = sum(pts_in(os.path.join(gl.HIST_DIR, h_))
                         for h_ in os.listdir(gl.HIST_DIR))
            bad_n = pts_in(pr + ".bad") if os.path.exists(pr + ".bad") else 0
            p0.append((code_, gl.read_pos(pr)[0] if os.path.exists(pr)
                       else None, hist_n, bad_n))
            for x_ in (pr, pr + ".pos", pr + ".bad"):
                if os.path.exists(x_):
                    os.remove(x_)
    finally:
        gl.HIST_DIR, gl.HIST_DAYS = p0_hd, p0_days
        _post_code[0] = 201
    check("UPL-POS0: a .pos inside a record, read from 0: the day history "
          "(2xx) and the .bad (422) get every line of the batch",
          p0 == [(201, None, 40, 0), (422, None, 40, 40)], repr(p0))

    # out of memory while encoding is no write failure: the batch waits
    online(_tb)
    gl.LOG_DIR = _tb
    gl.log["file"] = os.path.join(_tb, "20261101_130000.trb")
    gl.log["fmt"] = 2
    gl.log["batch"] = list(rl[:10])
    enc_ = gl._kb_part                     # (flush encodes a chunk at a time)

    def _enc_oom(*a):
        raise MemoryError

    gl._kb_part = _enc_oom
    try:
        for _ in range(4):
            gl.flush()
    finally:
        gl._kb_part = enc_
    st_ = (gl.log["wfails"], gl.log["file"], len(gl.log["batch"]))
    gl.flush()
    check("TRKB: MemoryError while encoding keeps the batch and the file "
          "(no WFAIL_SWITCH); the next flush writes it",
          st_ == (0, os.path.join(_tb, "20261101_130000.trb"), 10)
          and gl.log["batch"] == [] and gl.log["points"] == 10, repr(st_))
    gl.log_reset()

    # TRKB-CHUNK: a flush encodes and writes its body KB_CHUNK bytes at a
    # time. One body of the whole batch needed a contiguous block that
    # grew with every MemoryError (the batch waited and grew) until the
    # MAX_BATCH cap dropped its oldest lines.
    online(_tb)
    gl.LOG_DIR = _tb
    pc_ = os.path.join(_tb, "20261101_140000.trb")
    cl_ = _tb_drive(240, 2, seed=11)
    gl.log["file"] = pc_
    gl.log["fmt"] = 2
    gl.log["batch"] = list(cl_)
    wmax_ = [0, 0]
    bo_ = builtins.open

    class _WSize(object):
        def __init__(self, f):
            self.f = f

        def seek(self, *a):
            return self.f.seek(*a)

        def tell(self):
            return self.f.tell()

        def read(self, *a):
            return self.f.read(*a)

        def write(self, data):
            wmax_[0] = max(wmax_[0], len(data))
            wmax_[1] += len(data)
            return self.f.write(data)

        def close(self):
            self.f.close()

    def _wsize_open(name, mode="r", *a, **k):
        f = bo_(name, mode, *a, **k)
        return _WSize(f) if name == pc_ and mode != "rb" else f

    builtins.open = _wsize_open
    try:
        gl.flush()
    finally:
        builtins.open = bo_
    dc_ = list(trk2gpx.trb_lines(_tb_raw(pc_)))
    check("TRKB-CHUNK: a flush of 240 lines writes at most ~KB_CHUNK bytes "
          "at a time, the same lines", wmax_[0] <= 256 + 64
          and wmax_[1] > 1000 and dc_[1:-1] == cl_ and not gl.log["batch"],
          repr((wmax_, len(dc_))))
    gl.log_reset()

    # the open file's name
    gl.st["date"], gl.st["time"] = "2026-11-01", "13:00:00"
    gl.start_file()
    nm1 = gl.log["file"]
    gl.log_reset()
    check("TRKB: new files are .trb", nm1.endswith("20261101_130000.trb"), repr(nm1))
finally:
    gl.LOG_DIR, gl.HIST_DIR, gl.UPLOAD_BATCH = _tb_saved
    shutil.rmtree(_tb, ignore_errors=True)
    gl.log_reset()
    gl.up_reset()


# --- The Heltec Wireless Tracker (UC6580) -----------------------------------
# The sentences here are the board's, measured 2026-11-04 (receiver UC6580I
# R6.0.0.0Build3700, indoors: no signal, so the fix sentences are made up).
def _heltec_logger():
    # its own receiver (st, UART, buffers): a second copy of gps_receiver.py
    # that only this logger imports, as it has its own copy of the logger
    rspec = importlib.util.spec_from_file_location(
        "gps_receiver", os.path.join(ROOT, "gps_receiver.py"))
    r = importlib.util.module_from_spec(rspec)
    saved_r = sys.modules.get("gps_receiver")
    sys.modules["gps_receiver"] = r
    try:
        rspec.loader.exec_module(r)
        m = _logger_copy("gps_logger_heltec")   # (its own gps_route, gps_battery too)
    finally:
        sys.modules["gps_receiver"] = saved_r
    m.DIAG_FILE = os.path.join(diag_dir, "diag-h.log")
    m.DIAG_OLD = os.path.join(diag_dir, "diag-h.1")
    m.LOWIDF_MARK = os.path.join(diag_dir, "lowidf-h")
    m.HIST_DIR = os.path.join(diag_dir, "hist-h")
    m.HOME_APS_FILE = None
    m.SLEEP_FILE = os.path.join(diag_dir, "sleep-h")
    m.WEB = False
    return m


def _uc_feed(m, *lines):
    for ln in lines:
        _uart_rx.extend(ln if isinstance(ln, bytes) else ln.encode())
        _uart_rx.extend(b"\r\n")
    m._rcv.read_uart()


def _nmea(body):
    c = 0
    for ch in body:
        c ^= ord(ch)
    return "$%s*%02X" % (body, c)


_pin_levels[:] = []
_uart_rx[:] = b""
hl = _heltec_logger()
check("HELTEC-BOARD: UART1 on 34/33 at 115200, Vext (GPIO3) high and the TFT "
      "backlight (GPIO21) off, before any UART use",
      (hl._rcv.GPS_UART, hl._rcv.GPS_TX, hl._rcv.GPS_RX, hl._rcv.BAUD) == (1, 34, 33, 115200)
      and [p[:2] for p in _pin_levels if p[0] in (3, 21)] == [(3, 1), (21, 0)],
      repr((hl._rcv.GPS_TX, hl._rcv.GPS_RX, hl._rcv.BAUD, _pin_levels[:4])))
with open(os.path.join(ROOT, "main.py")) as f:
    _msrc = f.read()
check("HELTEC-SKIP: main.py's boot-bypass pin is GPIO7, not the download-mode "
      "button", "SKIP_PIN = 7" in _msrc)

# the setup
hl._rcv.reset()
hl._rcv.uart = _UcUart()
_uart_rx[:] = b""
_ha_setup = hl._rcv.uart
hl._rcv.gps_setup()
_cmds = list(_ha_setup.cmds)
check("UC-SETUP: PDTINFO (no checksum: with one it gets no answer), then CFGNAV "
      "first (it resets the GSV rate), each with its checksum; "
      "GST once a second, GSA and GSV at their pace, text notices off",
      _cmds[0] == b"$PDTINFO\r\n"
      and _cmds[1].startswith(b"$CFGNAV,200,200,1000*")
      and b"$CFGMSG,0,0,1*06\r\n" in _cmds
      and any(c.startswith(b"$CFGMSG,0,7,5*") for c in _cmds)
      and any(c.startswith(b"$CFGMSG,0,2,25*") for c in _cmds)
      and any(c.startswith(b"$CFGMSG,0,3,25*") for c in _cmds)
      and any(c.startswith(b"$CFGMSG,6,0,0*") for c in _cmds)
      and [c[1:].split(b"*")[0].decode() for c in _cmds[1:]] == [
          "CFGNAV,200,200,1000", "CFGMSG,0,0,1", "CFGMSG,0,4,1", "CFGMSG,0,1,0",
          "CFGMSG,0,5,0", "CFGMSG,0,2,25", "CFGMSG,0,3,25", "CFGMSG,0,7,5",
          "CFGMSG,6,0,0", "CFGMSG,6,1,0"], repr(_cmds))
check("UC-SETUP: all answered: taken for now, the receiver's model from PDTINFO",
      hl.st["setup_ok"] is True and hl.st["checked"] is False
      and hl.st["gps_ver"] == "UC6580I G1B1L1E1, R6.0.0.0Build3700",
      repr((hl.st["setup_ok"], hl.st["gps_ver"])))
_ha_setup.cmds[:] = []
hl._rcv.gps_setup()
check("UC-SETUP: the model is asked once", not any(
    c.startswith(b"$PDTINFO") for c in _ha_setup.cmds))

hl._rcv.reset()
hl._rcv.uart = _UcUart(silent=True)
_t0 = _clock[0]
hl._rcv.gps_setup()
check("UC-SILENT: no answer ends the setup at the first silent command after "
      "PDTINFO (the loop is not held up), and gps_check retries",
      hl.st["setup_ok"] is False and hl.st["checked"] is True
      and len(hl._rcv.uart.cmds) == 2 and _clock[0] - _t0 <= 3 * hl._rcv.UC_ACK_WAIT,
      repr((hl.st["setup_ok"], hl._rcv.uart.cmds, _clock[0] - _t0)))

hl._rcv.reset()
_hdl, _hdw = [], hl._diag_write
hl._diag_write = _hdl.append
hl._rcv.uart = _UcUart(bad=("CFGNAV",))
hl._rcv.gps_setup()
_rn_once = hl.st["rate_nak"]
hl._rcv.gps_setup()                      # (refused twice in a row: refused)
hl._diag_write = _hdw
_hd = "\n".join(_hdl)
check("UC-FAIL: a refused rate (twice in a row) is said once and is no \"not "
      "taken\" verdict; the rest of the setup goes on",
      hl.st["setup_ok"] is True and hl.st["rate_nak"] is True and _rn_once is False
      and _hd.count("gps refused CFGNAV") == 1
      and "gps refused CFGNAV,200,200,1000" in _hd
      and any(c.startswith(b"$CFGMSG,0,7,5") for c in hl._rcv.uart.cmds), _hd[-200:])

# UC-SETUP-BUG: a programming error in the setup was only printed: now one diag
# line per exception type a boot, and the setup is not ok (set up again)
_sb_l, _sb_w, _sb_m = [], hl._diag_write, hl._rcv._uc_msgs
hl._diag_write = _sb_l.append
hl._rcv._bugs[:] = []


def _sb_boom():
    raise TypeError("x")


hl._rcv._uc_msgs = _sb_boom
try:
    hl._rcv.reset()
    hl._rcv.uart = _UcUart()
    hl._rcv.gps_setup()
    hl._rcv.gps_setup()
    _sb_ok = hl.st["setup_ok"]
finally:
    hl._diag_write, hl._rcv._uc_msgs = _sb_w, _sb_m
    hl._rcv._bugs[:] = []
check("UC-SETUP-BUG: an exception in the setup is a diag line (once a type), the "
      "setup not ok", _sb_ok is False and _sb_l == ["bug gps setup TypeError('x')"],
      repr((_sb_ok, _sb_l)))

# a restart: the banner the board prints after a power cycle
hl._rcv.reset()
hl._rcv.uart = _UcUart()
hl._rcv.gps_setup()
_b0, _e0 = hl.st["gps_boots"], hl.st["err"]
_uc_feed(hl, "", "UC6580I G1B1L1E1 COM1", "PN 2400615000268",
         "SN 20230729000954003", "HWVer 00", "FWVer R6.0.0.0Build3700",
         "Copyright (c), Unicore Communications Inc.", "All rights reserved.")
check("UC-RESTART: the plain text banner is one restart, not 7 bad lines; the "
      "setup is due again and asks the model anew",
      hl.st["gps_boots"] == _b0 + 1 and hl.st["err"] == _e0
      and hl.st["extra"] >= 1 and hl.st["gps_ver"] is None,
      repr((hl.st["gps_boots"], hl.st["err"], hl.st["extra"])))
# UC-RESTART-SEC: the restart forgets the receiver second too (GSA's rounds and
# GSV's go by it): the second before the restart was kept
_uc_feed(hl, _nmea("GNRMC,090000.00,V,,,,,,,170126,,,N,V"))
_rs0 = list(hl._rcv._sec)
_uc_feed(hl, "FWVer R6.0.0.0Build3700")
check("UC-RESTART-SEC: a receiver restart forgets the receiver second",
      _rs0[0] == "090000" and hl._rcv._sec == [None, None],
      repr((_rs0, hl._rcv._sec)))

# 5 Hz with a fix: the setup's verdict
hl._rcv.reset()
hl._rcv.uart = _UcUart()
hl._rcv.gps_setup()
_ok0 = hl.st["ok"]
for _s in range(5):
    for _f in range(5):
        _t = "1200%02d.%02d" % (_s, _f * 20)
        _uc_feed(hl,
                 _nmea("GNRMC,%s,A,4711.1214,N,01825.6160,E,0.05,,041126,,,A,V" % _t),
                 _nmea("GNGGA,%s,4711.1214,N,01825.6160,E,1,14,0.80,120.5,M,40.0,M,," % _t))
        if _f == 0:
            _uc_feed(hl, _nmea("GNGST,%s,0.8,,,,1.4,1.6,2.5" % _t))
        _clock[0] += 200
_clock[0] += hl._rcv.GPS_VERIFY
hl._rcv._setup_check(_clock[0])
check("UC-5HZ: GGA, RMC and GST at 5 Hz pass the setup's check (5 fixes a "
      "second, GST seen), nothing counted as not taken",
      hl.st["checked"] is True and hl.st["extra"] == 0 and hl.st["hz5"] > 0
      and hl.st["err"] == 0 and hl.st["std"] is not None and hl.st["ok"] > _ok0,
      repr((hl.st["checked"], hl.st["extra"], hl.st["hz1"], hl.st["hz5"], hl.st["err"])))

# no fix yet: its RMC carries a date that is not today
hl._rcv.reset()
hl._rcv.uart = _UcUart()
_uc_feed(hl, _nmea("GNRMC,090328.00,V,,,,,,,170126,,,N,V"),
         _nmea("GNGGA,090328.00,,,,,0,00,99.99,,,,,,"),
         _nmea("GNGST,090328.00,0.0,,,,3750000,3750000,3750000"))
_clock[0] += 1100
_uc_feed(hl, _nmea("GNRMC,090329.00,V,,,,,,,170126,,,N,V"),
         _nmea("GNGGA,090329.00,,,,,0,00,99.99,,,,,,"))
_clock[0] += 1100
_uc_feed(hl, _nmea("GNRMC,090330.00,V,,,,,,,170126,,,N,V"))
check("UC-NOFIX: the receiver's made-up date before a fix (17 Jan 2026, no "
      "position) is not a date or a fix", hl.st["pos_at"] is None
      and hl.st["date"] is None and hl.st["err"] == 0,
      repr((hl.st["pos_at"], hl.st["date"], hl.st["err"])))

# the satellite list from GSV: two bands of one satellite, then GSA's used ones
hl._rcv.reset()
hl._rcv.uart = _UcUart()
hl._rcv.gps_setup()
_uc_feed(hl, _nmea("GNGSA,A,3,14,17,,,,,,,,,,,1.2,0.8,0.9,1"),
         _nmea("GNGSA,A,3,25,,,,,,,,,,,,1.2,0.8,0.9,4"),
         _nmea("GPGSV,1,1,03,14,77,011,40,17,56,319,35,30,36,201,,1"),
         _nmea("GPGSV,1,1,03,14,77,011,44,17,56,319,,30,36,201,,8"),
         _nmea("GBGSV,1,1,01,25,75,249,38,1"),
         _nmea("GAGSV,1,1,01,13,42,203,,7"))
_e1 = hl.st["extra"]
_clock[0] += 200                         # no pause: GSV at 1 Hz with a fix
_uc_feed(hl, _nmea("GPGSV,1,1,00,1"))    # the next round closes this one
_svs = {(v[6], v[0]): v for v in (hl.st["svs"] or [])}
_uok = hl.st["ok"]
_uc_feed(hl, _nmea("GPGSV,1,1,01,14,77,011,99,1"))
_clock[0] += hl._rcv.GSV_EVERY * 1000 + 1
_skip = hl.st["ok"] == _uok + 1 and not hl._rcv._uc_sv["new"]
_uc_feed(hl, _nmea("GAGSV,1,1,01,13,42,203,31,7"))      # the end of a round
_mid = not hl._rcv._uc_sv["new"]
