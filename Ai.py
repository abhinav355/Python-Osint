import os
import json

CY = "\033[96m"
CG = "\033[92m"
CW = "\033[97m"
CB = "\033[1;97m"
CYL = "\033[93m"
CRD = "\033[91m"
CD = "\033[90m"
CX = "\033[0m"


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


def note_of(f):
    if f["ok"] and type(f["data"]) == dict:
        return CG + "ready, " + str(len(f["data"])) + " keys found" + CX
    if f["ok"] and type(f["data"]) == list:
        return CG + "ready, " + str(len(f["data"])) + " items found" + CX
    if f["ok"]:
        return CG + "ready, data found" + CX
    return CYL + "bad file, " + f["error"] + CX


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
    good = 0
    for f in files:
        if f["ok"]:
            good = good + 1
    lines = []
    lines.append(CD + "" + CX + " " + CY + CB + "AI MODE" + CX + " " + CD + "" + CX)
    lines.append(CD + "holding " + CX + CG + str(len(files)) + CX + CD + " file(s), " + CX + CG + str(good) + CX + CD + " readable" + CX)
    lines.append("")
    lines.append(CW + "the plan:" + CX)
    num = 1
    for f in files:
        lines.append("  " + CD + str(num) + "." + CX + " " + CW + f["name"] + CX + "  ->  " + note_of(f))
        num = num + 1
    lines.append("")
    lines.append(CD + "AI --help shows what i can do. exit leaves." + CX)
    return lines


def help_lines():
    lines = []
    lines.append(CY + CB + "[ai]" + CX + " " + CW + "what i can do:" + CX)
    lines.append("  " + CY + "AI --help" + CX + "          " + CD + "this list" + CX)
    lines.append("  " + CY + "check --file <n>" + CX + "   " + CD + "says if file number n is an osint file or not" + CX)
    lines.append("  " + CY + "target -- <name>" + CX + "   " + CD + "scans every json here, keeps only that person's files" + CX)
    lines.append("  " + CY + "risk" + CX + "               " + CD + "reads every file and draws the risk graph" + CX)
    lines.append("  " + CY + "exit" + CX + "               " + CD + "leave ai mode, back to the terminal" + CX)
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
        return [CD + "[check]" + CX + " " + CYL + "no file number in there. like: " + CX + CY + "check --file 2" + CX]
    digits = ""
    for ch in raw:
        if ch.isdigit():
            digits = digits + ch
    if digits == "":
        return [CD + "[check]" + CX + " " + CYL + "that's not a number. like: " + CX + CY + "check --file 2" + CX]
    n = int(digits)
    if n < 1 or n > len(files):
        return [CD + "[check]" + CX + " " + CYL + "no file " + str(n) + " in here, i only hold " + CX + CY + str(len(files)) + CX]
    f = files[n - 1]
    if not f["ok"]:
        return [CD + "[check]" + CX + " " + CY + f["name"] + CX + " " + CYL + "can't even be read, " + f["error"] + CX]
    return [CD + "[check]" + CX + " " + CY + f["name"] + CX + " is " + CG + kind_of_osint(f["data"]) + CX]


def bar_of(pts, maxpts):
    filled = 0
    if maxpts > 0:
        filled = int(round(20 * pts / maxpts))
    if filled > 20:
        filled = 20
    ratio = 0
    if maxpts > 0:
        ratio = pts / maxpts
    col = CG
    if ratio >= 0.66:
        col = CRD
    elif ratio >= 0.34:
        col = CYL
    return "[" + col + ("#" * filled) + CX + CD + ("." * (20 - filled)) + CX + "]"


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
        return [CD + "[risk]" + CX + " " + CYL + "nothing readable to score. feed me some osint files first" + CX]
    if total >= 80:
        verdict = CRD + CB + "very high, most of this person is an open book" + CX
    elif total >= 50:
        verdict = CRD + "high, a lot of them is findable with plain searching" + CX
    elif total >= 20:
        verdict = CYL + "medium, some doors are open but not all" + CX
    else:
        verdict = CG + "low, only little bits stick out" + CX
    lines = []
    lines.append(CD + "[risk]" + CX + " " + CW + "the risk graph, built from every file i'm holding:" + CX)
    lines.append("")
    for r in rows:
        lines.append("  " + CW + r[0].ljust(16) + CX + bar_of(r[1], r[2]) + " " + CD + str(r[1]).rjust(2) + "/" + str(r[2]) + CX + "  " + CD + r[3] + CX)
    lines.append("")
    lines.append("  " + CW + "overall".ljust(16) + CX + bar_of(total, 100) + " " + CD + str(total) + "/100" + CX)
    lines.append("")
    lines.append(CD + "[risk] verdict: " + CX + verdict)
    return lines


def parse_name(text):
    bits = text.split()
    bits = bits[1:]
    name_bits = []
    for b in bits:
        if b != "--":
            name_bits.append(b)
    return " ".join(name_bits).strip()


def known_names(files):
    names = []
    for f in files:
        if f["ok"] and type(f["data"]) == dict:
            u = f["data"].get("user")
            n = f["data"].get("name")
            for v in (u, n):
                if v and str(v) not in names:
                    names.append(str(v))
    return names


def folder_names():
    try:
        everything = os.listdir(".")
    except Exception:
        return []
    cand = []
    for f in everything:
        if f.endswith(".json") and os.path.isfile(f):
            cand.append(f)
    cand.sort()
    boxes = read_all(cand)
    return known_names(boxes)


def find_name_files(name):
    want = name.strip().lower().replace(" ", "_")
    if want == "":
        return []
    try:
        everything = os.listdir(".")
    except Exception:
        everything = []
    cand = []
    for f in everything:
        if f.endswith(".json") and os.path.isfile(f):
            cand.append(f)
    cand.sort()
    picked = []
    for f in cand:
        box = read_one(f)
        stem = os.path.basename(f)[:-5].lower()
        hit = False
        if want in stem:
            hit = True
        if box["ok"] and type(box["data"]) == dict:
            who1 = str(box["data"].get("user", "")).lower().replace(" ", "_")
            who2 = str(box["data"].get("name", "")).lower().replace(" ", "_")
            if who1 == want or who2 == want:
                hit = True
            if who1 != "" and want in who1:
                hit = True
            if who2 != "" and want in who2:
                hit = True
        if hit:
            picked.append(box)
    return picked


def target_lines(name, files):
    lines = []
    if name == "":
        lines.append(CD + "[target]" + CX + " " + CYL + "tell me who to lock onto. like: " + CX + CY + "target -- bob" + CX)
        names = known_names(files)
        if len(names) > 0:
            lines.append(CD + "names in the files i hold: " + CX + CY + ", ".join(names) + CX)
        return lines
    found = find_name_files(name)
    if len(found) == 0:
        lines.append(CD + "[target]" + CX + " " + CYL + "no files for " + CX + CY + name + CYL + " in this folder" + CX)
        names = folder_names()
        if len(names) > 0:
            lines.append(CD + "but i can see these names: " + CX + CY + ", ".join(names) + CX)
        return lines
    lines.append(CD + "[target]" + CX + " locked onto " + CY + CB + name + CX + CD + ", holding " + CX + CG + str(len(found)) + CX + CD + " file(s) now:" + CX)
    num = 1
    for f in found:
        lines.append("  " + CD + str(num) + "." + CX + " " + CW + f["name"] + CX + "  ->  " + note_of(f))
        num = num + 1
    lines.append(CD + "the rest is out of the way. " + CY + "risk" + CX + CD + " and " + CY + "check --file" + CX + CD + " now run on these only" + CX)
    return lines


def run_cmd(text, files):
    t = text.strip().lower()
    if t == "":
        return {"lines": [], "name": None, "files": None}
    if t in ("help", "--help", "-h", "ai --help", "ai -h"):
        return {"lines": help_lines(), "name": None, "files": None}
    if t.startswith("check"):
        return {"lines": check_lines(text, files), "name": None, "files": None}
    if t in ("risk", "risk graph", "riskgraph"):
        return {"lines": risk_lines(files), "name": None, "files": None}
    if t.startswith("target"):
        name = parse_name(text)
        found = find_name_files(name) if name != "" else []
        if name != "" and len(found) > 0:
            return {"lines": target_lines(name, files), "name": name.strip(), "files": found}
        return {"lines": target_lines(name, files), "name": None, "files": None}
    return {"lines": [CD + "[ai]" + CX + " " + CYL + "don't know that one. " + CX + CY + "AI --help" + CYL + " shows what i can do" + CX], "name": None, "files": None}


def run_mode(names):
    got = start(names)
    for ln in got["lines"]:
        print(" " + ln)
    print()
    cur = ""
    files = got["files"]
    while True:
        try:
            if cur == "":
                a = input(" " + CY + "AI" + CX + CD + " > " + CX).strip()
            else:
                a = input(" " + CY + "AI" + CX + CY + " " + cur + CX + CD + " > " + CX).strip()
        except EOFError:
            print()
            break
        except KeyboardInterrupt:
            print()
            break
        if a.lower() in ("exit", "quit", "q", "back"):
            print(" " + CD + "ai mode off, back to the terminal" + CX)
            print()
            break
        if a == "":
            continue
        try:
            res = run_cmd(a, files)
        except Exception as e:
            res = {"lines": [CD + "[ai]" + CX + " " + CYL + "choked on that one (" + str(e) + ")" + CX], "name": None, "files": None}
        for ln in res["lines"]:
            print(" " + ln)
        if res.get("name"):
            cur = res["name"]
        if res.get("files") is not None:
            files = res["files"]
        print()


def start(paths):
    if len(paths) == 0:
        return {"files": [], "lines": [CD + "[ai]" + CX + " " + CYL + "got handed no files at all" + CX]}
    all_files = read_all(paths)
    return {"files": all_files, "lines": open_lines(all_files)}
