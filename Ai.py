import os
import json


def read_one(path):
    try:
        f = open(path, "r", encoding="utf-8")
        data = json.load(f)
        f.close()
        return {"name": os.path.basename(path), "data": data, "ok": True, "error": ""}
    except FileNotFoundError:
        return {"name": path, "data": None, "ok": False, "error": "file not found"}
    except PermissionError:
        return {"name": os.path.basename(path), "data": None, "ok": False, "error": "no permission to open it"}
    except ValueError:
        return {"name": os.path.basename(path), "data": None, "ok": False, "error": "not a proper json file"}
    except Exception as e:
        return {"name": os.path.basename(path), "data": None, "ok": False, "error": str(e)}


def read_all(paths):
    all_files = []
    for p in paths:
        all_files.append(read_one(p))
    return all_files


def kind_of_osint(data):
    if type(data) != dict:
        return "not an osint file, it's just " + type(data).__name__
    if "items" in data:
        return "the vault file, it holds every pile"
    if "user" in data and "found" in data:
        return "a sweep file, the site hunt for " + str(data.get("user", "?"))
    if "number" in data:
        return "a phone file, the check for " + str(data.get("number", "?"))
    if "addr" in data:
        return "an email file, the check for " + str(data.get("addr", "?"))
    if "name" in data and "steps" in data:
        return "a deep plan file, the plan for " + str(data.get("name", "?"))
    if "q" in data and "got" in data:
        return "a web search file, the hunt for \"" + str(data.get("q", "?")) + "\""
    return "a json file but not an osint one, none of the usual keys in it"


def open_lines(files):
    lines = []
    good = 0
    for f in files:
        if f["ok"]:
            good = good + 1
    lines.append("[ai] mode on. holding " + str(len(files)) + " file(s), " + str(good) + " readable")
    lines.append("")
    lines.append("the plan:")
    num = 1
    for f in files:
        if f["ok"] and type(f["data"]) == dict:
            note = "ready, " + str(len(f["data"])) + " keys found"
        elif f["ok"] and type(f["data"]) == list:
            note = "ready, " + str(len(f["data"])) + " items found"
        elif f["ok"]:
            note = "ready, data found"
        else:
            note = "bad file, " + f["error"]
        lines.append("  " + str(num) + ". " + f["name"] + "  ->  " + note)
        num = num + 1
    lines.append("")
    lines.append("AI --help shows what i can do. exit leaves.")
    return lines


def help_lines():
    lines = []
    lines.append("[ai] what i can do:")
    lines.append("  AI --help          this list")
    lines.append("  check --file <n>   says if file number n is an osint file or not")
    lines.append("  risk               reads every file and draws the risk graph")
    lines.append("  exit               leave ai mode, back to the terminal")
    return lines


def check_lines(text, files):
    bits = text.split()
    raw = ""
    i = 0
    while i < len(bits):
        if bits[i] == "--file" and i + 1 < len(bits):
            raw = bits[i + 1]
        i = i + 1
    if raw == "":
        return ["[check] no file number in there. like: check --file 2"]
    digits = ""
    for ch in raw:
        if ch.isdigit():
            digits = digits + ch
    if digits == "":
        return ["[check] that's not a number. like: check --file 2"]
    n = int(digits)
    if n < 1 or n > len(files):
        return ["[check] no file " + str(n) + " in here, i only hold " + str(len(files))]
    f = files[n - 1]
    if not f["ok"]:
        return ["[check] " + f["name"] + " can't even be read, " + f["error"]]
    return ["[check] " + f["name"] + " is " + kind_of_osint(f["data"])]


def bar_of(pts, maxpts):
    filled = 0
    if maxpts > 0:
        filled = int(round(20 * pts / maxpts))
    if filled > 20:
        filled = 20
    return "[" + ("#" * filled) + ("." * (20 - filled)) + "]"


def risk_lines(files):
    site_hits = 0
    links = 0
    dorks = 0
    emails = 0
    burner = False
    phones = 0
    handles = []
    users = []
    for f in files:
        if not f["ok"] or type(f["data"]) != dict:
            continue
        d = f["data"]
        if "items" in d and type(d["items"]) == dict:
            piles = d["items"]
            if "sweeps" in piles:
                for p in piles["sweeps"]:
                    site_hits = site_hits + len(p.get("found", []))
                    if p.get("user") not in users:
                        users.append(p.get("user"))
            if "emails" in piles:
                emails = emails + len(piles["emails"])
            if "phones" in piles:
                phones = phones + len(piles["phones"])
            if "dorks" in piles:
                dorks = dorks + len(piles["dorks"])
            if "plans" in piles:
                for p in piles["plans"]:
                    links = links + len(p.get("links", []))
        if "user" in d and "found" in d:
            site_hits = site_hits + len(d.get("found", []))
            if d.get("user") not in users:
                users.append(d.get("user"))
        if "number" in d:
            phones = phones + 1
        if "addr" in d:
            emails = emails + 1
            if "burner" in str(d.get("domkind", "")).lower():
                burner = True
        if "name" in d and "steps" in d:
            links = links + len(d.get("links", []))
            site_hits = site_hits + len(d.get("site_hits", []))
            for s in d.get("shapes", []):
                handles.append(str(s))
        if "q" in d and "got" in d:
            links = links + len(d.get("got", []))
    uniq_handles = []
    for h in handles:
        if h not in uniq_handles:
            uniq_handles.append(h)
    uniq_users = []
    for u in users:
        if u not in uniq_users:
            uniq_users.append(u)
    rows = []
    p1 = site_hits * 5
    if p1 > 30:
        p1 = 30
    rows.append(["site footprint", p1, 30, str(site_hits) + " sites where the name answered"])
    p2 = 0
    if emails > 0:
        p2 = 6
        if burner:
            p2 = 10
    why2 = str(emails) + " email(s) on record"
    if burner:
        why2 = why2 + ", burner on top"
    rows.append(["email exposure", p2, 10, why2])
    p3 = 0
    if phones > 0:
        p3 = 10
    rows.append(["phone exposure", p3, 10, str(phones) + " phone check(s) on record"])
    p4 = links * 2
    if p4 > 25:
        p4 = 25
    rows.append(["web chatter", p4, 25, str(links) + " links pointing back"])
    p5 = dorks * 3
    if p5 > 15:
        p5 = 15
    rows.append(["dork surface", p5, 15, str(dorks) + " dork hits saved"])
    p6 = len(uniq_handles) + len(uniq_users)
    if p6 > 10:
        p6 = 10
    why6 = str(len(uniq_handles)) + " shapes, " + str(len(uniq_users)) + " name(s) chased"
    rows.append(["identity spread", p6, 10, why6])
    total = 0
    for r in rows:
        total = total + r[1]
    if total == 0:
        return ["[risk] nothing readable to score. feed me some osint files first"]
    if total >= 80:
        verdict = "very high, most of this person is an open book"
    elif total >= 50:
        verdict = "high, a lot of them is findable with plain searching"
    elif total >= 20:
        verdict = "medium, some doors are open but not all"
    else:
        verdict = "low, only little bits stick out"
    lines = []
    lines.append("[risk] the risk graph, built from every file i'm holding:")
    lines.append("")
    for r in rows:
        lines.append("  " + r[0].ljust(16) + bar_of(r[1], r[2]) + " " + str(r[1]).rjust(2) + "/" + str(r[2]) + "  " + r[3])
    lines.append("")
    lines.append("  overall        " + bar_of(total, 100) + " " + str(total) + "/100")
    lines.append("")
    lines.append("[risk] verdict: " + verdict)
    return lines


def run_cmd(text, files):
    t = text.strip().lower()
    if t == "":
        return []
    if t in ("help", "--help", "-h", "ai --help", "ai -h"):
        return help_lines()
    if t.startswith("check"):
        return check_lines(text, files)
    if t in ("risk", "risk graph", "riskgraph"):
        return risk_lines(files)
    return ["[ai] don't know that one. AI --help shows what i can do"]


def start(paths):
    if len(paths) == 0:
        return {"files": [], "lines": ["[ai] got handed no files at all"]}
    all_files = read_all(paths)
    return {"files": all_files, "lines": open_lines(all_files)}
