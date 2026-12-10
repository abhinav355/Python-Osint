import os
import re
import json
import html
import datetime

CY = "\033[96m"
CG = "\033[92m"
CW = "\033[97m"
CB = "\033[1;97m"
CYL = "\033[93m"
CRD = "\033[91m"
CD = "\033[90m"
CX = "\033[0m"

LAST = {"file": "", "target": ""}


def load_ai():
    try:
        import importlib.util
        exact = os.path.join(os.path.dirname(os.path.abspath(__file__)), "AI.py")
        spec = importlib.util.spec_from_file_location("osintai", exact)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


def esc(s):
    return html.escape(str(s if s is not None else ""))


def safe_name(s):
    return (re.sub(r"[^a-z0-9]", "_", (s or "target").lower()).strip("_")[:24]) or "target"


def guess_target():
    try:
        listing = sorted(os.listdir("."))
    except Exception:
        listing = []
    for fn in listing:
        if not fn.endswith(".json") or not os.path.isfile(fn):
            continue
        try:
            f = open(fn, "r", encoding="utf-8")
            d = json.load(f)
            f.close()
        except Exception:
            continue
        if type(d) != dict:
            continue
        if d.get("target"):
            return str(d["target"])
        ans = d.get("answers")
        if type(ans) == dict and ans.get("name"):
            return str(ans["name"])
        if d.get("user"):
            return str(d["user"])
    return ""


def collect(name, ai):
    if ai != None and hasattr(ai, "collect_target_files"):
        try:
            return ai.collect_target_files(name)
        except Exception:
            pass
    got = []
    try:
        listing = sorted(os.listdir("."))
    except Exception:
        listing = []
    for fn in listing:
        if fn.endswith(".json") and ai != None:
            rec = ai.read_one(fn)
            if rec["ok"]:
                got.append(rec)
    return got


BUCKETS = [
    ("who this looks like", ["appear", "who ", "identity", "seems", "likely", "confiden"]),
    ("where they are exposed", ["expos", "risk", "leak", "breach", "open", "score"]),
    ("how it connects", ["connect", "link", "pattern", "handle", "repeating", "cross"]),
    ("what is missing", ["missing", "gap", "no record", "not clear", "unknown", "nothing", "missing:"]),
    ("next moves", ["next", "recommend", "should", "check", "step", "move"]),
]


def understand(text):
    paras = [p.strip() for p in re.split(r"\n\s*\n", text or "") if p.strip()]
    out = []
    for p in paras:
        low = p.lower()
        bucket = "notes"
        for b, kws in BUCKETS:
            for k in kws:
                if k in low:
                    bucket = b
                    break
            if bucket != "notes":
                break
        if len(out) > 0 and out[-1][0] == bucket:
            out[-1][1].append(p)
        else:
            out.append([bucket, [p]])
    return out


def domain_of(url):
    m = re.search(r"https?://(www\.)?([^/]+)", url or "")
    return m.group(2) if m else ""


def severity(code):
    c = str(code).strip()
    if not re.fullmatch(r"\d{3}", c):
        return ""
    if c == "200":
        return "ok"
    if c in ("401", "403", "429"):
        return "warn"
    return "info"


def platform_rows(files, ai):
    hits = []
    seen = set()
    for fname, d in ai.all_data(files):
        pools = [d.get("site_hits", []), d.get("found", [])]
        for pool in pools:
            if type(pool) != list:
                continue
            for h in pool:
                url = site = code = user = ""
                if type(h) == dict:
                    url = str(h.get("url", "") or h.get("link", ""))
                    site = str(h.get("site", "") or h.get("platform", ""))
                    code = str(h.get("code", h.get("status", "")) or "?")
                    user = str(h.get("user", "") or h.get("handle", ""))
                elif type(h) in (list, tuple) and len(h) >= 2:
                    site, url = str(h[0]), str(h[1])
                    if len(h) >= 3 and re.fullmatch(r"\d{3}", str(h[2]).strip()):
                        code = str(h[2]).strip()
                        user = str(h[3]) if len(h) >= 4 else ""
                    else:
                        code = ""
                        user = str(h[2]) if len(h) >= 3 else ""
                if site == "" and url != "":
                    site = domain_of(url)
                key = url if url != "" else site + user
                if key in seen or site == "":
                    continue
                seen.add(key)
                sev = severity(code)
                hits.append({"site": site, "user": user if len(user) < 60 else user[:57] + "...", "url": url, "code": code if code != "" else "?", "dom": domain_of(url), "sev": sev if sev != "" else "info"})
    return hits


def link_rows(files, ai):
    out = []
    seen = set()
    for fname, d in ai.all_data(files):
        w = d.get("web", [])
        if type(w) != list:
            continue
        for it in w:
            title = url = src = ""
            if type(it) == dict:
                url = str(it.get("url", it.get("link", "")))
                title = str(it.get("title", "") or url)
                src = str(it.get("src", it.get("engine", "")) or "")
            elif type(it) in (list, tuple) and len(it) >= 2:
                title, url = str(it[0]), str(it[1])
                src = str(it[3]) if len(it) >= 4 else ""
            if url == "" or url in seen:
                continue
            seen.add(url)
            out.append({"title": title if title != "" else url, "url": url, "src": src, "dom": domain_of(url)})
    return out


def event_rows(files, ai):
    out = []
    for fname, d in ai.all_data(files):
        for ev in d.get("events", []):
            when = what = ""
            if type(ev) in (list, tuple) and len(ev) >= 2:
                when, what = str(ev[0]), str(ev[1])
            elif type(ev) == dict:
                when, what = str(ev.get("when", ev.get("date", ""))), str(ev.get("what", ev.get("event", "")))
            if when != "" or what != "":
                out.append({"when": when, "what": what})
    out.sort(key=lambda e: e["when"])
    return out


def stat_tiles(facts, files, plats, links):
    tiles = [("files", len(files)), ("platforms", len(plats)), ("links", len(links)), ("handles", len(facts["users"])), ("emails", len(facts["emails"])), ("phones", len(facts["phones"]))]
    return "".join('<div class="stat"><b>' + str(v) + '</b><span>' + esc(k) + '</span></div>' for k, v in tiles)


def donut(total):
    col = "#6fe3a5" if total < 20 else ("#f2c14e" if total < 50 else "#f2707a")
    if total <= 0:
        col = "#3a4a6b"
    c = round(2 * 3.14159 * 44, 2)
    off = round(c * (1 - min(total, 100) / 100.0), 2)
    return ('<svg class="donut" viewBox="0 0 120 120" role="img" aria-label="exposure score">'
            '<circle cx="60" cy="60" r="44" fill="none" stroke="#1b2740" stroke-width="12"/>'
            '<circle cx="60" cy="60" r="44" fill="none" stroke="' + col + '" stroke-width="12" stroke-linecap="round" '
            'stroke-dasharray="' + str(c) + '" stroke-dashoffset="' + str(off) + '" transform="rotate(-90 60 60)"/>'
            '<text x="60" y="57" text-anchor="middle" fill="#e9effb" font-size="24" font-weight="700">' + str(total) + '</text>'
            '<text x="60" y="76" text-anchor="middle" fill="#8fa0bd" font-size="10">of 100</text></svg>')


def corroboration_rows(files, ai):
    facts = ai.quick_facts(files)
    items = []
    for n in facts["names"][:4]:
        items.append(("name", n))
    for u in facts["users"][:6]:
        items.append(("handle", u))
    for e in facts["emails"][:4]:
        items.append(("email", e))
    rows = []
    for kind, val in items:
        n = 0
        for fname, d in ai.all_data(files):
            try:
                blob = json.dumps(d, default=str).lower()
            except Exception:
                continue
            if val.lower() in blob:
                n = n + 1
        rows.append({"kind": kind, "val": val, "n": n, "total": len(files)})
    rows.sort(key=lambda r: -r["n"])
    return rows


def top_domains(links, cap=8):
    counts = {}
    for l in links:
        d = l["dom"]
        if d == "":
            continue
        counts[d] = counts.get(d, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: -kv[1])[:cap]
    peak = max([v for _, v in ranked]) if ranked else 1
    return ranked, peak


def next_moves(facts, plats, links, events, total):
    moves = []
    if len(facts["emails"]) == 0 and len(facts["users"]) > 0:
        moves.append("no mail on record yet — likely addresses built from the handles would open the breach doors")
    if len(facts["phones"]) == 0:
        moves.append("no phone on record — a number lookup would round out the picture")
    if len(events) == 0:
        moves.append("the timeline is empty — dated records (accounts, posts, leaks) would anchor the story in time")
    if len(plats) > 0:
        moves.append("open the platform hits in order of detail, the richest pages carry the most to work with")
    if len(links) > 20:
        moves.append(str(len(links)) + " saved links is a lot to skim — start with the ones mentioning the name verbatim")
    if total > 0:
        moves.append("the exposure score sits at " + str(total) + "/100 — the widest door is listed first in the breakdown below")
    if len(moves) == 0:
        moves.append("the picture is thin so far — more tools, more handles, more dates before any verdict")
    return moves[:5]


CSS = """
:root{--bg:#0a0f1c;--panel:#111a2c;--panel2:#0e1626;--line:#22304a;--ink:#e9effb;--muted:#8fa0bd;--cyan:#53d1ed;--green:#6fe3a5;--amber:#f2c14e;--red:#f2707a;--violet:#9d8cff}
*{box-sizing:border-box;margin:0;padding:0}
html{scroll-behavior:smooth}
body{background:var(--bg);color:var(--ink);font-family:system-ui,-apple-system,"Segoe UI",sans-serif;line-height:1.6}
nav.bar{position:sticky;top:0;z-index:9;background:rgba(10,15,28,.85);backdrop-filter:blur(8px);border-bottom:1px solid var(--line)}
nav.bar .in{max-width:1000px;margin:0 auto;padding:10px clamp(14px,4vw,40px);display:flex;gap:16px;flex-wrap:wrap}
nav.bar a{color:var(--muted);text-decoration:none;font-size:.72rem;letter-spacing:.09em;text-transform:uppercase}
nav.bar a:hover{color:var(--cyan)}
.wrap{max-width:1000px;margin:0 auto;padding:clamp(14px,4vw,40px)}
.hero{display:flex;gap:clamp(16px,4vw,36px);flex-wrap:wrap;align-items:center;border:1px solid var(--line);border-radius:18px;padding:clamp(20px,5vw,44px);background:radial-gradient(900px 380px at 18% -10%,#1c2c50 0%,#0d1526 60%);margin:20px 0}
.hero .who{flex:1;min-width:230px}
.kicker{color:var(--cyan);text-transform:uppercase;letter-spacing:.2em;font-size:.7rem;font-weight:700}
h1{font-size:clamp(1.9rem,6vw,3.1rem);margin:.15em 0;line-height:1.12}
.sub{color:var(--muted);font-size:.92rem}
.chip{display:inline-block;background:#18233f;border:1px solid var(--line);border-radius:999px;padding:.25em .8em;font-size:.78rem;margin:.2em .3em .2em 0;color:var(--muted)}
.chip.good{color:var(--green)}.chip.mid{color:var(--amber)}.chip.bad{color:var(--red)}
.score{display:flex;flex-direction:column;align-items:center;gap:6px}
.donut{width:clamp(96px,16vw,132px);height:auto}
.score span{color:var(--muted);font-size:.72rem;text-transform:uppercase;letter-spacing:.1em}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:10px;margin-bottom:18px}
.stat{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px 10px;text-align:center}
.stat b{display:block;font-size:clamp(1.3rem,3.5vw,1.8rem);color:var(--cyan)}
.stat span{color:var(--muted);font-size:.72rem;text-transform:uppercase;letter-spacing:.08em}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:clamp(16px,3.5vw,28px);margin-bottom:18px}
h2{font-size:1rem;text-transform:uppercase;letter-spacing:.13em;color:var(--cyan);margin-bottom:14px}
h3{font-size:.95rem;margin:10px 0 4px;color:var(--amber)}
h3.idn{color:var(--violet)}h3.exp{color:var(--red)}h3.con{color:var(--cyan)}h3.gap{color:var(--muted)}h3.mvx{color:var(--green)}
.bucket{border-left:3px solid var(--line);padding-left:14px;margin-bottom:14px}
p{margin:.4em 0}
.muted{color:var(--muted)}
.kv{display:flex;gap:12px;padding:8px 0;border-bottom:1px dashed var(--line)}
.kv span{color:var(--muted);min-width:110px;text-transform:uppercase;font-size:.72rem;letter-spacing:.09em;padding-top:.2em}
.kv b{flex:1;word-break:break-word}
.tools{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:12px}
.searchbox{background:var(--panel2);border:1px solid var(--line);border-radius:999px;color:var(--ink);padding:.45em 1em;font-size:.85rem;min-width:min(240px,60vw)}
.searchbox:focus{outline:none;border-color:var(--cyan)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px}
.tile{display:flex;flex-direction:column;gap:3px;background:var(--panel2);border:1px solid var(--line);border-radius:10px;padding:11px 13px;text-decoration:none;color:var(--ink);position:relative}
.tile:hover{border-color:var(--cyan)}
.tile .site{color:var(--cyan);font-weight:700;font-size:.92rem}
.tile .dom{color:var(--muted);font-size:.72rem}
.tile .user{font-size:.85rem;word-break:break-all}
.pill{display:inline-block;border-radius:999px;font-size:.68rem;padding:.1em .6em;letter-spacing:.05em}
.pill.ok{background:rgba(111,227,165,.14);color:var(--green)}
.pill.warn{background:rgba(242,193,78,.14);color:var(--amber)}
.pill.info{background:rgba(143,160,189,.14);color:var(--muted)}
details{margin-top:8px}
summary{color:var(--cyan);cursor:pointer;font-size:.85rem}
summary:hover{color:var(--ink)}
.tl{list-style:none}
.tl li{position:relative;padding:7px 0 7px 20px;border-left:1px solid var(--line);margin-left:6px}
.tl li::before{content:"";position:absolute;left:-5px;top:14px;width:9px;height:9px;border-radius:50%;background:var(--cyan)}
.tl .w{color:var(--amber);font-size:.8rem;margin-right:10px;white-space:nowrap}
.table-wrap{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:.88rem}
th{color:var(--muted);text-align:left;text-transform:uppercase;font-size:.66rem;letter-spacing:.09em;padding:6px 8px;border-bottom:1px solid var(--line)}
td{padding:8px;border-bottom:1px solid #1a2538;vertical-align:top}
td.num{white-space:nowrap;color:var(--cyan)}
.bar{background:#1b2740;border-radius:999px;height:8px;min-width:80px;overflow:hidden}
.bar i{display:block;height:100%;background:linear-gradient(90deg,var(--cyan),var(--green));border-radius:999px}
ol.moves{margin-left:20px}
ol.moves li{padding:5px 0;color:var(--ink)}
ol.moves li::marker{color:var(--green);font-weight:700}
.domrow{display:flex;gap:12px;align-items:center;padding:5px 0}
.domrow span{color:var(--muted);min-width:150px;font-size:.82rem;word-break:break-all}
.domrow .bar{flex:1}
.domrow b{color:var(--cyan);min-width:30px;text-align:right;font-size:.8rem}
a{color:var(--cyan)}
footer{color:var(--muted);font-size:.78rem;text-align:center;padding:18px 0 6px}
@media(max-width:640px){.kv{flex-direction:column;gap:2px}.kv span{min-width:0}.hero{flex-direction:column;align-items:flex-start}}
@media print{nav.bar,.tools{display:none}body{background:#fff;color:#111}.card,.stat,.hero{border-color:#ccc;background:#fff}.muted,footer{color:#555}}
"""

JS = """
function filt(inp, sel){
  var q = inp.value.toLowerCase();
  var tiles = document.querySelectorAll(sel);
  for (var i = 0; i < tiles.length; i++){
    tiles[i].style.display = tiles[i].textContent.toLowerCase().indexOf(q) > -1 ? "" : "none";
  }
}
"""


def build_html(name, files, text, ai):
    facts = ai.quick_facts(files)
    rows, total = ai.risk_rows(files)
    plats = platform_rows(files, ai)
    links = link_rows(files, ai)
    events = event_rows(files, ai)
    buckets = understand(text)
    moves = next_moves(facts, plats, links, events, total)
    when = str(datetime.datetime.now())[:16]
    score_col = "good" if total < 20 else ("mid" if total < 50 else "bad")

    nav = ('<nav class="bar"><div class="in">'
           '<a href="#read">the read</a><a href="#identity">identity</a>'
           '<a href="#connections">connections</a><a href="#platforms">platforms</a>'
           '<a href="#links">links</a><a href="#timeline">timeline</a>'
           '<a href="#exposure">exposure</a><a href="#moves">next moves</a>'
           '<a href="#files">files</a>'
           '</div></nav>')

    chips = '<span class="chip">built ' + esc(when) + '</span> <span class="chip">' + str(len(files)) + ' file(s) used</span>'
    if total > 0:
        chips += ' <span class="chip ' + score_col + '">exposure ' + str(total) + '/100</span>'
    sub = esc(", ".join(facts["sites"][:5])) if len(facts["sites"]) > 0 else "public-source picture of this person"
    hero = ('<header class="hero"><div class="who"><div class="kicker">field report</div>'
            '<h1>' + esc(name) + '</h1><div class="sub">' + sub + '</div><div>' + chips + '</div></div>'
            '<div class="score">' + donut(total) + '<span>exposure</span></div></header>')

    stats = '<div class="stats">' + stat_tiles(facts, files, plats, links) + '</div>'

    an = []
    cls = {"who this looks like": "idn", "where they are exposed": "exp", "how it connects": "con", "what is missing": "gap", "next moves": "mvx", "notes": "con"}
    for b, ps in buckets:
        body = "".join("<p>" + esc(p).replace("\n", "<br>") + "</p>" for p in ps)
        an.append('<div class="bucket"><h3 class="' + cls.get(b, "con") + '">' + esc(b) + '</h3>' + body + '</div>')
    if len(an) == 0:
        an.append('<p class="muted">the analysis came back empty, run the report again</p>')

    id_rows = []
    if len(facts["names"]) > 0:
        id_rows.append(("names", ", ".join(facts["names"])))
    if len(facts["users"]) > 0:
        id_rows.append(("handles", ", ".join(facts["users"])))
    if len(facts["emails"]) > 0:
        id_rows.append(("emails", ", ".join(facts["emails"])))
    if len(facts["phones"]) > 0:
        id_rows.append(("phones", ", ".join(facts["phones"])))
    if len(facts["burners"]) > 0:
        id_rows.append(("burner mail", ", ".join(facts["burners"])))
    ident = "".join('<div class="kv"><span>' + esc(k) + '</span><b>' + esc(v) + '</b></div>' for k, v in id_rows) or '<p class="muted">nothing on record yet</p>'

    plat = "".join('<a class="tile" href="' + esc(p["url"]) + '" target="_blank" rel="noreferrer noopener">'
                   '<span class="site">' + esc(p["site"]) + ' <span class="pill ' + p["sev"] + '">' + esc(p["code"]) + '</span></span>'
                   '<span class="dom">' + esc(p["dom"]) + '</span>'
                   '<span class="user">' + (esc(p["user"]) if p["user"] != "" else "&nbsp;") + '</span></a>' for p in plats) or '<p class="muted">no platform answered</p>'
    search = '<div class="tools"><input class="searchbox" type="search" placeholder="filter platforms..." oninput="filt(this,\'.tile\')"></div>' if len(plats) > 6 else ""

    if len(links) > 12:
        head = "".join('<div class="kv"><span>' + esc(l["src"] if l["src"] != "" else "web") + '</span><b><a href="' + esc(l["url"]) + '" target="_blank" rel="noreferrer noopener">' + esc(l["title"]) + '</a></b></div>' for l in links[:12])
        tail = "".join('<div class="kv"><span>' + esc(l["src"] if l["src"] != "" else "web") + '</span><b><a href="' + esc(l["url"]) + '" target="_blank" rel="noreferrer noopener">' + esc(l["title"]) + '</a></b></div>' for l in links[12:])
        lnk = head + '<details><summary>show the other ' + str(len(links) - 12) + ' links</summary>' + tail + '</details>'
    else:
        lnk = "".join('<div class="kv"><span>' + esc(l["src"] if l["src"] != "" else "web") + '</span><b><a href="' + esc(l["url"]) + '" target="_blank" rel="noreferrer noopener">' + esc(l["title"]) + '</a></b></div>' for l in links) or '<p class="muted">no links saved</p>'

    if len(events) > 0:
        tl = '<ol class="tl">' + "".join('<li><span class="w">' + esc(e["when"]) + '</span>' + esc(e["what"]) + '</li>' for e in events) + '</ol>'
    else:
        tl = '<p class="muted">no dated events on record</p>'

    exp = "".join('<tr><td>' + esc(r[0]) + '</td><td class="num">' + str(r[1]) + '/' + str(r[2]) + '</td>'
                  '<td style="width:22%"><div class="bar"><i style="width:' + str(int(100 * r[1] / max(r[2], 1))) + '%"></i></div></td>'
                  '<td class="muted">' + esc(r[3]) + '</td></tr>' for r in rows) or '<tr><td colspan="4" class="muted">nothing scored yet, feed me more files</td></tr>'

    mv = '<ol class="moves">' + "".join('<li>' + esc(m) + '</li>' for m in moves) + '</ol>'

    cor = corroboration_rows(files, ai)
    cor = "".join('<tr><td><span class="pill info">' + esc(c["kind"]) + '</span> ' + esc(c["val"]) + '</td>'
                  '<td class="num">' + str(c["n"]) + '/' + str(c["total"]) + '</td>'
                  '<td style="width:26%"><div class="bar"><i style="width:' + str(int(100 * c["n"] / max(c["total"], 1))) + '%"></i></div></td></tr>' for c in cor) or '<tr><td colspan="3" class="muted">nothing to cross-check yet</td></tr>'

    ranked, peak = top_domains(links)
    doms = "".join('<div class="domrow"><span>' + esc(d) + '</span><div class="bar"><i style="width:' + str(int(100 * v / max(peak, 1))) + '%"></i></div><b>' + str(v) + '</b></div>' for d, v in ranked) or '<p class="muted">no domains to chart yet</p>'

    fls = "".join('<tr><td>' + esc(f["name"]) + '</td><td class="muted">' + esc(ai.kind_of_osint(f["data"])) + '</td></tr>' for f in files)
    appendix = '<details><summary>open the file list (' + str(len(files)) + ' files)</summary><div class="table-wrap" style="margin-top:10px"><table><tr><th>file</th><th>what it is</th></tr>' + fls + '</table></div></details>'

    page = []
    page.append('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
                '<title>field report — ' + esc(name) + '</title><style>' + CSS + '</style></head><body>')
    page.append(nav + '<div class="wrap">')
    page.append(hero + stats)
    page.append('<section class="card" id="read"><h2>the read</h2>' + "".join(an) + '</section>')
    page.append('<section class="card" id="identity"><h2>identity</h2>' + ident + '</section>')
    page.append('<section class="card" id="connections"><h2>connections — what the files back</h2><div class="table-wrap"><table><tr><th>fact</th><th>files backing it</th><th>strength</th></tr>' + cor + '</table></div><h2 style="margin-top:20px">where the links come from</h2>' + doms + '</section>')
    page.append('<section class="card" id="platforms"><h2>platforms (' + str(len(plats)) + ')</h2>' + search + '<div class="grid">' + plat + '</div></section>')
    page.append('<section class="card" id="links"><h2>saved links (' + str(len(links)) + ')</h2>' + lnk + '</section>')
    page.append('<section class="card" id="timeline"><h2>timeline</h2>' + tl + '</section>')
    page.append('<section class="card" id="exposure"><h2>exposure breakdown</h2><div class="table-wrap"><table><tr><th>door</th><th>score</th><th>fill</th><th>what it means</th></tr>' + exp + '</table></div></section>')
    page.append('<section class="card" id="moves"><h2>next moves</h2>' + mv + '</section>')
    page.append('<section class="card" id="files"><h2>files used</h2>' + appendix + '</section>')
    page.append('<footer>public-source only &middot; a 200 status is a guess, not proof &middot; ' + esc(when) + '</footer>')
    page.append('</div><script>' + JS + '</script></body></html>')
    return "".join(page)


def build(name, files):
    ai = load_ai()
    lines = []
    if ai == None:
        return [CD + "[report]" + CX + " " + CYL + "AI.py is not sitting next to report.py, can't read the files" + CX]
    if len(files) == 0:
        return [CD + "[report]" + CX + " " + CYL + "no files handed over, nothing to build from" + CX]
    if name == "":
        name = guess_target()
    text = ai.report_text(name, files)[0]
    page = build_html(name, files, text, ai)
    out = "webreport_" + safe_name(name) + ".html"
    try:
        f = open(out, "w", encoding="utf-8")
        f.write(page)
        f.close()
    except Exception as e:
        return [CD + "[report]" + CX + " " + CYL + "couldn't write " + out + " (" + str(e) + ")" + CX]
    LAST["file"] = os.path.abspath(out)
    LAST["target"] = name
    plats = platform_rows(files, ai)
    lnks = link_rows(files, ai)
    rows, total = ai.risk_rows(files)
    lines.append(CD + "[report]" + CX + " " + CG + "built " + CX + CY + out + CX)
    lines.append("  " + CD + "files used: " + CX + CY + str(len(files)) + CX + CD + " * platforms: " + CX + CY + str(len(plats)) + CX + CD + " * links: " + CX + CY + str(len(lnks)) + CX)
    if total > 0:
        lines.append("  " + CD + "exposure score inside: " + CX + CB + str(total) + "/100" + CX)
    lines.append("  " + CD + "one self-contained html page — open it in any browser" + CX)
    return lines


def run_mode(names):
    os.system("")
    print()
    print(" " + CD + "────────" + CX + " " + CY + CB + "WEB REPORT" + CX + " " + CD + "────────" + CX)
    ai = load_ai()
    if ai == None:
        print(" " + CYL + "AI.py is not sitting next to report.py, can't load the reader" + CX)
        print()
        return
    name = (names[0].strip() if names else "") or guess_target()
    if name == "":
        print(" " + CYL + "no target named and none found in the jsons. usage: " + CX + CY + "webreport <target>" + CX)
        print()
        return
    print(" " + CD + "collecting every json that smells of " + CX + CY + name + CX)
    files = collect(name, ai)
    if len(files) == 0:
        print(" " + CYL + "no json matched that target. run an " + CX + CY + "easy" + CX + CYL + " or " + CX + CY + "search" + CX + CYL + " first, then come back" + CX)
        print()
        return
    print(" " + CD + "matched " + CX + CY + str(len(files)) + CX + CD + " file(s) for this target" + CX)
    for ln in build(name, files):
        print(" " + ln)
    print()
