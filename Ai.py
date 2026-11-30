import os
import json
import shutil
import sys
import time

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
    lines.append("  " + CY + "menu" + CX + "               " + CD + "opens the research menu, arrows to move, enter runs" + CX)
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


def find_name_paths(name):
    want = name.strip().lower().replace(" ", "_")
    if want == "":
        return []
    paths = []
    for root, dirs, names in os.walk("."):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for f in names:
            if f.endswith(".json"):
                paths.append(os.path.join(root, f))
    paths.sort()
    picked = []
    for path in paths:
        stem = os.path.basename(path)[:-5].lower()
        if stem.startswith("research_"):
            continue
        box = read_one(path)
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
            picked.append(path)
    return picked


def find_name_files(name):
    picked = []
    for path in find_name_paths(name):
        picked.append(read_one(path))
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


MENU_ROWS = [
    ["identity builder", "pulls every name, username, email and phone into one profile"],
    ["site map", "every site and platform where the person shows up"],
    ["timeline", "sorts all the saved events by time"],
    ["link digger", "digs out every link and which domains they point at"],
    ["cross match", "finds the same person repeated across files"],
    ["auto research", "builds its own plan, runs everything, arranges the folder"],
]


def draw_menu(name, sel):
    who = name if name != "" else "no target yet"
    print(CD + "" + CX + " " + CY + CB + "RESEARCH MENU" + CX + " " + CD + "" + CX)
    print(CD + "target: " + CX + CY + who + CX + CD + "  * arrows move * enter runs * q leaves" + CX)
    i = 0
    for row in MENU_ROWS:
        num = str(i + 1)
        if i == sel:
            print(" " + CY + "> " + num + ". " + CB + row[0] + CX + " " + CD + "- " + row[1] + CX)
        else:
            print(" " + CD + "  " + num + ". " + row[0] + " - " + row[1] + CX)
        i = i + 1


def erase_menu():
    print("\033[8A\033[J", end="")

    
def read_key():
    try:
        import msvcrt
        ch = msvcrt.getwch()
        if ch in ("\r", "\n"):
            return "enter"
        if ch == "\x03":
            return "quit"
        if ch in ("\x00", "\xe0"):
            ch2 = msvcrt.getwch()
            if ch2 == "H":
                return "up"
            if ch2 == "P":
                return "down"
            return "other"
        return ch
    except ImportError:
        pass
    try:
        import termios
        import tty
        old = termios.tcgetattr(0)
        tty.setraw(0)
        try:
            ch = sys.stdin.read(1)
            if ch == "\x1b":
                ch2 = sys.stdin.read(1)
                if ch2 == "[":
                    ch3 = sys.stdin.read(1)
                    if ch3 == "A":
                        return "up"
                    if ch3 == "B":
                        return "down"
                    return "other"
                return "other"
            if ch in ("\r", "\n"):
                return "enter"
            if ch == "\x03":
                return "quit"
            return ch
        finally:
            termios.tcsetattr(0, termios.TCSADRAIN, old)
    except Exception:
        pass
    line = sys.stdin.readline().strip()
    if line == "":
        return "quit"
    return line


def run_menu(name):
    sel = 0
    while True:
        draw_menu(name, sel)
        key = read_key()
        erase_menu()
        if key == "up":
            sel = (sel - 1) % len(MENU_ROWS)
            continue
        if key == "down":
            sel = (sel + 1) % len(MENU_ROWS)
            continue
        if key in ("quit", "q", "Q"):
            return None
        if key == "enter":
            return sel + 1
        if key in ("1", "2", "3", "4", "5", "6"):
            return int(key)

        
def all_data(files):
    dicts = []
    for f in files:
        if f["ok"] and type(f["data"]) == dict:
            dicts.append((f["name"], f["data"]))
    return dicts


def uniq_add(pile, val):
    if val and str(val) not in pile:
        pile.append(str(val))

        
def alg_identity(files):
    users = []
    names = []
    emails = []
    phones = []
    shapes = []
    nfiles = 0
    for fname, d in all_data(files):
        nfiles = nfiles + 1
        if "items" in d and type(d["items"]) == dict:
            piles = d["items"]
            for p in piles.get("sweeps", []):
                uniq_add(users, p.get("user"))
            for p in piles.get("phones", []):
                uniq_add(phones, p.get("number"))
            for p in piles.get("emails", []):
                uniq_add(emails, p.get("addr"))
            for p in piles.get("plans", []):
                uniq_add(names, p.get("name"))
        uniq_add(users, d.get("user"))
        uniq_add(names, d.get("name"))
        uniq_add(emails, d.get("addr"))
        uniq_add(phones, d.get("number"))
        for s in d.get("shapes", []):
            uniq_add(shapes, s)
    lines = []
    lines.append(CD + " " + CX + CW + "identity builder" + CX + CD + " " + CX)
    if len(names) == 0:
        lines.append("  " + CD + "name(s): none on record" + CX)
    else:
        lines.append("  " + CD + "name(s): " + CX + CG + ", ".join(names) + CX)
    if len(users) == 0:
        lines.append("  " + CD + "username(s): none on record" + CX)
    else:
        lines.append("  " + CD + "username(s): " + CX + CG + ", ".join(users) + CX)
    if len(emails) == 0:
        lines.append("  " + CD + "email(s): none on record" + CX)
    else:
        lines.append("  " + CD + "email(s): " + CX + CG + ", ".join(emails) + CX)
    if len(phones) == 0:
        lines.append("  " + CD + "phone(s): none on record" + CX)
    else:
        lines.append("  " + CD + "phone(s): " + CX + CG + ", ".join(phones) + CX)
    if len(shapes) == 0:
        lines.append("  " + CD + "alias shapes: none" + CX)
    else:
        lines.append("  " + CD + "alias shapes: " + CX + CY + ", ".join(shapes) + CX)
    lines.append("  " + CD + "built from " + str(nfiles) + " file(s)" + CX)
    findings = {"names": names, "users": users, "emails": emails, "phones": phones, "shapes": shapes}
    return "identity builder", findings, lines


def alg_sites(files):
    sites = {}
    for fname, d in all_data(files):
        if "items" in d and type(d["items"]) == dict:
            for p in d["items"].get("sweeps", []):
                for r in p.get("found", []):
                    if type(r) == list and len(r) > 0:
                        sites[str(r[0])] = sites.get(str(r[0]), 0) + 1
        for r in d.get("found", []):
            if type(r) == list and len(r) > 0:
                sites[str(r[0])] = sites.get(str(r[0]), 0) + 1
        for r in d.get("site_hits", []):
            if type(r) == list and len(r) > 0:
                sites[str(r[0])] = sites.get(str(r[0]), 0) + 1
    lines = []
    lines.append(CD + " " + CX + CW + "site map" + CX + CD + " " + CX)
    if len(sites) == 0:
        lines.append("  " + CD + "no site hits in these files" + CX)
    else:
        for s in sites:
            lines.append("  " + CY + s + CX + CD + " - " + CX + CG + str(sites[s]) + " hit(s)" + CX)
        lines.append("  " + CD + str(len(sites)) + " site(s) total" + CX)
    return "site map", sites, lines


def alg_timeline(files):
    events = []
    for fname, d in all_data(files):
        if "items" in d and type(d["items"]) == dict:
            piles = d["items"]
            for p in piles.get("sweeps", []):
                events.append([str(p.get("when") or "unknown time"), "sweep of " + str(p.get("user", "?"))])
            for p in piles.get("phones", []):
                events.append([str(p.get("when") or "unknown time"), "phone check of " + str(p.get("number", "?"))])
            for p in piles.get("emails", []):
                events.append([str(p.get("when") or "unknown time"), "email check of " + str(p.get("addr", "?"))])
            for p in piles.get("plans", []):
                events.append([str(p.get("when") or "unknown time"), "deep plan for " + str(p.get("name", "?"))])
        if "user" in d and "found" in d:
            events.append([str(d.get("when") or "unknown time"), "sweep of " + str(d.get("user", "?"))])
        if "number" in d:
            events.append([str(d.get("when") or "unknown time"), "phone check of " + str(d.get("number", "?"))])
        if "addr" in d:
            events.append([str(d.get("when") or "unknown time"), "email check of " + str(d.get("addr", "?"))])
        if "name" in d and "steps" in d:
            events.append([str(d.get("when") or "unknown time"), "deep plan for " + str(d.get("name", "?"))])
        if "q" in d and "got" in d:
            events.append([str(d.get("when") or "unknown time"), "web search for \"" + str(d.get("q", "?")) + "\""])
    events.sort(key=lambda e: e[0])
    lines = []
    lines.append(CD + " " + CX + CW + "timeline" + CX + CD + " " + CX)
    if len(events) == 0:
        lines.append("  " + CD + "no events with times in these files" + CX)
    for e in events:
        lines.append("  " + CYL + e[0] + CX + " " + CD + "|" + CX + " " + CW + e[1] + CX)
    findings = {"events": events}
    return "timeline", findings, lines


def alg_links(files):
    urls = []
    for fname, d in all_data(files):
        if "items" in d and type(d["items"]) == dict:
            piles = d["items"]
            for p in piles.get("plans", []):
                for r in p.get("links", []):
                    if type(r) == list and len(r) > 1:
                        urls.append(str(r[1]))
            for p in piles.get("web", []):
                if type(p) == list and len(p) > 1:
                    urls.append(str(p[1]))
                elif type(p) == dict and p.get("url"):
                    urls.append(str(p.get("url")))
        for r in d.get("links", []):
            if type(r) == list and len(r) > 1:
                urls.append(str(r[1]))
        for r in d.get("got", []):
            if type(r) == list and len(r) > 1:
                urls.append(str(r[1]))
    doms = {}
    for u in urls:
        bits = u.split("/")
        dom = u
        if len(bits) > 2:
            dom = bits[2]
        doms[dom] = doms.get(dom, 0) + 1
    lines = []
    lines.append(CD + " " + CX + CW + "link digger" + CX + CD + " " + CX)
    if len(urls) == 0:
        lines.append("  " + CD + "no links saved in these files" + CX)
    else:
        for dom in doms:
            lines.append("  " + CY + dom + CX + CD + " - " + CX + CG + str(doms[dom]) + " link(s)" + CX)
        lines.append("  " + CD + str(len(urls)) + " link(s) over " + str(len(doms)) + " domain(s)" + CX)
    findings = {"urls": urls, "domains": doms}
    return "link digger", findings, lines


def alg_match(files):
    marks = {}
    for fname, d in all_data(files):
        vals = []
        if d.get("user"):
            vals.append(("user", d.get("user")))
        if d.get("name"):
            vals.append(("name", d.get("name")))
        if d.get("addr"):
            vals.append(("email", d.get("addr")))
        if d.get("number"):
            vals.append(("phone", d.get("number")))
        for s in d.get("shapes", []):
            vals.append(("shape", s))
        if "items" in d and type(d["items"]) == dict:
            piles = d["items"]
            for p in piles.get("sweeps", []):
                if p.get("user"):
                    vals.append(("user", p.get("user")))
            for p in piles.get("phones", []):
                if p.get("number"):
                    vals.append(("phone", p.get("number")))
            for p in piles.get("emails", []):
                if p.get("addr"):
                    vals.append(("email", p.get("addr")))
        for kind, v in vals:
            key = kind + ":" + str(v).lower()
            if key not in marks:
                marks[key] = []
            if fname not in marks[key]:
                marks[key].append(fname)
    repeats = {}
    for key in marks:
        if len(marks[key]) > 1:
            repeats[key] = marks[key]
    lines = []
    lines.append(CD + " " + CX + CW + "cross match" + CX + CD + " " + CX)
    if len(repeats) == 0:
        lines.append("  " + CD + "no identifier shows up in more than one file" + CX)
    for key in repeats:
        bits = key.split(":", 1)
        lines.append("  " + CY + bits[1] + CX + CD + " (" + bits[0] + ") shows up in " + CX + CG + str(len(repeats[key])) + " file(s)" + CX)
    return "cross match", repeats, lines


ALGS = [
    ("identity builder", alg_identity),
    ("site map", alg_sites),
    ("timeline", alg_timeline),
    ("link digger", alg_links),
    ("cross match", alg_match),
]


def safe_name(name):
    return name.strip().lower().replace(" ", "_")


def save_research(name, payload):
    safe = safe_name(name)
    fname = "research_" + safe + ".json"
    if safe != "" and os.path.isdir(safe):
        fname = os.path.join(safe, fname)
    try:
        f = open(fname, "w", encoding="utf-8")
        json.dump(payload, f, indent=2)
        f.close()
        return fname
    except Exception:
        return ""


def arrange_folder(name):
    safe = safe_name(name)
    if safe == "":
        return "", []
    try:
        os.makedirs(safe, exist_ok=True)
    except Exception:
        return "", []
    moved = []
    for path in find_name_paths(name):
        base = os.path.basename(path)
        dest = os.path.join(safe, base)
        if os.path.abspath(path) == os.path.abspath(dest):
            continue
        try:
            shutil.move(path, dest)
            moved.append(base)
        except Exception:
            pass
    return safe, moved


def auto_research(name, files):
    lines = []
    lines.append(CD + "[auto]" + CX + " " + CW + "building my own research plan for " + CX + CY + CB + name + CX)
    plan = []
    for fname, d in all_data(files):
        if d.get("user") or d.get("name") or d.get("addr") or d.get("number") or d.get("shapes"):
            if "identity builder" not in plan:
                plan.append("identity builder")
        if d.get("found") or d.get("site_hits"):
            if "site map" not in plan:
                plan.append("site map")
        if d.get("when") or "items" in d:
            if "timeline" not in plan:
                plan.append("timeline")
        if d.get("links") or d.get("got"):
            if "link digger" not in plan:
                plan.append("link digger")
        if "items" in d:
            if "cross match" not in plan:
                plan.append("cross match")
    if len(files) > 1 and "cross match" not in plan:
        plan.append("cross match")
    if len(plan) == 0:
        plan = ["identity builder", "site map", "timeline", "link digger", "cross match"]
    lines.append(CD + "[auto] my plan: " + CX + CY + " -> ".join(plan) + CX)
    findings_all = {}
    for title, fn in ALGS:
        if title in plan:
            t, find, ln = fn(files)
            findings_all[t] = find
            for x in ln:
                lines.append(x)
    folder, moved = arrange_folder(name)
    if folder != "":
        if len(moved) > 0:
            lines.append(CD + "[auto]" + CX + " " + CG + "arranged " + CX + CY + str(len(moved)) + CX + CG + " file(s) into the folder " + CX + CY + folder + "/" + CX)
            for m in moved:
                lines.append("  " + CD + "- " + m + CX)
        else:
            lines.append(CD + "[auto]" + CX + " " + CD + "files were already sitting in " + CX + CY + folder + "/" + CX)
    held = files
    if folder != "":
        held = []
        for path in find_name_paths(name):
            held.append(read_one(path))
    payload = {"target": name, "saved": time.strftime("%Y-%m-%d %H:%M:%S"), "plan": plan, "folder": folder, "moved": moved, "findings": findings_all}
    where = save_research(name, payload)
    if where != "":
        lines.append(CD + "[saved]" + CX + " " + CG + "full research written to " + CX + CY + where + CX)
    else:
        lines.append(CD + "[saved]" + CX + " " + CYL + "couldn't write the research file" + CX)
    lines.append(CD + "[auto]" + CX + " " + CG + "research done, " + CX + CW + str(len(plan)) + CX + CG + " algorithm(s) ran, summary is above" + CX)
    return lines, held


def run_research(pick, name, files):
    who = name if name != "" else "unknown"
    if pick < 1 or pick > 6:
        return ([CD + "[research]" + CX + " " + CYL + "no algorithm number " + str(pick) + CX], None)
    if pick == 6:
        return auto_research(who, files)
    title, fn = ALGS[pick - 1]
    t, findings, lines = fn(files)
    payload = {"target": who, "saved": time.strftime("%Y-%m-%d %H:%M:%S"), "algorithm": title, "findings": findings}
    where = save_research(who, payload)
    if where != "":
        lines.append(CD + "[saved]" + CX + " " + CG + "research written to " + CX + CY + where + CX)
    else:
        lines.append(CD + "[saved]" + CX + " " + CYL + "couldn't write the research file" + CX)
    return lines, None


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
            return {"lines": target_lines(name, files), "name": name.strip(), "files": found, "menu": True}
        return {"lines": target_lines(name, files), "name": None, "files": None}
    if t in ("menu", "research"):
        return {"lines": [], "name": None, "files": None, "menu": True}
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
        if res.get("menu"):
            while True:
                pick = run_menu(cur)
                if pick is None:
                    print(" " + CD + "back to the ai prompt" + CX)
                    break
                print()
                out, newfiles = run_research(pick, cur, files)
                for ln in out:
                    print(" " + ln)
                print()
                if newfiles is not None:
                    files = newfiles
        print()


def start(paths):
    if len(paths) == 0:
        return {"files": [], "lines": [CD + "[ai]" + CX + " " + CYL + "got handed no files at all" + CX]}
    all_files = read_all(paths)
    return {"files": all_files, "lines": open_lines(all_files)}
