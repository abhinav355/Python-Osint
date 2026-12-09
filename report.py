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
                    code = str(h[2]) if len(h) >= 3 and h[2] != "" else "?"
                    user = str(h[3]) if len(h) >= 4 else ""
                if site == "" and url != "":
                    site = re.sub(r"https?://(www\.)?", "", url).split("/")[0]
                key = url if url != "" else site + user
                if key in seen or site == "":
                    continue
                seen.add(key)
                hits.append({"site": site, "user": user if len(user) < 60 else user[:57] + "...", "url": url, "code": code if code != "" else "?"})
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
            out.append({"title": title if title != "" else url, "url": url, "src": src})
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


CSS = """
:root{--bg:#0b1220;--panel:#131c2e;--line:#223047;--ink:#e8eefb;--muted:#8ea0bf;--cyan:#53d1ed;--green:#6fe3a5;--amber:#f2c14e;--red:#f2707a}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--bg);color:var(--ink);font-family:system-ui,-apple-system,"Segoe UI",sans-serif;line-height:1.6}
.wrap{max-width:960px;margin:0 auto;padding:clamp(16px,4vw,40px)}
.hero{border:1px solid var(--line);border-radius:16px;padding:clamp(20px,5vw,44px);background:linear-gradient(145deg,#101a30,#0d1526);margin-bottom:20px}
.kicker{color:var(--cyan);text-transform:uppercase;letter-spacing:.18em;font-size:.72rem;font-weight:700}
h1{font-size:clamp(1.8rem,6vw,3rem);margin:.2em 0}
.chip{display:inline-block;background:#1b2740;border:1px solid var(--line);border-radius:999px;padding:.25em .8em;font-size:.8rem;margin:.2em .3em .2em 0;color:var(--muted)}
.chip.good{color:var(--green)}.chip.mid{color:var(--amber)}.chip.bad{color:var(--red)}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:clamp(16px,3.5vw,28px);margin-bottom:18px}
h2{font-size:1.05rem;text-transform:uppercase;letter-spacing:.12em;color:var(--cyan);margin-bottom:14px}
h3{font-size:.95rem;margin:10px 0 4px;color:var(--amber)}
.bucket{border-left:3px solid var(--line);padding-left:14px;margin-bottom:12px}
p{margin:.4em 0}
.muted{color:var(--muted)}
.kv{display:flex;gap:12px;padding:8px 0;border-bottom:1px dashed var(--line)}
.kv span{color:var(--muted);min-width:110px;text-transform:uppercase;font-size:.75rem;letter-spacing:.08em;padding-top:.2em}
.kv b{flex:1;word-break:break-word}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:10px}
.tile{display:flex;flex-direction:column;gap:2px;background:#101a30;border:1px solid var(--line);border-radius:10px;padding:10px 12px;text-decoration:none;color:var(--ink)}
.tile:hover{border-color:var(--cyan)}
.tile .site{color:var(--cyan);font-weight:700;font-size:.9rem}
.tile .user{font-size:.85rem;word-break:break-all}
.tile .code{color:var(--muted);font-size:.72rem}
.table-wrap{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:.88rem}
th{color:var(--muted);text-align:left;text-transform:uppercase;font-size:.68rem;letter-spacing:.08em;padding:6px 8px;border-bottom:1px solid var(--line)}
td{padding:8px;border-bottom:1px solid #1a2538;vertical-align:top}
td.num{white-space:nowrap;color:var(--cyan)}
td.when{white-space:nowrap;color:var(--amber);font-size:.8rem}
.bar{background:#1b2740;border-radius:999px;height:8px;min-width:80px;overflow:hidden}
.bar i{display:block;height:100%;background:linear-gradient(90deg,var(--cyan),var(--green));border-radius:999px}
a{color:var(--cyan)}
footer{color:var(--muted);font-size:.78rem;text-align:center;padding:18px 0 6px}
@media(max-width:640px){.kv{flex-direction:column;gap:2px}.kv span{min-width:0}}
"""


def build_html(name, files, text, ai):
    facts = ai.quick_facts(files)
    rows, total = ai.risk_rows(files)
    plats = platform_rows(files, ai)
    links = link_rows(files, ai)
    events = event_rows(files, ai)
    buckets = understand(text)
    when = str(datetime.datetime.now())[:16]
    score_col = "good" if total < 20 else ("mid" if total < 50 else "bad")

    chips = '<span class="chip">built ' + esc(when) + '</span> <span class="chip">' + str(len(files)) + ' file(s) used</span>'
    if total > 0:
        chips += ' <span class="chip ' + score_col + '">exposure ' + str(total) + '/100</span>'

    an = []
    for b, ps in buckets:
        body = "".join("<p>" + esc(p).replace("\n", "<br>") + "</p>" for p in ps)
        an.append('<div class="bucket"><h3>' + esc(b) + '</h3>' + body + '</div>')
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

    plat = "".join('<a class="tile" href="' + esc(p["url"]) + '" target="_blank" rel="noreferrer noopener"><span class="site">' + esc(p["site"]) + '</span><span class="user">' + (esc(p["user"]) if p["user"] != "" else "&nbsp;") + '</span><span class="code">HTTP ' + esc(p["code"]) + '</span></a>' for p in plats) or '<p class="muted">no platform answered</p>'

    lnk = "".join('<div class="kv"><span>' + esc(l["src"] if l["src"] != "" else "web") + '</span><b><a href="' + esc(l["url"]) + '" target="_blank" rel="noreferrer noopener">' + esc(l["title"]) + '</a></b></div>' for l in links[:40]) or '<p class="muted">no links saved</p>'

    tl = "".join('<tr><td class="when">' + esc(e["when"]) + '</td><td>' + esc(e["what"]) + '</td></tr>' for e in events) or '<tr><td colspan="2" class="muted">no dated events on record</td></tr>'

    exp = "".join('<tr><td>' + esc(r[0]) + '</td><td class="num">' + str(r[1]) + '/' + str(r[2]) + '</td><td style="width:22%"><div class="bar"><i style="width:' + str(int(100 * r[1] / max(r[2], 1))) + '%"></i></div></td><td class="muted">' + esc(r[3]) + '</td></tr>' for r in rows) or '<tr><td colspan="4" class="muted">nothing scored yet, feed me more files</td></tr>'

    fls = "".join('<tr><td>' + esc(f["name"]) + '</td><td class="muted">' + esc(ai.kind_of_osint(f["data"])) + '</td></tr>' for f in files)

    page = []
    page.append('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>osint lab report - ' + esc(name) + '</title><style>' + CSS + '</style></head><body><div class="wrap">')
    page.append('<header class="hero"><div class="kicker">osint lab &middot; web report</div><h1>' + esc(name) + '</h1><div>' + chips + '</div></header>')
    page.append('<section class="card"><h2>the read</h2>' + "".join(an) + '</section>')
    page.append('<section class="card"><h2>identity</h2>' + ident + '</section>')
    page.append('<section class="card"><h2>platforms (' + str(len(plats)) + ')</h2><div class="grid">' + plat + '</div></section>')
    page.append('<section class="card"><h2>saved links (' + str(len(links)) + ')</h2>' + lnk + '</section>')
    page.append('<section class="card"><h2>timeline</h2><div class="table-wrap"><table><tr><th>when</th><th>what</th></tr>' + tl + '</table></div></section>')
    page.append('<section class="card"><h2>exposure breakdown</h2><div class="table-wrap"><table><tr><th>door</th><th>score</th><th>fill</th><th>what it means</th></tr>' + exp + '</table></div></section>')
    page.append('<section class="card"><h2>appendix - files used</h2><div class="table-wrap"><table><tr><th>file</th><th>what it is</th></tr>' + fls + '</table></div></section>')
    page.append('<footer>public-source only &middot; a 200 status is a guess, not proof</footer>')
    page.append('</div></body></html>')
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
    rows, total = ai.risk_rows(files)
    lines.append(CD + "[report]" + CX + " " + CG + "built " + CX + CY + out + CX)
    lines.append("  " + CD + "files used: " + CX + CY + str(len(files)) + CX + CD + " * platforms: " + CX + CY + str(len(plats)) + CX)
    if total > 0:
        lines.append("  " + CD + "exposure score inside: " + CX + CB + str(total) + "/100" + CX)
    lines.append("  " + CD + "one self-contained html page - open it in any browser" + CX)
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
