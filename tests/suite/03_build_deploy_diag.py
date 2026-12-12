# Part 3 of the suite (tests/test_gps_logger.py runs it): see
# tests/suite/README.md. Run in the runner's namespace, in order.


# Optional: real MicroPython 1.29 unix port (API-gap catch).
mpy_bin = os.environ.get("MICROPYTHON")
if not mpy_bin:
    for cand in (
            "/tmp/micropython/ports/unix/build-standard/micropython",
            os.path.join(ROOT, "micropython")):
        if os.path.isfile(cand) and os.access(cand, os.X_OK):
            mpy_bin = cand
            break
if mpy_bin:
    import subprocess
    script = os.path.join(ROOT, "tests", "mpy_unix_check.py")
    try:
        out = subprocess.check_output([mpy_bin, script],
                                      stderr=subprocess.STDOUT, timeout=20)
        text = out.decode() if isinstance(out, bytes) else out
        print(text.rstrip())
        check("mpy-unix: v1.29 has no str.isalnum",
              "isalnum False" in text or "isalnum False" in text.replace("=", " "))
        check("mpy-unix: safe_name helpers passed",
              "mpy unix check passed" in text)
    except Exception as e:
        check("mpy-unix: ran MicroPython unix port", False, repr(e))
    try:
        out = subprocess.check_output(
            [mpy_bin, os.path.join(ROOT, "tests", "mpy_unix_logger.py")],
            stderr=subprocess.STDOUT, timeout=60)
        text = out.decode() if isinstance(out, bytes) else out
        print(text.rstrip())
        check("mpy-unix: gps_logger imports and runs (smoke)",
              "mpy logger smoke passed" in text, text[-300:])
    except Exception as e:
        out = getattr(e, "output", b"") or b""
        check("mpy-unix: gps_logger smoke", False, repr(e) + " "
              + out.decode(errors="replace")[-400:])

else:
    skip_check("mpy-unix", "no micropython binary")

# Optional: a single-precision unix build, floats as on the board (ESP32:
# MICROPY_FLOAT_IMPL_FLOAT). The smoke's departure ring checks then see what
# the board writes, which a double build cannot show. Build it with
#   make -C ports/unix BUILD=build-f32 PROG=micropython-f32 \
#     CFLAGS_EXTRA=-DMICROPY_FLOAT_IMPL=MICROPY_FLOAT_IMPL_FLOAT
mpy_f32 = os.environ.get("MICROPYTHON_F32")
if mpy_f32:
    import subprocess
    try:
        out = subprocess.check_output(
            [mpy_f32, "-c", "print(1.0 + 1e-12 == 1.0)"],
            stderr=subprocess.STDOUT, timeout=20)
        single = out.decode().strip() == "True"
        out = subprocess.check_output(
            [mpy_f32, os.path.join(ROOT, "tests", "mpy_unix_logger.py")],
            stderr=subprocess.STDOUT, timeout=60)
        text = out.decode()
        print(text.rstrip())
        check("mpy-unix-f32: gps_logger smoke on single-precision floats",
              single and "mpy logger smoke passed" in text,
              "single=%s %s" % (single, text[-300:]))
    except Exception as e:
        out = getattr(e, "output", b"") or b""
        check("mpy-unix-f32: gps_logger smoke", False, repr(e) + " "
              + out.decode(errors="replace")[-400:])
else:
    skip_check("mpy-unix-f32", "MICROPYTHON_F32 not set")

# RCV-SIM: tests/rcv_sim.py, a stateful UC6580 and the loop on a fake clock,
# on single-precision floats: no fix dated with a day it was not sent on (a
# day of silence dated the next GGA-only second a day back: seeds 6, 14,
# 16, 17 of 40 events, before its GSA rounds came with a fix), no position
# out of range, no exception or bug, no 3D fix type without a 3D GSA round
# since the fix came back, a banner glued to a cut sentence a restart, the
# setup back at the end
if mpy_f32:
    # the seeds side by side (one at a time a busy machine timed one out),
    # each one's time said; one starts 200 s before the ticks wrap
    import time as _rs_time
    _rs_runs = [(str(x_), "40") for x_ in (1, 6, 14, 16, 17)] + [("3", "30", "x", str((1 << 30) - 200000))]
    # (each to its own file: on pipes read one after the other a chatty run
    # filled its 64 KB and waited, the "parallel" runs went one by one)
    _rs_p, _rs_out = [], []
    try:
        for r_ in _rs_runs:
            fo_ = tempfile.TemporaryFile()
            _rs_p.append((r_, _rs_time.time(), fo_, subprocess.Popen(
                [mpy_f32, "-X", "heapsize=64M", os.path.join(ROOT, "tests", "rcv_sim.py")] + list(r_),
                stdout=fo_, stderr=subprocess.STDOUT)))
        for r_, t0_, fo_, p_ in _rs_p:
            try:
                p_.wait(timeout=900)
                fo_.seek(0)
                last_ = fo_.read().decode(errors="replace").strip().splitlines()[-1:] or [""]
                _rs_out.append(last_[0])
                print("rcv_sim %s: %.0f s" % (" ".join(r_), _rs_time.time() - t0_))
            except Exception as e:
                _rs_out.append(repr(e))
    finally:
        for r_, t0_, fo_, p_ in _rs_p:
            if p_.poll() is None:
                p_.kill()
                p_.wait()
            fo_.close()
    check("RCV-SIM: the receiver simulator holds on 6 runs (dates, range, setup; silences "
          "near GPS_SILENT, reads blocked over a minute, restarts at a silence's end, the "
          "ticks wrap)", all(re.match(r"seed \d+ bad 0 ", l_) for l_ in _rs_out), repr(_rs_out))
else:
    skip_check("RCV-SIM", "MICROPYTHON_F32 not set")

# TRACK-FUZZ: tests/track_fuzz.py, the track writer under power cuts,
# partial writes, failed closes and MemoryErrors: every point read back
# once and in order unless it was in RAM at a cut or dropped on purpose
# (a footer cut that failed sent 36 points twice; seeds 39 and 140 with
# no failed close committing)
import subprocess  # noqa: E402
_tf = subprocess.run([sys.executable, os.path.join(ROOT, "tests", "track_fuzz.py")]
                     + [str(x_) for x_ in range(1, 31)] + ["%d:0" % x_ for x_ in (39, 64, 140)],
                     capture_output=True, text=True, timeout=300)
_tf_lines = [l_ for l_ in _tf.stdout.splitlines() if l_.startswith(("ok ", "FAULT "))]
check("TRACK-FUZZ: 33 seeds of power cuts and write faults: no duplicate, no garbage, "
      "no unexplained loss", _tf.returncode == 0 and len(_tf_lines) == 33
      and all(l_.startswith("ok ") for l_ in _tf_lines),
      repr([l_ for l_ in _tf_lines if not l_.startswith("ok ")][:3] or _tf.stderr[-300:]))

# OTA-CUTSIM: tests/ota_cutsim.py, the OTA's whole life (install, every
# boot's gps_boot and ota_boot, the pending run, the rollback) with a power
# cut at each flash step, in three modes (WiFi, none, the old firmware's
# watchdog before its ota_boot): the running firmware has its module and
# page, a new one confirmed, nothing good bad (a "valid" left by a cut made
# a good build bad in the watchdog mode)
_oc = subprocess.run([sys.executable, os.path.join(ROOT, "tests", "ota_cutsim.py")],
                     capture_output=True, text=True, timeout=900)
_oc_lines = [l_ for l_ in _oc.stdout.splitlines() if l_.startswith(("ok ", "FAULT "))]
check("OTA-CUTSIM: a power cut at each OTA flash step (also right after an open for "
      "writing), four modes (WiFi, none, a watchdog before ota_boot, a crashing build): no fault",
      _oc.returncode == 0 and len(_oc_lines) == 4 and all(l_.startswith("ok ") for l_ in _oc_lines),
      repr(_oc_lines or _oc.stderr[-300:]))

# The same smoke under CPython (keeps the script itself working)
import subprocess
try:
    out = subprocess.check_output(
        [sys.executable, os.path.join(ROOT, "tests", "mpy_unix_logger.py")],
        stderr=subprocess.STDOUT, timeout=60)
    smoke = out.decode()
except subprocess.CalledProcessError as e:
    smoke = e.output.decode(errors="replace")
check("SMOKE: tests/mpy_unix_logger.py passes under CPython",
      "mpy logger smoke passed" in smoke, smoke[-300:])

# WEB-LOOPBACK: the status page over real loopback sockets (slow, stalled,
# empty, oversized, reset and deadline clients, gzip) on the unix port and
# CPython
import gzip
lb_td = tempfile.mkdtemp(prefix="loopgz-")
lb_gz = os.path.join(lb_td, "web.html.gz")
with open(os.path.join(ROOT, "web.html"), "rb") as f:
    lb_page = f.read()
lb_plain = os.path.join(lb_td, "web.min.html")
with open(lb_plain, "wb") as f:
    f.write(_page_min(lb_page))
with open(lb_gz, "wb") as f:              # (as deploy.sh makes it)
    f.write(_gz_small(_page_min(lb_page), gl.WEB_GZ_WBITS))
for interp, tag in ((mpy_bin, "MicroPython unix"), (sys.executable, "CPython")):
    if not interp:
        skip_check("WEB-LOOPBACK on " + tag, "no binary")
        continue
    try:
        out = subprocess.check_output(
            [interp, os.path.join(ROOT, "tests", "web_loopback.py"), lb_gz, lb_plain],
            stderr=subprocess.STDOUT, timeout=60)
        loop_out = out.decode()
    except subprocess.CalledProcessError as e:
        loop_out = e.output.decode(errors="replace")
    except Exception as e:
        loop_out = repr(e)
    check("WEB-LOOPBACK: tests/web_loopback.py passes on " + tag,
          "web loopback passed" in loop_out, loop_out[-600:])
    check("WEB-LOOPBACK-GZIP: a client accepting gzip gets web.html.gz on "
          + tag, "ok   GET / with Accept-Encoding gzip" in loop_out,
          loop_out[-600:])
    check("WEB-LOOPBACK-INFLATE: a client without gzip gets web.html byte "
          "for byte from web.html.gz alone on " + tag,
          "ok   GET / without gzip, only web.html.gz" in loop_out,
          loop_out[-600:])
    check("WEB-LOOPBACK-DIAG: /diag?f=0 paged over a socket is diag.log "
          "byte for byte, a missing diag.1 a 404, on " + tag,
          "ok   GET /diag?f=0 paged from o is diag.log" in loop_out
          and "ok   GET /diag?f=1 without diag.1 is a 404" in loop_out,
          loop_out[-600:])
    if interp == mpy_bin:
        check("WEB-LOOPBACK-HEAP: the inflate's live heap stays small on "
              + tag, "ok   the inflate's live heap" in loop_out,
              loop_out[-600:])
shutil.rmtree(lb_td, ignore_errors=True)

# DEPLOY: deploy.sh against a fake board (mpremote runs the board-side code
# under CPython in a directory): files go to <name>.new, are checked by size
# and SHA-256, then renamed over the old ones; low flash or a bad copy stops
# it with the old files untouched (a cut copy left an unimportable module)
FAKE_PY = r"""#!/usr/bin/env python3
import os, sys
a = sys.argv[1:]
if a[:1] == ["-c"]:
    if "importlib.metadata" in a[1]:     # (deploy.sh's mpy-cross version)
        print(os.environ.get("FAKE_MPYV", "1.29.0.post2"))
    sys.exit(0)
if a and a[0].endswith(("web_min.py", "firmware.py")):   # the real tools
    os.execv(sys.executable, [sys.executable] + a)
if os.environ.get("FAKE_PY_LOG"):
    with open(os.environ["FAKE_PY_LOG"], "a") as f:
        f.write(" ".join(a) + "\n")
out = a[a.index("-o") + 1]
with open(a[-1], "rb") as f, open(out, "wb") as g:
    g.write(b"MPY" + f.read())
"""
FAKE_SHIM = r"""
import sys, os, types
sys.implementation._machine = os.environ.get(
    "FAKE_MACHINE", "Heltec Wireless Tracker with ESP32S3")
m = types.ModuleType("machine")
class RTC:
    def memory(self, b=None):
        open(".rtc", "wb").write(b)
m.RTC = RTC
sys.modules["machine"] = m
if os.environ.get("FAKE_RENAME_MAX"):    # a swap cut after n renames
    _rn = [int(os.environ["FAKE_RENAME_MAX"])]
    _orn = os.rename
    def _ren(a, b):
        if _rn[0] <= 0:
            raise OSError(5, "EIO")
        _rn[0] -= 1
        _orn(a, b)
    os.rename = _ren
if os.environ.get("FAKE_FREE_BLOCKS"):
    _blocks = int(os.environ["FAKE_FREE_BLOCKS"])
    os.statvfs = lambda p: (4096, 4096, 512, _blocks, _blocks, 0, 0, 0, 0,
                            255)
"""
FAKE_MPREMOTE = r"""#!/usr/bin/env python3
import os, sys, json, subprocess
dev, log = os.environ["FAKE_DEV"], os.environ["FAKE_LOG"]
a = sys.argv[1:]
assert a[0] == "connect", a
cmds = [[]]
for x in a[2:]:
    if x == "+":
        cmds.append([])
    else:
        cmds[-1].append(x)
with open(log, "a") as f:
    f.write(json.dumps(cmds) + "\n")
def logger(s):                  # what the logger does: a session's raw REPL
    with open(os.environ["FAKE_LOGGER"], "a") as f:      # stops it
        f.write(s + "\n")
logger("stop")
shim = open(os.environ["FAKE_SHIM"]).read()
for c in cmds:
    if c[:2] == ["exec", "--no-follow"]:
        logger("run " + c[2])   # (not run here: it would not return)
    elif c[0] == "reset":       # main.py runs it again; an OTA being
        mark = os.path.join(os.path.dirname(dev), "reset-failed")
        if os.environ.get("FAKE_RESET_FAIL") == "2" or (
                os.environ.get("FAKE_RESET_FAIL") and not os.path.exists(mark)):
            open(mark, "w").close()             # (the link gone with it)
            sys.exit(1)
        logger("reset" + (" pending" if os.path.exists(    # validated aborts
            os.path.join(dev, "ota.pending")) else ""))
    elif c[0] == "exec":
        if os.environ.get("FAKE_GARBLE") and "gps_frozen" in c[1]:
            print("could not enter raw repl")    # no frozen/plain answer
            sys.exit(1)
        env = dict(os.environ)
        swap = "print('swapped', n)" in c[1]
        noex = os.path.join(os.path.dirname(dev), "swap-noexec")
        if swap and env.get("FAKE_SWAP_NOEXEC") and not os.path.exists(noex):
            open(noex, "w").close()             # (the first swap never ran:
            print("could not enter raw repl")   # no traceback, no marker)
            sys.exit(1)
        if swap and env.get("FAKE_DPL_GONE"):   # (gone since the copy check)
            gone = os.path.join(dev, env["FAKE_DPL_GONE"] + ".dpl")
            if os.path.exists(gone):
                os.remove(gone)
        mark = os.path.join(os.path.dirname(dev), "swap-cut")
        if not swap or (os.path.exists(mark) and not env.get("FAKE_RENAME_ALL")):
            env.pop("FAKE_RENAME_MAX", None)    # (the first swap only is cut)
        elif env.get("FAKE_RENAME_MAX"):
            open(mark, "w").close()
        # (mpremote prints the board's traceback on its stdout; MUTE: the
        # first swap's output lost on the way, the link gone)
        mute = os.path.join(os.path.dirname(dev), "swap-muted")
        kw = {"stderr": subprocess.STDOUT}
        if swap and env.get("FAKE_SWAP_MUTE") and not os.path.exists(mute):
            open(mute, "w").close()
            kw = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        r = subprocess.run([sys.executable, "-c", shim + c[1]], cwd=dev, env=env, **kw)
        if r.returncode:
            if swap and env.get("FAKE_SWAP_KILL"):
                import signal                   # a Ctrl-C at the swap
                os.kill(os.getppid(), signal.SIGTERM)
            sys.exit(1)
    elif c[0] == "cp":
        with open(c[1], "rb") as f:
            data = f.read()
        if os.environ.get("FAKE_TRUNC") == c[1]:
            data = data[:len(data) // 2]
        with open(os.path.join(dev, c[2].lstrip(":")), "wb") as f:
            f.write(data)
    elif c[0] == "ls":
        print(sorted(os.listdir(dev)))
"""
dp_td = tempfile.mkdtemp(prefix="deploy-")


def deploy_run(env_extra):
    """deploy.sh in a fresh copy of the repo files against a fake board
    that holds an older install: (rc, stdout, stderr, board dir, calls)."""
    work = tempfile.mkdtemp(dir=dp_td)
    for n in ("deploy.sh", "gps_logger.py", "gps_clock.py", "gps_receiver.py", "gps_route.py",
              "gps_battery.py", "gps_wifi.py", "main.py", "web.html", "gps_boot.py", "gps_tft.py", "gps_tft_font.py"):
        shutil.copy(os.path.join(ROOT, n), work)
    os.makedirs(os.path.join(work, "tools"))
    if web_min:
        shutil.copy(os.path.join(ROOT, "tools", "web_min.py"),
                    os.path.join(work, "tools"))
    shutil.copy(os.path.join(ROOT, "tools", "firmware.py"), os.path.join(work, "tools"))
    os.makedirs(os.path.join(work, ".venv", "bin"))
    for n, src in (("python", FAKE_PY), ("mpremote", FAKE_MPREMOTE),
                   ("shim.py", FAKE_SHIM)):
        path = os.path.join(work, ".venv", "bin", n)
        with open(path, "w") as f:
            f.write(src)
        os.chmod(path, 0o755)
    dev = os.path.join(work, "dev")
    os.makedirs(dev)
    for n, b in (("gps_logger.mpy", b"OLD MODULE"), ("main.py", b"old main"),
                 ("web.html", b"old page"), ("gps_logger.py", b"stray"),
                 ("web.html.dpl", b"left from a failed deploy")):
        with open(os.path.join(dev, n), "wb") as f:
            f.write(b)
    if env_extra.get("FAKE_DEV_SEEN"):         # the newest signed build seen
        with open(os.path.join(dev, "ota.seen"), "w") as f:
            f.write("1700000300\n")
    if env_extra.get("FAKE_DEV_TFT"):          # the display's code as files
        for n in ("gps_tft.mpy", "gps_tft_font.mpy"):
            with open(os.path.join(dev, n), "wb") as f:
                f.write(b"TFT MODULE")
    if env_extra.get("FAKE_OTA_PENDING"):      # an OTA install being validated:
        for n, b in (("ota.pending", b"1793557995 6b62646\n/web.html"),
                     ("web.html.new", b"page staged by the OTA")):
            with open(os.path.join(dev, n), "wb") as f:
                f.write(b)
    fz = env_extra.get("FAKE_FROZEN")           # firmware with the logger in:
    if fz:                                      # built from this gps_logger.py
        with open(os.path.join(work, "gps_logger.py"), "rb") as f:
            sha = hashlib.sha256(f.read()).hexdigest()
        with open(os.path.join(work, "gps_boot.py"), "rb") as f:
            boot_sha = hashlib.sha256(f.read()).hexdigest()
        with open(os.path.join(work, "gps_clock.py"), "rb") as f:
            clock_sha = hashlib.sha256(f.read()).hexdigest()
        with open(os.path.join(work, "gps_receiver.py"), "rb") as f:
            rx_sha = hashlib.sha256(f.read()).hexdigest()
        with open(os.path.join(work, "gps_route.py"), "rb") as f:
            route_sha = hashlib.sha256(f.read()).hexdigest()
        with open(os.path.join(work, "gps_battery.py"), "rb") as f:
            bat_sha = hashlib.sha256(f.read()).hexdigest()
        with open(os.path.join(work, "gps_wifi.py"), "rb") as f:
            wifi_sha = hashlib.sha256(f.read()).hexdigest()
        tft_sha = hashlib.sha256()
        for n in ("gps_tft.py", "gps_tft_font.py"):
            with open(os.path.join(work, n), "rb") as f:
                tft_sha.update(f.read())
        with open(os.path.join(dev, "gps_frozen.py"), "w") as f:
            f.write('COMMIT = "%s"\n' % {"quote": "ab'c", "dirty": "abc1234-dirty"}.get(
                fz, "abc1234"))                 # "old": no SHA (first builds)
            if fz != "old":
                f.write('SHA = "%s"\n' % (sha if fz not in ("stale", "stale-bat", "stale-route",
                                                       "stale-wifi") else "0" * 64))
            # (a marker with ROUTE, BAT, WIFI alone: FORCE_MPY needs WIFI;
            # without it a firmware from before gps_wifi.py, and so on)
            if fz in ("route", "stale-route", "bat", "stale-bat", "wifi", "stale-wifi"):
                f.write('ROUTE = "%s"\n' % route_sha)
            if fz in ("bat", "stale-bat", "wifi", "stale-wifi"):
                f.write('BAT = "%s"\n' % bat_sha)
            if fz in ("wifi", "stale-wifi"):
                f.write('WIFI = "%s"\n' % wifi_sha)
            if fz in ("full", "tft-stale", "boot-stale", "clock-stale", "rx-stale",
                      "route-stale", "bat-stale", "wifi-stale", "quote",
                      "dirty"):                 # a marker with the
                f.write('TFT = "%s"\n' % (tft_sha.hexdigest()  # display's and
                                          if fz != "tft-stale" else "0" * 64))
                f.write('BOOT = "%s"\n' % (boot_sha           # gps_boot.py's SHA
                                           if fz != "boot-stale" else "0" * 64))
                f.write('CLOCK = "%s"\n' % (clock_sha         # gps_clock.py's
                                            if fz != "clock-stale" else "0" * 64))
                f.write('RX = "%s"\n' % (rx_sha               # and gps_receiver.py's
                                         if fz != "rx-stale" else "0" * 64))
                f.write('ROUTE = "%s"\n' % (route_sha         # and gps_route.py's
                                            if fz != "route-stale" else "0" * 64))
                f.write('BAT = "%s"\n' % (bat_sha             # and gps_battery.py's
                                          if fz != "bat-stale" else "0" * 64))
                f.write('WIFI = "%s"\n' % (wifi_sha           # and gps_wifi.py's
                                           if fz != "wifi-stale" else "0" * 64))
    if env_extra.get("FAKE_BAD_PAGE"):           # tools/web_min.py fails on it
        with open(os.path.join(work, "web.html"), "w") as f:
            f.write('<script>\nvar a = "cut;\n</script>\n')
    port = os.path.join(work, "ttyACM0")        # (deploy.sh checks it is there)
    open(port, "w").close()
    env = dict(os.environ, PORT=port, FAKE_DEV=dev,
               FAKE_LOG=os.path.join(work, "log"),
               FAKE_LOGGER=os.path.join(work, "logger"),
               FAKE_SHIM=os.path.join(work, ".venv", "bin", "shim.py"))
    env.update(env_extra)
    cwd = None
    if env_extra.get("ALT_VENV"):               # VENV=venv, relative to where it is
        alt = os.path.join(work, "alt")         # run (not to the repo): the venv
        os.makedirs(alt)                        # is moved there, .venv is gone
        shutil.move(os.path.join(work, ".venv"), os.path.join(alt, "venv"))
        env.update(VENV="venv",
                   FAKE_SHIM=os.path.join(alt, "venv", "bin", "shim.py"))
        cwd = alt
    if env_extra.get("FAKE_STDERR_GONE"):        # (a "| tee" the Ctrl-C ended)
        rd_, wr_ = os.pipe()
        os.close(rd_)
        try:
            r = subprocess.run(["bash", os.path.join(work, "deploy.sh")], env=env,
                               stdout=subprocess.PIPE, stderr=wr_, text=True,
                               timeout=60, cwd=cwd)
        finally:
            os.close(wr_)
        r.stderr = ""
    else:
        r = subprocess.run(["bash", os.path.join(work, "deploy.sh")], env=env,
                           capture_output=True, text=True, timeout=60, cwd=cwd)
    try:
        with open(env["FAKE_LOG"]) as f:
            calls = [json.loads(line) for line in f]
    except OSError:
        calls = []
    return r.returncode, r.stdout, r.stderr, dev, calls


def dev_logger(dev):
    """What the fake board's logger went through: stop / reset / run ..."""
    try:
        with open(os.path.join(os.path.dirname(dev), "logger")) as f:
            return f.read().split("\n")[:-1]
    except OSError:
        return []


def dev_file(dev, n):
    try:
        with open(os.path.join(dev, n), "rb") as f:
            return f.read()
    except OSError:
        return None


def gunzip(b):
    import gzip
    try:
        return gzip.decompress(b)
    except Exception:
        return None


if shutil.which("bash") and shutil.which("sha256sum"):
    with open(os.path.join(ROOT, "gps_logger.py"), "rb") as f:
        new_mpy = b"MPY" + f.read()
    with open(os.path.join(ROOT, "web.html"), "rb") as f:
        new_page = _page_min(f.read())
    rc, out, err, dev, calls = deploy_run({})
    cps = [c for call in calls for c in call if c[0] == "cp"]
    check("DEPLOY: copies to .dpl, checks, renames; old .dpl and stray .py go",
          rc == 0 and dev_file(dev, "gps_logger.mpy") == new_mpy
          and dev_file(dev, "gps_logger.py") is None
          and not [n for n in os.listdir(dev) if n.endswith(".dpl")]
          and dev_file(dev, ".rtc") == b"0"
          and dev_file(dev, "gps_clock.py") is None
          and dev_file(dev, "gps_receiver.py") is None
          and len(cps) == 10 and all(c[2].endswith(".dpl") for c in cps)
          and "Board: Heltec Wireless Tracker" in out and "(xtensawin)" in out
          and "Deployed to %s/ttyACM0" % os.path.dirname(dev) in out,
          "rc=%d %r %r %r" % (rc, out[-300:], err[-300:], cps))
    dp_w = gl.WEB_GZ_WBITS
    check("DEPLOY-GZIP: only web.html.gz goes up, stripped (tools/web_min.py), "
          "made with the board's small window (WEB_GZ_WBITS: it inflates it for "
          "curl), no mtime; the old plain web.html is removed in the same swap",
          _gunzip_w(dev_file(dev, "web.html.gz") or b"", dp_w) == new_page
          and (dev_file(dev, "web.html.gz") or b"")[4:8] == b"\0\0\0\0"
          and ["cp", "web.html.gz", ":web.html.gz.dpl"] in cps
          and not [c for c in cps if c[1] == "web.html"]
          and dev_file(dev, "web.html") is None, repr(cps))
    # DEPLOY-OPT3: both ways deploy.sh compiles the logger leave the line
    # numbers out, as the frozen firmware does (108097 -> 97980 B on xtensawin);
    # -O3 would drop an assert or a __debug__ branch too: there must be none
    dp_opt = []
    for extra in ({}, {"FAKE_FROZEN": "wifi", "FORCE_MPY": "1"}):
        pl = os.path.join(tempfile.mkdtemp(dir=dp_td), "py.log")
        deploy_run(dict(extra, FAKE_PY_LOG=pl))
        with open(pl) as f:
            dp_opt.append(f.read().split("\n")[:-1])
    opt_src = {}
    for n in ("gps_logger.py", "gps_clock.py", "gps_receiver.py", "gps_route.py",
              "gps_battery.py", "gps_wifi.py", "gps_boot.py", "gps_tft.py",
              "gps_tft_font.py"):
        with open(os.path.join(ROOT, n)) as f:
            opt_src[n] = [ln for ln in f.read().splitlines()
                          if re.match(r"\s*assert\b", ln) or "__debug__" in ln]
    check("DEPLOY-OPT3: deploy.sh compiles with -O3, plain and FORCE_MPY; no "
          "assert or __debug__ in what is compiled that way",
          len(dp_opt) == 2 and all(len(c) == 8 and all("-O3" in x.split() for x in c)
                                   for c in dp_opt)
          and not any(opt_src.values()), repr((dp_opt, opt_src)))
    rc, out, err, dev, calls = deploy_run({"FAKE_FREE_BLOCKS": "3"})
    check("DEPLOY: too little free flash -> stops before copying, old kept",
          rc != 0 and dev_file(dev, "gps_logger.mpy") == b"OLD MODULE"
          and not [c for call in calls for c in call if c[0] == "cp"]
          and "Not enough free flash" in err, "rc=%d %r" % (rc, err[-300:]))
    rc, out, err, dev, calls = deploy_run({"FAKE_TRUNC": "gps_logger.mpy"})
    check("DEPLOY: a cut copy fails the check -> old files kept, .new removed",
          rc != 0 and dev_file(dev, "gps_logger.mpy") == b"OLD MODULE"
          and dev_file(dev, "main.py") == b"old main"
          and not [n for n in os.listdir(dev) if n.endswith(".dpl")]
          and "Copy check FAILED" in err
          and "Deployed" not in out, "rc=%d %r" % (rc, err[-300:]))
    rc, out, err, dev, calls = deploy_run({"FAKE_FROZEN": "match"})
    cps = [c for call in calls for c in call if c[0] == "cp"]
    check("DEPLOY: frozen firmware -> main.py and the page only, the .mpy goes",
          rc == 0 and dev_file(dev, "gps_logger.mpy") is None
          and dev_file(dev, "gps_logger.py") is None
          and dev_file(dev, "web.html") is None
          and _gunzip_w(dev_file(dev, "web.html.gz") or b"", dp_w) == new_page
          and sorted(c[1] for c in cps) == ["main.py", "web.html.gz"]
          and "frozen in (abc1234)" in out
          and "Deployed to %s/ttyACM0" % os.path.dirname(dev) in out,
          "rc=%d %r %r %r" % (rc, out[-300:], err[-300:], cps))
    # DEPLOY-OTA: an OTA install still being validated (/ota.pending): the
    # deploy's reset would abort the pending image (the bootloader rolls back
    # and ota_boot blames the build), and its files would clash with the
    # staged page (<path>.new). It stops; FORCE=1 deploys, the staged page
    # left alone
    rc, out, err, dev, calls = deploy_run({"FAKE_OTA_PENDING": "1"})
    ota_stop = (rc != 0 and "OTA" in err
                and not [c for call in calls for c in call if c[0] == "cp"]
                and dev_file(dev, "web.html.new") == b"page staged by the OTA"
                and dev_file(dev, "main.py") == b"old main")
    rc, out, err, dev, calls = deploy_run({"FAKE_OTA_PENDING": "1",
                                           "FORCE_PENDING": "1"})
    check("DEPLOY-OTA: an OTA being validated stops the deploy before "
          "copying; FORCE_PENDING=1 deploys and leaves the staged page",
          ota_stop and rc == 0
          and gunzip(dev_file(dev, "web.html.gz") or b"") == new_page
          and dev_file(dev, "web.html.new") == b"page staged by the OTA",
          "%r rc=%d %r %r" % (ota_stop, rc, out[-200:], err[-300:]))
    # DEPLOY-STALE: the frozen logger is not this gps_logger.py (or a first
    # build without SHA): stop before copying, unless FORCE=1
    stale = []
    for fz in ("stale", "old"):
        rc, out, err, dev, calls = deploy_run({"FAKE_FROZEN": fz})
        stale.append(rc != 0 and "tools/build_firmware.sh --flash" in err
                     and not [c for call in calls for c in call
                              if c[0] == "cp"]
                     and dev_file(dev, "main.py") == b"old main"
                     and dev_file(dev, "gps_logger.mpy") == b"OLD MODULE")
    rc, out, err, dev, calls = deploy_run({"FAKE_FROZEN": "stale",
                                           "FORCE": "1"})
    stale.append(rc == 0 and dev_file(dev, "main.py") != b"old main"
                 and dev_file(dev, "gps_logger.mpy") is None
                 and "FORCE=1" in err and "Deployed" in out)
    check("DEPLOY-STALE: frozen logger != gps_logger.py (or no SHA) stops; "
          "FORCE=1 deploys", stale == [True, True, True],
          "%r rc=%d %r %r" % (stale, rc, out[-200:], err[-300:]))
    # DEPLOY-BOOT: the marker's BOOT (gps_boot.py: main.py's OTA and boot-retry
    # helpers, frozen) and TFT (the display's modules) are compared too, each
    # named when stale; a marker that has them all matching deploys. (A
    # marker without them, an older firmware, is the "match" case above.)
    rc_b, out_b, err_b, dev_b, calls_b = deploy_run({"FAKE_FROZEN": "boot-stale"})
    rc_t, out_t, err_t, dev_t, calls_t = deploy_run({"FAKE_FROZEN": "tft-stale"})
    rc_f, out_f, err_f, dev_f, calls_f = deploy_run({"FAKE_FROZEN": "full"})
    check("DEPLOY-BOOT: a frozen gps_boot.py (or display module) not this one "
          "stops like a stale logger, naming it; SHA, TFT and BOOT matching "
          "deploys main.py and the page",
          rc_b != 0 and "gps_boot.py" in err_b
          and "tools/build_firmware.sh --flash" in err_b
          and not [c for call in calls_b for c in call if c[0] == "cp"]
          and dev_file(dev_b, "main.py") == b"old main"
          and rc_t != 0 and "gps_tft.py" in err_t
          and dev_file(dev_t, "main.py") == b"old main"
          and rc_f == 0 and "Deployed" in out_f
          and dev_file(dev_f, "main.py") != b"old main"
          and dev_file(dev_f, "gps_logger.mpy") is None
          and sorted(c[1] for call in calls_f for c in call if c[0] == "cp")
          == ["main.py", "web.html.gz"],
          "%r %r %r" % ((rc_b, err_b[-300:]), (rc_t, err_t[-200:]),
                        (rc_f, out_f[-200:], err_f[-300:])))
    # DEPLOY-CLOCK: gps_clock.py is frozen with the logger and compared like
    # gps_boot.py; a plain board gets gps_clock.mpy beside gps_logger.mpy, and a
    # frozen one loses a gps_clock.mpy (or .py) that would shadow its module
    rc_c, out_c, err_c, dev_c, calls_c = deploy_run({"FAKE_FROZEN": "clock-stale"})
    rc_p, out_p, err_p, dev_p, calls_p = deploy_run({})
    check("DEPLOY-CLOCK: a frozen gps_clock.py not this one stops, naming it; a "
          "plain board gets both .mpy files",
          rc_c != 0 and "gps_clock.py" in err_c
          and not [c for call in calls_c for c in call if c[0] == "cp"]
          and rc_p == 0 and dev_file(dev_p, "gps_clock.mpy") is not None
          and sorted(c[1] for call in calls_p for c in call if c[0] == "cp")
          == ["gps_battery.mpy", "gps_clock.mpy", "gps_logger.mpy", "gps_receiver.mpy",
              "gps_route.mpy", "gps_tft.mpy", "gps_tft_font.mpy", "gps_wifi.mpy", "main.py",
              "web.html.gz"],
          "%r %r" % ((rc_c, err_c[-200:]), (rc_p, err_p[-200:])))
    # DEPLOY-RX: gps_receiver.py the same way: compared (RX), installed on a
    # plain board, a stale frozen one stops naming it
    rc_r, out_r, err_r, dev_r, calls_r = deploy_run({"FAKE_FROZEN": "rx-stale"})
    # DEPLOY-ROUTE: gps_route.py (the display's route, split out of the
    # logger) the same way (ROUTE)
    rc_rt, out_rt, err_rt, dev_rt, calls_rt = deploy_run({"FAKE_FROZEN": "route-stale"})
    check("DEPLOY-ROUTE: a frozen gps_route.py not this one stops, naming it; a plain board "
          "gets gps_route.mpy",
          rc_rt != 0 and "gps_route.py" in err_rt
          and not [c for call in calls_rt for c in call if c[0] == "cp"]
          and dev_file(dev_p, "gps_route.mpy") is not None,
          "%r" % ((rc_rt, err_rt[-200:]),))
    # DEPLOY-BAT: gps_battery.py (the battery, split out of the logger) the
    # same way (BAT)
    rc_bt, out_bt, err_bt, dev_bt, calls_bt = deploy_run({"FAKE_FROZEN": "bat-stale"})
    check("DEPLOY-BAT: a frozen gps_battery.py not this one stops, naming it; a plain board "
          "gets gps_battery.mpy",
          rc_bt != 0 and "gps_battery.py" in err_bt
          and not [c for call in calls_bt for c in call if c[0] == "cp"]
          and dev_file(dev_p, "gps_battery.mpy") is not None,
          "%r" % ((rc_bt, err_bt[-200:]),))
    # DEPLOY-WIFI: gps_wifi.py (the WiFi, split out of the logger) the same
    # way (WIFI)
    rc_wf, out_wf, err_wf, dev_wf, calls_wf = deploy_run({"FAKE_FROZEN": "wifi-stale"})
    check("DEPLOY-WIFI: a frozen gps_wifi.py not this one stops, naming it; a plain board "
          "gets gps_wifi.mpy",
          rc_wf != 0 and "gps_wifi.py" in err_wf
          and not [c for call in calls_wf for c in call if c[0] == "cp"]
          and dev_file(dev_p, "gps_wifi.mpy") is not None,
          "%r" % ((rc_wf, err_wf[-200:]),))
    check("DEPLOY-TFT: a plain board gets the display's modules too (its TFT stayed dark: "
          "tft ImportError)", dev_file(dev_p, "gps_tft.mpy") is not None
          and dev_file(dev_p, "gps_tft_font.mpy") is not None, repr(sorted(os.listdir(dev_p))))
    check("DEPLOY-RX: a frozen gps_receiver.py not this one stops, naming it; a plain board "
          "gets gps_receiver.mpy",
          rc_r != 0 and "gps_receiver.py" in err_r
          and not [c for call in calls_r for c in call if c[0] == "cp"]
          and dev_file(dev_p, "gps_receiver.mpy") is not None,
          "%r" % ((rc_r, err_r[-200:]),))
    # DEPLOY-RT2 (RT2-5): the marker's words go to the shell only as words: a
    # quote in the commit is no answer (it used to be spliced into the Python
    # run on the board, a SyntaxError after the copy); a "-dirty" commit is one;
    # a relative VENV is the caller's (it was the repo's, after the cd)
    rc_q, out_q, err_q, dev_q, calls_q = deploy_run({"FAKE_FROZEN": "quote"})
    rc_d, out_d, err_d, dev_d, calls_d = deploy_run({"FAKE_FROZEN": "dirty"})
    rc_v, out_v, err_v, dev_v, calls_v = deploy_run({"FAKE_FROZEN": "full",
                                                     "ALT_VENV": "1"})
    check("DEPLOY-RT2: a quote in the frozen marker's commit -> 'Could not "
          "tell', nothing copied; a -dirty commit deploys, the shadowing "
          "gps_logger.mpy removed; VENV=venv relative to the caller's cwd works",
          rc_q != 0 and "Could not tell" in err_q
          and not [c for call in calls_q for c in call if c[0] == "cp"]
          and dev_file(dev_q, "main.py") == b"old main"
          and rc_d == 0 and "Deployed" in out_d
          and dev_file(dev_d, "gps_logger.mpy") is None
          and dev_file(dev_d, "main.py") != b"old main"
          and rc_v == 0 and "Deployed" in out_v
          and dev_file(dev_v, "main.py") != b"old main",
          "%r %r %r" % ((rc_q, err_q[-200:]), (rc_d, err_d[-200:]),
                        (rc_v, out_v[-100:], err_v[-300:])))
    # DEPLOY-UNSURE: no clear frozen/plain answer -> stop, nothing installed
    rc, out, err, dev, calls = deploy_run({"FAKE_GARBLE": "1"})
    check("DEPLOY-UNSURE: no frozen/plain answer -> exit 1, no .mpy built or "
          "copied", rc != 0 and "Could not tell" in err
          and not [c for call in calls for c in call if c[0] == "cp"]
          and dev_file(dev, "gps_logger.mpy") == b"OLD MODULE"
          and not os.path.exists(os.path.join(os.path.dirname(dev),
                                              "gps_logger.mpy")),
          "rc=%d %r %r" % (rc, out[-200:], err[-200:]))
    # DEPLOY-TMP: a deploy that worked left its build directory behind (the
    # last trap cleared, the rm with it)
    _dt_tmp = tempfile.mkdtemp(dir=dp_td)
    rc, out, err, dev, calls = deploy_run({"TMPDIR": _dt_tmp})
    check("DEPLOY-TMP: a deploy that worked leaves no build directory",
          rc == 0 and "Deployed" in out and os.listdir(_dt_tmp) == [],
          "rc=%d %r" % (rc, os.listdir(_dt_tmp)))
    # DEPLOY-FORCE-MPY: the emergency path installs the .mpy over the frozen
    _fmo = []
    for fz_ in ("stale", "stale-route", "stale-bat"):   # (before gps_route,
        rc_o, out_o, err_o, dev_o, calls_o = deploy_run({"FAKE_FROZEN": fz_,   # gps_battery,
                                                         "FORCE_MPY": "1"})    # gps_wifi)
        _fmo.append(rc_o != 0 and "gps_wifi.py" in err_o
                    and not [c for call in calls_o for c in call if c[0] == "cp"]
                    and dev_file(dev_o, "gps_logger.mpy") == b"OLD MODULE")
    check("DEPLOY-FORCE-MPY-OLD: FORCE_MPY=1 on a firmware from before gps_wifi.py "
          "(no WIFI in its marker; one from before gps_battery.py or gps_route.py too) stops "
          "before copying: after a rolled-back OTA its gps_boot would put gps_logger.mpy "
          "back without gps_wifi.mpy",
          _fmo == [True, True, True], "rc=%d %r %r" % (rc_o, _fmo, err_o[-300:]))
    rc, out, err, dev, calls = deploy_run({"FAKE_FROZEN": "stale-wifi",
                                           "FORCE_MPY": "1"})
    check("DEPLOY-FORCE-MPY: FORCE_MPY=1 installs gps_logger.mpy on frozen "
          "firmware, loudly", rc == 0 and dev_file(dev, "gps_logger.mpy")
          == new_mpy and dev_file(dev, "gps_logger.py") is None
          and "WARNING: FORCE_MPY=1" in out and "Deployed" in out
          and dev_file(dev, "gps_tft.mpy") is None and dev_file(dev, "gps_tft_font.mpy") is None,
          "rc=%d %r %r" % (rc, out[-300:], err[-200:]))
    # DEPLOY-RESTART: each mpremote session stops the logger (raw REPL);
    # the early exits left it stopped until the WDT reset the board (a boot
    # failure), and during an OTA validation that reset aborted the pending
    # image, the build blamed: what the /ota.pending stop is for. Every exit
    # restarts it: a reset, or with an OTA pending the logger run again
    # without one; the pending check is the first session
    run_cmd = "run import gps_logger; gps_logger.run()"
    rs = []
    for case, pend in ((({"FAKE_OTA_PENDING": "1"}), True),
                       ({"FAKE_OTA_PENDING": "1", "FORCE_PENDING": "1",
                         "FAKE_FREE_BLOCKS": "3"}, True),
                       ({"FAKE_FREE_BLOCKS": "3"}, False),
                       ({"FAKE_TRUNC": "gps_logger.mpy"}, False),
                       ({"FAKE_FROZEN": "stale"}, False),
                       ({"FAKE_GARBLE": "1"}, False),
                       ({"FAKE_MACHINE": "Raspberry Pi Pico with RP2040"},
                        False),
                       ({}, False)):
        rc, out, err, dev, calls = deploy_run(case)
        lg = dev_logger(dev)
        ok = (lg[-1:] == ([run_cmd] if pend else ["reset"])
              and "reset pending" not in lg and (rc == 0) == (case == {}))
        if pend and not case.get("FORCE_PENDING"):
            ok = ok and len(calls) == 2 and "ota.pending" in calls[0][0][1]
        rs.append(ok or (case, rc, lg, [[x[0] for x in c] for c in calls]))
    check("DEPLOY-RESTART: every exit restarts the logger: a reset, or with "
          "an OTA pending a run without one; the pending check comes first",
          rs == [True] * len(rs), repr(rs))
    # DEPLOY-BOARD: the logger runs on the Heltec alone: a C6 or a plain ESP32
    # is refused before anything is copied
    db = []
    for mach in ("Generic ESP32C6 module with ESP32C6", "Generic ESP32 module with ESP32",
                 "Raspberry Pi Pico with RP2040"):
        rc, out, err, dev, calls = deploy_run({"FAKE_MACHINE": mach})
        db.append((rc != 0, "Unsupported board" in err,
                   not [c for c in calls if "cp" in [x[0] for x in c]]))
    rc, out, err, dev, calls = deploy_run({})
    check("DEPLOY-BOARD: anything but the Heltec is refused, nothing copied",
          db == [(True, True, True)] * 3 and rc == 0, repr(db))
    # DEPLOY-FORCE-PENDING: FORCE_PENDING=1 during an OTA validation got
    # through the copy and then the last step's own reset aborted the
    # pending image (rolled back, the build blamed): no reset then, the
    # logger run again
    rc, out, err, dev, calls = deploy_run({"FAKE_OTA_PENDING": "1",
                                           "FORCE_PENDING": "1"})
    lg = dev_logger(dev)
    check("DEPLOY-FORCE-PENDING: FORCE_PENDING=1 with an OTA pending deploys "
          "without a reset and runs the logger again",
          rc == 0 and "Deployed" in out and "reset pending" not in lg
          and lg[-1:] == [run_cmd]
          and gunzip(dev_file(dev, "web.html.gz") or b"") == new_page,
          "rc=%d %r %r" % (rc, lg, err[-300:]))
    # DEPLOY-FORCE-SPLIT: one FORCE=1 meant for a stale frozen logger also
    # walked past the pending-OTA guard; that one is FORCE_PENDING=1 now
    rc, out, err, dev, calls = deploy_run({"FAKE_OTA_PENDING": "1",
                                           "FAKE_FROZEN": "stale",
                                           "FORCE": "1"})
    split = (rc != 0 and "FORCE_PENDING=1" in err
             and not [c for call in calls for c in call if c[0] == "cp"]
             and dev_file(dev, "main.py") == b"old main")
    rc, out, err, dev, calls = deploy_run({"FAKE_OTA_PENDING": "1",
                                           "FAKE_FROZEN": "stale",
                                           "FORCE_PENDING": "1"})
    split2 = (rc != 0 and "tools/build_firmware.sh --flash" in err
              and dev_file(dev, "main.py") == b"old main")
    check("DEPLOY-FORCE-SPLIT: FORCE=1 does not get past a pending OTA, "
          "FORCE_PENDING=1 does not get past a stale frozen logger",
          split and split2, "%r %r rc=%d %r" % (split, split2, rc, err[-300:]))
    # DEPLOY-PORT: the default port was /dev/ttyUSB0 (the Heltec is USB
    # Serial/JTAG: /dev/ttyACM0), and a port that is not there got
    # mpremote's error and the exit's restart; now "No such port" before
    # anything. DEPLOY-LOCAL-FIRST: the .mpy files and web.html.gz were made
    # after the logger was stopped, and a local failure then reset a healthy
    # board: now they are made before the first session
    with open(os.path.join(ROOT, "deploy.sh")) as f:
        dp_src = f.read()
    pl = os.path.join(tempfile.mkdtemp(dir=dp_td), "py.log")
    rc, out, err, dev, calls = deploy_run({"PORT": "/dev/nonexistent-ttyACM9",
                                           "FAKE_PY_LOG": pl})
    dp_port = (rc, "No such port: /dev/nonexistent-ttyACM9" in err, calls,
               dev_logger(dev), os.path.exists(pl))
    rc, out, err, dev, calls = deploy_run({"FAKE_BAD_PAGE": "1"})
    dp_local = (rc, "cut short" in err, calls, dev_logger(dev),
                dev_file(dev, "main.py"))
    pl = os.path.join(tempfile.mkdtemp(dir=dp_td), "py.log")
    rc, out, err, dev, calls = deploy_run({"FAKE_PY_LOG": pl})
    with open(pl) as f:
        dp_first = f.read().count("-O3")
    check("DEPLOY-PORT: the default port is /dev/ttyACM0; a port that is not "
          "there stops with 'No such port' before anything (no build, no "
          "session, the logger left running)",
          "PORT=${PORT:-/dev/ttyACM0}" in dp_src and "ttyUSB0" not in dp_src
          and dp_port[0] == 1 and dp_port[1:] == (True, [], [], False),
          repr(dp_port + (err[-200:],)))
    check("DEPLOY-LOCAL-FIRST: the .mpy files and web.html.gz are made before "
          "the first session: a page tools/web_min.py refuses stops the deploy "
          "with the board untouched (no session, no reset)",
          dp_local[0] != 0 and dp_local[1:] == (True, [], [], b"old main")
          and rc == 0 and dp_first == 8,
          repr(dp_local + (rc, dp_first)))
else:
    skip_check("DEPLOY", "no bash/sha256sum")

# BUILD: tools/build_firmware.sh with a fake ESP-IDF, MicroPython tree,
# esptool and mpremote: the marker module records the SHA-256 of the frozen
# gps_logger.py and a -dirty commit; --flash touches nothing on the board
# before (or instead of) a successful write (it removed gps_logger.mpy
# first: a failed check left a stock board without a logger)
FAKE_ESPTOOL = r"""#!/usr/bin/env python3
import os, sys, json
a = sys.argv[1:]
with open(os.environ["FAKE_LOG"], "a") as f:
    f.write(json.dumps(["esptool"] + a) + "\n")
if "read_flash" in a:
    i = a.index("read_flash")
    with open(a[i + 3], "wb") as f:
        f.write(os.environ.get("FAKE_PT", "PT").encode()
                if a[i + 1] == "0x8000" else b"APP")
if "write_flash" in a and os.environ.get("FAKE_WRITE_FAIL"):
    sys.exit(2)
if "flash_id" in a:
    print("Detected flash size: " + os.environ.get("FAKE_FLASH", "8MB"))
    sys.stdout.flush()
    if os.environ.get("FAKE_FLASH_NOISE"):   # more output after it: a
        for i in range(20000):              # reader that stops early (grep
            print("noise %d %s" % (i, "x" * 40))   # -q) gives an EPIPE
"""
FAKE_SCP = r"""#!/usr/bin/env python3
import os, sys, json, shutil
a, r = [], sys.argv[1:]
while r:                                 # (-o X pairs and -q dropped)
    x = r.pop(0)
    if x == "-o":
        r.pop(0)
    elif x != "-q":
        a.append(x)
with open(os.environ["FAKE_LOG"], "a") as f:
    f.write(json.dumps(["scp"] + a) + "\n")
dst = a[-1].split(":", 1)[1] if ":" in a[-1] else a[-1]
for src in a[:-1]:
    shutil.copy(src, dst)
"""
FAKE_SSH = r"""#!/usr/bin/env python3
import os, sys, json, subprocess
a = sys.argv[1:]
with open(os.environ["FAKE_LOG"], "a") as f:
    f.write(json.dumps(["ssh"] + a) + "\n")
while a and a[0].startswith("-"):        # (-o X, -n: the host comes after)
    a = a[2:] if a[0] == "-o" else a[1:]
sys.exit(subprocess.run(["bash", "-c", " ".join(a[1:])]).returncode)
"""
FAKE_BUILD_MPREMOTE = r"""#!/usr/bin/env python3
import os, sys, json
with open(os.environ["FAKE_LOG"], "a") as f:
    f.write(json.dumps(["mpremote"] + sys.argv[1:]) + "\n")
print("board ready")
"""
FAKE_PORT_MK = ("all:\n\tmkdir -p build-$(BOARD)/partition_table\n"
                "\tprintf BIN > build-$(BOARD)/micropython.bin\n"
                "\tprintf PT > build-$(BOARD)/partition_table/"
                "partition-table.bin\n")


def build_run(args, env_extra, dirty=False):
    """tools/build_firmware.sh in a fresh git repo with fakes:
    (rc, stdout, stderr, work dir, calls)."""
    work = tempfile.mkdtemp(dir=dp_td)
    os.makedirs(os.path.join(work, "tools"))
    shutil.copy(os.path.join(ROOT, "tools", "build_firmware.sh"),
                os.path.join(work, "tools"))
    shutil.copy(os.path.join(ROOT, "tools", "firmware.py"), os.path.join(work, "tools"))
    if web_min:
        shutil.copy(os.path.join(ROOT, "tools", "web_min.py"),
                    os.path.join(work, "tools"))
    shutil.copy(os.path.join(ROOT, "gps_logger.py"), work)
    shutil.copy(os.path.join(ROOT, "gps_clock.py"), work)
    shutil.copy(os.path.join(ROOT, "gps_receiver.py"), work)
    shutil.copy(os.path.join(ROOT, "gps_route.py"), work)
    shutil.copy(os.path.join(ROOT, "gps_battery.py"), work)
    shutil.copy(os.path.join(ROOT, "gps_wifi.py"), work)
    shutil.copy(os.path.join(ROOT, "gps_boot.py"), work)
    shutil.copy(os.path.join(ROOT, "gps_tft.py"), work)
    shutil.copy(os.path.join(ROOT, "gps_tft_font.py"), work)
    shutil.copy(os.path.join(ROOT, "web.html"), work)
    fake = os.path.join(work, "fake")
    for d in ("bin", "idf", "mpy/mpy-cross", "mpy/ports/esp32"):
        os.makedirs(os.path.join(fake, d))
    os.makedirs(os.path.join(work, ".venv", "bin"))
    for path, src in (("fake/bin/esptool.py", FAKE_ESPTOOL),
                      ("fake/bin/scp", FAKE_SCP),
                      ("fake/bin/ssh", FAKE_SSH),
                      (".venv/bin/mpremote", FAKE_BUILD_MPREMOTE),
                      ("fake/idf/export.sh", ""),
                      ("fake/mpy/mpy-cross/Makefile", "all:\n\t@true\n"),
                      ("fake/mpy/ports/esp32/Makefile", FAKE_PORT_MK)):
        with open(os.path.join(work, path), "w") as f:
            f.write(src)
        os.chmod(os.path.join(work, path), 0o755)
    git = ["git", "-C", work, "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(git + ["init", "-q"], check=True)
    subprocess.run(git + ["add", "gps_logger.py", "gps_clock.py", "gps_receiver.py",
                          "gps_route.py", "gps_battery.py", "gps_wifi.py", "gps_boot.py",
                          "gps_tft.py", "gps_tft_font.py", "web.html"], check=True)
    cenv = dict(os.environ)
    # a fixed commit time (BUILD), else now; in UTC either way: the commit
    # (its hash) is then the same where the clock's zone is not UTC too (a
    # republish of the same build was a resume on CI, refused elsewhere)
    ct_ = env_extra.get("FAKE_CT") or str(int(time.time()))
    cenv.update(GIT_COMMITTER_DATE="@%s +0000" % ct_,
                GIT_AUTHOR_DATE="@%s +0000" % ct_)
    subprocess.run(git + ["commit", "-q", "-m", env_extra.get("FAKE_MSG", "x")],
                   check=True, env=cenv)
    if dirty:
        with open(os.path.join(work, "gps_logger.py"), "a") as f:
            f.write("# changed\n")
    env = dict(os.environ, IDF_DIR=os.path.join(fake, "idf"),
               MPY_DIR=os.path.join(fake, "mpy"), PORT="/dev/fakeACM0",
               FAKE_LOG=os.path.join(work, "log"),
               BOARD_DIR=os.path.join(ROOT, "boards", "GPS_LOGGER_S3"),
               PATH=os.path.join(fake, "bin") + os.pathsep
               + os.environ.get("PATH", ""))
    env.update(env_extra)
    r = subprocess.run(["bash", os.path.join(work, "tools",
                                             "build_firmware.sh")] + args,
                       env=env, capture_output=True, text=True, timeout=120)
    try:
        with open(env["FAKE_LOG"]) as f:
            calls = [json.loads(line) for line in f]
    except OSError:
        calls = []
    return r.returncode, r.stdout, r.stderr, work, calls


def frozen_marker(work):
    m = {}
    try:
        with open(os.path.join(work, "firmware", "gps_frozen.py")) as f:
            exec(f.read(), m)
    except (OSError, SyntaxError):
        pass
    return m


if all(shutil.which(t) for t in ("bash", "sha256sum", "git", "make")):
    marks = []
    for dirty in (False, True):
        rc, out, err, work, calls = build_run([], {}, dirty=dirty)
        with open(os.path.join(work, "gps_logger.py"), "rb") as f:
            sha = hashlib.sha256(f.read()).hexdigest()
        head = subprocess.run(["git", "-C", work, "rev-parse", "--short",
                               "HEAD"], capture_output=True,
                              text=True).stdout.strip()
        m = frozen_marker(work)
        ct = int(subprocess.run(["git", "-C", work, "log", "-1",
                                 "--format=%ct"], capture_output=True,
                                text=True).stdout.strip())
        marks.append(rc == 0 and m.get("SHA") == sha and m.get("COMMIT")
                     == head + ("-dirty" if dirty else "")
                     and (m.get("BUILD") == ct if not dirty else
                          m.get("BUILD", 0) >= ct) and not calls)
    check("BUILD-MARKER: gps_frozen has the SHA-256 of the frozen "
          "gps_logger.py, COMMIT -dirty with changes", marks == [True, True],
          "%r rc=%d %r %r" % (marks, rc, out[-200:], err[-300:]))
    rc, out, err, work, calls = build_run(["--flash"], {"FAKE_PT": "OTHER"})
    check("BUILD-FLASH: a partition table mismatch stops before anything "
          "on the board is touched",
          rc != 0 and "partition table differs" in err
          and not [c for c in calls if c[0] == "mpremote"]
          and not [c for c in calls if "write_flash" in c],
          "rc=%d %r %r" % (rc, calls, err[-200:]))
    rc, out, err, work, calls = build_run(["--flash"],
                                          {"FAKE_WRITE_FAIL": "1"})
    check("BUILD-FLASH: a failed write leaves the board's files alone",
          rc != 0 and not [c for c in calls if c[0] == "mpremote"]
          and [c for c in calls if "write_flash" in c],
          "rc=%d %r" % (rc, calls))
    # BUILD-FLASH-FAIL: the write goes to ota_0 even when ota_0 runs: a
    # failed write can leave the board without a bootable app, not "as it
    # was" (the old claim). It says so and prints the way back
    with open(os.path.join(ROOT, "tools", "build_firmware.sh")) as f:
        bsrc = f.read()
    check("BUILD-FLASH-FAIL: a failed write prints the recovery (the backup, "
          "--flash again); the header no longer says the board is as it was",
          rc != 0 and "write_flash 0x10000" in err and "app-backup-" in err
          and "--flash again" in err
          and "failed check or write leaves the board as it was" not in bsrc,
          "rc=%d %r" % (rc, err[-400:]))
    # BUILD-SLIM: the board leaves out what the logger never uses (BLE,
    # ESP-NOW, LAN, mDNS queries, SD card, I2S: ~400 KB of the 2.02 MB app,
    # and the BLE controller's RAM) but keeps the mDNS responder (the page
    # as HOSTNAME.local: without it only the IP answered) and freezes only the port's own modules
    # with the logger (asyncio, umqtt, webrepl, mip, requests... ~25 KB
    # unused); the smaller app fits 1792 KB slots (2 x 2496 KB before: the
    # file system gets ~1.4 MB more on 16 MB, more of 8 MB)
    rc, out, err, work, calls = build_run([], {})
    with open(os.path.join(work, "firmware", "manifest.py")) as f:
        man = f.read()
    man_re = r'module\("(\w+)\.py", base_path="[^"]*"(, opt=3)?\)'
    rc_s3, _o, _e, work_s3, _c = build_run(
        [], {"BOARD_DIR": os.path.join(ROOT, "boards", "GPS_LOGGER_S3")})
    with open(os.path.join(work_s3, "firmware", "manifest.py")) as f:
        man_s3 = re.findall(man_re, f.read())
    opt3 = [(n, ", opt=3") for n in ("gps_logger", "gps_clock", "gps_receiver",
                                     "gps_route", "gps_battery", "gps_wifi", "gps_boot",
                                     "gps_tft", "gps_tft_font")]
    check("BUILD-OPT3: the frozen modules with code leave the line numbers out "
          "(opt=3: ~10 KB of the logger), the display's too",
          rc == 0 and rc_s3 == 0 and all(x in man_s3 for x in opt3)
          and ("gps_frozen", "") in man_s3, repr(man_s3))
    bd = os.path.join(ROOT, "boards", "GPS_LOGGER_S3")
    with open(os.path.join(bd, "mpconfigboard.h")) as f:
        bh = f.read()
    with open(os.path.join(bd, "mpconfigboard.cmake")) as f:
        bc = f.read()
    with open(os.path.join(bd, "sdkconfig.board")) as f:
        bs = f.read()
    with open(os.path.join(bd, "partitions-ota.csv")) as f:
        pt = [ln.split(",") for ln in f.read().splitlines()
              if ln.strip() and not ln.startswith("#")]
    pt = {r[0].strip(): (int(r[3], 16), int(r[4], 16)) for r in pt}
    with open(os.path.join(ROOT, "tools", "build_firmware.sh")) as f:
        app = re.search(r"^APP_SIZE=(0x[0-9a-f]+)", f.read(), re.M)
    app = int(app.group(1), 16) if app else None
    off = ["MICROPY_PY_BLUETOOTH", "MICROPY_PY_ESPNOW",
           "MICROPY_PY_NETWORK_LAN", "MICROPY_PY_MACHINE_SDCARD",
           "MICROPY_PY_MACHINE_I2S", "MICROPY_HW_ENABLE_MDNS_QUERIES"]
    check("BUILD-SLIM: no BLE/ESP-NOW/LAN/mDNS queries/SD/I2S, the mDNS "
          "responder on, only the port's and the logger's modules frozen, "
          "1792 KB slots the script knows",
          rc == 0 and "boards/manifest.py" not in man
          and 'freeze("$(PORT_DIR)/modules")' in man
          and all(re.search(r"#define %s\s+\(0\)" % m, bh) for m in off)
          and re.search(r"#define MICROPY_HW_ENABLE_MDNS_RESPONDER\s+\(1\)", bh)
          and "sdkconfig.ble" not in bc and "CONFIG_BT_ENABLED=n" in bs
          and "partitions-ota.csv" in bc
          and pt.get("ota_0") == (0x10000, 0x1c0000)
          and pt.get("ota_1") == (0x1d0000, 0x1c0000) and app == 0x1c0000,
          repr((rc, man[-200:], pt, app)))
    rc, out, err, work, calls = build_run(["--flash"], {})
    flash_build = frozen_marker(work).get("BUILD", 0)
    steps = [c[c.index("read_flash") + 1] if "read_flash" in c else
             "write" if "write_flash" in c else c[0] for c in calls]
    erase = [c for c in calls if "erase_region" in c]
    check("BUILD-FLASH: check, backup, write, otadata erased (the written "
          "slot boots); no REPL step; deploy.sh named",
          rc == 0
          and steps == ["0x8000", "0x10000", "0x1d0000", "write", "esptool"]
          and erase and erase[0][-2:] == ["0xd000", "0x2000"]
          and [c for c in calls if "read_flash" in c][1][-2] == "0x1c0000"
          and "./deploy.sh" in out
          and "write_flash 0x10000" in out and ", then ./deploy.sh" in out
          and "app1-backup-" in out.rstrip().splitlines()[-1]
          and flash_build >= time.time() - 300,
          "rc=%d %r %r %r" % (rc, steps, out[-300:], err[-200:]))
    # --migrate: only a board of its flash size; backup, erase, write the whole build
    rc, out, err, work, calls = build_run(["--migrate"], {"FAKE_FLASH": "4MB"})
    m4 = (rc, [c for c in calls if "erase_flash" in c or "write_flash" in c])
    rc, out, err, work, calls = build_run(["--migrate"], {})
    mig = [("read 0" if "read_flash" in c and c[c.index("read_flash") + 1]
            == "0" else "erase" if "erase_flash" in c else "write" if
            "write_flash" in c else "id" if "flash_id" in c else c[1])
           for c in calls]
    check("BUILD-MIGRATE: refused on another flash size; else flash id, backup of the "
          "first 4 MB, erase, write of the whole build (@flash_args)",
          m4[0] != 0 and m4[1] == [] and rc == 0
          and mig == ["id", "read 0", "erase", "write"]
          and calls[-1][-1] == "@flash_args" and "put /.env" in out,
          repr((m4, mig, err[-200:])))
    # BUILD-MIGRATE-SECRET: the backup holds the old file system, /.env
    # (WiFi, API and OTA keys) too: it was mode 664
    bk = [n for n in os.listdir(os.path.join(work, "firmware"))
          if n.startswith("full-backup-")]
    modes = [stat.S_IMODE(os.stat(os.path.join(work, "firmware", n)).st_mode)
             for n in bk]
    check("BUILD-MIGRATE-SECRET: the full backup is mode 600 and said to "
          "hold secrets", rc == 0 and modes == [0o600] and "secret" in out,
          repr((modes, out[-300:])))
    # BUILD-MIGRATE-EPIPE: `esptool.py flash_id | grep -q` under pipefail:
    # grep stops at the match, esptool's next write gets EPIPE, the pipe
    # fails and a board of the right size was refused
    rc, out, err, work, calls = build_run(["--migrate"],
                                          {"FAKE_FLASH_NOISE": "1"})
    check("BUILD-MIGRATE-EPIPE: more esptool output after the flash size "
          "line does not refuse the board",
          rc == 0 and [c for c in calls if "erase_flash" in c],
          "rc=%d %r" % (rc, err[-300:]))
    # --publish: refused dirty or without a key; else a signed manifest the
    # board accepts, copied after the files
    key_dir = tempfile.mkdtemp(dir=dp_td)
    key_file = os.path.join(key_dir, "ota.key")
    bad_key = os.path.join(key_dir, "bad.key")
    with open(bad_key, "w") as f:
        f.write('"quoted key with spaces"\n')
    with open(key_file, "w") as f:
        f.write("0123456789abcdef0123456789abcdef\n")
    os.chmod(key_file, 0o600)
    os.chmod(bad_key, 0o600)
    dest = tempfile.mkdtemp(dir=dp_td)
    penv = {"OTA_KEY_FILE": key_file, "OTA_DEST": "fakehost:" + dest}
    rc_dirty = build_run(["--publish"], penv, dirty=True)[0]
    rc_nokey = build_run(["--publish"], {"OTA_KEY_FILE": key_file + "x",
                                         "OTA_DEST": "fakehost:" + dest})[0]
    rc_badkey = build_run(["--publish"], {"OTA_KEY_FILE": bad_key,
                                          "OTA_DEST": "fakehost:" + dest})[0]
    rc, out, err, work, calls = build_run(["--publish"], penv)
    try:
        with open(os.path.join(dest, "manifest.json")) as f:
            man = json.load(f)
    except (OSError, ValueError):
        man = {}
    scp = [c for c in calls if c[0] == "scp"]
    ssh = [c for c in calls if c[0] == "ssh"]
    good = (man.get("hmac") == gl._hmac_hex(
        b"0123456789abcdef0123456789abcdef", gl._ota_signed(man))
        if man else False)
    named = [man.get("url")] + [f["url"] for f in man.get("files", [])]
    check("BUILD-PUBLISH: dirty, no key or a quoted/short key refused; else "
          "a manifest the board's HMAC check accepts, files named by commit "
          "(a board reading the old manifest still finds its files), the "
          "manifest copied last",
          rc_dirty != 0 and rc_nokey != 0 and rc_badkey != 0 and rc == 0
          and good and gl._ota_manifest_ok(man)
          and named[:1] == ["micropython-%s.bin" % man.get("commit")]
          and all(os.path.exists(os.path.join(dest, n)) for n in named),
          repr((rc_dirty, rc_nokey, rc_badkey, rc, man, scp, err[-200:])))
    # BUILD-PUBLISH-RT2 (RT2-6): the key file's mode (everyone: refused, the
    # group: warned, the key never printed) and OTA_DEST's directory (a plain
    # path only), both before any upload; the second also before the build
    key_secret = "0123456789abcdef0123456789abcdef"
    k644, k640 = (os.path.join(key_dir, n) for n in ("k644.key", "k640.key"))
    for kf, mode in ((k644, 0o644), (k640, 0o640)):
        with open(kf, "w") as f:
            f.write(key_secret + "\n")
        os.chmod(kf, mode)
    dest_k = tempfile.mkdtemp(dir=dp_td)
    rc_k4, out_k4, err_k4, _w, calls_k4 = build_run(
        ["--publish"], {"OTA_KEY_FILE": k644, "OTA_DEST": "fakehost:" + dest_k})
    rc_k0, out_k0, err_k0, _w, calls_k0 = build_run(
        ["--publish"], {"OTA_KEY_FILE": k640, "OTA_DEST": "fakehost:" + dest_k})
    bad_dests = {}
    for d_ in ("~/ota", "/srv/my ota", "/srv/$x", "/srv/a;b", "/srv/a'b", "-x/ota"):
        bad_dests[d_] = build_run(["--publish"], {"OTA_KEY_FILE": key_file,
                                                  "OTA_DEST": "fakehost:" + d_})
    bad_dests["-oProxyCommand=x:/d"] = build_run(
        ["--publish"], {"OTA_KEY_FILE": key_file,
                        "OTA_DEST": "-oProxyCommand=x:/d"})
    # another board directory: its manifest's "board" is not the firmware's
    # OTA_BOARD, every board would refuse it ("bad manifest" for good)
    _ob = os.path.join(tempfile.mkdtemp(dir=dp_td), "OTHER_BOARD")
    shutil.copytree(os.path.join(ROOT, "boards", "GPS_LOGGER_S3"), _ob)
    _ob_r = build_run(["--publish"], {"OTA_KEY_FILE": key_file,
                                      "OTA_DEST": "fakehost:" + dest_k, "BOARD_DIR": _ob})
    check("BUILD-PUBLISH-BOARDDIR: a board directory whose name is not the firmware's OTA_BOARD "
          "is refused before the build and any scp or ssh",
          _ob_r[0] != 0 and "OTA_BOARD" in _ob_r[2] and "Built" not in _ob_r[1]
          and not [c for c in _ob_r[4] if c[0] in ("scp", "ssh")], repr((_ob_r[0], _ob_r[2][-200:])))
    check("BUILD-PUBLISH-RT2: a key file readable by everyone (644) is refused "
          "before any upload, one readable by its group (640) is published "
          "with a warning, the key itself never printed; an OTA_DEST "
          "directory with ~, a space or a shell special (or a host starting "
          "with a dash) is refused before the build and any scp or ssh",
          rc_k4 != 0 and "readable by everyone" in err_k4
          and not [c for c in calls_k4 if c[0] in ("scp", "ssh")]
          and rc_k0 == 0 and "WARNING" in err_k0 and "group" in err_k0
          and os.path.exists(os.path.join(dest_k, "manifest.json"))
          and key_secret not in out_k4 + err_k4 + out_k0 + err_k0
          and all(r_[0] != 0 and "OTA_DEST" in r_[2] and "Built" not in r_[1]
                  and not [c for c in r_[4] if c[0] in ("scp", "ssh")]
                  for r_ in bad_dests.values()),
          repr((rc_k4, err_k4[-200:], rc_k0, err_k0[-200:],
                {k_: (r_[0], r_[2][-120:]) for k_, r_ in bad_dests.items()})))
    # BUILD-PUBLISH-KEY: the key file's mode is the file's, not a symlink's
    # (777: a 600 key behind a link was refused), and the key checked is
    # what firmware.py signs with (the file stripped): the newlines dropped
    # first, a two-line key passed and signed with "\n" in it, bad hmac on
    # every board
    k_real = os.path.join(key_dir, "real.key")
    with open(k_real, "w") as f:
        f.write(key_secret + "\n")
    os.chmod(k_real, 0o600)
    k_link = os.path.join(key_dir, "link.key")
    os.symlink(k_real, k_link)
    k_two = os.path.join(key_dir, "two.key")
    with open(k_two, "w") as f:
        f.write(key_secret[:16] + "\n" + key_secret[16:] + "\n")
    os.chmod(k_two, 0o600)
    dest_l = tempfile.mkdtemp(dir=dp_td)
    rc_ln, _o, err_ln, _w, _c = build_run(
        ["--publish"], {"OTA_KEY_FILE": k_link, "OTA_DEST": "fakehost:" + dest_l})
    rc_two, out_two, err_two, _w, calls_two = build_run(
        ["--publish"], {"OTA_KEY_FILE": k_two, "OTA_DEST": "fakehost:" + dest_l})
    fwp = os.path.join(ROOT, "tools", "firmware.py")
    fk = [subprocess.run([sys.executable, fwp, "key", k_], capture_output=True,
                         text=True) for k_ in (k_real, k_two)]
    check("BUILD-PUBLISH-KEY: a 600 key behind a symlink is published; a "
          "two-line key is refused before the build (firmware.py key: the "
          "stripped content, one line), the key never printed",
          rc_ln == 0 and os.path.exists(os.path.join(dest_l, "manifest.json"))
          and rc_two != 0 and "one line" in err_two and "Built" not in out_two
          and not [c for c in calls_two if c[0] in ("scp", "ssh")]
          and [r_.returncode for r_ in fk] == [0, 1]
          and key_secret[:16] not in err_two + out_two + fk[1].stderr,
          repr((rc_ln, err_ln[-200:], rc_two, err_two[-200:],
                [(r_.returncode, r_.stderr[-80:]) for r_ in fk])))
    # BUILD-PUBLISH-EARLY: no OTA_DEST, one without "host:" or no key file
    # stops --publish before the build (it failed only after ESP-IDF's)
    early = [build_run(["--publish"], e_) for e_ in (
        {"OTA_KEY_FILE": key_file},
        {"OTA_KEY_FILE": key_file, "OTA_DEST": "fakehost"},
        {"OTA_KEY_FILE": os.path.join(dp_td, "no-such.key"),
         "OTA_DEST": "fakehost:" + dest_k})]
    check("BUILD-PUBLISH-EARLY: --publish without OTA_DEST, with one that is "
          "no host:/path or without its key file stops before the build",
          all(r_[0] != 0 and "Built" not in r_[1]
              and not [c for c in r_[4] if c[0] in ("scp", "ssh")]
              for r_ in early)
          and "OTA_DEST" in early[0][2] and "host:/path" in early[1][2]
          and "No OTA key" in early[2][2]
          and not os.path.exists(os.path.join(early[0][3], "firmware",
                                              "manifest.py")),
          repr([(r_[0], r_[2][-120:]) for r_ in early]))
    # BUILD-PUBLISH-BOARD: the board names itself in the manifest (signed); a
    # folder holding another board's manifest (an older board's had no name) is
    # refused
    s3 = os.path.join(ROOT, "boards", "GPS_LOGGER_S3")
    dest3 = tempfile.mkdtemp(dir=dp_td)
    penv3 = {"OTA_KEY_FILE": key_file, "OTA_DEST": "fakehost:" + dest3,
             "BOARD_DIR": s3}
    rc3, _o, err3, _w, _c = build_run(["--publish"], penv3)
    try:
        with open(os.path.join(dest3, "manifest.json")) as f:
            man3 = json.load(f)
    except (OSError, ValueError):
        man3 = {}
    hmac3 = gl._hmac_hex(b"0123456789abcdef0123456789abcdef", gl._ota_signed(man3)) if man3 else None
    dest_c6 = tempfile.mkdtemp(dir=dp_td)
    with open(os.path.join(dest_c6, "manifest.json"), "w") as f:
        json.dump({"build": 1, "commit": "abc1234", "url": "x.bin"}, f)
    rc_onc6, _o, err_c6, _w, _c = build_run(["--publish"], dict(penv3, OTA_DEST="fakehost:" + dest_c6, FORCE="1"))
    dest_o = tempfile.mkdtemp(dir=dp_td)
    with open(os.path.join(dest_o, "manifest.json"), "w") as f:
        json.dump({"build": 1, "board": "GPS_LOGGER_X"}, f)
    rc_ono, _o, err_o, _w, _c = build_run(["--publish"], dict(penv3, OTA_DEST="fakehost:" + dest_o))
    check("BUILD-PUBLISH-BOARD: the manifest names its board, signed; a board's "
          "folder takes no other board's firmware, FORCE=1 or not",
          rc3 == 0 and man3.get("board") == "GPS_LOGGER_S3"
          and man3.get("hmac") == hmac3
          and rc_onc6 != 0 and "another board" in err_c6
          and rc_ono != 0 and "another board" in err_o,
          repr((rc3, err3[-200:], man3, rc_onc6, err_c6[-200:], rc_ono)))
    # an unreadable manifest is no board's: refused without FORCE
    dest4 = tempfile.mkdtemp(dir=dp_td)
    with open(os.path.join(dest4, "manifest.json"), "w") as f:
        f.write("{cut off")
    penv4 = dict(penv3, OTA_DEST="fakehost:" + dest4)
    rc4, _o, err4, _w, _c = build_run(["--publish"], penv4)
    rc5, _o, err5, _w, _c = build_run(["--publish"], dict(penv4, FORCE="1"))
    with open(os.path.join(dest4, "manifest.json")) as f:
        man4 = f.read()
    check("BUILD-PUBLISH-CUT: an unreadable manifest is no other board's: refused as "
          "unreadable, and FORCE=1 can repair the folder",
          rc4 != 0 and "another board" not in err4 and "no readable build" in err4
          and rc5 == 0 and '"board": "GPS_LOGGER_S3"' in man4,
          repr((rc4, err4[-160:], rc5, err5[-160:], man4[:60])))
    rc6, _o, _e, work6, _c = build_run([], {"BOARD_DIR": s3})
    with open(os.path.join(work6, "firmware", "manifest.py")) as f:
        m6 = f.read()
    fr6 = frozen_marker(work6)
    with open(os.path.join(work6, "gps_tft.py"), "rb") as f:
        tft6 = f.read()
    with open(os.path.join(work6, "gps_tft_font.py"), "rb") as f:
        tft6 += f.read()
    check("BUILD-TFT: the display's modules are frozen, and the marker carries their "
          "SHA-256 (deploy.sh compares it)",
          rc6 == 0 and 'module("gps_tft.py"' in m6
          and fr6.get("TFT") == hashlib.sha256(tft6).hexdigest(), repr((m6[-120:], fr6)))
    with open(os.path.join(work6, "gps_boot.py"), "rb") as f:
        boot6 = f.read()
    check("BUILD-BOOT: gps_boot.py is frozen and the marker carries its SHA-256 as BOOT "
          "(deploy.sh compares it: main.py's OTA and boot-retry helpers were unchecked)",
          rc6 == 0 and 'module("gps_boot.py"' in m6
          and fr6.get("BOOT") == hashlib.sha256(boot6).hexdigest(),
          repr({k: fr6.get(k) for k in ("COMMIT", "SHA", "TFT", "BOOT")}))
    with open(os.path.join(work6, "gps_clock.py"), "rb") as f:
        clock6 = f.read()
    check("BUILD-CLOCK: gps_clock.py is frozen (opt=3) and the marker carries its SHA-256 "
          "as CLOCK (deploy.sh compares it)",
          rc6 == 0 and 'module("gps_clock.py", base_path' in m6
          and fr6.get("CLOCK") == hashlib.sha256(clock6).hexdigest(),
          repr({k: fr6.get(k) for k in ("COMMIT", "SHA", "CLOCK")}))
    with open(os.path.join(work6, "gps_receiver.py"), "rb") as f:
        rx6 = f.read()
    check("BUILD-RX: gps_receiver.py is frozen (opt=3) and the marker carries its SHA-256 "
          "as RX (deploy.sh compares it)",
          rc6 == 0 and 'module("gps_receiver.py", base_path' in m6
          and fr6.get("RX") == hashlib.sha256(rx6).hexdigest(),
          repr({k: fr6.get(k) for k in ("COMMIT", "SHA", "RX")}))
    with open(os.path.join(work6, "gps_route.py"), "rb") as f:
        route6 = f.read()
    check("BUILD-ROUTE: gps_route.py is frozen (opt=3) and the marker carries its SHA-256 "
          "as ROUTE (deploy.sh compares it)",
          rc6 == 0 and 'module("gps_route.py", base_path' in m6
          and fr6.get("ROUTE") == hashlib.sha256(route6).hexdigest(),
          repr({k: fr6.get(k) for k in ("COMMIT", "SHA", "ROUTE")}))
    with open(os.path.join(work6, "gps_battery.py"), "rb") as f:
        bat6 = f.read()
    check("BUILD-BAT: gps_battery.py is frozen (opt=3) and the marker carries its SHA-256 "
          "as BAT (deploy.sh compares it)",
          rc6 == 0 and 'module("gps_battery.py", base_path' in m6
          and fr6.get("BAT") == hashlib.sha256(bat6).hexdigest(),
          repr({k: fr6.get(k) for k in ("COMMIT", "SHA", "BAT")}))
    with open(os.path.join(work6, "gps_wifi.py"), "rb") as f:
        wifi6 = f.read()
    check("BUILD-WIFI: gps_wifi.py is frozen (opt=3) and the marker carries its SHA-256 "
          "as WIFI (deploy.sh compares it)",
          rc6 == 0 and 'module("gps_wifi.py", base_path' in m6
          and fr6.get("WIFI") == hashlib.sha256(wifi6).hexdigest(),
          repr({k: fr6.get(k) for k in ("COMMIT", "SHA", "WIFI")}))
    # BUILD-PUBLISH-GZ: the board keeps only the gzip page: the manifest
    # names /web.html.gz alone, made with the board's small window (it
    # inflates it for a client without gzip); an older firmware (after a
    # rollback: OTA_PAGES of both pages, as on master) accepts it too
    with open(os.path.join(work, "web.html"), "rb") as f:
        pub_page = _page_min(f.read())
    pub_gz = dev_file(dest, "web-%s.html.gz" % man.get("commit")) or b""
    saved_pages = gl.OTA_PAGES
    gl.OTA_PAGES = ("/web.html", "/web.html.gz")
    try:
        old_ok = gl._ota_manifest_ok(man)
    finally:
        gl.OTA_PAGES = saved_pages
    check("BUILD-PUBLISH-GZ: the manifest names only /web.html.gz "
          "(web-<commit>.html.gz, stripped, the board's WEB_GZ_WBITS window); no "
          "plain page published; an older firmware's check accepts it",
          rc == 0 and [f["path"] for f in man.get("files", [])]
          == ["/web.html.gz"]
          and named == ["micropython-%s.bin" % man.get("commit"),
                        "web-%s.html.gz" % man.get("commit")]
          and _gunzip_w(pub_gz, gl.WEB_GZ_WBITS) == pub_page
          and not os.path.exists(os.path.join(
              dest, "web-%s.html" % man.get("commit"))) and old_ok,
          repr((man.get("files"), sorted(os.listdir(dest)), old_ok)))
    # BUILD-PUBLISH-ATOMIC: every file (the manifest last) goes up under a
    # .tmp name and is moved over the live one (a board mid-download of a
    # republished .bin, or reading a half-copied manifest, got a mix); a
    # build not newer than the published one is refused unless FORCE=1
    mvs = " ".join(" ".join(c[2:]) for c in ssh if "mv" in " ".join(c))
    order = [mvs.find(n + ".tmp") for n in named] + [
        mvs.find("manifest.json.tmp")]
    atomic = (rc == 0 and len(scp) == 3
              and all(c[-1].endswith(".tmp") for c in scp)
              and all(i >= 0 for i in order) and order[-1] == max(order)
              and not [n for n in os.listdir(dest) if n.endswith(".tmp")])
    ct = str(man.get("build"))
    rc_same, o_same, err_same, _w, _c = build_run(["--publish"],
                                                  dict(penv, FAKE_CT=ct))
    # (the same commit time and tree make the same commit: the published
    # build itself, a resume; the same BUILD from another commit is refused.
    # Before, it passed on either, by the clock's zone)
    rc_oth, o_oth, err_oth, _w, _c = build_run(["--publish"],
                                               dict(penv, FAKE_CT=ct, FAKE_MSG="y"))
    same_ok = (rc_same == 0 and "already published" in o_same
               and rc_oth != 0 and "FORCE=1" in err_oth)
    # the published build itself again (the same commit): only the cleanup,
    # no upload; a .tmp a cut upload left goes
    dest_rs = tempfile.mkdtemp(dir=dp_td)
    rs_env = dict(penv, OTA_DEST="fakehost:" + dest_rs, FAKE_CT="1700000200")
    rc_rs1 = build_run(["--publish"], rs_env)[0]
    with open(os.path.join(dest_rs, "micropython-stale.bin.tmp"), "w") as f:
        f.write("cut upload")
    _t_old = time.time() - 2 * 3600          # (an hour old: a cut upload's)
    os.utime(os.path.join(dest_rs, "micropython-stale.bin.tmp"), (_t_old, _t_old))
    rc_rs2, out_same, _e, _w, c_same = build_run(["--publish"], rs_env)
    same_tmp = os.path.exists(os.path.join(dest_rs, "micropython-stale.bin.tmp"))
    hi = json.dumps(dict(man, build=man.get("build", 0) + 1000))
    with open(os.path.join(dest, "manifest.json"), "w") as f:
        f.write(hi)
    rc_old = build_run(["--publish"], penv)[0]
    with open(os.path.join(dest, "manifest.json")) as f:
        kept = f.read() == hi
    rc_force = build_run(["--publish"], dict(penv, FORCE="1",
                                             FAKE_CT=ct))[0]
    with open(os.path.join(dest, "manifest.json")) as f:
        forced = json.load(f).get("build") == man.get("build")
    check("BUILD-PUBLISH-ATOMIC: files go up as .tmp and are moved in, the "
          "manifest last; the same build of another commit or an older one "
          "is refused unless FORCE=1; the published build itself again only "
          "cleans up (no upload: a leftover .tmp goes)",
          atomic and same_ok
          and rc_rs1 == 0 and rc_rs2 == 0 and "already published" in out_same
          and not [c for c in c_same if c[0] == "scp"] and not same_tmp
          and rc_old != 0 and kept and rc_force == 0 and forced,
          repr((atomic, order, scp, ssh, rc_same, err_same[-200:], rc_rs1,
                rc_rs2, out_same[-200:], same_tmp, rc_old, kept, rc_force,
                forced)))
    # BUILD-PUBLISH-OLD: publish left every older micropython-<commit>.bin
    # on the server, and the HMAC binds no freshness (an older signed
    # manifest and its image could be served again). Once the new manifest
    # is up, the files only the replaced one named go: plain names only,
    # never one the new manifest names, nothing outside the folder
    dest_r = tempfile.mkdtemp(dir=dp_td)
    rc_a, _o, err_a, _w, _c = build_run(
        ["--publish"], dict(penv, OTA_DEST="fakehost:" + dest_r, FAKE_CT="1700000000"))
    with open(os.path.join(dest_r, "manifest.json")) as f:
        man_a = json.load(f)
    with open(os.path.join(dest_r, "notes.txt"), "w") as f:
        f.write("mine")
    rc_b, _o, err_b, _w, _c = build_run(
        ["--publish"], dict(penv, OTA_DEST="fakehost:" + dest_r, FAKE_CT="1700000100"))
    with open(os.path.join(dest_r, "manifest.json")) as f:
        man_b = json.load(f)
    left_r = sorted(os.listdir(dest_r))
    base_h = tempfile.mkdtemp(dir=dp_td)
    dest_h = os.path.join(base_h, "ota")
    os.makedirs(dest_h)
    for n_ in ("old.bin", "a;b", "outside.bin"):
        with open(os.path.join(dest_h if n_ != "outside.bin" else base_h, n_),
                  "w") as f:
            f.write("x")
    with open(os.path.join(dest_h, "manifest.json"), "w") as f:
        json.dump({"build": 1, "board": "GPS_LOGGER_S3", "commit": "abc1234",
                   "url": "../outside.bin",
                   "files": [{"url": "old.bin"}, {"url": "a;b"},
                             {"url": "manifest.json"}, {"url": "/etc/x"}]}, f)
    rc_h, _o, err_h, _w, _c = build_run(
        ["--publish"], dict(penv, OTA_DEST="fakehost:" + dest_h))
    check("BUILD-PUBLISH-OLD: the replaced manifest's files go once the new "
          "one is up (never the new ones, other files stay); a name that is "
          "not plain (.., /, a shell special) is left alone",
          rc_a == 0 and rc_b == 0 and man_a.get("commit") != man_b.get("commit")
          and left_r == sorted(["manifest.json", "notes.txt",
                                "micropython-%s.bin" % man_b.get("commit"),
                                "web-%s.html.gz" % man_b.get("commit")])
          and rc_h == 0 and not os.path.exists(os.path.join(dest_h, "old.bin"))
          and os.path.exists(os.path.join(dest_h, "a;b"))
          and os.path.exists(os.path.join(base_h, "outside.bin"))
          and os.path.exists(os.path.join(dest_h, "manifest.json")),
          repr((rc_a, rc_b, left_r, rc_h, err_b[-200:], err_h[-200:],
                sorted(os.listdir(dest_h)))))
    # SECRETS-IGNORE: the migration recipe copied /.env and /hist into the
    # repo root, and neither was ignored; it uses ~/.config/gps-logger now
    ign = subprocess.run(
        ["git", "-C", ROOT, "check-ignore", "--no-index", "env.backup",
         "hist/20261101.trk", "x.env", ".env.new", "env.bak", "env",
         "ota.key", "ota.key.old", "sign.key", ".claude/settings.json"],
        capture_output=True, text=True).stdout.split()
    tracked_ign = subprocess.run(
        ["git", "-C", ROOT, "ls-files", "-ci", "--exclude-standard"],
        capture_output=True, text=True).stdout.split()
    rd = _docs_text()
    mig = rd[rd.index("**Once, over USB:**"):rd.index("**Then:**")]
    check("SECRETS-IGNORE: env.backup, hist/, *.env*, env (the backup's "
          "/.env copy), *.key, ota.key* and .claude/ are ignored (no "
          "tracked file is); the migration recipe keeps them in "
          "~/.config/gps-logger, mode 600",
          len(ign) == 10 and tracked_ign == []
          and "~/.config/gps-logger" in mig and "chmod 600" in mig
          and "env.backup +" not in mig and "cp -r :/hist . " not in mig,
          repr((ign, tracked_ign, mig[:400])))
else:
    skip_check("BUILD", "no bash/sha256sum/git/make")
shutil.rmtree(dp_td, ignore_errors=True)


# --- tools/trk2gpx.py: .trk -> GPX 1.1 ------------------------------------
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.join(ROOT, "tools"))
import trk2gpx  # noqa: E402

conv_lines = [
    "#TRK1\n",
    "52.500000,13.400000,10.0,1.2,20261005T120005Z\n",
    "52.500000,13.400000,,,20261005T120006Z\n",
    "-\n",
    "-33.800000,-70.600000,5.5,,20261005T120010Z\n",
    "52.500000,13.400000,10.0,1.0,2026100",   # cut off by a power loss
]
conv_gpx = trk2gpx.convert(conv_lines, "20261005_120005")
try:
    conv_root = ET.fromstring(conv_gpx)
    conv_ok = True
except ET.ParseError as e:
    conv_root, conv_ok = None, False
    conv_gpx += " parse error %s" % e
check("trk2gpx: output is well-formed GPX", conv_ok, conv_gpx[:200])
if conv_root is not None:
    ns = "{http://www.topografix.com/GPX/1/1}"
    segs = conv_root.findall(".//%strkseg" % ns)
    pts = conv_root.findall(".//%strkpt" % ns)
    check("trk2gpx: '-' starts a second trkseg, cut-off tail is dropped",
          len(segs) == 2 and len(pts) == 3,
          "segs=%s pts=%s" % (len(segs), len(pts)))
    first = pts[0]
    check("trk2gpx: ele, hdop and ISO time are carried over",
          first.find(ns + "ele").text == "10.0"
          and first.find(ns + "hdop").text == "1.2"
          and first.find(ns + "time").text == "2026-10-05T12:00:05Z")
    check("trk2gpx: empty ele/hdop produce no tags",
          pts[1].find(ns + "ele") is None and pts[1].find(ns + "hdop") is None)
    check("trk2gpx: negative coordinates kept",
          abs(float(pts[2].get("lat")) + 33.8) < 1e-9
          and abs(float(pts[2].get("lon")) + 70.6) < 1e-9)

# REVIEW-5: GPX 1.1 element order, number validation, escaped name
order_gpx = trk2gpx.convert([
    "52.500000,13.400000,10.0,1.2,20261005T120005Z\n",
    "52.500100,13.400100,<b>,nan,20261005T120006Z\n",
], "a&b")
try:
    order_root = ET.fromstring(order_gpx)
except ET.ParseError as e:
    order_root = None
    order_gpx += " parse error %s" % e
check("REVIEW-5: bad ele/hdop and '&' in the name still give valid XML",
      order_root is not None, order_gpx[:300])
if order_root is not None:
    ns = "{http://www.topografix.com/GPX/1/1}"
    opts = order_root.findall(".//%strkpt" % ns)
    check("REVIEW-5: trkpt children follow GPX 1.1 order ele, time, hdop",
          [c.tag[len(ns):] for c in opts[0]] == ["ele", "time", "hdop"],
          repr([c.tag for c in opts[0]]))
    check("REVIEW-5: non-numeric ele and nan hdop are dropped",
          [c.tag[len(ns):] for c in opts[1]] == ["time"])
    check("REVIEW-5: track name is escaped",
          order_root.find(".//%sname" % ns).text == "a&b")

# UPL-6: trk2gpx keeps the points the logger uploads: a time out of range
# (year outside 2020-2099, month, day, hour, minute, second) is no point,
# and a field that is no number and not UTF-8 either (a damaged block)
# drops the point, a UTF-8 one only the field (it was read as U+FFFD and
# the point kept)
t6_dir = tempfile.mkdtemp(prefix="t2g6-")
t6_p = os.path.join(t6_dir, "20261101_100000.trk")
t6_rows = [b"47.1,19.1,1.0,1.0,%s\n" % t_ for t_ in (
    b"20261301T100000Z", b"20261032T100000Z", b"20260230T100000Z",
    b"20261101T240000Z", b"20261101T106000Z", b"20261101T100060Z",
    b"20191231T235959Z", b"21000101T000000Z", b"20240229T100000Z",
    b"20990101T000000Z")]
t6_rows += [b"47.2,19.2,\xff\xfe,1.0,20261101T100001Z\n",
            b"47.3,19.3,\xc3\xa9,1.0,20261101T100002Z\n",
            b"47.4,19.4,abc,,20261101T100003Z\n"]
with builtins.open(t6_p, "wb") as f:
    f.write(b"#TRK1\n" + b"".join(t6_rows) + b"#END\n")
t6_out = io.StringIO()
real_stdout = sys.stdout
sys.stdout = t6_out
try:
    t6_rc = trk2gpx.main(["trk2gpx.py", t6_p])
finally:
    sys.stdout = real_stdout
t6_times = [x.split("</time>")[0]
            for x in t6_out.getvalue().split("<time>")[1:]]
t6_n = gl.read_batch(t6_p, 0)
t6_fw = [x["properties"]["timestamp"] for x in json.loads(
    bytes(gl._body[:t6_n[2]]).decode())["locations"]]
shutil.rmtree(t6_dir, ignore_errors=True)
check("UPL-6: trk2gpx drops times out of range and a point with a field "
      "that is no number and not UTF-8, as the logger does",
      t6_rc == 0 and t6_times == t6_fw == [
          "2024-02-29T10:00:00Z", "2099-01-01T00:00:00Z",
          "2026-11-01T10:00:02Z", "2026-11-01T10:00:03Z"],
      repr((t6_times, t6_fw)))

# PAGE-THEME: one colour world (Bator picked "carbon"): every colour on
# the page is one of the theme's roles (no navy, cyan or graphite left
# from the panels' separate origins: 34 colours before); the map is the
# Atlas map as it is, in its own colours (Bator: "the Atlas map, not this
# black"), no filter on the tiles
with open(os.path.join(ROOT, "web.html")) as f:
    th_src = f.read()
th_hex = sorted(set(c.lower() for c in re.findall(r"#[0-9a-fA-F]{6}\b", th_src)))
check("PAGE-THEME: the carbon palette only, dark and light (plus the map's "
      "navigation blue), no navy / cyan / graphite left, the Atlas map unfiltered",
      len(th_hex) <= 24 and "prefers-color-scheme:light" in th_src
      and not [c for c in th_hex if c in ("#3b82f6",)]
      and not any(c in th_src for c in ("#22d3ee", "#060b16", "#16233d",
                                        "rgba(34,211,238", "#1d2622",
                                        "#d6e2ff"))
      and "hue-rotate" not in th_src and "invert(1)" not in th_src
      and re.search(r"\.tiles\{[^}]*filter", th_src) is None,
      repr(th_hex))

# DIAG: persistent diagnostic log (what happened on a walk)
def diag_lines(path=None):
    try:
        with open(path or gl.DIAG_FILE) as f:
            return f.read().splitlines()
    except OSError:
        return []


def diag_clear():
    for p in (gl.DIAG_FILE, gl.DIAG_OLD):
        try:
            os.remove(p)
        except OSError:
            pass


# GPS-SILENT: a receiver that sends nothing was only "No data!" on the screen and a
# banner on the page: the diag log, read after a walk, said nothing. Its
# start and its end are diag lines now, once each
diag_clear()
gl._rcv.reset()
_gs_t0 = _clock[0]
gl.st["start"] = _gs_t0
gl._rcv.gps_check(_clock[0] + gl._rcv.GPS_SILENT - 1000)
_gs_early = [l for l in diag_lines() if "gps silent" in l]
_clock[0] = _gs_t0 + gl._rcv.GPS_SILENT
gl._rcv.gps_check(_clock[0])
_clock[0] += 30000
gl._rcv.gps_check(_clock[0])
_gs_mute = [l for l in diag_lines() if "gps silent" in l]
gl.st["rx"] = _clock[0]                  # bytes again
gl._rcv.gps_check(_clock[0])
gl._rcv.gps_check(_clock[0] + 1000)
_gs_back = [l for l in diag_lines() if "gps back" in l]
check("GPS-SILENT: no bytes for GPS_SILENT is one diag line, their return "
      "one more", _gs_early == [] and len(_gs_mute) == 1
      and len(_gs_back) == 1 and "90 s" in _gs_back[0]
      and gl.st["mute_at"] is None, repr((_gs_early, _gs_mute, _gs_back)))
diag_clear()
gl._rcv.reset()

# GPS-SILENT-LONG: the length comes from Stamps, not ticks (they wrap: a
# silence over 6.2 days read as 536870 s)
gl.st["start"] = _clock[0]
_clock[0] += gl._rcv.GPS_SILENT
gl._rcv.gps_check(_clock[0])
_gs_ms = gl.st["mute_s"] == gl._stamp() - gl._rcv.GPS_SILENT // 1000
gl.st["mute_s"] = gl._stamp() - 7 * 86400   # (as if it began a week ago)
gl.st["date"] = "2026-11-08"                 # (kept from before the silence)
gl._rcv._day[0], gl._rcv._day[1] = b"081126", "2026-11-08"
gl.st["rx_lost"] = True                      # (_stamps_old forgot its last byte)
_uart_rx[:] = []
_uart_rx.extend(b"$GPTXT,01,01,02,back*00\r\n")
gl._rcv.read_uart()                          # the bytes again: the date goes
gl._rcv.gps_check(_clock[0])
_gs_long = [l for l in diag_lines() if "gps back" in l]
_gs_date = (gl.st["date"], gl._rcv._day[0], gl._rcv._day[1])
check("GPS-SILENT-LONG: a week of silence is said as a week (from Stamps); the date "
      "from before it is dropped (a GGA-only second was stamped with the old day)",
      _gs_ms and len(_gs_long) == 1 and _gs_long[0] == "gps back after %d s" % (7 * 86400)
      and _gs_date == (None, None, None),
      repr((_gs_long, _gs_date)))
# GPS-LOST-DATE: a restart whose banner was lost (_uc_watch) drops the date
# as a seen restart does
gl._rcv.reset()
gl.st["setup_ok"], gl.st["setup_at"], gl.st["extra"] = True, _clock[0], 0
_clock[0] += gl._rcv.UC_GST_LOST
gl.st["gst_at"] = None
gl.st["rx"] = _clock[0]
gl.st["date"] = "2026-11-08"
gl._rcv._uc_watch(_clock[0])
check("GPS-LOST-DATE: a lost setup (no GST) drops the date kept from before",
      gl.st["extra"] == 1 and gl.st["date"] is None, repr((gl.st["extra"], gl.st["date"])))
diag_clear()
gl._rcv.reset()

# RCV-FIELDS: float() took "+5.5" and " 5.5" as minutes; an hour, minute or
# second that does not exist ("250001") became the clock (02:00 shown, the
# next good second's date dropped); a GGA or RMC with an empty time put its
# position into the second that was open
def _rf_nm(body):
    c_ = 0
    for ch_ in body.encode():
        c_ ^= ch_
    return ("$%s*%02X" % (body, c_)).encode()


_rf = []
for v_ in ("47+5.5", "47 5.5", "4705.5"):
    try:
        _rf.append(round(gl._rcv._deg(v_, "N", "NS"), 4))
    except ValueError:
        _rf.append("bad")
gl._rcv.reset()
gl._rcv.handle(_rf_nm("GNGGA,120000.00,4711.12279,N,01825.61582,E,1,12,0.9,100.0,M,40.0,M,,"))
_rf_err0, _rf_t0 = gl.st["err"], gl.st.get("time")
gl._rcv.handle(_rf_nm("GNGGA,250001.00,4711.12279,N,01825.61582,E,1,12,0.9,100.0,M,40.0,M,,"))
_rf_25 = (gl.st["err"] - _rf_err0, gl._rcv._sec[0], gl._rcv.ep["g"][4])
gl._rcv.handle(_rf_nm("GNGGA,,4711.12279,N,01825.61582,E,1,12,0.9,100.0,M,40.0,M,,"))
_rf_empty = gl._rcv.ep["g"][4]
for t_ in ("240000.00", "236000.00", "235961.00"):
    gl._rcv.handle(_rf_nm("GNGGA,%s,4711.12279,N,01825.61582,E,1,12,0.9,100.0,M,40.0,M,," % t_))
_rf_bounds = gl._rcv._sec[0]
_rf_spd0 = gl._rcv.ep["spd"]
gl._rcv.handle(_rf_nm("GNRMC,250001.00,A,4711.12279,N,01825.61582,E,99.0,,151126,,,A,V"))
_rf_rmc = (gl._rcv.ep["spd"] == _rf_spd0, gl._rcv.ep["r"])
gl._rcv.handle(_rf_nm("GNGST,250001.00,1.0,,,,9.9,9.9,9.9"))
_rf_gst = gl._rcv.ep.get("std")
gl._rcv.reset()
check("RCV-FIELDS: minutes start with a digit; a time that does not exist is no second "
      "(no bad sentence, the clock as it was); an empty time adds no position",
      _rf == ["bad", "bad", 47.0917] and _rf_25 == (0, "120000", 1) and _rf_empty == 1
      and _rf_bounds == "120000" and _rf_rmc == (True, None) and _rf_gst is None,
      repr((_rf, _rf_25, _rf_empty, _rf_bounds, _rf_rmc, _rf_gst)))

# RCV-PARTIAL (NMEA fuzz): a GSA whose later field fails set the fix type
# and counted it before (a bad sentence that still changed state); a GSV of
# a talker of no system went into the satellites seen for good; an HDOP of
# 0 or below and a negative GST were taken; a receiver restart kept its old
# date (after a day and more of silence the next fix had the old day)
gl._rcv.reset()
_rp_ft = gl.st["fixtype"]
gl._rcv.handle(_rf_nm("GNGSA,A,2,01,02,,,,,,,,,,,1.5,0.9,1.2,X"))
_rp_gsa = (gl.st["fixtype"] == _rp_ft, gl.st["err"])
gl._rcv.handle(_rf_nm("GPGSA,A,3,07,0X,,,,,,,,,,,1.5,0.9,1.2,1"))
_rp_used = list(gl._rcv._uc_sv["used"])     # (its 07 not kept "in use")
gl._rcv.handle(_rf_nm("XXGSV,1,1,07,01,40,083,46,1"))
_rp_view = dict(gl.st["view"])
gl._rcv.handle(_rf_nm("GNGGA,120000.00,4711.12279,N,01825.61582,E,1,12,-1.0,100.0,M,40.0,M,,"))
gl._rcv.handle(_rf_nm("GNGST,120000.00,1.0,,,,-2.0,-3.0,9.9"))
_rp_ep = (gl._rcv.ep["hdop"][1], gl._rcv.ep.get("std"))
gl.st["date"] = "2026-11-14"
gl._rcv._gps_restarted()
_rp_date = gl.st["date"]
gl._rcv.reset()
check("RCV-PARTIAL: a GSA that fails leaves no fix type; a GSV of no system is not seen; "
      "HDOP 0 or below and a negative GST are not taken; a restart forgets the date",
      _rp_gsa == (True, 1) and _rp_used == [] and "XX" not in _rp_view
      and _rp_ep == (0, None)
      and _rp_date is None, repr((_rp_gsa, _rp_used, _rp_view, _rp_ep, _rp_date)))
# RCV-SILENCE-END: bytes again after a silence of a day and more: the
# second left open before it was published on their first time sentence
# with its old date, and that date stayed for the next second without its
# own RMC (a GGA-only 13:00:00 a day later dated the day before); and only
# gps_check dropped it, after the POST guard's reads had published
gl._rcv.reset()
_uart_rx[:] = []
_rs_q0 = gl.st["seq"]
_uart_rx.extend(_rf_nm("GNRMC,120000.00,A,4730.00000,N,01903.00000,E,0.1,,151126,,,A,V") + b"\r\n"
                + _rf_nm("GNGGA,120000.00,4730.00000,N,01903.00000,E,1,20,0.8,100.0,M,40.0,M,,")
                + b"\r\n")
gl._rcv.read_uart()                          # 12:00:00 open, dated the 15th
_clock[0] += 25 * 3600 * 1000                # a day and an hour: no byte
gl.st["rx"] = None                           # (_stamps_old forgets it by then)
gl.st["rx_lost"] = True
_uart_rx.extend(b"$GNRMC,130000.00,A,47"     # back mid-sentence: its RMC cut
                + _rf_nm("GNGGA,130000.00,4731.00000,N,01903.00000,E,1,20,0.8,100.0,M,40.0,M,,")
                + b"\r\n"
                + _rf_nm("GNGGA,130001.00,4731.00000,N,01903.00000,E,1,20,0.8,100.0,M,40.0,M,,")
                + b"\r\n")
gl._rcv.read_uart()                          # (the POST guard: no gps_check)
_rs = [(f[gl._rcv.F_DATE], f[gl._rcv.F_TIME]) for f in gl._rcv.drain(_rs_q0)]
gl._rcv.reset()
_uart_rx[:] = []
check("RCV-SILENCE-END: the second before a day of silence keeps its date; the first one "
      "after it without its own RMC gets none (it got the day before), on any read",
      _rs[:1] == [("2026-11-15", "12:00:00")]
      and ("2026-11-15", "13:00:00") not in _rs, repr(_rs))
# RCV-GST-BACK: after a silence of 30 s and more GST had not come since
# before it: the first pass after the bytes came again said "setup lost: no
# GST" and sent the whole setup (10 commands), although it had kept it
gl._rcv.reset()
gl.st["setup_ok"], gl.st["setup_at"], gl.st["extra"] = True, _clock[0], 0
gl.st["gst_at"] = gl.st["rx"] = _clock[0]
_clock[0] += gl._rcv.UC_GST_LOST + 5000      # silent past UC_GST_LOST
_uart_rx.extend(_rf_nm("GNGGA,120000.00,4730.00000,N,01903.00000,E,1,20,0.8,100.0,M,40.0,M,,")
                + b"\r\n")
gl._rcv.read_uart()
gl._rcv._uc_watch(_clock[0])
_gb = gl.st["extra"]
for i_ in range(gl._rcv.UC_GST_LOST // 2000 + 1):   # and no GST since they came
    _clock[0] += 2000
    _uart_rx.extend(_rf_nm("GNGGA,1200%02d.00,4730.00000,N,01903.00000,E,1,20,0.8,100.0,"
                           "M,40.0,M,," % (2 + 2 * i_)) + b"\r\n")
    gl._rcv.read_uart()
gl._rcv._uc_watch(_clock[0])
_gb2 = gl.st["extra"]
gl._rcv.reset()
_uart_rx[:] = []
check("RCV-GST-BACK: no 'setup lost' right after a silence; still said when GST stays away "
      "UC_GST_LOST after the bytes came again", (_gb, _gb2) == (0, 1), repr((_gb, _gb2)))
# RCV-NUM-LONG: 39 digits are inf in single precision; /status.json then
# had "hdop": inf (no JSON, the page OFFLINE). A float field over NUM_MAX
# characters is a bad sentence; a non-finite row is null in the JSON
_nl = []
for v_ in ("9" * 39, "1" * 17, "12345.678901"):
    try:
        _nl.append(gl._rcv._num(v_))
    except ValueError:
        _nl.append("bad")
_nl_json = "".join(gl._web_json_parts([("hdop", float("inf")), ("std", float("nan"))], []))
check("RCV-NUM-LONG: a float field over NUM_MAX characters is refused; inf / nan rows are "
      "null in /status.json",
      _nl == ["bad", "bad", 12345.678901] and '"hdop":null' in _nl_json
      and '"std":null' in _nl_json and json.loads(_nl_json)["hdop"] is None,
      repr((_nl, _nl_json[:80])))

saved_diag = (gl.DIAG, gl.DIAG_MAX)
try:
    vals = []
    for v in ("0", "30", "5", "x", "3600"):
        gl.DIAG = 60000
        gl._diag_env({"DIAG": v})
        vals.append(gl.DIAG)
    gl.DIAG = 60000
    gl._diag_env({})
    vals.append(gl.DIAG)
    check("DIAG: .env DIAG 0 off, 10-3600 s, anything else the default",
          vals == [0, 30000, 60000, 60000, 3600000, 60000], repr(vals))

    # ENV-SAY: every refused .env value is a diag line (_say), the key
    # named, the value never: they were console prints, and in the field
    # there is no console
    diag_clear()
    gl.DIAG = 60000
    es_g = ("CPU_MHZ", "CPU_MHZ_UPLOAD", "PB_KEEPALIVE", "WEB", "WEB_AWAY",
            "TFT_IDLE", "OTA_URL", "OTA_KEY", "DIAG", "DEVICE_ID", "HOSTNAME")
    es_keep = {k_: getattr(gl, k_) for k_ in es_g}
    es_up = (gl.up["url"], gl.up["key"])
    es_open = os.path.join(diag_dir, "env_es")
    with open(es_open, "wb") as fh:
        fh.write(b"K\xe9Y=zq9x\nNTP_SERVER=zq9x\xe9\nDEVICE_ID=bike\n")
    es_env, es_part, es_mhz, es_partial = {}, None, None, None
    es_tok = (gl.WEB_TOKEN, gl._web_tok_bad[0])
    try:
        es_got = []
        es_got.append(gl._mhz_env({"CPU_MHZ": "zq9x"}, "CPU_MHZ", 80))
        es_got.append(gl._mhz_env({"CPU_MHZ": "999"}, "CPU_MHZ", 80))
        gl._diag_env({"DIAG": "999999"})
        es_got.append(gl._static_ip({"IP": "zq9x"}, ("IP", "MASK", "GW", "DNS")))
        es_got.append(gl._static_ip({"IP": "10.0.0.9", "GW": "10.0.0.1",
                                     "MASK": "zq9x", "DNS": "zq9x"},
                                    ("IP", "MASK", "GW", "DNS")))
        gl._wf._keepalive_env({"KEEPALIVE": "zq9x"})
        gl._wf._keepalive_env({"KEEPALIVE": "999"})
        gl._web_env({"WEB": "zq9x", "WEB_AWAY": "zq9x"})
        gl._tft_env({"TFT_IDLE": "zq9x"})
        gl._ota_env({"OTA_URL": "zq9x"})
        es_env = gl.load_env(es_open)
        # (its key not UTF-8 marks the read part way: the next .env's
        # wifi_start below is another file, read whole)
        es_partial = gl._env_partial[0]
        gl._env_partial[0] = False
        gl._wf.wifi_reset()
        gl._wf.wifi_start({"CPU_MHZ": "40", "CPU_MHZ_UP": "20", "KEEPALIVE": "5"})
        es_mhz = (gl.CPU_MHZ, gl.CPU_MHZ_UPLOAD)

        def _es_open(path, *a, **k):
            if path == es_open:
                raise RuntimeError("zq9x")
            return builtins.open(path, *a, **k)
        gl.open = _es_open
        try:
            es_part = gl.load_env(es_open)
        finally:
            del gl.open
    finally:
        for k_, v_ in es_keep.items():
            setattr(gl, k_, v_)
        gl.up["url"], gl.up["key"] = es_up
        gl._env_partial[0] = False
        gl.WEB_TOKEN, gl._web_tok_bad[0] = es_tok
        gl._wf.wifi_reset()
    es_lines = diag_lines()
    es_keys = [l_.split()[1] for l_ in es_lines if l_.startswith("env ")]
    check("ENV-SAY: CPU_MHZ, DIAG, IP / MASK / DNS, KEEPALIVE, WEB, WEB_AWAY, "
          "TFT_IDLE, OTA, a .env key or value not UTF-8, a failed read and "
          "CPU_MHZ / CPU_MHZ_UP too slow for WiFi are diag lines; the value "
          "is never in one",
          es_got == [80, 80, None, ("10.0.0.9", "255.255.255.0", "10.0.0.1",
                                    "10.0.0.1")]
          and es_keys == ["CPU_MHZ", "CPU_MHZ", "DIAG", "IP", "MASK", "DNS",
                          "KEEPALIVE", "KEEPALIVE", "WEB", "WEB_AWAY",
                          "TFT_IDLE", "OTA_URL/OTA_KEY", "a", "NTP_SERVER",
                          "CPU_MHZ", "CPU_MHZ_UP", "read"]
          and len(es_lines) == len(es_keys)
          and es_env == {"DEVICE_ID": "bike"} and es_mhz == (80, 80)
          and es_partial is False
          and es_part == {} and not any("zq9x" in l_ for l_ in es_lines),
          repr((es_got, es_lines, es_env, es_mhz, es_part)))

    diag_clear()
    gl.DIAG = 60000
    gl._rcv.reset()
    gl.log_reset()
    gl.up_reset()
    _reset_cause[0] = 6
    _gck._up[:] = [0, 0, 0]                # uptime from tick 0
    gl._diag_boot()
    _reset_cause[0] = 1
    gl.st.update(ok=120, err=3, gps_boots=2, loops=1, used=7,
                 view={"GP": 9, "GL": 4}, hdop=1.4)
    gl._diag(125000)
    lines = diag_lines()
    check("DIAG: boot line with the reset cause, then a status line",
          len(lines) == 2 and lines[0].startswith("boot cause 6 ")
          and lines[1].startswith("up 125 utc ")
          and "nmea 120/3 gpsboots 2 loops 1 sats 13/7 " in lines[1]
          and " hdop 1.4 " in lines[1] and " wifi " in lines[1],
          repr(lines))
    gl.st.update(date="2026-10-28", time="11:40:05")
    gl._diag(126000)
    check("DIAG: the GPS UTC time is in the line once known",
          " utc 20261028T114005Z " in diag_lines()[-1], diag_lines()[-1:])

    diag_clear()
    gl.DIAG_MAX = 300
    for k in range(12):
        gl._diag(k * 60000)
    first = diag_lines(gl.DIAG_OLD)
    cur = diag_lines()
    for k in range(12, 24):
        gl._diag(k * 60000)
    second = diag_lines(gl.DIAG_OLD)
    check("DIAG: past DIAG_MAX the file becomes DIAG_OLD (old one replaced)",
          first and cur and os.path.getsize(gl.DIAG_FILE) < 300 + 200
          and second and second[0] != first[0],
          "%d %d %d" % (len(first), len(cur), len(second)))
    gl.DIAG_MAX = saved_diag[1]

    diag_clear()
    gl.DIAG = 0
    gl._diag_boot()
    gl._diag(1000)
    check("DIAG: DIAG=0 writes nothing", diag_lines() == [])
    gl.DIAG = 60000

    de_0 = getattr(gl, "_diag_errs", [None])[0]
    saved_file = gl.DIAG_FILE
    gl.DIAG_FILE = os.path.join(diag_dir, "no", "such", "dir", "d.log")
    try:
        gl._diag(1000)
        raised = None
    except Exception as e:
        raised = e
    finally:
        gl.DIAG_FILE = saved_file
    check("DIAG: a write error is printed, never raised", raised is None,
          repr(raised))
    # DIAG-ERRS: the failed write is counted, in status.json and on the
    # next diag line that gets through (it only printed: no console in the
    # field)
    de_n = getattr(gl, "_diag_errs", [None])[0]
    de_row = dict(gl._web_rows()).get("diag_errs")
    diag_clear()
    gl._diag(1000)
    de_line = (diag_lines() or [""])[-1]
    check("DIAG-ERRS: a failed diag write is counted: diag_errs in status.json "
          "and on the next status line",
          de_0 is not None and de_n == de_0 + 1 and de_row == de_n
          and de_line.endswith(" diag_errs %d" % de_n),
          repr((de_0, de_n, de_row, de_line[-40:])))
    if hasattr(gl, "_diag_errs"):
        gl._diag_errs[0] = 0
    diag_clear()

    # run(): boot line before the GPS setup, crash line before the reset
    diag_clear()
    _resets[:] = []
    _timers[:] = []
    gl._wdt = None
    write_env(diag_dir, "")

    def diag_boom():
        raise ValueError("diag boom")

    orig_loop = gl._loop
    gl._loop = diag_boom
    try:
        gl.run()
    except SystemExit:
        pass
    finally:
        gl._loop = orig_loop
    lines = diag_lines()
    check("DIAG: run() logs the boot and a crash before machine.reset()",
          len(lines) == 2 and lines[0].startswith("boot cause ")
          and lines[1].startswith("crash up ") and "diag boom" in lines[1]
          and bool(_resets), repr(lines))
    # ENV-SAY: run() reads DIAG first and writes the boot line, then the
    # other readers' .env mistakes reach the diag (they only printed: no
    # console in the field), the key named, the value never
    diag_clear()
    _resets[:] = []
    gl._wdt = None
    es_saved = (gl._rcv.UC_SYS, gl.MIN_MOVE, gl.TFT_LIGHT)
    write_env(diag_dir, "GPS_SYS=zq9x\nMIN_MOVE=zq9x\nTFT_LIGHT=zq9x\n")
    gl._loop = diag_boom
    try:
        gl.run()
    except SystemExit:
        pass
    finally:
        gl._loop = orig_loop
        gl._rcv.UC_SYS, gl.MIN_MOVE, gl.TFT_LIGHT = es_saved
    es_lines = diag_lines()
    check("ENV-SAY: run() writes the boot line first, then the refused .env "
          "values of GPS_SYS, MIN_MOVE and TFT_LIGHT (key yes, value never)",
          len(es_lines) == 5 and es_lines[0].startswith("boot cause ")
          and [l_.split()[:2] for l_ in es_lines[1:4]]
          == [["env", "GPS_SYS"], ["env", "MIN_MOVE"], ["env", "TFT_LIGHT"]]
          and not any("zq9x" in l_ for l_ in es_lines), repr(es_lines))
    write_env(diag_dir, "")
    # previous run: read from the last diag lines at boot
    check("UPTIME: seconds read as s, min, h, d",
          [gl._hms(x) for x in (None, 45, 754, 3494, 11040, 183600)]
          == ["-", "45 s", "12 min 34 s", "58 min 14 s", "3 h 04 min",
              "2 d 03 h"],
          repr([gl._hms(x) for x in (45, 754, 3494, 11040, 183600)]))

    def prev_after(text, old=None):
        diag_clear()
        if text is not None:
            with open(gl.DIAG_FILE, "w") as f:
                f.write(text)
        if old is not None:
            with open(gl.DIAG_OLD, "w") as f:
                f.write(old)
        gl._diag_boot()
        return dict(gl.prev_run), diag_lines()[-1], gl._prev_text()

    st_lines = ("boot cause 1 prev_up - mhz 160 mem 1\n"
                "up 63 utc 20261028T115937Z nmea 752/0 x\n"
                "up 3494 utc 20261028T125942Z nmea 9000/0 x\n")
    p1, boot1, t1 = prev_after(st_lines)
    check("UPTIME: the last status line gives the previous run's uptime",
          p1 == {"up": 3494, "end": "2026-10-28 12:59:42Z", "how": "status"}
          and boot1.startswith("boot cause 1 prev_up 3494 ")
          and t1 == "58 min 14 s (last line 2026-10-28 12:59:42Z)",
          "%r %r %r" % (p1, boot1, t1))
    p2, _, t2 = prev_after(st_lines + "crash up 3500 ValueError('x')\n")
    p3, boot3, t3 = prev_after(st_lines + "boot cause 1 prev_up 3494 mhz 1\n")
    p4, _, _ = prev_after("up 125 utc - nmea 1/0\n")
    p5, _, _ = prev_after(None, old=st_lines)
    p6, boot6, t6 = prev_after(None)
    check("UPTIME: crash, a run without a status line, no GPS time",
          p2["up"] == 3500 and p2["how"] == "crash"
          and t2 == "58 min 20 s, ended by a crash"
          and p3 == {"up": 0, "end": None, "how": "short"}
          and t3 == "under 60 s" and " prev_up 0 " in boot3
          and p4 == {"up": 125, "end": None, "how": "status"},
          "%r %r %r %r" % (p2, t2, p3, p4))
    p7, _, _ = prev_after(st_lines + "crash boot 1 ImportError('x')\n" * 4)
    p8, _, _ = prev_after(st_lines + "crash boot fail 3: REPL\n")
    check("UPTIME: a start that failed (gps_boot / main.py 'crash boot') is the previous "
          "run, not the status line before it",
          p7 == {"up": 0, "end": None, "how": "crash"}
          and p8 == {"up": 0, "end": None, "how": "crash"}, "%r %r" % (p7, p8))
    check("UPTIME: just rotated -> diag.1; no log at all -> unknown",
          p5["up"] == 3494 and p6["up"] is None and t6 is None
          and " prev_up - " in boot6, "%r %r %r" % (p5, p6, boot6))
    prev_after(st_lines)
    rows = dict(gl._web_rows())
    check("UPTIME: the JSON keeps seconds and gives the previous run as text",
          isinstance(rows["uptime"], int) and rows["prev_uptime"] == 3494
          and rows["prev_run"] == "58 min 14 s (last line "
                                  "2026-10-28 12:59:42Z)", repr(rows))

    import inspect
    resets = {f: inspect.getsource(getattr(gl, f)) for f in (
        "_mem_reboot", "_ota_check", "_ota_health")}
    mem_via = (all("_reboot_for_memory(" in inspect.getsource(getattr(gl, f))
                   for f in ("_tls_reboot", "_low_reboot", "_guarded"))
               and "_mem_reboot(" in inspect.getsource(gl._reboot_for_memory))
    gl._uptime_saved = gl.uptime_s
    diag_clear()
    gl.uptime_s = lambda now=None: 151
    try:
        gl._diag_write("up 65 utc 20261101T132141Z nmea 1/0 x")
        gl._diag_final()
        gl._diag_write("ota 86fb9c8 installed (was 8416d67), rebooting")
        pf, _, tf = prev_after(_slurp(gl.DIAG_FILE))
    finally:
        gl.uptime_s = gl._uptime_saved
    check("UPTIME: a deliberate reset (OTA, TLS memory, low IDF, rollback) "
          "writes a status line first: the next boot sees the whole run",
          pf["up"] == 151 and pf["how"] == "status" and mem_via
          and all(src.index("_diag_final()") < src.index("machine.reset()")
                  for src in resets.values()), repr((pf, tf)))
    loop_src = inspect.getsource(gl._loop)
    check("DIAG: _loop writes a line every DIAG ms",
          "_diag, now" in loop_src and "DIAG" in loop_src)
finally:
    gl.DIAG, gl.DIAG_MAX = saved_diag


# REV29: fixes from the 2026-10-29 review (one check per finding)
def rv_nmea(body):
    c = 0
    for ch in body.encode():
        c ^= ch
    return ("$%s*%02X" % (body, c)).encode()


# GPS-2: GSA every GSA_EVERY s
check("GPS-2: GSA rate is one round per GSA_EVERY s at GPS_HZ",
      "CFGMSG,0,2,%d" % (gl._rcv.GPS_HZ * gl._rcv.GSA_EVERY) in gl._rcv._uc_msgs())

# GPS-7: a setup unanswered leaves setup_ok False with nothing extra: set up again
gl._rcv.reset()
_uart_rx[:] = []
gl._rcv.uart.silent = True
try:
    gl._rcv.gps_setup()
finally:
    gl._rcv.uart.silent = False
lost = gl.st["setup_ok"]
_uart_tx[:] = []
_clock[0] += gl._rcv.GPS_RETRY + 1000
gl._rcv.gps_check(_clock[0])
again = setup_cmds() > 0
check("GPS-7: setup not answered and no extra sentence -> sent again",
      lost is False and gl.st["extra"] == 0 and again
      and gl.st["setup_ok"] is True, "%r %r" % (lost, gl.st["setup_ok"]))

# GPS-18: a GSA flood (rate not taken) counts as a setup not taken
gl._rcv.reset()
gl.st["setup_at"] = _clock[0] - 5000
for _ in range(20):
    gl._rcv.handle(rv_nmea("GNGSA,A,3,01,02,03,,,,,,,,,,1.5,0.9,1.2,1"))
flood = gl.st["extra"]
gl._rcv.reset()
gl.st["setup_at"] = _clock[0] - 5000
for _ in range(4):
    gl._rcv.handle(rv_nmea("GNGSA,A,3,01,02,03,,,,,,,,,,1.5,0.9,1.2,1"))
check("GPS-18: >GSA_MAX GSA a second -> extra; one round of 4 does not",
      flood >= 1 and gl.st["extra"] == 0, "%d %d" % (flood, gl.st["extra"]))

# FIX-DIM: a GSA round with mode 1 (no fix) is followed by a valid RMC before
# the next GSA round (every 5 s; RMC 1 Hz): the label was "Fix" for that time
# (7 of 98 status reads indoors). The last 2D/3D stands until the next round.
_fd_t = [100]
def _fd_rmc(status):
    # a second is published by the next one's first sentence (_second)
    _fd_t[0] += 1
    gl._rcv.handle(rv_nmea("GNRMC,0928%02d.00,%s,4711.12279,N,01825.61582,E,"
                           "0.0,,151126,,,%s,V" % (_fd_t[0] - 60, status,
                                                    "A" if status == "A" else "N")))
def _fixdim(mode):
    gl._rcv.reset()
    for g in (mode, "1"):
        for sys_ in "12345":
            gl._rcv.handle(rv_nmea("GNGSA,A,%s,01,02,03,,,,,,,,,,1.5,0.9,1.2,%s"
                                   % (g, sys_)))
    _fd_rmc("A")
    _fd_rmc("A")
    gl.st["rx"] = _clock[0]
    return gl.status()
fd3, fd2 = _fixdim("3"), _fixdim("2")
_fd_rmc("V")
_fd_rmc("V")
gl.st["rx"] = _clock[0]
fdv = gl.status()
check("FIX-DIM: after a no-fix GSA round a valid RMC keeps 3D/2D; RMC V waits",
      (fd3, fd2, fdv) == ("3D fix", "2D fix", "Waiting fix"),
      "%r %r %r" % (fd3, fd2, fdv))

# VBAT: the battery through the 390k/100k divider on GPIO1 (x4.9), the
# divider switched on by GPIO2 at import. A steady read is a battery (the
# median, in status.json and the diag line); the charger's swing without a
# battery (measured on USB: 3.01-4.29 V in 32 reads) is "none, on USB"; no ADC
# is None, and the diag line stays as it was. Cached for 30 s; one stray
# measurement does not turn the verdict, the second in a row does; a failed
# read is counted, one diag line a kind, the ADC made again, the values before
# kept for one (counted apart from the stray ones), the second in a row none; a
# MemoryError and a bug go on.
import inspect as _vb_insp


class _VbAdc(object):
    ATTN_2_5DB = 1
    uv = []
    made = []
    fail = None

    def __init__(self, pin, atten=None):
        _VbAdc.made.append((pin.n, atten))
        self._i = 0

    def read_uv(self):
        if _VbAdc.fail is not None:
            raise _VbAdc.fail
        v = _VbAdc.uv[self._i % len(_VbAdc.uv)]
        self._i += 1
        return v


def _vb_reset():
    gl._bat._vb[:] = [None, None, None, None, None, 0]
    gl._bat._vb_hist[:] = []
    gl._bat._vb_left[0] = None
    if hasattr(gl._bat, "_vb_jump"):
        gl._bat._vb_jump[:] = [0, None]
    if hasattr(gl._bat, "_vb_rise"):
        gl._bat._vb_rise[0] = None
    if hasattr(gl._bat, "_vb_said"):
        gl._bat._vb_said.clear()
    if hasattr(gl._bat, "_vb_said_held"):
        gl._bat._vb_said_held[0] = False


def _vb_boot_args():
    """_vbat_boot's woke and r, read as run() reads them."""
    w_ = gl._woke()
    return w_, gl._bat._vb_rtc() if w_ else None


def _vb_read(uvs):
    _VbAdc.uv = uvs
    _vb_reset()
    return gl._bat._vbat()


def _vb_again(uvs):                      # the next measurement, 31 s on
    _VbAdc.uv = uvs
    _clock[0] += 31000
    return gl._bat._vbat()


_VB_STEADY = [806000 + (i % 3) * 1000 for i in range(32)]   # 3.95 V
_VB_SWING = [618000 + (i * 7187) % 223000 for i in range(32)]
_vb_m = sys.modules["machine"]
_vb_ctl = [lv for lv in _pin_levels if lv[0] == gl.HELTEC_VBAT_CTL]
_vb_m.ADC = _VbAdc
_vb_dw = gl._diag_write
try:
    vb_steady = _vb_read(_VB_STEADY)
    vb_rows = dict(gl._web_rows())
    vb_said = []
    gl._diag_write = vb_said.append
    gl._diag(_clock[0])
    gl._diag_write = _vb_dw
    _VbAdc.uv = [700000]                 # every read changes: 3.43 V
    _clock[0] += 29000
    vb_c29 = gl._bat._vbat()
    _clock[0] += 2000
    vb_c31 = gl._bat._vbat()
    vb_swing = _vb_read(_VB_SWING)
    vb_swing_bat = gl._bat._battery(*vb_swing)
    _vb_read(_VB_STEADY)
    vb_hy = [_vb_again(u) for u in (_VB_SWING, _VB_SWING, _VB_STEADY, _VB_STEADY)]
    vb_err0, vb_made0 = gl._bat._vb_err[0], len(_VbAdc.made)
    vb_said_e = []
    gl._diag_write = vb_said_e.append
    _VbAdc.fail = OSError(116)
    vb_e = [_vb_again(_VB_STEADY), _vb_again(_VB_STEADY)]
    _VbAdc.fail = None
    vb_e.append(_vb_again(_VB_STEADY))
    gl._diag_write = _vb_dw
    vb_errs, vb_remade = gl._bat._vb_err[0] - vb_err0, len(_VbAdc.made) - vb_made0
    vb_raised = []
    for e_ in (MemoryError(), TypeError("x")):
        _VbAdc.fail = e_
        try:
            _vb_again(_VB_STEADY)
            vb_raised.append(None)
        except Exception as x_:
            vb_raised.append(type(x_).__name__)
        except MemoryError:
            vb_raised.append("MemoryError")
    _VbAdc.fail = None
    vb_made = _VbAdc.made[0]
finally:
    del _vb_m.ADC
    _VbAdc.fail = None
    gl._diag_write = _vb_dw
vb_none = _vb_read([1])
vb_said0 = []
gl._diag_write = vb_said0.append
try:
    gl._diag(_clock[0])
finally:
    gl._diag_write = _vb_dw
vb_sweep = [gl._bat._vbat_pct(2.9 + i / 1000.0) for i in range(1401)]
_vb_reset()
check("VBAT: divider on at import; steady 0.807 V x4.9 = 3.95 V, 92 % (the cell's curve "
      "under load, the full discharge of 2026-11-28, 0 % at 3.00 V); cached 30 s; the charger's swing 'none, on USB'; "
      "one stray measurement kept out, the second turns it; a failed read counted, one "
      "diag line, the ADC made again, the values before kept for one, the second "
      "none; MemoryError and bugs go on; no ADC None, diag line "
      "unchanged",
      _vb_ctl and _vb_ctl[0][1] == 1
      and vb_made == (gl.HELTEC_VBAT, _VbAdc.ATTN_2_5DB)
      and vb_steady == (3.95, 0.01)
      and (vb_rows["vbat"], vb_rows["vbat_swing"], vb_rows["battery"], vb_rows["vbat_pct"])
      == (3.95, 0.01, "92 % (3.95 V)", 92) and vb_rows["vbat_err"] == 0
      and vb_c29 == (3.95, 0.01) and vb_c31 == (3.43, 0.0)
      and [gl._bat._vbat_pct(x) for x in (4.25, 4.19, 4.07, 3.80, 3.36, 3.30, 3.10, 3.00, 2.9)]
      == [100, 100, 99, 76, 9, 5, 1, 0, 0]
      and [gl._bat._vbat_pct(x) for x in gl.VBAT_OCV] == list(gl.VBAT_PCT)
      and all(a <= b for a, b in zip(vb_sweep, vb_sweep[1:])) and vb_sweep[0] == 0
      and vb_sweep[-1] == 100
      and len(vb_said) == 1 and vb_said[0].endswith(" vbat 3.95/0.01")
      and vb_swing[1] > gl.VBAT_SWING and vb_swing_bat == "none, on USB"
      and vb_hy[0] == (3.95, 0.01) and vb_hy[1] == vb_swing and vb_hy[2] == vb_swing
      and vb_hy[3] == (3.95, 0.01)
      and vb_e == [(3.95, 0.01), (None, None), (3.95, 0.01)] and vb_errs == 2 and vb_remade == 2
      and len([ln for ln in vb_said_e if ln.startswith("bug vbat OSError")]) == 1
      and vb_raised == ["MemoryError", "TypeError"]
      and vb_none == (None, None) and gl._bat._battery(*vb_none) is None
      and len(vb_said0) == 1 and " vbat " not in vb_said0[0]
      and '_guarded("vbat", _bat.vbat_tick, now)' in _vb_insp.getsource(gl._loop)
      and "_bat._tft_bat()" in _vb_insp.getsource(gl._tft_state)
      and gl._guard_mem.get("vbat") == [0, None],
      "%r %r %r %r %r %r %r %r %r %r %r %r" % (
          _vb_ctl[:1], vb_made, vb_steady, [vb_rows.get(k) for k in ("vbat", "vbat_swing", "battery", "vbat_pct", "vbat_err")],
          (vb_c29, vb_c31), vb_said, vb_swing, vb_hy, (vb_e, vb_errs, vb_remade, vb_said_e), vb_raised,
          vb_said0, gl._guard_mem.get("vbat")))

# VBAT-LEFT: about how long the battery lasts, from the samples vbat_tick
# takes once a minute (the last 30 min, VBAT_HIST): the least-squares slope
# carried down to 0 %, fitted once a sample, a minute at least. Nothing before
# 10 min of samples, on a flat or rising (charging) line, at 99 % and up, or
# without a battery; a jump of more than VBAT_JUMP_MV (on or off the
# charger) that holds a second sample starts the history again; +2 points
# of noise, or one sample off alone, does not.
gl._bat._vb_hist[:] = [(t, 80 - t / 120.0) for t in range(0, 1801, 60)]  # 0.5 %/min
vl_fit = gl._bat._vbat_fit()
vl_txt = [gl._bat._left_text(x) for x in (vl_fit, 2700, 59 * 60 + 40, 3 * 3600 + 4 * 60, 3570, 6900, 6840)]
vl_cases = []
for h_ in ([(t, 80 - t / 120.0) for t in range(0, 541, 60)],      # under 10 min
           [(t, 80) for t in range(0, 1801, 60)],                  # flat
           [(t, 60 + t / 300.0) for t in range(0, 1801, 60)],      # rising
           [(t, 102 - t / 600.0) for t in range(0, 1801, 60)],     # 99 %: the charger
           [(t, 10 - t / 180.0) for t in range(0, 1801, 60)],      # down to 0 %
           [(0, 80), (600, 70)]):                                  # two, 10 min apart
    gl._bat._vb_hist[:] = h_
    vl_cases.append(gl._bat._vbat_fit())
vl_bat = gl._bat._battery(3.95, 0.01, vl_fit)
vl_empty = gl._bat._battery(3.00, 0.01, 60)
_vl_now, _vl_left = gl._bat._vbat_now, gl._bat._vbat_left
try:
    gl._bat._vbat_now = lambda: 65
    vl_tft = []
    for x_ in (7800, 3600, 3570, 3569, 2700, 9000, 60, None):
        gl._bat._vbat_left = lambda x_=x_: x_
        vl_tft.append(gl._bat._tft_bat())
    gl._bat._vbat_now = lambda: None
    vl_tft.append(gl._bat._tft_bat())
    gl._bat._vbat_left = _vl_left
    # off the charger: 20 min at 100 %, the lift gone (95 %), then 1 % in 6 min:
    # the history starts at the first 95 % (leaving 99 % starts it at once, no
    # second sample as for a jump), the time left ~95 * 6 min once 10 min are in
    _vb_reset()
    seq = [100] * 20 + [95 - m // 6 for m in range(16)]
    vl_off = []
    for p_ in seq:
        gl._bat._vbat_now = lambda p_=p_: p_
        _clock[0] += 60000
        gl._bat.vbat_tick(_clock[0])
        vl_off.append(gl._bat._vbat_left())
    vl_off_hist = len(gl._bat._vb_hist)
    # noise: +2 and +5 points (16 and 40 mV here, under VBAT_JUMP_MV) keep
    # the history, one sample +8 (64 mV, the unplug's size) off alone too,
    # +8 twice starts it again
    _vb_reset()
    vl_noise = []
    for p_ in (50, 52, 57, 52, 60, 52, 60, 60):
        gl._bat._vbat_now = lambda p_=p_: p_
        _clock[0] += 60000
        gl._bat.vbat_tick(_clock[0])
        vl_noise.append(len(gl._bat._vb_hist))
finally:
    gl._bat._vbat_now, gl._bat._vbat_left = _vl_now, _vl_left
_vb_m.ADC = _VbAdc
try:
    _vb_reset()
    vl_seen = []
    for k_ in range(45):                 # 3.95 V down 10 mV a minute
        _VbAdc.uv = [int((3.95 - 0.01 * k_) / 4.9 * 1e6)]
        _clock[0] += 60000
        gl._bat.vbat_tick(_clock[0])
        gl._bat.vbat_tick(_clock[0] + 20)     # (the next loop: no second sample)
        vl_seen.append(len(gl._bat._vb_hist))
    vl_span = gl._bat._vb_hist[-1][0] - gl._bat._vb_hist[0][0]
    vl_cached = (gl._bat._vbat_left(), gl._bat._vbat_fit())
    vl_rows = dict(gl._web_rows())
    _VbAdc.uv = [int(4.05 / 4.9 * 1e6)]  # on the charger: up, twice
    _clock[0] += 60000
    gl._bat.vbat_tick(_clock[0])
    vl_charge1 = len(gl._bat._vb_hist)
    _clock[0] += 60000
    gl._bat.vbat_tick(_clock[0])
    vl_charge = (vl_charge1, len(gl._bat._vb_hist), gl._bat._vbat_left())
    _VbAdc.uv = [618000, 841000]         # no battery: the charger's swing, twice
    vl_none = []
    for _k in range(2):
        _clock[0] += 60000
        gl._bat.vbat_tick(_clock[0])
        vl_none.append(len(gl._bat._vb_hist))
    vl_none_left = gl._bat._vbat_left()
finally:
    del _vb_m.ADC
    _vb_reset()
check("VBAT-LEFT: 0.5 %/min from 65 % is ~2 h 10 min, rounded to 10 min from an hour; "
      "none under 10 min, flat, charging or at 99 %; a minute at least, two samples 10 min "
      "apart enough; the display's '2 óra' / '45 p'; one sample a minute, 31 kept, fitted "
      "once a sample; off the charger the history starts again (not half the time left); "
      "+2 and +5 points of noise kept, +8 twice and the charger and no battery start it again",
      vl_fit == 7800 and [x.replace(" ", " ") for x in vl_txt]
      == ["~2 h 10 min", "~45 min", "~1 h 00 min", "~3 h 00 min", "~1 h 00 min",
          "~2 h 00 min", "~1 h 50 min"]
      and " " not in "".join(vl_txt)
      and vl_cases == [None, None, None, None, 60, 4200]
      and vl_bat == "92 % (3.95 V), ~2 h 10 min left"
      and vl_empty == "0 % (3.00 V), ~1 min left"
      and vl_tft == [(65, "2 óra"), (65, "1 óra"), (65, "1 óra"), (65, "59 p"), (65, "45 p"),
                     (65, "3 óra"), (65, "1 p"), (65, None), None]
      and all(x is None for x in vl_off[:30]) and vl_off_hist == 16
      and vl_off[-1] is not None and abs(vl_off[-1] - 93 * 360) < 0.2 * 93 * 360
      and vl_noise == [1, 2, 3, 4, 4, 5, 5, 1]
      and vl_seen == list(range(1, 32)) + [31] * 14 and vl_span == 1800
      and vl_cached[0] == vl_cached[1] and vl_cached[0] is not None
      and vl_rows["vbat_left_s"] == vl_cached[0] and vl_rows["battery"].endswith(" left")
      and vl_charge == (31, 1, None) and vl_none == [2, 0] and vl_none_left is None,
      "%r %r %r %r %r %r %r %r %r %r %r %r %r" % (
          vl_fit, vl_txt, vl_cases, vl_bat, vl_empty, vl_tft, vl_off, vl_off_hist, vl_noise,
          vl_seen, (vl_span, vl_cached), [vl_rows.get(k) for k in ("vbat_left_s", "battery")],
          (vl_charge, vl_none, vl_none_left)))

# VBAT-TOPUP: on USB the charger topped the cell up, 4.11 -> 4.18 V (94 ->
# 99 % on Meshtastic's curve, 100 % all the way on the 2026-11-28 one: from
# 4.08 V up; under VBAT_JUMP_MV), and it settled back to 4.14 V over
# 30 min: read as a discharge, ~15 h left while it drew 0.13 %/h (the
# board's diag, 2026-11-23 05:30-07:02Z). No time left while a sample of
# the last 30 min is at 99 % and up; a discharge from the top gets one.
_vt_v = ([4.11] * 39 + [4.17, 4.18, 4.18, 4.16, 4.16, 4.15, 4.15, 4.15,
                         4.15, 4.16, 4.15, 4.15, 4.14, 4.14, 4.14, 4.15]
         + [4.14] * 5 + [4.15] + [4.14] * 3 + [4.15] + [4.14] * 9 + [4.15]
         + [4.14] * 18)
_vt_now = gl._bat._vbat_now
try:
    _vb_reset()
    vt_left = []
    for v_ in _vt_v:
        gl._bat._vbat_now = lambda v_=v_: gl._bat._vbat_pct(v_)
        _clock[0] += 60000
        gl._bat.vbat_tick(_clock[0])
        vt_left.append(gl._bat._vbat_left())
    _vb_reset()
    # a top-up that only VBAT_RISE_MV sees (made up: the measured one clamps at
    # 100 %): 3.94 V (91 %) up 10 mV a minute to 4.04 V (98 %), under
    # VBAT_JUMP_MV off the median and under 99 % all the way, then settling
    # back 0.75 mV a minute, read as a discharge without it (~22 h left with
    # no hold, simulated on the 2026-11-28 curve; it fires 6 samples up)
    _vt_lo = ([3.94] * 30 + [round(3.94 + 0.01 * k_, 3) for k_ in range(1, 11)]
              + [round(4.04 - 0.00075 * k_, 4) for k_ in range(1, 51)])
    vt_low = []
    vt_low_rise = []
    for v_ in _vt_lo:
        gl._bat._vbat_now = lambda v_=v_: gl._bat._vbat_pct(round(v_, 2))
        _clock[0] += 60000
        gl._bat.vbat_tick(_clock[0])
        vt_low.append(gl._bat._vbat_left())
        vt_low_rise.append(gl._bat._vb_rise[0])
    _vb_reset()
    vt_dis = []
    for p_ in [99] * 10 + [98 - m // 6 for m in range(50)]:
        gl._bat._vbat_now = lambda p_=p_: p_
        _clock[0] += 60000
        gl._bat.vbat_tick(_clock[0])
        vt_dis.append(gl._bat._vbat_left())
finally:
    gl._bat._vbat_now = _vt_now
    _vb_reset()
vt_first = next((i for i, x in enumerate(vt_dis) if x is not None), None)
check("VBAT-TOPUP: a charger's top-up on USB (to 100 %; or 91 -> 98 % 10 mV a "
      "minute, under VBAT_JUMP_MV and 99 %: VBAT_RISE_MV) and the settling after it "
      "give no time left; a "
      "discharge from 99 % on the battery gets one as before",
      len(_vt_v) == 93 and all(x is None for x in vt_left)
      and all(x is None for x in vt_low)
      and max(gl._bat._vbat_pct(round(v_, 2)) for v_ in _vt_lo) == 98
      and vt_low_rise[30] is None and vt_low_rise[-1] is not None
      and vt_first is not None and 10 <= vt_first <= 25
      and abs(vt_dis[-1] - 90 * 360) < 0.25 * 90 * 360,
      "%r / %r / %r %r" % ([x for x in vt_left if x is not None][:5],
                           [x for x in vt_low if x is not None][:5],
                           vt_first, vt_dis[-3:]))

# VBAT-CURVE: the discharge of 2026-11-25 (tests/vbat_discharge_2026-11-25.json,
# the board's diag, a line a minute: USB off at 11:54Z, 4.07 -> 4.01 V, 3.42 V
# at 15:03Z, on the charger at 15:04Z) through vbat_tick. VBAT_OCV is the full
# discharge of 2026-11-28 (VBAT-FULL); this one, cut short at 3.42 V, agrees:
# each minute's per cent is within 5 points of that table's time line (a
# steady draw from 4.01 V, 95.6 %, losing 100 % in 235.1 min), so the table
# holds for a run it was not made from. The table of 2026-11-25 put 0 % at
# 3.30 V; Meshtastic's resting table before it was up to 20 points off.
# Only the unplug starts the history again, on its own sample: 4.07 V at rest
# on USB is 99 % here, so 4.01 V (96 %) leaves the top at once (the old
# table's 95 -> 89 % was a jump, kept from the second sample on); the
# charger's one sample at the end is let go. The time left is known from 10
# min after the unplug on (simulated: 180 of 190 minutes).
with open(os.path.join(ROOT, "tests", "vbat_discharge_2026-11-25.json")) as f:
    _vc_rows = json.load(f)["rows"]
_vc_t = [int(r_[0][9:11]) * 60 + int(r_[0][11:13]) - (11 * 60 + 54) for r_ in _vc_rows]
_vc_saved = (gl.uptime_s, gl._bat._vbat_now)
_vc_up = [1000]
gl.uptime_s = lambda now=None: _vc_up[0]
_vc_off, _vc_resets, _vc_known = [], [], []
try:
    _vb_reset()
    for t_, r_ in zip(_vc_t, _vc_rows):
        _vc_up[0] = 100000 + 60 * t_
        gl._bat._vbat_now = lambda v_=r_[1]: gl._bat._vbat_pct(v_)
        n0_ = len(gl._bat._vb_hist)
        gl._bat.vbat_tick(0)
        if len(gl._bat._vb_hist) < n0_ or (n0_ > 1 and len(gl._bat._vb_hist) == 1):
            _vc_resets.append(t_)
        if 0 <= t_ <= 189:
            _vc_off.append(abs(gl._bat._vbat_pct(r_[1]) - (95.6 - 100 * t_ / 235.1)))
            if gl._bat._vbat_left() is not None:
                _vc_known.append(t_)
finally:
    gl.uptime_s, gl._bat._vbat_now = _vc_saved
    _vb_reset()
check("VBAT-CURVE: the measured discharge of 2026-11-25 reads in proportion to the "
      "time (within 5 points a minute), only the unplug starts the history again, "
      "the time left known from 10 min after it",
      len(_vc_rows) == 200 and len(_vc_off) == 190 and max(_vc_off) <= 5
      and _vc_resets == [0] and _vc_known and _vc_known[0] <= 10
      and len(_vc_known) == 190 - _vc_known[0],
      repr((len(_vc_rows), len(_vc_off), max(_vc_off) if _vc_off else None,
            _vc_resets, _vc_known[:1], len(_vc_known))))

# VBAT-FULL: the full discharge of 2026-11-28 (tests/vbat_discharge_2026-11-28.json:
# full on the charger at 14:00Z, the USB off at ~14:02Z, 4.08 V loaded, 3.00 V
# at 17:57Z, 2.83 V the last line at 17:59Z), what VBAT_OCV was made from
# (100 % at the unplug, 0 % at 3.00 V 235.1 min later, the per cent in
# proportion to the time): each minute within 6 points of that line (the
# rows are 12-min fits, the reading whole per cent). Leaving 99 % starts the
# history once, 5 min after the unplug, and never again (under VBAT_KNEE the
# cell's own fall of 40-100 mV a minute is no jump: read as one, the time
# left was gone in the last 5 min); the time left is known from 15 min on
# to the cutoff's sleep (above: its 2.93 V row the last the board runs, no
# time left on the 2.83 V one), within 25 % of what was left from 1 h to 200 min in (35 %
# from 30 min, where the surface charge still flattens the fit) and to
# 220 min, and from there to 3.00 V never more than 2.5 min over it. With one straight row
# under 10 % (3.38 -> 3.00 V) it stuck at ~18 min while 17 -> 4 were left:
# the knots at 5 and 2 % (3.30, 3.21 V) are the time line there
with open(os.path.join(ROOT, "tests", "vbat_discharge_2026-11-28.json")) as f:
    _vfl_rows = json.load(f)["rows"]
# The same day through what the board runs: each row's V read by the ADC
# (_VbAdc, held to the next row), _vbat, vbat_tick and the running cutoff
# (_vbat_cut: the real close over an empty track, the status line, the
# sleep), a tick a second (the cutoff's second measurement is VBAT_CUT_GAP
# s after a low one): asleep at the first reading under VBAT_CUTOFF held
# for VBAT_AGAIN measurements, 2.93 V at 17:58Z (3.00 V, VBAT_OCV's 0 %, is
# not under it), before the 2.83 V the brownout loop followed; the time
# left known to the last minute. At the board's noise (6.5 mV sigma a
# measurement, 2026-11-25) it may be the 3.00 V row, never one before it,
# never the 2.83 V one. The time-left checks below end where it slept
import random as _vfl_random
_vfl_s = [int(r_[0][9:11]) * 3600 + int(r_[0][11:13]) * 60 + int(r_[0][13:15])
          for r_ in _vfl_rows]


def _vfl_replay(rnd=None):
    """The rows a tick a second, rnd a random.Random for the noise. -> (the
    second of the day asleep at or None, the diag lines, the sleeps' ms,
    [(second, V, low count)] of each measurement, the time left at the last
    tick before the sleep)."""
    ev_ = []
    _deepsleeps[:] = []
    _vb_reset()
    gl._bat._vb_low[0] = 0
    if hasattr(gl._bat, "_vb_kept"):
        gl._bat._vb_kept[:] = [0, None]
        gl._bat._vb_chg[0] = None
    gl.log_reset()
    meas_, left_ = [], None
    t0_ = _clock[0] + 1000 - _vfl_s[0] * 1000
    try:
        for i_, r_ in enumerate(_vfl_rows):
            end_ = _vfl_s[i_ + 1] if i_ + 1 < len(_vfl_rows) else _vfl_s[i_] + 60
            for s_ in range(_vfl_s[i_], end_):
                v_ = r_[1] + (rnd.gauss(0, 0.0065) if rnd else 0)
                _VbAdc.uv = [int(v_ / gl.VBAT_DIV * 1e6 + 0.5)] * 32
                _clock[0] = t0_ + s_ * 1000
                at_ = gl._bat._vb[2]
                try:
                    gl._bat.vbat_tick(_clock[0])
                except SystemExit:
                    return s_, ev_, list(_deepsleeps), meas_, left_
                if gl._bat._vb[2] != at_:
                    meas_.append((s_, gl._bat._vb[0], gl._bat._vb_low[0]))
                left_ = gl._bat._vbat_left()
    finally:
        _vb_reset()
        gl._bat._vb_low[0] = 0
        gl.log_reset()
    return None, ev_, list(_deepsleeps), meas_, left_
