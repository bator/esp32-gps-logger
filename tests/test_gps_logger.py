#!/usr/bin/env python3
"""CPython harness for gps_logger upload / crash / WiFi logic. Not deployed."""
from __future__ import print_function

import array
import binascii
import atexit
import builtins
import calendar
import gc as real_gc
import hashlib
import importlib
import importlib.util
import io
import json
import math
import os
import re
import shutil
import sys
import tempfile
import time
import stat
import types
import zlib

# every temp directory the suite makes is removed when it ends (the test run
# used to leave about a dozen in /tmp each time); KEEP_TMP=1 keeps them to
# look at after a failure
_tmp_made = []
_mkdtemp0 = tempfile.mkdtemp


def _mkdtemp(*a, **k):
    d = _mkdtemp0(*a, **k)
    _tmp_made.append(d)
    return d


tempfile.mkdtemp = _mkdtemp


@atexit.register
def _tmp_clean():
    if os.environ.get("KEEP_TMP") != "1":
        for d in _tmp_made:
            shutil.rmtree(d, ignore_errors=True)


def _slurp(path):
    """A text file's content, closed."""
    with builtins.open(path) as f:
        return f.read()


ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def _docs_text():
    """README.md and docs/*.md as one text: the README is short, the
    details are in docs/ (a passage a check reads may be in any of them)."""
    out = []
    for n in ["README.md"] + sorted(os.path.join("docs", f) for f in os.listdir(
            os.path.join(ROOT, "docs")) if f.endswith(".md")):
        with open(os.path.join(ROOT, n)) as f:
            out.append(f.read())
    return "\n\n".join(out)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def _gz_small(data, wbits):
    """A gzip of data with a 2**wbits window (as deploy.sh and
    build_firmware.sh make the page now)."""
    z = zlib.compressobj(9, zlib.DEFLATED, 16 + wbits)
    return z.compress(data) + z.flush()


def _gunzip_w(data, wbits):
    """data inflated with a 2**wbits window, as the board does it (a gzip
    made with a wider one fails: a distance too far back), or None."""
    try:
        z = zlib.decompressobj(16 + wbits)
        out = z.decompress(data)
        return out if z.eof and not z.unused_data else None
    except (zlib.error, TypeError):
        return None


def _load_web_min():
    """tools/web_min.py (without one: None, its checks fail, the rest runs)."""
    path = os.path.join(ROOT, "tools", "web_min.py")
    if not os.path.exists(path):
        return None
    spec = importlib.util.spec_from_file_location("web_min", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


web_min = _load_web_min()


def _page_min(raw):
    """web.html's bytes as they go on the board, before the gzip."""
    return web_min.minify(raw.decode("utf-8")).encode("utf-8") if web_min else raw


class _FakeDeflate:
    """MicroPython 1.29's deflate module over zlib, for CPython: DeflateIO
    reads a gzip stream with a 2**wbits window, as uzlib does (a stream
    made with a wider one fails). made: the wbits each was opened with."""
    GZIP = 3
    made = []

    class DeflateIO:
        def __init__(self, f, fmt, wbits=0, close=False):
            assert fmt == 3, fmt
            _FakeDeflate.made.append(wbits)
            self.f, self.left = f, b""
            self.z = zlib.decompressobj(16 + (wbits or 8))

        def readinto(self, b):
            while len(self.left) < len(b) and not self.z.eof:
                d = self.f.read(256)
                if not d:
                    break
                self.left += self.z.decompress(d)
            n = min(len(b), len(self.left))
            b[:n] = self.left[:n]
            self.left = self.left[n:]
            return n

        def close(self):
            pass


class _LowMemDeflate(_FakeDeflate):
    """deflate whose window does not fit (MemoryError at the first read,
    where uzlib allocates it)."""
    class DeflateIO(_FakeDeflate.DeflateIO):
        def readinto(self, b):
            raise MemoryError("window")

# New tracks are binary .trb files. The checks here read a track's text:
# a .trb opened for reading by this file (not by the logger) comes back as
# the text lines it holds, decoded by tools/trk2gpx.py (written apart from
# the logger's own decoder, so the two check each other), with the header
# the text file would have had.
_t2g_spec = importlib.util.spec_from_file_location(
    "trk2gpx", os.path.join(ROOT, "tools", "trk2gpx.py"))
trk2gpx = importlib.util.module_from_spec(_t2g_spec)
_t2g_spec.loader.exec_module(trk2gpx)


def trb_text(data):
    """The text a .trb's bytes stand for, "#TRK1"/"#TRK2" header first."""
    lines = list(trk2gpx.trb_lines(data))
    if lines and lines[0] == "#TRKB\n":
        pts = [x for x in lines if x[:1] not in ("#", "-")]
        lines[0] = "#TRK2\n" if pts and pts[0].count(",") == 5 else "#TRK1\n"
    return "".join(lines)


def open(path, mode="r", *args, **kw):    # noqa: A001 (see above)
    p = path if isinstance(path, str) else None
    if p is not None and p.endswith(".trb") and mode in ("r", "rt", "rb"):
        with builtins.open(p, "rb") as f:
            text = trb_text(f.read())
        return io.BytesIO(text.encode()) if "b" in mode else io.StringIO(text)
    return builtins.open(path, mode, *args, **kw)

_clock = [100000]
_resets = []
_posts = []
_post_code = [201]
_post_raise = [None]
_post_headers = [{}]
_wdt = []
_timers = []
_hostnames = []
_reset_cause = [1]
_uart_tx = []
_uart_rx = bytearray()
_freqs = [240000000]


_pin_levels = []
_pin_modes = []                                 # (pin, mode) of each Pin(n, mode)
_pin_holds = []                                 # (pin, value, hold) given hold=


class Pin(object):
    IN = 1
    PULL_UP = 2
    OUT = 3
    fail = ()                                   # pin numbers that raise

    def __init__(self, n, *a, **k):
        if n in Pin.fail:
            raise ValueError("invalid pin")
        self.n = n
        self._v = 0
        if a:
            _pin_modes.append((n, a[0]))
        if "value" in k:
            _pin_levels.append((n, k["value"], _clock[0]))
        if "hold" in k:
            _pin_holds.append((n, k.get("value"), k["hold"]))

    def value(self, v=None):
        if v is None:
            return 1
        self._v = v
        _pin_levels.append((self.n, v, _clock[0]))
        return None

    def __call__(self, v=None):
        return self.value(v)


class _Pwm(object):
    """machine.PWM: every duty set lands in _pin_levels as (pin, duty_u16, clock), so
    a dark backlight reads (21, 0) as the Pin(value=0) before it did."""
    fail = False                                # PWM cannot be had
    live = {}                                   # pin number -> the PWM on it

    def __init__(self, pin, freq=0, duty_u16=0):
        if _Pwm.fail:
            raise ValueError("no PWM")
        self.n, self.freq, self.duty = pin.n, freq, duty_u16
        _Pwm.live[pin.n] = self
        _pin_levels.append((pin.n, duty_u16, _clock[0]))

    def duty_u16(self, d=None):
        if d is None:
            return self.duty
        self.duty = d
        _pin_levels.append((self.n, d, _clock[0]))
        return None


class _TftSpi(object):
    """The TFT's SPI and the panel behind it: commands (DC low) and data (DC
    high) as an ST7735S takes them, in the controller's coordinates."""
    out = []
    fail = False
    panel = {}
    win = [0, 0, 0, 0]
    cmd = None
    frames = 0

    def __init__(self, *a, **k):
        pass

    def write(self, data):
        if _TftSpi.fail:
            raise OSError(5)
        data = bytes(data)
        dc = next((v for n, v, _t in reversed(_pin_levels) if n == 40), 0)
        if not dc:
            _TftSpi.cmd = data[0]
            _TftSpi.out.append(data)
            return
        c = _TftSpi.cmd
        _TftSpi.out.append(data)
        w = _TftSpi.win
        if c == 0x2A:
            w[0], w[2] = data[0] << 8 | data[1], data[2] << 8 | data[3]
        elif c == 0x2B:
            w[1], w[3] = data[0] << 8 | data[1], data[2] << 8 | data[3]
        elif c == 0x2C:
            _TftSpi.frames += 1
            cols = w[2] - w[0] + 1
            for i in range(0, len(data), 2):
                n = i // 2
                _TftSpi.panel[(w[0] + n % cols, w[1] + n // cols)] = data[i] | data[i + 1] << 8


class _FakeFramebuf(object):
    """framebuf as extmod/modframebuf.c does it, for the formats gps_tft uses:
    RGB565 stored little endian in the buffer, MONO_HLSB, blit from a
    FrameBuffer or a (buffer, w, h, format) tuple, read-only buffers too, with
    key and palette, clipped on all sides."""
    RGB565, MONO_HLSB, GS4_HMSB = 1, 3, 2

    class FrameBuffer(object):
        def __init__(self, buf, w, h, fmt):
            need = (w * h * 2 if fmt == 1 else ((w + 7) // 8) * h if fmt == 3
                    else ((w + 1) // 2) * h)
            if len(buf) < need:
                raise ValueError("buffer too small")
            self.buf, self.w, self.h, self.fmt = buf, w, h, fmt

        def pixel(self, x, y, c=None):
            if self.fmt == 1:
                o = (x + y * self.w) * 2
                if c is None:
                    return self.buf[o] | self.buf[o + 1] << 8
                self.buf[o], self.buf[o + 1] = c & 255, c >> 8
                return None
            if self.fmt == 2:
                o = ((self.w + 1) // 2) * y + x // 2
                return self.buf[o] & 15 if x % 2 else self.buf[o] >> 4
            o = ((self.w + 7) // 8) * y + x // 8
            return self.buf[o] >> (7 - x % 8) & 1

        def fill_rect(self, x, y, w, h, c):
            for j in range(max(y, 0), min(y + h, self.h)):
                for i in range(max(x, 0), min(x + w, self.w)):
                    self.pixel(i, j, c)

        def fill(self, c):
            self.fill_rect(0, 0, self.w, self.h, c)

        def blit(self, src, x, y, key=-1, palette=None):
            if isinstance(src, tuple):
                src = _FakeFramebuf.FrameBuffer(src[0], src[1], src[2], src[3])
            for j in range(max(0, -y), min(src.h, self.h - y)):
                for i in range(max(0, -x), min(src.w, self.w - x)):
                    c = src.pixel(i, j)
                    if palette is not None:
                        c = palette.pixel(c, 0)
                    if c != key:
                        self.pixel(x + i, y + j, c)


class UART(object):
    def __init__(self, *a, **k):
        pass

    def any(self):
        return len(_uart_rx)

    def read(self, n=None):
        n = len(_uart_rx) if n is None else min(n, len(_uart_rx))
        out = bytes(_uart_rx[:n])
        del _uart_rx[:n]
        return out

    def readinto(self, buf):
        out = self.read(len(buf))
        buf[:len(out)] = out
        return len(out)


class _UcUart(UART):
    """The Heltec's UC6580 on the UART: answers each command ($FAIL for those
    in bad, nothing while silent), PDTINFO with what the board's receiver
    says."""
    PDT = b"$PDTINFO,UC6580I,G1B1L1E1,V00,R6.0.0.0Build3700,2400615000268,20230729000954003*64\r\n"

    def __init__(self, *a, bad=(), silent=False, **k):
        self.bad, self.silent, self.cmds = bad, silent, []

    def write(self, data):
        data = bytes(data)
        self.cmds.append(data)
        _uart_tx.append(data)
        if self.silent:
            return len(data)
        body = data[1:].split(b"*")[0].strip().decode()
        if body == "PDTINFO":
            _uart_rx.extend(self.PDT)
        if any(body.startswith(b) for b in self.bad):
            _uart_rx.extend(b"$FAIL,0*1E\r\n")
        else:
            _uart_rx.extend(b"$OK*04\r\n")
        return len(data)


class WDT(object):
    def __init__(self, timeout=5000):
        self.timeout = timeout
        self.fed = 0
        _wdt.append(self)

    def feed(self):
        self.fed += 1


class Timer(object):
    PERIODIC = 1
    ONE_SHOT = 0

    def __init__(self, tid=0):
        self.id = tid
        self.period = None
        self.callback = None
        _timers.append(self)

    def init(self, period=0, mode=0, callback=None):
        self.period = period
        self.mode = mode
        self.callback = callback
        self.deinited = False

    def deinit(self):
        self.deinited = True


def _reset():
    _resets.append(True)
    raise SystemExit("machine.reset")


_deepsleeps = []                         # machine.deepsleep's ms, each call


def _deepsleep(ms=None):
    _deepsleeps.append(ms)
    raise SystemExit("machine.deepsleep")


class RTC(object):
    mem = b""
    dt = (2000, 1, 1, 5, 0, 0, 0, 0)     # the clock at boot (no RTC battery)
    sets = []

    def memory(self, data=None):
        if data is None:
            return RTC.mem
        RTC.mem = data if isinstance(data, bytes) else bytes(data)
        return None

    def datetime(self, t=None):
        # v1.29: (year, month, day, weekday, hours, minutes, seconds,
        # subseconds); weekday 0 = Monday
        if t is None:
            return RTC.dt
        RTC.dt = tuple(t)
        RTC.sets.append(tuple(t))
        return None


class WLAN(object):
    """v1.29 esp32 STA mock (network_wlan.c status() / connect()).

    Numbers match harness STAT_* (IDLE=0 CONNECTING=1 GOT_IP=3
    WRONG_PASSWORD=4 BEACON_TIMEOUT=5). Beacon timeout while
    connect_requested reports CONNECTING; disconnect is ASSOC_LEAVE →
    IDLE; connect() does not clear the previous fail reason.
    """
    scan_aps = []
    scan_error = False
    ok = set()
    last_ssid = None
    connects = []
    assoc_channel = 1
    delay = 0
    stale_fail = 0
    leftover = 4
    flaky = False
    connect_error = None
    recover_after = 0

    def __init__(self, iface):
        self._status = 0
        self._left = 0
        self._stale = 0
        self._want_ok = False
        self._requested = False
        self._active = False
        self.iface = iface
        WLAN.instances.append(self)

    def active(self, x=None):
        if x is None:
            return self._active
        self._active = bool(x)
        if not x:
            self._requested = False
            self._status = 0
        return None

    def scan(self):
        if WLAN.scan_error:
            raise OSError("scan fail")
        out = []
        for item in WLAN.scan_aps:
            ssid, rssi = item[0], item[1]
            bssid = item[2] if len(item) > 2 else (b"\x00" * 6)
            ch = item[3] if len(item) > 3 else 1
            out.append((ssid.encode(), bssid, ch, rssi, 4, False))
        return out

    def connect(self, s, p, bssid=None):
        WLAN.last_ssid = s
        WLAN.connects.append((s, p, bssid))
        if WLAN.connect_error is True or s == WLAN.connect_error:
            raise OSError("connect")
        self._want_ok = s in WLAN.ok
        self._requested = True
        if self._want_ok:
            if WLAN.stale_fail:
                self._status = WLAN.leftover
                self._stale = WLAN.stale_fail
                self._left = WLAN.delay
            elif WLAN.delay:
                self._status = 1
                self._left = WLAN.delay
            else:
                self._status = 3
        else:
            if WLAN.stale_fail:
                self._status = WLAN.leftover
                self._stale = WLAN.stale_fail
                self._left = 0
            else:
                self._status = 4

    def disconnect(self):
        # WIFI_REASON_ASSOC_LEAVE → STAT_IDLE
        self._requested = False
        self._status = 0

    def status(self, arg=None):
        if arg == "rssi":
            for item in WLAN.scan_aps:
                if item[0] == WLAN.last_ssid:
                    return item[1]
            return -50
        if getattr(self, "_recover", 0) > 0 and self._status in (1, 5):
            self._recover -= 1
            if self._recover <= 0:
                self._status = 3
                self._requested = True
                return 3
            return 1
        if self._stale > 0:
            self._stale -= 1
            leftover = self._status
            if self._stale == 0:
                if self._want_ok:
                    if self._left > 0:
                        self._status = 1
                    else:
                        self._status = 3
                else:
                    self._status = 4
            return leftover
        if self._left > 0:
            self._left -= 1
            if self._left == 0 and self._status == 1:
                self._status = 3
            else:
                return 1
        if WLAN.flaky and self._status == 3:
            WLAN.flaky = False
            self._status = 1
            self._left = 1
            return 1
        if self._status == 5 and self._requested:
            return 1
        return self._status

    ifconfig_calls = []

    def ifconfig(self, cfg=None):
        # v1.29 esp32: a 4-tuple sets a static address, "dhcp" restores DHCP
        if cfg is not None:
            WLAN.ifconfig_calls.append(cfg)
            return None
        return ("192.168.1.8", "255.255.255.0", "192.168.1.1", "1.1.1.1")

    def config(self, *a, **k):
        # v1.29 network_wlan.c: unknown keys raise ValueError. There is
        # no 'bssid' getter; 'channel' is supported.
        if a and a[0] == "bssid":
            raise ValueError("unknown config param")
        if a and a[0] == "channel":
            return WLAN.assoc_channel
        return None


WLAN.instances = []


def FakeResp(code, headers=None):
    """What HTTP_POST returns: (code, Retry-After, Content-Type), the headers
    bytes as they came. Dawarich answers JSON: a test that wants no
    Content-Type sets it None (a whole head without one: "")."""
    headers = headers or {}
    retry = headers.get("Retry-After")
    ctype = headers.get("Content-Type", "application/json; charset=utf-8")
    return (code, retry and retry.encode(),
            None if ctype is None else ctype.encode())


def _post(url, data=None, headers=None, timeout=None):
    body = bytes(data) if data is not None else b""
    _posts.append({"url": url, "data": body, "headers": dict(headers or {}),
                   "timeout": timeout})
    if _post_raise[0]:
        err, _post_raise[0] = _post_raise[0], None
        raise err
    return FakeResp(_post_code[0], _post_headers[0])


def _hostname(name=None):
    if name is not None:
        _hostnames.append(name)
        return name
    return _hostnames[-1] if _hostnames else None


def _sleep_ms(ms):
    _clock[0] += int(ms)


class _TlsCtx(object):
    """MicroPython's tls.SSLContext: up_reset() makes one at boot and
    upload_tick checks it before a POST (CPython's ssl refuses CERT_NONE
    while check_hostname is on)."""
    made = []

    def __init__(self, proto):
        self.verify_mode, self.ca = None, None
        _TlsCtx.made.append(self)

    def load_verify_locations(self, cadata, /):   # (as modtls: no keyword)
        self.ca = cadata

    def wrap_socket(self, s, server_hostname=None):
        return s


def _install_mocks():
    machine = types.ModuleType("machine")
    machine.Pin = Pin
    machine.SPI = _TftSpi
    machine.PWM = _Pwm
    machine.UART = _UcUart
    sys.modules["framebuf"] = _FakeFramebuf
    machine.WDT = WDT
    machine.Timer = Timer
    machine.RTC = RTC
    machine.reset = _reset
    machine.deepsleep = _deepsleep
    machine.DEEPSLEEP_RESET = 4
    machine.WDT_RESET = 3
    machine.PWRON_RESET = 1
    machine.SOFT_RESET = 4
    machine.HARD_RESET = 2
    machine.reset_cause = lambda: _reset_cause[0]

    def _freq(v=None):
        if v is None:
            return _freqs[-1]
        if v not in (20000000, 40000000, 80000000, 160000000, 240000000):
            raise ValueError("bad freq")
        _freqs.append(v)
        return None
    machine.freq = _freq
    sys.modules["machine"] = machine

    net = types.ModuleType("network")
    net.STA_IF = 0
    net.STAT_IDLE = 0
    net.STAT_CONNECTING = 1
    net.STAT_GOT_IP = 3
    net.STAT_NO_AP_FOUND = 2
    net.STAT_WRONG_PASSWORD = 4
    net.STAT_BEACON_TIMEOUT = 5
    net.STAT_ASSOC_FAIL = 6
    net.STAT_HANDSHAKE_TIMEOUT = 7
    net.WLAN = WLAN
    net.hostname = _hostname
    sys.modules["network"] = net

    req = types.ModuleType("requests")
    req.post = _post
    sys.modules["requests"] = req

    tls = types.ModuleType("tls")
    tls.PROTOCOL_TLS_CLIENT, tls.CERT_NONE, tls.CERT_REQUIRED = 2, 0, 2
    tls.SSLContext = _TlsCtx
    sys.modules["tls"] = tls

    fake_gc = types.ModuleType("gc")
    fake_gc.threshold = lambda *a, **k: None
    fake_gc.collect = lambda: real_gc.collect()
    fake_gc.mem_free = lambda: 123456
    fake_gc.mem_alloc = lambda: 65432
    sys.modules["gc"] = fake_gc

    time.ticks_ms = lambda: _clock[0]
    time.ticks_diff = lambda a, b: a - b
    time.ticks_add = lambda a, b: a + b
    time.sleep_ms = _sleep_ms
    time.sleep = lambda s: None


diag_dir = tempfile.mkdtemp(prefix="diaglog-")


_SPLIT = ("gps_route", "gps_battery", "gps_wifi")    # the logger's parts that bind it (L)


def _logger_copy(name):
    """Another copy of gps_logger.py as module name, with its own
    gps_route, gps_battery and gps_wifi, bound to it as gl's is to gl (one shared route module would
    follow whichever copy bound it last). The copy is in sys.modules only
    while it runs its import: gps_logger binds its route with
    sys.modules[__name__]. Its receiver: the caller's (_heltec_logger)."""
    spec = importlib.util.spec_from_file_location(
        name, os.path.join(ROOT, "gps_logger.py"))
    m = importlib.util.module_from_spec(spec)
    saved = {k: sys.modules.pop(k, None) for k in _SPLIT}
    sys.modules[name] = m
    try:
        spec.loader.exec_module(m)
    finally:
        del sys.modules[name]
        for k, v in saved.items():
            sys.modules.pop(k, None)
            if v is not None:
                sys.modules[k] = v
    return m


def _reload_logger():
    if "gps_clock" in sys.modules:       # (its uptime counts from this reload)
        importlib.reload(sys.modules["gps_clock"])
    if "gps_receiver" in sys.modules:    # (a fresh st and UART, like the logger)
        importlib.reload(sys.modules["gps_receiver"])
    for k in _SPLIT:                     # (a fresh _Rt and battery state,
        if k in sys.modules:             # as when they were the logger's own)
            importlib.reload(sys.modules[k])
    if "gps_logger" in sys.modules:
        m = importlib.reload(sys.modules["gps_logger"])
    else:
        import gps_logger as m
    m.DIAG_FILE = os.path.join(diag_dir, "diag.log")   # never the host's /
    m.DIAG_OLD = os.path.join(diag_dir, "diag.1")
    m.LOWIDF_MARK = os.path.join(diag_dir, "lowidf")
    m.HIST_DIR = os.path.join(diag_dir, "hist")         # (day history)
    m.HOME_APS_FILE = None               # tests that keep BSSIDs set a path
    m.HOME_POS_FILE = None               # (and home positions: L-5d)
    m.SLEEP_FILE = os.path.join(diag_dir, "sleep")   # (never the host's /)
    m.SLEEP_PLACE = os.path.join(diag_dir, "sleep_place")
    m.OTA_SEEN = None                    # (the OTA tests' builds go up and
                                         # down: OTA-SEEN sets a path)
    m.WEB = False                        # radio-sleep tests; WEB has its own
    m.UPLOAD_UNVERIFIED = "1"            # (no CA_FILE here: the upload tests
                                         # post unverified; TLS-AWAY tests it)
    # a double keeps its digits in the departure ring, as the board's single
    # does in array("f")
    m._RF = array.array("d", bytes(8 * 3 * m.STILL_DEP_MAX))
    m.HTTP_POST = lambda url, data, headers, timeout: _post(
        url, data=data, headers=headers, timeout=timeout)
    return m


_install_mocks()
import gps_boot as _gboot              # (its start's diag line and count file,
_gboot.DIAG_FILE = os.path.join(diag_dir, "boot-diag.log")   # main.py's too:
_gboot.BOOT_FAIL_FILE = os.path.join(diag_dir, "boot_fail")  # never the host's /
import gps_clock as _gck               # (its Stamp state: _gck._up)


def _own(m, k):
    """The module that holds name k for logger m: the logger, or the part
    of it that has it (its receiver, WiFi, battery)."""
    if k in m.__dict__:
        return m
    for p in (m._wf, m._bat, m._rcv):
        if k in p.__dict__:
            return p
    return m._rcv


def _ota_at(t):
    """ota_tick at ticks t with the clock moved there: the OTA's moments are
    Stamps, read from the clock, not from the now it is given."""
    _clock[0] = t
    gl.ota_tick(t)
sys.modules["machine"].WDT_RESET = 3
sys.modules["machine"].PWRON_RESET = 1
sys.modules["machine"].SOFT_RESET = 4
sys.modules["machine"].HARD_RESET = 2
sys.modules["machine"].reset_cause = lambda: _reset_cause[0]
sys.modules["machine"].deepsleep = _deepsleep
sys.modules["machine"].DEEPSLEEP_RESET = 4
gl = _reload_logger()
_EPOCH_S = gl.EPOCH_DAYS * 86400         # 1970 -> the firmware's 2020

passed = 0
failed = 0
failures = []
skips = []
# With CI=true (GitHub Actions) a check that cannot run is a FAIL, not a
# SKIP: the workflow installs all the suite needs (node, the MicroPython
# builds, Pillow, the font), so a skip there means a check silently stopped
# running. Only these may skip in CI:
CI_SKIP_OK = ()


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print("PASS  %s" % name)
    else:
        failed += 1
        msg = "FAIL  %s%s" % (name, (" - " + str(detail)) if detail else "")
        print(msg)
        failures.append(msg)


def skip_check(name, why):
    """A check that cannot run here (a tool missing): counted and listed in
    the summary; a FAIL under CI=true unless name is in CI_SKIP_OK."""
    if os.environ.get("CI") == "true" and name not in CI_SKIP_OK:
        check("%s: runs in CI, never skips" % name, False, why)
        return
    msg = "SKIP  %s: %s" % (name, why)
    print(msg)
    skips.append(msg)


_summary_done = []


@atexit.register
def _summary():
    """The totals and the failures, also when the run dies on the way (an
    uncaught exception in a check's cleanup ended it without them)."""
    if _summary_done:
        return
    _summary_done.append(1)
    print()
    print("%d passed, %d failed, %d skipped" % (passed, failed, len(skips)))
    if skips:
        print("skipped:")
        for s_ in skips:
            print(" ", s_)
    if failures:
        print("failures:")
        for f_ in failures:
            print(" ", f_)
    if not _run_ended:
        print("RUN ENDED EARLY: an uncaught exception above stopped the suite "
              "(the checks after it did not run)")


_run_ended = []


class _LoopLimit(BaseException):
    """Ends a main loop a test started by mistake (no Exception: run() and
    _boot_start catch those)."""


def _loop_limit(fn, passes=200):
    """fn() with gps_logger's main loop held to passes passes: a
    _boot_start regression that starts the logger ends instead of hanging
    the run. -> True when the limit ended it (the loop ran)."""
    m = sys.modules.get("gps_logger") or gl
    real, n = m.log_tick, [0]

    def tick(*a, **k):
        n[0] += 1
        if n[0] > passes:
            raise _LoopLimit()
        return real(*a, **k)

    m.log_tick = tick
    try:
        fn()
    except _LoopLimit:
        return True
    finally:
        m.log_tick = real
    return False


HEADER = "#TRK1\n"


def _kb_encode(lines, k, seg):
    """lines[:k] as the bytes of a .trb flush, as flush writes them a
    _kb_part at a time."""
    gl._kb_start()
    out = bytearray()
    while gl._kq[0] < k:
        out += gl._kb_part(lines, k, seg)
    return out


def _web_json():
    """The whole status.json as one string (the board streams the parts)."""
    return "".join(gl._web_json_parts(gl._web_rows(), gl._sv_list()))


def trk_line(lat, lon, t, ele="10.0", hdop=""):
    """One .trk point line; t is the ISO form, stored compact."""
    tc = t.replace("-", "").replace(":", "")
    return "%.6f,%.6f,%s,%s,%s\n" % (lat, lon, ele, hdop, tc)


def is_point(line):
    """One point line: "lat,lon,ele,hdop,time" (TRK1) or "lat,lon,ele,acc,speed,
    time" (TRK2). Without its newline (power cut mid-write) it is not a point."""
    return (line[-1:] == b"\n" and 4 <= line.count(b",") <= 5
            and line[:1] != b"#")


def pts_in(path):
    """Point lines in a track file."""
    with open(path, "rb") as f:
        return sum(1 for line in f if is_point(line))


def make_trb(path, n, times=None):
    """A .trb of n points, as flush writes it in one go."""
    ls = []
    for i in range(n):
        t = (times[i] if times else
             "2026-10-05T%02d:%02d:%02dZ" % (i // 3600, (i // 60) % 60, i % 60))
        ls.append(trk_line(52.5 + i * 0.0001, 13.4 + i * 0.0001, t))
    with builtins.open(path, "wb") as f:
        f.write(gl.HEADERB.encode() + bytes(_kb_encode(ls, n, None))
                + gl.FOOTER.encode())


def make_trk(path, n, extra=b"", times=None):
    parts = [HEADER.encode()]
    for i in range(n):
        t = (times[i] if times else
             "2026-10-05T%02d:%02d:%02dZ" % (i // 3600, (i // 60) % 60, i % 60))
        parts.append(trk_line(52.5 + i * 0.0001, 13.4 + i * 0.0001, t).encode())
    if extra:
        parts.append(extra)
    parts.append(gl.FOOTER.encode())
    with open(path, "wb") as f:
        f.write(b"".join(parts))


def write_env(tmpdir, text):
    p = os.path.join(tmpdir, "env")
    with open(p, "w") as f:
        f.write(text)
    gl.ENV_FILE = p
    return p


def reset_wlan():
    WLAN.scan_aps = []
    WLAN.scan_error = False
    WLAN.ok = set()
    WLAN.last_ssid = None
    WLAN.connects = []
    WLAN.delay = 0
    WLAN.stale_fail = 0
    WLAN.leftover = 4
    WLAN.flaky = False
    WLAN.connect_error = None
    WLAN.recover_after = 0
    WLAN.instances = []


def online(tmpdir):
    gl.LOG_DIR = tmpdir
    try:
        for n in os.listdir(tmpdir):
            if n.endswith((".trk", ".trb", ".pos", ".tmp", ".bad")):
                try:
                    os.remove(os.path.join(tmpdir, n))
                except OSError:
                    pass
    except OSError:
        pass
    gl.log_reset()
    gl._wf.wifi_reset()
    gl.up_reset()
    gl._wf.wifi["state"] = "connected"
    gl._wf.wifi["ssid"] = "home"
    gl.up["url"] = "https://dawarich.example.com"
    gl.up["key"] = "secret-key"
    gl.up["state"] = "idle"
    gl.up["next_at"] = _clock[0]
    gl.up["backoff"] = gl.BACKOFF_START
    gl.up["allow_bad"] = True
    gl.up["bad_try"] = {}
    gl.log["file"] = None
    _posts[:] = []
    _post_code[0] = 201
    _post_raise[0] = None
    _post_headers[0] = {}


def pump():
    gl.up["next_at"] = _clock[0]
    gl.upload_tick()


def _i7(v):
    """1e-7 degrees as "%.6f" prints them: an older NAV-PVT track's coordinates."""
    q = (v + 5) // 10 if v >= 0 else -((5 - v) // 10)
    if q < 0:
        q = -q
        return "-%d.%06d" % (q // 1000000, q % 1000000)
    return "%d.%06d" % (q // 1000000, q % 1000000)


def hist_add(lines, k):
    """lines[:k] into the day history as the logger does it: an uploaded .trb
    batch's (_hist_batch)."""
    tmp = os.path.join(diag_dir, "hist-batch.trb")
    with builtins.open(tmp, "wb") as f:
        f.write(gl.HEADERB.encode() + bytes(_kb_encode(lines, k, None))
                + gl.FOOTER.encode())
    gl._hist_batch(tmp, 0, os.path.getsize(tmp), None)
    os.remove(tmp)


def setup_cmds():
    """Setup commands the receiver got since _uart_tx was emptied."""
    return len([f for f in _uart_tx if f[:4] == b"$CFG"])


def settled():
    """The receiver past its UC_SETTLE: for checks that read a fix through the
    parser and are about something else (UC-SETTLE* test the rule itself)."""
    gl.st["settled"] = True


def locations():
    out = []
    for p in _posts:
        out.extend(json.loads(p["data"].decode())["locations"])
    return out


gl = _reload_logger()
gl.st.update(rx=None, valid=False, fixtype=None, quality=None)
gl._wf.wifi.update(state="off", ssid=None)
gl.log.update(online=False)
gl.up.update(left=0)


# The checks themselves are in tests/suite/NN_*.py, run here in order in this
# module's namespace (one script, as it was: each part sees what the parts
# before it defined and set). tests/suite_lint.py lints them the same way.
SUITE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "suite")


def suite_parts():
    return sorted(os.path.join(SUITE_DIR, n) for n in os.listdir(SUITE_DIR)
                  if n[:2].isdigit() and n.endswith(".py"))


for _part in suite_parts():
    with open(_part, encoding="utf-8") as _pf:
        exec(compile(_pf.read(), _part, "exec"), globals())

_run_ended.append(1)
_summary()
sys.exit(1 if failed else 0)
