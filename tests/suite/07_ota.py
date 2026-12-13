# Part 7 of the suite (tests/test_gps_logger.py runs it): see
# tests/suite/README.md. Run in the runner's namespace, in order.

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                       "web.html")) as f:
    page_src = f.read()
# PAGE-DEAD: no rule without an element, no second copy of the maths. A rule
# for a class neither the markup nor the script names is dead; q-* and t-* are
# put together in the script
_pd_css = page_src[page_src.index("<style>"):page_src.index("</style>")]
_pd_rest = page_src[page_src.index("</style>"):]
_pd_sel = re.sub(r"\{[^}]*\}", "{}", re.sub(r"/\*.*?\*/", "", _pd_css, flags=re.S))
_pd_dead = sorted(c for c in set(re.findall(r"\.([a-zA-Z][\w-]*)", _pd_sel))
                  if not re.match(r"[qt]-", c)
                  and not re.search(r"(?<![\w-])" + re.escape(c) + r"(?![\w-])", _pd_rest))
_pd_gone = [w_ for w_ in (".grid", 'class="grid"', ".r .u", ".sx-big.bad", ".gt-dg svg", "var SHOWN",
                          "var OTHER", "function tile(", "Math.cos(pts[i][1]")
            if w_ in page_src]
_pd_one = {w_: page_src.count(w_) for w_ in (
    ".ax{", "Math.log(Math.tan(r)", "function lgRow(", "Math.sqrt(Math.pow(",
    "String(d.position || \"\").split", "d.hdop * UERE", "<em>min</em>\" : Math.floor(")}
_pd_null = re.findall(r"(\w[\w.]*) [!=]== null (?:\|\||&&) \1 [!=]== undefined", page_src)
check("PAGE-DEAD: every CSS class is in the markup or the script; the dead rules and the "
      "test-only lists gone; one copy each of the Mercator, metres, the position and the "
      "accuracy; == null, not both tests; the classes the tests read still drawn",
      not _pd_dead and not _pd_gone and set(_pd_one.values()) == {1} and not _pd_null
      and all(w_ in page_src for w_ in ('"st gap" : "st") : "end"', '"fa"')),
      repr((_pd_dead, _pd_gone, _pd_one, _pd_null)))
# REV-STATIC (the review of 2026-11-11): a finger's target 44 px, the
# selected trip and "Fair" readable in both themes, no pulse for reduced
# motion, Logger and Sky side by side on a tablet, the satellite table
# narrow, the diag time on one line, the arrows named, no fact twice
def _rv_lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def _rv_cr(a, b):
    x, y = _rv_lum(a), _rv_lum(b)
    return (max(x, y) + .05) / (min(x, y) + .05)


_rv_root = re.findall(r":root\{([^}]*)", page_src)
_rv_tok = [dict(re.findall(r"--([\w-]+):(#[0-9a-fA-F]{6}|var\(--\w+\))", r_)) for r_ in _rv_root[:2]]
for _t in _rv_tok:
    for _k, _x in list(_t.items()):
        if _x.startswith("var("):
            _t[_k] = _t.get(_x[6:-1], "#000000")
_rv_c = [(round(_rv_cr(t_["rtx"], t_["b"]), 2), round(_rv_cr(t_["midt"], t_["b"]), 2),
          round(_rv_cr(t_["mid"], t_["b"]), 2)) for t_ in _rv_tok] if len(_rv_tok) == 2 else []
check("REV-STATIC: tap 44 px for a finger, contrast (picked trip, Fair: "
      "4.5:1; the lime bars 3:1) dark and light, reduced motion, tablet "
      "columns, a narrow satellite table, the diag time on one line, named "
      "arrows, no uptime or position twice",
      "@media(pointer:coarse){.btn,.days button{height:44px;min-width:44px}}" in page_src
      and "summary{cursor:pointer;padding:15px 0;" in page_src
      and len(_rv_c) == 2 and all(a_ >= 4.5 and b_ >= 4.5 and c_ >= 3 for a_, b_, c_ in _rv_c)
      and "@media(prefers-reduced-motion:reduce){.pin:after{animation:none" in page_src
      and "@media(min-width:600px) and (max-width:900px){.cols{grid-template-columns:1fr 1fr}" in page_src
      and ".svt{width:100%;max-width:640px;" in page_src
      and re.search(r"\.er\{display:grid;grid-template-columns:80px ", page_src) is not None
      and ".er time{color:var(--m);white-space:nowrap}" in page_src
      and 'aria-label="Older day"' in page_src and 'aria-label="Newer day"' in page_src
      and 'dl("Running"' not in page_src and 'dl("Position"' not in page_src
      # (a bare .rd rule also hit the legend's <i class="rd">: "worse" fell
      # under its square)
      and ".ldg{" in page_src and re.search(r"(^|\})\.rd\{", page_src, re.M) is None,
      repr(_rv_c))
# WEB-MIN: tools/web_min.py strips the page at build time (a // in a string or
# a regex is no comment: the page has both); web.html keeps its comments
_wm_js = (
    ('var u = "https://atlas.crusand.org/x"; // a url\n', 'var u = "https://atlas.crusand.org/x";'),
    ("var u = 'a//b', v = \"/*no*/\", w = 'it\\'s // no';", "var u = 'a//b', v = \"/*no*/\", w = 'it\\'s // no';"),
    ('x = s.replace(/\\/\\/.*$/, ""); // gone', 'x = s.replace(/\\/\\/.*$/, "");'),
    ('if (/[/]\\/\\/"/.test(s)) y(); /* c */ z();', 'if (/[/]\\/\\/"/.test(s)) y(); z();'),
    ("a = b / c; // d / e\n", "a = b / c;"),
    ('if (x) /\\/\\/"/.test(y); // z', 'if (x) /\\/\\/"/.test(y);'),
    ("while (x) /'/.test(y)", "while (x) /'/.test(y)"),
    ("n = (a + b) / 2 / c; // x", "n = (a + b) / 2 / c;"),
    ('i++ / 2 // "\n', "i++ / 2"),
    ("return /'//* c */;", "return /'/ ;"),
    ("a = [1] / 2; b = x / 3; c = 4 / 5 // q", "a = [1] / 2; b = x / 3; c = 4 / 5"),
    ('f(/a/g, /b\\/c/i, !/d/.test(e), x ? /"/ : /\'/); // r', 'f(/a/g, /b\\/c/i, !/d/.test(e), x ? /"/ : /\'/);'),
    ("function f() {\n    // c\n\n    return 1;   // d\n}\n", "function f() {\nreturn 1;\n}"),
    ("var a = 1 /* x */ + 2;", "var a = 1 + 2;"),
    ("a /* one\ntwo */ b", "a\nb"),
    ('s = "a\\\n   b"; // c', 's = "a\\\n   b";'),
    ("// it's\nx = 1;", "x = 1;"),
    ("x  =  a   +   b  ;", "x = a + b ;"),
    ("a = b\n\n\n  c = d", "a = b\nc = d"),
)
_wm_got = [(web_min.minify_js(a_), b_) for a_, b_ in _wm_js] if web_min else []
check("WEB-MIN-JS: comments and indentation out; a // or /* in a string or a regex "
      "stays, a division is no regex, the lines and the spaces around operators stay",
      web_min and all(a_ == b_ for a_, b_ in _wm_got), repr([g_ for g_ in _wm_got if g_[0] != g_[1]]))
_wm_cases = web_min and (
    web_min.minify_css('a{content:"/* no */"} /* yes */\n   b{c:url(x/*y)}\n\n') == 'a{content:"/* no */"}\nb{c:url(x/*y)}',
    web_min.minify_css("a/**/b{}") == "a b{}",
    web_min.minify('<a href="https://x//y">t</a><!-- c -->\n   <b>  x</b>\n\n<style>\n/*c*/ a{b:c}\n</style>'
                   '<script>\n// s\nf("//");\n</script>\n')
    == '<a href="https://x//y">t</a>\n<b>  x</b>\n<style>\na{b:c}\n</style><script>\nf("//");\n</script>\n')
check("WEB-MIN-CSS: comments out, a /* in a CSS string or a url() stays; markup: comments "
      "and indentation out, a // in an attribute stays", _wm_cases and all(_wm_cases), repr(_wm_cases))
_wm_bad = []
if web_min:
    for fn_, src_ in ((web_min.minify_js, '"cut\n"'), (web_min.minify_js, "a = /cut\n/"),
                      (web_min.minify_js, "/* cut"), (web_min.minify_js, "a = `b`"),
                      (web_min.minify_css, "a{b:'cut\n}"), (web_min.minify_css, "/* cut")):
        try:
            _wm_bad.append(fn_(src_))
        except web_min.MinifyError:
            pass
_wm_td = tempfile.mkdtemp(prefix="webmin-")
_wm_broken = os.path.join(_wm_td, "broken.html")
with open(_wm_broken, "w") as f:
    f.write('<script>\nvar a = "cut;\n</script>\n')
_wm_tool = os.path.join(ROOT, "tools", "web_min.py")
_wm_r = subprocess.run([sys.executable, _wm_tool, _wm_broken, os.path.join(_wm_td, "o.gz")],
                       capture_output=True, text=True)
check("WEB-MIN-FAIL: what it cannot read (a string, regex or comment cut short, a template "
      "literal) stops the build, nothing written",
      web_min and not _wm_bad and _wm_r.returncode == 1 and "cut short" in _wm_r.stderr
      and not os.path.exists(os.path.join(_wm_td, "o.gz")), repr((_wm_bad, _wm_r.stderr[-200:])))
# WEB-MIN-EDGE: a // comment ended only at \n (the code after a \r or a
# U+2028 went with it), a /* */ holding a lone \r became a space, "</script >"
# was no end tag (the script went through the markup's comment regex), a
# "<style>" named in an HTML comment started a block, <pre> lost its
# indentation
_wm_edge = []
if web_min:
    _wm_edge = [
        web_min.minify_js("a = 1 // c\rb = 2") == "a = 1\nb = 2",
        web_min.minify_js("a = 1 // c\u2028b = 2; // d\u2029c = 3") == "a = 1\nb = 2;\nc = 3",
        web_min.minify_js("return /*\r*/ x") == "return\nx",
        web_min.minify('<script>\nvar s = "<!-- x -->"; // c\n</script >')
        == '<script>\nvar s = "<!-- x -->";\n</script >\n',
        web_min.minify('<!-- see <style> -->\n<p>50 /* about */ km</p>\n<style>\na{b:c}\n</style>\n')
        == '<p>50 /* about */ km</p>\n<style>\na{b:c}\n</style>\n']
    for src_ in ("<pre>\n  a\n</pre>", "<p>x</p><TEXTAREA>\n  a</TEXTAREA>",
                 "<script>\nf()\n", "<style>a{b:c}"):
        try:
            web_min.minify(src_)
            _wm_edge.append(src_)
        except web_min.MinifyError:
            _wm_edge.append(True)
check("WEB-MIN-EDGE: a // comment ends at \\r, U+2028 and U+2029 too, a /* */ with "
      "a lone \\r ends the line; \"</script >\" ends a script (its \"<!--\" string "
      "kept); a \"<style>\" in an HTML comment starts no block; <pre>, <textarea> "
      "and a <script>/<style> without an end tag stop the build",
      web_min and _wm_edge == [True] * 9, repr(_wm_edge))
# WEB-MIN-DIV: the word before a "/" decided: a keyword as a property
# (st.in / 8), "of" as a name and an object literal's "}" took a division
# for a regex: the rest of the line read wrong, no MinifyError (a script
# node refuses). node --check on the stripped script stops such a build
_wm_div = []
if web_min:
    for src_ in ("k = st.in / 8, ok = /x\\//.test(p);\nf(k, ok);",
                 "var of = 4; var z = of / 2, r = /a/g;",
                 "var o = {a: 1} / 2, r = /b/;",
                 "if (x) { y(); }\n/re/.test(z);",
                 "x = a.do / 2; y = /c/;"):
        _wm_div.append(web_min.minify_js(src_) == src_)
    if shutil.which("node"):
        try:
            web_min.node_check("<script>\nvar a = ;\n</script>\n")
            _wm_div.append(False)
        except web_min.MinifyError:
            _wm_div.append(True)
        web_min.node_check("<script>\nvar a = 1;\n</script>\n")
        _wm_div.append(True)
check("WEB-MIN-DIV: a division after a property, \"of\" or an object literal stays one; "
      "node --check stops a stripped script that does not parse",
      web_min and _wm_div and all(_wm_div), repr(_wm_div))
# WEB-MIN-DIV2: a misread "/" shows only where the rest of the line is
# stripped differently: a comment after a division, double spaces in a
# regex (kept); case / label / arrow blocks, an object after a keyword or a
# ternary's ":", "for (x of /re/)"; a CSS comment inside a compound
# selector; web_min itself stops a page whose stripped script node refuses
_wm_d2 = []
if web_min:
    for src_, want_ in (
            ("var o = {a: 1} / 2; // c\nr = /a  b/;", "var o = {a: 1} / 2;\nr = /a  b/;"),
            ("switch (k) {case 1: {a();}\n/a  b/.test(s);}", None),
            ("L: {a();}\n/a  b/.test(s);", None),
            ("var g = () => {a();}\n/a  b/.test(s);", None),
            ("x = c ? {a: 1} : {b: 2} / 2; // d\ny = /c  d/;", "x = c ? {a: 1} : {b: 2} / 2;\ny = /c  d/;"),
            ("for (var q of /a  b/g.exec(s)) f(q);", None),
            ("var z = of / 2; // e\nr = /f  g/;", "var z = of / 2;\nr = /f  g/;"),
            ("t = typeof {} / 2; // h\nr = /i  j/;", "t = typeof {} / 2;\nr = /i  j/;")):
        _wm_d2.append(web_min.minify_js(src_) == (want_ or src_))
    _wm_d2.append(web_min.minify_css(".a/**/.b{x:1px/**/solid}") == ".a.b{x:1px solid}")
    if shutil.which("node"):
        _wm_bad = os.path.join(_wm_td, "bad.html")
        with open(_wm_bad, "w") as f:
            f.write("<p>x</p>\n<script>\nvar a = ;\n</script>\n")
        _wm_rb = subprocess.run([sys.executable, _wm_tool, _wm_bad], capture_output=True, text=True)
        _wm_d2.append(_wm_rb.returncode == 1 and "line 2" in _wm_rb.stderr
                      and "SyntaxError" in _wm_rb.stderr)
        # (a script dropped or added: zip let it by)
        try:
            web_min.ast_check("<script>\na();\n</script>\n<script>\nb();\n</script>\n",
                              "<script>\na();\n</script>\n")
            _wm_d2.append(False)
        except web_min.MinifyError:
            _wm_d2.append(True)
        # (a regex's spaces folded parses still: node --check misses it,
        # the AST compare in the build does not)
        try:
            web_min.ast_check("<script>\nvar r = /a  b/;\n</script>\n",
                              "<script>\nvar r = /a b/;\n</script>\n")
            _wm_d2.append(False)
        except web_min.MinifyError:
            _wm_d2.append(True)
check("WEB-MIN-DIV2: blocks and objects told apart (case, label, arrow, keyword, ternary), "
      "\"of\" a keyword only in a for head, a compound CSS selector kept; a stripped script "
      "node refuses stops web_min, naming the line",
      web_min and _wm_d2 and all(_wm_d2), repr(_wm_d2))
_wm_page = web_min.minify(page_src) if web_min else page_src
_wm_css = lambda t_: re.sub(r"\s+", " ", re.sub(r"/\*.*?\*/", " ", t_[t_.index("<style>"):t_.index("</style>")],
                                                flags=re.S)).replace(" }", "}").strip()
_wm_html = lambda t_: re.sub(r"\s+", " ", re.sub(r"<!--.*?-->", " ", t_[:t_.index("<style>")]
                                                 + t_[t_.index("</style>"):t_.index("<script>")], flags=re.S))
_wm_gz = os.path.join(_wm_td, "page.gz")
_wm_r = subprocess.run([sys.executable, _wm_tool, os.path.join(ROOT, "web.html"), _wm_gz],
                       capture_output=True, text=True)
_wm_data = b""
if os.path.exists(_wm_gz):
    with open(_wm_gz, "rb") as f:
        _wm_data = f.read()
_wm_w = gl.WEB_GZ_WBITS
check("WEB-MIN-PAGE: the page stripped and gzipped with the board's window, no name or "
      "mtime, not over 26100 B (35.7 KB, then 28.5 before A+C; 25000 until the battery icon, 25400 until the X-GPS key, 25600 until the picked trip kept by its start, 25700 until Config by boot, 25800 until MAP_TILES, 25900 until its review); the CSS and the markup only lose comments and "
      "white space; stripping again changes nothing; web.html itself keeps its comments",
      web_min and _wm_r.returncode == 0
      and _gunzip_w(_wm_data, _wm_w) == _wm_page.encode("utf-8") and _wm_data[4:8] == b"\0\0\0\0"
      and web_min.wbits() == _wm_w and 0 < len(_wm_data) <= 26100
      and web_min.minify(_wm_page) == _wm_page and "<!--" not in _wm_page
      and "/*" not in _wm_page[_wm_page.index("<style>"):_wm_page.index("</style>")]
      and _wm_css(_wm_page) == _wm_css(page_src) and _wm_html(_wm_page) == _wm_html(page_src)
      and "<!--" in page_src and "// " in page_src,
      repr((_wm_r.returncode, _wm_r.stderr[-200:], len(_wm_data), len(_wm_page))))
if node is not None:
    _wm_min = os.path.join(_wm_td, "web.html")
    with open(_wm_min, "w", encoding="utf-8") as f:
        f.write(_wm_page)
    _wm_here = os.path.join(ROOT, "tests", "web_page_test.js")

    def _wm_view(path, js):
        return subprocess.run([node, _wm_here, path], input=js, capture_output=True,
                              text=True).stdout

    _wm_same = []
    for js_ in (page_json, page_json2, page_json3):
        # (a minute turning over between the two runs changes a printed time)
        for _ in range(3):
            a_ = _wm_view(os.path.join(ROOT, "web.html"), js_)
            if a_ and a_ == _wm_view(_wm_min, js_):
                _wm_same.append(True)
                break
        else:
            _wm_same.append(False)
    check("WEB-MIN-RUN: tests/web_page_test.js on the stripped page prints what it prints "
          "on web.html, all it runs (view, the DOM stub, the map, the track, the event "
          "log) on three status answers", web_min and _wm_same == [True] * 3, repr(_wm_same))
    # the same program: acorn (inside node) on both, the positions left out
    _wm_ast = (
        "const a = require('internal/deps/acorn/acorn/dist/acorn');"
        "const fs = require('fs');"
        "const js = (p) => { const h = fs.readFileSync(p, 'utf8');"
        " return h.slice(h.indexOf('<script>') + 8, h.lastIndexOf('</script>')); };"
        "const c = [];"
        "const t = (s, o) => JSON.stringify(a.parse(s, Object.assign({ecmaVersion: 'latest'}, o)),"
        " (k, v) => k === 'start' || k === 'end' ? undefined : typeof v === 'bigint' ? String(v) : v);"
        "const x = t(js(process.argv[1])), y = t(js(process.argv[2]), {onComment: c});"
        "console.log(JSON.stringify({same: x === y, comments: c.length, n: x.length}));")
    _wm_r = subprocess.run([node, "--expose-internals", "-e", _wm_ast, os.path.join(ROOT, "web.html"), _wm_min],
                           capture_output=True, text=True)
    if "Cannot find module" in _wm_r.stderr or "bad option" in _wm_r.stderr:
        skip_check("WEB-MIN-AST", "this node has no acorn to reach")
    else:
        try:
            _wm_j = json.loads(_wm_r.stdout)
        except ValueError:
            _wm_j = {"error": _wm_r.stderr[-300:]}
        check("WEB-MIN-AST: the stripped script parses to the same program as the source "
              "(every string and regex with its raw text), no comment left",
              web_min and _wm_j.get("same") is True and _wm_j.get("comments") == 0, repr(_wm_j))
shutil.rmtree(_wm_td, True)
check("PAGE-STATIC-GONE: no Static test panel, code, CSS or browser "
      "storage on the page",
      not any(w_ in page_src for w_ in (
          "Static test", "statView", "statAdd", "sstat", "scat", "STAT_",
          "gps-static", "localStorage", "CEP50")), "")
# (the map: OSM-carto tiles through the homelab Atlas proxy, as Dawarich
# uses: one cache, Geoapify's key stays on CT 146; OSM's own tile servers
# ask apps not to use them for this)
# PAGE-FONTS (RT2-9): the Google Fonts sheet must not hold the first paint back
# when the phone has no internet (a render-blocking <link rel=stylesheet>
# waits for its fetch to fail): media=print, switched to all by its own load;
# <noscript> keeps it for a browser without scripts
_fonts_links = re.findall(r"<link[^>]*fonts\.googleapis\.com[^>]*>", page_src)
_fonts_min = web_min.minify(page_src) if web_min else page_src
check("PAGE-FONTS (RT2-9): the font sheet loads as media=print and is switched "
      "on by its onload (no render blocking offline), a <noscript> link keeps "
      "it for no-script browsers",
      len(_fonts_links) == 2
      and 'media="print"' in _fonts_links[0]
      and "onload=\"this.media='all'\"" in _fonts_links[0]
      and "media=" not in _fonts_links[1]
      and "<noscript>" + _fonts_links[1] + "</noscript>" in page_src
      and "media=\"print\"" in _fonts_min and "<noscript>" in _fonts_min
      , repr(_fonts_links))
check("PAGE: polls status.json at the board's refresh_s, no reload; Atlas "
      "map tiles, credited",
      "/status.json" in page_src and "refresh_s" in page_src
      and 'http-equiv="refresh"' not in page_src
      and "tile.openstreetmap.org" not in page_src
      and "https://atlas.crusand.org/tiles/geoapify/" in page_src
      and "OpenStreetMap</a>" in page_src and "Geoapify</a>" in page_src
      and '<link rel="icon" href="data:image/svg+xml,' in page_src
      and "el.offsetWidth / 512" in page_src and "window.onresize" in page_src
      and 'name="viewport"' in page_src)

# PAGE-LAYOUT: the page in headless Chrome at phone and tablet width, a
# status.json with long values, offline (the top bar's longest state): no
# horizontal scrolling, the top bar's items inside the screen and not over
# each other. Runs wherever google-chrome or chromium is on the PATH, else
# SKIP; the CI workflow installs neither: the ubuntu-24.04 runner image has
# google-chrome (and CI=true makes a skip a FAIL).
chrome = shutil.which("google-chrome") or shutil.which("chromium")
if chrome is None:
    skip_check("PAGE-LAYOUT", "google-chrome not installed")
else:
    import functools
    import http.server
    import threading
    lay_d = tempfile.mkdtemp(prefix="page-")
    lay_j = dict(jd3)
    lay_j.update(
        diag=["up 600 utc 20261102T070000Z nmea 9/1 gpsboots 0 loops 0 sats "
              "14/9 fix 3D_fix hdop None points 512 sent 400 wifi connected "
              "pulses 3 mem 27000 idf 157/120 heap 124",
              "boot cause 1 prev_up 700 mhz 80",
              "upload err OSError 113 ECONNABORTED while posting the batch"],
        satellites=[{"name": "G12", "system": "GPS", "svid": 12, "cno": 38,
                     "elev": 45, "azim": 120, "used": True,
                     "unhealthy": False}],
        receiver="UC6580I G1B1L1E1, R6.0.0.0Build3700", rx_bytes=123456, rx_age_s=0,
        good_age_s=0, gps_boots=2, points=123456, left=12345, files=12,
        sent=98765, upload="err OSError 113", upload_err=3,
        upload_age_s=4000, uptime=93784, prev_run="11 min 40 s",
        prev_end="2026-11-01T18:00:00", wifi="connected "
        "MyVeryLongHomeNetworkName_5G", rssi=-71, pulses=3, fw="d2c6db9",
        fw_build=1793520000, ota="current", ubx="900 / 0", flash_kb=2600,
        days=["20261030", "20261031"])
    # the probe: offline 12 min, as stale() writes it, then the page's and
    # the top bar items' boxes
    lay_probe = (
        '<script>setTimeout(function () {'
        'last = Date.now() - 725000; stale();'
        'var r = [], hs = document.querySelector(".bar").children;'
        'for (var i = 0; i < hs.length; i++) { var b = hs[i].getBoundingClientRect();'
        '  if (b.width) r.push([b.left, b.right, b.top, b.bottom]); }'
        'var o = document.createElement("pre"); o.id = "probe";'
        'o.textContent = JSON.stringify({sw: document.scrollingElement.scrollWidth,'
        '  iw: innerWidth, hud: r});'
        'document.body.appendChild(o); }, 3000)</script></body>')
    with open(os.path.join(lay_d, "index.html"), "w") as f:
        f.write(page_src.replace("</body>", lay_probe))
    with open(os.path.join(lay_d, "status.json"), "w") as f:
        json.dump(lay_j, f)
    # /diag?f=&o= (the server ignores the query: both files this one, no
    # X-Diag-Size): a day of status lines and long events for the Event log
    with open(os.path.join(lay_d, "diag"), "w") as f:
        for k in range(1440):
            f.write("up %d utc 20261102T%02d%02d00Z nmea 1/0 gpsboots 0 "
                    "loops 0 sats %d/%d fix 3D_fix hdop 1.2 points 0 sent 0 "
                    "wifi connected pulses 0 mem 17000 idf 221/208 heap 62\n"
                    % (60 * k, k // 60, k % 60, 8 + k % 9, 4 + k % 5))
            if k % 97 == 5:
                f.write("wifi fail MyVeryLongHomeNetworkName_5G status 201 "
                        "after 12000 ms (+5 more)\nupload err OSError 113 "
                        "ECONNABORTED while posting the batch\n")
    # headless Chrome keeps a window 500 px wide at least: the page runs in
    # a frame of the width (its viewport, media queries included)
    for w in (375, 800):
        with open(os.path.join(lay_d, "w%d.html" % w), "w") as f:
            f.write('<!doctype html><body style="margin:0"><iframe src="/" '
                    'style="width:%dpx;height:900px;border:0"></iframe>'
                    '<script>setTimeout(function () {'
                    'var p = document.querySelector("iframe").contentDocument'
                    '.getElementById("probe"), o = document.createElement("pre");'
                    'o.id = "probe"; o.textContent = p ? p.textContent : "none";'
                    'document.body.appendChild(o); }, 4000)</script></body>'
                    % w)

    class _LayH(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    lay_srv = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(_LayH, directory=lay_d))
    threading.Thread(target=lay_srv.serve_forever, daemon=True).start()
    lay = {}
    try:
        for w in (375, 800):
            r = subprocess.run(
                [chrome, "--headless=new", "--no-sandbox", "--disable-gpu",
                 # no fonts or tiles from the internet: the same in any lab
                 "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
                 "--window-size=1000,1000", "--virtual-time-budget=6000",
                 "--dump-dom", "http://127.0.0.1:%d/w%d.html"
                 % (lay_srv.server_port, w)],
                capture_output=True, text=True, timeout=90)
            i = r.stdout.find('<pre id="probe">')
            try:
                lay[w] = json.loads(r.stdout[i + 16:r.stdout.index("</pre>", i)]
                                    .replace("&quot;", '"'))
            except ValueError:
                lay[w] = {"error": r.stdout[-300:] + r.stderr[-300:]}
    finally:
        lay_srv.shutdown()
        shutil.rmtree(lay_d, ignore_errors=True)

    def _lay_ok(m):
        h = m.get("hud", [])
        # (one line each: a squeezed item breaks its words over lines)
        # (the name and LIVE / OFFLINE at least; offline a phone drops "up")
        return (m.get("iw") and m.get("sw", 1e9) <= m["iw"] and len(h) >= 2
                and all(b[1] <= m["iw"] + 0.5 and b[3] - b[2] <= 24
                        for b in h)
                and not any(a[0] < b[1] - 0.5 and b[0] < a[1] - 0.5
                            and a[2] < b[3] - 0.5 and b[2] < a[3] - 0.5
                            for k, a in enumerate(h) for b in h[k + 1:]))

    check("PAGE-LAYOUT: no horizontal scroll at 375 and 800 px "
          "(scrollWidth <= innerWidth), long Systems values included",
          all(lay.get(w, {}).get("iw") and lay[w].get("sw", 1e9)
              <= lay[w]["iw"] for w in (375, 800)), repr(lay)[:600])
    check("PAGE-LAYOUT: offline the top bar fits the screen, "
          "each item on one line, none over another (375 and 800 px)",
          all(_lay_ok(lay.get(w, {})) for w in (375, 800)), repr(lay)[:600])


# MINMOVE-ENV: .env MIN_MOVE 0-50 m (decimals, comment), anything else keeps
saved_mm = gl.MIN_MOVE
got = []
for v in ("2.5", "0", "7 # meters", "60", "-1", "x", None):
    gl.MIN_MOVE = 1
    gl._wf._min_move_env({"MIN_MOVE": v} if v is not None else {})
    got.append(gl.MIN_MOVE)
gl.MIN_MOVE = saved_mm
check("MINMOVE-ENV: 0-50 m read (decimals, comment); invalid keeps 1",
      got == [2.5, 0.0, 7.0, 1, 1, 1, 1], repr(got))

import inspect

# WEB-LINK: the page's GPS link - bytes read, seconds since the last whole
# NMEA sentence (a bad checksum is not one), None before any
def _nm(body):
    c = 0
    for ch in body.encode():
        c ^= ch
    return ("$%s*%02X\r\n" % (body, c)).encode()
gl._rcv.reset()
j0 = json.loads(_web_json())
_junk = b"\x00\xff garbage\r\n$GPRMC,1,2*00\r\n"
_uart_rx.extend(_junk)
gl._rcv.read_uart()
j1 = json.loads(_web_json())
junk_b, junk_good = gl.st["rx_b"], gl.st["good"]
_clock[0] += 4000
s1 = _nm("GPRMC,120500.00,V,,,,,,,171026,,,N")
_uart_rx.extend(s1)
gl._rcv.read_uart()
good_at = gl.st["good"]
_clock[0] += 7000
s2 = _nm("GNRMC,120501.00,V,,,,,,,171026,,,N")
_uart_rx.extend(s2)
gl._rcv.read_uart()
ubx_at = gl.st["good"]
_clock[0] += 12000
_bad_ck = b"$GNRMC,120502.00,V,,,,,,,171026,,,N*00\r\n"
_uart_rx.extend(_bad_ck)                  # bytes came, no whole sentence
gl._rcv.read_uart()
j2 = json.loads(_web_json())
check("WEB-LINK: rx_bytes counts every byte, good_age_s only whole frames",
      j0["rx_bytes"] == 0 and j0["rx_age_s"] is None
      and j0["good_age_s"] is None
      and junk_b == len(_junk) and junk_good is None and j1["good_age_s"] is None
      and j1["rx_age_s"] == 0 and good_at is not None
      and ubx_at == good_at + 7000
      and j2["rx_bytes"] == len(_junk) + len(s1) + len(s2) + len(_bad_ck)
      and j2["good_age_s"] == 12 and j2["rx_age_s"] == 0,
      repr((j0.get("rx_bytes"), junk_b, junk_good, j1.get("good_age_s"),
            good_at, ubx_at, j2.get("rx_bytes"), j2.get("good_age_s"))))

# WEB-POS6: the position at the track line's precision for the static test
gl.st.update(pos_at=_clock[0], valid=True, lat=47.1853612, lon=18.4273049)
p_nm = json.loads(_web_json())
gl.st["valid"] = False
p_none = json.loads(_web_json())
check("WEB-POS6: pos6 %.6f, None w/o fix",
      p_nm["pos6"] == "47.185361, 18.427305"
      and p_nm["position"] == "47.18536, 18.42730"
      and p_none["pos6"] is None,
      repr((p_nm.get("pos6"), p_none.get("pos6"))))
gl._rcv.reset()

# WEB-DAYS: the day history's days for the page's picker, oldest first,
# only YYYYMMDD.trb and (older firmware's) YYYYMMDD.trk, a day once,
# listed at most every 30 s
_hd_dir = tempfile.mkdtemp()
_hd_saved = gl.HIST_DIR
gl.HIST_DIR = _hd_dir
gl._hd[1] = None
for n in ("20261031.trk", "20261029.trb", "x.trk", "2026103.trb",
          "20261030.trk.tmp", "20261028.trb.tmp", "20261030.trk",
          "20261030.trb"):
    open(os.path.join(_hd_dir, n), "w").close()
days1 = gl._hist_days()
open(os.path.join(_hd_dir, "20261101.trb"), "w").close()
_clock[0] += 10000
days2 = gl._hist_days()
_clock[0] += 25000
days3 = json.loads(_web_json())["days"]
gl.HIST_DIR = os.path.join(_hd_dir, "missing")
gl._hd[1] = None
days4 = gl._hist_days()
gl.HIST_DIR = _hd_saved
gl._hd[1] = None
shutil.rmtree(_hd_dir, ignore_errors=True)
check("WEB-DAYS: sorted YYYYMMDD days, cached 30 s, [] without the folder",
      days1 == ["20261029", "20261030", "20261031"] and days2 == days1
      and days3 == days1 + ["20261101"] and days4 == [],
      repr((days1, days2, days3, days4)))

# WEB-UPLOAD-AGE: seconds since the last accepted batch, None before one
# (and after a rejected one only)
_ua_dir = tempfile.mkdtemp()
online(_ua_dir)
make_trk(os.path.join(_ua_dir, "20261031_120000.trk"), 3)
ua0 = json.loads(_web_json())["upload_age_s"]
_post_code[0] = 422
pump()
ua1 = gl.up["ok_at"]
online(_ua_dir)
make_trk(os.path.join(_ua_dir, "20261031_130000.trk"), 3)
pump()
_clock[0] += 61000
ua2 = json.loads(_web_json())["upload_age_s"]
shutil.rmtree(_ua_dir, ignore_errors=True)
check("WEB-UPLOAD-AGE: upload_age_s None until a 2xx, then its age",
      ua0 is None and ua1 is None and ua2 == 61 and gl.up["sent"] == 3,
      repr((ua0, ua1, ua2, gl.up.get("sent"))))


# UART-PINS: the UC6580 on UART1 GPIO34 (TX) / GPIO33 (RX) at its 115200, a buffer
# that rides out HTTP calls
_uart_kw = []
_UART0 = sys.modules["machine"].UART
class _UARTSpy(_UART0):
    def __init__(self, *a, **k):
        _uart_kw.append((a, k))
        _UART0.__init__(self, *a, **k)
sys.modules["machine"].UART = _UARTSpy
try:
    gl = _reload_logger()
finally:
    sys.modules["machine"].UART = _UART0
    gl = _reload_logger()
check("UART-PINS: UART1 tx=34 rx=33 at 115200, rxbuf 8 KB",
      _uart_kw[-1] == ((1,), {"baudrate": 115200, "tx": 34, "rx": 33, "rxbuf": 8192}),
      repr(_uart_kw[-1]))

# --- review fixes (REV-n: the n-th finding of the 2026-11-01 review) ------

_rev_dir = tempfile.mkdtemp()
gl._wf.wifi_reset()
gl.LOG_DIR = _rev_dir
gl.log_reset()
gl.up_reset()

# REV-1: a silent receiver keeps its last second's valid flag; the page
# got that position as live (and the static test recorded it)
gl._rcv.reset()
gl.st.update(rx=_clock[0], pos_at=_clock[0], valid=True, fixtype=3,
             lat=47.1, lon=18.4)
r1a = json.loads(_web_json())
_clock[0] += gl._rcv.NO_DATA + 1000
r1b = json.loads(_web_json())
gl._rcv.reset()
check("REV-1: no position once the last second is older than NO_DATA",
      r1a["position"] == "47.10000, 18.40000" and r1a["pos6"] is not None
      and r1b["fix"] == "No data!" and r1b["position"] is None
      and r1b["pos6"] is None, repr((r1a.get("position"), r1b.get("fix"),
                                     r1b.get("position"))))

# REV-2: the home link dropping (a router restart) during a home stay
# keeps the stay a home stay (at_home() reads sleep_home off-line)
class _LostW(object):
    def status(self, arg=None):
        if arg:
            raise OSError(1)
        return 0                         # STAT_IDLE: the link is gone
    def isconnected(self):
        return False
r2 = []
for active in (True, False):
    gl._wf.wifi_reset()
    gl.log_reset()
    gl._wf.wifi["nets"] = [{"ssid": "home", "pw": "x", "home": True,
                        "hidden": False, "bssid": None, "ip": None}]
    gl._wf.wifi.update(wlan=_LostW(), state="connected", ssid="home", home=True,
                   last_check=gl._stamp())
    gl.log["still"]["active"] = active
    gl._wf.wifi_tick()
    r2.append((gl._wf.wifi["state"], bool(gl._wf.at_home())))
gl._wf.wifi_reset()
gl.log_reset()
check("REV-2: link lost at home: a home stay stays at home, no stay is not",
      r2 == [("lost", True), ("lost", False)], repr(r2))

# REV-3: a track file whose writes keep failing (a bad block) is left after
# WFAIL_SWITCH failures; the batch goes on in a new file, the old uploads
_r3 = tempfile.mkdtemp()
gl.LOG_DIR = _r3
gl.log_reset()
gl.start_file("20261101_100000")
gl.log["batch"].extend(trk_line(47.1, 18.4, "2026-11-01T10:00:%02dZ" % i)
                       for i in range(3))
gl.flush()
f3 = gl.log["file"]
_open3 = builtins.open
def _bad_open(name, mode="r", *a, **k):
    if name == f3 and mode != "rb":
        raise OSError(5)
    return _open3(name, mode, *a, **k)
builtins.open = _bad_open
try:
    for r in range(gl.WFAIL_SWITCH):
        gl.log["batch"].append(trk_line(47.2, 18.4,
                                        "2026-11-01T10:05:%02dZ" % r))
        gl.flush()
finally:
    builtins.open = _open3
f3b = gl.log["file"]
gl.flush()
new3 = pts_in(f3b) if f3b != f3 and os.path.exists(f3b) else None
pend3 = [os.path.basename(x) for x in gl.pending()]
check("REV-3: after WFAIL_SWITCH failed writes a new file takes the batch; "
      "the old one (3 points) is left to upload",
      f3b != f3 and new3 == 3 and pts_in(f3) == 3
      and os.path.basename(f3) in pend3 and not gl.log["batch"],
      repr((f3, f3b, new3, pend3)))
gl.LOG_DIR = _rev_dir
gl.log_reset()
shutil.rmtree(_r3, ignore_errors=True)

# REV-3b: a failing append that partly landed (half the batch, no footer)
# is cut back to the last good footer before the switch: the new file took
# the whole batch again, its first half uploaded twice (67 points, 60 new)
_r3 = tempfile.mkdtemp()
gl.LOG_DIR = _r3
gl.log_reset()
gl.start_file("20261101_100000")
gl.log["batch"].extend(trk_line(47.1, 18.4 + i * 1e-4,
                                "2026-11-01T10:00:%02dZ" % i)
                       for i in range(30))
gl.flush()
f3 = gl.log["file"]
gl.log["batch"].extend(trk_line(47.1, 18.4 + i * 1e-4,
                                "2026-11-01T10:01:%02dZ" % i)
                       for i in range(30))


class _HalfW(object):
    """A file whose longer writes land half and fail (ENOSPC)."""
    def __init__(self, f):
        self.f = f

    def seek(self, *a):
        return self.f.seek(*a)

    def tell(self):
        return self.f.tell()

    def read(self, *a):
        return self.f.read(*a)

    def write(self, data):
        if len(data) > 20:
            self.f.write(data[:len(data) // 2])
            raise OSError(28)
        return self.f.write(data)

    def close(self):
        self.f.close()


def _half_open(name, mode="r", *a, **k):
    f = _open3(name, mode, *a, **k)
    return _HalfW(f) if name == f3 and "+" in mode else f


def _trk_pts(path):
    out = []
    for line in open(path):
        if line == gl.FOOTER:
            break
        if line.count(",") == 4:
            out.append(line)
    return out


builtins.open = _half_open
try:
    for r in range(gl.WFAIL_SWITCH):
        gl.flush()
finally:
    builtins.open = _open3
f3b = gl.log["file"]
gl.flush()
p3 = [_trk_pts(f3), _trk_pts(f3b) if f3b != f3 else []]
all3 = p3[0] + p3[1]
check("REV-3b: a partly landed batch is not written twice across the "
      "WFAIL_SWITCH file change", f3b != f3 and len(p3[0]) == 30
      and len(all3) == 60 and len(set(all3)) == 60,
      "old=%d new=%d unique=%d" % (len(p3[0]), len(p3[1]), len(set(all3))))
# REV-3c: the footer cut runs after writes failed, often for want of heap:
# a MemoryError there is a failed write, not a crash (run() reset the board)
def _oom_open(name, mode="r", *a, **k):
    if "+" in mode:
        raise MemoryError
    return _open3(name, mode, *a, **k)


err0 = gl.log["err"]
builtins.open = _oom_open
try:
    try:
        gl._cut_to_footer(f3, 100, 200)
        cut_r = "ok"
    except MemoryError:
        cut_r = "MemoryError escaped"
finally:
    builtins.open = _open3
check("REV-3c: a MemoryError while cutting a failing file back to its "
      "footer is counted, not raised", cut_r == "ok"
      and gl.log["err"] == err0 + 1, cut_r)
# FOOT-SMALL: a failed append that landed no more than the footer's bytes
# left the size as it was: the end was taken as moved, the file left with
# its footer damaged (a junk keyframe counted as a point), a new file begun
_fs_dir = tempfile.mkdtemp()
gl.LOG_DIR = _fs_dir
gl.log_reset()
_fs_free = gl.free
gl.free = lambda: 10 ** 8
gl.start_file("20261116_120000")
_fs_l = [trk_line(47.5 + i * 1e-4, 19.0, "2026-11-16T12:00:%02dZ" % i) for i in range(20)]
gl.log["batch"] += _fs_l[:10]
gl.flush()
_fs_fail = [2]


class _FsW:
    def __init__(self, f):
        self.f = f

    def write(self, b):
        if _fs_fail[0] is not None:
            n_, _fs_fail[0] = _fs_fail[0], None
            self.f.write(bytes(b)[:n_])
            raise OSError(28)
        return self.f.write(b)

    def __getattr__(self, k):
        return getattr(self.f, k)


gl.open = lambda p_, m_="r": _FsW(_open3(p_, m_)) if "+" in m_ else _open3(p_, m_)
try:
    gl.log["batch"] += _fs_l[10:]
    gl.flush()                                   # 2 bytes over the footer
    gl.flush()                                   # the retry
finally:
    del gl.open
_fs_files = sorted(os.listdir(_fs_dir))
with _open3(os.path.join(_fs_dir, "20261116_120000.trb"), "rb") as f_:
    _fs_lines = [x for x in trk2gpx.trb_lines(f_.read()) if "," in x]
gl.free = _fs_free
shutil.rmtree(_fs_dir, ignore_errors=True)
check("FOOT-SMALL: a failed append of the footer's bytes at most is retried in "
      "the same file, its 20 points read back",
      _fs_files == ["20261116_120000.trb"] and len(_fs_lines) == 20,
      repr((_fs_files, len(_fs_lines))))
# CLOSE-HELD: a failed append landed part of its lines, then the stay held
# them all and _close_file moved them to a new file: the old one kept that
# part without its footer, and the same lines went up from both files
_ch_dir = tempfile.mkdtemp()
gl.LOG_DIR = _ch_dir
gl.log_reset()
gl.free = lambda: 10 ** 8
gl.start_file("20261116_130000")
_ch_l = [trk_line(47.5 + i * 1e-4, 19.0, "2026-11-16T13:00:%02dZ" % i) for i in range(20)]
gl.log["batch"] += _ch_l[:10]
gl.flush()
_fs_fail[0] = 150
_ch_hold = gl._still_hold
gl.open = lambda p_, m_="r": _FsW(_open3(p_, m_)) if "+" in m_ else _open3(p_, m_)
try:
    gl.log["batch"] += _ch_l[10:]
    gl.flush()                                   # 150 bytes land, then it fails
    _fs_fail[0] = None
    gl._still_hold = lambda: _ch_l[10][-17:-1]   # all 10 held now
    _ch_ok = gl._close_file()
finally:
    del gl.open
    gl._still_hold = _ch_hold
_ch_n = {}
for n_ in sorted(os.listdir(_ch_dir)):
    with _open3(os.path.join(_ch_dir, n_), "rb") as f_:
        _ch_n[n_] = len([x for x in trk2gpx.trb_lines(f_.read()) if "," in x])
_ch_left = len(gl.log["batch"]), (gl.log["file"] or "")[-19:]
gl.free = _fs_free
gl.log_reset()
shutil.rmtree(_ch_dir, ignore_errors=True)
check("CLOSE-HELD: the held lines move to a new file, the old file cut back to its "
      "footer: each line in one file only",
      _ch_ok and _ch_n == {"20261116_130000.trb": 10}
      and _ch_left == (10, "20261116_130010.trb"),
      repr((_ch_n, _ch_left)))
gl.LOG_DIR = _rev_dir
gl.log_reset()
shutil.rmtree(_r3, ignore_errors=True)

# FLUSH-ATOMIC: nothing allocates between a write that landed and the
# batch letting go of its lines: a MemoryError there (the last line's time
# sliced for the segment queue) left the k lines in the batch, and the
# crash handler's flush appended them a second time
_r6 = tempfile.mkdtemp()
gl.LOG_DIR = _r6
gl.log_reset()
gl.start_file("20261101_100000")
_arm6 = [False, True]


class _ArmStr(str):
    """A track line whose slices fail once armed (a heap that is gone)."""
    def __getitem__(self, i):
        if _arm6[0] and isinstance(i, slice):
            raise MemoryError("heap")
        return str.__getitem__(self, i)


class _ArmW(object):
    """A file that arms _ArmStr when it closes: the write landed."""
    def __init__(self, f):
        self.f = f

    def seek(self, *a):
        return self.f.seek(*a)

    def tell(self):
        return self.f.tell()

    def read(self, *a):
        return self.f.read(*a)

    def write(self, data):
        return self.f.write(data)

    def close(self):
        self.f.close()
        _arm6[0] = _arm6[1]                # (the first write only)
        _arm6[1] = False


l6 = [trk_line(47.1, 18.4 + i * 1e-4, "2026-11-01T10:00:%02dZ" % i)
      for i in range(10)]
gl.log["batch"].extend(l6[:5])
gl.flush()
f6 = gl.log["file"]
gl._seg_break()
gl._record(("2026-11-01T10:00:05Z", _ArmStr(l6[5])), (47.1, 18.4))
gl.log["batch"].extend(_ArmStr(x) for x in l6[6:])


def _arm_open(name, mode="r", *a, **k):
    f = _open3(name, mode, *a, **k)
    return _ArmW(f) if name == f6 and "+" in mode else f


r6 = "ok"
builtins.open = _arm_open
try:
    try:
        gl.flush()
    except MemoryError:
        r6 = "MemoryError"
        _arm6[0] = False
        gl.flush()                         # (the crash handler's)
finally:
    builtins.open = _open3
    _arm6[0] = False
p6 = _trk_pts(f6)
check("FLUSH-ATOMIC: a MemoryError after a write landed does not write "
      "its lines twice", r6 == "ok" and len(p6) == 10
      and len(set(p6)) == 10 and not gl.log["batch"]
      and gl.log["new_seg"] is False,
      repr((r6, len(p6), len(set(p6)), len(gl.log["batch"]))))
gl.LOG_DIR = _rev_dir
gl.log_reset()
shutil.rmtree(_r6, ignore_errors=True)

# WFAIL-NAME: a create that keeps failing ("wb" refused for that name)
# goes on under a new name, one second on, after WFAIL_SWITCH tries (it
# retried the same name every FLUSH, nothing written ever); a diag line
_r7 = tempfile.mkdtemp()
gl.LOG_DIR = _r7
gl.log_reset()
diag_clear()
gl.start_file("20261101_100000")
f7 = gl.log["file"]
gl.log["batch"].extend(trk_line(47.1, 18.4 + i * 1e-4,
                                "2026-11-01T10:00:%02dZ" % i)
                       for i in range(3))


def _nowb_open(name, mode="r", *a, **k):
    if name == f7 and "w" in mode:
        raise OSError(5)
    return _open3(name, mode, *a, **k)


builtins.open = _nowb_open
try:
    for r in range(gl.WFAIL_SWITCH):
        gl.flush()
finally:
    builtins.open = _open3
f7b = gl.log["file"]
gl.flush()
d7 = [x for x in diag_lines() if x.startswith("track create failing")]
check("WFAIL-NAME: a create that keeps failing goes on one second on "
      "(20261101_100001), noted in the diag log",
      f7b != f7 and f7b.endswith("20261101_100001" + os.path.splitext(f7)[1])
      and os.path.exists(f7b) and pts_in(f7b) == 3 and not gl.log["batch"]
      and len(d7) == 1, repr((f7, f7b, d7)))
gl.LOG_DIR = _rev_dir
gl.log_reset()
diag_clear()
shutil.rmtree(_r7, ignore_errors=True)

# FULL-QUEUE: while the flash is full nothing is recorded, and the queued
# seconds go as after a fix loss. Kept (thinned to its 8), they were written
# when space came back: the new file began an hour back, then a point every
# 6-11 min, straight lines on the map.
_fq_dir = tempfile.mkdtemp()
gl.LOG_DIR = _fq_dir
gl._rcv.reset()
gl.log_reset()
gl.up_reset()
gl._wf.wifi.update(state="offline")
settled()
_fq_s = [0]


def _fq_pub(north):
    _clock[0] += 1000
    s_ = _fq_s[0]
    _fq_s[0] += 1
    gl.st.update(valid=True, date="2026-10-18",
                 time="%02d:%02d:%02d" % (8 + s_ // 3600, (s_ // 60) % 60, s_ % 60),
                 lat=47.5 + north * 9e-6, lon=19.0, alt=100.0, hdop=1.0, hdop_at=_clock[0],
                 status="A", quality=1, fixtype=3, speed=20.0, std=None, std_at=None, epochs=5)
    gl._rcv._published(_clock[0])
    gl.log_tick()


_fq_free = gl.free
try:
    for i in range(90):
        _fq_pub(i * 15)
    _fq_room = [10 ** 7]
    gl.free = lambda: _fq_room[0]
    _fq_room[0] = 1000                   # full
    for i in range(1200):                # 20 min of driving while full
        _fq_pub(1350 + i * 15)
    _fq_room[0] = 10 ** 7
    gl.log["full_check"] = None
    gl.log_tick()
    for i in range(5):
        _fq_pub(1350 + (1200 + i) * 15)
    fq_times = [ln.strip()[-16:] for ln in gl.log["batch"]]
finally:
    gl.free = _fq_free
gl.flush()
fq_files = sorted(os.listdir(_fq_dir))
fq_ok = (not [n for n in fq_files if "080130" < n[9:15] < "082130"]
         and fq_times and fq_times[0] >= "20261018T082130Z"
         and all(b_ > a_ for a_, b_ in zip(fq_times, fq_times[1:])))
check("FULL-QUEUE: after a full flash the new points start at the present second, none "
      "of the seconds queued while it was full, in the batch or in a file", fq_ok,
      repr((fq_times[:6], fq_files)))
gl.log_reset()
shutil.rmtree(_fq_dir, ignore_errors=True)

# WFAIL-MEM: a later chunk out of memory is no failing file. It was counted as
# a write failure: three in a row left a good file for a new one ("track file
# failing"), the track split.
_wm_dir = tempfile.mkdtemp()
gl.LOG_DIR = _wm_dir
gl.log_reset()
diag_clear()
gl.start_file("20261115_120000")
for i in range(60):
    gl.log["batch"].append(trk_line(47.5 + i * 1e-4, 19.0, "20261115T1200%02dZ" % i))
gl.flush()
_wm_part = gl._kb_part
_wm_f = gl.log["file"]
try:
    for rnd in range(3):
        for i in range(150):
            s_ = 60 + 150 * rnd + i
            gl.log["batch"].append(trk_line(47.6 + s_ * 1e-4, 19.0,
                                            "20261115T12%02d%02dZ" % (s_ // 60, s_ % 60)))
        _wm_calls = [0]

        def _wm_p(lines, k, seg):
            _wm_calls[0] += 1
            if _wm_calls[0] == 2:
                raise MemoryError("heap")
            return _wm_part(lines, k, seg)
        gl._kb_part = _wm_p
        gl.flush()
finally:
    gl._kb_part = _wm_part
wm_state = (gl.log["wfails"], gl.log["file"] == _wm_f,
            [ln for ln in diag_lines() if "failing" in ln])
gl.flush()                               # memory back: it all lands in that file
wm_after = (gl.log["batch"], gl.log["file"] == _wm_f, sorted(os.listdir(_wm_dir)))
check("WFAIL-MEM: a chunk out of memory is not a failing file: no count, no new file, no "
      "'failing' line; the batch lands in the same file once memory is back",
      wm_state == (0, True, []) and wm_after == ([], True, ["20261115_120000.trb"]),
      repr((wm_state, wm_after)))
gl.log_reset()
diag_clear()
shutil.rmtree(_wm_dir, ignore_errors=True)

# START-EXISTS: a file of the new file's name already there (the time went
# back over a track not uploaded yet) is not overwritten: a second on
_se_dir = tempfile.mkdtemp()
gl.LOG_DIR = _se_dir
with builtins.open(os.path.join(_se_dir, "20261115_130000.trb"), "wb") as f:
    f.write(b"old track")
gl.log_reset()
gl.start_file("20261115_130000")
se_name = gl.log["file"][-19:]
with builtins.open(os.path.join(_se_dir, "20261115_130001.trb"), "wb") as f:
    f.write(b"old 2")
gl.start_file("20261115_130000")
se_name2 = gl.log["file"][-19:]
with builtins.open(os.path.join(_se_dir, "20261115_130000.trb"), "rb") as f:
    se_old = f.read()
check("START-EXISTS: a new file does not take an existing file's name (20261115_130001)",
      se_name == "20261115_130001.trb" and se_old == b"old track"
      and se_name2 == "20261115_130002.trb", repr((se_name, se_old, se_name2)))
gl.log_reset()
shutil.rmtree(_se_dir, ignore_errors=True)
gl.LOG_DIR = _rev_dir

# WERR-DIAG: track write errors (log["err"]) are in the diag log, the
# first at once, then one per WERR_EVERY (10 min): the count was shown
# nowhere
_r8w = tempfile.mkdtemp()
gl.LOG_DIR = _r8w
gl.log_reset()
diag_clear()
gl.start_file("20261101_120000")
f8w = gl.log["file"]


def _eio_open(name, mode="r", *a, **k):
    if name == f8w and mode != "rb":
        raise OSError(5)
    return _open3(name, mode, *a, **k)


n8w = []
builtins.open = _eio_open
try:
    for r in range(3):
        if r == 2:
            _clock[0] += 600000
        gl.log["wfails"] = 0               # (no WFAIL_SWITCH here)
        gl.log["batch"].append(trk_line(47.1, 18.4,
                                        "2026-11-01T12:00:%02dZ" % r))
        gl.flush()
        _clock[0] += gl.FLUSH
        n8w.append(len([x for x in diag_lines()
                        if x.startswith("track write error")]))
finally:
    builtins.open = _open3
check("WERR-DIAG: the first track write error goes to the diag log, then "
      "one per 10 min", n8w == [1, 1, 2] and gl.log["err"] == 3,
      repr((n8w, gl.log["err"], diag_lines()[-3:])))
gl.LOG_DIR = _rev_dir
gl.log_reset()
diag_clear()
shutil.rmtree(_r8w, ignore_errors=True)

# REV-6/7: a scan that raises MemoryError, or returns [] (v1.29 does on a
# failed esp_wifi_scan_start), is a failed scan: no crash, None
class _ScanW(object):
    def __init__(self, how):
        self.how = how
    def scan(self):
        if self.how == "mem":
            raise MemoryError("scan")
        return []
    def active(self, x=None):
        return True
gl._wf.wifi_reset()
gl._wf.wifi["nets"] = [{"ssid": "home", "pw": "x", "home": True,
                    "hidden": False, "bssid": None, "ip": None}]
r6 = []
for how in ("mem", "empty"):
    try:
        r6.append(gl._wf._scan_known(_ScanW(how)))
    except MemoryError:
        r6.append("raised")
try:
    gl._wf._pb_pulse_radio(_ScanW("mem"))
    r6.append("pulse ok")
except MemoryError:
    r6.append("pulse raised")
gl._wf.wifi_reset()
check("REV-6/7: scan MemoryError and an empty scan read as a failed scan",
      r6 == [None, None, "pulse ok"], repr(r6))

# REV-8: the uploaded file that cannot be deleted keeps its .pos (it was
# dropped, and the whole file went up again and again)
_r8 = tempfile.mkdtemp()
p8 = os.path.join(_r8, "20261101_110000.trk")
make_trk(p8, 3)
gl.write_offset(p8, 40)
_rm8 = os.remove
def _no_rm(path, *a):
    if path == p8:
        raise OSError(1)
    return _rm8(path, *a)
os.remove = _no_rm
try:
    try:
        gl.commit_offset(p8, 3, 100, eof=True)
        r8 = "no error"
    except OSError:
        r8 = "raised"
finally:
    os.remove = _rm8
check("REV-8: a failed delete at EOF raises and keeps the .pos",
      r8 == "raised" and os.path.exists(p8 + ".pos"), repr(r8))
shutil.rmtree(_r8, ignore_errors=True)

# REV-9: a client dribbling its request head gets WEB_HEAD_WAIT, not the
# whole WEB_DEADLINE (no NMEA is read while recv waits); UART read between
class _Drip(object):
    def __init__(self):
        self.n = 0
    def settimeout(self, t):
        pass
    def recv(self, n):
        _clock[0] += 300
        self.n += 1
        return b"x"
_uart_rx.extend(b"$GPTXT,01,01,02,hello*00\r\n")
c9 = _Drip()
t9 = _clock[0]
gl._web_end[0] = time.ticks_add(_clock[0], gl.WEB_DEADLINE * 1000)
try:
    gl._web_read(c9)
    r9 = "returned"
except OSError:
    r9 = "timed out"
finally:
    end9 = gl._web_end[0]
    gl._web_end[0] = None
took9 = _clock[0] - t9
check("REV-9: a dribbling head is cut after WEB_HEAD_WAIT, the deadline "
      "restored, the UART read meanwhile",
      r9 == "timed out" and took9 <= 1300 and not _uart_rx
      and end9 == time.ticks_add(t9, gl.WEB_DEADLINE * 1000),
      repr((r9, took9, len(_uart_rx))))
del _uart_rx[:]

# REV-11: counters stay small ints (heap longs every loop after 12 days);
# "good" ages out with the other receiver stamps
_gck._up[:] = [0, _clock[0], 0]
c11 = _clock[0]
for d in range(20):
    c11 += 86400000
    up11 = gl.uptime_s(c11)
small11 = _gck._up[0] < (1 << 30) and len(_gck._up) == 3 and 0 <= _gck._up[2] < 1000
gl._rcv.reset()
gl.st["rx_b"] = 0x3FFFFFF0
_uart_rx.extend(b"$" * 32)
gl._rcv.read_uart()
rx11 = gl.st["rx_b"]
del _uart_rx[:]
gl._rcv.reset()
gl.st["good"] = _clock[0]
_clock[0] += _gck.TICKS_CAP + 1000
gl._rcv._stamps_old(_clock[0])
good11 = gl.st["good"]
gl._rcv.reset()
_gck._up[:] = [0, _clock[0], 0]
check("REV-11: uptime in seconds + ms (20 days), the byte count wraps at "
      "2^30, good cleared after TICKS_CAP",
      up11 == 20 * 86400 and small11 and rx11 == 16 and good11 is None,
      repr((up11, list(_gck._up), rx11, good11)))

# REV-12: trk2gpx stops at the footer (bytes after it are left over from a
# longer older write)
g12 = trk2gpx.convert(["#TRK1\n", "47.1,18.4,1,1,20261026T100000Z\n",
                       "#END\n", "47.9,18.9,1,1,20261026T095959Z\n"], "x")
check("REV-12: trk2gpx ignores what follows #END",
      g12.count("<trkpt") == 1 and "47.9" not in g12, g12[-200:])

# REV-13: a receiver restart read during an answered setup keeps the wait
# _gps_restarted set (a storm's GPS_STORM_WAIT), not GPS_RETRY again
gl._rcv.reset()
_uart_rx[:] = []
gl.st["storm_at"] = _clock[0]
_real_uart = gl._rcv.uart


class _UcRestart(_UcUart):
    said = False

    def write(self, data):
        n = super().write(data)
        if not self.said:                 # the banner with the first answer
            self.said = True
            _uart_rx.extend(b"FWVer R6.0.0.0Build3700\r\n")
        return n


gl._rcv.uart = _UcRestart()
try:
    gl._rcv.gps_setup()
    b13 = gl.st["gps_boots"]
finally:
    gl._rcv.uart = _real_uart
    _uart_rx[:] = []
w13 = gl.st["setup_wait"]
gl._rcv.reset()
check("REV-13: a restart during the setup keeps the storm wait",
      b13 == 1 and w13 == gl._rcv.GPS_STORM_WAIT, repr((b13, w13)))

# REV-14: an interface that failed to come up at boot is made again after
# the backoff (it stayed down for good)
gl._wf.wifi_reset()
gl._wf.wifi["nets"] = [{"ssid": "home", "pw": "x", "home": True,
                    "hidden": False, "bssid": None, "ip": None}]
gl._wf.wifi.update(state="error", wlan=None, last_check=gl._stamp())
gl._wf.wifi_tick()
early14 = gl._wf.wifi["wlan"]
_clock[0] += gl._wf.wifi["backoff"] + 1000
gl._wf.wifi_tick()
made14 = gl._wf.wifi["wlan"] is not None
gl._wf.wifi_reset()
check("REV-14: WLAN made again after the backoff, not before",
      early14 is None and made14, repr((early14, made14)))


# REV-16: an append after one cut short (half a line, no newline) starts
# on a new line: no ghost point glued from the two
_r16 = tempfile.mkdtemp()
_hd16 = gl.HIST_DIR
gl.HIST_DIR = _r16
with open(os.path.join(_r16, "20261101.trk"), "w") as f:
    f.write("47.100000,18.400000,1,2,1,20261101T100000Z\n47.4979")
hist_add(["47.200000,18.500000,1,2,1,20261101T100001Z\n"], 1)
with open(os.path.join(_r16, "20261101.trk")) as f:
    h16 = f.read()
p16 = os.path.join(_r16, "20261101_100000.trk")
make_trk(p16, 2)
with open(p16 + ".bad", "w") as f:
    f.write("47.4979")
gl._append_bad(p16, 0, os.path.getsize(p16))
with open(p16 + ".bad") as f:
    b16 = f.read()
gl.HIST_DIR = _hd16
shutil.rmtree(_r16, ignore_errors=True)
check("REV-16: hist and .bad appends after a cut line start a new line",
      h16.endswith("\n47.4979\n47.200000,18.500000,1,2,1,20261101T100001Z\n")
      and b16.startswith("47.4979\n52.500000,13.400000,"),
      repr((h16[-80:], b16[:60])))

# WIFI-DIAG: a drop, the failed tries and the way back go to the diag log
# (only the console had them: a drop at home could not be explained from
# the page), one line of a kind per WIFI_DIAG_GAP, the rest counted
class _GoneW(object):
    def status(self, arg=None):
        if arg:
            raise OSError(1)
        return 0
class _BackW(object):
    def ifconfig(self):
        return ("192.168.1.60", "255.255.255.0", "192.168.1.1", "1.1.1.1")
    def status(self, arg=None):
        return -63 if arg == "rssi" else 3
_wd_saved = gl.DIAG
gl.DIAG = 60000
diag_clear()
gl._wf.wifi_reset()
gl.log_reset()
gl._wf.wifi["nets"] = [{"ssid": "home", "pw": "x", "home": True,
                    "hidden": False, "bssid": None, "ip": None}]
gl._wf.wifi.update(wlan=_GoneW(), state="connected", ssid="home", home=True,
               rssi=-61, last_check=gl._stamp())
gl._wf.wifi_tick()
gl._wf._mark_failed(b"home", "status 202 after 7000 ms")
_clock[0] += 1000
gl._wf._mark_failed(b"home", "status 202 after 7000 ms")
_clock[0] += gl.WIFI_DIAG_GAP
gl._wf._mark_failed(b"home", "status 201 after 300 ms")
_clock[0] += 125000
gl._wf._wifi_got_ip(_BackW())
wd = [l for l in diag_lines() if l.startswith("wifi ")]
gl.DIAG = _wd_saved
diag_clear()
gl._wf.wifi_reset()
check("WIFI-DIAG: lost (ssid, rssi), fails rate-limited with the count, "
      "back (after, tries, rssi) in the diag log",
      wd == ["wifi lost home rssi -61",
             "wifi fail home status 202 after 7000 ms",
             "wifi fail home status 201 after 300 ms (+1 more)",
             "wifi back home after 7 min 06 s, 3 failed tries, rssi -63"],
      repr(wd))

# --- OTA: manifest, HMAC, slot write, rollback (OTA-*) ----------------------
import hmac as _hmac_mod
import hashlib as _hl
for key, msg in ((b"k", b"m"), (b"x" * 64, b"abc"), (b"y" * 100, b"1|2|3")):
    want = _hmac_mod.new(key, msg, _hl.sha256).hexdigest()
    if gl._hmac_hex(key, msg) != want:
        break
check("OTA-HMAC: HMAC-SHA256 as Python's hmac (short, 64-byte, long key)",
      gl._hmac_hex(key, msg) == want, key[:4])


class _FakePart(object):
    def __init__(self, name, size):
        self.name, self.mem = name, bytearray(b"\0" * size)
        self.boot = False
        self.writes = 0
    def info(self):
        return (0, 16, 0x10000, len(self.mem), self.name, False)
    def writeblocks(self, blk, buf):
        o = blk * 4096
        self.mem[o:o + len(buf)] = buf
        self.writes += 1
    def readblocks(self, blk, buf):
        o = blk * 4096
        buf[:] = self.mem[o:o + len(buf)]
    def set_boot(self):
        _ota_log.append(("boot", self.name))
        self.boot = True
    def get_next_update(self):
        return _slots[1] if self is _slots[0] else _slots[0]


_boot_part = [None]                     # Partition(BOOT) when not RUNNING
_running = [0]                          # the running slot's index in _slots


class _FakeEsp32(object):
    class Partition(object):
        RUNNING = 1
        BOOT = 0
        def __new__(cls, which):
            if which == cls.BOOT and _boot_part[0] is not None:
                return _boot_part[0]
            return _slots[_running[0]]
        @staticmethod
        def mark_app_valid_cancel_rollback():
            _ota_log.append(("valid",))


_ota_log = []
_slots = [_FakePart("ota_0", 65536), _FakePart("ota_1", 65536)]
_ota_dir = tempfile.mkdtemp()
_ota_saved = (gl.esp32, gl.HTTP_GET, gl.OTA_URL, gl.OTA_KEY, gl.FW_BUILD,
              gl.FW_COMMIT, gl.OTA_PENDING, gl.OTA_BAD, gl.machine.reset,
              gl.DIAG, gl.OTA_TRIES, gl.OTA_PAGES)
_ota_saved2 = (gl.OTA_MARK, gl.OTA_SHADOW, gl.OTA_DL)
_ota_saved_clock = gl.log["clock"]
gl.esp32 = _FakeEsp32
gl.OTA_PENDING = os.path.join(_ota_dir, "ota.pending")
gl.OTA_BAD = os.path.join(_ota_dir, "ota.bad")
gl.OTA_TRIES = os.path.join(_ota_dir, "ota.tries")
gl.OTA_MARK = os.path.join(_ota_dir, "ota.mark")
gl.OTA_DL = os.path.join(_ota_dir, "ota.dl")
gl.OTA_SHADOW = (os.path.join(_ota_dir, "gps_logger.mpy"),
                 os.path.join(_ota_dir, "gps_logger.py"))
gl.OTA_PAGES = (os.path.join(_ota_dir, "web.html"),
                os.path.join(_ota_dir, "web.html.gz"))
gl.machine.reset = lambda: _ota_log.append(("reset",))
gl.DIAG = 60000
_img = bytes((i * 7) & 255 for i in range(10000))      # 2 blocks + a tail
_page = b"<html>new page</html>"
_files = {}


def _ota_get(url, sink, limit):
    body = _files.get(url)
    if body is None:
        return 404
    if len(body) > limit:
        raise ValueError("too big")
    for i in range(0, len(body), 1000):
        sink(memoryview(body)[i:i + 1000])
    return 200


def _manifest(build, img=_img, key=b"secret", **kw):
    page_path = os.path.join(_ota_dir, "web.html.gz")
    m = {"build": build, "commit": "abc%04d" % build, "size": len(img),
         "sha256": _hl.sha256(img).hexdigest(), "url": "micropython.bin",
         "board": gl.OTA_BOARD,
         "files": [{"path": page_path, "size": len(_page),
                    "sha256": _hl.sha256(_page).hexdigest(),
                    "url": "web.html.gz"}]}
    m["expires"] = 1 << 30               # (2054: no test clock gets there)
    m.update(kw)
    return gl._ota_sign(key, m)


def _serve(m, img=_img):
    _files.clear()
    _files["http://ota.lan/gps/manifest.json"] = json.dumps(m).encode()
    _files["http://ota.lan/gps/micropython.bin"] = img
    _files["http://ota.lan/gps/web.html.gz"] = _page


def _ota_reset():
    del _ota_log[:]
    _boot_part[0] = None
    for sl in _slots:
        sl.mem[:] = b"\0" * len(sl.mem)
        sl.boot = False
    for f in (gl.OTA_PENDING, gl.OTA_BAD, gl.OTA_TRIES, gl.OTA_DL,
              gl.OTA_MARK or os.path.join(_ota_dir, "-"),
              os.path.join(_ota_dir, "web.html.gz"),
              os.path.join(_ota_dir, "web.html.gz.new")):
        try:
            os.remove(f)
        except OSError:
            pass
    gl.ota.update(state="idle", pend=None, pend_at=None, wifi_seen=False,
                  at=None, paths=[], failed=None, last_err=None, said=None,
                  held_at=None, held_ok=None, stuck=False)
    diag_clear()


try:
    gl.HTTP_GET = _ota_get
    gl.OTA_URL, gl.OTA_KEY = "http://ota.lan/gps/manifest.json", b"secret"
    gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
    # a newer signed build: written to the other slot, read back, the page
    # replaced, set to boot, pending noted, the board reset
    _ota_reset()
    e = 1000000
    _serve(_manifest(200, expires=e))
    _ota_saved_ntp = gl._ntp[0]
    fresh_states = []
    try:
        gl.log["clock"] = gl._ntp[0] = None
        gl._ota_check()
        fresh_states.append(gl.ota["state"])
        gl._ntp[0] = (e - 10, gl._stamp())
        gl._ota_check()
        fresh_states.append(gl.ota["state"])
        gl.log["clock"] = (e + 10, gl._stamp())
        gl._ota_check()
        fresh_states.append(gl.ota["state"])
    finally:
        gl._ntp[0] = _ota_saved_ntp
    check("OTA-GNSS-TIME: no clock or NTP alone cannot authorize a signed "
          "update; GNSS past expiry refuses it before writing or booting",
          fresh_states == ["waiting for GNSS time", "waiting for GNSS time", "expired"]
          and not any(_slots[1].mem) and not _ota_log
          and not os.path.exists(gl.OTA_PENDING),
          repr((fresh_states, _ota_log)))
    _serve(_manifest(200, expires=e + 60))
    gl._ota_check()
    slot = _slots[1].mem
    page_p = os.path.join(_ota_dir, "web.html.gz")
    with open(page_p + ".new", "rb") as f:
        page_ok = f.read() == _page and not os.path.exists(page_p)
    with open(gl.OTA_PENDING) as f:
        pend = f.read()
    check("OTA-INSTALL: a newer signed build goes to the other slot (0xFF "
          "padded), the page is staged (.new), the slot boots, pending noted",
          bytes(slot[:len(_img)]) == _img
          and bytes(slot[len(_img):12288]) == b"\xff" * (12288 - len(_img))
          and bytes(_slots[0].mem[:10]) == b"\0" * 10 and page_ok
          and _ota_log == [("boot", "ota_1"), ("reset",)]
          and pend == "200 abc0200\n" + page_p
          and any("ota abc0200 installed (was abc0100)" in l
                  for l in diag_lines()),
          repr((_ota_log, pend, diag_lines()[-2:])))
    # OTA-INSTALL-OTA1: every second update runs from ota_1 and goes into
    # ota_0 (the fake ran from ota_0 only: a next slot hard-coded passed);
    # the new build booted from there is pending, the old slot untouched
    _o1 = []
    try:
        _running[0] = 1
        gl.FW_BUILD, gl.FW_COMMIT = 200, "abc0200"
        _ota_reset()
        _slots[1].mem[:4] = b"OLD!"
        _serve(_manifest(300))
        gl._ota_check()
        _o1.append((bytes(_slots[0].mem[:len(_img)]) == _img,
                    bytes(_slots[1].mem[:4]), list(_ota_log)))
        _running[0] = 0                  # (the reset: ota_0 boots)
        gl.FW_BUILD, gl.FW_COMMIT = 300, "abc0300"
        gl.ota_boot()
        _o1.append(gl.ota["state"])
    finally:
        _running[0] = 0
        gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
    check("OTA-INSTALL-OTA1: running from ota_1 the build goes into ota_0, "
          "that slot boots, the new build is pending there",
          _o1 == [(True, b"OLD!", [("boot", "ota_0"), ("reset",)]), "pending"],
          repr(_o1))
    # refused: an older/equal build, a bad HMAC, a sha256 that does not
    # match, too big for the slot, a failed build, no OTA slot
    states = []
    for case in ("old", "hmac", "sha", "big", "bad", "noslot", "404"):
        _ota_reset()
        if case == "old":
            _serve(_manifest(100))
        elif case == "hmac":
            _serve(_manifest(200, key=b"wrong"))
        elif case == "sha":
            _serve(_manifest(200), img=_img[:-1] + b"x")
        elif case == "big":
            big = b"z" * 70000
            _serve(_manifest(200, img=big), img=big)
        elif case == "bad":
            with open(gl.OTA_BAD, "w") as f:
                f.write("200\n")
            _serve(_manifest(200))
        elif case == "noslot":
            gl.esp32 = None
            _serve(_manifest(200))
        else:
            _files.clear()
        try:
            gl._ota_check()
        except Exception as e:
            states.append(("raised", repr(e)))
        else:
            states.append(gl.ota["state"])
        gl.esp32 = _FakeEsp32
        if _ota_log:
            states.append(list(_ota_log))
    check("OTA-REFUSE: older build, bad HMAC, sha256 mismatch, too big, a "
          "failed build (its own state 'bad <commit>', not 'current': the "
          "page said up to date), no slot API, no manifest: nothing boots",
          states == ["current", "bad hmac", "bad image", "too big",
                     "bad abc0200", "no ota slot", "manifest 404"],
          repr(states))

    # pending: valid after OTA_VALID_AFTER with WiFi and the manifest read
    # (the staged page goes up); no WiFi in OTA_HEALTH: a reset (no
    # set_boot: the bootloader aborts the pending image), a try (OTA-NOWIFI);
    # the old build at boot is a rollback, blamed unless the board was
    # powered off
    page_p = os.path.join(_ota_dir, "web.html.gz")
    res = []
    for wifi_ok in (True, False):
        _ota_reset()
        _serve(_manifest(200))
        gl.FW_BUILD, gl.FW_COMMIT = 200, "abc0200"
        with open(page_p, "wb") as f:
            f.write(b"old page")
        with open(page_p + ".new", "wb") as f:
            f.write(_page)
        with open(gl.OTA_PENDING, "w") as f:
            f.write("200 abc0200\n" + page_p)
        gl.ota_boot()
        gl._wf.wifi_reset()
        gl._wf.wifi["state"] = "connected" if wifi_ok else "not found"
        gl.ota_tick(_clock[0])
        early = list(_ota_log)
        _clock[0] += gl.OTA_VALID_AFTER + 1000
        gl.ota_tick(_clock[0])
        mid = (list(_ota_log), gl.ota["state"])
        _clock[0] += gl.OTA_HEALTH
        gl.ota_tick(_clock[0])
        with open(page_p, "rb") as f:
            page = f.read()
        res.append((early, mid, list(_ota_log), gl.ota["state"],
                    os.path.exists(gl.OTA_PENDING), gl._ota_bad(), page,
                    os.path.exists(page_p + ".new")))
    rb = []
    for cause in (2, 1):                 # a hard reset, then a power-on
        _ota_reset()
        gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
        with open(page_p + ".new", "wb") as f:
            f.write(_page)
        with open(gl.OTA_PENDING, "w") as f:
            f.write("200 abc0200\n" + page_p)
        if cause == 2:                   # the new build crashed (run())
            with open(gl.OTA_MARK, "w") as f:
                f.write("crash")
        _reset_cause[0] = cause
        gl.ota_boot()
        rb.append((gl.ota["pend"], gl.ota["state"],
                   os.path.exists(gl.OTA_PENDING), gl._ota_bad(),
                   os.path.exists(page_p + ".new"), list(_ota_log),
                   [l for l in diag_lines() if l.startswith("ota ")]))
    _reset_cause[0] = 1
    _ota_reset()
    gl.ota_boot()                        # no pending note: confirm the image
    plain = list(_ota_log)
    check("OTA-HEALTH: valid after OTA_VALID_AFTER with WiFi, the staged "
          "page goes up; no WiFi in OTA_HEALTH resets without set_boot "
          "(a try, staged page dropped)",
          res[0][:2] == ([], ([("valid",)], "ok"))
          and res[0][3:] == ("ok", False, [], _page, False)
          and res[1][1] == ([], "pending")
          and res[1][2] == [("reset",)]
          and res[1][4:] == (False, [], b"old page", False),
          repr(res))
    check("OTA-ROLLBACK: the old build at boot after a crash is a "
          "bootloader rollback (bad); after a power-off tried again; the "
          "running image is confirmed; a plain boot confirms it too",
          rb[0][:6] == (None, "rolled back", False, [200], False, [("valid",)])
          and "rolled back by the bootloader" in rb[0][6][-1]
          and rb[1][:6] == (None, "rolled back", False, [], False, [("valid",)])
          and "after a power-off" in rb[1][6][-1]
          and plain == [("valid",)],
          repr((rb, plain)))
    # OTA-STAGED: a power cut between the pending note and set_boot (it
    # hashes the 2 MB image first) was a try for a build that never ran
    # (two such a day's hold); the mark "staged" says it was cut: dropped,
    # no try. Set to boot and not run yet still boots it (OTA-UNBOOTED)
    _ota_reset()
    gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
    with open(page_p + ".new", "wb") as f:
        f.write(_page)
    with open(gl.OTA_PENDING, "w") as f:
        f.write("200 abc0200\n" + page_p)
    with open(gl.OTA_MARK, "w") as f:
        f.write("staged")
    _reset_cause[0] = 1
    gl.ota_boot()
    os_st = (gl.ota["state"], gl._ota_tries(), os.path.exists(gl.OTA_PENDING),
             os.path.exists(gl.OTA_MARK), os.path.exists(page_p + ".new"),
             [l for l in diag_lines() if l.startswith("ota ")][-1:])
    check("OTA-STAGED: an install cut before set_boot is dropped, no try for a build "
          "that never ran",
          os_st[:5] == ("install cut", (None, 0), False, False, False)
          and "install cut" in os_st[5][0], repr(os_st))
    # OTA-ORPHAN: a power cut while a page was staged left its .tmp / .new
    # (~26 KB) with no note to name it: a boot without a note drops them
    _ota_reset()
    for x_ in (page_p + ".tmp", page_p + ".new"):
        with open(x_, "wb") as f:
            f.write(b"x" * 100)
    gl.ota_boot()
    check("OTA-ORPHAN: a boot without a note removes staged page files left by a cut",
          not os.path.exists(page_p + ".tmp") and not os.path.exists(page_p + ".new"),
          repr(sorted(os.listdir(_ota_dir))))
    # OTA-NOFLASH: the pages would not fit: refused before the 2 MB download
    # (it failed halfway, after it, every OTA_RETRY)
    _ota_reset()
    _serve(_manifest(200))
    gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
    _nf_free = gl.free
    gl.free = lambda: gl.MIN_FREE
    _nf_gets = []
    gl.HTTP_GET = lambda u_, s_, l_: (_nf_gets.append(u_), _ota_get(u_, s_, l_))[1]
    try:
        gl._ota_check()
    finally:
        gl.free = _nf_free
        gl.HTTP_GET = _ota_get
    check("OTA-NOFLASH: no room for the pages: 'no flash for page', only the manifest read",
          gl.ota["state"] == "no flash for page" and len(_nf_gets) == 1
          and _ota_log == [], repr((gl.ota["state"], _nf_gets, _ota_log)))
    # OTA-CONFIRMED: once mark_app_valid went through, a crash or a stop no
    # longer writes over "valid" and a guarded tick's bug no longer raises
    # (a MemoryError's pause in _ota_done, then an upload bug: "crash" over
    # "valid", the next boot ran the health check again and "rolled back"
    # the same image, the old page and module back)
    _ota_reset()
    gl.FW_BUILD, gl.FW_COMMIT = 200, "abc0200"
    with open(gl.OTA_PENDING, "w") as f:
        f.write("200 abc0200\n")
    with open(gl.OTA_MARK, "w") as f:
        f.write("valid")
    gl.ota.update(pend=200, pend_at=_clock[0], confirmed=True)
    gl._ota_mark("crash")
    _oc_mark = gl._ota_mark_get()
    try:
        gl._guarded("oc", lambda: (_ for _ in ()).throw(ValueError("an upload bug")))
        _oc_raised = False
    except ValueError:
        _oc_raised = True
    gl._tick_bug.pop("oc", None)
    gl.ota.update(confirmed=False)
    try:
        gl._guarded("oc", lambda: (_ for _ in ()).throw(ValueError("a bug")))
        _oc_raised2 = False
    except ValueError:
        _oc_raised2 = True
    gl._tick_bug.pop("oc", None)
    gl.ota.update(pend=None)
    gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
    check("OTA-CONFIRMED: a confirmed image keeps 'valid' and its ticks' bugs are guarded; "
          "an unconfirmed pending one still raises",
          (_oc_mark, _oc_raised, _oc_raised2) == ("valid", False, True),
          repr((_oc_mark, _oc_raised, _oc_raised2)))
    # OTA-CUT-COUNT: an install a reset cut (no note, or "staged" before
    # set_boot) left nothing: a brownout under the download reinstalled it
    # 120 s after every boot (600 slot erases a day). OTA_DL counts them:
    # OTA_RETRY before the next, every OTA_CUT_PER_TRY-th a try; an install
    # that ends (installed, bad image) removes it
    _cc = []
    for n_ in (1, gl.OTA_CUT_PER_TRY):
        _ota_reset()
        gl.ota["failed"] = None
        with open(gl.OTA_DL, "w") as f:
            f.write("200 %d" % n_)
        gl.ota_boot()
        _cc.append(((gl.ota.get("failed") or (None, None, None))[2], gl._ota_tries()))
    _ota_reset()
    _serve(_manifest(200))
    gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
    gl._ota_check()
    _cc.append((os.path.exists(gl.OTA_DL), [x_ for x_ in _ota_log if x_[0] == "reset"]))
    with open(gl.OTA_DL, "w") as f:
        f.write("200 1")
    _ota_reset()
    _serve(_manifest(200), img=_img[:-1] + b"X")     # (the sha256 fails)
    with open(gl.OTA_DL, "w") as f:
        f.write("200 1")
    gl._ota_check()
    _cc.append((os.path.exists(gl.OTA_DL), gl.ota["state"]))
    check("OTA-CUT-COUNT: a cut install waits OTA_RETRY, every OTA_CUT_PER_TRY-th is a try; "
          "an install that ends drops the count",
          _cc[0] == ("install cut", (None, 0)) and _cc[1] == ("install cut", (200, 1))
          and _cc[2] == (False, [("reset",)]) and _cc[3][0] is False, repr(_cc))
    # OTA-CUT-ONCE: a cut is counted at the first boot after it only (the
    # note marked counted); before, each later boot counted it again: a try
    # each time, and an odd try count lifted the hold (24 h, 0, 48 h by how
    # often the board rebooted). A note of the running build (a reset after
    # set_boot) is no cut: dropped, nothing said
    _co, _co_d = [], []
    _co_dw = gl._diag_write
    try:
        gl._diag_write = lambda m_: _co_d.append(m_)
        gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
        _ota_reset()
        with open(gl.OTA_DL, "w") as f:
            f.write("200 %d" % gl.OTA_CUT_PER_TRY)
        for _ in range(4):
            gl.ota["failed"] = None
            gl.ota_boot()
            _co.append((gl._ota_tries(),
                        (gl.ota.get("failed") or (None, None, None))[2]))
        _co_n = sum(1 for m_ in _co_d if "install cut by a reset" in m_)
        with open(gl.OTA_DL, "w") as f:
            f.write("100 1")
        os.remove(gl.OTA_TRIES)          # (the cut's try: not this case's)
        gl.ota["failed"] = None
        del _co_d[:]
        gl.ota_boot()
        _co_own = (os.path.exists(gl.OTA_DL), gl.ota.get("failed"),
                   [m_ for m_ in _co_d if "install cut" in m_])
        with open(gl.OTA_DL, "w") as f:  # (an older build's: a newer one
            f.write("50 2")              # flashed over USB since)
        gl.ota["failed"] = None
        gl.ota_boot()
        _co_old = (os.path.exists(gl.OTA_DL), gl.ota.get("failed"))
        # (a rollback: the install booted, no cut; its note left, the next
        # boot counted one)
        _ota_reset()
        with open(gl.OTA_PENDING, "w") as f:
            f.write("200 abc0200\n")
        with open(gl.OTA_DL, "w") as f:
            f.write("200 1")
        gl.ota_boot()
        _co_old += (gl.ota.get("state"), os.path.exists(gl.OTA_DL))
    finally:
        gl._diag_write = _co_dw
    check("OTA-CUT-ONCE: a cut install counted once (one try, one diag line) "
          "however often the board boots before the next install; the running "
          "build's note is dropped, no cut",
          _co == [((200, 1), "install cut")] * 4 and _co_n == 1
          and _co_own == (False, None, [])
          and _co_old == (False, None, "rolled back", False),
          repr((_co, _co_n, _co_own, _co_old)))
    # GAP-STAGED-WRITE: the install writes "staged" before set_boot and
    # removes it once set_boot is through (OTA-STAGED wrote it by hand)
    _ota_reset()
    _serve(_manifest(200))
    gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
    _sw_marks = []
    _sw_sb = _FakePart.set_boot

    def _sw_set_boot(self_):
        _sw_marks.append(gl._ota_mark_get())
        return _sw_sb(self_)

    _FakePart.set_boot = _sw_set_boot
    try:
        gl._ota_check()
    finally:
        _FakePart.set_boot = _sw_sb
    check("GAP-STAGED-WRITE: 'staged' is in the mark at set_boot and gone after it",
          _sw_marks == ["staged"] and gl._ota_mark_get() is None
          and ("reset",) in _ota_log, repr((_sw_marks, gl._ota_mark_get(), _ota_log)))
    # OTA-PROBE-ERR: an earlier manifest error stayed after a read that
    # worked: the rollback's diag and ota_pend blamed the manifest
    _ota_reset()
    _serve(_manifest(200))
    gl.ota.update(probe_at=None, probe_err="manifest 404", probed=False)
    gl._ota_probe(_clock[0])
    check("OTA-PROBE-ERR: a manifest read that works clears the error before it",
          gl.ota["probed"] is True and gl.ota["probe_err"] is None,
          repr((gl.ota["probed"], gl.ota["probe_err"])))
    # OTA-PROMOTE: a staged page that cannot be renamed over the old one
    # (a file system that does not rename over an existing file) goes up
    # after the old one is removed; one that cannot go up at all is in the
    # diag log (it was silent, the new firmware served the old page)
    prom = []
    real_rename = os.rename
    for mode in ("exists", "broken"):
        _ota_reset()
        _serve(_manifest(200))
        diag_clear()
        gl.FW_BUILD, gl.FW_COMMIT = 200, "abc0200"
        with open(page_p, "wb") as f:
            f.write(b"old page")
        with open(page_p + ".new", "wb") as f:
            f.write(_page)
        with open(gl.OTA_PENDING, "w") as f:
            f.write("200 abc0200\n" + page_p)

        def _rename(a, b, mode=mode):
            if a == page_p + ".new" and (mode == "broken"
                                         or os.path.exists(b)):
                raise OSError(17)
            return real_rename(a, b)

        gl.os.rename = _rename
        try:
            gl.ota_boot()
            gl._wf.wifi_reset()
            gl._wf.wifi["state"] = "connected"
            gl.ota_tick(_clock[0])
            _clock[0] += gl.OTA_VALID_AFTER + 1000
            gl.ota_tick(_clock[0])
        finally:
            gl.os.rename = real_rename
        page = None
        if os.path.exists(page_p):
            with open(page_p, "rb") as f:
                page = f.read()
        prom.append((gl.ota["state"], page,
                     [l for l in diag_lines() if "page" in l]))
    check("OTA-PROMOTE: a page not renamed over the old one goes up after "
          "moving it aside; one that cannot go up is a diag line and the "
          "old page stays",
          prom[0][:2] == ("ok", _page) and prom[0][2] == []
          and prom[1][:2] == ("ok", b"old page") and prom[1][2]
          and "not put up" in prom[1][2][0] and page_p in prom[1][2][0],
          repr(prom))
    # OTA-PROMOTE-PLAIN: the board keeps only the gzip page now: once the
    # valid firmware has put a staged web.html.gz up, the old plain
    # web.html (~70 KB of flash) goes. Not before (a rollback keeps the old
    # firmware's files), not when the manifest names web.html itself, not
    # when the gzip could not go up
    plain_p = os.path.join(_ota_dir, "web.html")
    pp = []
    for mode in ("gz", "both", "broken", "rollback"):
        _ota_reset()
        _serve(_manifest(200))
        gl.FW_BUILD, gl.FW_COMMIT = (100, "abc0100") if mode == "rollback" \
            else (200, "abc0200")
        for p, b in ((page_p, b"old gz"), (page_p + ".new", _page),
                     (plain_p, b"old plain")):
            with open(p, "wb") as f:
                f.write(b)
        staged = [page_p]
        if mode == "both":
            with open(plain_p + ".new", "wb") as f:
                f.write(b"new plain")
            staged.append(plain_p)
        with open(gl.OTA_PENDING, "w") as f:
            f.write("200 abc0200\n" + "\n".join(staged))

        def _rename(a, b, mode=mode):
            if mode == "broken" and a == page_p + ".new":
                raise OSError(5)
            return real_rename(a, b)

        gl.os.rename = _rename
        try:
            gl.ota_boot()
            if mode != "rollback":
                gl._wf.wifi_reset()
                gl._wf.wifi["state"] = "connected"
                gl.ota_tick(_clock[0])
                _clock[0] += gl.OTA_VALID_AFTER + 1000
                gl.ota_tick(_clock[0])
        finally:
            gl.os.rename = real_rename
        pp.append((gl.ota["state"], dev_file(_ota_dir, "web.html.gz"),
                   dev_file(_ota_dir, "web.html")))
        for p in (plain_p, plain_p + ".new"):
            if os.path.exists(p):
                os.remove(p)
    check("OTA-PROMOTE-PLAIN: a promoted web.html.gz removes the old plain "
          "web.html; kept when the manifest names it, when the gzip did not "
          "go up, and after a rollback",
          pp == [("ok", _page, None), ("ok", _page, b"new plain"),
                 ("ok", b"old gz", b"old plain"),
                 ("rolled back", b"old gz", b"old plain")], repr(pp))
    # OTA-PROMOTE-ORDER: the plain page the manifest names stays whatever
    # the order (staged first, it went up before the gzip; "both" above
    # put it up last and hid a gzip that removed it anyway)
    _ota_reset()
    gl.FW_BUILD, gl.FW_COMMIT = 200, "abc0200"
    for p, b in ((page_p, b"old gz"), (page_p + ".new", _page),
                 (plain_p, b"old plain"), (plain_p + ".new", b"new plain")):
        with open(p, "wb") as f:
            f.write(b)
    gl._ota_promote([plain_p, page_p])
    po = (dev_file(_ota_dir, "web.html.gz"), dev_file(_ota_dir, "web.html"))
    for p in (plain_p, plain_p + ".new"):
        if os.path.exists(p):
            os.remove(p)
    check("OTA-PROMOTE-ORDER: a plain page the manifest names stays when it "
          "goes up before the gzip", po == (_page, b"new plain"), repr(po))
    # set_boot failing: no pending note blames a build that never ran, the
    # staged page is dropped
    _ota_reset()
    gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
    _serve(_manifest(200))
    def _sb_fail():
        raise OSError(-1)
    _slots[1].set_boot = _sb_fail
    try:
        try:
            gl._ota_check()
            sbf = "no error"
        except OSError:
            sbf = "raised"
    finally:
        del _slots[1].set_boot
    check("OTA-SETBOOT: a failed set_boot leaves no pending note, no staged "
          "page and no reset",
          sbf == "raised" and not os.path.exists(gl.OTA_PENDING)
          and not os.path.exists(page_p + ".new") and _ota_log == [],
          repr((sbf, _ota_log)))
    # OTA-MANIFEST: the HMAC covers the fields joined by "|", unescaped: a
    # manifest re-split at a "|" kept the HMAC (a page path swallowing the
    # next file; a commit swallowing the firmware fields, the page then
    # installed as the firmware). The format stays (boards in the field read
    # the same manifests); its fields are checked instead: no "|", ints,
    # 64 hex sha256, only the page paths, each once
    def _resign(x):
        try:
            gl._ota_sign(b"secret", x)
        except (TypeError, ValueError, KeyError):
            pass
        return x
    page_h = os.path.join(_ota_dir, "web.html")
    mm = _manifest(200)
    mm["files"].append({"path": page_h, "size": len(_page),
                        "sha256": _hl.sha256(_page).hexdigest(),
                        "url": "web.html.gz"})
    _resign(mm)
    f1, f2 = mm["files"]
    va = dict(mm, files=[{"path": "|".join([f1["path"], str(f1["size"]),
                                            f1["sha256"], f1["url"],
                                            f2["path"]]),
                          "size": f2["size"], "sha256": f2["sha256"],
                          "url": f2["url"]}])
    vb = {"build": 200, "commit": "|".join([
              mm["commit"], str(mm["size"]), mm["sha256"], mm["url"],
              f1["path"], str(f1["size"]), f1["sha256"], f1["url"],
              f2["path"]]),
          "size": f2["size"], "sha256": f2["sha256"], "url": f2["url"],
          "board": mm["board"], "files": [], "hmac": mm["hmac"]}
    collide = [gl._hmac_hex(b"secret", gl._ota_signed(x)) == mm["hmac"]
               for x in (va, vb)]
    odd = [va, vb]
    for k, v in (("build", "200"), ("size", 10000.0), ("sha256", "ab" * 31),
                 ("sha256", "AB" * 32), ("url", "a|b.bin"), ("commit", 7)):
        odd.append(_resign(dict(mm, **{k: v})))
    for fs in ([dict(f1, path="/main.py")], [f1, f1], [dict(f1, size="21")],
               [dict(f1, sha256="0" * 63 + "|")], [dict(f1, url="a|b")],
               ["/web.html"], {"path": f1["path"]}):
        odd.append(_resign(dict(mm, files=fs)))
    man = []
    for x in odd:
        _ota_reset()
        gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
        _serve(x)
        w0 = _slots[1].writes
        try:
            gl._ota_check()
            man.append((gl.ota["state"], list(_ota_log),
                        _slots[1].writes - w0))
        except Exception as e:
            man.append(("raised", repr(e)[:40]))
    _ota_reset()
    _serve(mm)
    gl._ota_check()
    good = list(_ota_log)
    check("OTA-MANIFEST: a re-split manifest (same HMAC), a field with '|', "
          "a non-int, a bad sha256, an unknown or repeated page is refused "
          "before any download; the published shape installs",
          collide == [True, True]
          and man == [("bad manifest", [], 0)] * len(odd)
          and good == [("boot", "ota_1"), ("reset",)],
          repr((collide, man, good)))

    # OTA-PAGEFAIL: a page that fails its sha256 (or cannot be written)
    # raised past ota["failed"]: the 2 MB firmware came again every check;
    # it waits OTA_RETRY like a bad firmware download
    _ota_reset()
    gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
    _serve(_manifest(200))
    _files["http://ota.lan/gps/web.html.gz"] = b"<html>other page</html>"
    fw = []
    for k in range(4):
        _clock[0] += gl.OTA_CHECK
        w0 = _slots[1].writes
        try:
            gl._ota_check()
        except Exception:
            pass
        fw.append(_slots[1].writes > w0)
    _clock[0] += gl.OTA_RETRY
    _files["http://ota.lan/gps/web.html.gz"] = _page
    gl._ota_check()
    check("OTA-PAGEFAIL: a page failing its sha256 is one firmware download "
          "per OTA_RETRY, not one per check; nothing boots meanwhile",
          fw == [True, False, False, False]
          and _ota_log == [("boot", "ota_1"), ("reset",)],
          repr((fw, _ota_log, gl.ota.get("failed"))))

    # GD-OTA-SHA: the page's own sha256 (same size: only the hash tells), and
    # the slot read back from flash (the stream's hash matches a bad write)
    _ota_reset()
    gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
    _serve(_manifest(200))
    _files["http://ota.lan/gps/web.html.gz"] = b"x" * len(_page)
    try:
        gl._ota_check()
    except ValueError:
        pass
    gd_page = (list(_ota_log), os.path.exists(os.path.join(_ota_dir, "web.html.gz.new")),
               os.path.exists(os.path.join(_ota_dir, "web.html.gz.tmp")))
    check("GD-OTA-PAGE: a page of the right size failing its sha256 is not staged, "
          "nothing boots", gd_page == ([], False, False), repr(gd_page))
    _ota_reset()
    _serve(_manifest(200))
    gd_rb = _slots[1].readblocks
    def _gd_bad_read(blk, buf):
        gd_rb(blk, buf)
        buf[0] ^= 1                      # what the flash holds is not what went in
    _slots[1].readblocks = _gd_bad_read
    try:
        gl._ota_check()
    finally:
        del _slots[1].readblocks
    check("GD-OTA-READBACK: a slot whose read-back differs from its sha256 is a bad "
          "image, nothing boots",
          _ota_log == [] and gl.ota["state"] == "bad image",
          repr((_ota_log, gl.ota["state"])))
    # OTA-FLASH-ERR: the last block's write (w.close) and the read-back
    # (_slot_sha) were outside the try that sets "failed": a flash error
    # there downloaded the image again every OTA_CHECK, not OTA_RETRY. A
    # failed set_boot was labelled "bad page"
    fe = []
    fe_gets = []
    def _fe_get(url, sink, limit):
        fe_gets.append(url)
        return _ota_get(url, sink, limit)
    gl.HTTP_GET = _fe_get
    try:
        for how in ("last write", "read back", "set_boot"):
            _ota_reset()
            gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
            _serve(_manifest(200))
            del fe_gets[:]
            if how == "last write":
                _fe_wb = _slots[1].writeblocks
                def _fe_w(blk, buf, _wb=_fe_wb):
                    if blk == len(_img) // 4096:     # (the tail: close())
                        raise OSError(5)
                    _wb(blk, buf)
                _slots[1].writeblocks = _fe_w
            elif how == "read back":
                def _fe_r(blk, buf):
                    raise OSError(5)
                _slots[1].readblocks = _fe_r
            else:
                def _fe_sb():
                    raise OSError(-1)
                _slots[1].set_boot = _fe_sb
            try:
                for _k in range(2):
                    try:
                        gl._ota_check()
                    except OSError:
                        pass
                    _clock[0] += gl.OTA_CHECK
            finally:
                for a_ in ("writeblocks", "readblocks", "set_boot"):
                    if a_ in _slots[1].__dict__:
                        delattr(_slots[1], a_)
            fe.append(((gl.ota.get("failed") or (0, 0, None))[2],
                       gl.ota["state"],
                       sum(1 for u in fe_gets if u.endswith(".bin")),
                       list(_ota_log)))
    finally:
        gl.HTTP_GET = _ota_get
    check("OTA-FLASH-ERR: a flash error in the last block's write or the "
          "read-back waits OTA_RETRY (one download, not one per check); a "
          "failed set_boot is 'set_boot err', not 'bad page'",
          fe == [("download err", "download err", 1, []),
                 ("download err", "download err", 1, []),
                 ("set_boot err", "set_boot err", 1, [])], repr(fe))

    # OTA-POWERON: MicroPython 1.29 reports a brownout as PWRON_RESET, so a
    # build that browned out on a weak supply was rolled back, never blamed
    # and installed again 2 min after every boot. A power-on rollback is a
    # try (OTA_TRIES): the next install waits OTA_RETRY, the
    # OTA_TRIES_MAX-th rollback holds the build (OTA-HOLD), not bad for
    # good (two power cuts in the pending window banned a good build)
    _ota_reset()
    gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
    _serve(_manifest(200))
    _ota_clk = (gl.log["clock"], gl._ntp[0])
    gl._ntp[0] = None
    pw = []
    for boot in range(5):
        gl.ota.update(state="idle", pend=None, failed=None, at=None)
        _reset_cause[0] = 1              # PWRON_RESET (a brownout too)
        gl.ota_boot()
        del _ota_log[:]
        gl.log["clock"] = ((1000000, gl._stamp()) if boot < 2 else None)
        _clock[0] += gl.OTA_FIRST
        gl._ota_check()
        first = (gl.ota["state"], ("boot", "ota_1") in _ota_log)
        if not first[1]:
            _clock[0] += gl.OTA_RETRY
            gl._ota_check()
        pw.append(first + (("boot", "ota_1") in _ota_log,))
    check("OTA-POWERON: a build rolled back at power-on (a brownout) waits "
          "OTA_RETRY, and is held (not bad) after OTA_TRIES_MAX such "
          "rollbacks, 'rolled back' on the page",
          [p[1:] for p in pw] == [(True, True), (False, True), (False, False),
                                  (False, False), (False, False)]
          and pw[1][0] == "rolled back" and pw[2][0] == "rolled back"
          and gl._ota_bad() == [] and gl._ota_tries() == (200, 2),
          repr((pw, gl._ota_bad(), gl._ota_tries())))
    # OTA-HOLD: the hold runs on UTC from the first check with a clock
    # (OTA_TRIES keeps the two words an older firmware reads until then),
    # OTA_HOLD long; after it the build is installed again; the next
    # round's hold is twice as long. The ban by tries was for good
    def _t_hold():
        out = []
        with open(gl.OTA_TRIES) as f:
            out.append(f.read().split())         # ['200', '2']: no clock
        gl.log["clock"] = (1000000, gl._stamp())
        gl.ota["failed"] = None
        del _ota_log[:]
        gl._ota_check()                          # the hold begins
        with open(gl.OTA_TRIES) as f:
            out.append((gl.ota["state"], len(f.read().split()),
                        list(_ota_log)))
        _clock[0] += (gl.OTA_HOLD - 60) * 1000
        gl._ota_check()
        out.append((gl.ota["state"], list(_ota_log)))
        _clock[0] += 120000
        gl._ota_check()                          # a day on: again
        out.append((gl.ota["state"], ("boot", "ota_1") in _ota_log))
        # rolled back by power twice more: held again, twice as long
        for _k in range(2):
            gl.ota.update(state="idle", pend=None, failed=None, at=None)
            _reset_cause[0] = 1
            gl.ota_boot()
            del _ota_log[:]
            if _k == 0:
                _clock[0] += gl.OTA_RETRY + 1000
                gl._ota_check()                  # (the 3rd install)
        gl.ota["failed"] = None
        gl._ota_check()
        _clock[0] += (gl.OTA_HOLD + 60) * 1000
        gl._ota_check()
        st1 = (gl.ota["state"], ("boot", "ota_1") in _ota_log)
        _clock[0] += gl.OTA_HOLD * 1000
        gl._ota_check()
        out.append((gl._ota_tries(), st1,
                    ("boot", "ota_1") in _ota_log, gl._ota_bad(),
                    [l for l in diag_lines() if "held" in l][-1:]))
        return out
    try:
        hd = _t_hold()
    except Exception as e:               # (the fix missing: its repr)
        hd = ("raised", repr(e)[:80])
    finally:
        gl.log["clock"], gl._ntp[0] = _ota_clk
    check("OTA-HOLD: a held build waits OTA_HOLD of UTC from the first "
          "check with a clock, then is installed again; the next hold is "
          "twice as long; never bad for good",
          hd[:4] == [["200", "2"], ("rolled back", 3, []),
                     ("rolled back", []), ("downloading", True)]
          and hd[4][:4] == ((200, 4), ("rolled back", False), True, [])
          and "4 times: held 48 h" in str(hd[4][4]),
          repr(hd))

    # OTA-NOWIFI: no WiFi in OTA_HEALTH rolled back and blamed the build
    # for good: a router outage excluded a good build forever. It is a try
    # too: the old firmware waits OTA_RETRY, the second one is bad
    _ota_reset()
    nw = []
    for k in range(2):
        gl.FW_BUILD, gl.FW_COMMIT = 200, "abc0200"
        with open(gl.OTA_PENDING, "w") as f:
            f.write("200 abc0200\n")
        gl.ota.update(state="idle", pend=None, failed=None, at=None)
        del _ota_log[:]
        gl.ota_boot()
        gl._wf.wifi_reset()
        gl._wf.wifi["state"] = "not found"
        gl.ota_tick(_clock[0])
        _clock[0] += gl.OTA_HEALTH + 1000
        gl.ota_tick(_clock[0])
        r = (list(_ota_log), gl._ota_bad())
        # the bootloader boots the old image: no pending note left
        gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
        gl.ota.update(state="idle", pend=None, failed=None, at=None)
        _reset_cause[0] = 2
        gl.ota_boot()
        _serve(_manifest(200))
        del _ota_log[:]
        _clock[0] += gl.OTA_FIRST
        gl._ota_check()
        nw.append(r + (gl.ota["state"], list(_ota_log)))
    gl._wf.wifi_reset()
    check("OTA-NOWIFI: no WiFi in OTA_HEALTH resets; the build waits "
          "OTA_RETRY and is held (not bad) after OTA_TRIES_MAX such "
          "rollbacks",
          nw == [([("reset",)], [], "rolled back", []),
                 ([("reset",)], [], "rolled back", [])]
          and gl._ota_tries() == (200, 2)
          and any(l.endswith("rolling back, held") for l in diag_lines()),
          repr((nw, gl._ota_tries())))

    # OTA-PROBE: a pending firmware is valid only once it read the manifest
    # too (HTTP 200, parsed): a build with a broken update path rolls back
    # instead of leaving the board to USB updates. Read every OTA_PROBE,
    # OTA_HEALTH as before; no OTA_URL: a build that lost it rolls back too
    # (it was confirmed with WiFi alone, the board then USB-only)
    pr = []
    gets = []
    def _counting_get(url, sink, limit):
        gets.append(url)
        return _ota_get(url, sink, limit)
    gl.HTTP_GET = _counting_get
    try:
        for mode in ("served", "404", "late", "no url"):
            _ota_reset()
            del gets[:]
            gl.FW_BUILD, gl.FW_COMMIT = 200, "abc0200"
            with open(gl.OTA_PENDING, "w") as f:
                f.write("200 abc0200\n")
            if mode == "served":
                _serve(_manifest(200))
            else:
                _files.clear()
            url = gl.OTA_URL
            if mode == "no url":
                gl.OTA_URL = None
            try:
                gl.ota_boot()
                gl._wf.wifi_reset()
                gl._wf.wifi["state"] = "connected"
                gl.ota_tick(_clock[0])
                _clock[0] += gl.OTA_VALID_AFTER + 1000
                gl.ota_tick(_clock[0])
                mid = (list(_ota_log), gl.ota["state"])
                if mode == "late":
                    _serve(_manifest(200))
                for i in range(gl.OTA_HEALTH // 5000):
                    if gl.ota["pend"] is None:
                        break            # (valid or reset: the probe's end)
                    _clock[0] += 5000
                    gl.ota_tick(_clock[0])
            finally:
                gl.OTA_URL = url
            pr.append((mode, mid, list(_ota_log), gl._ota_bad(),
                       os.path.exists(gl.OTA_PENDING), len(gets)))
    finally:
        gl.HTTP_GET = _ota_get
        gl._wf.wifi_reset()
    check("OTA-PROBE: valid after OTA_VALID_AFTER with WiFi and a manifest "
          "read; none read in OTA_HEALTH resets (a try, not bad); read "
          "every OTA_PROBE; no OTA_URL rolls back (no manifest, 'no OTA_URL')",
          [p[:5] for p in pr] == [
              ("served", ([("valid",)], "ok"), [("valid",)], [], False),
              ("404", ([], "pending"), [("reset",)], [], False),
              ("late", ([], "pending"), [("valid",)], [], False),
              ("no url", ([], "pending"), [("reset",)], [], False)]
          and pr[0][5] == 1 and pr[3][5] == 0
          and 2 <= pr[1][5] <= gl.OTA_HEALTH // gl.OTA_PROBE + 2,
          repr(pr))
    # OTA-AWAKE: until the new firmware has read the manifest the radio
    # does not sleep (a failed first probe, then the idle sleep: no retry,
    # a rollback at OTA_HEALTH, and two such marked a good build bad), and
    # no low-memory or TLS reboot aborts the pending image (the bootloader
    # rolls it back, and older firmware blames the build)
    _ota_reset()
    gl.FW_BUILD, gl.FW_COMMIT = 200, "abc0200"
    with open(gl.OTA_PENDING, "w") as f:
        f.write("200 abc0200\n")
    _files.clear()
    gl.ota_boot()
    gl._wf.wifi_reset()
    w_ = gl.network.WLAN(gl.network.STA_IF)
    gl.log_reset()
    saved_ld = gl.LOG_DIR
    gl.LOG_DIR = _ota_dir
    _resets_before = len(_ota_log)
    try:
        gl._wf._wifi_round_failed(w_)
        aw_round = gl._wf.wifi["state"]
        gl.up["enomem"] = gl.TLS_REBOOT_N
        gl._wf.wifi["home"] = True
        gl._wf.wifi["state"] = "connected"
        aw_tls = gl._tls_reboot()
        aw_low = gl._low_reboot("mem %d B", 4000, gl.LOWIDF_WAIT + 1000)
        aw_reset = list(_ota_log[_resets_before:])
    finally:
        gl.LOG_DIR = saved_ld
        gl.up["enomem"] = 0
        gl._wf.wifi["home"] = False
        gl._wf.wifi_reset()
    check("OTA-AWAKE: while a new firmware waits to read the manifest a "
          "failed round searches on (no sleep), and no TLS or low-memory "
          "reboot aborts it",
          aw_round == "not found" and gl.ota["pend"] == 200
          and aw_tls is False and aw_low is False and aw_reset == [],
          repr((aw_round, aw_tls, aw_low, aw_reset)))
    _ota_reset()
    # a reset in between keeps the state: _ota_env leaves "pending" alone
    gl.ota["state"] = "pending"
    gl._ota_env({"OTA_URL": "http://ota.lan/m.json", "OTA_KEY": "k"})
    st_keep = gl.ota["state"]
    gl.ota["state"] = "off"
    gl._ota_env({"OTA_URL": "http://ota.lan/m.json", "OTA_KEY": "k"})
    check("OTA-STATE: .env keeps a pending / rolled back state for the page",
          st_keep == "pending" and gl.ota["state"] == "idle", st_keep)

    # _raw_get: the body ends at Content-Length (TLS without close_notify
    # raised at EOF); a short body or one over the limit raises
    class _GetSock(object):
        def __init__(self, resp, eof_err=None):
            self.resp, self.rd, self.eof_err = resp, 0, eof_err
        def settimeout(self, t):
            pass
        def connect(self, a):
            pass
        def write(self, b):
            return len(b)
        def readline(self, n=-1):
            i = self.resp.find(b"\n", self.rd)
            i = len(self.resp) if i < 0 else i + 1
            if n is not None and n >= 0:
                i = min(i, self.rd + n)
            line, self.rd = self.resp[self.rd:i], i
            return line
        def readinto(self, mv):
            if self.rd >= len(self.resp):
                if self.eof_err:
                    raise self.eof_err
                return 0
            k = min(len(mv), len(self.resp) - self.rd)
            mv[:k] = self.resp[self.rd:self.rd + k]
            self.rd += k
            return k
        def close(self):
            pass
    _gs = [None]
    _gsock = types.ModuleType("socket")
    _gsock.SOCK_STREAM = 1
    _gsock.getaddrinfo = lambda h, p, a=0, b=0: [(2, 1, 6, "", (h, p))]
    _gsock.socket = lambda *a: _gs[0]
    _gsaved = (gl.socket, gl._rcv.read_uart)
    gl.socket, gl._rcv.read_uart = _gsock, lambda: None
    got = []
    try:
        body = b"y" * 3000
        _gs[0] = _GetSock(b"HTTP/1.0 200 OK\r\nContent-Length: 3000\r\n\r\n"
                          + body, eof_err=OSError(-0x7280))
        out = bytearray()
        got.append((gl._raw_get("http://h/x", out.extend, 5000),
                    bytes(out) == body))
        for resp in (b"HTTP/1.0 200 OK\r\nContent-Length: 3000\r\n\r\n" + b"y" * 10,
                     b"HTTP/1.0 200 OK\r\nContent-Length: 9000\r\n\r\n" + b"y"):
            _gs[0] = _GetSock(resp)
            try:
                gl._raw_get("http://h/x", bytearray().extend, 5000)
                got.append("ok")
            except ValueError as e:
                got.append(str(e)[:12])
        _gs[0] = _GetSock(b"HTTP/1.0 200 OK\r\n\r\nabc")
        out = bytearray()
        got.append((gl._raw_get("http://h/x", out.extend, 5000), bytes(out)))
        # GD-OTA-LIMIT: no Content-Length: the limit holds while reading
        _gs[0] = _GetSock(b"HTTP/1.0 200 OK\r\n\r\n" + b"y" * 9000)
        out = bytearray()
        try:
            gd_lim = gl._raw_get("http://h/x", out.extend, 5000)
        except ValueError as e:
            gd_lim = str(e)
        check("GD-OTA-LIMIT: a body with no length stops at the limit, not at the "
              "flash's end", gd_lim == "ota body over 5000" and len(out) <= 5000,
              repr((gd_lim, len(out))))
        # HOST-PORT: the GET's Host header too
        get_hosts = []
        for u_ in ("http://h:8080/m.json", "http://h/m.json"):
            _gs[0] = _GetSock(b"HTTP/1.0 404 Not Found\r\n\r\n")
            sent_ = []
            _gs[0].write = lambda b, s_=sent_: s_.append(bytes(b)) or len(b)
            gl._raw_get(u_, bytearray().extend, 5000)
            get_hosts.append(b"".join(sent_).split(b"\r\n")[1])
    finally:
        gl.socket, gl._rcv.read_uart = _gsaved
    check("OTA-CLEN: reads exactly Content-Length (no EOF error), short or "
          "too long raises, no length reads to EOF",
          got == [(200, True), "ota body 10 ", "ota body 900", (200, b"abc")],
          repr(got))
    check("HOST-PORT: OTA GET Host header has a non-default port",
          get_hosts == [b"Host: h:8080", b"Host: h"], repr(get_hosts))

    # when it checks: connected at home with all uploaded, OTA_FIRST after
    # boot, then OTA_CHECK; never with points waiting or away
    _ota_reset()
    gl.FW_BUILD = 100
    calls = []
    saved_check = gl._ota_check
    gl._ota_check = lambda: calls.append(_clock[0])
    try:
        gl._wf.wifi_reset()
        gl.log_reset()
        gl.up_reset()
        gl._wf.wifi.update(state="connected", home=True)
        _ot0 = _clock[0]
        gl.ota["boot_at"] = gl._stamp()
        _ota_at(_ot0 + gl.OTA_FIRST - 1000)
        n_early = len(calls)
        _ota_at(_ot0 + gl.OTA_FIRST)
        _ota_at(_ot0 + gl.OTA_FIRST + 60000)
        n_first = len(calls)
        gl._wf.wifi["home"] = False
        _ota_at(_ot0 + gl.OTA_FIRST + gl.OTA_CHECK)
        n_away = len(calls)
        gl._wf.wifi["home"] = True
        gl.up_reset()
        gl.up["left"] = 30               # points waiting in a file
        _ota_at(_ot0 + gl.OTA_FIRST + gl.OTA_CHECK)
        n_busy = len(calls)
        gl.up["left"] = 0
        gl.log["batch"].append("x")      # RAM only: flushed before a reset
        _ota_at(_ot0 + gl.OTA_FIRST + gl.OTA_CHECK)
        n_day = len(calls)
        gl.log["batch"][:] = []
    finally:
        gl._ota_check = saved_check
        gl._wf.wifi_reset()
        gl.log_reset()
    check("OTA-TICK: first check OTA_FIRST after boot, then OTA_CHECK; not "
          "away from home, not with points waiting in files (RAM is fine)",
          (n_early, n_first, n_away, n_busy, n_day) == (0, 1, 1, 1, 2),
          repr((n_early, n_first, n_away, n_busy, n_day)))

    # .env: both keys or none; JSON: fw and ota
    gl.OTA_URL = gl.OTA_KEY = None
    gl._ota_env({"OTA_URL": "http://ota.lan/m.json"})
    one = (gl.OTA_URL, gl.OTA_KEY)
    gl._ota_env({"OTA_URL": "http://ota.lan/m.json", "OTA_KEY": "k3y "})
    both = (gl.OTA_URL, gl.OTA_KEY)
    jd = json.loads(_web_json())
    check("OTA-ENV: OTA_URL and OTA_KEY both or no updates; fw/ota in JSON",
          one == (None, None) and both == ("http://ota.lan/m.json", b"k3y")
          and jd.get("fw") == gl.FW_COMMIT and "ota" in jd,
          repr((one, both, jd.get("fw"), jd.get("ota"))))

    gl.log["clock"] = (1000000, gl._stamp())  # GNSS time before install tests

    # --- OTA review 5: external resets, Ctrl-C, a shadowing .mpy, the
    # health timeout, the probe's HMAC, diag injection, the HMAC compare,
    # an upload stuck in an error ------------------------------------------
    import inspect as _insp
    gl.OTA_URL, gl.OTA_KEY = "http://ota.lan/gps/manifest.json", b"secret"
    gl.HTTP_GET = _ota_get
    page_p = os.path.join(_ota_dir, "web.html.gz")

    def _pend(build=200):
        with open(gl.OTA_PENDING, "w") as f:
            f.write("%d abc%04d\n" % (build, build))

    def _set_mark(what):
        with open(gl.OTA_MARK, "w") as f:
            f.write(what)

    def _guarded(fn):
        """A test body; one that raises (the fix missing) is its repr."""
        try:
            return fn()
        except Exception as e:
            return ("raised", repr(e)[:80])

    # OTA-EXTRESET: any reset in the pending window but a power-on (an
    # `mpremote reset`, a USB-JTAG reset, the WDT after an mpremote session
    # stopped the logger) was "rolled back by the bootloader": the build bad
    # at once. A crash (run()'s crash branch marks it in OTA_MARK) or a WDT
    # while the logger ran is still bad; anything else is a try
    def _t_ext():
        out = []
        for cause, mark in ((2, None), (0, None), (2, "stop"), (3, "stop"),
                            (2, "crash"), (3, None), (1, "crash")):
            _ota_reset()
            gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
            _pend()
            if mark:
                _set_mark(mark)
            _reset_cause[0] = cause
            gl.ota_boot()
            out.append((gl._ota_bad(), gl._ota_tries(),
                        os.path.exists(gl.OTA_MARK),
                        os.path.exists(gl.OTA_PENDING)))
        _reset_cause[0] = 1
        _ota_reset()
        gl._ota_mark("stop")             # no pending note: nothing written
        no_note = os.path.exists(gl.OTA_MARK)
        _pend()
        # the old firmware (100) back after a rollback, crashing or
        # stopped before ota_boot: not its build's note, nothing blamed
        gl._ota_mark("crash")
        gl._ota_mark("stop")
        old_run = os.path.exists(gl.OTA_MARK)
        gl._ota_mark("boot")             # its reset into the slot set
        with open(gl.OTA_MARK) as f:
            bk = f.read()
        gl._rm(gl.OTA_MARK)
        gl.FW_BUILD, gl.FW_COMMIT = 200, "abc0200"
        gl._ota_mark("crash")            # the pending build crashing
        with open(gl.OTA_MARK) as f:
            mk = f.read()
        gl.ota_boot()                    # the pending run starts: cleared
        src = _insp.getsource(gl.run)
        return (out, no_note, old_run, bk, mk, os.path.exists(gl.OTA_MARK),
                '_ota_mark("crash")' in src, '_ota_mark("stop")' in src)
    ext = _guarded(_t_ext)
    try_ = ([], (200, 1), False, False)
    bad_ = ([200], (None, 0), False, False)
    check("OTA-EXTRESET: an external reset in the pending window (hard, "
          "USB-JTAG, WDT after a Ctrl-C) is a try; a crash or a WDT while "
          "the logger ran is bad; run() marks crash / stop, only for the "
          "pending build running (the old firmware's crash blames nothing)",
          ext == ([try_] * 4 + [bad_] * 3, False, False, "boot", "crash",
                  False, True, True),
          repr(ext))

    # OTA-CAUSE: the old firmware back after a rollback (a power-off) that
    # stopped or stalled before ota_boot (Ctrl-C, then its watchdog) made
    # the next boot's WDT cause the new build's: bad for good. gps_boot
    # (before the import) notes the first boot's cause in OTA_MARK
    def _t_cause():
        import gps_boot as gb
        saved = (gb.OTA_PENDING, gb.OTA_MARK, gb.OTA_SHADOW,
                 sys.modules.get("gps_frozen"))
        gb.OTA_PENDING, gb.OTA_MARK = gl.OTA_PENDING, gl.OTA_MARK
        gb.OTA_SHADOW = gl.OTA_SHADOW
        fz = sys.modules["gps_frozen"] = types.ModuleType("gps_frozen")
        out = []
        try:
            for running, mark in ((100, None), (100, "stop"), (100, "crash"),
                                  (200, None)):
                _ota_reset()
                fz.BUILD = running
                gl.FW_BUILD, gl.FW_COMMIT = running, "abc%04d" % running
                _pend(200)
                if mark:
                    _set_mark(mark)
                _reset_cause[0] = 1          # the rollback: a power-off
                gb.unshadow()
                _reset_cause[0] = 3          # stalled: its watchdog
                gb.unshadow()
                m1 = gl._ota_mark_get()
                if running == 100:
                    gl.ota_boot()
                out.append((m1, gl._ota_bad(), gl._ota_tries()))
        finally:
            gb.OTA_PENDING, gb.OTA_MARK, gb.OTA_SHADOW = saved[:3]
            if saved[3] is None:
                sys.modules.pop("gps_frozen", None)
            else:
                sys.modules["gps_frozen"] = saved[3]
            _reset_cause[0] = 1
            gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
        return out
    cs = _guarded(_t_cause)
    check("OTA-CAUSE: the old firmware's first boot after a rollback notes "
          "its cause (a later WDT of its own is not the new build's: a try, "
          "not bad); a crash or stop mark stays; nothing for the pending "
          "build running",
          cs == [("cause 1", [], (200, 1)), ("stop", [], (200, 1)),
                 ("crash", [200], (None, 0)), (None, [], (None, 0))],
          repr(cs))

    # OTA-RAN / OTA-VALID-CAUSE: a new build that died before its own
    # ota_boot (a hang: the watchdog) left "staged", and the old firmware
    # took it for an install cut before set_boot: no try, no verdict,
    # installed again for good; it boots "ran" now. A "valid" left by a power
    # cut while confirming blocked the cause note: a later watchdog reset of
    # the old firmware made the good build bad. gps_boot.crash() leaves a
    # "valid" alone (a confirmed image)
    def _t_ran():
        import gps_boot as gb
        saved = (gb.OTA_PENDING, gb.OTA_MARK, gb.OTA_SHADOW,
                 sys.modules.get("gps_frozen"))
        gb.OTA_PENDING, gb.OTA_MARK = gl.OTA_PENDING, gl.OTA_MARK
        gb.OTA_SHADOW = gl.OTA_SHADOW
        fz = sys.modules["gps_frozen"] = types.ModuleType("gps_frozen")
        out = []
        try:
            _ota_reset()                         # (a): staged, the new build hangs
            _pend(200)
            _set_mark("staged")
            fz.BUILD = 200
            gb.unshadow()
            m_new = gl._ota_mark_get()
            fz.BUILD = 100
            gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
            _reset_cause[0] = 3                  # the rollback after its watchdog
            gb.unshadow()
            gl.ota_boot()
            out.append((m_new, gl.ota["state"], gl._ota_bad(), gl._ota_tries()))
            _ota_reset()                         # (b): valid left, then a stall
            _pend(200)
            _set_mark("valid")
            _reset_cause[0] = 1
            gb.unshadow()
            _reset_cause[0] = 3
            gb.unshadow()
            m_b = gl._ota_mark_get()
            gl.ota_boot()
            out.append((m_b, gl._ota_bad(), gl._ota_tries()))
            _ota_reset()                         # (d): an empty mark (a cut write)
            _pend(200)
            _set_mark("")
            fz.BUILD = 100
            gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
            _reset_cause[0] = 3
            gb.unshadow()
            out.append(gl._ota_mark_get())
            _ota_reset()                         # (c): crash() over "valid"
            _pend(200)
            _set_mark("valid")
            fz.BUILD = 200
            gb.crash()
            out.append(gl._ota_mark_get())
        finally:
            gb.OTA_PENDING, gb.OTA_MARK, gb.OTA_SHADOW = saved[:3]
            if saved[3] is None:
                sys.modules.pop("gps_frozen", None)
            else:
                sys.modules["gps_frozen"] = saved[3]
            _reset_cause[0] = 1
            gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
        return out
    rn = _guarded(_t_ran)
    check("OTA-RAN: a new build that hangs before its ota_boot is a watchdog rollback "
          "(bad), not an install cut; a 'valid' left by a cut gives way to the cause "
          "note (a try, not bad); crash() leaves 'valid'",
          rn == [("ran", "rolled back", [200], (None, 0)), ("cause 1", [], (200, 1)),
                 "cause 3", "valid"], repr(rn))

    # OTA-WRITE-DIAG: a try count or a mark that could not be written was
    # silent (the old firmware then misread the rollback, the build came
    # again sooner): a diag line now
    def _t_wdiag():
        _ota_reset()
        _pend(100)
        real_open = gl.open if hasattr(gl, "open") else None
        def _ro(p, mode="r", *a, **k):
            if p in (gl.OTA_TRIES, gl.OTA_MARK) and "w" in mode:
                raise OSError(28)
            return builtins.open(p, mode, *a, **k)
        gl.open = _ro
        try:
            gl._ota_try(200)
            gl._ota_mark("crash")
        finally:
            if real_open is None:
                del gl.open
            else:
                gl.open = real_open
        return [l for l in diag_lines() if "not written" in l]
    wd = _guarded(_t_wdiag)
    check("OTA-WRITE-DIAG: a try count or an OTA mark that cannot be "
          "written is a diag line",
          len(wd) == 2 and "tries 200" in wd[0] and "mark crash" in wd[1],
          repr(wd))

    # OTA-BAD-TOKEN: one token in OTA_BAD that is no number skips only
    # itself (the file is only appended to: the whole list was forgotten)
    def _t_badtok():
        _ota_reset()
        with open(gl.OTA_BAD, "w") as f:
            f.write("150\nx7\n160\n")
        gl._ota_mark_bad(170)
        return gl._ota_bad()
    btok = _guarded(_t_badtok)
    _ota_reset()
    check("OTA-BAD-TOKEN: a damaged token in OTA_BAD is skipped, the other "
          "bad builds stay bad (and new ones are added)",
          btok == [150, 160, 170], repr(btok))

    # OTA-NOT-FROZEN: a plain firmware (FW_BUILD 0) installs no image: its
    # deployed gps_logger.mpy would shadow the new one for good
    def _t_plain():
        _ota_reset()
        gl.FW_BUILD, gl.FW_COMMIT = 0, ""
        _serve(_manifest(300))
        gl._ota_check()
        return gl.ota["state"], os.path.exists(gl.OTA_PENDING)
    plain = _guarded(_t_plain)
    gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
    _ota_reset()
    check("OTA-NOT-FROZEN: a firmware without gps_frozen (FW_BUILD 0) "
          "installs no OTA image ('not frozen')",
          plain == ("not frozen", False), repr(plain))

    # OTA-CTRLC: Ctrl-C (a BaseException) after set_boot skipped the reset
    # (the old firmware then blamed the build, and the next reset booted it
    # with no pending note: valid without a health check); before set_boot
    # it left the note, and a build that never ran became bad
    def _t_ctrlc():
        out = []
        real_flush = gl.flush

        def _kb(*a, **k):
            raise KeyboardInterrupt
        for case in ("flush", "set_boot", "set_boot done"):
            _ota_reset()
            gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
            _serve(_manifest(200))
            if case == "flush":
                gl.flush = _kb
            elif case == "set_boot":
                _slots[1].set_boot = _kb
            else:
                def _sb_done():
                    _boot_part[0] = _slots[1]
                    raise KeyboardInterrupt
                _slots[1].set_boot = _sb_done
            try:
                try:
                    gl._ota_check()
                    r = "returned"
                except KeyboardInterrupt:
                    r = "raised"
            finally:
                gl.flush = real_flush
                if "set_boot" in _slots[1].__dict__:
                    del _slots[1].set_boot
            out.append((r, list(_ota_log), os.path.exists(gl.OTA_PENDING),
                        os.path.exists(page_p + ".new")))
        # interrupted before set_boot: a restarted run() blames nothing
        _ota_reset()
        _serve(_manifest(200))
        _slots[1].set_boot = _kb
        try:
            gl._ota_check()
        except KeyboardInterrupt:
            pass
        finally:
            del _slots[1].set_boot
        gl.ota_boot()
        out.append(gl._ota_bad())
        # set_boot done, no reset since (the boot slot is not the running
        # one): ota_boot resets into it, once; still not run after that: a
        # try, no reset loop
        _ota_reset()
        gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
        _pend()
        _boot_part[0] = _slots[1]
        _reset_cause[0] = 2
        gl.ota_boot()
        out.append((list(_ota_log), os.path.exists(gl.OTA_PENDING),
                    gl._ota_bad(), gl._ota_tries()))
        del _ota_log[:]
        gl.ota_boot()
        out.append((list(_ota_log), os.path.exists(gl.OTA_PENDING),
                    gl._ota_bad(), gl._ota_tries()))
        _reset_cause[0] = 1
        _boot_part[0] = None
        return out
    cc = _guarded(_t_ctrlc)
    check("OTA-CTRLC: Ctrl-C after set_boot still resets; before it the note "
          "and staged page go and nothing is blamed; a boot slot set but not "
          "run is booted once, then a try",
          cc == [("returned", [("boot", "ota_1"), ("reset",)], True, True),
                 ("raised", [], False, False),
                 ("returned", [("reset",)], True, True),
                 [],
                 ([("reset",)], True, [], (None, 0)),
                 ([("valid",)], False, [], (200, 1))],
          repr(cc))

    # OTA-SHADOW: a /gps_logger.mpy (FORCE_MPY=1) shadows the frozen logger
    # ('' comes before .frozen in sys.path): the diag said "ota <new> ok"
    # while the old code ran. The install moves it (and a .py) aside as
    # .ota-old, the valid new firmware drops it, a failed install puts it
    # back (a rollback: main.py, before the import)
    def _t_shadow():
        out = []
        mpy = gl.OTA_SHADOW[0]
        for case in ("ok", "set_boot fails", "not frozen"):
            _ota_reset()
            for p in (mpy, mpy + ".ota-old"):
                if os.path.exists(p):
                    os.remove(p)
            with open(mpy, "wb") as f:
                f.write(b"MPY emergency")
            gl.FW_BUILD, gl.FW_COMMIT = (0 if case == "not frozen"
                                         else 100), "abc0100"
            _serve(_manifest(200))
            if case == "set_boot fails":
                def _sbf():
                    raise OSError(-1)
                _slots[1].set_boot = _sbf
            try:
                gl._ota_check()
            except OSError:
                pass
            finally:
                if "set_boot" in _slots[1].__dict__:
                    del _slots[1].set_boot
            r = [os.path.exists(mpy), os.path.exists(mpy + ".ota-old")]
            if case == "ok":             # the new firmware becomes valid
                gl.FW_BUILD, gl.FW_COMMIT = 200, "abc0200"
                gl.ota_boot()
                gl._wf.wifi_reset()
                gl._wf.wifi["state"] = "connected"
                gl.ota_tick(_clock[0])
                _clock[0] += gl.OTA_VALID_AFTER + 1000
                gl.ota_tick(_clock[0])
                gl._wf.wifi_reset()
                r += [gl.ota["state"], os.path.exists(mpy),
                      os.path.exists(mpy + ".ota-old")]
            out.append(r)
        return out
    sh = _guarded(_t_shadow)
    check("OTA-SHADOW: the install moves a shadowing gps_logger.mpy aside "
          "(.ota-old), the valid firmware drops it, a failed install puts "
          "it back; not on a plain (non-frozen) firmware",
          sh == [[False, True, "ok", False, False], [True, False],
                 [True, False]], repr(sh))
    # OTA-SHADOW-FAIL: a shadowing module that does not move aside (not
    # ENOENT) let the install go on: the old module ran on the new image,
    # "ota ok" in the diag. The install stops before set_boot, a diag line
    def _t_shfail():
        mpy = gl.OTA_SHADOW[0]
        _ota_reset()
        for p in (mpy, mpy + ".ota-old"):
            if os.path.exists(p):
                os.remove(p)
        with open(mpy, "wb") as f:
            f.write(b"MPY emergency")
        gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
        _serve(_manifest(200))
        real_rename = gl.os.rename

        def _ren(a, b):
            if a == mpy:
                raise OSError(13)        # EACCES
            return real_rename(a, b)
        gl.os.rename = _ren
        try:
            try:
                gl._ota_check()
                r = "returned"
            except OSError:
                r = "raised"
        finally:
            gl.os.rename = real_rename
        return (r, list(_ota_log), os.path.exists(gl.OTA_PENDING),
                os.path.exists(mpy), (gl.ota.get("failed") or (0, 0, ""))[2],
                [l for l in diag_lines() if "aside" in l])
    shf = _guarded(_t_shfail)
    check("OTA-SHADOW-FAIL: a shadowing module that cannot be moved aside "
          "stops the install before set_boot (no note, no reset), a diag "
          "line",
          shf[:5] == ("raised", [], False, True, "shadow err")
          and len(shf[5]) == 1 and gl.OTA_SHADOW[0] in shf[5][0],
          repr(shf))
    # main.py puts it back before the import when the pending build is not
    # the one running (rolled back) or the note is gone (the health reset)
    def _t_shadow_main():
        mp = os.path.join(ROOT, "main.py")
        import gps_boot as gb
        gb_saved = (gb.OTA_SHADOW, gb.OTA_PENDING)
        gb.OTA_SHADOW, gb.OTA_PENDING = gl.OTA_SHADOW, gl.OTA_PENDING
        mpy = gl.OTA_SHADOW[0]
        fz = types.ModuleType("gps_frozen")
        prev = sys.modules.get("gps_frozen")
        sys.modules["gps_frozen"] = fz
        out = []
        try:
            for running, note, orig in ((200, 200, False), (100, 200, False),
                                        (100, None, False), (100, None, True)):
                _ota_reset()
                for p in (mpy, mpy + ".ota-old"):
                    if os.path.exists(p):
                        os.remove(p)
                with open(mpy + ".ota-old", "wb") as f:
                    f.write(b"MPY emergency")
                if orig:
                    with open(mpy, "wb") as f:
                        f.write(b"MPY deployed since")
                if note:
                    _pend(note)
                fz.BUILD = running
                gb.unshadow()
                with open(mpy, "rb") if os.path.exists(mpy) else \
                        io.BytesIO(b"") as f:
                    body = f.read()
                out.append((body, os.path.exists(mpy + ".ota-old")))
        finally:
            gb.OTA_SHADOW, gb.OTA_PENDING = gb_saved
            if prev is None:
                sys.modules.pop("gps_frozen", None)
            else:
                sys.modules["gps_frozen"] = prev
        src = _slurp(mp)
        return out, src.index("gps_boot.unshadow()") < src.index(
            "import gps_logger")
    shm = _guarded(_t_shadow_main)
    check("OTA-SHADOW-MAIN: main.py puts the moved-aside .mpy back before "
          "the import unless the pending build is the one running",
          shm == ([(b"", True), (b"MPY emergency", False),
                   (b"MPY emergency", False),
                   (b"MPY deployed since", False)], True), repr(shm))
    # OTA-SHADOW-BACK: ota_boot's rollback puts the .ota-old back only
    # where no module is (one deployed since is newer: it stays)
    def _t_shback():
        mpy = gl.OTA_SHADOW[0]
        _ota_reset()
        gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
        for p, b in ((mpy, b"MPY deployed since"),
                     (mpy + ".ota-old", b"MPY emergency")):
            with open(p, "wb") as f:
                f.write(b)
        _pend(200)
        _reset_cause[0] = 1
        gl.ota_boot()
        with open(mpy, "rb") as f:
            body = f.read()
        for p in (mpy, mpy + ".ota-old"):
            if os.path.exists(p):
                os.remove(p)
        return gl.ota["state"], body
    shb = _guarded(_t_shback)
    check("OTA-SHADOW-BACK: a rollback does not put the .ota-old over a "
          "module deployed since",
          shb == ("rolled back", b"MPY deployed since"), repr(shb))

    # OTA-HEALTH-ORDER: (a) a power cut between _ota_try and removing the
    # note counted the one attempt twice (bad at once); (b) the RAM batch
    # was not flushed before the health-timeout reset
    def _t_order():
        _ota_reset()
        gl.FW_BUILD, gl.FW_COMMIT = 200, "abc0200"
        _pend()
        gl.ota_boot()
        gl._wf.wifi_reset()
        gl._wf.wifi["state"] = "not found"
        real_rm = gl._rm

        def _rm_cut(p):
            if p == gl.OTA_PENDING:
                raise SystemExit("power cut")
            return real_rm(p)
        gl._rm = _rm_cut
        _clock[0] += gl.OTA_HEALTH + 1000
        try:
            gl.ota_tick(_clock[0])
        except SystemExit:
            pass
        finally:
            gl._rm = real_rm
        gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
        _reset_cause[0] = 1
        gl.ota_boot()
        a = (gl._ota_tries(), gl._ota_bad())
        _ota_reset()
        gl.FW_BUILD, gl.FW_COMMIT = 200, "abc0200"
        _pend()
        gl.ota_boot()
        gl._wf.wifi["state"] = "not found"
        flushed = []
        real_flush = gl.flush
        gl.flush = lambda *x, **k: flushed.append(len(_ota_log))
        try:
            _clock[0] += gl.OTA_HEALTH + 1000
            gl.ota_tick(_clock[0])
        finally:
            gl.flush = real_flush
            gl._wf.wifi_reset()
        return a, flushed, list(_ota_log)
    od = _guarded(_t_order)
    check("OTA-HEALTH-ORDER: a power cut in the health timeout counts one "
          "try, not two; the RAM batch is flushed before its reset",
          od == (((200, 1), []), [0], [("reset",)]), repr(od))
    # OTA-HEALTH-RESET: an error between ending the pending state and the
    # reset (a MemoryError formatting the diag line, in _ota_try) left the
    # image running with no note and no health check; the reset is in a
    # finally now
    def _t_hreset():
        _ota_reset()
        gl.FW_BUILD, gl.FW_COMMIT = 200, "abc0200"
        _pend()
        gl.ota_boot()
        gl._wf.wifi_reset()
        gl._wf.wifi["state"] = "not found"
        real_try = gl._ota_try
        gl._ota_try = lambda b: (_ for _ in ()).throw(MemoryError())
        _clock[0] += gl.OTA_HEALTH + 1000
        try:
            gl.ota_tick(_clock[0])
            r = "returned"
        except MemoryError:
            r = "raised"
        finally:
            gl._ota_try = real_try
            gl._wf.wifi_reset()
        return r, list(_ota_log)
    hr = _guarded(_t_hreset)
    check("OTA-HEALTH-RESET: the health timeout resets even when a step "
          "before the reset fails", hr[1] == [("reset",)], repr(hr))

    # OTA-VALID-CUT: a power cut between the confirmation and the note's
    # removal booted the valid image as pending again: the staged page
    # dropped, a try, and away from WiFi a reset. OTA_MARK "valid" goes
    # first now, and a boot that finds it ends the confirmation at once
    def _t_vcut():
        seen = []

        class _E(_FakeEsp32):
            class Partition(_FakeEsp32.Partition):
                @staticmethod
                def mark_app_valid_cancel_rollback():
                    seen.append(gl._ota_mark_get())
                    _ota_log.append(("valid",))
        _ota_reset()
        gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
        _serve(_manifest(200))
        gl._ota_check()                  # installed: note, page staged
        gl.FW_BUILD, gl.FW_COMMIT = 200, "abc0200"
        _reset_cause[0] = 2
        gl.ota_boot()
        gl._wf.wifi_reset()
        gl._wf.wifi["state"] = "connected"
        real_promote = gl._ota_promote

        def _cut(paths):
            raise KeyboardInterrupt("power cut")
        gl._ota_promote = _cut
        gl.esp32 = _E
        _clock[0] += gl.OTA_VALID_AFTER + 1000
        try:
            gl._ota_health(_clock[0])
        except KeyboardInterrupt:
            pass
        finally:
            gl._ota_promote = real_promote
            gl.esp32 = _FakeEsp32
        cut = (seen, os.path.exists(gl.OTA_PENDING))
        del _ota_log[:]
        _reset_cause[0] = 1              # the same image, after the cut
        gl.ota_boot()
        gl._wf.wifi_reset()
        gl._wf.wifi["state"] = "not found"   # (away from home)
        _clock[0] += gl.OTA_HEALTH + 1000
        gl.ota_tick(_clock[0])
        gl._wf.wifi_reset()
        return (cut, gl.ota["state"], gl.ota["pend"], list(_ota_log),
                os.path.exists(gl.OTA_PENDING), gl._ota_mark_get(),
                dev_file(_ota_dir, "web.html.gz"), gl._ota_tries())
    vc = _guarded(_t_vcut)
    check("OTA-VALID-CUT: OTA_MARK 'valid' is written before the image is "
          "confirmed; a boot that finds it ends the confirmation (page up, "
          "notes gone) without a health check or a reset",
          vc == ((["valid"], True), "ok", None, [("valid",)], False, None,
                 _page, (None, 0)), repr(vc))

    # OTA-STALE-MARK: a "valid" mark left over (a confirmation that failed
    # before its health reset, a power cut in _ota_done) confirmed the next
    # build at its first boot, without WiFi, the manifest or the 2 min. The
    # boot without a pending note drops it, and so does every install
    def _t_stale():
        out = []
        _ota_reset()
        _set_mark("valid")
        gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
        gl.ota_boot()                    # no note: the old firmware's boot
        out.append(gl._ota_mark_get())
        _set_mark("valid")
        _serve(_manifest(200))
        gl._ota_check()                  # installed: the mark gone first
        out.append(gl._ota_mark_get())
        del _ota_log[:]
        gl.FW_BUILD, gl.FW_COMMIT = 200, "abc0200"
        _reset_cause[0] = 2
        gl.ota_boot()
        gl._wf.wifi_reset()
        gl._wf.wifi["state"] = "not found"
        gl.ota_tick(_clock[0])
        out += [gl.ota["state"], gl.ota["pend"], list(_ota_log)]
        gl._wf.wifi_reset()
        return out
    sm = _guarded(_t_stale)
    check("OTA-STALE-MARK: a left-over 'valid' mark is dropped at a boot without a note and "
          "before an install; the next build boots pending, not confirmed without WiFi",
          sm == [None, None, "pending", 200, []], repr(sm))

    # OTA-VALID-LINK: WiFi connected once (and the manifest read) and lost
    # was enough at OTA_VALID_AFTER: a build that breaks the reconnect got
    # confirmed without a link. It must be connected at that point
    def _t_link():
        _ota_reset()
        gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
        _serve(_manifest(200))
        gl._ota_check()
        gl.FW_BUILD, gl.FW_COMMIT = 200, "abc0200"
        _reset_cause[0] = 2
        gl.ota_boot()
        del _ota_log[:]
        gl._wf.wifi_reset()
        gl._wf.wifi["state"] = "connected"
        gl._ota_health(_clock[0])        # seen, the manifest read
        probed = gl.ota.get("probed")
        gl._wf.wifi["state"] = "lost"
        _clock[0] += gl.OTA_VALID_AFTER + 1000
        gl._ota_health(_clock[0])
        lost = (gl.ota["pend"], list(_ota_log))
        gl._wf.wifi["state"] = "connected"
        gl._ota_health(_clock[0])
        back = (gl.ota["pend"], list(_ota_log))
        gl._wf.wifi_reset()
        return probed, lost, back
    vl = _guarded(_t_link)
    check("OTA-VALID-LINK: not confirmed at OTA_VALID_AFTER while the WiFi is lost; "
          "confirmed once it is back",
          vl == (True, (200, []), (None, [("valid",)])), repr(vl))

    # OTA-VALID-FAIL: a confirmation that failed (OSError) was swallowed:
    # the page went up, the notes went, "ota ok", over an image the next
    # reset rolled back. It keeps the pending state now, one diag line,
    # is tried again each tick, and resets at OTA_HEALTH (a try)
    def _t_vfail():
        out = []
        for fails in (2, 10 ** 6):
            n_ = [fails]

            class _E(_FakeEsp32):
                class Partition(_FakeEsp32.Partition):
                    @staticmethod
                    def mark_app_valid_cancel_rollback():
                        if n_[0] > 0:
                            n_[0] -= 1
                            raise OSError(-1)
                        _ota_log.append(("valid",))
            _ota_reset()
            gl.FW_BUILD, gl.FW_COMMIT = 200, "abc0200"
            with open(page_p + ".new", "wb") as f:
                f.write(_page)
            with open(gl.OTA_PENDING, "w") as f:
                f.write("200 abc0200\n" + page_p)
            _serve(_manifest(200))
            gl.ota_boot()
            gl.esp32 = _E
            try:
                gl._wf.wifi_reset()
                gl._wf.wifi["state"] = "connected"
                gl.ota_tick(_clock[0])
                _clock[0] += gl.OTA_VALID_AFTER + 1000
                gl.ota_tick(_clock[0])
                first = (gl.ota["state"], os.path.exists(gl.OTA_PENDING),
                         os.path.exists(page_p + ".new"))
                for _k in range(3):
                    if gl.ota["pend"] is None:
                        break            # (confirmed)
                    _clock[0] += 1000
                    gl.ota_tick(_clock[0])
                if fails > 2:
                    _clock[0] += gl.OTA_HEALTH
                    gl.ota_tick(_clock[0])
            finally:
                gl.esp32 = _FakeEsp32
                gl._wf.wifi_reset()
            out.append((first, gl.ota["state"], list(_ota_log),
                        len([l for l in diag_lines() if "not confirmed" in l]),
                        gl._ota_tries(),
                        [l for l in diag_lines() if "rolling back" in l]))
        return out
    vf = _guarded(_t_vfail)
    check("OTA-VALID-FAIL: a failed confirmation keeps the pending state, "
          "the note and the staged page (one diag line), is tried again "
          "the next tick; failing on, the OTA_HEALTH reset (a try)",
          not isinstance(vf[0], str)
          and vf[0][:5] == (("pending", True, True), "ok", [("valid",)], 1,
                            (None, 0))
          and vf[1][:5] == (("pending", True, True), "pending", [("reset",)],
                            1, (200, 1))
          and "no confirmation (OSError(-1))" in str(vf[1][5]), repr(vf))

    # OTA-PROBE-HMAC: the pending firmware's probe took any manifest with
    # the right fields: one signed with another key made it valid
    def _t_probe():
        _ota_reset()
        gl.FW_BUILD, gl.FW_COMMIT = 200, "abc0200"
        _pend()
        _serve(_manifest(200, key=b"wrong"))
        gl.ota_boot()
        gl._wf.wifi_reset()
        gl._wf.wifi["state"] = "connected"
        try:
            for i in range((gl.OTA_HEALTH + gl.OTA_VALID_AFTER) // 5000 + 2):
                if gl.ota["pend"] is None:
                    break
                gl.ota_tick(_clock[0])
                _clock[0] += 5000
        finally:
            gl._wf.wifi_reset()
        return list(_ota_log), gl.ota.get("probe_err")
    pb = _guarded(_t_probe)
    check("OTA-PROBE-HMAC: a manifest whose HMAC does not check does not make "
          "a pending firmware valid", pb[0] == [("reset",)]
          and "hmac" in str(pb[1]), repr(pb))

    # OTA-DIAG: the commit (an unverified field) went to the diag log on an
    # HMAC mismatch, newlines and all (forged lines), every check; the
    # commit is now hex (+ "-dirty"), up to 20; _diag_write keeps a line
    # one line, capped
    def _t_diag():
        st = []
        for commit in ("x\nota abc0300 ok\nfake", "a" * 21, "abc 123",
                       "ABC1234", ""):
            _ota_reset()
            gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
            _serve(_manifest(200, commit=commit))
            gl._ota_check()
            st.append(gl.ota["state"])
        okd = [gl._ota_manifest_ok(_manifest(200, commit=c))
               for c in ("abc1234-dirty", "0123456789abcdef0123", "6b62646")]
        _ota_reset()
        gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
        _serve(_manifest(200, key=b"wrong", commit="deadbee"))
        gl._ota_check()
        _clock[0] += gl.OTA_CHECK
        gl._ota_check()
        hm = [ln for ln in diag_lines() if "hmac" in ln]
        # (a status line runs to ~220 B after weeks up: the cap is above it,
        # or its last field was cut off the page's donut)
        diag_clear()
        gl._diag_write("s" * 260)
        keep = diag_lines() == ["s" * 260]
        diag_clear()
        gl._diag_write("a\nb\rc" + "x" * 500)
        dl = diag_lines()
        return (st, okd, len(hm), any("deadbee" in ln for ln in hm),
                len(dl), max(len(ln) for ln in dl) <= gl.DIAG_CUT, keep)
    dg = _guarded(_t_diag)
    check("OTA-DIAG: a commit that is not one is refused (signed or not); "
          "an HMAC mismatch is one diag line without unverified fields; a "
          "diag line has no line breaks and is capped",
          dg == (["bad manifest"] * 5, [True, True, True], 1, False, 1, True,
                 True),
          repr(dg))

    # OTA-CTEQ: the HMAC compare is constant-time (XOR-accumulated), not !=
    def _t_cteq():
        eq = gl._ota_eq
        return ([eq("ab12", "ab12"), eq("ab12", "ab13"), eq("ab12", "ab1"),
                 eq("ab12", None), eq("ab12", 12)],
                '!= m.get("hmac")' in _insp.getsource(gl._ota_check))
    ct = _guarded(_t_cteq)
    check("OTA-CTEQ: the manifest HMAC is compared in constant time",
          ct == ([True, False, False, False, False], False), repr(ct))
    # OTA-CTEQ-64: the strings above differ in the last character only:
    # "x = ord(a[i]) ^ ord(b[i])" for "|=" passed them all (it keeps only
    # the last difference). A correct HMAC with one hex digit flipped, at
    # each of its 64 places, is unequal, and _ota_check refuses it
    def _t_cteq64():
        good = _manifest(200)
        h = good["hmac"]
        flips = [h[:i] + "0123456789abcdef"[("0123456789abcdef".index(h[i])
                                             + 1) % 16] + h[i + 1:]
                 for i in range(64)]
        eq_ = [i for i, x in enumerate(flips) if gl._ota_eq(h, x)]
        st = []
        for i in range(64):
            _ota_reset()
            gl.FW_BUILD, gl.FW_COMMIT = 100, "abc0100"
            _serve(dict(good, hmac=flips[i]))
            gl._ota_check()
            if gl.ota["state"] != "bad hmac" or _ota_log:
                st.append((i, gl.ota["state"], list(_ota_log)))
        return gl._ota_eq(h, h), eq_, st
    c64 = _guarded(_t_cteq64)
    _ota_reset()
    check("OTA-CTEQ-64: a correct HMAC with one hex digit flipped at any of "
          "its 64 places is unequal and refused ('bad hmac', nothing "
          "installed)", c64 == (True, [], []), repr(c64)[:300])

    # OTA-STUCK: an upload error that never clears ("err payload" is only
    # cleared by a 2xx) held every check back: an upload bug blocked the
    # OTA that fixes it. After OTA_STUCK with no 2xx it checks anyway
    def _t_stuck():
        _ota_reset()
        gl.FW_BUILD = 100
        calls = []
        saved_check = gl._ota_check
        gl._ota_check = lambda: calls.append(1)
        h = 3600000
        try:
            gl._wf.wifi_reset()
            gl.log_reset()
            gl.up_reset()
            gl._wf.wifi.update(state="connected", home=True)
            gl.up["state"] = "err payload"
            gl.up["left"] = 5
            t0 = _clock[0]
            gl.ota["boot_at"] = gl._stamp()
            n = []
            for t in (gl.OTA_FIRST, 23 * h):
                _ota_at(t0 + t)
                n.append(len(calls))
            gl.up["ok_at"] = gl._stamp()     # a 2xx (at 23 h): it is moving
            _ota_at(t0 + 25 * h)
            n.append(len(calls))
            _ota_at(t0 + 50 * h)
            n.append(len(calls))
            gl._wf.wifi["home"] = False          # away: never
            _ota_at(t0 + 51 * h)
            n.append(len(calls))
        finally:
            gl._ota_check = saved_check
            gl._wf.wifi_reset()
            gl.log_reset()
            gl.up_reset()
        return n, gl.OTA_STUCK, [ln for ln in diag_lines() if "stuck" in ln]
    sk = _guarded(_t_stuck)
    check("OTA-STUCK: an upload error with no 2xx for OTA_STUCK (24 h) no "
          "longer holds the update check back for good",
          sk[:2] == ([0, 0, 0, 1, 1], 86400000) and len(sk[2]) == 1,
          repr(sk))
    # BOOT-SAFE: after BOOT_FAIL_MAX the board sat in the REPL for good, no
    # watchdog, no logging. It retries after BOOT_RETRY_MS (one more start:
    # the count set back to BOOT_FAIL_MAX - 1); the REPL is free until then
    # (the timer can be stopped), and the boot-bypass pin skips it all
    def _t_safe():
        mp = os.path.join(ROOT, "main.py")
        ns = {"__name__": "boot_safe"}
        exec(compile(_slurp(mp), mp, "exec"), ns)
        out = []
        for how in ("start", "error"):
            del _timers[:]
            del _ota_log[:]
            RTC.mem = b"%d" % (ns["BOOT_FAIL_MAX"] - (how == "error"))
            if how == "start":
                if _loop_limit(ns["_boot_start"]):
                    out.append("the logger started")
            else:
                out.append(ns["_boot_handle_error"]())
            t = [x for x in _timers if x.callback]
            per = t[0].period if t else None
            if t and t[0].id != -1:
                per = ("hardware timer", t[0].id)
            mem0 = RTC.mem
            if t:
                t[0].callback(t[0])
            out.append((per, mem0, RTC.mem, list(_ota_log)))
        RTC.mem = b""
        return out, ns["BOOT_RETRY_MS"]
    sf = _guarded(_t_safe)
    check("BOOT-SAFE: at BOOT_FAIL_MAX a timer retries the logger after "
          "BOOT_RETRY_MS (count back to BOOT_FAIL_MAX - 1, a reset)",
          sf == ([(1800000, b"5", b"4", [("reset",)]), False,
                  (1800000, b"5", b"4", [("reset",)])], 1800000), repr(sf))
    # MAIN-SLIM: main.py is compiled on the board at every boot (its code
    # in the heap for the whole run, ~5 KB more while it compiles): the OTA
    # and retry helpers live in the frozen gps_boot, the retry timer is a
    # virtual one (hardware Timer(0) is the logger's Ctrl-C keep-alive).
    # 4100 B: 3962 before its count writer kept the cutoff's state after
    # the count's line (VBAT-WAKE)
    with open(os.path.join(ROOT, "main.py")) as f:
        msrc = f.read()
    check("MAIN-SLIM: main.py leaves the OTA and retry code to gps_boot",
          "import gps_boot" in msrc and "def _ota_unshadow" not in msrc
          and "Timer(" not in msrc and len(msrc) < 4100, len(msrc))
    # MAIN-CRASH: a pending image that fails in main.py (its import, or
    # run() before its own crash branch) reset without OTA_MARK: the old
    # firmware took it for an external reset, a try, and installed the bad
    # build again OTA_TRIES_MAX times. main.py now marks it "crash"
    def _t_main_crash():
        import gps_boot as gb
        mp = os.path.join(ROOT, "main.py")
        ns = {"__name__": "boot_crash"}
        exec(compile(_slurp(mp), mp, "exec"), ns)
        saved = (gb.OTA_PENDING, gb.OTA_MARK, ns["time"].sleep,
                 sys.modules.get("gps_frozen"))
        gb.OTA_PENDING, gb.OTA_MARK = gl.OTA_PENDING, gl.OTA_MARK
        ns["time"].sleep = lambda s: None
        fz = sys.modules["gps_frozen"] = types.ModuleType("gps_frozen")
        fz.BUILD = 200                   # (the running firmware: the note's)
        out = []
        try:
            for pend in (True, False):
                _ota_reset()
                if pend:
                    _pend(200)
                RTC.mem = b"0"
                ns["_boot_handle_error"]()
                out.append(gl._ota_mark_get())
        finally:
            gb.OTA_PENDING, gb.OTA_MARK, ns["time"].sleep = saved[:3]
            if saved[3] is None:
                del sys.modules["gps_frozen"]
            else:
                sys.modules["gps_frozen"] = saved[3]
            RTC.mem = b""
        return out
    mc = _guarded(_t_main_crash)
    check("MAIN-CRASH: a logger failing in main.py while an OTA is pending "
          "marks the build's run as a crash", mc == ["crash", None], repr(mc))
    # BOOT-START: main.py is not updated by an OTA, yet held the rollback
    # glue (unshadow, crash, the boot-fail counter): it is gps_boot.start()
    # now (frozen, an OTA brings it), main.py calls it and starts the
    # logger itself only without one (a plain firmware, an older gps_boot
    # after a rollback). A failed start is printed and a diag line (it
    # was silent); a count that cannot be stored goes to the REPL with
    # its retry, not a reset every 5 s for good
    def _t_bstart():
        import gps_boot as gb
        mp = os.path.join(ROOT, "main.py")
        out = []
        prev_gb = sys.modules.get("gps_boot")
        prev_gl = sys.modules.get("gps_logger")
        calls = []
        real_sleep = time.sleep
        try:
            for has_start in (True, False):
                fake_gb = types.ModuleType("gps_boot")
                fake_gb.unshadow = lambda: calls.append("unshadow")
                fake_gb.crash = lambda: None
                fake_gb.safe = lambda *a: calls.append("safe")
                if has_start:
                    fake_gb.start = lambda: calls.append("start")
                sys.modules["gps_boot"] = fake_gb
                fl = types.ModuleType("gps_logger")
                fl.run = lambda: calls.append("run")
                sys.modules["gps_logger"] = fl
                RTC.mem = b"0"
                exec(compile(_slurp(mp), mp, "exec"), {"__name__": "__main__"})
                out.append(list(calls))
                del calls[:]
            sys.modules["gps_boot"] = prev_gb

            def _boom():
                raise RuntimeError("init crash")
            fl.run = _boom
            slept = []
            time.sleep = lambda s: slept.append(s)
            for mem in (b"1", b"%d" % (gb.BOOT_FAIL_MAX - 1)):
                del _ota_log[:]
                del _timers[:]
                if os.path.exists(gb.DIAG_FILE):
                    os.remove(gb.DIAG_FILE)
                RTC.mem = mem
                gb.start()
                with open(gb.DIAG_FILE) as f:
                    dl = f.read().splitlines()
                out.append((RTC.mem, list(slept), list(_ota_log), dl,
                            [t.period for t in _timers if t.callback]))
                del slept[:]
            # neither RTC memory nor the file stores the count
            real_mem = RTC.memory

            def _nomem(self, data=None):
                raise OSError(19)
            RTC.memory = _nomem
            bff = gb.BOOT_FAIL_FILE
            gb.BOOT_FAIL_FILE = os.path.join(diag_dir, "no", "such", "f")
            mns = {"__name__": "boot_nomem"}
            exec(compile(_slurp(mp), mp, "exec"), mns)
            mns["BOOT_FAIL_FILE"] = gb.BOOT_FAIL_FILE
            try:
                for run_ in (gb.start, mns["_boot_start"]):
                    del _ota_log[:]
                    del _timers[:]
                    if os.path.exists(gb.DIAG_FILE):
                        os.remove(gb.DIAG_FILE)
                    run_()
                    with open(gb.DIAG_FILE) as f:
                        dl = f.read().splitlines()
                    out.append((list(_ota_log), dl[-1:],
                                [t.period for t in _timers if t.callback]))
            finally:
                RTC.memory = real_mem
                gb.BOOT_FAIL_FILE = bff
        finally:
            time.sleep = real_sleep
            sys.modules["gps_boot"] = prev_gb
            if prev_gl is None:
                sys.modules.pop("gps_logger", None)
            else:
                sys.modules["gps_logger"] = prev_gl
            RTC.mem = b""
            del _timers[:]
        gsrc_ = _slurp(os.path.join(ROOT, "gps_boot.py"))
        out.append(gsrc_.index("unshadow()  ") < gsrc_.index(
            "import gps_logger"))
        return out
    bs = _guarded(_t_bstart)
    check("BOOT-START: main.py calls gps_boot.start() when there is one and "
          "starts the logger itself without; start() counts a failed start, "
          "a diag line, the delay and a reset, at BOOT_FAIL_MAX the REPL "
          "with its retry; a count that cannot be stored goes to the REPL "
          "and its retry (start() and main.py's own), not a reset loop",
          isinstance(bs, list) and len(bs) == 7
          and bs[0] == ["start"] and bs[1] == ["unshadow", "run"]
          and bs[2][:3] == (b"2", [10], [("reset",)])
          and bs[2][3][-1].startswith("crash boot 2 RuntimeError")
          and bs[2][4] == []
          and bs[3][0] == b"5" and bs[3][1:3] == ([], [])
          and "crash boot fail 5" in bs[3][3][-1] and bs[3][4] == [1800000]
          and bs[4][0] == [] and "not stored" in str(bs[4][1])
          and bs[4][2] == [1800000]
          and bs[5][0] == [] and "crash boot fail" in str(bs[5][1])
          and bs[5][2] == [1800000] and bs[6] is True,
          repr(bs)[:600])
    def _const(name, k, pat=r"(\S+)"):
        m_ = re.search(r"^%s = %s" % (k, pat),
                       _slurp(os.path.join(ROOT, name)), re.M)
        return m_ and m_.group(1)
    bss = [(k, _const("main.py", k), _const("gps_boot.py", k))
           for k in ("SKIP_PIN", "BOOT_FAIL_MAX", "BOOT_FAIL_FILE",
                     "BOOT_RETRY_MS")]
    bss.append(("DIAG_FILE", _const("gps_logger.py", "DIAG_FILE", r'"([^"]+)"'),
                _const("gps_boot.py", "DIAG_FILE", r'"([^"]+)"')))
    check("BOOT-START-SAME: gps_boot's boot constants are main.py's, its "
          "DIAG_FILE gps_logger's",
          all(a_ is not None and a_ == b_ for _k, a_, b_ in bss), repr(bss))
    # OTA-DOC: the boot-bypass pin is GPIO7, not GPIO25
    with open(os.path.join(ROOT, "tests", "device_bench.py")) as f:
        bench = f.read()
    with open(os.path.join(ROOT, "gps_logger.py")) as f:
        gsrc = f.read()
    check("OTA-DOC: no comment says the boot bypass is GPIO25 only",
          "GPIO25 boot-bypass" not in gsrc and "GPIO25" not in bench,
          "")
finally:
    (gl.esp32, gl.HTTP_GET, gl.OTA_URL, gl.OTA_KEY, gl.FW_BUILD,
     gl.FW_COMMIT, gl.OTA_PENDING, gl.OTA_BAD, gl.machine.reset,
     gl.DIAG, gl.OTA_TRIES, gl.OTA_PAGES) = _ota_saved
    gl.log["clock"] = _ota_saved_clock
    for _n, _v in zip(("OTA_MARK", "OTA_SHADOW", "OTA_DL"), _ota_saved2):
        if _v is None:
            if hasattr(gl, _n):
                delattr(gl, _n)
        else:
            setattr(gl, _n, _v)
    _reset_cause[0] = 1
    diag_clear()
    shutil.rmtree(_ota_dir, ignore_errors=True)
