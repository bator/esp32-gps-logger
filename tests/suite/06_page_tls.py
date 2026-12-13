# Part 6 of the suite (tests/test_gps_logger.py runs it): see
# tests/suite/README.md. Run in the runner's namespace, in order.

check("U-11: no answer within HTTP_WAIT -> timeout, UART kept up",
      to is not None and _clock[0] - t0 >= gl.HTTP_WAIT, repr(to))

# TLS-AWAY: https without CA_FILE is "tls": "unverified" in the JSON and a
# diag line at the start; UPLOAD_UNVERIFIED=home keeps such an upload
# (and plain http) to home networks, verified TLS goes anywhere; 1
# uploads unverified away too; the default (0) sends none, at home
# neither (TLS-HOME)
ta_td = tempfile.mkdtemp(prefix="tlsaway-")
ta_tls = sys.modules.get("tls")
ta_gone = None
sys.modules["tls"] = RvTls
ta = []
ta_d = []
ta_dg = gl.DIAG
ta_p = os.path.join(ta_td, "20261005_120000.trk")
try:
    gl.DIAG = 60000
    gl.CA_FILE = os.path.join(ta_td, "ca.der")       # (none yet)
    online(ta_td)
    tls_ctx_reset()
    gl._tls_context()
    diag_clear()
    gl._up_env({"UPLOAD_UNVERIFIED": "home"})
    ta_d = [l for l in diag_lines() if "not verified" in l]
    ta.append((gl._tls_state(), dict(gl._web_rows()).get("tls"),
               gl.UPLOAD_UNVERIFIED))
    make_trk(ta_p, 3)
    gl._wf.wifi["home"] = False
    pump()
    ta.append((len(_posts), gl.up["state"], os.path.exists(ta_p)))
    gl._wf.wifi["home"] = True
    pump()
    ta.append((len(_posts), os.path.exists(ta_p)))
    with open(gl.CA_FILE, "wb") as f:
        f.write(b"\x30\x82der")
    tls_ctx_reset()
    gl._tls_context()
    make_trk(ta_p, 3)
    gl._wf.wifi["home"] = False
    _posts[:] = []
    pump()
    ta.append((gl._tls_state(), len(_posts), os.path.exists(ta_p)))
    os.rename(gl.CA_FILE, gl.CA_FILE + ".x")   # gone, the context kept
    make_trk(ta_p, 3)
    _posts[:] = []
    pump()
    ta_gone = (gl._tls_state(), len(_posts), gl.up["state"],
               os.path.exists(ta_p))
    os.rename(gl.CA_FILE + ".x", gl.CA_FILE)
    tls_ctx_reset()
    gl._tls_context()
    if os.path.exists(ta_p):
        os.remove(ta_p)
    gl.up["url"] = "http://d.example"
    make_trk(ta_p, 3)
    _posts[:] = []
    pump()
    ta.append((gl._tls_state(), len(_posts), gl.up["state"]))
    gl._up_env({})                       # (no key: the setting stays)
    ta.append(gl.UPLOAD_UNVERIFIED)
    gl.UPLOAD_UNVERIFIED = "1"
    os.remove(gl.CA_FILE)
    gl.up["url"] = "https://d.example"
    tls_ctx_reset()
    gl._tls_context()
    pump()
    ta.append((gl._tls_state(), len(_posts), os.path.exists(ta_p)))
finally:
    gl.UPLOAD_UNVERIFIED = "1"
    gl.CA_FILE = "/ca.der"
    gl.DIAG = ta_dg
    gl._wf.wifi["home"] = False
    if ta_tls is None:
        sys.modules.pop("tls", None)
    else:
        sys.modules["tls"] = ta_tls
    tls_ctx_reset()
    diag_clear()
check("TLS-AWAY: https without CA_FILE: 'tls' unverified and a diag line at "
      "the start",
      ta[:1] == [("unverified", "unverified", "home")]
      and ta_d == ["upload GEO_URL https without %s: the server is not "
                   "verified, uploads home only"
                   % os.path.join(ta_td, "ca.der")], repr((ta, ta_d)))
check("TLS-AWAY: UPLOAD_UNVERIFIED=home: an unverified or plain http "
      "upload waits for a home network, a verified one goes away too; 1 "
      "sends unverified away",
      ta[1:] == [(0, "err unverified", True), (1, False),
                 ("verified", 1, False), ("off", 0, "err unverified"),
                 "home", ("unverified", 1, False)], repr(ta))
check("TLS-AWAY-GONE: CA_FILE removed after a verified context was made: "
      "away with UPLOAD_UNVERIFIED=home no POST (the context made again "
      "is CERT_NONE), 'tls' unverified",
      ta_gone == ("unverified", 0, "err unverified", True), repr(ta_gone))

# HEAD-ERR: once the status line is in, an error in the header loop keeps
# the 2xx (a reset there resent the batch: a duplicate); bounded reads
gl.socket, gl.select = fake_sockmod, fake_sel
sys.modules["tls"] = RvTls
try:
    head_res = []
    for fail_ in (OSError(104), OSError(110), OSError(9)):
        rv_sock[0] = RvSock(b"HTTP/1.1 201 Created\r\nServer: x\r\n",
                            polls=0)
        rv_sock[0].fail = fail_
        try:
            head_res.append(gl._raw_post("https://d.example", b"{}", {},
                                         15)[0])
        except OSError as e:
            head_res.append(e)
    # a header longer than a read, then one cut right before its CRLF:
    # the pieces are neither headers nor the end of the head
    long_v = b"a" * 400
    cut = b"X-Cut: " + b"b" * (256 - 7)
    rv_sock[0] = RvSock(b"HTTP/1.1 429 Too Many\r\nX-Long: " + long_v
                        + b"\r\n" + cut + b"\r\nRetry-After: 9\r\n\r\n",
                        polls=0)
    r_long = gl._raw_post("https://d.example", b"{}", {}, 15)
    limits = rv_sock[0].limits
finally:
    gl.socket, gl.select = real_mods[0], real_mods[1]
    if real_mods[2] is None:
        sys.modules.pop("tls", None)
    else:
        sys.modules["tls"] = real_mods[2]
    tls_ctx_reset()
check("HEAD-ERR: reset/timeout/close in the headers keeps the 201",
      head_res == [201, 201, 201], repr(head_res))
check("HEAD-ERR: answer lines read in bounded pieces, Retry-After still found",
      r_long[0] == 429 and r_long[1] == b"9"
      and limits and all(0 < n_ <= 256 for n_ in limits),
      "%r %r" % (r_long, limits[:4]))

# HEAD-NAMES: each header in its own place, any case; HEAD-LINES: an endless
# head is read HTTP_LINES times at most, what comes later is not looked at
gl.socket, gl.select = fake_sockmod, fake_sel
sys.modules["tls"] = RvTls
try:
    rv_sock[0] = RvSock(b"HTTP/1.1 200 OK\r\nCONTENT-type: text/HTML\r\n"
                        b"Server: x\r\nretry-AFTER: 7\r\n\r\n", polls=0)
    r_names = gl._raw_post("https://d.example", b"{}", {}, 15)
    rv_sock[0] = RvSock(b"HTTP/1.1 200 OK\r\n"
                        + b"X-Pad: y\r\n" * (gl.HTTP_LINES + 20)
                        + b"Retry-After: 7\r\n\r\n", polls=0)
    r_lines = gl._raw_post("https://d.example", b"{}", {}, 15)
    n_lines = len(rv_sock[0].limits)
finally:
    gl.socket, gl.select = real_mods[0], real_mods[1]
    if real_mods[2] is None:
        sys.modules.pop("tls", None)
    tls_ctx_reset()
check("HEAD-NAMES: _raw_post gives Retry-After and Content-Type by name, any case",
      r_names == (200, b"7", b"text/HTML"), repr(r_names))
check("HEAD-LINES: a head over HTTP_LINES lines stops there, the 200 stands",
      r_lines == (200, None, None) and n_lines == gl.HTTP_LINES + 1,
      "%r %d" % (r_lines, n_lines))

# UPL-HEAD: _raw_post tells a whole head without a Content-Type (b"") from
# one not read to its blank line (None); through upload_tick neither is a
# commit: a captive portal's bare 200 (HTTP/1.0, no headers) deleted the
# track as sent
gl.socket, gl.select = fake_sockmod, fake_sel
sys.modules["tls"] = RvTls
uh_res = []
uh_tick = []
real_hp = gl.HTTP_POST
uh_ru = gl._rcv.read_uart
gl._rcv.read_uart = lambda: None
try:
    for resp_ in (b"HTTP/1.0 200 OK\r\n\r\n<html>login</html>",
                  b"HTTP/1.1 201 Created\r\nServer: x\r\n",
                  b"HTTP/1.1 201 Created\r\nContent-Type: application/json"
                  b"\r\n\r\n{}"):
        rv_sock[0] = RvSock(resp_, polls=0)
        uh_res.append(gl._raw_post("https://d.example", b"{}", {}, 15))
    rv_sock[0] = RvSock(b"", polls=0)           # closed before a status line
    try:
        gl._raw_post("https://d.example", b"{}", {}, 15)
        uh_empty = "no error"
    except OSError as e_:
        uh_empty = e_.args[0]
    except Exception as e_:
        uh_empty = repr(e_)
    uh_p = os.path.join(up_td, "20261005_101500.trk")
    for resp_ in (b"HTTP/1.0 200 OK\r\n\r\n<html>login</html>",
                  b"HTTP/1.1 200 OK\r\nServer: portal\r\nContent-Length: 20"
                  b"\r\n\r\n<html>login</html>",
                  b"HTTP/1.1 201 Created\r\nContent-Type: application/json"
                  b"\r\n\r\n{}"):
        online(up_td)
        tls_ctx_reset()
        gl.HTTP_POST = gl._raw_post
        make_trk(uh_p, 5)
        rv_sock[0] = RvSock(resp_, polls=0)
        pump()
        uh_tick.append((os.path.exists(uh_p), gl.up["sent"], gl.up["state"]))
finally:
    gl.HTTP_POST = real_hp
    gl._rcv.read_uart = uh_ru
    gl.socket, gl.select = real_mods[0], real_mods[1]
    if real_mods[2] is None:
        sys.modules.pop("tls", None)
    tls_ctx_reset()
    for x_ in (uh_p, uh_p + ".pos"):
        if os.path.exists(x_):
            os.remove(x_)
check("UPL-EMPTY: an answer closed before its status line is OSError 104 (it was an "
      "IndexError in the diag)", uh_empty == 104, repr(uh_empty))
check("UPL-HEAD: _raw_post gives b\"\" for a whole head without a "
      "Content-Type, None for one not read to its end",
      [r_[2] for r_ in uh_res] == [b"", None, b"application/json"]
      and [r_[0] for r_ in uh_res] == [200, 201, 201], repr(uh_res))
check("UPL-HEAD: a bare 200 (no Content-Type) keeps the track unsent; only "
      "a JSON 201 sends it",
      uh_tick == [(True, 0, "err net"), (True, 0, "err net"),
                  (False, 5, "ok")], repr(uh_tick))

# HOST-PORT: the Host header names a port that is not the scheme's default
# (RFC 7230 5.4: a proxy or virtual host on :8443 routes by it)
gl.socket, gl.select = fake_sockmod, fake_sel
sys.modules["tls"] = RvTls
hp_hosts = []
try:
    for u_ in ("https://d.example:8443/sub", "https://d.example/sub",
               "https://d.example:443/sub", "http://h.lan:3000/x",
               "http://h.lan:80/x"):
        rv_sock[0] = RvSock(b"HTTP/1.1 201 Created\r\n\r\n", polls=0)
        gl._raw_post(u_, b"{}", {}, 15)
        hp_hosts.append(rv_sock[0].out.split(b"\r\n")[1])
finally:
    gl.socket, gl.select = real_mods[0], real_mods[1]
    if real_mods[2] is None:
        sys.modules.pop("tls", None)
    else:
        sys.modules["tls"] = real_mods[2]
    tls_ctx_reset()
check("HOST-PORT: POST Host header has a non-default port, not a default one",
      hp_hosts == [b"Host: d.example:8443", b"Host: d.example",
                   b"Host: d.example", b"Host: h.lan:3000", b"Host: h.lan"],
      repr(hp_hosts))

# UPL-9: an API_KEY or GEO_URL that cannot go into a request head (a space,
# CR or another control byte, non-ASCII) or whose host:port does not parse
# (userinfo, IPv6, a port that is no number: int() raised, "err net" for
# ever) sends nothing: "no .env" and a diag line that names the key, never
# its value
u9_td = tempfile.mkdtemp(prefix="env9-")
u9 = []
diag_clear()
gl.DIAG = 60000
try:
    for url_, key_ in (("https://d.example", "ab cd"),
                       ("https://d.example", "abc\r\nX-Evil: 1"),
                       ("https://d.example", "ab\x01cd"),
                       ("https://d.example", u"kulcs\xe9"),
                       ("https://user:pw@d.example", "k"),
                       ("https://[::1]:8443", "k"),
                       ("https://d.example:80a", "k"),
                       ("https://d.example:99999", "k"),
                       ("https://d.ex ample/x", "k"),
                       ("ftp://d.example", "k"),
                       ("https://d.example:8443/sub", "good-Key_1.~")):
        online(u9_td)
        gl.up["url"], gl.up["key"] = url_, key_
        make_trk(os.path.join(u9_td, "20261009_100000.trk"), 3)
        try:
            pump()
            u9.append((len(_posts), gl.up["state"]))
        except Exception as e:
            u9.append(type(e).__name__)
finally:
    gl.DIAG = 0
    shutil.rmtree(u9_td, ignore_errors=True)
u9_diag = [l for l in diag_lines() if "env" in l]
diag_clear()
check("UPL-9: a bad API_KEY / GEO_URL sends nothing ('no .env'), a good "
      "one goes",
      u9 == [(0, "no .env")] * 10 + [(1, "ok")], repr(u9))
check("UPL-9: one diag line per bad value, naming the key, not the value",
      len(u9_diag) == 10 and all(("API_KEY" in l) != ("GEO_URL" in l)
                                 for l in u9_diag)
      and not any(s_ in l for l in u9_diag
                  for s_ in ("ab cd", "abc", "ab\x01", "kulcs", "user:",
                             "pw@", "::1", "80a", "99999", "ex ample",
                             "ftp")),
      repr(u9_diag))


def ctx_now():
    """(verify_mode, ca) of the SSLContext kept, or None."""
    c = getattr(gl, "_tls_ctx", [None])[0]
    return None if c is None else (c.verify_mode, c.ca)


# TLS-CTX-BOOT: up_reset() makes the SSLContext at boot, before the WiFi
# starts (made at the first POST it could grow the heap and pin that area)
n_made0 = len(_TlsCtx.made)
tls_ctx_reset()
online(up_td)
boot_ctx = getattr(gl, "_tls_ctx", [None])[0]
n_made1 = len(_TlsCtx.made)
gl.socket, gl.select = fake_sockmod, fake_sel
try:
    rv_sock[0] = RvSock(b"HTTP/1.1 201 Created\r\n\r\n", polls=0)
    gl._raw_post("https://d.example", b"{}", {}, 15)
finally:
    gl.socket, gl.select = real_mods[0], real_mods[1]
import inspect
run_src = inspect.getsource(gl.run)
check("TLS-CTX-BOOT: up_reset() makes the SSLContext before the WiFi; the "
      "POST uses it", n_made1 == n_made0 + 1 and boot_ctx is not None
      and boot_ctx is _TlsCtx.made[-1] and len(_TlsCtx.made) == n_made1
      and run_src.index("up_reset()") < run_src.index("wifi_start("),
      "%d %d %d" % (n_made0, n_made1, len(_TlsCtx.made)))

# TLS-CA: a CA_FILE that cannot be read (not ENOENT) or is empty: no POST
# ("ca err", a diag line, a fixed retry), never an unverified context;
# TLS-CA-NEW: a CA_FILE added, replaced (other size) or removed is picked
# up at the next POST, no reboot
ca_td = tempfile.mkdtemp(prefix="ca-")
ca_p = os.path.join(ca_td, "ca.der")
os.mkdir(ca_p)                           # open() fails: EISDIR, not ENOENT
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
gl.CA_FILE = ca_p
tls_ctx_reset()
_posts[:] = []
diag_clear()
gl.DIAG = 60000
try:
    make_trk(os.path.join(up_td, "20261009_100000.trk"), 3)
    pump()
    ca_r1 = (len(_posts), gl.up["state"], gl.up["next_at"] - _clock[0],
             ctx_now())
    os.rmdir(ca_p)
    open(ca_p, "wb").close()             # empty: a cut copy, not "no CA"
    pump()
    ca_r2 = (len(_posts), gl.up["state"], ctx_now())
    with open(ca_p, "wb") as f:
        f.write(b"\x30\x82der")
    pump()
    ca_r3 = (len(_posts), gl.up["state"], ctx_now())
    with open(ca_p, "wb") as f:
        f.write(b"\x30\x82other der")
    make_trk(os.path.join(up_td, "20261009_110000.trk"), 3)
    pump()
    ca_r4 = (len(_posts), ctx_now())
    os.remove(ca_p)
    make_trk(os.path.join(up_td, "20261009_120000.trk"), 3)
    pump()
    ca_r5 = (len(_posts), ctx_now())
finally:
    gl.CA_FILE = "/ca.der"
    tls_ctx_reset()
    gl.DIAG = 0
    shutil.rmtree(ca_td, ignore_errors=True)
ca_diag = [l for l in diag_lines() if l.startswith("upload ca err")]
diag_clear()
check("TLS-CA: unreadable or empty CA_FILE -> no POST, 'ca err', retry on the doubling "
      "backoff (a bad file stays bad: 30 s each kept the radio on), no unverified context",
      ca_r1 == (0, "ca err", gl.BACKOFF_START, None)
      and ca_r2 == (0, "ca err", None) and len(ca_diag) == 2,
      "%r %r %r" % (ca_r1, ca_r2, ca_diag))
check("TLS-CA-NEW: a readable CA_FILE verifies; replaced or removed it is "
      "read again without a reboot",
      ca_r3 == (1, "ok", (2, b"\x30\x82der"))
      and ca_r4 == (2, (2, b"\x30\x82other der")) and ca_r5 == (3, (0, None)),
      "%r %r %r" % (ca_r3, ca_r4, ca_r5))

# TLS-CA-OOM: modtls reports a failed allocation parsing the CA as
# ValueError("invalid cert"): out of memory only while the context is made
# and the IDF heap is low; else a bad file ("ca err", not in the ENOMEM run)
ca_td = tempfile.mkdtemp(prefix="ca-")
ca_p = os.path.join(ca_td, "ca.der")
with open(ca_p, "wb") as f:
    f.write(b"\x30\x82der")


class _BadCaTls(object):
    PROTOCOL_TLS_CLIENT, CERT_NONE, CERT_REQUIRED = 2, 0, 2

    class SSLContext(_TlsCtx):
        def load_verify_locations(self, cadata, /):   # (as modtls: no keyword)
            raise ValueError("invalid cert")


online(up_td)
saved_tls = sys.modules.get("tls")
sys.modules["tls"] = _BadCaTls
gl.CA_FILE = ca_p
tls_ctx_reset()
real_idf = gl.idf_heap
oom_res = []
try:
    tr = getattr(gl, "_tls_ready", None)
    for idf in ((30, 20), (157, 126)):
        gl.idf_heap = lambda idf=idf: idf
        gl.up["enomem"] = 2
        ok_ = tr(_clock[0]) if tr else None
        oom_res.append((ok_, gl.up["state"], gl.up["enomem"], ctx_now()))
    gl._post_phase[0] = "http"
    gl.idf_heap = lambda: (30, 20)
    later = gl._enomem(ValueError("invalid cert"))
finally:
    gl._post_phase[0] = None
    gl.idf_heap = real_idf
    sys.modules["tls"] = saved_tls
    gl.CA_FILE = "/ca.der"
    tls_ctx_reset()
    shutil.rmtree(ca_td, ignore_errors=True)
check("TLS-CA-OOM: ValueError making the context counts as out of memory "
      "only with the IDF heap low",
      oom_res == [(False, "low mem", 3, None), (False, "ca err", 0, None)]
      and later is False, "%r %r" % (oom_res, later))

# UPL-3: a CA_FILE over CA_MAX (a PEM bundle saved as ca.der) is not read:
# "ca err", not "low mem" (its f.read() hit MemoryError at every POST, a
# TLS reboot every few minutes for ever)
ca_td = tempfile.mkdtemp(prefix="ca-")
ca_p = os.path.join(ca_td, "ca.der")
with open(ca_p, "wb") as f:
    f.write(b"\x30\x82" + b"x" * gl.CA_MAX)
ca_reads = []


def _ca_open(name, mode="r", *a, **k):
    if name == ca_p:
        ca_reads.append(mode)
        raise MemoryError()
    return builtins.open(name, mode, *a, **k)


online(up_td)
gl.CA_FILE = ca_p
gl.open = _ca_open
tls_ctx_reset()
try:
    gl.up["enomem"] = 0
    ca_big = (gl._tls_ready(_clock[0]), gl.up["state"], gl.up["enomem"],
              ctx_now(), ca_reads)
finally:
    del gl.open
    gl.CA_FILE = "/ca.der"
    tls_ctx_reset()
    shutil.rmtree(ca_td, ignore_errors=True)
check("UPL-3: a CA_FILE over CA_MAX is not read: 'ca err', not the ENOMEM "
      "run", ca_big == (False, "ca err", 0, None, []), repr(ca_big))

# RTC: mbedTLS checks certificate dates against the board clock (2000-01-01
# at boot): set it from a valid GPS fix before a POST, once, again only when
# it drifted more than RTC_DRIFT s; no fix or a date outside 2020-2087: no
import datetime as _dt
saved_st = dict((k, gl.st.get(k)) for k in ("valid", "date", "time", "lat",
                                              "pos_at"))
rtc_res = []
rs = getattr(gl, "_rtc_sync", None)
try:
    def _fix(date, time_, valid=True):
        gl.st.update(valid=valid, date=date, time=time_, lat=47.1,
                     pos_at=_clock[0])
    RTC.dt, RTC.sets[:] = (2000, 1, 1, 5, 0, 0, 0, 0), []
    if hasattr(gl, "_rtc_set"):
        gl._rtc_set[0] = False
    wd = _dt.date(2026, 10, 31).weekday()
    _fix("2026-10-31", "12:00:00")
    if rs:
        rs(_clock[0])
        rs(_clock[0])                    # set already: nothing
        RTC.dt = (2026, 10, 31, wd, 12, 0, 3, 0)
        rs(_clock[0])                    # 3 s off: kept
        RTC.dt = (2026, 10, 31, wd, 11, 59, 50, 0)
        rs(_clock[0])                    # 10 s off: set again
    rtc_res.append(RTC.sets[:])
    RTC.sets[:] = []
    if hasattr(gl, "_rtc_set"):
        gl._rtc_set[0] = False
    for args in (("2026-10-31", "12:00:00", False), ("2099-01-01", "00:00:00"),
                 ("2019-12-31", "23:59:59"), (None, None)):
        _fix(*args)
        if rs:
            rs(_clock[0])
    rtc_res.append(RTC.sets[:])
    # through upload_tick: the clock is set before the POST
    online(up_td)
    gl.up["url"], gl.up["key"] = "https://d.example", "k"
    make_trk(os.path.join(up_td, "20261031_120000.trk"), 3)
    RTC.dt, RTC.sets[:] = (2000, 1, 1, 5, 0, 0, 0, 0), []
    if hasattr(gl, "_rtc_set"):
        gl._rtc_set[0] = False
    _fix("2026-10-31", "12:00:00")
    _posts[:] = []
    diag_clear()
    gl.DIAG = 60000
    pump()
    rtc_res.append((RTC.sets[:], len(_posts),
                    [l for l in diag_lines() if l.startswith("clock set")]))
finally:
    gl.st.update(saved_st)
    gl.DIAG = 0
    diag_clear()
check("RTC: the board clock is set from the GPS fix once, again past "
      "RTC_DRIFT", rtc_res[0] == [(2026, 10, 31, wd, 12, 0, 0, 0)] * 2,
      repr(rtc_res[0]))
check("RTC: no valid fix or a date outside 2020-2087 leaves the clock",
      rtc_res[1] == [], repr(rtc_res[1]))
check("RTC: upload_tick sets the clock before the POST (one diag line)",
      rtc_res[2] == ([(2026, 10, 31, wd, 12, 0, 0, 0)], 1,
                     ["clock set 2026-10-31T12:00:00Z"]), repr(rtc_res[2]))


# TLS out of memory TLS_REBOOT_N times in a row at home: a clean reboot
for n_ in os.listdir(up_td):
    os.remove(os.path.join(up_td, n_))
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
gl._wf.wifi["home"] = True
make_trk(os.path.join(up_td, "20261006_100000.trk"), 3)
_resets[:] = []
for _ in range(gl.TLS_REBOOT_N):
    _post_raise[0] = OSError(-0x7F00)
    try:
        pump()
    except SystemExit:
        break
    _clock[0] += 1000
check("TLS: ENOMEM TLS_REBOOT_N times at home -> one controlled reboot",
      len(_resets) == 1 and gl.up["enomem"] >= gl.TLS_REBOOT_N,
      "resets=%d enomem=%d" % (len(_resets), gl.up["enomem"]))
_post_raise[0] = None
gl._wf.wifi["home"] = False

# UPL-3: the TLS reboot is rate limited as the low-memory one: it writes
# LOWIDF_MARK, and after a boot it took, none before LOWIDF_REBOOT_GAP of
# uptime (a lasting cause, a CA_FILE too big for the heap or a chain over
# TLS_MIN_KB, rebooted every ~2.5 min for ever)
u3_mark = os.path.exists(gl.LOWIDF_MARK)
online(up_td)                            # the next boot takes the mark
gl.up["url"], gl.up["key"] = "https://d.example", "k"
gl._wf.wifi["home"] = True
make_trk(os.path.join(up_td, "20261006_100000.trk"), 3)
u3_saved = list(_gck._up)
_gck._up[:] = [0, _clock[0], 0]           # just booted
u3_boot = gl.up.get("lowidf_boot")
_resets[:] = []
u3_t = None
t0_ = _clock[0]
try:
    while _clock[0] - t0_ < gl.LOWIDF_REBOOT_GAP + 4 * gl.LOWIDF_RETRY:
        _post_raise[0] = OSError(-0x7F00)
        try:
            pump()
        except SystemExit:
            u3_t = _clock[0] - t0_
            break
        _clock[0] += gl.LOWIDF_RETRY
finally:
    _post_raise[0] = None
    gl._wf.wifi["home"] = False
    _gck._up[:] = u3_saved
check("UPL-3: a TLS reboot writes LOWIDF_MARK, the next waits "
      "LOWIDF_REBOOT_GAP of uptime",
      u3_mark and u3_boot is True and u3_t is not None
      and gl.LOWIDF_REBOOT_GAP <= u3_t <= gl.LOWIDF_REBOOT_GAP
      + gl.LOWIDF_RETRY and len(_resets) == 1,
      repr((u3_mark, u3_boot, u3_t, len(_resets))))
if os.path.exists(gl.LOWIDF_MARK):
    os.remove(gl.LOWIDF_MARK)

# ENOMEM-RUN: "in a row" means consecutive: another failure ends the run
for n_ in os.listdir(up_td):
    os.remove(os.path.join(up_td, n_))
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
gl._wf.wifi["home"] = True
make_trk(os.path.join(up_td, "20261006_110000.trk"), 3)
_resets[:] = []
seq = ([OSError(12)] * (gl.TLS_REBOOT_N - 1) + [OSError(113)]
       + [OSError(12)] * (gl.TLS_REBOOT_N - 1))
try:
    for e_ in seq:
        _post_raise[0] = e_
        try:
            pump()
        except SystemExit:
            break
        _clock[0] += 1000
finally:
    _post_raise[0] = None
    gl._wf.wifi["home"] = False
check("ENOMEM-RUN: ENOMEMs split by a network error never reboot",
      not _resets and gl.up["enomem"] == gl.TLS_REBOOT_N - 1,
      "resets=%d enomem=%d" % (len(_resets), gl.up["enomem"]))

# ENOMEM-LOWIDF: a low-idf episode away does not arm the ENOMEM reboot:
# the first ordinary network error at home is just a retry
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
make_trk(os.path.join(up_td, "20261006_120000.trk"), 3)
real_idf_ = gl.idf_heap
_resets[:] = []
try:
    gl._wf.wifi["home"] = False
    gl.idf_heap = lambda: (30, 20)
    pump()
    lowidf_away = gl.up["state"]
    gl.idf_heap = lambda: (157, 126)
    gl._wf.wifi["home"] = True
    _post_raise[0] = OSError(113)
    try:
        pump()
    except SystemExit:
        pass
finally:
    gl.idf_heap = real_idf_
    _post_raise[0] = None
    gl._wf.wifi["home"] = False
check("ENOMEM-LOWIDF: low idf away, then a net error at home: no reboot",
      lowidf_away == "low idf" and not _resets
      and gl.up["state"] == "err net", "resets=%d state=%s" % (
          len(_resets), gl.up["state"]))

# ENOMEM-CODES: mbedTLS ALLOC_FAILED as modtls raises them
gl._post_phase = getattr(gl, "_post_phase", [None])
gl._post_phase[0] = "http"
codes_ok = all(gl._enomem(OSError(c)) for c in (
    12, -0x7F00, -0x2880, -0x4D80, -0x3F80, -0x3D10, -(0x2180 + 0x6A)))
codes_no = not any(gl._enomem(OSError(c)) for c in (
    16, 106, 113, 104, 110, -0x7200, -0x2700))
check("ENOMEM-CODES: X509/ECP/PK and high+low ALLOC_FAILED codes count",
      codes_ok and codes_no)
gl._post_phase[0] = None
# ... and 16 (MPI_ALLOC_FAILED after modtls, also EBUSY) only from the
# TLS handshake
class RvTls16(RvTls):
    class SSLContext(RvTls.SSLContext):
        def wrap_socket(self, s, server_hostname=None):
            raise OSError(16)


class RvSock16(RvSock):
    def connect(self, addr):
        raise OSError(16)


online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
gl.socket, gl.select = fake_sockmod, fake_sel
real_hp = gl.HTTP_POST
gl.HTTP_POST = gl._raw_post
saved_tls = sys.modules.get("tls")
try:
    sys.modules["tls"] = RvTls16
    tls_ctx_reset()
    rv_sock[0] = RvSock(b"", polls=0)
    gl._http_post(10)
    in_tls = gl.up["enomem"]
    rv_sock[0] = RvSock16(b"", polls=0)
    gl._http_post(10)
    in_connect = gl.up["enomem"]
finally:
    gl.HTTP_POST = real_hp
    gl.socket, gl.select = real_mods[0], real_mods[1]
    if saved_tls is None:
        sys.modules.pop("tls", None)
    else:
        sys.modules["tls"] = saved_tls
    tls_ctx_reset()
check("ENOMEM-CODES: 16 counts from the TLS handshake, not from connect",
      in_tls == 1 and in_connect == 0, "%r %r" % (in_tls, in_connect))

# U-13: a request head over 512 B is read whole before the reply
class RvConn:
    def __init__(self, req):
        self.req, self.sent, self.closed = req, b"", False

    def settimeout(self, t):
        pass

    def recv(self, n):
        b, self.req = self.req[:n], self.req[n:]
        return b

    def sendall(self, b):
        self.sent += bytes(b)

    def close(self):
        self.closed = True


long_req = (b"GET /status.json HTTP/1.1\r\nHost: x\r\nCookie: "
            + b"a" * 900 + b"\r\n\r\n")
c = RvConn(long_req)
got = gl._web_read(c)
check("U-13: the whole request head is read (900 B cookie)",
      got == long_req and c.req == b"", "%d" % len(got))
gl._rcv.reset()
c = RvConn(b"")
gl._web_reply(c, b"GET /status.json HTTP/1.1")
head, _, jb = c.sent.partition(b"\r\n\r\n")
try:
    jd = json.loads(jb)
except ValueError:
    jd = None
check("WEB: the streamed JSON is valid; the closed connection ends it",
      jd is not None and b"Content-Length" not in head
      and b"Connection: close" in head
      and "bad_files" in jd and "satellites" in jd, repr(head[:200]))
sends = []


class RvConnN(RvConn):
    def sendall(self, b):
        sends.append(len(b))
        RvConn.sendall(self, b)
c = RvConnN(b"")
gl._web_reply(c, b"GET / HTTP/1.1")
check("WEB: the reply goes out in ~WEB_CHUNK sends, not one per piece",
      2 <= len(sends) <= 2 + len(c.sent) // gl.WEB_CHUNK
      and all(n <= gl.WEB_CHUNK + 600 for n in sends[1:]), repr(sends))
gl._fl[:] = [None, None]
calls = []
real_statvfs = os.statvfs
os.statvfs = lambda p: calls.append(p) or real_statvfs(up_td)
try:
    gl._flash_kb()
    gl._flash_kb()
    _clock[0] += 31000
    gl._flash_kb()
finally:
    os.statvfs = real_statvfs
check("WEB: free flash is read at most every 30 s", len(calls) == 2,
      repr(calls))

# WEB-PIECES: no multi-KB piece or buffer on the web path (the Python heap's
# largest free block can be ~2 KB): the diag tail goes out a line a piece,
# read line by line, and a piece over WEB_CHUNK is sent in slices of itself
wd_td = tempfile.mkdtemp(prefix="webdiag-")
saved_diag_file = gl.DIAG_FILE
gl.DIAG_FILE = os.path.join(wd_td, "diag.log")
with open(gl.DIAG_FILE, "w") as f:
    for i in range(60):
        f.write("up %d utc - nmea 1/0 %s\n" % (i, "x" * 140))
whole_reads = []


class LinesOnly(object):
    def __init__(self, f):
        self.f = f

    def seek(self, *a):
        return self.f.seek(*a)

    def readline(self):
        return self.f.readline()

    def read(self, *a):
        whole_reads.append(a)
        return self.f.read(*a)

    def close(self):
        self.f.close()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.f.close()


real_open = open
gl.open = lambda p, *a, **k: LinesOnly(real_open(p, *a, **k))
try:
    pieces = list(gl._web_json_parts(gl._web_rows(), gl._sv_list(), True))
finally:
    del gl.open
    gl.DIAG_FILE = saved_diag_file
wd = json.loads("".join(pieces))
check("WEB-PIECES: diag lines are pieces of their own, read in small blocks",
      wd["diag"] == ["up %d utc - nmea 1/0 %s" % (i, "x" * 140)
                     for i in range(45, 60)]
      and max(len(p) for p in pieces) < 400
      and all(r and r[0] <= 1024 for r in whole_reads),
      "%d %r" % (max(len(p) for p in pieces), whole_reads))
sends = []
kinds = []


class RvConnK(RvConnN):
    def sendall(self, b):
        kinds.append(type(b).__name__)
        RvConnN.sendall(self, b)
c = RvConnK(b"")
gl._web_send(c, "200 OK", "text/plain", ("a" * 10, "b" * 3000, "c" * 10))
check("WEB-PIECES: a piece over WEB_CHUNK goes out in WEB_CHUNK memoryview "
      "slices; nothing over WEB_CHUNK is sent",
      c.sent.partition(b"\r\n\r\n")[2] == b"a" * 10 + b"b" * 3000 + b"c" * 10
      and sends[1:] == [10, 1024, 1024, 952, 10]
      and set(kinds[1:]) == {"memoryview"}, "%r %r" % (sends, kinds))

# WEB-FILES: the file counts of the page are listed at most every 10 s
# (pending() and pending_bad() listed, sorted and built paths twice a poll)
fc_td = tempfile.mkdtemp(prefix="webfiles-")
for n in ("20261001_100000.trk", "20261001_110000.trk",
          "20261001_090000.trk.bad", "20261001_100000.trk.pos",
          "20261001_120000.trk"):
    open(os.path.join(fc_td, n), "w").close()
saved_log_dir, saved_log_file = gl.LOG_DIR, gl.log["file"]
gl.LOG_DIR = fc_td
gl.log["file"] = fc_td + "/20261001_120000.trk"   # being written
gl._fc[2] = None
# (the day history's own 30 s listing is not this one's: it ran or not as an
# earlier check left gl._hd; now it runs in r1, and only LOG_DIR's count)
gl._hd[1] = None
listings = []
real_listdir = os.listdir
os.listdir = lambda p: (p == fc_td and listings.append(p)) or real_listdir(p)
try:
    r1 = dict(gl._web_rows())
    r2 = dict(gl._web_rows())
    open(os.path.join(fc_td, "20261001_130000.trk"), "w").close()
    _clock[0] += 11000
    r3 = dict(gl._web_rows())
finally:
    os.listdir = real_listdir
    gl.LOG_DIR, gl.log["file"] = saved_log_dir, saved_log_file
check("WEB-FILES: files / bad files counted at most every 10 s",
      len(listings) == 2 and (r1["files"], r1["bad_files"]) == (2, 1)
      and (r2["files"], r3["files"], r3["bad_files"]) == (2, 3, 1),
      "%r %r %r %r" % (listings, (r1["files"], r1["bad_files"]),
                       r2["files"], r3["files"]))


# trk2gpx: .bad/.err files, damaged bytes, non-digit times
t_td = tempfile.mkdtemp(prefix="rev29t-")
t_bad = os.path.join(t_td, "20261029_101500.trk.bad")
with open(t_bad, "wb") as f:
    f.write(b"#TRK1\n47.5,19.0,100.0,0.9,20261029T101500Z\n"
            b"47.5,19.0,,,2026102XT101501Z\n"
            b"47.6,19.\xff1,,,20261029T101502Z\n#END\n")
saved_out = sys.stdout
sys.stdout = io.StringIO()
try:
    rc = trk2gpx.main(["trk2gpx.py", t_bad])
    gpx_out = sys.stdout.getvalue()
finally:
    sys.stdout = saved_out
check("trk2gpx: a .trk.bad converts; damaged bytes and bad times dropped",
      rc == 0 and gpx_out.count("<trkpt") == 1
      and "<name>20261029_101500</name>" in gpx_out, gpx_out[:300])
check("trk2gpx: a non-digit time is not a time",
      trk2gpx._iso("2026102XT101501Z") is None
      and trk2gpx._iso("20261029T101501Z") == "2026-10-29T10:15:01Z")
# a damaged byte 0x0D ('-' with bit 5 cleared) ends no line, as on the
# board (universal newlines split it into a phantom TRK1 point at 0.3,120);
# a cut-off last line ending in \r is still cut off
t_cr = os.path.join(t_td, "20261029_101501.trk.bad")
with open(t_cr, "wb") as f:
    f.write(b"#TRK2\n47.500010,\r0.300010,120.0,3.0,1.5,20261029T101501Z\n"
            b"47.5,19.0,100.0,3.0,1.5,20261029T101502Z\n"
            b"47.5,19.0,100.0,3.0,1.5,20261029T101503Z\r")
sys.stdout = io.StringIO()
try:
    rc = trk2gpx.main(["trk2gpx.py", t_cr])
    gpx_cr = sys.stdout.getvalue()
finally:
    sys.stdout = saved_out
check("trk2gpx: a byte 0x0D splits no line (only \\n ends one, as _rd_line)",
      rc == 0 and 'lon="120.000000"' not in gpx_cr
      and "10:15:03Z" not in gpx_cr and gpx_cr.count("<trkpt") <= 2,
      gpx_cr[:400])
# number fields float() takes that are no xsd:decimal are written as the
# logger's _ptnum writes them ("%.1f"), and so is a plain decimal not in
# that form ("100" as 100.0: the upload's _canon), one in it as written
g_num = trk2gpx.convert(["#TRK1\n", "47.5,19.0,1_0.0,0.9,20261029T101500Z\n",
                         "47.5,19.0,1e3,1E1,20261029T101501Z\n",
                         "47.5,19.0, 10.0 ,100,20261029T101502Z\n",
                         "#TRK2\n",
                         "47.5,19.0,-2.5,1e0,5_0,20261029T101503Z\n"], "x")
check("trk2gpx: ele/hdop/acc/speed are xsd:decimal (1_0.0, 1e3, ' 10.0 ')",
      "<ele>10.0</ele>" in g_num and "<ele>1000.0</ele>" in g_num
      and "<hdop>10.0</hdop>" in g_num and "<hdop>100.0</hdop>" in g_num
      and "<ele>-2.5</ele>" in g_num and "<esp:acc>1.0</esp:acc>" in g_num
      and "<esp:speed>50.0</esp:speed>" in g_num
      and not re.search(r">[^<]*[_eE ][^<]*</(ele|hdop|esp:)", g_num),
      g_num)
shutil.rmtree(t_td, ignore_errors=True)


# 2026-10-30: three WDT resets during uploads; GPS restart storms
class RvDog:
    def __init__(self):
        self.n = 0

    def feed(self):
        self.n += 1


saved_wdt = gl._wdt
dog = gl._wdt = RvDog()
try:
    # POST-1: a write that keeps saying "would block" times out, fed
    class RvNone:
        def __init__(self):
            self.calls = 0

        def write(self, b):
            self.calls += 1
            return None
    rn = RvNone()
    t0 = _clock[0]
    try:
        gl._io_write(rn, b"x" * 100)
        res = None
    except OSError as e:
        res = e.args[0]
    check("POST-1: a write stuck at 'would block' ends with ETIMEDOUT",
          res == 110 and _clock[0] - t0 >= gl.HTTP_TIMEOUT * 1000
          and dog.n > 10 and rn.calls < 5000, "%r %d %d" % (res, dog.n,
                                                             rn.calls))

    # POST-2: the guard feeds the dog until the deadline, then closes
    class RvClose:
        closed = 0

        def close(self):
            RvClose.closed += 1
    gl._guard["t"] = None
    sock = RvClose()
    gl._guard_start(sock, gl.HTTP_MAX)
    timer_ok = gl._guard["t"] is not None
    n0, h0 = dog.n, gl._guard["hits"]
    for _ in range(gl.HTTP_MAX // 1000 - 1):
        _clock[0] += 1000
        gl._guard_cb(None)
    fed_meanwhile = dog.n - n0
    closed_early = RvClose.closed
    _clock[0] += 2000
    gl._guard_cb(None)
    check("POST-2: the guard feeds the WDT, then closes a POST over HTTP_MAX",
          timer_ok and fed_meanwhile >= gl.HTTP_MAX // 1000 - 2
          and closed_early == 0 and RvClose.closed == 1
          and gl._guard["hits"] == h0 + 1 and gl._guard["until"] is None,
          "%d %d %d" % (fed_meanwhile, closed_early, RvClose.closed))

    # POST-3: _raw_post arms the guard and always disarms it
    rv_sock[0] = RvSock(b"", polls=0)
    gl.socket, gl.select = fake_sockmod, fake_sel
    sys.modules["tls"] = RvTls
    armed = []
    real_gs = gl._guard_start
    gl._guard_start = lambda s_, ms: (armed.append(ms), real_gs(s_, ms))
    try:
        try:
            gl._raw_post("https://d.example", b"{}", {}, 15)
        except Exception:
            pass
    finally:
        gl._guard_start = real_gs
        gl.socket, gl.select = real_mods[0], real_mods[1]
        sys.modules["tls"] = real_mods[2]
        tls_ctx_reset()
    check("POST-3: each POST is guarded and the guard is off afterwards",
          armed == [gl.HTTP_MAX] and gl._guard["until"] is None, repr(armed))
finally:
    gl._wdt = saved_wdt

# POST-4: an upload error goes to the diag log once per kind
diag_clear()
gl.DIAG = 60000
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
for _ in range(3):
    _post_raise[0] = OSError(116)
    gl._http_post(10)
_post_raise[0] = OSError(113)
gl._http_post(10)
gl._http_post(10)                        # a success clears it
_post_raise[0] = OSError(113)
gl._http_post(10)
errs = [l for l in diag_lines() if l.startswith("upload err")]
check("POST-4: upload errors in the diag log, one line per kind",
      errs == ["upload err OSError(116)", "upload err OSError(113)",
               "upload err OSError(113)"], repr(errs))
_post_raise[0] = None

# POST-5: the guard closing the socket while the headers are read keeps the
# 2xx; the next, unrelated error must not report "aborted after 60 s"
diag_clear()
real_hp = gl.HTTP_POST


def _post_guarded(url, data, headers, timeout):
    gl._guard["hits"] += 1               # fired in the header loop
    return FakeResp(201)


gl.HTTP_POST = _post_guarded
try:
    g_code = gl._http_post(10)[0]
finally:
    gl.HTTP_POST = real_hp
_post_raise[0] = OSError(-202)           # a DNS failure, seconds later
gl._http_post(10)
_post_raise[0] = None
g_lines = [l for l in diag_lines() if l.startswith("upload")]
check("POST-5: a guard hit on a 2xx is no 'aborted' line for the next error",
      g_code == 201 and g_lines == ["upload err OSError(-202)"],
      repr(g_lines))

# GPS-STORM: while it loops, setups are GPS_STORM_WAIT apart; diag lines
diag_clear()
gl._rcv.reset()
banner = b"FWVer R6.0.0.0Build3700"
gl._rcv.handle(banner)
calm = gl.st["setup_wait"]
for _ in range(gl._rcv.GPS_FLAP_RESTARTS):
    _clock[0] += 5000
    gl._rcv.handle(banner)
gl._rcv.handle(banner)
storm = gl.st["setup_wait"]
lines = diag_lines()
check("GPS-STORM: setups GPS_STORM_WAIT apart while the receiver loops",
      calm == gl._rcv.GPS_RETRY and storm == gl._rcv.GPS_STORM_WAIT
      and any(l.startswith("gps reset loop ") for l in lines),
      "%r %r %r" % (calm, storm, lines[-2:]))
gl.DIAG = 0
diag_clear()


# LOWIDF: no TLS try below TLS_MIN_KB; at home gc.collect() and wait first
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
make_trk(os.path.join(up_td, "20261007_100000.trk"), 3)
real_idf = gl.idf_heap
gl.idf_heap = lambda: (30, 20)
_posts[:] = []
_resets[:] = []
try:
    gl._wf.wifi["home"] = False
    pump()
    away = (len(_posts), gl.up["state"], len(_resets))
    gl._wf.wifi["home"] = True
    try:
        pump()
    except SystemExit:
        pass
    home = (len(_posts), len(_resets), gl.up["state"],
            gl.up["next_at"] - _clock[0])
finally:
    gl.idf_heap = real_idf
    gl._wf.wifi["home"] = False
check("LOWIDF: below TLS_MIN_KB no POST; away it waits, at home too at first",
      away == (0, "low idf", 0)
      and home == (0, 0, "low idf", gl.LOWIDF_RETRY),
      "%r %r" % (away, home))

# LOWIDF-WAIT: at home the reboot comes only after LOWIDF_WAIT of low idf
# with tracks waiting, and it tells the next boot (LOWIDF_MARK)
wait_ms = gl.LOWIDF_WAIT
mark = gl.LOWIDF_MARK
if os.path.exists(mark):
    os.remove(mark)
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
make_trk(os.path.join(up_td, "20261007_100000.trk"), 3)
gl.idf_heap = lambda: (30, 20)
gl._wf.wifi["home"] = True
_posts[:] = []
_resets[:] = []
steps = []
try:
    for dt in (0, wait_ms // 2, wait_ms // 2 - 1000, 2000):
        _clock[0] += dt
        try:
            pump()
        except SystemExit:
            pass
        steps.append(len(_resets))
finally:
    gl.idf_heap = real_idf
    gl._wf.wifi["home"] = False
check("LOWIDF-WAIT: at home a reboot only after LOWIDF_WAIT of low idf",
      steps == [0, 0, 0, 1] and not _posts and os.path.exists(mark),
      "%r posts %d mark %s" % (steps, len(_posts), os.path.exists(mark)))

# LOWIDF-RATE: after a low-idf reboot the next one waits LOWIDF_REBOOT_GAP
online(up_td)                            # up_reset at boot takes the mark
gl.up["url"], gl.up["key"] = "https://d.example", "k"
make_trk(os.path.join(up_td, "20261007_100000.trk"), 3)
gap_ms = gl.LOWIDF_REBOOT_GAP
took = (gl.up.get("lowidf_boot"), os.path.exists(mark))
saved_up = list(_gck._up)
_gck._up[:] = [0, _clock[0], 0]           # just booted
gl.idf_heap = lambda: (30, 20)
gl._wf.wifi["home"] = True
_resets[:] = []
t_boot = _clock[0]
t_reboot = None
retry_ms = gl.LOWIDF_RETRY
try:
    while _clock[0] - t_boot < gap_ms + 4 * retry_ms:
        try:
            pump()                       # low idf the whole time
        except SystemExit:
            t_reboot = _clock[0] - t_boot
            break
        _clock[0] += retry_ms
finally:
    gl.idf_heap = real_idf
    gl._wf.wifi["home"] = False
    _gck._up[:] = saved_up
check("LOWIDF-RATE: at most one low-idf reboot per LOWIDF_REBOOT_GAP",
      took == (True, False) and t_reboot is not None
      and gap_ms <= t_reboot <= gap_ms + retry_ms,
      "%r %r" % (took, t_reboot))
if os.path.exists(mark):
    os.remove(mark)

# LOWIDF-BACK: the IDF heap recovering ends the episode; a new one starts
# its LOWIDF_WAIT again
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
make_trk(os.path.join(up_td, "20261007_100000.trk"), gl.UPLOAD_BATCH * 3)
low_now = [True]
gl.idf_heap = lambda: (30, 20) if low_now[0] else (157, 126)
gl._wf.wifi["home"] = True
_resets[:] = []
_posts[:] = []
try:
    for dt, low_ in ((0, True),          # low: episode starts
                     (wait_ms - 1000, False),    # back: a POST goes
                     (2000, True),       # low again: a new episode
                     (wait_ms - 1000, True)):
        _clock[0] += dt
        low_now[0] = low_
        try:
            pump()
        except SystemExit:
            pass
finally:
    gl.idf_heap = real_idf
    gl._wf.wifi["home"] = False
check("LOWIDF-BACK: a recovered IDF heap restarts the LOWIDF_WAIT",
      not _resets and len(_posts) == 1, "resets %d posts %d" % (
          len(_resets), len(_posts)))

# LOWIDF-GC: a grown, now empty Python heap area goes back on gc.collect()
# (MicroPython 1.29 frees empty split-heap areas in the sweep): check again
# after a collect before giving up on TLS
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
make_trk(os.path.join(up_td, "20261007_110000.trk"), 3)
collected = [0]
real_collect = gl.gc.collect


def _collect():
    collected[0] += 1
    return real_collect()


gl.idf_heap = lambda: (157, 126) if collected[0] else (30, 20)
gl.gc.collect = _collect
_posts[:] = []
_resets[:] = []
try:
    gl._wf.wifi["home"] = True
    pump()
finally:
    gl.idf_heap = real_idf
    gl.gc.collect = real_collect
    gl._wf.wifi["home"] = False
check("LOWIDF-GC: low IDF heap -> gc.collect() first, then the upload goes",
      len(_posts) >= 1 and not _resets and gl.up["state"] != "low idf",
      "%d posts %d resets %r" % (len(_posts), len(_resets), gl.up["state"]))

# LOWPY: under TLS_MIN_PY_KB of free Python heap after the collect the POST
# waits ("low mem"): its allocations would grow the heap into the IDF block
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
lp_p = os.path.join(up_td, "20261007_120000.trk")
make_trk(lp_p, 3)
real_idf_info = getattr(gl, "_idf_info", None)
real_mem_free = gl.gc.mem_free
gl._idf_info = lambda: (157 * 1024, 126 * 1024)
gl.idf_heap = lambda: (157, 126)
gl.gc.mem_free = lambda: 126 * 1024 + 8000
_posts[:] = []
diag_clear()
gl.DIAG = 60000
try:
    pump()
    low = (len(_posts), gl.up["state"], os.path.exists(lp_p))
    lp_waits = [gl.up["next_at"] - _clock[0]]
    for _ in range(2):
        pump()
        lp_waits.append(gl.up["next_at"] - _clock[0])
    lp_wait_away = gl._wf._upload_wait(_clock[0])
    _lp_home = gl._wf.at_home
    gl._wf.at_home = lambda: True
    try:
        lp_home = []
        for _ in range(3):
            pump()
            lp_home.append(gl.up["next_at"] - _clock[0])
    finally:
        gl._wf.at_home = _lp_home
    gl.gc.mem_free = lambda: 126 * 1024 + 20000
    pump()
    ok_ = (len(_posts), os.path.exists(lp_p))
finally:
    gl.gc.mem_free = real_mem_free
    gl.idf_heap = real_idf
    if real_idf_info is None:
        del gl._idf_info
    else:
        gl._idf_info = real_idf_info
    gl.DIAG = 0
lp_diag = [l for l in diag_lines() if l.startswith("upload low mem")]
diag_clear()
check("LOWPY: below TLS_MIN_PY_KB free Python heap the POST waits, then goes",
      low == (0, "low mem", True) and ok_ == (1, False)
      and lp_diag == ["upload low mem 8000 B"], "%r %r %r" % (low, ok_,
                                                               lp_diag))
check("LOWPY-RETRY: low mem at home retries after LOWIDF_RETRY each time (no doubling); "
      "away (no reboot there) on the doubling backoff, and the radio waits it out",
      lp_home == [gl.LOWIDF_RETRY] * 3
      and lp_waits[0] == gl.BACKOFF_START and lp_waits[1] == 2 * lp_waits[0]
      and lp_waits[2] == 2 * lp_waits[1] and lp_wait_away > 0,
      repr((lp_waits, lp_home, lp_wait_away)))

# LOWPY-REBOOT: the Python heap low at home for LOWIDF_WAIT with tracks
# waiting reboots cleanly as a low IDF heap does (LOWIDF_MARK, at most one
# per LOWIDF_REBOOT_GAP); away it only waits


def _lp_run(home_, limit):
    """ms of low Python heap until the reboot, None if none in limit."""
    gl._wf.wifi["home"] = home_
    t0 = _clock[0]
    while _clock[0] - t0 <= limit:
        try:
            pump()
        except SystemExit:
            return _clock[0] - t0
        _clock[0] += retry_ms
    return None


if os.path.exists(mark):
    os.remove(mark)
gl._idf_info = lambda: (157 * 1024, 126 * 1024)
gl.idf_heap = lambda: (157, 126)
gl.gc.mem_free = lambda: 126 * 1024 + 4000
saved_up = list(_gck._up)
diag_clear()
gl.DIAG = 60000
_resets[:] = []
try:
    online(up_td)
    gl.up["url"], gl.up["key"] = "https://d.example", "k"
    make_trk(lp_p, 3)
    lpr_away = _lp_run(False, wait_ms + 4 * retry_ms)
    online(up_td)
    gl.up["url"], gl.up["key"] = "https://d.example", "k"
    make_trk(lp_p, 3)
    lpr_home = _lp_run(True, wait_ms + 4 * retry_ms)
    lpr_mark = os.path.exists(mark)
    lpr_diag = [l for l in diag_lines() if l.startswith("reboot low")]
    online(up_td)                        # the next boot takes the mark
    gl.up["url"], gl.up["key"] = "https://d.example", "k"
    make_trk(lp_p, 3)
    _gck._up[:] = [0, _clock[0], 0]       # just booted
    lpr_gap = _lp_run(True, gap_ms + 4 * retry_ms)
finally:
    gl.gc.mem_free = real_mem_free
    gl.idf_heap = real_idf
    if real_idf_info is None:
        del gl._idf_info
    else:
        gl._idf_info = real_idf_info
    gl.DIAG = 0
    gl._wf.wifi["home"] = False
    _gck._up[:] = saved_up
diag_clear()
if os.path.exists(mark):
    os.remove(mark)
check("LOWPY-REBOOT: low Python heap at home reboots after LOWIDF_WAIT "
      "(mark, diag line), away never",
      lpr_away is None and lpr_home is not None
      and wait_ms <= lpr_home <= wait_ms + retry_ms and lpr_mark
      and lpr_diag == ["reboot low mem 4000 B %d s" % (lpr_home // 1000)],
      "%r %r %r %r" % (lpr_away, lpr_home, lpr_mark, lpr_diag))
check("LOWPY-REBOOT: at most one low-heap reboot per LOWIDF_REBOOT_GAP",
      lpr_gap is not None and gap_ms <= lpr_gap <= gap_ms + retry_ms,
      repr(lpr_gap))
# LOWPY-FROZEN: with the logger frozen in (gps_frozen) the POST needs less
import importlib.util
sys.modules["gps_frozen"] = types.ModuleType("gps_frozen")
try:
    probe = _logger_copy("gps_logger_frozen_probe")
    fz_ = (getattr(probe, "FROZEN", None), probe.TLS_MIN_PY_KB)
finally:
    del sys.modules["gps_frozen"]
check("LOWPY-FROZEN: TLS_MIN_PY_KB is 8 on frozen firmware, 12 otherwise",
      fz_ == (True, 8) and (gl.FROZEN, gl.TLS_MIN_PY_KB)
      == (False, 12), "%r %r" % (fz_, gl.TLS_MIN_PY_KB))

# HEAP: gc.mem_free() includes the largest free IDF block (modgc.c), so the
# diag showed a flat "mem" while the heap doubled into the IDF heap.
# HEAP-B: to the byte, from esp32.idf_heap_info (not the KB-floored block)
real_idf_info = getattr(gl, "_idf_info", None)
gl._idf_info = lambda: (157 * 1024 + 300, 102400 + 700)
gl.idf_heap = lambda: (157, 100)
lines = []
real_dw = gl._diag_write
gl._diag_write = lines.append
try:
    ph = gl.py_heap()
    gl._diag(_clock[0])
    st_mem = dict(gl._web_rows())["mem"]
finally:
    gl.idf_heap = real_idf
    if real_idf_info is None:
        del gl._idf_info
    else:
        gl._idf_info = real_idf_info
    gl._diag_write = real_dw
check("HEAP: free and size of the Python heap without the IDF block",
      ph[1] == (65432 + 123456 - 103100) // 1024
      and " mem %d " % ph[0] in lines[0] and lines[0].endswith(" heap 83")
      and " idf 157/100 " in lines[0] and st_mem == ph[0],
      "%r %r" % (ph, lines))
check("HEAP-B: the IDF block comes off to the byte, not KB-floored",
      ph[0] == 123456 - 103100, "%r" % (ph,))

# HEAP-LINE: the upload console line shows the Python heap's own free bytes
# HEAP-GREW: a diag line names the upload step that grew the Python heap
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"
hg_p = os.path.join(up_td, "20261008_100000.trk")
make_trk(hg_p, 3)
heap_kb = [124]
real_mem_free, real_mem_alloc = gl.gc.mem_free, gl.gc.mem_alloc
gl.gc.mem_free = lambda: 30000 + 102900
gl.gc.mem_alloc = lambda: heap_kb[0] * 1024 - 30000
gl._idf_info = lambda: (157 * 1024, 102900)
real_rb_ = gl.read_batch


def _rb_grows(path, off=0, key=None):
    heap_kb[0] = 248                     # the read grew the heap
    return real_rb_(path, off, key)


gl.read_batch = _rb_grows
printed = []
real_print = (print if not isinstance(__builtins__, dict)
              else __builtins__["print"])


def _cap_print(*a, **k):
    printed.append(" ".join(str(x) for x in a))


diag_clear()
gl.DIAG = 60000
if isinstance(__builtins__, dict):
    __builtins__["print"] = _cap_print
else:
    __builtins__.print = _cap_print
try:
    pump()
finally:
    if isinstance(__builtins__, dict):
        __builtins__["print"] = real_print
    else:
        __builtins__.print = real_print
    gl.read_batch = real_rb_
up_lines = [l for l in printed if l.startswith("upload " + hg_p)]
check("HEAP-LINE: the upload line prints py_heap()[0], not gc.mem_free()",
      len(up_lines) == 1 and up_lines[0].split()[5] == "30000", repr(up_lines))
grew = [l for l in diag_lines() if l.startswith("heap grew")]
diag_clear()
# ... and in the TLS handshake of the real POST
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"


class RvTlsGrow(RvTls):
    class SSLContext(RvTls.SSLContext):
        def wrap_socket(self, s, server_hostname=None):
            heap_kb[0] = 300
            return s


heap_kb[0] = 248
gl.socket, gl.select = fake_sockmod, fake_sel
saved_tls = sys.modules.get("tls")
sys.modules["tls"] = RvTlsGrow
tls_ctx_reset()
real_hp = gl.HTTP_POST
gl.HTTP_POST = gl._raw_post
try:
    rv_sock[0] = RvSock(b"HTTP/1.1 201 Created\r\n"
                        b"Content-Type: application/json\r\n\r\n", polls=0)
    make_trk(hg_p, 3)
    pump()
finally:
    gl.HTTP_POST = real_hp
    gl.socket, gl.select = real_mods[0], real_mods[1]
    if saved_tls is None:
        sys.modules.pop("tls", None)
    else:
        sys.modules["tls"] = saved_tls
    tls_ctx_reset()
    gl.gc.mem_free, gl.gc.mem_alloc = real_mem_free, real_mem_alloc
    if real_idf_info is None:
        del gl._idf_info
    else:
        gl._idf_info = real_idf_info
    gl.DIAG = 0
grew = grew + [l for l in diag_lines() if l.startswith("heap grew")]
diag_clear()
check("HEAP-GREW: diag names the step that grew the heap (read, TLS)",
      grew == ["heap grew in read_batch to 248 KB",
               "heap grew in tls_wrap to 300 KB"]
      and not os.path.exists(hg_p), repr(grew))

# HEAP-LABELS: the connect phase and the whole POST have labels of their own
# (both were "http_post")
online(up_td)
gl.up["url"], gl.up["key"] = "https://d.example", "k"


class RvSockGrow(RvSock):
    def connect(self, addr):
        heap_kb[0] = 260                 # the TCP connect grew it
        RvSock.connect(self, addr)

    def readline(self, n=-1):
        heap_kb[0] = 280                 # the answer grew it
        return RvSock.readline(self, n)


heap_kb[0] = 248
gl.gc.mem_free = lambda: 30000 + 102900
gl.gc.mem_alloc = lambda: heap_kb[0] * 1024 - 30000
gl._idf_info = lambda: (157 * 1024, 102900)
gl.socket, gl.select = fake_sockmod, fake_sel
real_hp = gl.HTTP_POST
gl.HTTP_POST = gl._raw_post
diag_clear()
gl.DIAG = 60000
try:
    rv_sock[0] = RvSockGrow(b"HTTP/1.1 201 Created\r\n"
                            b"Content-Type: application/json\r\n\r\n", polls=0)
    make_trk(hg_p, 3)
    pump()
finally:
    gl.HTTP_POST = real_hp
    gl.socket, gl.select = real_mods[0], real_mods[1]
    gl.gc.mem_free, gl.gc.mem_alloc = real_mem_free, real_mem_alloc
    if real_idf_info is None:
        del gl._idf_info
    else:
        gl._idf_info = real_idf_info
    gl.DIAG = 0
grew = [l for l in diag_lines() if l.startswith("heap grew")]
diag_clear()
check("HEAP-LABELS: diag says 'connect' and 'post', not 'http_post' twice",
      grew == ["heap grew in connect to 260 KB",
               "heap grew in post to 280 KB"], repr(grew))


# GPS-STORM-END: quiet for GPS_STORM_QUIET after a storm -> set up soon
gl._rcv.reset()
_uart_rx[:] = []
banner = b"FWVer R6.0.0.0Build3700"
for _ in range(gl._rcv.GPS_FLAP_RESTARTS + 1):
    _clock[0] += 3000
    gl._rcv.handle(banner)
gl.st["setup_at"] = _clock[0]
storm_wait = gl.st["setup_wait"]
_uart_tx[:] = []
_clock[0] += gl._rcv.GPS_STORM_QUIET + gl._rcv.GPS_RETRY + 500
gl._rcv.gps_check(_clock[0])
sent = setup_cmds() > 0
check("GPS-STORM-END: after the storm the setup comes within ~15 s, not 30-60",
      storm_wait == gl._rcv.GPS_STORM_WAIT and sent, "%r %r" % (storm_wait, sent))

# STORM-END-NOACK: the last storm setup got no ACK, but the receiver took
# the blind burst (no extra sentence): quiet after the storm, it is still
# set up within GPS_RETRY, not after the doubled GPS_STORM_WAIT
gl._rcv.reset()
for _ in range(gl._rcv.GPS_FLAP_RESTARTS + 1):
    _clock[0] += 3000
    gl._rcv.handle(banner)
gl._rcv.uart.silent = True
try:
    gl._rcv.gps_setup()
finally:
    gl._rcv.uart.silent = False
noack = (gl.st["setup_ok"], gl.st["extra"], gl.st["setup_wait"])
_uart_tx[:] = []
_clock[0] += gl._rcv.GPS_STORM_QUIET + gl._rcv.GPS_RETRY + 500
gl._rcv.gps_check(_clock[0])
sent = setup_cmds() > 0
check("STORM-END-NOACK: unacknowledged last storm setup, quiet -> set up soon",
      noack == (False, 0, gl._rcv.GPS_STORM_WAIT) and sent, "%r %r" % (noack, sent))

# STORM-FIRST: the restart that makes it a storm already gets the storm wait
gl._rcv.reset()
for _ in range(gl._rcv.GPS_FLAP_RESTARTS):
    _clock[0] += 5000
    gl._rcv.handle(banner)
check("STORM-FIRST: the restart that declares the storm waits GPS_STORM_WAIT",
      gl.st["loops"] == 1 and gl.st["setup_wait"] == gl._rcv.GPS_STORM_WAIT,
      "loops=%d wait=%d" % (gl.st["loops"], gl.st["setup_wait"]))

# STORM-SPACED: restarts further apart than GPS_STORM_QUIET (12 s) each got
# a setup of their own: 50 restarts, 50 setups in 10 min, a third of the
# loop blocked. In a storm quiet is twice the last gap (up to
# GPS_STORM_WAIT): setups GPS_STORM_WAIT apart; restarts further apart
# than that are still each set up


def storm_run(gap):
    gl._rcv.reset()
    calls = []
    real = gl._rcv.gps_setup

    def fake():
        calls.append(_clock[0])
        gl.st.update(setup_at=_clock[0], extra=0, setup_ok=True, checked=True)

    gl._rcv.gps_setup = fake
    try:
        gl.st.update(setup_at=_clock[0], setup_ok=True, extra=0, checked=True)
        end = _clock[0] + 600000
        nxt = _clock[0]
        k = 0
        while _clock[0] < end:
            if _clock[0] >= nxt:
                gl._rcv.handle(banner)
                nxt += gap
            k += 1
            if k % 5 == 0:
                gl._rcv.handle(rv_nmea("GNRMC,120000.00,V,,,,,,,311026,,,N"))
            gl._rcv.gps_check(_clock[0])
            _clock[0] += 200
    finally:
        gl._rcv.gps_setup = real
    return len(calls)


s12, s40 = storm_run(12000), storm_run(40000)
check("STORM-SPACED: restarts 12 s apart: setups GPS_STORM_WAIT apart",
      s12 <= 600000 // gl._rcv.GPS_STORM_WAIT + 3 and s40 == 15,
      "12 s: %d setups for 50 restarts, 40 s: %d for 15" % (s12, s40))

# WRAP-GPS: ticks_ms wraps every 2**30 ms; the storm mark, old restart
# times and a satellite list must not read as fresh again 12.4 days later
TPW = 1 << 30
saved_td = time.ticks_diff
time.ticks_diff = lambda a, b: ((a - b + TPW // 2) & (TPW - 1)) - TPW // 2
try:
    gl._rcv.reset()
    for _ in range(2 * gl._rcv.GPS_FLAP_RESTARTS - 1):   # a storm + 4 restarts
        _clock[0] += 3000
        gl._rcv.handle(banner)
    gl.st.update(svs=[(k, 30, 40, 100, True, False, 0, 30, 0) for k in range(9)],
                 svs_at=_clock[0], used=7)
    base = _clock[0]
    loops0 = gl.st["loops"]
    for dt in (gl._rcv.GPS_FLAP_WINDOW + 10000,
               gl._rcv.TICKS_CAP + 10000):
        _clock[0] = base + dt
        gl._rcv.gps_check(_clock[0])
    _clock[0] = base + TPW + 5000            # all would read 5-30 s old
    used = gl._rcv.sv_used()
    gl._rcv.handle(banner)
    wrapped = (gl.st["setup_wait"], gl.st["loops"] - loops0, used)
finally:
    time.ticks_diff = saved_td
check("WRAP-GPS: storm mark, restart times, satellite list end, not wrap",
      wrapped == (gl._rcv.GPS_RETRY, 0, 7), repr(wrapped))



# PAGE: web.html draws the boxes from /status.json (node runs its view())
gl._rcv.reset()
gl.up_reset()
gl._wf.wifi_reset()
gl.st.update(rx=_clock[0], pos_at=_clock[0], valid=True, fixtype=3, quality=1,
             hdop=0.88199996, lat=47.1, lon=18.4)
gl.st["svs"] = [(16, 26, 0, 90, True, False, 0, 26, 21),
                (11, 12, 90, 250, False, False, 3, 12, 0),
                (5, 0, None, 0, False, False, 1, 0, 0)]
gl.st["svs_at"] = _clock[0]
gl.up["left"] = 120
gl._wf.wifi.update(state="connected", ssid="<x>", rssi=-75)
_diag_saved = gl._web_diag
gl._web_diag = lambda: ["up 60 utc 20261031T053014Z nmea 9/1 gpsboots 0 "
                         "loops 0 sats 21/13 fix 3D_fix hdop 0.9 points 4 "
                         "sent 0 wifi connected pulses 0 mem 27000 idf "
                         "157/20 heap 124", "boot cause 3 prev_up 600 mhz 80",
                         "upload ca err OSError(5)", "up 60 <b>"]
_idf_saved = gl.idf_heap
gl.idf_heap = lambda: (157, 144)
page_json = _web_json()
gl.idf_heap = _idf_saved
gl.st["valid"] = False
gl._wf.wifi.update(state="off", ssid=None, rssi=None)
gl.st["svs"] = None
page_json2 = _web_json()
# no HDOP yet (no GGA in the last STALE ms)
gl.st.update(pos_at=_clock[0], valid=True, fixtype=3, quality=1, hdop=None, lat=47.1,
             lon=18.4)
gl._web_diag = lambda: ["up 120 utc 20261031T130241Z nmea 72/0 gpsboots 0 "
                         "loops 0 sats 22/15 fix 3D_fix hdop None points 0 "
                         "sent 0 wifi connected pulses 0 mem 19280 idf "
                         "221/208 heap 62"]
page_json3 = _web_json()
gl._web_diag = _diag_saved
jd1, jd3 = json.loads(page_json), json.loads(page_json3)
check("PAGE: JSON is generated piece by piece (no list in RAM)",
      not isinstance(gl._web_json_parts(gl._web_rows(), gl._sv_list()), (list, tuple))
      and jd1["hdop"] == 0.88199996)
check("PAGE: status JSON has no field of the receiver this board does not have",
      not any(k in jd1 for k in ("hacc", "fix_src", "ubx")) and "nmea" in jd1
      and jd3["hdop"] is None, repr(sorted(jd1)))
gl._rcv.reset()
import re
import shutil
import subprocess
node = shutil.which("node")
if node is None:
    skip_check("PAGE", "node not installed")
else:
    here = os.path.dirname(os.path.abspath(__file__))
    out, raws = [], []
    for js in (page_json, page_json2, page_json3):
        r = subprocess.run([node, os.path.join(here, "web_page_test.js"),
                            os.path.join(here, "..", "web.html")],
                           input=js, capture_output=True, text=True)
        raws.append(r.stdout)
        try:
            # (an item's words joined by &nbsp;: the checks below read the
            # words, PAGE-NBSP the joins)
            out.append(json.loads(r.stdout.replace("&nbsp;", " ")))
        except ValueError:
            out.append({"error": r.stdout + r.stderr})
    v, v2, v3 = out
    try:
        nb_sys = json.loads(raws[0]).get("sys", "")
    except ValueError:
        nb_sys = ""
    nb_items = re.findall(r"<span>(.*?)</span>", nb_sys)
    check("PAGE-NBSP: a Logger item's words stay together (a phone broke "
          "\"-63 / dBm\" and \"35/93 / KB\"), only \" &middot; \" breaks, "
          "the Wi-Fi icon's tag untouched",
          nb_items and all(" " not in x.replace(" &middot; ", "").split("<svg")[0]
                           for x in nb_items)
          and "&nbsp;dBm" in nb_sys and "&nbsp;KB" in nb_sys
          and '<svg class="wi" viewBox="0 0 24 18">' in nb_sys,
          nb_sys[:600])
    sy, sy2, sy3 = v.get("sys", ""), v2.get("sys", ""), v3.get("sys", "")
    check("PAGE: the GPS receiver row shows HDOP, a dash without one; no "
          "accuracy tile",
          "&middot; HDOP -" in sy3 and "&middot; HDOP 0.88" in sy
          and "ACC" not in sy3, sy3[:400])
    check("PAGE: map ring from HDOP * UERE, coordinates +-that in m",
          v3.get("dom", {}).get("acc") == "36px"
          and v.get("coord", "").endswith("&plusmn;2.2 m"),
          repr((v3.get("dom", {}).get("acc"), v3.get("coord"),
                v.get("coord"))))
    # BOOT: when this run started (local time) and how long the one before
    # it lasted, until when; FIRMWARE: the build date, the commit after it
    # (RT2-8: the page takes its "now" when node runs, this test its own
    # before: across local midnight the two would disagree on "today", so the
    # run is repeated once when the day changed meanwhile)
    for _midnight in range(2):
        jb = json.loads(page_json)
        now_ = time.time()
        jb.update(uptime=10492, boot_cause=2, prev_uptime=150,
                  prev_run="2 min 30 s (last line x)",
                  prev_end=time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                         time.gmtime(now_ - 10492 - 30)),
                  fw="86fb9c8", fw_build=1793548800, ota="current",
                  battery="76 % (3.95 V)", vbat=3.95, vbat_swing=0.01, vbat_pct=76)
        rb_ = subprocess.run([node, os.path.join(here, "web_page_test.js"),
                              os.path.join(here, "..", "web.html")],
                             input=json.dumps(jb), capture_output=True,
                             text=True)
        if time.localtime()[:3] == time.localtime(now_)[:3]:
            break
    rbj = json.loads(rb_.stdout.replace("&nbsp;", " "))
    syb, dlb, upb = rbj.get("sys", ""), rbj.get("dl", ""), rbj.get("up", "")

    def _hm(t):
        # (the page puts the month and day before a time from another day)
        lt = time.localtime(t)
        same = lt[:3] == time.localtime(now_)[:3]
        return time.strftime("%H:%M" if same else "%m-%d %H:%M", lt)

    # (no Running: the top bar's UP is the uptime; the boot's time is
    # the Last boot's)
    boots = ['<div class=""><small>Last boot</small><b>hard reset &middot; %s</b>'
             '</div><div class=""><small>Previous run</small><b>2 min 30 s, until %s</b>'
             '</div>' % (_hm(x), _hm(x - 30))
             for x in (now_ - 10492, now_ - 10492 - 60)]
    fwl = ('<div class=""><i></i><b>Firmware</b><span>%s &middot; up to date</span></div>'
           % time.strftime("%Y-%m-%d %H:%M", time.localtime(1793548800)))
    check("PAGE-BOOT: the device strip shows the uptime with the boot's local "
          "time, the cause and the previous run up to when; Firmware the build "
          "date and 'up to date', the commit in the top bar; the battery a Logger row with its icon (amber to 20 %, red to 10 %)",
          any(b_ in dlb for b_ in boots) and fwl in syb
          and "Battery" not in dlb
          and '<div class=""><i></i><b>Battery</b><span><svg class="bi ok" viewBox="0 0 26 13">' in syb
          and 'width="12.9" height="7" rx="1"/></svg>76 % &middot; 3.95 V</span></div>' in syb
          and rbj.get("bq") == ["ok 17.0", "ok 12.9", "ok 3.6", "warn 3.4", "warn 2.0",
                                "bad 2.0", "bad 2.0"]
          and rbj.get("bdl", [""])[0]
          == '<div class=""><i></i><b>Battery</b><span>none &middot; on USB</span></div>'
          and rbj["bdl"][1].startswith('<div class="warn"><i></i><b>Battery</b><span><svg class="bi warn"')
          and rbj["bdl"][1].endswith('</svg>15 % &middot; ~45 min left &middot; 3.36 V</span><em>Warn</em></div>')
          and rbj["bdl"][2].startswith('<div class="bad"><i></i><b>Battery</b><span><svg class="bi bad"')
          and rbj["bdl"][2].endswith("<em>Error</em></div>")
          and upb.endswith("&middot; FW 86fb9c8")
          and rbj.get("unlabeled") == [],
          repr((dlb[:900], rbj.get("bq"), rbj.get("bdl"), syb[syb.find("Firmware") - 40:])))
    check("PAGE: the Logger labels every row, no UBX or fix source",
          v3.get("unlabeled") == [] and " ubx" not in sy3
          and "NAV-PVT" not in sy3, sy3[:1500])
    check("PAGE: the Logger rows - fix, sats used/seen, HDOP, waiting points, "
          "Wi-Fi with its arcs, % and dBm (amber when weak)",
          '<div class=""><i></i><b>GPS receiver</b><span>' in sy
          and "&middot; 3D fix &middot; 1/2 sats &middot; HDOP 0.88" in sy
          and "&middot; 120 waiting" in sy
          and '<div class="warn"><i></i><b>Wi-Fi</b><span><svg class="wi" viewBox="0 0 24 18">'
              '<circle cx="12" cy="15.5" r="2"/><path class="on" d="M8.5 12.5A5 5 0 0 1 15.5 12.5"/>'
              '<path d="M5.6 9.6A9 9 0 0 1 18.4 9.6"/><path d="M2.8 6.8A13 13 0 0 1 21.2 6.8"/>'
              '</svg>&lt;x&gt; &middot; 50 % weak &middot; -75 dBm</span><em>Warn</em></div>' in sy,
          sy[:1200])
    check("PAGE: no fix amber, WiFi off shows the state, map says NO FIX",
          '<div class="warn"><i></i><b>GPS receiver</b>' in sy2
          and "<b>Wi-Fi</b><span>off</span>" in sy2
          and v2.get("coord", "").startswith("NO FIX")
          and v.get("coord", "").startswith("47.10000&deg; N  18.40000&deg; E")
          and "NO SATELLITE LIST" in v2.get("sig", ""), sy2[:600])
    check("PAGE: sky radar - horizon east at x 90, zenith centre, hollow unused",
          '<circle class="g0" cx="90" cy="0" r="3.4"><title>GPS 16 26 dBHz'
          in v.get("dots", "")
          and '<circle class="g3 u" cx="0" cy="0" r="2.4">' in v.get("dots", "")
          and "SBAS 5" not in v.get("dots", "-")
          and v.get("skyh") == "Sky <b>1 used / 3</b>",
          v.get("dots", "")[:300])
    # PAGE-SIGNAL: in words, not dB-Hz (Bator: "what is a dB-Hz? in human
    # language"): an overall grade, how many in use are strong / fair /
    # weak, how many more are in view; a bar each satellite in use,
    # strongest first (the sky plot shows the rest: A+C, 2026-11-10)
    sg, sgn = v.get("sig", ""), v.get("sgn", "")
    check("PAGE-SIGNAL: overall grade and counts in words, a bar a "
          "satellite in use (the others only counted), no dB-Hz",
          '<b class="q-fair">Fair overall</b>' in sgn
          and "0 strong, 1 fair, 0 weak" in sgn
          and "in view" not in sgn
          and ("2 more heard, not in use" in sgn
               or ("more heard, not in use" in sgn
                   and " in the sky without a signal" in sgn)
               or "2 in the sky without a signal" in sgn)
          and sg == '<p><span>GPS 16<b>&#9733;</b></span><s class="q-fair" '
          'style="width:52%"></s></p>'
          and "1 dual-band" in sgn
          and "dB" not in sg + sgn, (sg[:400], sgn))
    check("PAGE: Logger - every JSON key labelled, escaped; a row a "
          "subsystem in its tone, the word only when not nominal, the count "
          "OK in the heading; the drive the free flash holds as the number; "
          "a silent GPS link an error",
          v.get("unlabeled") == [] and re.match(r'<span class="bad">\d/\d OK</span>$', v.get("hok", ""))
          and "of driving fits in the free flash</em></p>" in sy
          and "&lt;x&gt;" in sy and "<x>" not in sy
          and "<b>Upload</b><span>idle" in sy
          and '<div class="bad"><i></i><b>GPS link</b><span>no frame yet' in sy
          and "<em>Error</em>" in sy
          and '<div class=""><i></i><b>Memory</b><span>IDF 144 KB of 157' in sy
          and "Nominal" not in sy,
          repr((v.get("unlabeled"), v.get("hok"))) + sy[:1500])
    # PAGE-EV: the Event log aggregates the whole diag log on the board
    # (tests/web_page_test.js feeds a canned 3 h log, Budapest time)
    ev = v.get("ev", {})
    evw = ev.get("view", {})
    check("PAGE-EV: the harness ran the Event log (no error)",
          "error" not in ev and evw, repr(ev.get("error", ""))[:600])
    check("PAGE-EV: header - the window in local time and its length",
          evw.get("evs") == "10:00&ndash;12:59 &middot; 2 h 59 min",
          repr(evw.get("evs")))
    evk = evw.get("evk", "")
    check("PAGE-EV: the summary - 3D fix % of the status lines (2 after a "
          "boot without utc counted), no fix as a duration summed from up "
          "(30 lines a minute apart, the 2 after the boot at up 30: 30 s "
          "each), boots with power-on, updates once each with the failures",
          ev.get("lines") == 166
          and '<div class="t-ok"><small>3D fix</small><b>81 %</b><em>of minutes'
              '</em></div>' in evk
          and '<div class="t-warn"><small>No fix / no data</small><b>31<em>'
              'min</em></b></div>' in evk
          and "<small>Boots</small><b>3</b><em>1 power-on</em>" in evk
          and '<div class="t-warn"><small>Updates</small><b>2</b><em>1 failed'
              '</em></div>' in evk, evk)
    ev_n = {"crash": 1, "bug": 2, "gloop": 4, "gsil": 2, "track": 1,
            "full": 1, "upl": 3, "ota": 2, "otax": 1, "reboot": 1,
            "tback": 1, "wfail": 4, "wlost": 1, "low": 1, "setup": 5,
            "boot": 2, "wback": 1, "stay": 1, "grx": 2,
            "other": 2}
    # (no "env": its 2 lines came before the last boot, whose notes Config
    # shows; PAGE-ENV-BOOT)
    # the latest first; at the same last time by severity, then count
    ev_order = ["boot", "grx", "ota", "upl", "bug", "crash", "track", "full",
                "setup", "otax", "reboot", "tback", "wlost", "low",
                "wback", "stay", "other", "gsil", "gloop", "wfail"]
    lms = ev.get("lastMs") or []
    check("PAGE-EV: groups - counts by kind ('(+N more)', '(N more)' and "
          "'N more windows' counted, an update once however many lines), "
          "the 2 lines after the last status line pending and shown, rows "
          "by the last time seen (latest first), then severity and count",
          ev.get("n") == ev_n and ev.get("pend") == 2
          and ev.get("order") == ev_order
          and len(lms) == len(ev_order) and None not in lms
          and all(lms[i] >= lms[i + 1] for i in range(len(lms) - 1))
          and lms[0] > lms[-1]
          and ev.get("viewN") == [ev_n[k] + (k in ("boot", "grx"))
                                  for k in ev_order],
          repr((ev.get("n"), ev.get("pend"), ev.get("order"),
                ev.get("viewN"))))
    det = ev.get("det", {})
    check("PAGE-EV: details - silent time summed from 'gps back after N s', "
          "the updates in order with the rolled back one, WiFi SSID, status "
          "and mean time, boots, reset loop, Other",
          "3 min 20 s in total" in det.get("gsil", "")
          and "a3f2271 &rarr; 69f8c15" in det.get("ota", "")
          and "1 rolled back" in det.get("ota", "")
          and det.get("wfail", "").startswith(
              "krumpli &middot; status 201<em> &middot; 12 s each")
          and det.get("boot", "").startswith(
              "1 power-on &middot; 2 reset<em> &middot; longest run 7 h 26 min")
          and det.get("gloop", "").startswith("5 restarts in 6 s")
          and det.get("other", "") == "clock set, heap grew"
          and "3 points dropped" in det.get("full", ""), repr(det))
    sp = ev.get("spark", {})
    check("PAGE-EV: per-hour sparkline buckets over the window (local "
          "10, 11, 12 h), each event at the next status line's time, the "
          "pending ones at the last; last seen",
          sp.get("wfail") == [4, 0, 0] and sp.get("gsil") == [0, 2, 0]
          and sp.get("boot") == [1, 1, 1] and sp.get("ota") == [0, 1, 1]
          and sp.get("gloop") == [4, 0, 0]
          and ev.get("last", {}).get("wfail") == "10:31"
          and ev.get("last", {}).get("boot") == "12:59"
          and ev.get("last", {}).get("ota") == "12:11",
          repr((sp, ev.get("last"))))
    # PAGE-TELE: position accuracy as a dot matrix (the "Orbital Systems"
    # matrix Bator picked, kept in A+C): a column a time slice, taller =
    # smaller HDOP, red = no fix; the typical accuracy in metres over it;
    # the receiver's silent minutes and broken sentences in the summary
    evt = evw.get("evt", "")
    _dm = evt[evt.find('<div class="dm">'):evt.find('<div class="lk">')]
    _lk = evt[evt.find('<div class="lk">'):evt.find('<div class="mk">')]
    check("PAGE-TELE: accuracy matrix and its typical value, the silent "
          "minutes in 1 drop-out, broken sentences",
          _dm.count("<i") == 36 and _dm.count('<i class="x">') >= 1
          and '<p class="big">&plusmn;3 m<em>typical &middot; 56 % within &plusmn;5 m</em></p>' in evk
          and "<small>Receiver silent</small><b>9<em>min</em></b><em>1 drop-out</em>" in evk
          and "<small>Broken NMEA</small><b>5</b><em>1 in 18\u202f361</em>" in evk
          and "<svg" not in evt,
          (evk[:600], evt[:600]))
    # (Bator: "with no scale, how do I know when it happened?") the link
    # is a strip under the accuracy matrix on its time axis, a cell a
    # column (red where no data came), a mark with its start time under each
    # drop-out, and the drop-outs head the list with their times and length
    evg = evw.get("evg", "")
    check("PAGE-TELE: the link strip shares the matrix's columns and time "
          "axis, a mark with the start time under each drop-out; the "
          "drop-out heads the list with its start, end and length",
          _lk.count("<i") == 36 and _lk.count('class="rd"') >= 1
          and '<div class="mk"><span style="left:' in evt
          and '"><i></i>11:00</span>' in evt
          and evg.startswith('<div class="er t-warn"><time>11:00</time><span>Receiver silent '
                             '<em>until 11:09</em></span><i class="sk"></i><b>9 min</b></div>'),
          (evt[-900:], evg[:300]))
    check("PAGE-EV: the list - a row a kind with its name, detail, "
          "per-hour sparkline, count and last seen",
          # (the minor kinds - Receiver start, Stay, Other - one
          # "Minor" row at the end: 22 rows before; no Config: its lines
          # came before the last boot)
          evg.count('<div class="er') == 19
          and re.search(r'<div class="er t-mut"><time>[^<]*</time><span>Minor <em>Receiver start 3 '
                        r'&middot; Stay 1 &middot; Other 2</em></span><i class="sk"></i><b>6</b></div>$',
                        evg) is not None
          and evg.count("t-mut") == 1
          and re.search(r'<div class="er t-bad"><time>10:46</time><span>GPS reset loop <em>'
                        r'[^<]*(<em>[^<]*</em>)?</em></span><i class="sk">.*?</i><b>4</b></div>', evg)
          is not None, evg[:900])
    check("PAGE-EV: empty states - reading, and an empty log",
          "reading" in ev.get("empty", {}).get("evs", "")
          and "THE DIAGNOSTIC LOG IS EMPTY" in ev.get("none", {}).get(
              "evg", ""), repr((ev.get("empty"), ev.get("none")))[:400])
    ln = ev.get("lens") or [0, 0, 0]
    check("PAGE-EV-LOAD: after the first status, /diag?f=1 page by page "
          "(bytes counted, x-user-defined), then f=0; a minute later f=0 "
          "from where it got to; a smaller f=0 (rotated) reads both again "
          "from 0, the counts rebuilt, not added",
          ev.get("urls") == [
              "/diag?f=1&o=0", "/diag?f=1&o=5000", "/diag?f=0&o=0",
              "/diag?f=0&o=%d" % ln[1], "/diag?f=0&o=%d" % (ln[1] + ln[2]),
              "/diag?f=1&o=0", "/diag?f=1&o=16384", "/diag?f=0&o=0"]
          and "x-user-defined" in (ev.get("mime") or "")
          and ev.get("load1") == [False, True, 166, 0]
          and ev.get("load2") == [2, [ln[1] + ln[2], ln[0]]]
          and ev.get("rot") == [168, 2, True, False]
          and "81 %</b><em>of minutes" in ev.get("kpi1", "")
          and "GPS reset loop" in ev.get("grp1", ""),
          repr({k: ev.get(k) for k in ("urls", "load1", "load2", "rot",
                                       "lens", "mime")}))
    check("PAGE-EV-LOAD: no diag.1 (a 404) goes on to diag.log; a UTF-8 "
          "SSID arrives one char a byte, is shown decoded, the offset in "
          "bytes",
          ev.get("no404") == ["/diag?f=1&o=0", "/diag?f=0&o=0"]
          and (ev.get("utf") or [0, 1])[0] == (ev.get("utf") or [0, 1])[1]
          and (ev.get("utf") or [0, 0, False])[2] is True,
          repr((ev.get("no404"), ev.get("utf"))))
    # PAGE-EV-KINDS: one line of every diag format gps_logger.py writes;
    # the important ones in their own kind (the display's backlight too),
    # Other only for the clock and the heap notes. Every format in the source must have a sample here
    ev_samples = [
        ("gps reset loop 5 restarts in 6 s", "gloop"),
        ("gps reset loop 3 more windows", "gloop"),
        ("gps refused CFGMSG,0,7,5", "setup"),
        ("gps systems h135155", "grx"),
        ("gps refused CFGSYS,h135155", "setup"),
        ("gps GPS_SYS sent 3 times this boot: not again", "grx"),
        ("env WPA2_2 not read (.env read part way, or its line garbled): SSID2 dropped", "env"),
        ("env UPLOAD_UNVERIFIED not read (.env read part way, or its line garbled): 0, "
         "UPLOAD_AWAY_UNVERIFIED not used", "env"),
        ("env SSID_HOME: its comment not UTF-8, dropped", "env"),
        ("gps setup lost: no GST", "setup"),
        ("gps setup not taken: no GST (2 more)", "setup"),
        ("gps silent 60 s, no bytes from the receiver", "gsil"),
        ("gps back after 75 s", "gsil"),
        ("boot cause 1 prev_up 26731 mhz 160 mem 12912", "boot"),
        ("heap grew in connect to 66 KB", "other"),
        ("env SSID2: an SSID already set above, ignored", "env"),
        ("env WPA2_2 empty: SSID2 is tried as an open network", "env"),
        ("env FOO ignored (SSID, SSID2, SSID3 and WPA2, WPA2_2, WPA2_3 "
         "only)", "env"),
        ("env DIAG not 0 or 10-3600 s, using 60 s", "env"),
        ("env a key not plain ASCII, its line skipped", "env"),
        ("env WEB_TOKEN: its key not plain ASCII, its line skipped", "env"),
        ("env NTP_SERVER not UTF-8, skipped", "env"),
        ("env read stopped by MemoryError, the rest skipped", "env"),
        ("wifi fail krumpli status 201 after 12000 ms (+2 more)", "wfail"),
        ("wifi back krumpli after 2 min 05 s, 3 failed tries, rssi -60",
         "wback"),
        ("wifi lost krumpli rssi -62", "wlost"),
        ("track write failing 20261102_100000.trk new 20261102_100100.trk",
         "track"),
        ("track create failing 20261102_100000.trk new x.trk", "track"),
        ("track write error 3 OSError(28) 20261102_100000.trk", "track"),
        ("track hist error 2 OSError(28) close", "track"),
        ("time back 20261102T100500Z 20261102T100400Z", "tback"),
        ("stay left wifi aps 3 scans 6", "stay"),
        ("stay end recede far 212", "stay"),
        ("stay end: home without a fix", "stay"),
        ("stay home: wifi, the fix lost at the door", "stay"),
        ("stay home: wifi, the fix lost at the door, unconfirmed", "stay"),
        ("stay end: home without a fix, 2184 m from home", "stay"),
        ("stay away kept 12 out 0", "stay"),
        ("stay moved 74 m", "stay"),
        ("stay drift dropped 34 lines at home", "stay"),
        ("stay kept: home in range", "stay"),
        ("track full 20261102T1000-20261102T1005 drop 3", "full"),
        ("upload: /gpx/20261102_100000.trk cannot be deleted, parked as "
         ".err", "track"),
        ("upload ca err OSError(5)", "upl"),
        ("env read stopped by OSError 5, the rest skipped", "env"),
        ("bug home aps not saved OSError(28)", "bug"),
        ("upload: /gpx/20261102_100000.trk sent, its .pos not written "
         "OSError(5): held", "track"),
        ("web error listen OSError(23)", "bug"),
        ("web error listen socket poll 8: opened again", "bug"),
        ("bug home aps not read OSError(5): kept as it is this boot", "bug"),
        ("bug home pos not read OSError(5): kept as it is this boot", "bug"),
        ("bug home pos not saved OSError(28)", "bug"),
        ("bug ota seen not saved OSError(28)", "bug"),
        ("ota build 1793548800: older than build 1793548900 seen signed, "
         "refused", "otax"),
        ("ota build 1793548800: /ota.seen not read, refused", "otax"),
        ("track dir error OSError(5)", "track"),
        ("upload err unverified: not verified TLS (tls off, UPLOAD_UNVERIFIED=0): "
         "put /ca.der on the board, or UPLOAD_UNVERIFIED=home|1 in .env", "upl"),
        ("upload GEO_URL http: in the clear, uploads off", "env"),
        ("ota abc1234 steps failed 5 times (OSError(5,)): pending ended, the "
         "rest at the next boot", "otax"),
        ("bug ota boot OSError(5)", "bug"),
        ("bug diag rotate failed OSError(5), 160 KB dropped", "bug"),
        ("clock set 2026-11-02T11:38:31Z", "other"),
        ("clock ntp 2026-11-02T11:38:31Z", "other"),
        ("tft light 0", "disp"),
        ("tft light 100", "disp"),
        ("upload err html 403 (captive portal?)", "upl"),
        ("upload err not json 204 (captive portal?)", "upl"),
        ("upload err head not read 201", "upl"),
        ("upload: /gpx/20261102_100000.trk unreadable, parked as .err",
         "track"),
        ("upload: /gpx/20261102_100000.trk unreadable, not parked "
         "OSError(5)", "track"),
        ("upload GEO_URL https without /ca.der: the server is not "
         "verified", "env"),
        ("upload aborted after 120 s", "upl"),
        ("upload err OSError(113)", "upl"),
        ("reboot tls memory 3", "reboot"),
        ("reboot low idf 40 KB 300 s", "reboot"),
        ("reboot guarded memory upload", "reboot"),
        ("battery empty 2.97 V, sleeping", "batt"),
        ("battery empty 2.97 V, sleeping, close failed, 40 lines lost", "batt"),
        ("battery empty 2.97 V, sleeping, close failed OSError(28,), 40 lines "
         "lost", "batt"),
        ("battery empty 2.91 V at boot, sleeping", "batt"),
        ("battery empty 2.90 V at boot, on USB, not sleeping", "batt"),
        ("battery empty 2.88 -> 2.92 V at boot, charging, not sleeping", "batt"),
        ("battery empty 2.96 V at boot, charging since 2.88 V, not sleeping", "batt"),
        ("battery empty 2.90 V, on USB, not sleeping", "batt"),
        ("battery empty 2.95 V, charging, not sleeping", "batt"),
        ("battery jump up 188 mV, 3.88 V, samples again, time left held", "bstat"),
        ("battery jump down 188 mV, 3.70 V, samples again, hold ended "
         "(+2 more)", "bstat"),
        ("battery rise 36 mV, 3.51 V, time left held", "bstat"),
        ("battery hold ended: 3471 mV, under 3474 mV where the lift began",
         "bstat"),
        ("battery hold ended after 60 min", "bstat"),
        ("battery off the top 4.05 V, samples again", "bstat"),
        ("battery off the top 4.00 V, samples again, hold ended", "bstat"),
        ("battery none, samples again, hold ended", "bstat"),
        ("battery knee 3.27 V, a jump down 46 mV kept: the cell's fall",
         "bstat"),
        ("upload API_KEY in .env: a space, control or non-ASCII character",
         "env"),
        ("upload GEO_URL in .env: not http(s)://host[:port][/path]", "env"),
        ("upload low idf 40 KB", "low"),
        ("upload low mem 9000 B", "low"),
        ("ota a3f2271 page /web.html.gz not put up: OSError(28)", "otax"),
        ("ota: manifest fields refused", "otax"),
        ("ota: waiting for GNSS time", "otax"),
        ("ota build 1793548800: manifest hmac does not match", "otax"),
        ("ota a3f2271: download 404, sha256 mismatch", "otax"),
        ("ota a3f2271 installed (was 2e8bc6e), rebooting", "ota"),
        ("ota a3f2271 booted, checking", "ota"),
        ("ota note unreadable, dropped (running 2e8bc6e)", "otax"),
        ("ota a3f2271 install cut before set_boot (a power-off): dropped, no try "
         "(running 2e8bc6e)", "otax"),
        ("ota dl note not written: OSError(28)", "otax"),
        ("ota build 1793548800 install cut by a reset (2 in a row): next in 60 min", "otax"),
        ("ota bad mark 1793548800 OSError(28,)", "otax"),
        ("ota a3f2271 set to boot, not run yet: rebooting into it", "ota"),
        ("ota a3f2271 crashed, rolled back by the bootloader: bad (running "
         "2e8bc6e)", "ota"),
        ("ota a3f2271 rolled back after no fix, 3 times: bad (running "
         "2e8bc6e)", "ota"),
        ("ota a3f2271 rolled back after no upload, tried again in 60 min "
         "(running 2e8bc6e)", "ota"),
        ("ota a3f2271 ok", "ota"),
        ("ota a3f2271 no fix in 900 s, rolling back, bad", "ota"),
        ("ota a3f2271 rolled back after a power-off, 2 times: held 24 h "
         "(running 2e8bc6e)", "ota"),
        ("ota a3f2271 no wifi in 600 s, rolling back, held", "ota"),
        ("ota a3f2271 booted, confirming again", "ota"),
        ("ota a3f2271 not confirmed: OSError(-1)", "otax"),
        ("ota tries 1793548800 not written: OSError(28)", "otax"),
        ("ota mark valid not written: OSError(28)", "otax"),
        ("ota cannot move aside /gps_logger.mpy: OSError(13)", "otax"),
        ("crash boot 2 ImportError('no module named x')", "crash"),
        ("crash boot fail 5: REPL, one more start in 30 min", "crash"),
        ("ota: uploads stuck 6 h (err 503), checking anyway", "otax"),
        ("ota error OSError(-202)", "otax"),
        ("web error KeyError('y')", "bug"),
        ("bug upload ValueError('x')", "bug"),
        ("bug tft OSError(5)", "bug"),
        ("bug tft sign AttributeError(\"no attribute 'empty'\")", "bug"),
        ("bug vbat OSError(116)", "bug"),
        ("bug vbat boot RuntimeError('adc')", "bug"),
        ("bug gps tx OSError(22)", "bug"),
        ("bug keepalive OSError(28)", "bug"),
        ("bug nmea RMC TypeError('x')", "bug"),
        ("bug gps setup TypeError('x')", "bug"),
        ("crash up 3600 MemoryError()", "crash"),
        ("up 60 utc - nmea 0/0 gpsboots 0 loops 0 sats 0/None fix "
         "No_data! hdop None points 0 sent 0 wifi off pulses 0 mem 27000 "
         "idf None/None heap 124", "status"),
        ("up 120 utc - nmea 0/0 gpsboots 0 loops 0 sats 0/None fix "
         "No_data! hdop None points 0 sent 0 wifi off pulses 0 mem 27000 "
         "idf None/None heap 124 bugs upload:3,wifi:1 diag_errs 2", "status")]
    ev_src = ""
    for n_ in ("gps_logger.py", "gps_receiver.py"):   # (the receiver's lines too)
        with open(os.path.join(ROOT, n_)) as f:
            ev_src += f.read()
    ev_fmts = re.findall(r'_wifi_diag\(\s*"\w+",\s*"([^"]*)"', ev_src)
    for m_ in re.finditer(r'(_diag_write|_ota_say|_say|_loop_diag|'
                          r'_bug_once)\((\s*now,)?\s*"([^"]*)"', ev_src):
        ev_fmts.append(m_.group(3))

    def _ev_pat(fmt):
        out = ""
        for part in re.split(r"(%[-.\d]*[dsrf])", fmt):
            if not part:
                continue
            if part.startswith("%"):
                out += r"-?\d+" if part.endswith("d") else r".+?"
            else:
                out += re.escape(part)
        return out

    ev_nomatch = [f_ for f_ in ev_fmts if not any(
        re.match(_ev_pat(f_), l_) for l_, _ in ev_samples)]
    ev_lf = os.path.join(tempfile.mkdtemp(prefix="evk-"), "lines.json")
    with open(ev_lf, "w") as f:
        json.dump([l_ for l_, _ in ev_samples], f)
    r_ = subprocess.run([node, os.path.join(here, "web_page_test.js"),
                         os.path.join(here, "..", "web.html")],
                        input=page_json, capture_output=True, text=True,
                        env=dict(os.environ, EV_LINES=ev_lf,
                                 TIME_VECTORS=os.path.join(here, "time_vectors.json")))
    try:
        ev_kinds = json.loads(r_.stdout).get("kinds")
        ev_utc = json.loads(r_.stdout).get("utc")
    except ValueError:
        ev_kinds = ev_utc = r_.stdout[-300:] + r_.stderr[-300:]
    with open(os.path.join(here, "time_vectors.json")) as f:
        tv_page = json.load(f)["vectors"]
    tv_want = [calendar.timegm(time.strptime(v_["tc"], "%Y%m%dT%H%M%SZ")) * 1000
               if v_["ok"] else None for v_ in tv_page]
    check("PAGE-TIME-VECTORS: the page's evUtc takes the real UTC times of "
          "tests/time_vectors.json (to the ms) and none of the others (Date.UTC rolled "
          "a month 13 or an hour 25 over)",
          ev_utc == tv_want, repr([(v_["tc"], g_) for v_, g_, w_ in
                                    zip(tv_page, ev_utc or [], tv_want) if g_ != w_]
                                   if isinstance(ev_utc, list) else ev_utc))
    ev_bad = [(l_, k_, g_) for (l_, k_), g_ in zip(ev_samples, ev_kinds or [])
              if k_ != g_]
    check("PAGE-EV-KINDS: every diag format gps_logger.py writes has a "
          "sample (%d formats), each sample in its kind: crashes, bugs, "
          "upload errors, OTA, GPS silent / reset loop / setup, WiFi, "
          "track and clock, reboots, boots, receiver, display backlight; "
          "Other only the clock set and heap notes" % len(ev_fmts),
          len(ev_fmts) >= 45 and not ev_nomatch and isinstance(ev_kinds, list)
          and len(ev_kinds) == len(ev_samples) and not ev_bad,
          repr((len(ev_fmts), ev_nomatch, ev_bad,
                ev_kinds if not isinstance(ev_kinds, list) else "")))
    # PAGE-WIFI: an arc icon (0-3 arcs lit) and the quality in per cent,
    # 2 x (RSSI + 100) clamped; amber below -67 dBm, red below -80; no words
    check("PAGE-WIFI: arcs, quality % and tone from RSSI",
          v.get("wq") == [[3, 100, ""], [3, 80, ""], [2, 74, ""], [2, 66, ""],
                          [1, 64, "warn"], [1, 40, "warn"], [0, 38, "bad"],
                          [0, 0, "bad"], [0, 0, "bad"], None],
          repr(v.get("wq")))
    check("PAGE-WIFI: the Wi-Fi row - the network, the signal in % with a "
          "word by its tone and the dBm",
          "</svg>&lt;x&gt; &middot; 50 % weak &middot; -75 dBm</span>" in sy,
          sy[sy.find("Wi-Fi"):sy.find("Wi-Fi") + 600])
    # (the board's own form: it was "Invalid Date" on every board, the test
    # had a form the board never sends)
    _hu_utc = gl._stamp_s(gl._dt_s("2026-11-16", "03:00:00"))[0]
    check("PAGE-HU-TIME: the GPS time in Hungarian time (CET in winter, CEST in summer), "
          "not UTC", "4:00:00" in v.get("huTime", [""])[0]
          and "5:00:00" in v.get("huTime", ["", ""])[1]
          and "UTC" not in "".join(v.get("huTime", ["UTC"])[:2])
          and "Invalid" not in "".join(v.get("huTime", ["Invalid"]))
          and _hu_utc == "2026-11-16T03:00:00Z", repr((v.get("huTime"), _hu_utc)))
    check("PAGE-OTA-WARN: 'no flash for page' and 'install cut' are warnings on the Firmware row",
          v.get("otaWarn") == ['<div class="warn"><i></i><b>Firmware</b>'] * 2,
          repr(v.get("otaWarn")))
    check("PAGE-OTA-PEND: a pending build's Firmware row says since when and why it waits",
          "2 min 10 s" in v.get("otaPend", "") and "no OTA_URL" in v.get("otaPend", ""),
          repr(v.get("otaPend")))
    # PAGE-NULL: south/west coordinates, Python None in diag lines, quotes
    check("PAGE-NULL: S/W coordinates as absolute values",
          v.get("coordSW", "").startswith("33.85678&deg; S  151.21530&deg; W")
          and v.get("coordNE", "") == "47.10000&deg; N  18.40000&deg; E",
          repr((v.get("coordSW"), v.get("coordNE"))))
    check("PAGE-NULL: an empty status.json shows - (no None/null/NaN)",
          "heap -/- KB" in v.get("nullSys", "")
          and "<b>Wi-Fi</b><span>-</span>" in v.get("nullSys", "")
          and "GPS link" not in v.get("nullSys", "")
          and not any(w in v.get("nullSys", "") for w in (
              "None", "null", "NaN", "undefined")),
          v.get("nullSys", "")[:600])
    check("PAGE-NULL: esc() also escapes \" and '",
          v.get("esc") == "&lt;a href=&quot;x&quot; title=&#39;y&#39;&gt;"
                          "&amp;&lt;/a&gt;", repr(v.get("esc")))
    dom = v.get("dom", {})
    check("PAGE-DOM: tick/paint/placeMap/stale on a stub document",
          dom.get("first") and dom.get("painted") and dom.get("mapClass") == "map"
          and dom.get("tilesWide") == 55 and dom.get("tilesNarrow") == 25
          and dom.get("kept") and dom.get("live") == "LIVE"
          and dom.get("body") == "" and dom.get("timer") == 15000
          and dom.get("acc") == "36px"
          and dom.get("transform", "").startswith("translate(-")
          and dom.get("staleBody") == "off"
          and dom.get("staleLive") == "OFFLINE &middot; 0 S AGO"
          and dom.get("nofix") == "map nofix" and dom.get("timer2") == 30000
          and dom.get("brokenBody") == "off" and dom.get("never") == "NO ANSWER",
          repr(dom))
    check("PAGE-DOM-ERR: an error of the board's own (text/plain: 503, 404; no "
          "JSON) is a board error with its status, as a 500 is, not OFFLINE",
          dom.get("err503") == ["off", "BOARD ERROR &middot; HTTP 503 busy"]
          and dom.get("err404") == ["off", "BOARD ERROR &middot; HTTP 404 "
                                           "not found"]
          and dom.get("err500") == ["off", "BOARD ERROR &middot; "
                                           "TypeError(&#39;x&#39;)"],
          repr((dom.get("err503"), dom.get("err404"), dom.get("err500"))))
    check("PAGE-DOM-ERR-GATEWAY (RT2-3): a gateway's or a captive portal's "
          "HTML page (502, 403) or an empty 204 is not the board's: OFFLINE, "
          "not BOARD ERROR",
          all(dom.get(k) == ["off", "OFFLINE &middot; 0 S AGO"]
              for k in ("err502", "err403", "err204")),
          repr([dom.get(k) for k in ("err502", "err403", "err204")]))
    hd = v.get("hist", {})
    # the track's own line (the white casing under it has the same d)
    def main_path(svg):
        m = re.search(r'<path d="([^"]*)"', svg)
        return '<svg width="1" height="1"><path d="' + (m.group(1) if m else "")
    p1c = hd.get("path1", "")
    p2c = hd.get("path", "")
    p1 = main_path(p1c)
    p2 = main_path(p2c) + '"/>' + p2c[p2c.find("<circle"):]
    check("PAGE-HIST: the day history is asked after the first status, "
          "from byte 0, then only from where it got to",
          # (&t=: the board skips to the local midnight, HIST-SEEK-PAGE)
          [re.sub(r"&t=\d{6}$", "", u) for u in dom.get("hist") or []] == ["/hist?d=D&o=0"]
          and [re.sub(r"&t=\d{6}$", "", u) for u in hd.get("urls2") or []]
          == ["/hist?d=D&o=%s" % hd.get("cut")]
          and not hd.get("busy1") and hd.get("again"), repr(hd)[:600])
    check("PAGE-HIST: lines since local midnight, a cut line kept for the "
          "next reply, a gap over 5 min breaks the path",
          hd.get("pts1") == 10 and p1.count("M") == 1 and p1.count("L") == 9
          and hd.get("pts") == 11 and p2.count("M") == 2
          and p2.startswith('<svg width="1" height="1"><path d="M'),
          repr((hd.get("pts1"), hd.get("pts"), p1[:80], p2[-80:])))
    check("PAGE-HIST: the track blue on a white casing (the same line twice)",
          p2c.count('<path class="c" d="') == 1 and p2c.count('<path d="') == 1
          and re.search(r'<path class="c" d="([^"]*)"', p2c).group(1)
          == re.search(r'<path d="([^"]*)"', p2c).group(1), repr(p2c[:120]))
    check("PAGE-HIST: the shown track's start and end marked on the map",
          p2.count('<circle class="s"') == 1 and p2.count('<circle class="e"') == 1,
          repr(p2[-160:]))
    check("PAGE-HIST: zoom fitted to the track (15-17), layer moves with the "
          "tiles, the day's km",
          15 <= (hd.get("zoom") or 0) <= 17 and hd.get("trkT")
          and 0.28 < hd.get("km", 0) < 0.32, repr((hd.get("zoom"),
                                                    hd.get("km"))))
    check("PAGE-HIST: no running hist.km (nothing reads it: the Day's "
          "figures and the timeline sum the trips)", hd.get("kmField") is False,
          repr(hd.get("kmField")))
    check("PAGE-HIST: a 20 km drive fits whole in the map's band (below "
          "zoom 13); without a fix the track's centre",
          v.get("feat", {}).get("fitLive") == [[True, True, True]] * 2,
          repr(v.get("feat", {}).get("fitLive")))
    nw = v.get("feat", {}).get("now", {})
    check("PAGE-NOW: Photon's answer read as street and number (a place's "
          "name first), district and city under it; nothing named: none",
          nw.get("addr") == {"st": "Fűtőház utca 16", "sub": "Víziváros, Székesfehérvár"}
          and nw.get("poi") == {"st": "Berényi út 72", "sub": "Videoton, Székesfehérvár"}
          and nw.get("street") == {"st": "Budai út", "sub": "Székesfehérvár"}
          and nw.get("none") is None, repr(nw))
    check("PAGE-NOW: here for since the track came within reach (2 h), 0 "
          "km/h standing (an old track too); moving ~36 km/h; none when "
          "the track ends elsewhere or on a past day",
          nw.get("still") == [117, 0] and nw.get("go") == [True, 36]
          and nw.get("away") is None and nw.get("past") is None
          and nw.get("stale") == 0, repr(nw))
    check("PAGE-NOW: a stray fix (under 2 min off) does not end the stay, "
          "6 min away does",
          nw.get("stray") == 117 and nw.get("left") == 59, repr(nw))
    check("PAGE-NOW: heading over the track's last 30 m (north 0, east 90), "
          "none on a shorter one",
          nw.get("headN") == 0 and nw.get("headE") == 90
          and nw.get("headNone") is None, repr(nw))
    cd = nw.get("card", {})
    _bare = nw.get("bare", {})
    check("PAGE-NOW: the now block: standing or moving with the fix, the "
          "address, district and city, here for / speed / accuracy / last "
          "fix, the coordinates under them; without an address the "
          "coordinates as its title",
          cd.get("st", "").startswith('<span class="bad"><i></i>Standing still</span>')
          and _bare.get("st", "").startswith('<span class="bad"><i></i>Position</span>')
          and cd.get("nst") == "Fűtőház utca 16" and cd.get("nsub") == "Víziváros, Székesfehérvár"
          and "<div><b>2 h 00 min</b><span>here for</span></div>" in cd.get("nr", "")
          and "<div><b>0 km/h</b><span>speed</span></div>" in cd.get("nr", "")
          and "<div><b>&plusmn;4 m</b><span>accuracy</span></div>" in cd.get("nr", "")
          and '<div class="fa"><b>2 s</b><span>last fix</span></div>' in cd.get("nr", "")
          and cd.get("ncoord") == "47.18000&deg; N"
          and _bare.get("nst") == "47.18000&deg; N" and _bare.get("ncoord") == ""
          and "here for" not in _bare.get("nr", "")
          and "<b>&ndash;</b><span>speed</span>" in _bare.get("nr", "")
          and "&plusmn;5 m" in _bare.get("nr", ""), repr(nw))
    check("PAGE-NOW: the address from Atlas' Photon; asked again only after "
          "25 m and 20 s, one at a time",
          (nw.get("url") or "").startswith("https://atlas.crusand.org/api/v1/photon/reverse?lat=47.18000&lon=18.42000")
          and nw.get("got") == "Fűtőház utca 16" and nw.get("asks") == [1, 1, 2, 2],
          repr(nw))
    check("PAGE-NOW: moving, a cone the way the track goes",
          nw.get("cone") == ["cone on", "rotate(0deg)"], repr(nw.get("cone")))
    check("PAGE-MAP: the free band is the map 16 px in from its top and "
          "bottom, whatever lies around it",
          v.get("feat", {}).get("band") == [[16, 284], [16, 284]],
          repr(v.get("feat", {}).get("band")))
    ft = v.get("feat", {})
    check("PAGE-LINK: GPS link tone by seconds since the last frame, B/s "
          "between polls, junk vs nothing, none on an old firmware",
          ft.get("linkOk") == {"tone": "", "rate": 400, "silent": 0,
                               "junk": False}
          and ft.get("linkWarn") == "warn"
          and ft.get("linkJunk", {}).get("silent") == 42
          and ft.get("linkJunk", {}).get("junk") is True
          and ft.get("linkDead") == {"tone": "bad", "rate": None,
                                     "silent": 95, "junk": False}
          and ft.get("linkOld") is None, repr(ft)[:600])
    check("PAGE-LINK: red banner only while silent; the Logger's GPS link row",
          ft.get("glOk") == "" and ft.get("glDead", "").startswith(
              "GPS SILENT &middot; 42 S<em>nothing from the receiver")
          and ft.get("alert", "").startswith("GPS SILENT &middot; 1 MIN 00 S")
          and '<div class=""><i></i><b>GPS link</b><span>400 B/s &middot; '
              'frame 0 s ago' in ft.get("sysOk", "")
          and "48.8 KB read &middot; 0.00 % broken</span>" in ft.get("sysOk", "")
          and '<div class="bad"><i></i><b>GPS link</b><span>frame 42 s '
              'ago' in ft.get("sysDead", "")
          and "GPS link" not in ft.get("sysNone", "-"),
          repr((ft.get("glDead"), ft.get("sysOk", "")[-400:])))
    check("PAGE-UPLOAD: the Upload row with the last upload; amber when "
          "points wait over 30 min",
          '<div class=""><i></i><b>Upload</b><span>- &middot; last 30 s ago</span></div>'
          in ft.get("sysOk", "")
          and '<div class="warn"><i></i><b>Upload</b><span>- &middot; 50 waiting &middot; '
              'last 1 h 06 min ago</span><em>Warn</em></div>' in ft.get("sysDead", "")
          and "<b>Upload</b><span>- &middot; last -</span>" in ft.get("sysNone", "-"),
          repr(ft.get("sysDead", "")[-500:]))
    pd = ft.get("pastDays") or ["?"]

    def _local_days(utc_days):
        # each UTC day: the local days of its first and last millisecond
        # (the page's dayList), today and later left out, today last
        today = time.strftime("%Y%m%d", time.localtime())
        out = set()
        for s in utc_days:
            t = calendar.timegm((int(s[:4]), int(s[4:6]), int(s[6:]), 0, 0, 0))
            for x in (t, t + 86399.999):
                d = time.strftime("%Y%m%d", time.localtime(x))
                if d < today:
                    out.add(d)
        return sorted(out) + [today]
    check("PAGE-DAYS: the days oldest first (bad, duplicate and today's "
          "skipped, today last); the arrow steps to a past local day, read "
          "once from its UTC files, drawn without a fix; and back to today",
          ft.get("days") == _local_days(["20261029", "20261030",
                                          ft.get("today")])
          and "20261030" in pd and len(pd) in (1, 2)
          and ft.get("pastEnd") == 86400000
          and (ft.get("nav0") or [""])[0].endswith('<button class="on" onclick="pick(\'\')">Today</button>')
          and '<button onclick="pick(\'20261030\')">Fri 30</button>' in (ft.get("nav0") or [""])[0]
          and (ft.get("nav0") or [0])[1:] == [False, True]
          and [re.sub(r"&t=\d{6}$", "", u) for u in ft.get("pickUrls") or []]
          == ["/hist?d=%s&o=0" % pd[0]]
          and ft.get("pickPts") == 5 and ft.get("pickDone") is True
          and ft.get("pickMap") == "map nofix" and ft.get("pickTrk") is True
          and '<button class="on" onclick="pick(\'20261030\')">Fri 30</button>' in (ft.get("nav1") or [""])[0]
          and (ft.get("nav1") or [0])[1:] == [False, False]
          and ft.get("backToday") is True and ft.get("pts") == [
              [3600000, 120.5], [3601000, 121], [3602000, None]],
          repr({k: ft.get(k) for k in ("days", "pastDays", "pickUrls",
                                       "pickPts", "nav0", "nav1")}))
    _dd = ft.get("dayDir") or {}
    with open(os.path.join(here, "..", "web.html")) as f:
        _wp = f.read()
    _days_css = re.search(r"\.days\{([^}]*)\}", _wp)
    check("DAY-BUTTONS: the chips oldest first, today last, so < moves the "
          "picked chip one left and > one right; wrapped, none cut off at the "
          "edge; a day being read, or whose read failed, says it is being read, a read one says no trip; "
          "the buttons answer hover, press and the keyboard",
          # (east of UTC the file 20261104 also offers the 5th)
          (_dd.get("labels") or [""])[:2] == ["Tue 3", "Wed 4"] and _dd["labels"][-1] == "Today"
          and _dd.get("on0") == len(_dd["labels"]) - 1 and _dd.get("on1") == _dd["on0"] - 1
          and _dd.get("on2") == _dd["on0"]
          and _dd.get("first") == '<p class="hint">Reading the day&hellip;</p>'
          # (an empty day offers the chip before it: Thu 5 east of UTC,
          # Wed 4 in UTC as CI runs)
          and (lambda m_: m_ is not None and m_.group(1) == _dd["labels"][-2])(re.match(
              r'<p class="hint">No trip yet today\.</p><button class="btn" onclick="pick\(\'2026110\d\'\)">'
              r'&lsaquo; (\w{3} \d+)</button>$', _dd.get("today") or ""))
          and _dd.get("busy") == '<p class="hint">Reading the day&hellip;</p>'
          # (a failed read is not the day: "Reading" till its retry, not
          # "No trip", over a day half read or not read at all)
          and _dd.get("failed") == '<p class="hint">Reading the day&hellip;</p>'
          and _dd.get("failedFlags") == [False, True] and "No trip" in (_dd.get("retried") or "")
          and ft.get("pickBusy") == '<p class="hint">Reading the day&hellip;</p>'
          and _days_css is not None and "flex-wrap:wrap" in _days_css.group(1)
          and "overflow" not in _days_css.group(1)
          and all(w_ in _wp for w_ in (
              ".btn:not(:disabled):hover", ".btn:not(:disabled):active", ".btn:focus-visible")),
          repr((_dd, ft.get("pickBusy"), _days_css and _days_css.group(1))))
    check("PAGE-HIST: a track uploaded after a newer one is drawn in time "
          "order; no km from the jump back",
          ft.get("late") == [[3600000, 3601000, 7200000, 7201000], 221],
          repr(ft.get("late")))
    check("PAGE-LATE-STOP: a past day's reply past its end stops the read "
          "only on X-Hist-Late 0 (the file in time order now); 1 or none: "
          "read on",
          ft.get("lateStop") == [[3, False], [4, True], [4, True]],
          repr(ft.get("lateStop")))
    check("PAGE-ENV-BOOT: the Config group is the running boot's .env notes "
          "only (a fixed one of an earlier boot, waiting or committed, goes)",
          ft.get("envBoot") == [1, "WEB_AWAY 1 without WEB_TOKEN, using 0"],
          repr(ft.get("envBoot")))
    check("PAGE-HL-KEEP: the picked trip is found again by its start after a "
          "late track sorted an earlier trip in",
          ft.get("hlKeep") == [2, 3, True, 2, ['.tr.go[data-k="2"]']],
          repr(ft.get("hlKeep")))
    check("PAGE-TIMELINE: trips split at stops over 5 min, a few standing "
          "fixes folded into the stop; trip rows (km, time, km/h) and stop "
          "rows; the picked trip marked",
          ft.get("trips") == [[0, 20, 480, 500, 1.2], [24, 34, 660, 670, 0.5]]
          and ft.get("timeline") == (
              '<div class="tr go" role="button" tabindex="0" aria-pressed="false" data-k="0" '
              'onclick="hlTrip(0)" onkeydown="trKey(event,0)"><time>08:00</time><i>'
              '</i><span><b>1.20 km</b> &middot; 20 min &middot; 4 km/h'
              '</span></div><div class="tr st"><time>08:20</time><i></i>'
              '<span>stop 2 h 40 min</span></div><div class="tr go on" role="button" '
              'tabindex="0" aria-pressed="true" data-k="1" onclick="hlTrip(1)" '
              'onkeydown="trKey(event,1)"><time>11:00</time><i></i><span><b>0.50 '
              'km</b> &middot; 10 min &middot; 3 km/h</span></div><div '
              'class="tr end"><time>11:10</time><i></i><span></span></div>')
          and ft.get("timelineNone") == [
              '<p class="hint">No trip this day.</p>',
              '<p class="hint">No trip yet today.</p>'],
          repr((ft.get("trips"), ft.get("timeline"))))
    check("PAGE-PLACE-NAME: a station by its name, else city and street (no number, no shop's "
          "name), a road's own name, the district; a name once; nothing named: empty",
          ft.get("placeOf") == ["Nagyváros-Kelet", "Kisváros, Fő utca",
                                "Nagyváros, Hosszú út", "Kisváros, Fő utca",
                                "Kisváros, Szélső", "Nagyváros", "", ""],
          repr(ft.get("placeOf")))
    _pl = ft.get("placeLine") or ""
    check("PAGE-PLACE-LINE: a known place over its line, escaped, the row taller; an unknown one "
          "leaves the row exactly as without places",
          '<div class="tr go pl" role="button" tabindex="0" aria-pressed="false" data-k="0" onclick="hlTrip(0)"' in _pl and "<strong>A &lt;b&gt;</strong><br><b>" in _pl
          and '<div class="tr st pl">' in _pl and "<strong>B</strong><br>stop 2 h 40 min" in _pl
          and 'data-k="1" onclick="hlTrip(1)"' in _pl and '<div class="tr go on"' in _pl
          and '<div class="tr end pl"><time>11:10</time><i></i><span><strong>C</strong></span>' in _pl
          and ft.get("placeSame") is True, _pl[:400])
    _pq = ft.get("placeQ") or {}
    check("PAGE-PLACE-ASK: each place once and one at a time, a railway station within 150 m "
          "first, then what is there; a trip still going not its end; kept, and known ones ask "
          "nothing; no answer or an HTTP error waits and tries again",
          _pq.get("first") == [["", ""], ["", ""]]
          and _pq.get("queued") == ["47.000,18.000", "47.100,18.000"]
          and _pq.get("oneAtATime") == 1
          and "lat=47.00001&lon=18.00000&limit=1&radius=0.15&osm_tag=railway:station" in _pq.get("url0", "")
          and _pq.get("url1", "").endswith("lat=47.00001&lon=18.00000&limit=1")
          and "lat=47.10000&lon=18.00000&limit=1&radius=" in _pq.get("url2", "")
          and _pq.get("after") == [3, 0, "C, S", "St"]
          and _pq.get("known") == [["C, S", "St"], ["St", ""]] and _pq.get("again") == 3
          and _pq.get("failed") == [False, 1, True] and _pq.get("waits") == 4
          and _pq.get("http500") == [1, True] and _pq.get("none") == ["", 0], repr(_pq))
    _pr = ft.get("placeRetry") or {}
    check("PAGE-PLACE-RETRY: a place asked in vain is asked again after PLACE_WAIT by "
          "the poll itself, the track unchanged (a finished day, 1 trip: 2 places "
          "queued); its name then shows and the next place is asked",
          _pr.get("before") == [20, 1, 1, 2] and _pr.get("soon") == 1
          and _pr.get("again") == 2 and _pr.get("after") == [3, True, 1], repr(_pr))
    _ph = ft.get("placeHol") or {}
    check("PAGE-PLACE-HOL (RT2-1): a place the geocoder never answers (429) goes "
          "to the back of the queue after 3 failed tries, so the next one is "
          "asked and named within 3 min 15 s; one request at a time, the "
          "failing one still tried about once a minute (12 min: 8-14 asks)",
          _ph.get("queued") == ["47.100,18.400", "47.119,18.400"]
          and _ph.get("namedAt") is not None and _ph["namedAt"] <= 195
          and _ph.get("maxFlight") == 1 and 8 <= _ph.get("headAsks", 0) <= 14
          and _ph.get("left") == ["47.100,18.400"], repr(_ph))
    check("PAGE-PLACE-EVICT (RT2-9): a full place cache (PLACE_MAX) drops its "
          "oldest name, not all of them",
          (ft.get("placeEvict") or {}).get("keys") == ["c", "d", "e"]
          and (ft.get("placeEvict") or {}).get("queue") == 0,
          repr(ft.get("placeEvict")))
    check("PAGE-NUM-ESC (RT2-2): the counters (left, sent, upload_err, "
          "bad_files, points, files, pulses, gps_loops, gps_boots) are "
          "escaped whatever type the JSON gave; the digits still grouped",
          (ft.get("numEsc") or [None])[0] == []
          and (ft.get("numEsc") or [0, 0])[1] is True
          and (ft.get("numEsc") or [0] * 5)[2:] == ["1\u202f234\u202f567", "-",
                                                    "&lt;b&gt;"],
          repr(ft.get("numEsc")))
    check("PAGE-OTA-MISSING (RT2-9): an fw without an ota in the JSON shows a "
          "dash, not \"ota undefined\"",
          ft.get("otaMissing") == [True, True], repr(ft.get("otaMissing")))
    check("PAGE-EV-DISP (RT2-9): the display's \"tft light N\" diag lines are "
          "their own quiet Display backlight group (count, last values), "
          "not Other",
          ft.get("dispKind") == [[["disp", "Display backlight", 3,
                                   "30 %, 100 %"]], True, True],
          repr(ft.get("dispKind")))
    check("PAGE-TIMELINE: km, moving time (min, then h:mm) and trips on "
          "top; a trip clicked is drawn on the map, clicked again the day",
          ft.get("kpis") == "<div><b>1.70</b><em>km</em></div><div><b>30</b>"
              "<em>min moving</em></div><div><b>2</b><em>trips</em></div>"
          and "<b>1:15</b><em>h moving</em>" in ft.get("kpisLong", "")
          and "<em>trip</em>" in ft.get("kpisLong", "")
          and "<b>1</b><em>trip</em>" in ft.get("pickKpi", "")
          and ft.get("hlMap") == 2 and ft.get("hlLine") is True
          and ft.get("hlOff") == 1,
          repr((ft.get("kpis"), ft.get("kpisLong"), ft.get("hlMap"))))
    check("REV-4: today is the local date (Budapest 00:30 = Nov 2), Nov 1 "
          "a past day",
          ft.get("tz") == [-60, ["20261031", "20261101", "20261102"]],
          repr(ft.get("tz")))
    check("REV-10: a deleted shown day keeps both arrows (to its neighbours)",
          ft.get("pruned") == [[False, False, True],
                               ["20261028", "20261030"]],
          repr(ft.get("pruned")))
    check("R2-PAGEERR: a bug drawing a box keeps LIVE and says so (not "
          "OFFLINE)",
          ft.get("pageErr", ["", ""])[0] == ""
          and ft.get("pageErr", ["", ""])[1].startswith(
              "LIVE &middot; PAGE ERROR boom"), repr(ft.get("pageErr")))
    check("WEBR-1: a UTC day file offers both local days it covers (UTC+1: "
          "the after-midnight part of the next day; UTC-5: the evening "
          "before); picking that day reads the file, its points shown",
          ft.get("wr1") == [["20261031", "20261101", "20261103"],
                            ["20261031", "20261101"], 2]
          and ft.get("wr1w") == ["20261030", "20261031", "20261103"],
          repr((ft.get("wr1"), ft.get("wr1w"))))
    check("WEBR-3: a past day with one point is centred on it (it was "
          "~58 000 px off the map); today with one point keeps the fix",
          ft.get("wr3") == [0, 0, 0, 0], repr(ft.get("wr3")))
    check("WEBR-4: /hist offsets count bytes (x-user-defined: one char a "
          "byte), so a non-ASCII byte neither shifts the next o= nor makes "
          "a full reply look short",
          ft.get("wr4") == [80, 80, True, 2], repr(ft.get("wr4")))
    # REVIEW-2026-11-11: the live page's review (Bator: every bug and every
    # improvement), each finding's regression (tests/web_page_test.js rev)
    _rv = ft.get("rev") or {}
    check("REV-LOAD: a day being read shows what is in so far as such "
          "(\"Reading the day...\" over the trips, the figures faded), then "
          "the day whole; picked again it asks the board nothing",
          _rv.get("partial") == [True, "kp busy", True]
          and _rv.get("whole") == [True, "kp", True, 120]
          and _rv.get("cached") == [0, 120, True, False], repr(_rv)[:600])
    check("REV-KEYS: a trip row is a button for the keyboard: Enter and "
          "Space pick it (again: the whole day), other keys do nothing",
          _rv.get("keys") == [0, None, True, False], repr(_rv.get("keys")))
    _gp = _rv.get("gap") or [0, 0, ""]
    check("REV-GAP: a trip starting 7 km from where the one before ended: "
          "\"no signal\" and how far, not a stop there (the metro from "
          "Keleti to Kelenföld read as \"stop 51 min\" at Keleti)",
          _gp[0] == 2 and _gp[1] == 7.4
          and '<div class="tr st gap"><time>17:15</time><i></i><span>no signal 51 min '
              '&middot; 7.4 km apart</span></div>' in _gp[2]
          and "stop " not in _gp[2], repr(_gp)[:400])
    check("REV-SPANS: a UTC day's next local day only where a point is "
          "(day_span: no empty \"Mon 9\"); no span, or a bad one: both ends",
          _rv.get("spans") == [["20261108", "20261111"],
                               ["20261108", "20261109", "20261111"],
                               ["20261108", "20261109", "20261111"],
                               ["20261108", "20261109", "20261111"]],
          repr(_rv.get("spans")))
    check("REV-NAN: a map 0 wide (mid-resize) draws no view (no NaN path), "
          "laid out again the track is back",
          _rv.get("nan") == [False, False, True], repr(_rv.get("nan")))
    check("REV-FIT: on a phone the track's ends (the live pin) FIT_X = 36 px "
          "from the map's sides, its ring whole",
          (_rv.get("fit") or [0])[0] == 36
          and min((_rv.get("fit") or [0, 0, 0])[1:]) >= 35, repr(_rv.get("fit")))
    check("HIST-SEEK-PAGE: a local day beginning inside a UTC day asks it "
          "with t= (the local midnight in UTC); X-Hist-Seek 1 asks again from "
          "X-Hist-Next with t, 0 reads on from there without it",
          _rv.get("seek") == ["/hist?d=20261107&o=0&t=230000",
                              "/hist?d=20261107&o=500&t=230000",
                              "/hist?d=20261107&o=700"], repr(_rv.get("seek")))
    check("HIST-NEXT: a .trb day is asked again from X-Hist-Next (not "
          "from o + the bytes received) while short of X-Hist-End, a minute "
          "later from there; a reply that does not move on is not asked "
          "again (no header: the bytes counted, WEBR-4)",
          ft.get("hnext") == [["/hist?d=D&o=0", "/hist?d=D&o=500",
                               "/hist?d=D&o=900", "/hist?d=D&o=900"],
                              3, 4, False], repr(ft.get("hnext")))
    check("WEBR-7: a poll like the last one rewrites no box (innerHTML comes "
          "back normalised, &middot; as U+00B7)",
          ft.get("wr7") == [[], True], repr(ft.get("wr7")))
    check("WEBR-8: rssi, temp, cno, elev and azim from the JSON reach the "
          "HTML coerced or escaped", ft.get("wr8") == [], repr(ft.get("wr8")))
    check("SKY-BANDS: a star by each satellite in use received on L5 too "
          "(dual-band), their count in the words; the grey legend entry "
          "named only when such a satellite is listed",
          ft.get("bands") == [[0, 1], True, "", "<i></i>QZSS"], repr(ft.get("bands")))
    check("TELE-FROZEN: status lines that repeat a stale GPS time go on "
          "with up: a 3 min drop-out spans 3 min", ft.get("frozen") ==
          [300000, [[180000, 3]]], repr(ft.get("frozen")))
    # REVIEW-2026-11-14 (the status page): each finding's regression
    # (tests/web_page_test.js diagRot ... histEnd)
    check("SP-DIAG-ROT: a rotation missed while the board was away (its "
          "diag.log grown past the page's offset again): X-Diag-Old, "
          "diag.1's size in the f=0 answer, differs, both are read anew "
          "(the old aggregate was kept, the new diag.1 never read)",
          ft.get("diagRot") == [40, 60, 0, ["/diag?f=0&o=2980",
                                            "/diag?f=1&o=0",
                                            "/diag?f=0&o=0"]],
          repr(ft.get("diagRot")))
    check("SP-END-PLACE: today's last trip closing (5 min without a point) "
          "redraws the day: its end place is asked (it never was)",
          ft.get("endPlace") == [["47.100,18.400"],
                                 ["47.100,18.400", "47.115,18.400"],
                                 "47.100,18.400", "47.115,18.400"],
          repr(ft.get("endPlace")))
    check("SP-FIX-WORD: \"Fix\" / \"Fix DGPS\" (a valid position of no "
          "said type) is a fix: amber like 2D and Waiting (as before), "
          "no data red; in the diag summary no \"no fix\" minute",
          ft.get("fixWord") == [["ok", "ok", "warn", "warn", "warn", "warn",
                                 "bad", "bad"], 0], repr(ft.get("fixWord")))
    _sb = ft.get("sinceBoot") or [[None], [None]]
    check("SP-SINCE-BOOT: an upload error or GPS loops long ago (counted "
          "since boot) are shown but turn no row amber",
          _sb[0][0] == "" and _sb[1][0] == "" and "1 err" in _sb[0][1]
          and "2 loops" in _sb[1][1], repr(_sb))
    check("SP-DIAG-STEP: the diag summary in minutes summed from up, for "
          "any DIAG (10 s said 6 h no fix and 3 h silent, 300 s 12 min "
          "and no drop-out: over 180 s each line began a new run)",
          ft.get("diagStep") == [["1 h 00 min", "30 min 1 drop-out"]] * 2
          + [["56 min", "30 min 1 drop-out"]], repr(ft.get("diagStep")))
    check("SP-HIST-END: a past local day ending inside its second UTC day "
          "reads that day only up to the reply past the local day's end "
          "(it read the whole UTC day)",
          ft.get("histEnd") == [["/hist?d=20261107&o=0&t=230000",
                                 "/hist?d=20261107&o=0",
                                 "/hist?d=20261108&o=0",
                                 "/hist?d=20261108&o=500"], False, True, 3],
          repr(ft.get("histEnd")))
    check("SP-HIST-403: a /hist 403 is an error, not a day without points: "
          "not cached, asked again later (it stayed 'no trip' till the page "
          "closed); a 503 too", ft.get("hist403") == [1, False, True, False, False]
          and ft.get("hist503") == ft.get("hist403"),
          repr((ft.get("hist403"), ft.get("hist503"))))
    _mh_def = ["https://atlas.crusand.org/tiles/geoapify/",
               "https://atlas.crusand.org/api/v1/photon/reverse"]
    check("SP-MAP-HOSTS: the tiles and the address from status.json's "
          "map_tiles / map_geocode (.env MAP_TILES, MAP_GEOCODE); \"\" draws "
          "no tile and asks no address; without them the page's own; a "
          "tile URL rewritten on the way brings no markup (escaped)",
          ft.get("mapHosts") == [
              _mh_def + _mh_def,
              ["https://t.example/osm/", "http://10.0.0.5/reverse",
               "https://t.example/osm/", "http://10.0.0.5/reverse"],
              [None, None, "", ""], [True]],
          repr(ft.get("mapHosts")))
    check("SP-MAP-HOSTS-2: a key taken out of .env is the page's own again "
          "without a reload; a geocoder URL with a query of its own gets "
          "&lat=; the geocoder off drops its address and places, and its "
          "late answer is not taken",
          ft.get("mapHosts2") == [
              ["https://t.example/osm/", "https://g.example/reverse?key=abc"],
              True, True, ["", None, 0], [True, True]],
          repr(ft.get("mapHosts2")))
    check("SP-KEY-HASH: the X-GPS key is read from #k= at each request (one "
          "typed in after a 403 counts at once); none is 1",
          ft.get("keyHash") == ["X-GPS=abc", "X-GPS=d/e", "X-GPS=1", "X-GPS=1"],
          repr(ft.get("keyHash")))
    check("SP-EVD-DEAD: every per-kind detail is for a kind the page has "
          "(EVD.pvt had none)", ft.get("evdKinds") == [],
          repr(ft.get("evdKinds")))
    check("WEBR-2: a 500 from the board shows its error, not NO ANSWER",
          ft.get("wr2") == ["off", "BOARD ERROR &middot; "
                                   "TypeError(&#39;row bug&#39;)"],
          repr(ft.get("wr2")))
    gx = ft.get("gpx", "")
    check("PAGE-GPX: GPX 1.1, a segment per 5 min gap, ele when known, "
          "escaped name",
          gx.startswith('<?xml version="1.0" encoding="UTF-8"?>\n<gpx '
                        'version="1.1"')
          and "<name>GPS &lt;day&gt;</name>" in gx
          and gx.count("<trkseg>") == 2
          and '<trkpt lat="47.1" lon="18.4"><ele>120.5</ele><time>'
              '2026-10-30T08:00:00Z</time></trkpt>' in gx
          and '<trkpt lat="47.2" lon="18.5"><time>' in gx
          and gx.endswith("</trkseg>\n</trk>\n</gpx>\n"), gx[:400])
    check("PAGE: satellite table and map tile maths",
          "<td>SBAS 5</td><td>-</td><td>-</td><td>-</td>" in v.get("svt", "")
          and v.get("svh") == "All satellites &middot; 3"
          and v.get("tile", {}).get("x") == 72235
          and v.get("tile", {}).get("y") == 46048
          and abs(v.get("tile", {}).get("mpp", 0) - 0.8130) < 0.0001, repr(v.get("tile")))
