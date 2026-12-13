# Smoke test of gps_logger.py itself on the MicroPython 1.29 unix port (and
# CPython): stub machine/network modules, import the module, run a few
# pure paths. Catches CPython-only idioms the CPython suite cannot see.
# Run: /path/to/micropython tests/mpy_unix_logger.py   (or python3)
import sys
import os
import json
import time
import gc

here = __file__
i = here.rfind("/")
script_dir = here[:i] if i >= 0 else "."
i = script_dir.rfind("/")
root = script_dir[:i] if i >= 0 else "."
sys.path.insert(0, root)


class _Obj:
    pass


class _Uart:
    def __init__(self, *a, **k):
        self.out = []

    def any(self):
        return 0

    def read(self, n=None):
        return None

    def readinto(self, buf):
        return 0

    def write(self, b):
        self.out.append(bytes(b))
        return len(b)


class _Dummy:
    OUT = 1

    def __init__(self, *a, **k):
        pass

    def __call__(self, *a, **k):
        return self

    def __getattr__(self, name):
        return _Dummy()


machine = _Obj()
machine.Pin = _Dummy
machine.UART = _Uart
machine.WDT = _Dummy
machine.Timer = _Dummy
machine.RTC = _Dummy
machine.freq = lambda *a: 80000000
machine.reset_cause = lambda: 1
machine.reset = lambda: None
sys.modules["machine"] = machine

network = _Obj()
network.STA_IF = 0
network.STAT_IDLE = 0
network.STAT_CONNECTING = 1
network.STAT_GOT_IP = 3
network.WLAN = _Dummy
network.hostname = lambda *a: "x"
sys.modules["network"] = network

if not hasattr(time, "ticks_ms"):       # CPython
    time.ticks_ms = lambda: int(time.time() * 1000) & 0x3FFFFFFF
    time.ticks_diff = lambda a, b: a - b
    time.ticks_add = lambda a, b: a + b
    time.sleep_ms = lambda ms: None
if not hasattr(gc, "threshold"):
    gc.threshold = lambda *a: None
if not hasattr(gc, "mem_alloc"):
    gc.mem_alloc = lambda: 50000
if not hasattr(gc, "mem_free"):
    gc.mem_free = lambda: 100000

import gps_logger as gl                 # noqa: E402

gl.DIAG = 0                             # never write the host's /diag.log
gl.LOG_DIR = "/nonexistent-gps-logger-smoke"
gl.HIST_DIR = "/nonexistent-gps-logger-smoke-hist"
if 1.0 + 1e-12 != 1.0:                  # a double build: the board's single
    gl._RF = gl.array("d", bytes(8 * 3 * gl.STILL_DEP_MAX))  # keeps its digits
gl._rcv.reset()
gl.log_reset()
gl._wf.wifi_reset()
gl.up_reset()
fails = []


def check(name, ok):
    print(("ok  " if ok else "FAIL") + " " + name)
    if not ok:
        fails.append(name)


def i7(v):
    """1e-7 degrees as "%.6f" prints them, for lines of an older NAV-PVT track."""
    q = (v + 5) // 10 if v >= 0 else -((5 - v) // 10)
    if q < 0:
        q = -q
        return "-%d.%06d" % (q // 1000000, q % 1000000)
    return "%d.%06d" % (q // 1000000, q % 1000000)


def nm(body):
    c = 0
    for ch in body.encode():
        c ^= ch
    return ("$%s*%02X" % (body, c)).encode()


gl._rcv.handle(nm("GNRMC,120001.00,A,4728.0000,N,01900.0000,E,0.1,,291026,,,A,V"))
gl._rcv.handle(nm("GNGGA,120001.00,4728.0000,N,01900.0000,E,1,12,0.9,100.0,M,"
             "40.0,M,,"))
check("NMEA parsed (GN talker)", gl.st["ok"] == 2 and gl.st["err"] == 0)
gl._rcv.handle(b"$GNGGA,1200" + nm("GNGSA,A,3,01,02,,,,,,,,,,,1.5,0.9,1.2,1"))
check("cut-off sentence glued to a whole one", gl.st["fixtype"] == 3)

# a time or date digit flipped past the checksum (two flipped bits pass the
# XOR): the sentence is bad and the track goes on; before, one such line in
# the track made a last_t no real time ever sorted above (no line, no anchor
# point until a reboot). Through the parser and log_tick, on the board's
# floats too.
gl._rcv.reset()
gl.log_reset()
gl.st["settled"] = True
k = [0]


def nd_sec(t, date):
    k[0] += 1
    lat = "4728.%04d" % (k[0] * 20)                      # ~37 m a second
    gl._rcv.handle(nm("GNRMC,%s,A,%s,N,01900.0000,E,0.1,,%s,,,A,V" % (t, lat, date)))
    gl._rcv.handle(nm("GNGGA,%s,%s,N,01900.0000,E,1,12,0.9,100.0,M,40.0,M,," % (t, lat)))
    gl.log_tick()


nd_sec("120000.00", "291026")
e0 = gl.st["err"]
nd_sec("120001.00", "2910A6")
nd_sec("120002.00", "291026")
e1 = gl.st["err"]
nd_sec("1B0003.00", "291026")
e2 = gl.st["err"]
for i in range(4, 12):
    nd_sec("1200%02d.00" % i, "291026")
check("a non-digit in the time or date is a bad sentence, the track goes on",
      e1 == e0 + 1 and e2 == e1 + 2 and len(gl.log["batch"]) == 10
      and gl.log["last_t"] == "2026-10-29T12:00:10Z"
      and gl.st["date"] == "2026-10-29")
gl._rcv.reset()
gl.log_reset()
# a date or time that does not exist is none (a month 13, an hour 25), and a
# fix a minute and more behind the last line lets go of it after ten in a row
check("_dt_s: no month 13 or hour 25, Feb 29 only in a leap year",
      gl._dt_s("2026-13-32", "12:00:00") is None
      and gl._dt_s("2026-10-29", "25:61:00") is None
      and gl._dt_s("2027-02-29", "00:00:00") is None
      and gl._dt_s("2028-03-01", "00:00:00") - gl._dt_s("2028-02-29", "00:00:00") == 86400)
gl.st.update(date="2026-10-29", time="12:00:00")
gl.log["last_t"] = "2026-10-29T12:50:03Z"
for i in range(gl.TIME_BACK_N):
    gl._time_back("2026-10-29T12:00:00Z", gl.log["last_t"])
check("time back: a false time 50 min ahead is let go of", gl.log["last_t"] is None)
gl._rcv.reset()
gl.log_reset()


# what a second of NMEA allocates, read as on the board (read_uart, then
# handle): RMC + GGA at 5 Hz, GST, GSA and GSV; each sentence's garbage
# brings the next collection (and its pause) closer
class _Feed(_Uart):
    def __init__(self):
        _Uart.__init__(self)
        self.feed(b"")

    def feed(self, data):
        self.data, self.o = memoryview(data), 0

    def any(self):
        return len(self.data) - self.o

    def readinto(self, buf):
        o = self.o
        n = min(len(buf), len(self.data) - o)
        buf[:n] = self.data[o:o + n]
        self.o = o + n
        return n


# B a sentence on the unix port (64-bit: twice the board's object sizes):
# 2655 when handle() got a copy of each line, sliced and decoded it all,
# and _second / the RMC date formatted their strings every sentence; 1646
# in place
NMEA_BUDGET = 1800


def nmea_second(k):
    out = []
    for f in range(5):
        t = "1203%02d.%02d" % (k, f * 20)
        out.append(nm("GPRMC,%s,A,4728.%04d,N,01900.0000,E,0.1,,291026,,,A"
                      % (t, k * 10 + f)))
        out.append(nm("GPGGA,%s,4728.%04d,N,01900.0000,E,1,12,0.9,100.0,M,"
                      "40.0,M,," % (t, k * 10 + f)))
    out.append(nm("GPGST,1203%02d.00,20,,,,3.0,2.5,6.0" % k))
    out.append(nm("GPGSA,A,3,01,02,03,04,,,,,,,,,1.5,0.9,1.2,1"))
    out.append(nm("GPGSV,3,1,12,01,40,083,46,02,17,308,41,03,07,344,39,04,"
                  "22,228,45"))
    return b"\r\n".join(out) + b"\r\n"


saved_uart = gl._rcv.uart
gl._rcv.uart = feed = _Feed()
gl._rcv.reset()
secs = [nmea_second(k) for k in range(10)]
n_sent = 13 * len(secs)
gc.collect()
gc.disable()
a0 = gc.mem_alloc()
for s in secs:
    feed.feed(s)
    gl._rcv.read_uart()
nmea_alloc = gc.mem_alloc() - a0
gc.enable()
gl._rcv.uart = saved_uart
print("nmea alloc %d B for %d sentences, %d B each"
      % (nmea_alloc, n_sent, nmea_alloc // n_sent))
check("NMEA read: %d sentences parsed" % n_sent,
      gl.st["ok"] == n_sent and gl.st["err"] == 0 and gl.st["seq"] == 9)
check("NMEA read: under %d B allocated a sentence" % NMEA_BUDGET,
      nmea_alloc <= NMEA_BUDGET * n_sent)
gl._rcv.reset()

# the satellite list from GSV, closed by the next round's first sentence
gl._rcv.handle(nm("GNGSA,A,3,07,,,,,,,,,,,,1.5,0.9,1.2,1"))
gl._rcv.handle(nm("GPGSV,1,1,02,07,60,010,41,11,,,,1"))
gl._rcv.handle(nm("GPGSV,1,1,00,1"))
svs = {v[0]: v for v in gl.st["svs"] or ()}
check("GSV list parsed", len(svs) == 2 and svs[7][:5] == (7, 41, 60, 10, True)
      and svs[11][2] is None)

gl.log["still"] = sl = gl._still_state()
sl.update(active=True, anchor=(47.5, 19.0), aref=(47.5, 19.0), n=10)
gl._wf.wifi["nets"] = [{"ssid": "home", "pw": "x", "home": True,
                    "hidden": False, "bssid": None, "ip": None}]
crash = None
try:
    for _ in range(4):
        gl._stay_scan([(b"K\xe1v\xe9z\xf3", b"\x04\x04\x04\x04\x04\x04", 1,
                        -60, 4, False)])
except Exception as e:
    crash = e
check("non-UTF-8 SSID scan", crash is None and len(sl["aps"]) == 1)

# the departure ring (array module, single-precision offsets) rebuilds the
# way out as regular track lines
gl.log["still"] = sl = gl._still_state()
sl.update(active=True, anchor=(47.5, 19.0), aref=(47.5, 19.0), n=10)
gl.st.update(valid=True, date="2026-10-29", alt=123.4, hdop=1.2,
             hdop_at=time.ticks_ms(), fixtype=3)
for k in range(5):
    gl.st["time"] = "06:41:%02d" % (15 + k)
    gl._ring_add(sl, time.ticks_ms(), (47.5, 19.0 + k * 0.0002), k * 15.0)
check("seconds since 2020 are small ints", 0 < gl._fix_s() < 2 ** 30)
gl._still_leave()
b = gl.log["batch"]
check("departure ring way out", len(b) == 5 and b[0]
      == "47.500000,19.000000,123.4,1.2,20261029T064115Z\n"
      and b[4] == "47.500000,19.000800,123.4,1.2,20261029T064119Z\n")
gl.log_reset()


# The way out rebuilt from the ring is the line _sample_line writes for the
# same fix, rounding included: run on a single-precision build (the board's
# floats; MICROPYTHON_F32 in the suite) as well as on doubles. Elevations
# and HDOPs that round differently in single and double precision, and
# tracks across the prime meridian and the equator (offsets from a first
# sample of the other sign were rounded there).
def ring_vs_line(lat0, lon0, dlat, dlon, alt, hdop, date="2026-10-29"):
    gl.log_reset()
    gl.log["still"] = sl = gl._still_state()
    sl.update(active=True, anchor=(lat0, lon0), aref=(lat0, lon0), n=10)
    gl.st.update(valid=True, date=date, alt=alt, hdop=hdop, fixtype=3,
                 std=None, std_at=None)
    want = []
    for k in range(gl.STILL_DEP_MAX + 20):          # (the ring wraps)
        now = time.ticks_ms()
        gl.st.update(lat=lat0 + k * dlat, lon=lon0 + k * dlon, hdop_at=now,
                     time="07:%02d:%02d" % (k // 60, k % 60))
        want.append(gl._sample_line(now, None, None)[1])
        gl._ring_add(sl, now, (gl.st["lat"], gl.st["lon"]), 10.0 + k)
    gl._still_leave()
    got = gl.log["batch"]
    want = want[-gl.STILL_DEP_MAX:]
    bad = [(w, g) for w, g in zip(want, got) if w != g]
    if bad or len(got) != len(want):
        print("ring vs line", len(got), len(want), bad[:2])
    return not bad and len(got) == len(want)


ok = True
# (positions with many digits: one that ends in a 5 right after the 6th
# decimal rounds either way on a double host, ring or not)
for case in ((47.49791234567, 19.04024561234, 0.0000271828, 0.0000397141,
              123.45, 1.25),
             (51.47781234567, -0.00213141593, 0.0000123456, 0.0000317654,
              -0.04, 0.95),
             (-0.00071234567, -78.46781234567, 0.0000191919, 0.0000072727,
              8848.86, 2.35),
             (-33.85678441234, 151.21529671234, -0.0000233333, 0.0000301234,
              58.65, 4.45),
             (64.12651234567, -21.81741234567, 0.0000191234, -0.0000277654,
              None, None)):
    ok = ring_vs_line(*case) and ok
check("departure ring rebuilds the lines _sample_line writes", ok)
# seconds in the ring count from its first sample: a fix dated 2099 (a
# receiver past a week rollover) overflowed the 32-bit array and was
# stamped 1963 on the board (CPython raises)
try:
    ok = ring_vs_line(47.5, 19.0, 0.00002, 0.00003, 100.0, 1.0, "2099-08-22")
except OverflowError as e:
    print("ring 2099", repr(e))
    ok = False
check("departure ring keeps times after 2088", ok)
gl.log_reset()


saved_svs = gl.st["svs"]


# the departure ring rebuilt: the very lines _sample_line wrote
def ring_lines():
    gl._rcv.reset()
    gl.log_reset()
    gl.log["still"] = sl = gl._still_state()
    sl.update(active=True, anchor=(47.5, 19.0), aref=(47.5, 19.0), n=10)
    want = []
    for k in range(gl.STILL_DEP_MAX + 7):
        now = time.ticks_ms()
        tm = "10:%02d:%02d" % (k // 60, k % 60)
        gl.st.update(valid=True, date="2026-10-31", time=tm, fixtype=3,
                     lat=47.49791234567 + k * 0.0000271828,
                     lon=-0.31415 - k * 0.0000314159,
                     alt=-0.04 if k % 3 else 123.45 + k,
                     hdop=1.25 + k % 3 if k % 5 else None, hdop_at=now, std=None)
        want.append(gl._sample_line(now, None, None)[1])
        gl._ring_add(sl, now, (gl.st["lat"], gl.st["lon"]), 10.0 + k)
    gl.log["batch"] = []
    gl.log["file"] = "/nonexistent-gps-logger-smoke/x.trb"
    gl._still_leave()
    got = gl.log["batch"]
    want = want[-gl.STILL_DEP_MAX:]
    bad = [(w, g) for w, g in zip(want, got) if w != g]
    if bad or len(got) != len(want):
        print("ring", len(got), len(want), bad[:2])
    gl.log_reset()
    return not bad and len(got) == len(want)


check("departure ring rebuilds its lines exactly (single precision)", ring_lines())
gl._rcv.reset()
gl.st["svs"] = saved_svs
gl.st["svs_at"] = time.ticks_ms()        # (a fresh list: an old one is none)

try:
    jd = json.loads("".join(gl._web_json_parts(gl._web_rows(), gl._sv_list())))
except Exception as e:
    print("json", repr(e))
    jd = None
check("status JSON parts are valid JSON", jd is not None
      and jd.get("satellites") and "uptime" in jd)
check("JSON parts stream", not isinstance(gl._web_json_parts(gl._web_rows(), gl._sv_list()), list))
check("UTC stamp", gl._stamp_s(1793256075 - gl.EPOCH_DAYS * 86400)[0] == "2026-10-29T06:41:15Z")
check("uptime counter", gl.uptime_s() >= 0)
check("upload wait without holds", gl._wf._upload_wait(time.ticks_ms()) == 0)

# read_batch parses a .trk in place (bytearray.find/count, float() of a
# memoryview, bytes %): the MicroPython side of the CPython suite
trk = "/tmp/gps-logger-smoke-%d.trk" % time.ticks_ms()
with open(trk, "wb") as f:
    f.write(b"#TRK1\n47.500000,19.000000,100.0,0.9,20261029T101500Z\n-\n"
            b"47.5,19.1,,,20261029T101501Z\n" + b"x" * 700 + b"\n"
            b"47.6,19.\xff1,,,20261029T101502Z\n"
            b"47.7,19.2,,,2026102XT101503Z\n#END\n"
            b"48.0,20.0,,,20261029T101504Z\n")
try:
    n, n_ok, size, new_off, eof = gl.read_batch(trk, 0)
    locs = json.loads(bytes(gl._body[:size]))["locations"]
finally:
    os.remove(trk)
check("read_batch .trk in place", (n, n_ok, eof) == (4, 2, True)
      and locs[0]["geometry"]["coordinates"] == [19.0, 47.5]
      and locs[0]["properties"]["timestamp"] == "2026-10-29T10:15:00Z"
      and locs[0]["properties"]["horizontal_accuracy"] == 4.5
      and locs[1]["properties"]["timestamp"] == "2026-10-29T10:15:01Z"
      and "altitude" not in locs[1]["properties"])

# a .trb: flush's encoder, then read_batch decoding it to the same JSON as
# the .trk of the same lines, also resumed mid-file from a keyframe (ints,
# bytearray +=, bytes %, the varints: the MicroPython side)
tl = []
la, lo = 471853560, 184269340
for i in range(130):
    la += 1350 - i * 7
    lo -= 800 + i
    tl.append("%s,%s,%.1f,%d,%.1f,%s\n" % (
        i7(la), i7(lo), 120.0 + i * 0.3 - (i % 7), 2 + i % 3,
        12.0 + (i % 11) * 0.4, gl._stamp_s(215611200 + i + i // 40 * 30)[1]))
tl.append("-12.5,-0.000001,,1.2,20261101T090000Z\n")
base = "/tmp/gps-logger-smoke-%d" % time.ticks_ms()


def _kb_encode(lines, k, seg):
    gl._kb_start()
    out = bytearray()
    while gl._kq[0] < k:
        out += gl._kb_part(lines, k, seg)
    return out


body = _kb_encode(tl, len(tl), [70])
outs = []
try:
    with open(base + ".trb", "wb") as f:
        f.write(b"#TRKB\n" + body + b"#END\n")
    with open(base + ".trk", "wb") as f:
        f.write(("#TRK2\n" + "".join(tl[:70]) + "-\n" + "".join(tl[70:])
                 + "#END\n").encode())
    for ext in (".trb", ".trk"):
        got, off, key = [], 0, None
        while True:
            n, n_ok, size, new_off, eof = gl.read_batch(base + ext, off, key)
            got.append(bytes(gl._body[:size]))
            key = gl._rk[0]
            if eof:
                break
            off = new_off
        outs.append(got)
    n, n_ok, size, new_off, eof = gl.read_batch(base + ".trb", 0)
    mid = gl.read_batch(base + ".trb", new_off, gl._rk[0])
    tail = bytes(gl._body[:mid[2]])
finally:
    for ext in (".trb", ".trk"):
        os.remove(base + ext)
check("trb: same JSON as the .trk, %d B for %d points"
      % (len(body), len(tl)), outs[0] == outs[1] and len(outs[0]) == 3
      and len(body) < 12 * len(tl))
check("trb: resumed from a keyframe mid-file", tail == outs[1][1])

# the .trb read allocates about what the .trk read does: it runs right
# before a TLS POST, when the heap is tightest (it made ~2.7 times the
# garbage: a bytes % per field, a tuple per record, the date tuple)
if hasattr(gc, "mem_alloc"):
    base = "/tmp/gps-logger-alloc-%d" % time.ticks_ms()
    tl2 = tl[:50]
    try:
        with open(base + ".trb", "wb") as f:
            f.write(b"#TRKB\n" + _kb_encode(tl2, len(tl2), None) + b"#END\n")
        with open(base + ".trk", "wb") as f:
            f.write(("#TRK2\n" + "".join(tl2) + "#END\n").encode())
        used = {}
        for ext in (".trk", ".trb"):
            gc.collect()
            gc.disable()
            a0 = gc.mem_alloc()
            gl.read_batch(base + ext, 0)
            used[ext] = gc.mem_alloc() - a0
            gc.enable()
    finally:
        for ext in (".trb", ".trk"):
            os.remove(base + ext)
    print("read_batch alloc", used)
    check("trb: read_batch allocates at most 1.25 x the .trk read",
          used[".trb"] <= used[".trk"] * 1.25)

# the day history as the page reads it: /hist from each reply's
# X-Hist-Next until X-Hist-End
class _Sink:
    def __init__(self, keep=True):
        self.keep = keep
        self.out = []

    def settimeout(self, t):
        pass

    def sendall(self, b):
        if self.keep:
            self.out.append(bytes(b))


def hist_day(day):
    txt, o = b"", 0
    for _ in range(1000):
        c = _Sink()
        gl._web_hist(c, ("/hist?d=%s&o=%d" % (day, o)).encode())
        head, body = b"".join(c.out).split(b"\r\n\r\n", 1)
        nx = en = None
        for h in head.split(b"\r\n"):
            if h.startswith(b"X-Hist-Next: "):
                nx = int(h[13:])
            elif h.startswith(b"X-Hist-End: "):
                en = int(h[12:])
        txt += body
        if nx is None or nx >= en:
            break
        o = nx
    return txt.decode()


# an uploaded .trb batch goes to the day history without a list of its
# lines (it built ~100 objects right after the POST): what a batch of 50
# allocates beyond one of 10 is under 40 bytes a point
if hasattr(gc, "mem_alloc"):
    base = "/tmp/gps-logger-hist-%d" % time.ticks_ms()
    hist_dir0, free0 = gl.HIST_DIR, gl.free
    gl.HIST_DIR = base + "-hist"
    gl.free = lambda: None
    hist_alloc = {}
    hist_txt = ""
    try:
        for k in (10, 50):
            tl3 = tl[:k]
            with open(base + ".trb", "wb") as f:
                f.write(b"#TRKB\n" + _kb_encode(tl3, k, None) + b"#END\n")
            gl._hist_batch(base + ".trb", 0, 1 << 20, None)   # (day file made)
            gc.collect()
            gc.disable()
            a0 = gc.mem_alloc()
            gl._hist_batch(base + ".trb", 0, 1 << 20, None)
            hist_alloc[k] = gc.mem_alloc() - a0
            gc.enable()
        hist_txt = hist_day(tl[0][-17:-9])
        # a /hist reply allocates about what a text day's did (its send
        # buffer, the head), whatever the day's length (no list of lines)
        tl4 = []
        for i in range(2000):
            tl4.append("%s,%s,%.1f,%d,%.1f,%s\n" % (
                i7(471853560 + i * 1311), i7(184269340 - i * 977),
                120.0 + (i % 9) * 0.3, 2 + i % 3, 12.0 + (i % 11) * 0.4,
                gl._stamp_s(215697600 + i + i // 500)[1]))
        for i in range(0, 2000, 50):
            with open(base + "-h.trb", "wb") as f:
                f.write(b"#TRKB\n" + _kb_encode(tl4[i:i + 50], 50, None) + b"#END\n")
            gl._hist_batch(base + "-h.trb", 0, os.stat(base + "-h.trb")[6], None)
        os.remove(base + "-h.trb")
        day4 = tl4[0][-17:-9]
        with open(gl.HIST_DIR + "/20261001.trk", "w") as f:
            f.write("".join(tl4[:400]))
        web_alloc = []
        for q in ("20261001&o=0", day4 + "&o=0", day4 + "&o=6000"):
            gc.collect()
            gc.disable()
            a0 = gc.mem_alloc()
            gl._web_hist(_Sink(False), ("/hist?d=" + q).encode())
            web_alloc.append(gc.mem_alloc() - a0)
            gc.enable()
        hist4 = hist_day(day4)
    finally:
        os.remove(base + ".trb")
        for n in os.listdir(gl.HIST_DIR):
            os.remove(gl.HIST_DIR + "/" + n)
        os.rmdir(gl.HIST_DIR)
        gl.HIST_DIR, gl.free = hist_dir0, free0
    print("hist alloc", hist_alloc, "web", web_alloc)
    check("trb: an uploaded batch goes to the day history as its records, "
          "read back as its text, under 40 bytes allocated a point",
          hist_txt == "".join(tl[:10]) * 2 + "".join(tl[:50]) * 2
          and (hist_alloc[50] - hist_alloc[10]) < 40 * 40)
    check("trb: a /hist reply of a 2000-point .trb day decodes it whole, "
          "a reply allocating at most 1.5 KB more than a text day's",
          hist4 == "".join(tl4) and abs(web_alloc[1] - web_alloc[2]) <= 128
          and web_alloc[1] <= web_alloc[0] + 1536)

# the hidden home's learned BSSIDs survive a reboot (/home_aps: hex lines,
# bytes.find and a bytearray parse, no binascii); garbage lines are skipped
gl.HOME_APS_FILE = "/tmp/gps-logger-smoke-aps-%d" % time.ticks_ms()
free0 = gl.free
gl.free = lambda: None
try:
    gl._wf.wifi["home_aps"] = [b"\x01\x02\x03\xaa\xbb\xcc", b"\xff" * 6]
    gl._wf._home_aps_save()
    with open(gl.HOME_APS_FILE, "ab") as f:
        f.write(b"zz\n\xff\xfe\nABCDEF012345\n")
    gl._wf._home_aps_load()
    aps = gl._wf.wifi["home_aps"]
finally:
    gl.free = free0
    try:
        os.remove(gl.HOME_APS_FILE)
    except OSError:
        pass
check("home_aps file round trip", aps == [b"\x01\x02\x03\xaa\xbb\xcc",
                                          b"\xff" * 6,
                                          b"\xab\xcd\xef\x01\x23\x45"])

# the learned home positions too (/home_pos: "lat lon ssid" lines, the SSID
# bytes in hex); distinct SSID bytes survive a reboot, but a legacy
# display name that could describe either profile is ignored.
gl.HOME_POS_FILE = "/tmp/gps-logger-smoke-pos-%d" % time.ticks_ms()
gl.free = lambda: None
try:
    gl._wf.wifi["home_pos"] = [(47.123456, 19.654321, b"caf\xe9"),
                              (-33.5, -70.25, b"caf\xc3\xa9")]
    gl._wf._home_pos_save()
    with open(gl.HOME_POS_FILE, "ab") as f:
        f.write(b"zz\n1 2 68 4\n1 2 3\n\xff\xfe 1 68\nnan 19 68\n"
                b"10.5 -20.25 636166c3a9\n11 12 68\n13 14 68\n")
    gl._wf._home_pos_load()
    hp = gl._wf.wifi["home_pos"]
finally:
    gl.free = free0
    try:
        os.remove(gl.HOME_POS_FILE)
    except OSError:
        pass
check("home_pos file round trip", len(hp) == 4
      and [a[2] for a in hp] == [b"caf\xe9", b"caf\xc3\xa9", b"h", b"h"]
      and gl._wf._home_pos_m((47.123456, 19.654321), b"caf\xe9") < 1
      and gl._wf._home_pos_m((47.123456, 19.654321), b"caf\xc3\xa9") > 1000
      and all(abs(a[0] - b[0]) < 1e-4 and abs(a[1] - b[1]) < 1e-4
              for a, b in zip(hp, [(47.123456, 19.654321), (-33.5, -70.25),
                                   (11, 12), (13, 14)])))

# gps_route (the display's route, split out of the logger): bound to this
# logger by sys.modules[__name__] at its import, and its save and load go
# through the logger's free(), MIN_FREE, _stamp, os and open
import gps_route
_rtf = "/tmp/gps-logger-smoke-route-%d.bin" % time.ticks_ms()
gps_route.ROUTE_FILE = _rtf
_R = gps_route._Rt
_rt_free = gl.free                       # (LOG_DIR is not there: free() is
gl.free = lambda: 1 << 20                # None, the save would skip; set on
gps_route._rt_start()                    # the logger, seen through L)
_R.day, _R.n, _R.cm = 1, 0, 0
gps_route._rt_add(47123456, 19654321, 1)
gps_route._rt_add(47124456, 19655321, 0)
gps_route._rt_save(0)
gl.free = _rt_free
_R.n = 0
_rt_ok = gps_route._rt_load()
check("gps_route bound to the logger; a route saved and read back through it",
      gps_route.L is gl and gl._Rt is _R and _rt_ok and _R.n == 2 and _R.day == 1
      and _R.pts[2] >> 1 == 47124456 and _R.pts[3] == 19655321)
try:
    os.remove(_rtf)
except OSError:
    pass

# gps_battery (the battery, split out of the logger): bound by bind() at the
# logger's import, its voltage table worked out of the logger's VBAT_OCV;
# the per cent and the page's text read the logger's settings through L
import gps_battery
check("gps_battery bound to the logger; per cent and text through it",
      gps_battery.L is gl and gl._bat is gps_battery
      and len(gps_battery._VB_MV) == len(gl.VBAT_OCV)
      and gps_battery._VB_MV[0] == int(gl.VBAT_OCV[0] * 1000 + 0.5)
      and gps_battery._vbat_pct(gl.VBAT_OCV[0]) == gl.VBAT_PCT[0]
      and gps_battery._battery(3.95, 0.01) == "92 % (3.95 V)")

# gps_wifi (the WiFi, split out of the logger): bound to this logger at its
# import; its state (wifi) and the logger's settings read through L
import gps_wifi
gps_wifi.wifi_reset()
check("gps_wifi bound to the logger; its state reset through it",
      gps_wifi.L is gl and gl._wf is gps_wifi and gps_wifi.wifi["state"] == "off"
      and gps_wifi.at_home() in (True, False))

# 2026-11 review: the real things only this port has. The real gc, the real
# poll on a real socket, what the passes without a client allocate
if sys.implementation.name == "micropython":
    check("gc.threshold(8192) set by the import", gc.threshold() == 8192)


    def _alloc(fn, n=100):
        gc.collect()
        gc.disable()
        a0 = gc.mem_alloc()
        for _ in range(n):
            fn()
        a1 = gc.mem_alloc()
        gc.enable()
        return (a1 - a0) // n


    import socket as _socket
    gl._wf.wifi_reset()
    gl.up_reset()
    gl._wf.wifi.update(state="connected", home=True)
    gl.WEB = True
    for k in range(8):                  # a free port
        gl.WEB_PORT = 20000 + (time.ticks_ms() * 7 + k * 1013) % 20000
        gl.web_tick()
        if gl._web_sock is not None:
            break
    poll_up = gl._web_sock is not None and gl._web_poll is not None
    idle = _alloc(gl.web_tick)
    guard = _alloc(lambda: gl._guarded("web", gl.web_tick))
    print("web idle alloc", idle, "guarded", guard)
    check("web: a real poll on the listening socket; no client: 0 bytes a pass",
          poll_up and idle == 0 and guard == 0)
    # the same poll sees a client come: the socket is taken and answered
    cl = _socket.socket(_socket.AF_INET, _socket.SOCK_STREAM)
    cl.connect(_socket.getaddrinfo("127.0.0.1", gl.WEB_PORT)[0][-1])
    cl.write(b"GET /nope HTTP/1.0\r\n\r\n")
    for _ in range(20):
        gl.web_tick()
    got = cl.read(12)
    cl.close()
    gl._web_close()
    check("web: ipoll(0) wakes for a client, the poll goes with the socket",
          got == b"HTTP/1.0 404" and gl._web_poll is None and gl._web_sock is None)
    gl.WEB = False
    gl.up["next_at"] = time.ticks_add(time.ticks_ms(), 10000000)
    up_alloc = _alloc(gl.upload_tick)
    print("upload_tick alloc", up_alloc)
    check("upload_tick that waits allocates nothing (no cell)", up_alloc == 0)
    gl._wf.wifi_reset()

    # the display on the real framebuf: glyphs outside the band skipped, each
    # byte to the panel as when every glyph went into every band
    sent = []


    class _Spi:
        def __init__(self, *a, **k):
            pass

        def write(self, b):
            sent.append(bytes(b))


    class _Pin(_Dummy):
        OUT = 1


    machine.SPI = _Spi
    machine.PWM = _Dummy
    import gps_tft as tft
    tft.Pin = _Pin
    tft.time = _Obj()
    tft.time.sleep_ms = lambda ms: None
    tft.start(100, 21)
    view = (bytearray(b"\x00\x80\x50\x19"), 2, 0, 1)
    states = ((view, "8,6 km", True, 22, "11:42", 3, 3, "1284", True, (42, "7 nap")),
              (None, "", False, 0, "--:--", None, 0, "", False, None),
              (view, "99,9 km", True, 9, "23:59", 0, 1, "kész", False, (100, "tele")),
              ((view[0], 0, 0, 2), "0,0 km", True, 12, "00:00", 1, 2, "99999", True, (75, "<1 óra")))


    def panel():
        del sent[:]
        for s in states:
            tft._D.top = tft._D.low = None
            tft.set_state(*s)
            tft.frame()
        return b"".join(sent)


    def text_all(fb, font, s, x, base, tone, bg=tft.PAPER):
        f, mv = font
        p = tft._gs4_palette(tone, bg)
        y = base - f[5]
        h = f[4]
        for ch in s:
            i = tft._index(f, ch)
            w = f[1][i]
            o = f[2][i * 2] | f[2][i * 2 + 1] << 8
            fb.blit((mv[o:o + (w + 1) // 2 * h], w, h, tft.framebuf.GS4_HMSB), x, y, tft._COL[bg], p)
            x += w
        return x


    now_panel = panel()
    text_now = tft._text
    tft._text = text_all
    all_panel = panel()
    tft._text = text_now
    out_band = _alloc(lambda: tft._text(tft._D.fb, tft._SATS, "12", 4, 500, tft.INK))
    print("tft panel bytes", len(now_panel), "out of band alloc", out_band)
    check("tft: on the real framebuf the panel gets each byte as before, a text "
          "outside the band allocates nothing",
          len(now_panel) > 50000 and now_panel == all_panel and out_band == 0)



# the battery's numbers the way the board computes them (single precision on
# MICROPYTHON_F32): the median of the reads, the per cent, the fit
class _Adc:
    ATTN_2_5DB = 1

    def __init__(self, pin, atten=None):
        pass

    def read_uv(self):
        return 806000


machine.ADC = _Adc
gl._bat._vb[:] = [None, None, None, None, None, 0]
vb = gl._bat._vbat()
gl._bat._vb_hist[:] = [(t, 80 - t / 120.0) for t in range(0, 1801, 60)]
vb_left = gl._bat._vbat_fit()
gl._bat._vb_left[0] = vb_left
print("vbat", vb, gl._bat._vbat_now(), vb_left, gl._bat._tft_bat())
check("vbat: 3.95 V is 92 %, 0.5 %/min from 65 % about 2 h 10 min, the display's text",
      vb == (3.95, 0.0) and gl._bat._vbat_now() == 92 and vb_left is not None
      and 7700 <= vb_left <= 7900 and gl._bat._tft_bat() == (92, "2 óra"))
# the jump's mV (_vbat_mv) in single precision: each VBAT_OCV row is a whole
# number of mV a point from the next (VBAT_PCT), so every whole per cent is
# its whole mV, as the host's double reads it (compared as floats, the device
# took 20 of the 32 pairs exactly 45 mV apart for a jump, the host 2)
vb_omv = [int(x * 1000 + 0.5) for x in gl.VBAT_OCV]
vb_q = gl.VBAT_PCT
vb_exp = []
for p_ in range(101):
    i_ = 1
    while vb_q[i_] > p_:
        i_ += 1
    vb_exp.append(vb_omv[i_] + (vb_omv[i_ - 1] - vb_omv[i_]) * (p_ - vb_q[i_])
                  // (vb_q[i_ - 1] - vb_q[i_]))
vb_mv = [gl._bat._vbat_mv(p_) for p_ in range(101)]
check("vbat: _vbat_mv of every whole per cent is its whole mV on VBAT_OCV",
      vb_mv == vb_exp and all(type(x_) is int for x_ in vb_mv))
del machine.ADC
gl._bat._vb[:] = [None, None, None, None, None, 0]
gl._bat._vb_hist[:] = []
gl._bat._vb_left[0] = None

# track-line numbers the way the board reads them: MicroPython's float()
# takes ".", "+." and ".e1" as 0.0 (CPython raises), and single precision
# rounds 90.000003 onto 90.0
ff = []
for txt in (b".", b"+.", b".e1", b"e1", b"-.e5", b"47.5", b"5e1"):
    gl._rbuf[0:len(txt)] = txt
    ff.append(gl._fnum(0, len(txt)))
fp = []
for txt, lim in ((b"90.000003", 90), (b"90.000000", 90), (b"900000001e-7", 90),
                 (b"89.999999", 90), (b"179.999999", 180), (b"-179.999995", 180)):
    gl._rbuf[0:len(txt)] = txt
    fp.append(gl._past(0, len(txt), lim))
print("fnum", ff, "past", fp, float("179.999999"))
check("track fields: no digit before the exponent is no number; past the limit is past "
      "it where single precision rounds onto it, under it is not (89.999999 is 90.0 too)",
      ff == [None, None, None, None, None, 47.5, 50.0]
      and fp == [True, False, True, False, False, False])

# NMEA minutes the way the board reads them: single precision rounds
# 59.999999 onto 60.0, a valid position dropped as a bad sentence
dg = []
for v, h, ax in (("4759.999999", "N", "NS"), ("17959.999999", "E", "EW"),
                 ("4760.000000", "N", "NS"), ("47+5.5", "N", "NS")):
    try:
        dg.append(round(gl._rcv._deg(v, h, ax), 3))
    except ValueError:
        dg.append("bad")
print("deg", dg)
check("NMEA minutes: under 60 by their text, not by a single-precision float",
      dg == [48.0, 180.0, "bad", "bad"])

if fails:
    raise SystemExit("mpy logger smoke FAILED: %s" % ", ".join(fails))
print("mpy logger smoke passed")
