"""WiFi: up to three networks (home first), the connect state machine
(wifi_tick: one status poll a loop), the scans, roaming home, the home
APs and positions learned, the radio off and its backoff, the keep-alive
pulses, at_home(). Frozen with the logger; split out of gps_logger.py,
which calls it as _wf.<name> and binds L.

What it uses of the logger (its settings, .env helpers, log and diag, the
clock, network, the stays, the upload and OTA state) it reads through L,
the logger module, at call time: a test that sets gl.WIFI_SLEEP or
gl.network sets it here too, and each copy of the logger a test loads
binds its own. Its own names (wifi, wifi_tick, ...) are patched on
gl._wf (tests: the logger calls them through it). The .env settings it
parses (MIN_MOVE, PB_KEEPALIVE, HOME_HEARTBEAT, DEVICE_ID, HOSTNAME,
CPU_MHZ*) stay the logger's: it sets them as L.<name>."""

L = None                                 # the logger module (gps_logger binds it)


def _open(path, mode):
    """open(), or the logger's own one where a test set it (gl.open)."""
    return getattr(L, "open", open)(path, mode)

def _ssid_b(n):
    """The original SSID bytes, unlike the potentially ambiguous display name."""
    raw = n.get("raw")
    return raw if raw is not None else n["ssid"].encode()

def _network_key():
    """The raw SSID key used for network-scoped state."""
    key = wifi.get("ssid_key")
    ssid = wifi.get("ssid")
    if ssid is not None:
        matches = []
        for net in wifi.get("nets", []):
            if net["ssid"] == ssid:
                matches.append(_ssid_b(net))
        if len(matches) == 1:
            return matches[0]
        if key is not None and key in matches:
            return key
    if isinstance(ssid, bytes):
        return ssid
    if key is not None and ssid:
        for encoding in ("utf-8", "latin-1"):
            try:
                if key.decode(encoding) == ssid:
                    return key
            except (AttributeError, UnicodeDecodeError):
                pass
    return ssid if ssid else b""

wifi = {}

def wifi_reset():
    wifi.clear()
    wifi.update(wlan=None, ssid=None, ssid_key=None, nets=[], failed={},
                state="off", ip=None, rssi=None, home=False, web=False,
                backoff=L.WIFI_RETRY, last_check=L._stamp(),
                cand=[], cand_i=0, try_at=None,
                roam_at=L._stamp(), prev_status=None,
                roam_backoff=L.ROAM_CHECK, moved_at=None, roaming=False,
                retried=False, idle_at=L._stamp(), sleep_home=False,
                lost_at=None, fails=0, diag_at={}, diag_more={}, empty=0,
                pb_at=L.time.ticks_ms(), pb_scans=0, pb_empty=0, hr_empty=0,
                wake=False, wake_at=None,
                blank_rssi=None, blank_bssid=None, blank_bad=[],
                blank_ours=False, home_aps=[], home_miss={}, learn=False,
                home_pos=[],
                hid_wait=L.ROAM_CHECK, hid_at=None, blank_any=False,
                rounds=0, hh=None,
                seen_at=None, seen_wait=L.SEEN_WAIT,
                # the link is down since boot (a board booting faster than
                # the router): _web_search counts from here, as after a
                # drop (lost); down_ssid None: any home network may come up
                down_at=L._stamp(), down_home=True, down_rssi=None,
                down_ssid=None)

def _rssi(w):
    try:
        return w.status("rssi")
    except (OSError, ValueError, RuntimeError):
        return None

def _wifi_diag(kind, line):
    """A WiFi event in the diag log (a drop and why the reconnects failed
    were only on the console): one line of a kind per WIFI_DIAG_GAP, the
    ones in between counted into the next."""
    at, more = wifi["diag_at"], wifi["diag_more"]
    if L._recent_s(at.get(kind), L.WIFI_DIAG_GAP // 1000):
        more[kind] = more.get(kind, 0) + 1
        return
    n = more.pop(kind, 0)
    at[kind] = L._stamp()
    L._diag_write(line + (" (+%d more)" % n if n else ""))

def _mark_failed(key, why=""):
    net = _net(key)
    ssid = net.get("ssid", key)
    wifi["failed"][key] = L._stamp()
    wifi["fails"] = wifi["fails"] + 1
    print("wifi fail", ssid, why)
    _wifi_diag("fail", "wifi fail %s %s" % (ssid, why))
    if wifi["roaming"] and net.get("home"):
        if not net.get("hidden"):
            b = wifi["roam_backoff"]
            wifi["roam_backoff"] = min(max(b * 2, L.ROAM_CHECK), L.ROAM_BACKOFF_MAX)
        else:
            # Hidden home: roam_backoff stays (it would delay a visible
            # home switch); hidden tries get their own growing hold, so
            # many neighbours' empty-SSID APs do not drop the hotspot every
            # ROAM_CHECK. That AP is skipped for BLANK_BAD_HOLD (it may be
            # ours, briefly unreachable: not until reboot). A learned BSSID
            # of ours never is: one failed try shut our own router out for
            # an hour (hid_wait throttles the tries already).
            b = wifi["hid_wait"]
            wifi["hid_wait"] = min(max(b * 2, L.ROAM_CHECK), L.ROAM_BACKOFF_MAX)
            wifi["hid_at"] = L._stamp()
            b = wifi["blank_bssid"]
            if (b is not None and b not in wifi["home_aps"]
                    and not _blank_bad(b)):
                bad = [x for x in wifi["blank_bad"]
                       if L._age_s(x[1]) < L.BLANK_BAD_HOLD // 1000]
                bad.append((b, L._stamp()))
                wifi["blank_bad"] = bad[-4:]
        wifi["roaming"] = False

def _blank_bad(bssid):
    """A hidden-home try on this empty-SSID AP failed within BLANK_BAD_HOLD."""
    for b, t in wifi["blank_bad"]:
        if b == bssid and L._age_s(t) < L.BLANK_BAD_HOLD // 1000:
            return True
    return False

def _scan_empty(aps, k="empty"):
    """An empty scan that counts as failed. v1.29 returns [] both when
    esp_wifi_scan_start fails and when no AP is around: the first empty one
    after a non-empty scan is taken as failed (the round then tries every
    network); the next ones in a row are a place without APs (every
    network only each UNLISTED_EVERY rounds again, and an away stay counts
    them as missed APs). The keep-alive scans count in their own k
    ("pb_empty"): one empty pulse made a round's own first empty scan the
    second, and that round tried nothing."""
    if aps:
        wifi[k] = 0
        return False
    n = wifi[k] = wifi[k] + 1
    return n == 1

def _scan_known(w, fx=None, lim=None, k="empty"):
    """Visible known nets, strongest BSSID per SSID, or None if scan fails.
    Hidden APs are listed with an empty SSID; the strongest blank RSSI is
    a hint that *some* hidden AP is nearby (not necessarily ours). One of
    the hidden home's learned BSSIDs (_learn_home) at >= ROAM_MIN_RSSI is
    taken first (blank_ours); else the strongest blank AP stays weak
    evidence (a mesh node not learned yet): enough for the candidate order
    and a roam, not for "home in range" or the keep-alive wake. A blank AP
    whose hidden-home try failed lately (blank_bad) is skipped. A
    MemoryError after the scan (the stay check, the copies below) is a
    failed scan too: it escaped wifi_tick and reset the board. The UART is
    read first and again after it (~2 s; the 8 KB buffer holds ~3.5 s, and
    the connect or the clear that follows can take 500 ms more), and the
    scan counts as a keep-alive pulse (pb_at): a round that found nothing
    was followed by a pulse's scan in the same pass, ~4 s with no read,
    more than the UART buffer holds. lim: the RSSI a learned BSSID of the
    hidden home needs to be taken first (home_in_range's bar; default
    ROAM_MIN_RSSI). k: the empty-scan count it goes in (home_in_range's
    own, as the pulses': its empty scan made the next round's the second,
    and that round tried nothing)."""
    L._rcv.read_uart()
    try:
        aps = w.scan()
    except L.SCAN_ERR:
        aps = None
    L._rcv.read_uart()
    wifi["pb_at"] = L.time.ticks_ms()
    if aps is not None and not _scan_empty(aps, k):
        try:
            return _scan_found(aps, fx, lim)
        except MemoryError:
            L.gc.collect()
    wifi["blank_rssi"] = None
    wifi["blank_bssid"] = None
    wifi["blank_ours"] = False
    wifi["blank_any"] = False
    return None

def _scan_found(aps, fx=None, lim=None):
    """_scan_known's list from a good scan (aps)."""
    if lim is None:
        lim = L.ROAM_MIN_RSSI
    by = {}
    for n in wifi["nets"]:
        by[_ssid_b(n)] = n
    mine = wifi["home_aps"]
    L._stay_scan(aps, fx)
    _home_seen(aps)
    best = {}
    blank_rssi, blank_bssid = None, None
    own_rssi, own_bssid = None, None
    wifi["blank_any"] = False
    for rec in aps:
        # SSIDs compared as bytes: a neighbour's Latin-1 or cut-off UTF-8
        # SSID raised UnicodeError on decode() and crashed the logger
        ssid = rec[0]
        rssi = rec[3]
        bssid = rec[1]
        if not ssid:
            wifi["blank_any"] = True     # some hidden AP is around
            if _blank_bad(bssid):
                continue                 # its hidden-home try failed
            if bssid in mine:
                if own_rssi is None or rssi > own_rssi:
                    own_rssi, own_bssid = rssi, bssid
            if blank_rssi is None or rssi > blank_rssi:
                blank_rssi, blank_bssid = rssi, bssid
            continue
        if ssid not in by:
            continue
        prev = best.get(ssid)
        if prev is None or rssi > prev[0]:
            best[ssid] = (rssi, bssid, by[ssid])
    if own_rssi is not None and own_rssi >= lim:
        blank_rssi, blank_bssid = own_rssi, own_bssid
    wifi["blank_rssi"] = blank_rssi
    wifi["blank_bssid"] = blank_bssid
    wifi["blank_ours"] = blank_bssid is not None and blank_bssid in mine
    found = []
    items = list(best.values())
    items.sort(key=lambda x: -x[0])
    for rssi, bssid, net in items:
        n = dict(net)
        n["bssid"] = bssid
        n["rssi"] = rssi
        found.append(n)
    return found

def home_in_range(fx=None):
    """True while a home network is in range (>= ROAM_MIN_RSSI): the RSSI
    of the connected home network, else a scan (~2 s, the radio turned on
    for it and off again when it slept). None when that cannot be told
    (no home network configured, a connect in progress, scan failed).
    On the home link the bar is SEEN_MIN_RSSI: ROAM_MIN_RSSI is for
    jumping to a weak AP; associated at -78 dBm the board is at home, and
    that False let a multipath jump end the home stay (_home_veto). The
    same bar holds for the scan while the radio sleeps after the home link
    (sleep_home): a home AP at -78 dBm was in range connected, out of it
    asleep, and the veto let the drift go out (WEB=0 sleeps at home)."""
    w = wifi["wlan"]
    if w is None or not _has_home():
        return None
    state = wifi["state"]
    lim = L.ROAM_MIN_RSSI
    if state != "connected" and wifi.get("sleep_home"):
        lim = L.SEEN_MIN_RSSI
    if state == "connected" and wifi["home"]:
        lim = L.SEEN_MIN_RSSI
        r = _rssi(w)
        if r is not None:
            return r >= lim
        # unknown RSSI: a scan tells (it works while connected)
    if state not in ("connected", "sleep", "not found", "offline"):
        return None
    off = state != "connected"
    try:
        if off:
            w.active(True)
        found = _scan_known(w, fx, lim, "hr_empty")
    except L.SCAN_ERR:
        found = None
    finally:
        if off:
            try:
                w.active(False)
            except L.WLAN_ERR:
                pass
    if found is None:
        return None
    for n in found:
        if n.get("home") and n.get("rssi", -100) >= lim:
            return True
    return bool(_blank_home_ok(True, lim))    # (a hidden home: the same bar)

def _home_veto(now, sl, fx=None):
    """A departure from a home stay while the home WiFi is still in range
    is a GPS jump, not a departure (measured: a 194 m multipath jump ended a
    home stay and uploaded 80 drift points). After a veto, departures wait
    STILL_HOME_HOLD before the next check."""
    if L._recent_s(sl.get("veto_at"), L.STILL_HOME_HOLD // 1000):
        return True
    if home_in_range(fx):
        sl["veto_at"] = L._stamp()
        L._say("stay kept: home in range")
        return True
    return False

def _has_home():
    """Any home network configured (cached per nets list: wifi_tick asks
    every loop pass)."""
    nets = wifi["nets"]
    c = wifi["hh"]
    if c is None or c[0] is not nets:
        c = wifi["hh"] = (nets, any(n.get("home") for n in nets))
    return c[1]

def _blank_home_ok(strict=False, lim=None):
    """True if a hidden home is configured and a strong empty-SSID AP (at
    lim, ROAM_MIN_RSSI by default) was seen. strict ("home in range"): once
    BSSIDs are learned, only one of them counts (_scan_known); else any
    strong blank AP does."""
    r = wifi["blank_rssi"]
    if r is None or r < (L.ROAM_MIN_RSSI if lim is None else lim):
        return False
    if _blank_bad(wifi["blank_bssid"]):
        return False                     # a hidden-home try there failed
    if strict and wifi["home_aps"] and not wifi["blank_ours"]:
        return False                     # a stranger's (or unlearned) AP
    for n in wifi["nets"]:
        if n.get("home") and n.get("hidden"):
            return True
    return False

def _learn_home(w):
    """Connected to the hidden home: note its BSSID, so a neighbour's
    empty-SSID AP no longer counts as home in range (_scan_known). v1.29
    has no config("bssid") getter: so a scan while connected, and a
    record carrying the hidden SSID (if the IDF names the AP it is on) or
    else the one blank AP on the link's channel within LEARN_RSSI dB of its
    RSSI is ours. Several such blank APs (or none): nothing learned.
    Only on the hidden home itself: a drop before this tick and a hotspot
    connect learned a neighbour's blank AP. A learned BSSID that is not the
    link for HOME_AP_MISS connects, or that the scan shows with another
    SSID, is dropped, so a wrong one does not stick. The list is kept in
    HOME_APS_FILE when it changes."""
    wifi["learn"] = False
    key = wifi["ssid_key"]
    if not (wifi["home"] and _net(key).get("hidden")):
        return
    me = key
    try:
        found = []
        other = []                       # BSSIDs of visible networks
        try:
            ch = w.config("channel")
        except (OSError, ValueError, TypeError, RuntimeError):
            ch = None
        r = _rssi(w)
        L.feed()
        L._rcv.read_uart()
        try:
            aps = w.scan()
        except L.SCAN_ERR:
            return
        L.feed()
        one, many = None, False
        for rec in aps:
            raw = rec[0]
            if raw:
                if raw == me:
                    found.append(rec[1])  # named by the IDF: ours
                else:
                    other.append(rec[1])
                continue
            if ch is not None and rec[2] != ch:
                continue
            if r is not None and abs(rec[3] - r) > L.LEARN_RSSI:
                continue
            many = one is not None
            one = rec[1]
        if not found and one is not None and not many:
            found.append(one)
        if not found:
            return                       # cannot tell: nothing changes
        aps = wifi["home_aps"]
        miss = wifi["home_miss"]
        old = list(aps)
        for x in old:
            if x not in found:
                miss[x] = miss.get(x, 0) + 1
        for x in reversed(found):
            miss.pop(x, None)
            if x in aps:
                aps.remove(x)
            else:
                print("wifi home ap learned")
            aps.insert(0, x)
        keep = [x for x in aps if miss.get(x, 0) < L.HOME_AP_MISS
                and x not in other][:L.HOME_AP_MAX]
        for x in aps:
            if x not in keep:
                miss.pop(x, None)
        aps[:] = keep
        if aps != old:
            _home_aps_save()
    except MemoryError:
        # the scan's list, the bytes() copies, the save: at ~15 KB free
        # after a dense scan this escaped wifi_tick and reset the board;
        # nothing is learned this time (learn stays cleared)
        L.gc.collect()

def _list_load(path, cap, parse, ro, tag):
    """Up to cap items of path, one a line (parse: the item, or None, or a
    ValueError: a line that is none is skipped, as a missing or damaged
    file is no error; one twice is kept once). A file that cannot be read
    (EIO) sets ro[0] (_list_save then keeps it this boot) and says so once.
    The hidden home's BSSIDs and the home positions read so."""
    out = []
    ro[0] = False
    if not path:
        return out
    try:
        f = _open(path, "rb")
    except OSError as e:
        if not L._enoent(e):
            _list_unread(ro, tag, e)
        return out
    try:
        for _ in range(4 * cap):         # bounded, garbage lines too
            line = f.readline(100)
            if not line:
                break
            try:
                x = parse(line)
            except ValueError:
                continue                 # (none: UnicodeError too)
            if x is not None and x not in out:
                out.append(x)
                if len(out) >= cap:
                    break
    except OSError as e:
        _list_unread(ro, tag, e)
    except ValueError:
        pass
    finally:
        f.close()
    return out

def _list_unread(ro, tag, e):
    ro[0] = True
    L._bug_once("bug %s not read %s: kept as it is this boot" % (tag, repr(e)[:50]),
              (tag + " read", type(e)))

def _list_save(path, items, fmt, ro, tag):
    """path rewritten with items, fmt(item) the bytes of one's line (a few
    bytes, only when they changed); not into the flash reserve the tracks
    keep (MIN_FREE), not over a file not read whole (ro). Never raises.
    Written to a .tmp and renamed over: a write error or a power cut in a
    "wb" over the file left it empty, the hidden home's BSSIDs gone after
    the next boot."""
    if not path or ro[0]:
        return
    tmp = path + ".tmp"
    try:
        room = L.free()
        if room is not None and room < L.MIN_FREE:
            return
        f = _open(tmp, "wb")
        try:
            for x in items:
                f.write(fmt(x))
        finally:
            f.close()
        L.os.rename(tmp, path)
    except (OSError, TypeError, ValueError, MemoryError) as e:
        print(tag, repr(e))              # (MemoryError: the format, open())
        L._rm(tmp)
        if isinstance(e, OSError):       # (no RAM: no diag line either)
            L._bug_once("bug %s not saved %s" % (tag, repr(e)[:50]),
                      (tag, type(e)))

def _home_ap_parse(line):
    b = L.binascii.unhexlify(line.strip())
    return b if len(b) == 6 else None

def _home_aps_load():
    """The hidden home's BSSIDs learned before the reboot: the keep-alive
    wake and "home in range" know it before it connected once. One that
    cannot be read (EIO) is not saved over this boot (_home_aps_ro): the
    next learnt BSSID wrote the part read as the whole list, the mesh's
    other APs gone for good."""
    wifi["home_aps"] = _list_load(L.HOME_APS_FILE, L.HOME_AP_MAX, _home_ap_parse,
                                  _home_aps_ro, "home aps")

_home_aps_ro = [False]                   # HOME_APS_FILE not read whole: kept

def _home_aps_save():
    """HOME_APS_FILE rewritten (only when the list changed), hex lines."""
    _list_save(L.HOME_APS_FILE, wifi["home_aps"],
               lambda b: L.binascii.hexlify(b) + b"\n", _home_aps_ro, "home aps")

def _home_pos_m(a, ssid):
    """Metres from a to the nearest home position learned on the home
    network ssid, or None when none is known there (a new board, a place
    never reached with a fix on its network, HOME_POS_FILE lost). Another
    home network's are no answer: a second home 5.5 km away, its own never
    learned, ended every stay its fix was lost going in to (5.5 km from
    the one learned)."""
    if ssid is None:
        return None
    m = None
    for p in wifi["home_pos"]:
        if p[2] == ssid:
            d = L._dist(p[0], p[1], a[0], a[1])
            if m is None or d < m:
                m = d
    return m

def _home_pos_learn(sl):
    """A home stay on the home link whose anchor fixes proved (its start,
    or a usable fix within STILL_NEAR of it): the anchor is where that
    home network (its SSID) is, once a stay. One of its network within
    HOME_POS_NEAR of a known position is that one, which goes first; a new
    one goes first, the oldest past HOME_POS_MAX dropped. HOME_POS_FILE is
    rewritten when the order changed, so the one first is the one last
    proven across a reboot too (kept in RAM only, the home in use fell
    out at a reboot and one new place after it). What _still_beat's flip
    without a fix is checked against."""
    s = wifi["ssid_key"]
    if s is None:
        return
    sl["hp"] = True
    a = sl["anchor"]
    hp = wifi["home_pos"]
    for i in range(len(hp)):
        p = hp[i]
        if p[2] == s and L._dist(p[0], p[1], a[0], a[1]) <= L.HOME_POS_NEAR:
            if i:
                hp.insert(0, hp.pop(i))
                _home_pos_save()
            return
    hp.insert(0, (a[0], a[1], s))
    del hp[L.HOME_POS_MAX:]
    print("stay home position learned")
    _home_pos_save()

def _home_pos_parse(line):
    """Read "lat lon ssid": hex SSID bytes with a ':' prefix for non-ASCII."""
    x = line.split()
    if not 2 <= len(x) <= 3:
        return None
    field = x[2] if len(x) == 3 else b""
    marked = field.startswith(b":")
    ssid = L.binascii.unhexlify(field[1:] if marked else field)
    if not marked and any(c >= 128 for c in ssid):
        # Older firmware wrote the display name. A non-ASCII Latin-1
        # spelling could have come from different bytes (also if the old
        # profile is no longer configured). Relearn it on a proven link.
        if all(ord(c) <= 255 for c in ssid.decode()):
            return None
    p = (float(x[0].decode()), float(x[1].decode()), ssid)
    return p if -90 <= p[0] <= 90 and -180 <= p[1] <= 180 else None

def _home_pos_line(p):
    ssid = p[2]
    marker = b":" if any(c >= 128 for c in ssid) else b""
    return b"%.6f %.6f " % (p[0], p[1]) + marker + L.binascii.hexlify(ssid) + b"\n"

def _home_pos_load():
    """The home positions learned before the reboot (_home_pos_ro, as the
    BSSIDs)."""
    wifi["home_pos"] = _list_load(L.HOME_POS_FILE, L.HOME_POS_MAX, _home_pos_parse,
                                  _home_pos_ro, "home pos")

_home_pos_ro = [False]                   # HOME_POS_FILE not read whole: kept

def _home_pos_save():
    """HOME_POS_FILE rewritten (a few bytes, a new position or a new
    order), as HOME_APS_FILE."""
    _list_save(L.HOME_POS_FILE, wifi["home_pos"],
               _home_pos_line,
               _home_pos_ro, "home pos")

def _hidden_home_target(now, arrival=False):
    """Hidden home when a strong empty-SSID AP was seen.
    Always bssid=None so the IDF probes by SSID (never pin to the
    strongest blank AP — that may be a neighbour). A stop after driving
    must not treat an unverified blank AP as home."""
    if arrival:
        return None
    if not _blank_home_ok():
        return None
    if L._recent_s(wifi["hid_at"], wifi["hid_wait"] // 1000):
        return None                      # a hidden-home roam failed lately
    for n in wifi["nets"]:
        if (n.get("home") and n.get("hidden")
                and _ssid_b(n) != wifi["ssid_key"]
                and not L._recent_s(wifi["failed"].get(_ssid_b(n)), L.FAIL_HOLD // 1000)):
            target = dict(n)
            target["bssid"] = None
            return target
    return None

def _candidate_order(w):
    """Visible strongest first (deduped), then unscanned nets in config
    order: all of them when the scan failed, else only hidden ones (a scan
    never lists them by name) and, every UNLISTED_EVERY rounds (the first
    one too), the rest (a scan can miss an AP). A hidden network still
    beacons with an empty SSID: a good scan without any blank AP leaves
    it for that Nth round too. Each try of a network that is not there
    costs CONNECT_TIMEOUT with the radio on."""
    scanned = _scan_known(w)
    rounds = wifi["rounds"]
    wifi["rounds"] = rounds + 1
    if scanned is None:
        cands = [dict(n) for n in wifi["nets"]]
    else:
        seen = set(_ssid_b(n) for n in scanned)
        every = rounds % L.UNLISTED_EVERY == 0
        blank = wifi["blank_any"]
        cands = scanned + [dict(n) for n in wifi["nets"]
                           if _ssid_b(n) not in seen
                           and (every or (blank and n.get("hidden")))]
    if _blank_home_ok() and wifi["blank_ours"]:
        # a hidden home behind one of its learned BSSIDs gets the scan's
        # RSSI, so a failed first association is retried at once
        # (_wifi_failed); a stranger's blank AP is no reason for 2 x 12 s
        for n in cands:
            if n.get("home") and n.get("hidden") and n.get("rssi") is None:
                n["rssi"] = wifi["blank_rssi"]
    good, bad = [], []
    failed = wifi["failed"]
    for n in cands:
        (bad if L._recent_s(failed.get(_ssid_b(n)), L.FAIL_HOLD // 1000)
         else good).append(n)

    def _home_first(rows):
        homes, rest = [], []
        blank = _blank_home_ok()
        for n in rows:
            rssi = n.get("rssi")
            if n.get("home") and rssi is not None and rssi >= L.ROAM_MIN_RSSI:
                homes.append(n)
            elif n.get("home") and n.get("hidden") and blank:
                homes.append(n)
            else:
                rest.append(n)
        return homes + rest

    return _home_first(good) + _home_first(bad)

def _wifi_clear(w):
    """Drop the last association so the next status() is not a stale reason."""
    try:
        w.disconnect()
    except L.WLAN_ERR:
        pass
    try:
        w.active(False)
        w.active(True)
        L.network.hostname(L.HOSTNAME)
    except L.WLAN_ERR:
        pass
    t0 = L.time.ticks_ms()
    while L.time.ticks_diff(L.time.ticks_ms(), t0) < L.CLEAR_WAIT:
        L.feed()
        try:
            s = w.status()
        except L.WLAN_ERR:
            break
        if s == L.network.STAT_IDLE or s == L.network.STAT_CONNECTING:
            break
        L.time.sleep_ms(50)

def _wifi_ip(w, net):
    """Apply this network's static IP, or DHCP. Once any network has a
    static IP, a DHCP network always asks for DHCP: the interface may keep
    a static address from before (a soft reset too)."""
    cfg = net.get("ip")
    try:
        if cfg:
            w.ifconfig(cfg)
        elif any(n.get("ip") for n in wifi["nets"]):
            w.ifconfig("dhcp")
    except (OSError, ValueError, TypeError, RuntimeError) as e:
        print("wifi ip", repr(e))

def _wifi_connect(w, net):
    wifi["ssid"] = net["ssid"]          # (the password stays in nets only)
    wifi["ssid_key"] = _ssid_b(net)
    wifi["home"] = bool(net.get("home"))
    wifi["web"] = False
    wifi["state"] = "connecting"
    wifi["try_at"] = L.time.ticks_ms()
    wifi["learn"] = False                # only a hidden-home GOT_IP sets it
    print("wifi try", net["ssid"])
    _wifi_clear(w)
    # the reason left after the clear (v1.29 keeps a disconnect reason until
    # GOT_IP): taken before it, the previous SSID's 201/202 masked a real
    # failure of this try with the same code for the whole CONNECT_TIMEOUT
    try:
        wifi["prev_status"] = w.status()
    except L.WLAN_ERR:
        wifi["prev_status"] = None
    _wifi_ip(w, net)
    try:
        w.connect(net.get("raw", net["ssid"]), net["pw"], bssid=net.get("bssid"))
    except L.WLAN_ERR as e:
        _mark_failed(wifi["ssid_key"], "connect %r" % (e,))
        return _wifi_next(w)
    return True

def _net(key):
    """The profile with this SSID identity ({}: none)."""
    for n in wifi["nets"]:
        if _ssid_b(n) == key:
            return n
    return {}

def _net_web(ssid):
    return bool(_net(ssid).get("web"))

def _has_web():
    """Any network with SSIDn_WEB=1 configured."""
    return any(n.get("web") for n in wifi["nets"])

def _web_link():
    """The page is served on the link that is up: home, a network with
    SSIDn_WEB=1 (not home for anything else), or any with WEB_AWAY."""
    return bool(wifi["home"] or L.WEB_AWAY or wifi["web"])

def _wifi_got_ip(w):
    # "connected" last: what raised on the way (a MemoryError formatting the
    # diag line) is done again on the next wifi_tick, not skipped for good
    # (the upload left in the other network's backoff, failed kept)
    try:
        wifi["ip"] = w.ifconfig()[0]
    except L.WLAN_ERR:
        wifi["ip"] = None
    bad = L._dns_bad.get(_network_key())  # a new IP: its resolver asked again
    if bad is not None and bad[1] != wifi["ip"]:   # (a reconnect with the
        L._dns_bad.pop(_network_key(), None)        # same one: not, a flaky
                                                   # link blocked 7 s each)
    wifi["rssi"] = _rssi(w)
    net = _net(wifi["ssid_key"])
    wifi["home"] = bool(net.get("home"))
    wifi["web"] = bool(net.get("web"))
    wifi["down_at"] = None
    lost = wifi["lost_at"]
    if lost is not None:
        try:
            _wifi_diag("back", "wifi back %s after %s, %d failed tries, rssi %s"
                       % (wifi["ssid"] or "", L._hms(L._age_s(lost)),
                          wifi["fails"], wifi["rssi"]))
        except MemoryError:
            pass                         # (only the diag line)
        wifi["lost_at"] = None
    wifi["learn"] = False
    if wifi["home"] and net.get("hidden"):
        # our hidden home answered: no blank AP stays blamed for an
        # earlier failed try, hidden roams are due again, and its BSSID is
        # learned on the next wifi_tick (_learn_home)
        wifi["blank_bad"] = []
        wifi["hid_wait"] = L.ROAM_CHECK
        wifi["hid_at"] = None
        wifi["learn"] = True
    wifi["sleep_home"] = False
    wifi["idle_at"] = L._stamp()
    wifi["failed"].pop(wifi["ssid_key"], None)
    wifi["backoff"] = L.WIFI_RETRY
    wifi["roam_at"] = L._stamp()
    wifi["roaming"] = False
    wifi["seen_wait"] = L.SEEN_WAIT
    if wifi["home"]:
        wifi["roam_backoff"] = L.ROAM_CHECK
    L._up_net_new(_network_key())
    if L._ntp[0] is None:
        # no answer yet: a backoff grown on a network without internet
        # does not carry over to this one (up to an hour of "--:--")
        L._ntp[1], L._ntp[2] = None, L.NTP_RETRY // 2
    elif L._ntp_net[0] != _network_key():
        # another network: asked again (an answer taken on a foreign one
        # may be a lie; the newer one corrects the board clock, _rtc_sync)
        L._ntp[1], L._ntp[2] = None, L.NTP_RETRY // 2
    wifi["state"] = "connected"
    print("wifi ok", wifi["ssid"] or "")
    return True

def _wifi_failed(w, s, elapsed):
    """This attempt failed with raw status s. A candidate the scan showed at
    >= ROAM_MIN_RSSI gets one immediate retry in the same round: on the
    ESP32-C6 (MicroPython 1.29) the first association after a cold boot
    often fails after ~7.5 s with 202 (STAT_WRONG_PASSWORD) although the
    password is right, and the retry connects within ~1 s. Anything else is
    demoted for FAIL_HOLD and the round moves on."""
    ssid = wifi["ssid"]
    why = "status %s after %d ms" % (s, elapsed)
    cands = wifi["cand"]
    i = wifi["cand_i"]
    net = cands[i] if i < len(cands) else None
    rssi = net.get("rssi") if net else None
    # 202 (STAT_WRONG_PASSWORD, also v1.29's CONNECTION_FAIL) on a network
    # the scan saw is retried at any RSSI: the board's home AP reads -65 to
    # -75 dBm, a dip under ROAM_MIN_RSSI skipped the retry the 202 quirk
    # needs, and the reconnect after a drop failed round after round
    quirk = s == getattr(L.network, "STAT_WRONG_PASSWORD", 202)
    if (net is not None and _ssid_b(net) == wifi["ssid_key"] and not wifi["retried"]
            and rssi is not None and (quirk or rssi >= L.ROAM_MIN_RSSI)):
        wifi["retried"] = True
        print("wifi retry", ssid, why)
        return _wifi_connect(w, net)
    _mark_failed(wifi["ssid_key"], why)
    return _wifi_next(w)

def _wifi_next(w):
    i = wifi["cand_i"] + 1
    wifi["cand_i"] = i
    wifi["retried"] = False
    cands = wifi["cand"]
    if i < len(cands):
        return _wifi_connect(w, cands[i])
    # a roam is over: status() raising during it (no _mark_failed) left
    # roaming set, and a later hidden-home failure was taken for a roam
    wifi["roaming"] = False
    _wifi_round_failed(w)
    return False

def _wifi_round_failed(w):
    """No network in this round. With points to upload, search on with the
    usual growing backoff (15 s to 10 min) until one connects, the radio
    off between rounds (_wifi_begin_round turns it on); with nothing to
    upload, sleep (not yet while _web_search)."""
    now = L.time.ticks_ms()
    if _nothing_to_send() and not _web_search(now) and not _ota_wants_radio():
        _wifi_off(w, "sleep")
        return
    _radio_off(w)
    wifi["state"] = "not found"
    wifi["home"] = False
    wifi["backoff"] = min(max(wifi["backoff"] * 2, L.WIFI_RETRY), L.WIFI_BACKOFF_MAX)
    wifi["last_check"] = L._stamp()

def _web_search(now):
    """The status page is on (at home, or WEB_AWAY) and no keep-alive scan
    can see the dropped network come back (_home_seen): a failed round
    keeps searching with the "not found" backoff for WEB_SEARCH after the
    link went down (down_at: boot, lost, a roam), instead of sleeping
    WIFI_SLEEP (1 h, page down) at once (a router restart, a board booting
    faster than the router). Those scans watch home networks only, at
    >= SEEN_MIN_RSSI: not a hidden home whose BSSIDs are not known yet, a
    home link that dropped weaker than that, or the hotspot WEB_AWAY
    served the page on. The hourly round after a deliberate sleep is no
    drop (down_at None). A link off home without WEB_AWAY keeps no page up
    (it is served only while the radio is on anyway, see web_tick): no
    search, keep-alive or not (KEEPALIVE=0 searched 30 min after a hotspot
    drop)."""
    if not L.WEB or not (L.WEB_AWAY or _has_home() or _has_web()):
        return False
    if not wifi["down_home"]:
        if not (L.WEB_AWAY or _net_web(wifi["down_ssid"])):
            return False                 # no page there anyway
    elif L.PB_KEEPALIVE and _home_seeable(wifi["down_ssid"]):
        r = wifi["down_rssi"]
        if r is None or r >= L.SEEN_MIN_RSSI:
            return False                 # _home_seen wakes it
    return L._recent_s(wifi["down_at"], L.WEB_SEARCH // 1000)

def _home_seeable(ssid=None):
    """A keep-alive scan can see home come back (_home_seen): for the home
    network ssid (the one that dropped, down_ssid) it is visible, or hidden
    with its BSSIDs known. None (boot: any of them may come up): every
    home network is. Before, a visible home in .env made a dropped hidden
    one with no BSSID learned "seeable": the page was down 1 h."""
    aps = wifi["home_aps"]
    any_ = False
    for n in wifi["nets"]:
        if not n.get("home") or (ssid is not None and _ssid_b(n) != ssid):
            continue
        if n.get("hidden") and not aps:
            return False
        any_ = True
    return any_

def _radio_off(w):
    try:
        w.disconnect()
    except L.WLAN_ERR:
        pass
    try:
        w.active(False)
    except L.WLAN_ERR:
        pass

def _wifi_off(w, state, wake_at=None):
    """Radio off: everything is uploaded. It searches again once WIFI_SLEEP
    has passed and there is something to upload, or when a new stay wakes
    it, or at wake_at (ticks: a backed-off upload due again). A home stay
    stays a home stay while the radio sleeps (sleep_home), so it still
    writes no anchor points (a HOME_HEARTBEAT one asks for a round first);
    leaving clears it (_still_leave)."""
    if state == "sleep":
        wifi["sleep_home"] = bool(at_home() and L.log["still"]["active"])
    _radio_off(w)
    wifi["lost_at"] = None               # ("back after" measures a reconnect,
                                         # not a sleep)
    wifi.update(state=state, home=False, ip=None, rssi=None, wake=False,
                wake_at=wake_at, backoff=L.WIFI_RETRY, last_check=L._stamp())
    print("wifi", state, "home" if wifi["sleep_home"] else "")

def _upload_wait(now):
    """ms until upload_tick will next send something, 0 when it is due (or
    nothing waits): the time an upload error (server down, 401, 5xx), a
    flash or memory error backed off, or, with every waiting track held
    back (bad payloads), until the first hold ends. Before, "idle" with
    all tracks held kept the radio on for good."""
    state = str(L.up["state"] or "")
    d = L.time.ticks_diff(L.up["next_at"], now)
    wait = d if 0 < d <= L.UP_WAIT_MAX else 0
    if state.startswith("err") or state in ("fs err", "low mem", "low idf",
                                            "ca err"):
        return wait
    # "bad full": the rejected track is held (BACKOFF_MAX), its 15 s
    # next_at is no reason to keep the radio on: the holds below decide
    held = L.up["hold"]
    if not held:
        return 0
    first = None
    for p in L.pending():
        t = held.get(p)
        if t is None:
            return 0                     # one is due
        h = L.time.ticks_diff(t, now)
        if not 0 < h <= L.UP_WAIT_MAX:     # (as _due: a hold from before a wrap is over)
            return 0
        first = h if first is None or h < first else first
    if first is None:
        return 0
    return max(wait, min(first, L.UP_WAIT_MAX))

def _wifi_off_backoff(w, now):
    """Uploads back off for a while (WIFI_OFF_WAIT or more): the radio
    idles connected for nothing (~20-30 mA), so it goes off until the
    attempt is due (wake_at), then a round connects and uploads again. A
    stay that began at home stays a home stay meanwhile (sleep_home)."""
    wait = _upload_wait(now)
    if wait < L.WIFI_OFF_WAIT:
        return False
    _wifi_off(w, "sleep", L.time.ticks_add(now, wait))
    print("wifi off until upload retry", wait // 1000, "s")
    return True

def _wifi_begin_round(w):
    try:
        if not w.active():
            w.active(True)               # after _wifi_off
            L.network.hostname(L.HOSTNAME)
    except L.WLAN_ERR:
        pass
    wifi["cand"] = _candidate_order(w)
    wifi["cand_i"] = 0
    wifi["retried"] = False
    if not wifi["cand"]:
        _wifi_round_failed(w)
        return False
    return _wifi_connect(w, wifi["cand"][0])

def _radio_idle_ok():
    """The radio may sleep: everything is uploaded, or only an away stay's
    open anchor file (and its RAM) waits. That file is closed every
    STILL_FILE while connected and wakes the hourly round (_nothing_to_send),
    so the radio and a phone hotspot do not idle on for the whole stay."""
    if _nothing_to_send():
        return True
    sl = L.log["still"]
    return bool(sl["active"] and not sl["home"] and not L.pending())

def _ota_wants_radio():
    """A new firmware still has to read the manifest to be valid
    (_ota_probe): the radio stays on and rounds go on for it. A failed
    first read and then the idle sleep was no retry, so a rollback at
    OTA_HEALTH (and two of them marked a good build bad)."""
    return L.ota.get("pend") is not None

def _nothing_to_send():
    """All uploaded, or no GEO_URL/API_KEY ("no .env": never sends, so the
    waiting tracks are no reason for rounds every backoff or hour)."""
    # nothing left for the network: no finished track waiting, nothing in RAM,
    # and the open track (if any) holds no points yet. An open track with
    # points is closed by log_tick on WiFi, then uploaded.
    return (not L.log["batch"] and (L.log["file"] is None or not L.log["points"])
            and not L.pending()) or L.up["state"] == "no .env"

def wifi_wake():
    """A new stay: look for a network now instead of after WIFI_SLEEP or the
    backoff, so a home stay is known as one and the arrival uploads."""
    if wifi["wlan"] is None:
        return False
    if wifi["state"] == "sleep":
        wifi["wake"] = True
        return True
    if wifi["state"] == "not found":
        wifi["rounds"] = 0               # an arrival: try every network
        wifi["last_check"] = L._stamp() - wifi["backoff"] // 1000
        return True
    return False

def _wifi_poll(w):
    """Advance a connecting attempt. Never sleeps. try_at is this attempt."""
    now = L.time.ticks_ms()
    started = wifi["try_at"]
    if started is None:
        wifi["try_at"] = now
        started = now
    elapsed = L.time.ticks_diff(now, started)
    try:
        s = w.status()
    except L.WLAN_ERR:
        return _wifi_next(w)
    if s == L.network.STAT_GOT_IP:
        return _wifi_got_ip(w)
    if s == L.network.STAT_CONNECTING or s == L.network.STAT_IDLE:
        if elapsed >= L.CONNECT_TIMEOUT:
            return _wifi_failed(w, s, elapsed)
        return False
    # v1.29 connect() may leave the reason the clear left (prev_status,
    # taken after it): that one is not this attempt's until CONNECT_TIMEOUT
    # elapses with no GOT_IP; any other failure status is (a fast fail: the
    # radio no longer stays on 12 s for every network that is not there)
    leftover = s == wifi["prev_status"]
    if leftover and elapsed < L.CONNECT_TIMEOUT:
        return False
    return _wifi_failed(w, s, elapsed)

def _try_roam_home(w, arrival=False):
    """If a home AP is visible and strong enough, switch; else stay put.
    Runs between upload batches (wifi_tick never runs during POST).
    arrival=True is a stop after driving: only a visible home SSID may
    reset backoff and trigger a switch (not an unverified blank AP)."""
    L.feed()
    L._rcv.read_uart()
    found = _scan_known(w)
    L.feed()
    now = L.time.ticks_ms()
    target = None
    for n in found or ():
        if (n.get("home") and n.get("rssi", -100) >= L.ROAM_MIN_RSSI
                and _ssid_b(n) != wifi["ssid_key"]
                and not L._recent_s(wifi["failed"].get(_ssid_b(n)), L.FAIL_HOLD // 1000)):
            target = n
            break
    if target is None:
        target = _hidden_home_target(now, arrival)
    if target is None:
        if not arrival:
            wifi["roam_backoff"] = L.ROAM_CHECK
        return
    if arrival:
        wifi["roam_backoff"] = L.ROAM_CHECK
        wifi["roam_at"] = L._stamp()
    cur = _net(wifi["ssid_key"])
    wifi["cand"] = [target] + ([dict(cur)] if cur else [])
    wifi["cand_i"] = 0
    wifi["retried"] = False
    wifi["roaming"] = True
    wifi["down_at"] = L._stamp()           # the link is left: if neither
    wifi["down_home"] = False            # connects, a drop off home
    wifi["down_rssi"] = None
    wifi["down_ssid"] = None
    print("wifi roam", target["ssid"])
    _wifi_connect(w, target)

def _gps_sys_env(env):
    """GPS_SYS=<hex CFGSYS mask> in .env: the UC6580's systems and bands (its
    own otherwise; H35155 on the board). A bad value keeps its own."""
    v = L._plain(env.get("GPS_SYS"))
    if not v:
        return
    try:
        L._rcv.UC_SYS = int(v[1:] if v[0] in "hH" else v, 16)
    except ValueError:
        L._env_refused("GPS_SYS", "invalid", "the receiver's own")

def _min_move_env(env):
    """MIN_MOVE=<metres> in .env, 0-50 (decimals allowed): how far from the
    last point a new one has to be. Anything else keeps the default."""
    v = L._plain(env.get("MIN_MOVE"))
    if not v:
        return
    try:
        m = float(v)
    except ValueError:
        m = -1
    if 0 <= m <= 50:
        L.MIN_MOVE = m
    else:
        L._env_refused("MIN_MOVE", "not 0-50 m", L.MIN_MOVE)

def _keepalive_env(env):
    """KEEPALIVE=<seconds> in .env: 0 turns the keep-alive off, otherwise
    5-600 s between pulses; anything else keeps the default."""
    v = L._plain(env.get("KEEPALIVE"))
    if v:
        try:
            n = int(v)
            if n == 0:
                L.PB_KEEPALIVE = 0
            elif 5 <= n <= 600:
                L.PB_KEEPALIVE = n * 1000
            else:
                L._env_refused("KEEPALIVE", "not 0 or 5-600 s",
                             "%d s" % (L.PB_KEEPALIVE // 1000))
        except ValueError:
            L._env_refused("KEEPALIVE", "invalid", "%d s" % (L.PB_KEEPALIVE // 1000))

def _home_heartbeat_env(env):
    """HOME_HEARTBEAT=<seconds> in .env: 0 (the default) writes nothing at
    home, as before; 600-86400 s an anchor point that often during a home
    stay. Anything else keeps the default."""
    v = L._plain(env.get("HOME_HEARTBEAT"))
    if not v:
        return
    try:
        n = int(v)
    except ValueError:
        n = -1
    if n == 0 or 600 <= n <= 86400:
        L.HOME_HEARTBEAT = n * 1000
    else:
        L._env_refused("HOME_HEARTBEAT", "not 0 or 600-86400 s",
                     "%d s" % (L.HOME_HEARTBEAT // 1000))

def _pb_pulse_radio(w):
    """Radio on, one scan (it holds ~100 mA ~2 s, and watches the stay's access
    points and the home network: _stay_scan, _home_seen), off again. Only
    the scan's errors are a failed pulse: what the scan leads to (a stay's
    end writes the track) runs after it, its errors a diag line (they
    were swallowed as a failed scan, the stay never ended)."""
    aps = None
    try:
        w.active(True)
        aps = w.scan()
    except L.SCAN_ERR:
        pass
    finally:
        try:
            w.active(False)
        except L.WLAN_ERR:
            pass
    if aps is not None and not _scan_empty(aps, "pb_empty"):
        # (its own errors: said once a kind, not a failed pulse, and not
        # raised either: a guarded tick's TICK_PAUSE stretched the pulses
        # past what a power bank counts as a load)
        try:
            L._stay_scan(aps)
            _home_seen(aps)
        except MemoryError:
            raise
        except Exception as e:
            L._bug_once("bug keepalive %s" % repr(e)[:60], ("keepalive", type(e)))

def keepalive_tick(now):
    """Power bank keep-alive. With the radio asleep the board draws less
    than many power banks count as a load, and they switch off (the
    board's 20 Ah bank after 1 h; with a scan every 15 s after 3 h, so it
    averages the load over a long time). Every PB_KEEPALIVE ms one scan goes
    out (_pb_pulse_radio), on the battery every PB_KEEPALIVE_BAT (_pb_gap).
    Not while the radio is on anyway (connected, connecting, lost). GPS
    seconds published during a pulse are queued, not lost."""
    w = wifi["wlan"]
    # radio idle: asleep, nothing found, or no WiFi at all (no .env, an
    # error): a logging-only board needs the pulses most
    if not L.PB_KEEPALIVE or wifi["state"] not in ("sleep", "not found", "no .env",
                                                 "error", "off"):
        wifi["pb_at"] = now
        return
    if L._age(now, wifi["pb_at"]) < _pb_gap():
        return
    wifi["pb_at"] = now
    L.feed()
    if w is None:
        w = _pb_wlan()
    if w is None:
        return
    L._rcv.read_uart()                     # (a round's scan may just have run)
    _pb_pulse_radio(w)
    wifi["pb_scans"] += 1
    L.feed()

def _pb_gap():
    """ms between keep-alive pulses: PB_KEEPALIVE, or PB_KEEPALIVE_BAT (a
    longer KEEPALIVE kept) while the battery's fit falls (_vb_left: the
    board on its cell, no bank to keep on). A charger's or a bank's lift,
    no battery, a cell over 99 %, the first VBAT_SPAN: PB_KEEPALIVE."""
    if L._bat._vb_left[0] is None:
        return L.PB_KEEPALIVE
    return max(L.PB_KEEPALIVE, L.PB_KEEPALIVE_BAT)

_pb_w = None

def _pb_wlan():
    """A station interface only for the pulses when WiFi is not set up (no
    .env or no SSID): created once, None if the chip refuses."""
    global _pb_w
    if _pb_w is None:
        try:
            _pb_w = L.network.WLAN(L.network.STA_IF)
        except L.WLAN_ERR:
            return None
    return _pb_w

def _home_seen(aps):
    """With the status page on (WEB), a keep-alive scan that sees a home
    network at >= SEEN_MIN_RSSI while the radio sleeps or found nothing
    starts a round now. Before, a router restart (or a board booting
    faster than the router) left the page down for WIFI_SLEEP (1 h) while
    every scan saw home. At most every seen_wait ms, doubling while those
    rounds fail (wrong password, weak link)."""
    state = wifi["state"]
    if not L.WEB or state not in ("sleep", "not found"):
        return
    homes = [_ssid_b(n) for n in wifi["nets"] if n.get("home")]
    if not homes:
        return
    mine = wifi["home_aps"]    # the hidden home's learned BSSIDs
    for rec in aps:
        if rec[3] < L.SEEN_MIN_RSSI:
            continue
        raw = rec[0]
        if (raw and raw in homes) or (not raw and rec[1] in mine):
            break
    else:
        return
    if L._recent_s(wifi["seen_at"], wifi["seen_wait"] // 1000):
        return
    wifi["seen_at"] = L._stamp()
    wifi["seen_wait"] = min(wifi["seen_wait"] * 2, L.WIFI_BACKOFF_MAX)
    if state == "sleep":
        wifi["wake"] = True
    else:
        wifi["last_check"] = L._stamp() - wifi["backoff"] // 1000
    print("wifi home in range")

def wifi_start(env=None):
    """WiFi, upload, page, OTA and NTP settings from .env (env: the dict
    run() read already), the first connect round."""
    if env is None:
        env = L.load_env(L.ENV_FILE)
    L.CPU_MHZ = L._mhz_env(env, "CPU_MHZ", L.CPU_MHZ)
    L.CPU_MHZ_UPLOAD = L._mhz_env(env, "CPU_MHZ_UP", L.CPU_MHZ_UPLOAD)
    wifi["nets"] = L._load_nets(env)
    if _has_home():                      # (cached for wifi_tick)
        _home_pos_load()                 # where the home stays were
    for n in wifi["nets"]:
        if n.get("home") and n.get("hidden"):
            _home_aps_load()             # the hidden home's known BSSIDs
            break
    if wifi["nets"]:
        wifi["ssid"] = wifi["nets"][0]["ssid"]
        wifi["home"] = wifi["nets"][0]["home"]
    L.up["url"] = env.get("GEO_URL", "").rstrip("/") or None
    L.up["key"] = env.get("API_KEY") or None
    _keepalive_env(env)
    _home_heartbeat_env(env)
    if wifi["nets"] or L.PB_KEEPALIVE:
        # the radio is used (a network, or the keep-alive's scans): WiFi
        # needs 80 MHz or more (_set_freq); 20 / 40 are for a board with
        # the radio never on
        if 0 < L.CPU_MHZ < 80:
            L._env_refused("CPU_MHZ", "too slow for WiFi", 80)
            L.CPU_MHZ = 80
        if 0 < L.CPU_MHZ_UPLOAD < 80:
            L._env_refused("CPU_MHZ_UP", "too slow for WiFi", 80)
            L.CPU_MHZ_UPLOAD = 80
    L._set_freq(L.CPU_MHZ)
    L._web_env(env)
    L._map_env(env)
    L._ota_env(env)
    L._ntp_env(env)
    L._up_env(env)                         # (after GEO_URL: its TLS note)
    L.DEVICE_ID = L._safe_name(L._plain(env.get("DEVICE_ID")), L.DEFAULT_DEVICE_ID)
    L.HOSTNAME = L._safe_name(L._plain(env.get("HOSTNAME"))
                          or L._plain(env.get("DEVICE_ID")),
                          L.DEFAULT_HOSTNAME, host=True)
    if L.up["url"] and L.up["url"].startswith("http://"):
        print("WARNING: GEO_URL is http:// - API key and GPS data are unencrypted")
        print("WARNING: redirects are not followed; use the https origin")
    if not wifi["nets"]:
        wifi["state"] = "no .env"
        return
    if _wifi_make() is None:
        return
    wifi["last_check"] = L._stamp()
    # guarded as the loop's wifi_tick: a bug or a MemoryError in the boot's
    # first round was run()'s crash branch, a reset and a boot failure
    L._guarded("wifi", _wifi_first, wifi["wlan"])

def _wifi_first(w):
    _wifi_begin_round(w)
    if wifi["state"] == "connecting":
        _wifi_poll(w)
    wifi["last_check"] = L._stamp()

def _wifi_make():
    """Create the STA interface; on failure state "error", wlan None
    (wifi_tick tries again after the backoff, doubling)."""
    try:
        w = wifi["wlan"] = L.network.WLAN(L.network.STA_IF)
        L.network.hostname(L.HOSTNAME)
        w.active(True)
        return w
    except L.WLAN_ERR:
        wifi["wlan"] = None
        wifi["state"] = "error"
        wifi["last_check"] = L._stamp()
        return None

def wifi_tick():
    w = wifi["wlan"]
    if w is None:
        # the interface failed to come up at boot: it used to stay down
        # for good (the keep-alive's own WLAN showed the chip recovered)
        if (wifi["state"] == "error" and wifi["nets"]
                and L._age_s(wifi["last_check"]) >= wifi["backoff"] // 1000):
            wifi["backoff"] = min(max(wifi["backoff"] * 2, L.WIFI_RETRY),
                                  L.WIFI_BACKOFF_MAX)
            w = _wifi_make()
            if w is not None:
                print("wifi interface up")
                # the normal states from here (offline: the backoff, the
                # keep-alive): a round that raised left the radio on, the
                # state "error", until the doubled backoff
                wifi["state"] = "offline"
                wifi["last_check"] = L._stamp()
                try:
                    _wifi_begin_round(w)
                except Exception:
                    if wifi["state"] in ("not found", "offline"):
                        _radio_off(w)
                    raise
        return
    now = L.time.ticks_ms()
    try:
        s = w.status()
    except L.WLAN_ERR:
        s = None
    if s == L.network.STAT_GOT_IP:
        if wifi["state"] != "connected":
            _wifi_got_ip(w)
        else:
            if wifi["learn"]:
                _learn_home(w)
            if L._age_s(wifi["last_check"]) >= L.WIFI_CHECK // 1000:
                wifi["rssi"] = _rssi(w)
                wifi["last_check"] = L._stamp()
            interval = wifi["roam_backoff"]
            if not wifi["home"] and _has_home():
                spd = L.st.get("speed")
                moving = (L.has_fix(now) and spd is not None and spd >= 5
                          and not L.log["still"]["active"])
                if moving:
                    wifi["moved_at"] = L._stamp()
                    arrival = False
                elif (wifi["moved_at"] is not None
                      and L._age_s(wifi["moved_at"]) >= 60):
                    wifi["moved_at"] = None
                    arrival = True
                else:
                    arrival = False
                ra = wifi["roam_at"]     # (is None: Stamp 0 is a time)
                due = (not moving and ra is not None
                       and L._age_s(ra) >= interval // 1000)
                if due or arrival:
                    wifi["roam_at"] = L._stamp()
                    _try_roam_home(w, arrival=arrival and not due)
            if (wifi["state"] == "connected"
                    and L._age_s(wifi["idle_at"]) >= L.WIFI_IDLE // 1000):
                wifi["idle_at"] = L._stamp()
                if L.WEB and _web_link():
                    pass                 # the status page keeps it on
                elif _ota_wants_radio():
                    pass                 # so does a firmware to confirm
                elif _radio_idle_ok():
                    _wifi_off(w, "sleep")
                else:
                    _wifi_off_backoff(w, now)
        return
    if wifi["state"] == "connected":
        # v1.29 reports STAT_CONNECTING on beacon timeout while the IDF
        # auto-reconnects. Do not map that to "connecting" with a stale
        # try_at (that would immediately fail the current SSID).
        wifi["state"] = "lost"
        wifi["lost_at"] = wifi["down_at"] = L._stamp()
        wifi["fails"] = 0
        # a drop: what dropped decides whether _web_search searches
        wifi["down_home"] = bool(wifi["home"])
        wifi["down_rssi"] = wifi["rssi"]
        wifi["down_ssid"] = wifi["ssid_key"]   # whose return a scan must see
        ssid, rssi = wifi["ssid"] or "", wifi["rssi"]
        # a stay that began at home stays a home stay while the link is
        # down (a router restart): at_home() reads sleep_home off-line
        wifi["sleep_home"] = bool(wifi["home"] and L.log["still"]["active"])
        wifi["home"] = False
        wifi["ip"] = wifi["rssi"] = None
        wifi["try_at"] = now
        wifi["cand"] = []
        wifi["cand_i"] = 0
        wifi["learn"] = False            # (it may come back on a hotspot)
        wifi["rounds"] = 0               # the next round tries every network
        print("wifi lost", ssid)
        try:                             # last: a MemoryError formatting it
            _wifi_diag("lost", "wifi lost %s rssi %s" % (ssid, rssi))
        except MemoryError:              # left the drop half recorded (no
            pass                         # sleep_home: the home stay away)
        return
    if wifi["state"] == "lost":
        if (s == L.network.STAT_CONNECTING or s == L.network.STAT_IDLE
                or s is None):
            ta = wifi["try_at"]
            if ta is not None and L._age(now, ta) < L.LOST_GRACE:
                return
        wifi["state"] = "offline"
        wifi["last_check"] = L._stamp() - wifi["backoff"] // 1000
        _radio_off(w)                    # the IDF still reconnects: a scan
                                         # then fails (wifi still connecting)
        # fall through to a fresh round
    if wifi["state"] == "connecting":
        _wifi_poll(w)
        return
    if wifi["state"] == "sleep":
        # after WIFI_SLEEP, only once there is something to upload; sooner
        # when a backed-off upload is due again (wake_at)
        if not wifi["wake"]:
            at = wifi["wake_at"]
            due = at is not None and not L._waiting(now, at, L.UP_WAIT_MAX)
            if not due and L._age_s(wifi["last_check"]) < L.WIFI_SLEEP // 1000:
                return
            if L._age_s(wifi["idle_at"]) < L.WIFI_IDLE // 1000:
                return
            wifi["idle_at"] = L._stamp()
            if (_nothing_to_send() and not _ota_wants_radio()
                    and not (L.WEB and (L.WEB_AWAY or _has_home()
                                      or _has_web()))):
                wifi["wake_at"] = None
                return
        wifi["wake"] = False
        wifi["backoff"] = L.WIFI_RETRY
        wifi["last_check"] = L._stamp()
        wifi["rounds"] = 0               # a wake: the first round tries all
        try:
            _wifi_begin_round(w)
        except Exception:
            # (a MemoryError outside the scan's own catch) the wake is not
            # spent on a round that never ran: it came back only after
            # WIFI_SLEEP, an arrival not uploaded, the radio on meanwhile
            if wifi["state"] == "sleep":
                wifi["wake"] = True
                _radio_off(w)
            raise
        return
    if L._age_s(wifi["last_check"]) < wifi["backoff"] // 1000:
        return
    wifi["last_check"] = L._stamp()
    try:
        _wifi_begin_round(w)
    except Exception:
        # (as the sleep's: a MemoryError outside the scan's own catch) the
        # radio the round turned on goes off again: it stayed on, not
        # associated, until the next round, 10 min with the backoff capped
        if wifi["state"] in ("not found", "offline"):
            _radio_off(w)
        raise

def wifi_stop():
    L._web_close()
    w = wifi["wlan"]
    if w is None:
        return
    try:
        w.disconnect()
    except L.WLAN_ERR:
        pass
    try:                                 # (apart: a failed disconnect left
        w.active(False)                  # the radio on)
    except L.WLAN_ERR:
        pass
    wifi["state"] = "off"
    wifi["home"] = False

def at_home():
    """Whether the connected network is configured as a home network, or
    the radio sleeps during a stay that began on one."""
    if wifi["state"] == "connected":
        return wifi["home"]
    return wifi["sleep_home"]

