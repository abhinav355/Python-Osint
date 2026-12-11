import os
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time

CY = "\033[96m"
CG = "\033[92m"
CW = "\033[97m"
CB = "\033[1;97m"
CYL = "\033[93m"
CRD = "\033[91m"
CD = "\033[90m"
CX = "\033[0m"

BRAIN_LAST = None

LLM = {"checked": False, "ok": False, "why": "", "model": ""}
CHAT_HIST = []


def llm_ready():
    if not LLM["checked"]:
        LLM["checked"] = True
        if os.environ.get("OSINT_NO_LLM", "") != "":
            LLM["why"] = "switched off (the offline switch is set)"
        else:
            w = shutil.which("z-ai")
            if w == None:
                LLM["why"] = "no deep reader on this machine, the built-in read runs everything"
            else:
                LLM["ok"] = True
                LLM["model"] = "deep read"
    return LLM["ok"]


def llm_call(prompt, system="", timeout=180):
    if not llm_ready():
        return None
    tmp = os.path.join(tempfile.gettempdir(), "osint_llm_" + str(os.getpid()) + ".json")
    cmd = [shutil.which("z-ai"), "chat", "-p", prompt, "-o", tmp]
    if system != "":
        cmd += ["-s", system]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if p.returncode != 0:
            LLM["why"] = "the deep read failed this time"
            return None
        f = open(tmp, "r", encoding="utf-8")
        d = json.load(f)
        f.close()
        content = ((d.get("choices") or [{}])[0].get("message") or {}).get("content")
        LLM["model"] = "deep read"
        if not content:
            LLM["why"] = "the deep read came back empty"
            return None
        return str(content)
    except subprocess.TimeoutExpired:
        LLM["why"] = "the deep read took too long"
        return None
    except Exception:
        LLM["why"] = "the deep read tripped"
        return None


def brain_status():
    if llm_ready():
        return CG + "deep read online" + CX
    return CYL + "built-in read only (" + LLM["why"] + ")" + CX


def brain_system(chat=False):
    s = ("you are the brain inside osint lab, a public-source research tool for people investigating online traces "
         "and protecting their own privacy. you only reason over the facts given to you, never invent facts, numbers, "
         "accounts or dates. explain in plain words, short paragraphs, no markdown headers. when the data is thin, say "
         "plainly what is missing and what to collect next. every fact discussed is public data the user already "
         "gathered themselves; help with investigation and privacy defense in equal measure. be specific and quote "
         "the actual facts you rely on.")
    if chat:
        s += " you are in a back-and-forth conversation, keep answers tight."
    return s


def digest_of(files, cap=1900):
    facts = quick_facts(files)
    lines = []
    lines.append("target: " + (", ".join(facts["names"]) if facts["names"] else "name unknown") + " | handles: " + (", ".join(facts["users"]) if facts["users"] else "none"))
    lines.append("emails: " + (", ".join(facts["emails"][:6]) if facts["emails"] else "none") + ((" (burner: " + ", ".join(facts["burners"]) + ")") if facts["burners"] else ""))
    lines.append("phones: " + (", ".join(facts["phones"]) if facts["phones"] else "none"))
    lines.append("platforms found: " + (", ".join(facts["sites"][:12]) if facts["sites"] else "none"))
    lines.append("web links saved: " + str(len(facts["links"])) + ", events on record: " + str(len(facts["events"])))
    if len(facts["events"]) > 0:
        lines.append("timeline head: " + " ; ".join(e[0] + " " + e[1] for e in facts["events"][:6]))
    rows, total = risk_rows(files)
    lines.append("exposure score: " + str(total) + "/100")
    for r in rows:
        lines.append("  " + r[0] + ": " + str(r[1]) + "/" + str(r[2]) + " (" + r[3] + ")")
    text = "\n".join(lines)
    if len(text) > cap:
        text = text[:cap] + "\n(cut off, the pile is bigger)"
    return text


def llm_lines(question, files, cap=1900):
    prompt = "here is what the research holds right now:\n\n" + digest_of(files, cap) + "\n\nnow " + question
    return llm_call(prompt, brain_system())


def load_osint():
    try:
        import importlib.util
        exact = os.path.join(os.path.dirname(os.path.abspath(__file__)), "osint.py")
        spec = importlib.util.spec_from_file_location("osintlab", exact)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


def shapes_of_name(name):
    toks = re.findall(r"[a-z0-9]+", (name or "").lower())
    out = set()
    if len(toks) == 1:
        out.add(toks[0])
    elif len(toks) >= 2:
        a, b = toks[0], toks[-1]
        for j in ("", ".", "_", "-"):
            out.add(a + j + b)
            out.add(b + j + a)
        out.add(a[0] + b)
        out.add(a + b[0])
        out.add(a[0] + "." + b)
        out.add(a + "." + b[0])
        out.add(a[0] + "_" + b)
        out.add(a[0] + b[0])
    return set(s for s in out if len(s) >= 3)


def handles_in(d):
    out = set()
    if d.get("user"):
        out.add(str(d["user"]).lower())
    pb = payload_bits(d)
    for u in pb["users"]:
        out.add(u.lower())
    for n in pb["names"]:
        out.add(str(n).lower())
    for dep in d.get("deep", []):
        if type(dep) == dict and dep.get("handle"):
            out.add(str(dep["handle"]).lower())
    for s in d.get("shapes", []):
        out.add(str(s).lower())
    return out


def collect_target_files(name):
    low = (name or "").lower().strip()
    try:
        listing = sorted(os.listdir("."))
    except Exception:
        return []
    recs = []
    for fn in listing:
        if not fn.endswith(".json") or not os.path.isfile(fn):
            continue
        rec = read_one(fn)
        if rec["ok"] and type(rec["data"]) == dict:
            recs.append(rec)
    picks = []
    if low == "":
        return picks
    for rec in recs:
        d = rec["data"]
        tgt = str(d.get("target", "") or "").lower().strip()
        try:
            blob = json.dumps(d, default=str).lower()
        except Exception:
            continue
        if (tgt != "" and (tgt == low or low in tgt or tgt in low)) or low in blob or any(s in blob for s in shapes_of_name(name)):
            picks.append(rec)
    seed = set()
    for rec in picks:
        seed = seed | handles_in(rec["data"])
    seed = set(s for s in seed if len(s) >= 4)
    picked_names = set(r["name"] for r in picks)
    if len(seed) > 0:
        for rec in recs:
            if rec["name"] in picked_names:
                continue
            try:
                blob = json.dumps(rec["data"], default=str).lower()
            except Exception:
                continue
            if any(h in blob for h in seed):
                picks.append(rec)
    return picks


def read_one(path):
    try:
        f = open(path, "r", encoding="utf-8")
        raw = f.read()
        f.close()
        data = json.loads(raw)
        if type(data) == dict and not data.get("target"):
            first = raw.split("\n", 1)[0]
            m = re.search(r'"target"\s*:\s*"([^"]+)"', first)
            if m:
                data = dict(data)
                data["target"] = m.group(1)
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
    if data.get("probe") == True:
        return "a live probe record, sent back by osint.py at " + str(data.get("when", "?"))
    if "site_hits" in data and "answers" in data:
        return "an easy mode file, the full run for " + str(data.get("target", "?"))
    if "q" in data and "got" in data:
        return "a web search file, the hunt for \"" + str(data.get("q", "?")) + "\""
    return "a json file but not an osint one, none of the usual keys in it"


def open_lines(files):
    good = 0
    for f in files:
        if f["ok"]:
            good = good + 1
    lines = []
    lines.append(CD + "────────" + CX + " " + CY + CB + "AI MODE" + CX + " " + CD + "────────" + CX)
    lines.append(CD + "holding " + CX + CG + str(len(files)) + CX + CD + " file(s), " + CX + CG + str(good) + CX + CD + " readable" + CX)
    lines.append("")
    lines.append(CW + "the plan:" + CX)
    num = 1
    for f in files:
        lines.append("  " + CD + str(num) + "." + CX + " " + CW + f["name"] + CX + "  ->  " + note_of(f))
        num = num + 1
    lines.append("")
    lines.append(CD + "brain check: " + CX + brain_status() + CD + " — ask/why/story/brief/chat use it, everything works without it too" + CX)
    lines.append(CD + "quick helps: " + CX + CY + "who" + CX + CD + " me, " + CX + CY + "ask <question>" + CX + CD + " anything, " + CX + CY + "stats" + CX + CD + " everything, " + CX + CY + "pilot" + CX + CD + " runs missions, " + CX + CY + "tip" + CX + CD + " for a trick" + CX)
    lines.append(CD + "easiest start: " + CX + CY + "ask <question>" + CX + CD + " in plain words, then " + CX + CY + "profile" + CX + CD + " for the one-screen read, " + CX + CY + "report" + CX + CD + " builds the web page, " + CX + CY + "dossier" + CX + CD + " writes it to a file" + CX)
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
    lines.append("  " + CY + "who" + CX + "                " + CD + "who is locked on and the fast facts" + CX)
    lines.append("  " + CY + "stats" + CX + "              " + CD + "how much data i hold, drawn in bars" + CX)
    lines.append("  " + CY + "find <word>" + CX + "        " + CD + "search every value in every file for a word" + CX)
    lines.append("  " + CY + "recent" + CX + "             " + CD + "the newest saved events" + CX)
    lines.append("  " + CY + "since <date>" + CX + "       " + CD + "events at or after a day, like since 2026-11-25" + CX)
    lines.append("  " + CY + "files" + CX + "              " + CD + "the file list with numbers" + CX)
    lines.append("  " + CY + "peek --file <n>" + CX + "    " + CD + "a quick look inside file number n" + CX)
    lines.append("  " + CY + "compare --file <n> --file <m>" + CX + CD + "  what two files share" + CX)
    lines.append("  " + CY + "bad" + CX + "               " + CD + "files that can't be read and why" + CX)
    lines.append("  " + CY + "dups" + CX + "              " + CD + "json files holding the exact same data" + CX)
    lines.append("  " + CY + "clear" + CX + "              " + CD + "drop the target lock, go back to every file" + CX)
    lines.append("  " + CY + "tip" + CX + "               " + CD + "one small trick to make life easier" + CX)
    lines.append("  " + CY + "brain" + CX + "             " + CD + "reopens the 7 questions after an auto research" + CX)
    lines.append("  " + CY + "pilot" + CX + "             " + CD + "tell it a mission, it plans and runs it step by step" + CX)
    lines.append("  " + CY + "ask <question>" + CX + "      " + CD + "ask in plain words, i answer from the data" + CX)
    lines.append("  " + CY + "why" + CX + "               " + CD + "reads everything and explains what it all means" + CX)
    lines.append("  " + CY + "story" + CX + "              " + CD + "the investigation told as a narrative" + CX)
    lines.append("  " + CY + "brief" + CX + "              " + CD + "a five-line intelligence briefing" + CX)
    lines.append("  " + CY + "chat <message>" + CX + "     " + CD + "back-and-forth talk, chat off wipes the thread" + CX)
    lines.append("  " + CY + "probe" + CX + "              " + CD + "sends handles and mail to osint.py live, receives fresh records back" + CX)
    lines.append("  " + CY + "report" + CX + "             " + CD + "builds the whole picture into one html web report page" + CX)
    lines.append("  " + CY + "insight" + CX + "            " + CD + "what the data means, not just what it says" + CX)
    lines.append("  " + CY + "trust" + CX + "              " + CD + "grades every fact by how many files back it" + CX)
    lines.append("  " + CY + "link <a> <b>" + CX + "       " + CD + "traces how two things connect" + CX)
    lines.append("  " + CY + "plan" + CX + "              " + CD + "the exact next commands, ready to paste" + CX)
    lines.append("  " + CY + "dossier" + CX + "           " + CD + "writes the whole picture to dossier_<name>.txt" + CX)
    lines.append("  " + CY + "alias <name>" + CX + "       " + CD + "forges username shapes, marks the confirmed ones" + CX)
    lines.append("  " + CY + "explain <thing>" + CX + "     " + CD + "what a command is for and when to use it" + CX)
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


def bar_num(n, biggest, width):
    filled = 0
    if biggest > 0:
        filled = int(round(width * n / biggest))
    if filled > width:
        filled = width
    col = CG
    if biggest > 0 and n >= biggest * 0.66:
        col = CRD
    elif biggest > 0 and n >= biggest * 0.34:
        col = CYL
    return "[" + col + ("#" * filled) + CX + CD + ("." * (width - filled)) + CX + "]"


def hr():
    return CD + "────────────────────────────────────────" + CX


def section(title):
    return CD + "── " + CX + CW + title + CX + CD + " ──" + CX


def risk_rows(files):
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
        pb = payload_bits(d)
        emails = emails + len(pb["emails"])
        phones = phones + len(pb["phones"])
        if len(pb["burners"]) > 0:
            burner = True
        for s in pb["users"] + pb["names"]:
            handles.append(str(s))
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
    return rows, total


def risk_lines(files):
    rows, total = risk_rows(files)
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
    paths = []
    for root, dirs, names in os.walk("."):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for f in names:
            if f.endswith(".json"):
                paths.append(os.path.join(root, f))
    paths.sort()
    boxes = []
    for p in paths:
        boxes.append(read_one(p))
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


TIPS = [
    "target -- <name> first, everything else gets sharper after that.",
    "find <word> digs through every value in every file, even the nested ones.",
    "dups shows json files holding the exact same data, so you can drop one.",
    "bad lists the files that can't be read and tells you why they broke.",
    "recent shows the newest saved events without building the full timeline.",
    "auto research builds its own plan, runs it all and tidies the folder.",
    "shape forge guesses usernames from a real name and marks the confirmed ones.",
    "stats is the fastest way to see how much data you actually have.",
    "peek --file 2 opens file 2 without leaving the prompt.",
    "since 2026-11-25 shows everything that happened after that day.",
    "clear drops the target lock and goes back to every file.",
    "the menu runs on arrow keys, enter to run, q to leave, any time.",
    "pilot is the do-it-for-me mode: say the mission once, it plans and runs it.",
    "ask <question> answers in plain words — no command to memorize.",
    "insight tells you what the data means, trust tells you which facts hold up.",
    "plan writes the exact next terminal commands, ready to paste.",
    "dossier writes everything to one txt — the fastest way to hand findings over.",
    "why and story go deep when they can, and fall back to the built-in read when they can't.",
]


def who_lines(name, files):
    lines = []
    lines.append(section("who"))
    if name == "":
        lines.append("  " + CD + "no target locked right now" + CX)
        lines.append("  " + CD + "like: " + CX + CY + "target -- bob" + CX)
        g = guess_target(files)
        if g != "":
            lines.append("  " + CD + "but the data keeps pointing at " + CX + CY + g + CX + CD + " — lock it with: " + CX + "target -- " + g + CX)
    else:
        lines.append("  " + CD + "locked onto: " + CX + CY + CB + name + CX)
    good = 0
    for f in files:
        if f["ok"]:
            good = good + 1
    lines.append("  " + CD + "holding " + CX + CG + str(len(files)) + CX + CD + " file(s), " + CX + CG + str(good) + CX + CD + " readable" + CX)
    names = []
    users = []
    emails = []
    phones = []
    for fname, d in all_data(files):
        uniq_add(names, d.get("name"))
        uniq_add(users, d.get("user"))
        uniq_add(emails, d.get("addr"))
        uniq_add(phones, d.get("number"))
    if len(names) > 0:
        lines.append("  " + CD + "name(s): " + CX + CG + ", ".join(names) + CX)
    if len(users) > 0:
        lines.append("  " + CD + "username(s): " + CX + CG + ", ".join(users) + CX)
    if len(emails) > 0:
        lines.append("  " + CD + "email(s): " + CX + CG + ", ".join(emails) + CX)
    if len(phones) > 0:
        lines.append("  " + CD + "phone(s): " + CX + CG + ", ".join(phones) + CX)
    if name != "":
        lines.append("  " + CD + "menu runs the deep research, " + CX + CY + "risk" + CX + CD + " scores the exposure, " + CX + CY + "clear" + CX + CD + " drops the lock" + CX)
    return lines


def stats_lines(files):
    good = 0
    bad = 0
    emails = 0
    phones = 0
    sites = 0
    links = 0
    shapes = 0
    users = []
    for f in files:
        if not f["ok"]:
            bad = bad + 1
            continue
        if type(f["data"]) != dict:
            continue
        good = good + 1
        d = f["data"]
        if d.get("addr"):
            emails = emails + 1
        if d.get("number"):
            phones = phones + 1
        sites = sites + len(d.get("found", [])) + len(d.get("site_hits", []))
        links = links + len(d.get("links", [])) + len(d.get("got", []))
        shapes = shapes + len(d.get("shapes", []))
        uniq_add(users, d.get("user"))
        if "items" in d and type(d["items"]) == dict:
            piles = d["items"]
            for p in piles.get("sweeps", []):
                sites = sites + len(p.get("found", []))
                uniq_add(users, p.get("user"))
            emails = emails + len(piles.get("emails", []))
            phones = phones + len(piles.get("phones", []))
            for p in piles.get("plans", []):
                links = links + len(p.get("links", []))
    events = len(collect_events(files))
    lines = []
    lines.append(section("stats"))
    lines.append("  " + CD + "files: " + CX + CG + str(good) + CX + CD + " good, " + CX + CYL + str(bad) + CX + CD + " broken" + CX)
    rows = [["emails", emails, 10], ["phones", phones, 10], ["sites", sites, 20], ["links", links, 20], ["events", events, 20], ["shapes", shapes, 10], ["users", len(users), 10]]
    biggest = 1
    for r in rows:
        if r[1] > biggest:
            biggest = r[1]
    for r in rows:
        lines.append("  " + CD + r[0].ljust(8) + CX + bar_num(r[1], biggest, 14) + " " + CY + str(r[1]) + CX)
    total = emails + phones + sites + links + events + shapes + len(users)
    lines.append("  " + CD + "all together: " + CX + CG + CB + str(total) + CX + CD + " bit(s) of data" + CX)
    return lines


def find_lines(word, files):
    lines = []
    lines.append(section("find"))
    w = word.strip().lower()
    if w == "":
        lines.append("  " + CD + "tell me the word. like: " + CX + CY + "find github" + CX)
        return lines
    lines.append("  " + CD + "searching every value for \"" + CX + CY + word.strip() + CX + CD + "\":" + CX)
    total = 0
    hit_files = 0
    for fname, d in all_data(files):
        found = 0
        samples = []
        if w in fname.lower():
            found = found + 1
        for s in all_texts(d):
            if w in s.lower():
                found = found + 1
                if len(samples) < 3:
                    samples.append(s)
        if found > 0:
            hit_files = hit_files + 1
            total = total + found
            lines.append("  " + CY + fname + CX + " " + bar_num(found, 20, 10) + " " + CG + str(found) + " hit(s)" + CX)
            for s in samples:
                show = s
                if len(show) > 60:
                    show = show[:60] + "..."
                lines.append("      " + CD + "- " + CX + CW + show + CX)
    if total == 0:
        lines.append("  " + CYL + "nothing found, that word is in no file i hold" + CX)
    else:
        lines.append("  " + CD + "done: " + CX + CG + str(total) + CX + CD + " hit(s) across " + CX + CY + str(hit_files) + CX + CD + " file(s)" + CX)
    return lines


def recent_lines(files):
    events = collect_events(files)
    lines = []
    lines.append(section("recent"))
    if len(events) == 0:
        lines.append("  " + CD + "no events with times in these files" + CX)
        return lines
    lines.append("  " + CD + "the newest things on record:" + CX)
    last = events[-5:]
    last.reverse()
    for e in last:
        lines.append("  " + CYL + e[0] + CX + " " + CD + "|" + CX + " " + CW + e[1] + CX)
    busiest = ""
    bignum = 0
    days = {}
    for e in events:
        day = e[0][:10]
        days[day] = days.get(day, 0) + 1
    for day in days:
        if days[day] > bignum:
            bignum = days[day]
            busiest = day
    if busiest != "":
        lines.append("  " + CD + "busiest day was " + CX + CY + busiest + CX + CD + " with " + CX + CY + str(bignum) + CX + CD + " event(s)" + CX)
    lines.append("  " + CD + "the full order lives in the " + CX + CY + "menu" + CX + CD + " (timeline)" + CX)
    return lines


def since_lines(word, files):
    lines = []
    lines.append(section("since"))
    w = word.strip()
    if w == "":
        lines.append("  " + CD + "like: " + CX + CY + "since 2026-11-25" + CX)
        return lines
    events = collect_events(files)
    picked = []
    for e in events:
        if e[0] >= w:
            picked.append(e)
    if len(picked) == 0:
        lines.append("  " + CD + "no events at or after " + CX + CY + w + CX)
        return lines
    for e in picked:
        lines.append("  " + CYL + e[0] + CX + " " + CD + "|" + CX + " " + CW + e[1] + CX)
    lines.append("  " + CD + str(len(picked)) + " event(s) at or after " + CX + CY + w + CX)
    return lines


def files_lines(files):
    lines = []
    lines.append(section("files"))
    if len(files) == 0:
        lines.append("  " + CD + "holding nothing at all" + CX)
        return lines
    num = 1
    for f in files:
        lines.append("  " + CD + str(num) + "." + CX + " " + CW + f["name"] + CX + "  ->  " + note_of(f))
        num = num + 1
    lines.append("  " + CD + "check --file <n> or peek --file <n> read number n" + CX)
    return lines


def peek_lines(text, files):
    lines = []
    lines.append(section("peek"))
    bits = text.split()
    raw = ""
    i = 0
    while i < len(bits):
        if bits[i] == "--file" and i + 1 < len(bits):
            raw = bits[i + 1]
        i = i + 1
    if raw == "":
        lines.append("  " + CD + "like: " + CX + CY + "peek --file 2" + CX)
        return lines
    digits = ""
    for ch in raw:
        if ch.isdigit():
            digits = digits + ch
    if digits == "":
        lines.append("  " + CD + "that's not a number. like: " + CX + CY + "peek --file 2" + CX)
        return lines
    n = int(digits)
    if n < 1 or n > len(files):
        lines.append("  " + CD + "no file " + str(n) + " here, i hold " + CX + CY + str(len(files)) + CX)
        return lines
    f = files[n - 1]
    if not f["ok"]:
        lines.append("  " + CYL + f["name"] + " can't be read, " + f["error"] + CX)
        return lines
    d = f["data"]
    lines.append("  " + CY + f["name"] + CX + CD + " top level looks like:" + CX)
    if type(d) == dict:
        for k in d:
            v = d[k]
            if type(v) == dict:
                lines.append("    " + CW + k + CX + CD + " -> a pile with " + str(len(v)) + " key(s)" + CX)
            elif type(v) == list:
                lines.append("    " + CW + k + CX + CD + " -> a list with " + str(len(v)) + " item(s)" + CX)
            else:
                show = str(v)
                if len(show) > 50:
                    show = show[:50] + "..."
                lines.append("    " + CW + k + CX + CD + " -> " + CX + CG + show + CX)
    elif type(d) == list:
        lines.append("    " + CD + "a list with " + str(len(d)) + " item(s)" + CX)
        for v in d[:5]:
            show = json.dumps(v)
            if len(show) > 60:
                show = show[:60] + "..."
            lines.append("      " + CD + "- " + CX + CG + show + CX)
    else:
        lines.append("    " + CD + "just a " + type(d).__name__ + " value" + CX)
    return lines


def compare_lines(text, files):
    lines = []
    lines.append(section("compare"))
    bits = text.split()
    nums = []
    for b in bits:
        if b == "--file":
            continue
        digits = ""
        for ch in b:
            if ch.isdigit():
                digits = digits + ch
        if digits != "":
            nums.append(int(digits))
    if len(nums) < 2:
        lines.append("  " + CD + "like: " + CX + CY + "compare --file 1 --file 3" + CX)
        return lines
    a = nums[0]
    b = nums[1]
    if a < 1 or a > len(files) or b < 1 or b > len(files):
        lines.append("  " + CD + "i only hold " + CX + CY + str(len(files)) + CX + CD + " file(s)" + CX)
        return lines
    fa = files[a - 1]
    fb = files[b - 1]
    if not fa["ok"] or not fb["ok"]:
        lines.append("  " + CYL + "one of them can't even be read" + CX)
        return lines
    lines.append("  " + CY + fa["name"] + CX + CD + "  vs  " + CX + CY + fb["name"] + CX)
    ma = collect_marks([fa])
    mb = collect_marks([fb])
    shared = []
    for key in ma:
        if key in mb:
            shared.append(key)
    if len(shared) == 0:
        lines.append("  " + CYL + "no shared identifiers, these two look unrelated" + CX)
    else:
        for key in shared:
            kk = key.split(":", 1)
            lines.append("  " + CG + kk[1] + CX + CD + " (" + kk[0] + ") is in both files" + CX)
    onlya = []
    for k in fa["data"]:
        if k not in fb["data"]:
            onlya.append(k)
    onlyb = []
    for k in fb["data"]:
        if k not in fa["data"]:
            onlyb.append(k)
    a_txt = ", ".join(onlya)
    if len(onlya) == 0:
        a_txt = "none"
    b_txt = ", ".join(onlyb)
    if len(onlyb) == 0:
        b_txt = "none"
    lines.append("  " + CD + "keys only in the first: " + CX + CY + a_txt + CX)
    lines.append("  " + CD + "keys only in the second: " + CX + CY + b_txt + CX)
    if len(shared) > 0:
        lines.append("  " + CD + "verdict: " + CX + CG + "same person shows up in both" + CX)
    return lines


def bad_lines(files):
    lines = []
    lines.append(section("broken files"))
    bads = []
    for f in files:
        if not f["ok"]:
            bads.append(f)
    if len(bads) == 0:
        lines.append("  " + CG + "none, every file i hold reads fine" + CX)
        return lines
    for f in bads:
        lines.append("  " + CYL + f["name"] + CX + CD + " -> " + f["error"] + CX)
        if f["error"] == "not a proper json file":
            lines.append("      " + CD + "fix hint: a missing } or an extra , usually breaks it" + CX)
        if f["error"] == "file not found":
            lines.append("      " + CD + "fix hint: it moved or got renamed, clear re-scans everything" + CX)
    lines.append("  " + CD + str(len(bads)) + " broken of " + str(len(files)) + CX)
    return lines


def dups_lines(files):
    lines = []
    lines.append(section("duplicates"))
    seen = {}
    groups = {}
    for f in files:
        if not f["ok"]:
            continue
        key = json.dumps(f["data"], sort_keys=True)
        if key not in seen:
            seen[key] = f["name"]
        else:
            if key not in groups:
                groups[key] = [seen[key]]
            groups[key].append(f["name"])
    if len(groups) == 0:
        lines.append("  " + CG + "no duplicate files, everything i hold is unique" + CX)
        return lines
    for key in groups:
        lines.append("  " + CYL + "same data in: " + CX + CY + ", ".join(groups[key]) + CX)
    lines.append("  " + CD + "you can delete all but one in each group" + CX)
    return lines


def tip_lines():
    sec = time.strftime("%S")
    i = int(sec) % len(TIPS)
    return [CD + "[tip] " + CX + CY + TIPS[i] + CX]


MENU_ROWS = [
    ["identity builder", "pulls every name, username, email and phone into one profile"],
    ["site map", "every site and platform where the person shows up"],
    ["timeline", "sorts all the saved events by time"],
    ["link digger", "digs out every link and which domains they point at"],
    ["cross match", "finds the same person repeated across files"],
    ["connection map", "draws which files tie together through shared identifiers"],
    ["deep scan", "walks every value in every file, pulls emails, phones, urls and dates"],
    ["shape forge", "forges name shapes and marks the ones already confirmed in the files"],
    ["auto research", "builds its own plan, runs everything, arranges the folder"],
]


def draw_menu(name, sel):
    who = name if name != "" else "no target yet"
    print(CD + "────────" + CX + " " + CY + CB + "RESEARCH MENU" + CX + " " + CD + "────────" + CX)
    print(CD + "target: " + CX + CY + who + CX + CD + "  * arrows move * enter runs * q leaves" + CX)
    i = 0
    for row in MENU_ROWS:
        num = str(i + 1)
        if i == sel:
            print(" " + CY + "> " + num + ". " + CB + row[0] + CX + " " + CD + "— " + row[1] + CX)
        else:
            print(" " + CD + "  " + num + ". " + row[0] + " — " + row[1] + CX)
        i = i + 1


def erase_menu():
    print("\033[" + str(len(MENU_ROWS) + 2) + "A\033[J", end="")


def read_key():
    try:
        import msvcrt
        ch = msvcrt.getwch()
        if ch in ("\r", "\n"):
            return "enter"
        if ch == "\x03":
            return "quit"
        if ch == "\x1b":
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
                import select
                wait = select.select([sys.stdin], [], [], 0.05)
                if len(wait[0]) == 0:
                    return "quit"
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
        if key == "up":
            erase_menu()
            sel = (sel - 1) % len(MENU_ROWS)
            continue
        if key == "down":
            erase_menu()
            sel = (sel + 1) % len(MENU_ROWS)
            continue
        if key in ("quit", "q", "Q", "exit", "back", "leave"):
            erase_menu()
            return None
        if key == "enter":
            return sel + 1
        if key in ("1", "2", "3", "4", "5", "6", "7", "8", "9"):
            return int(key)
        erase_menu()


def all_data(files):
    dicts = []
    for f in files:
        if f["ok"] and type(f["data"]) == dict:
            dicts.append((f["name"], f["data"]))
    return dicts


def uniq_add(pile, val):
    if val and str(val) not in pile:
        pile.append(str(val))


def word_in(needle, hay):
    n = str(needle).strip().lower()
    h = str(hay).lower()
    if n == "":
        return False
    if "@" in n or "." in n or n.isdigit():
        return n in h
    try:
        if re.search(r"(?<![a-z0-9_])" + re.escape(n) + r"(?![a-z0-9_])", h):
            return True
        return False
    except Exception:
        return n in h


def guess_target(files):
    counts = {}
    for fname, d in all_data(files):
        for key in ("name", "user"):
            v = d.get(key)
            if v and str(v).strip() != "":
                s = str(v).strip()
                counts[s] = counts.get(s, 0) + 1
    best = ""
    big = 0
    for s in counts:
        if counts[s] > big:
            big = counts[s]
            best = s
    return best


def who_of(name, files, fallback="unknown"):
    if name and str(name).strip() != "":
        return str(name).strip()
    g = guess_target(files)
    if g != "":
        return g
    return fallback


def alg_identity(files):
    users = []
    names = []
    emails = []
    phones = []
    shapes = []
    ips = []
    countries = []
    burners = []
    nfiles = 0
    for fname, d in all_data(files):
        nfiles = nfiles + 1
        if "items" in d and type(d["items"]) == dict:
            piles = d["items"]
            for p in piles.get("sweeps", []):
                uniq_add(users, p.get("user"))
            for p in piles.get("phones", []):
                uniq_add(phones, p.get("number"))
                uniq_add(countries, p.get("country"))
            for p in piles.get("emails", []):
                uniq_add(emails, p.get("addr"))
                if "burner" in str(p.get("domkind", "")).lower():
                    uniq_add(burners, p.get("addr"))
            for p in piles.get("ips", []):
                if type(p) == dict:
                    uniq_add(ips, p.get("ip"))
                elif type(p) == list and len(p) > 0:
                    uniq_add(ips, p[0])
        uniq_add(users, d.get("user"))
        uniq_add(names, d.get("name"))
        uniq_add(emails, d.get("addr"))
        uniq_add(phones, d.get("number"))
        uniq_add(countries, d.get("country"))
        if "burner" in str(d.get("domkind", "")).lower():
            uniq_add(burners, d.get("addr"))
        for s in d.get("shapes", []):
            uniq_add(shapes, s)
        for s in all_texts(d):
            if "@" in s and "." in s and " " not in s and len(s) > 5:
                uniq_add(emails, s)
            else:
                digs = ""
                only_num = True
                for ch in s:
                    if ch.isdigit():
                        digs = digs + ch
                    elif ch not in "+()- .":
                        only_num = False
                if only_num and len(digs) >= 10 and len(digs) <= 15:
                    uniq_add(phones, s.strip())
    lines = []
    lines.append(section("identity builder"))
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
    if len(countries) > 0:
        lines.append("  " + CD + "country/countries: " + CX + CY + ", ".join(countries) + CX)
    if len(ips) > 0:
        lines.append("  " + CD + "ip(s) seen: " + CX + CY + ", ".join(ips) + CX)
    if len(shapes) == 0:
        lines.append("  " + CD + "alias shapes: none" + CX)
    else:
        lines.append("  " + CD + "alias shapes: " + CX + CY + ", ".join(shapes) + CX)
    lines.append("  " + CD + "how much identity data:" + CX)
    lines.append("    " + CD + "names    " + CX + bar_num(len(names), 5, 12) + " " + CY + str(len(names)) + CX)
    lines.append("    " + CD + "shapes   " + CX + bar_num(len(shapes), 10, 12) + " " + CY + str(len(shapes)) + CX)
    lines.append("    " + CD + "emails   " + CX + bar_num(len(emails), 5, 12) + " " + CY + str(len(emails)) + CX)
    lines.append("    " + CD + "phones   " + CX + bar_num(len(phones), 5, 12) + " " + CY + str(len(phones)) + CX)
    lines.append("    " + CD + "ips      " + CX + bar_num(len(ips), 5, 12) + " " + CY + str(len(ips)) + CX)
    if len(burners) > 0:
        lines.append("  " + CRD + "careful: " + ", ".join(burners) + " look(s) like burner mail" + CX)
    lines.append("  " + CD + "built from " + str(nfiles) + " file(s)" + CX)
    findings = {"names": names, "users": users, "emails": emails, "phones": phones, "shapes": shapes, "ips": ips, "countries": countries, "burners": burners}
    return "identity builder", findings, lines


def alg_sites(files):
    sites = {}
    status = {}
    odd = 0
    for fname, d in all_data(files):
        if "items" in d and type(d["items"]) == dict:
            for p in d["items"].get("sweeps", []):
                for r in p.get("found", []):
                    if type(r) == list and len(r) > 0:
                        s = str(r[0])
                        sites[s] = sites.get(s, 0) + 1
                        if len(r) > 2:
                            if s not in status:
                                status[s] = []
                            status[s].append(str(r[2]))
                odd = odd + len(p.get("odd", []))
        for r in d.get("found", []):
            if type(r) == list and len(r) > 0:
                s = str(r[0])
                sites[s] = sites.get(s, 0) + 1
                if len(r) > 2:
                    if s not in status:
                        status[s] = []
                    status[s].append(str(r[2]))
        for r in d.get("site_hits", []):
            if type(r) == list and len(r) > 0:
                s = str(r[0])
                sites[s] = sites.get(s, 0) + 1
        if "odd" in d:
            odd = odd + len(d.get("odd", []))
    lines = []
    lines.append(section("site map"))
    if len(sites) == 0:
        lines.append("  " + CD + "no site hits in these files" + CX)
    else:
        biggest = 0
        for s in sites:
            if sites[s] > biggest:
                biggest = sites[s]
        for s in sites:
            mark = ""
            if s in status and "200" in status[s]:
                mark = " " + CG + "(confirmed, 200 ok)" + CX
            elif s in status:
                mark = " " + CYL + "(status " + status[s][0] + ")" + CX
            lines.append("  " + CY + s.ljust(14) + CX + bar_num(sites[s], biggest, 12) + " " + CD + str(sites[s]) + " hit(s)" + CX + mark)
        lines.append("  " + CD + str(len(sites)) + " site(s) total, " + CX + CYL + str(odd) + " odd thing(s) noticed" + CX)
    findings = {"sites": sites, "status": status, "odd": odd}
    return "site map", findings, lines


def collect_events(files):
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
            for p in piles.get("web", []):
                if type(p) == dict:
                    events.append([str(p.get("when") or "unknown time"), "web search for \"" + str(p.get("q", "?")) + "\""])
            for p in piles.get("archive", []):
                if type(p) == dict:
                    events.append([str(p.get("when") or "unknown time"), "archive look at " + str(p.get("url", p.get("q", "?")))])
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
    return events


def alg_timeline(files):
    events = collect_events(files)
    days = {}
    for e in events:
        day = e[0][:10]
        days[day] = days.get(day, 0) + 1
    lines = []
    lines.append(section("timeline"))
    if len(events) == 0:
        lines.append("  " + CD + "no events with times in these files" + CX)
    else:
        lines.append("  " + CD + "how busy each day was:" + CX)
        biggest = 0
        for day in days:
            if days[day] > biggest:
                biggest = days[day]
        for day in days:
            lines.append("    " + CYL + day + CX + " " + bar_num(days[day], biggest, 12) + " " + CD + str(days[day]) + " event(s)" + CX)
        lines.append("  " + CD + "every event, oldest first:" + CX)
    for e in events:
        lines.append("  " + CYL + e[0] + CX + " " + CD + "|" + CX + " " + CW + e[1] + CX)
    findings = {"events": events, "days": days}
    return "timeline", findings, lines


SOCIAL = ["github", "reddit", "twitter", "x.com", "instagram", "facebook", "linkedin", "tiktok", "youtube", "steam", "twitch", "t.me", "discord", "medium"]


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
            for p in piles.get("archive", []):
                if type(p) == dict and p.get("url"):
                    urls.append(str(p.get("url")))
                elif type(p) == list and len(p) > 1:
                    urls.append(str(p[1]))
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
    social = {}
    other = {}
    for dom in doms:
        low = dom.lower()
        is_social = False
        for s in SOCIAL:
            if s in low:
                is_social = True
        if is_social:
            social[dom] = doms[dom]
        else:
            other[dom] = doms[dom]
    lines = []
    lines.append(section("link digger"))
    if len(urls) == 0:
        lines.append("  " + CD + "no links saved in these files" + CX)
    else:
        biggest = 0
        for dom in doms:
            if doms[dom] > biggest:
                biggest = doms[dom]
        lines.append("  " + CD + "social domains:" + CX)
        if len(social) == 0:
            lines.append("    " + CD + "none found" + CX)
        for dom in social:
            lines.append("    " + CG + dom.ljust(20) + CX + bar_num(doms[dom], biggest, 12) + " " + CD + str(doms[dom]) + " link(s)" + CX)
        lines.append("  " + CD + "other domains:" + CX)
        if len(other) == 0:
            lines.append("    " + CD + "none found" + CX)
        for dom in other:
            lines.append("    " + CY + dom.ljust(20) + CX + bar_num(doms[dom], biggest, 12) + " " + CD + str(doms[dom]) + " link(s)" + CX)
        lines.append("  " + CD + str(len(urls)) + " link(s) over " + str(len(doms)) + " domain(s)" + CX)
    findings = {"urls": urls, "domains": doms, "social": social, "other": other}
    return "link digger", findings, lines


def collect_marks(files):
    marks = {}
    for fname, d in all_data(files):
        vals = []
        pb = payload_bits(d)
        for nm2 in pb["names"]:
            vals.append(("name", nm2))
        for u2 in pb["users"]:
            vals.append(("user", u2))
        for e2 in pb["emails"]:
            vals.append(("email", e2))
        for p2 in pb["phones"]:
            vals.append(("phone", p2))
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
        for s in all_texts(d):
            if "@" in s and "." in s and " " not in s and len(s) > 5:
                vals.append(("email", s))
        for kind, v in vals:
            key = kind + ":" + str(v).lower()
            if key not in marks:
                marks[key] = []
            if fname not in marks[key]:
                marks[key].append(fname)
    return marks


def alg_conn(files):
    marks = collect_marks(files)
    lines = []
    lines.append(section("connection map"))
    links = {}
    for key in marks:
        if len(marks[key]) > 1:
            links[key] = marks[key]
    nconn = 0
    if len(links) == 0:
        lines.append("  " + CD + "no identifier connects these files" + CX)
        lines.append("  " + CD + "verdict: " + CX + CYL + "they look like separate people or separate hunts" + CX)
    else:
        for key in links:
            bits = key.split(":", 1)
            nconn = nconn + len(links[key]) - 1
            lines.append("  " + CY + bits[1] + CX + CD + " (" + bits[0] + ") ties together:" + CX)
            lines.append("    " + CG + (" <-> ".join(links[key])) + CX)
        lines.append("  " + CD + "total: " + CX + CY + str(len(links)) + CX + CD + " shared identifier(s), " + CX + CG + str(nconn) + CX + CD + " connection(s) drawn" + CX)
    return "connection map", links, lines


def alg_match(files):
    marks = collect_marks(files)
    repeats = {}
    for key in marks:
        if len(marks[key]) > 1:
            repeats[key] = marks[key]
    lines = []
    lines.append(section("cross match"))
    if len(repeats) == 0:
        lines.append("  " + CD + "no identifier shows up in more than one file" + CX)
        lines.append("  " + CD + "verdict: " + CX + CYL + "too thin to confirm the same person" + CX)
    else:
        biggest = 0
        for key in repeats:
            if len(repeats[key]) > biggest:
                biggest = len(repeats[key])
        for key in repeats:
            bits = key.split(":", 1)
            lines.append("  " + CY + bits[1].ljust(20) + CX + CD + "(" + bits[0] + ") " + CX + bar_num(len(repeats[key]), biggest, 12) + " " + CG + str(len(repeats[key])) + " file(s)" + CX)
        lines.append("  " + CD + "verdict: " + CX + CG + "same person, the files overlap" + CX)
    return "cross match", repeats, lines


def all_texts(data):
    texts = []
    if type(data) == dict:
        for k in data:
            texts = texts + all_texts(data[k])
    elif type(data) == list:
        for v in data:
            texts = texts + all_texts(v)
    elif type(data) == str:
        texts.append(data)
    return texts


def alg_deep(files):
    emails = []
    phones = []
    urls = []
    dates = []
    nfiles = 0
    for fname, d in all_data(files):
        nfiles = nfiles + 1
        for s in all_texts(d):
            low = s.lower()
            if low.startswith("http") or low.startswith("www."):
                uniq_add(urls, s)
            elif "@" in s and "." in s and " " not in s and len(s) > 5:
                uniq_add(emails, s)
            elif len(s) >= 10 and s[4] == "-" and s[7] == "-" and s[:4].isdigit() and s[5:7].isdigit() and s[8:10].isdigit():
                uniq_add(dates, s[:10])
            else:
                digs = ""
                only_num = True
                for ch in s:
                    if ch.isdigit():
                        digs = digs + ch
                    elif ch not in "+()- .":
                        only_num = False
                if only_num and len(digs) >= 10 and len(digs) <= 15:
                    uniq_add(phones, s.strip())
    lines = []
    lines.append(section("deep scan"))
    lines.append("  " + CD + "walked every value in " + str(nfiles) + " file(s), even the nested spots:" + CX)
    lines.append("    " + CD + "emails " + CX + bar_num(len(emails), 10, 12) + " " + CY + str(len(emails)) + CX)
    lines.append("    " + CD + "phones " + CX + bar_num(len(phones), 10, 12) + " " + CY + str(len(phones)) + CX)
    lines.append("    " + CD + "urls   " + CX + bar_num(len(urls), 15, 12) + " " + CY + str(len(urls)) + CX)
    lines.append("    " + CD + "dates  " + CX + bar_num(len(dates), 10, 12) + " " + CY + str(len(dates)) + CX)
    if len(emails) > 0:
        lines.append("  " + CD + "emails found:" + CX)
        for e in emails[:8]:
            lines.append("    " + CG + e + CX)
    if len(phones) > 0:
        lines.append("  " + CD + "phones found:" + CX)
        for p in phones[:8]:
            lines.append("    " + CG + p + CX)
    if len(urls) > 0:
        lines.append("  " + CD + "urls found:" + CX)
        for u in urls[:8]:
            lines.append("    " + CY + u + CX)
    if len(dates) > 0:
        lines.append("  " + CD + "dates found:" + CX)
        for dt in dates[:8]:
            lines.append("    " + CYL + dt + CX)
    return "deep scan", {"emails": emails, "phones": phones, "urls": urls, "dates": dates}, lines


def name_shapes(name):
    n = name.strip().lower()
    bits = n.split()
    shapes = []
    if len(bits) >= 2:
        first = bits[0]
        last = bits[len(bits) - 1]
        f = first[:1]
        l = last[:1]
        cands = [first + last, first + "_" + last, first + "." + last, first + "-" + last,
                 last + first, last + "_" + first, last + "." + first, last + "-" + first,
                 f + last, f + "_" + last, f + "." + last, f + "-" + last,
                 first + l, first + "_" + l, first + "." + l, first + "-" + l,
                 last + f, last + "_" + f, last + "." + f, last + "-" + f]
        for c in cands:
            if c != n and len(c) >= 3:
                uniq_add(shapes, c)
    else:
        w = bits[0] if len(bits) > 0 else n
        cands = [w + "1", w + "12", w + "99", w + "_1", w + "-1", w + "x", w + "_x",
                 "the" + w, "the_" + w, w + "official", w + "_official", w + "real", w + "_real",
                 w + "hd", w + "_" + w, w + "." + w, w + "-" + w]
        for c in cands:
            if c != n and len(c) >= 3:
                uniq_add(shapes, c)
    return shapes


def alg_names(files):
    names = []
    texts_all = []
    for fname, d in all_data(files):
        for s in all_texts(d):
            texts_all.append(s.lower())
        uniq_add(names, d.get("name"))
        if "items" in d and type(d["items"]) == dict:
            for p in d["items"].get("plans", []):
                uniq_add(names, p.get("name"))
    lines = []
    lines.append(section("shape forge"))
    if len(names) == 0:
        lines.append("  " + CD + "no real name found to forge shapes from" + CX)
        return "shape forge", {"shapes": {}}, lines
    total_known = 0
    total_fresh = 0
    shapes_all = {}
    for name in names:
        cands = name_shapes(name)
        known = []
        fresh = []
        for c in cands:
            hit = False
            for t in texts_all:
                if c in t:
                    hit = True
                    break
            if hit:
                known.append(c)
            else:
                fresh.append(c)
        shapes_all[name] = {"known": known, "fresh": fresh}
        total_known = total_known + len(known)
        total_fresh = total_fresh + len(fresh)
        lines.append("  " + CW + name + CX + CD + " forges " + CX + CY + str(len(cands)) + CX + CD + " shape(s), " + CX + CG + str(len(known)) + CX + CD + " already in the files:" + CX)
        for k in known:
            lines.append("    " + CG + k + CX + CD + " (confirmed in the data)" + CX)
        if len(known) == 0:
            lines.append("    " + CD + "none confirmed yet" + CX)
        fresh_txt = ", ".join(fresh)
        if len(fresh) > 12:
            fresh_txt = ", ".join(fresh[:12]) + " ..."
        if len(fresh) > 0:
            lines.append("    " + CD + "fresh to hunt: " + CX + CY + fresh_txt + CX)
    lines.append("  " + CD + "total: " + CX + CG + str(total_known) + CX + CD + " confirmed, " + CX + CY + str(total_fresh) + CX + CD + " fresh shapes to try on other sites" + CX)
    return "shape forge", {"shapes": shapes_all}, lines


ALGS = [
    ("identity builder", alg_identity),
    ("site map", alg_sites),
    ("timeline", alg_timeline),
    ("link digger", alg_links),
    ("cross match", alg_match),
    ("connection map", alg_conn),
    ("deep scan", alg_deep),
    ("shape forge", alg_names),
]


def safe_name(name):
    return name.strip().lower().replace(" ", "_")


def tagged_text(d):
    try:
        txt = json.dumps(d, indent=2, ensure_ascii=False, default=str)
    except Exception:
        txt = json.dumps(d, indent=2, default=str)
    lines = txt.split("\n")
    if len(lines) > 1 and '"target"' in lines[1]:
        lines[0] = "{" + lines[1].strip()
        lines.pop(1)
    return "\n".join(lines)


def save_research(name, payload):
    safe = safe_name(name)
    fname = "research_" + safe + ".json"
    if safe != "" and os.path.isdir(safe):
        fname = os.path.join(safe, fname)
    tgt = str(payload.get("target", "") or name or "target")
    out = {"target": tgt}
    for k, v in payload.items():
        if k != "target":
            out[k] = v
    try:
        f = open(fname, "w", encoding="utf-8")
        f.write(tagged_text(out))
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


def pick_facts(finds):
    names = []
    users = []
    emails = []
    phones = []
    burners = []
    sites_list = []
    odd = 0
    events = []
    links_list = []
    nrep = 0
    conns = 0
    deep_emails = 0
    deep_phones = 0
    deep_urls = 0
    deep_dates = 0
    shapes_known = 0
    shapes_fresh = 0
    fresh = []
    if "identity builder" in finds:
        ib = finds["identity builder"]
        names = ib.get("names", [])
        users = ib.get("users", [])
        emails = ib.get("emails", [])
        phones = ib.get("phones", [])
        burners = ib.get("burners", [])
    if "site map" in finds:
        sm = finds["site map"]
        sites_list = list(sm.get("sites", {}).keys())
        odd = sm.get("odd", 0)
    if "timeline" in finds:
        events = finds["timeline"].get("events", [])
    if "link digger" in finds:
        links_list = finds["link digger"].get("urls", [])
    if "cross match" in finds:
        nrep = len(finds["cross match"])
    if "connection map" in finds:
        conns = len(finds["connection map"])
    if "deep scan" in finds:
        ds = finds["deep scan"]
        deep_emails = len(ds.get("emails", []))
        deep_phones = len(ds.get("phones", []))
        deep_urls = len(ds.get("urls", []))
        deep_dates = len(ds.get("dates", []))
    if "shape forge" in finds:
        shp = finds["shape forge"].get("shapes", {})
        for nm in shp:
            shapes_known = shapes_known + len(shp[nm].get("known", []))
            shapes_fresh = shapes_fresh + len(shp[nm].get("fresh", []))
            fresh = fresh + shp[nm].get("fresh", [])
    facts = {"names": names, "users": users, "emails": emails, "phones": phones, "burners": burners, "sites_list": sites_list, "odd": odd, "events": events, "links_list": links_list, "nrep": nrep, "conns": conns, "deep_emails": deep_emails, "deep_phones": deep_phones, "deep_urls": deep_urls, "deep_dates": deep_dates, "shapes_known": shapes_known, "shapes_fresh": shapes_fresh, "fresh": fresh, "nfiles": 0}
    return facts


def brain_options(facts):
    rows = [
        ["who is this, really", "the full picture of the person, in plain words"],
        ["where are they most exposed", "the leak map, worst doors first, with fixes"],
        ["what should i check next", "my concrete hunting plan built from the findings"],
        ["how do they fade out", "the privacy side, what would make them vanish"],
        ["tell me the story", "what happened and when, told in order"],
        ["what looks suspicious", "the weird bits, the burners and the gaps"],
        ["write me the report", "every detail written down, explained and saved"],
    ]
    return rows


def brain_intro(facts, name):
    who = name if name != "" else "this person"
    lines = []
    lines.append(hr())
    lines.append("  " + CY + CB + "THE BRAIN" + CX + CD + " — i read every finding about " + CX + CY + who + CX + CD + ", ask me what to do with it" + CX)
    lines.append(hr())
    opts = brain_options(facts)
    i = 1
    for r in opts:
        lines.append("  " + CY + str(i) + "." + CX + " " + CW + r[0] + CX + CD + " — " + r[1] + CX)
        i = i + 1
    lines.append("  " + CD + "pick a number 1-7 (like 3), or " + CX + CY + "q" + CX + CD + " to leave the brain" + CX)
    lines.append("  " + CD + "outside the brain you can also just ask me things: " + CX + CY + "ask <question>" + CX)
    return lines


def brain_answer(pick, facts, name, files):
    who = name if name != "" else "this person"
    lines = []
    if pick == 1:
        lines.append(section("1. who is this, really"))
        if len(facts["names"]) > 0:
            lines.append("  " + CW + who + CX + CD + " carries the name " + CX + CG + ", ".join(facts["names"]) + CX + CD + " in the files" + CX)
        else:
            lines.append("  " + CD + "no real name on record yet, only handles so far" + CX)
        if len(facts["users"]) > 0:
            lines.append("  " + CD + "online they go by " + CX + CG + ", ".join(facts["users"]) + CX + CD + " as username(s)" + CX)
        lines.append("  " + CD + "the site hunts found " + CX + CY + str(len(facts["sites_list"])) + CX + CD + " platform(s) where that name answered" + CX)
        if len(facts["sites_list"]) > 0:
            shown = facts["sites_list"][:6]
            lines.append("  " + CD + "the loudest ones: " + CX + CY + ", ".join(shown) + CX)
        if len(facts["emails"]) > 0:
            lines.append("  " + CD + "on the mail side there is " + CX + CY + ", ".join(facts["emails"][:4]) + CX)
        else:
            lines.append("  " + CD + "no email caught yet, so half the picture is still missing" + CX)
        if len(facts["phones"]) > 0:
            lines.append("  " + CD + "phone(s) on record: " + CX + CY + ", ".join(facts["phones"][:3]) + CX)
        else:
            lines.append("  " + CD + "no phone on record either" + CX)
        if facts["conns"] > 0:
            lines.append("  " + CD + "and the files are not strangers: " + CX + CG + str(facts["conns"]) + CX + CD + " connection(s) tie them together, so this is one person seen from " + CX + CW + str(facts["nfiles"]) + CX + CD + " angle(s)" + CX)
        else:
            lines.append("  " + CD + "careful though: the files don't overlap, some of them may be different people" + CX)
        if facts["shapes_known"] > 0:
            lines.append("  " + CD + "on top of that " + CX + CG + str(facts["shapes_known"]) + CX + CD + " guessed username shape(s) are already confirmed in the data, so the naming pattern is real and predictable" + CX)
        if len(facts["sites_list"]) >= 3 and len(facts["emails"]) > 0:
            lines.append("  " + CD + "in short: " + CX + CW + who + CX + CD + " leaves a wide, findable trail — sites, mail and a repeating handle pattern" + CX)
        else:
            lines.append("  " + CD + "in short: " + CX + CW + who + CX + CD + " leaves a thin trail, more digging is needed before the picture is solid" + CX)
    if pick == 2:
        rows, total = risk_rows(files)
        lines.append(section("2. where are they most exposed"))
        if total == 0:
            lines.append("  " + CYL + "nothing to score yet, feed me more files first" + CX)
            return lines
        ranked = sorted(rows, key=lambda r: -r[1])
        advice = {}
        advice["site footprint"] = "every hit is a profile anyone can open, locking those down drops the score the fastest"
        advice["email exposure"] = "anyone can paste that mail into breach checks, an alias for signups stops new leaks"
        advice["phone exposure"] = "a number alone can unmask a name on lookup sites, keep it off public profiles"
        advice["web chatter"] = "links keep pointing back even after a profile dies, takedowns have to happen at the source"
        advice["dork surface"] = "those saved dork hits are ready-made searches about them, one paste away for anybody"
        advice["identity spread"] = "the same handle pattern everywhere makes cross-site linking trivial, breaking the pattern helps"
        for r in ranked:
            lines.append("  " + CW + r[0].ljust(16) + CX + CD + str(r[1]) + "/" + str(r[2]) + " — " + r[3] + CX)
            lines.append("      " + CD + "what it means: " + CX + CY + advice.get(r[0], "keep an eye on it") + CX)
        lines.append("  " + CD + "all together that is " + CX + CB + str(total) + "/100" + CX)
        if total >= 50:
            lines.append("  " + CD + "reading: " + CX + CRD + "this person is easy to find, the doors above are wide open" + CX)
        elif total >= 20:
            lines.append("  " + CD + "reading: " + CX + CYL + "half guarded, half open, the top row is the one to fix first" + CX)
        else:
            lines.append("  " + CD + "reading: " + CX + CG + "mostly closed off, only small bits stick out" + CX)
        lines.append("  " + CD + "fixing the top row alone would move the score the most, that is the door worth closing" + CX)
    if pick == 3:
        lines.append(section("3. what to check next"))
        step = 1
        did = False
        if facts["shapes_fresh"] > 0 and len(facts["sites_list"]) > 0:
            lines.append("  " + CG + str(step) + "." + CX + " " + CD + "take the " + CX + CY + str(facts["shapes_fresh"]) + CX + CD + " fresh shape(s) to the sites that already answered: " + CX + CY + ", ".join(facts["sites_list"][:4]) + CX)
            lines.append("      " + CD + "start with: " + CX + CY + ", ".join(facts["fresh"][:5]) + CX)
            step = step + 1
            did = True
        if len(facts["emails"]) > 0:
            lines.append("  " + CG + str(step) + "." + CX + " " + CD + "hunt the mail: breach checks and dorks like " + CX + CY + "\"<email>\" OR site:pastebin.com" + CX + CD + " show where it leaked" + CX)
            step = step + 1
            did = True
        if len(facts["phones"]) == 0 and len(facts["sites_list"]) > 0:
            lines.append("  " + CG + str(step) + "." + CX + " " + CD + "no phone on record — profile pages on " + CX + CY + facts["sites_list"][0] + CX + CD + " often hold one, read them closely" + CX)
            step = step + 1
            did = True
        if len(facts["links_list"]) == 0:
            lines.append("  " + CG + str(step) + "." + CX + " " + CD + "no links saved yet, a plain web search for the name would feed the link digger" + CX)
            step = step + 1
            did = True
        if len(facts["events"]) > 0:
            lines.append("  " + CG + str(step) + "." + CX + " " + CD + "the timeline is thin — archive.org snapshots of the found profiles can add older history" + CX)
            step = step + 1
            did = True
        lines.append("  " + CG + str(step) + "." + CX + " " + CD + "rerun " + CX + CY + "risk" + CX + CD + " after each new find and watch the score move, that tells you if the find was real" + CX)
        if not did:
            lines.append("  " + CD + "that plan is short because the data is thin, more files would give me more moves" + CX)
    if pick == 4:
        lines.append(section("4. how do they fade out"))
        lines.append("  " + CD + "flip every finding around and it becomes the privacy advice:" + CX)
        if len(facts["emails"]) > 0:
            lines.append("  " + CD + "- the mail(s) on record can be sent removal/deindex requests, and new signups should use an alias nobody can tie back" + CX)
        if len(facts["burners"]) > 0:
            lines.append("  " + CRD + "- " + ", ".join(facts["burners"]) + " is burner mail, good instinct — keep signup mail separate from real mail" + CX)
        if len(facts["sites_list"]) > 0:
            lines.append("  " + CD + "- each of the " + str(len(facts["sites_list"])) + " site(s) is a profile that can go private, strip personal fields and drop the dead ones" + CX)
        if len(facts["phones"]) > 0:
            lines.append("  " + CD + "- the phone(s) can be pulled off profiles, a number alone unmasks a person on lookup sites" + CX)
        if facts["shapes_known"] > 0:
            lines.append("  " + CD + "- the username pattern is confirmed in " + str(facts["shapes_known"]) + " spot(s), so new accounts should break the pattern completely" + CX)
        if len(facts["events"]) > 3:
            lines.append("  " + CD + "- the record shows steady activity, spacing it out and mixing devices blurs the trail" + CX)
        lines.append("  " + CD + "- and in your own folder: " + CX + CY + "dups" + CX + CD + " finds double files, keeping one copy is less to leak" + CX)
        lines.append("  " + CD + "note: that is the defensive read — the same map works for protecting yourself" + CX)
    if pick == 5:
        events = facts["events"]
        lines.append(section("5. the story so far"))
        if len(events) == 0:
            lines.append("  " + CD + "no timed events saved, nothing to tell yet" + CX)
            return lines
        first = events[0]
        last = events[len(events) - 1]
        lines.append("  " + CD + "it opens on " + CX + CYL + first[0] + CX + CD + " with " + CX + CW + first[1] + CX)
        lines.append("  " + CD + "it closes on " + CX + CYL + last[0] + CX + CD + " with " + CX + CW + last[1] + CX)
        days = {}
        for e in events:
            day = e[0][:10]
            days[day] = days.get(day, 0) + 1
        busiest = ""
        bignum = 0
        for day in days:
            if days[day] > bignum:
                bignum = days[day]
                busiest = day
        if busiest != "":
            lines.append("  " + CD + "the busiest day was " + CX + CY + busiest + CX + CD + " with " + CX + CY + str(bignum) + CX + CD + " event(s), that is when the real push happened" + CX)
        kinds = {}
        for e in events:
            kind = "other moves"
            t1 = e[1]
            if "sweep" in t1:
                kind = "site sweeps"
            elif "phone check" in t1:
                kind = "phone checks"
            elif "email check" in t1:
                kind = "email checks"
            elif "deep plan" in t1:
                kind = "deep plans"
            elif "web search" in t1:
                kind = "web searches"
            elif "archive" in t1:
                kind = "archive looks"
            kinds[kind] = kinds.get(kind, 0) + 1
        lines.append("  " + CD + "how the " + str(len(events)) + " event(s) split up:" + CX)
        for k in kinds:
            lines.append("    " + CD + "- " + CX + CY + str(kinds[k]) + " " + k + CX)
        if bignum >= len(events) // 2 and len(events) > 2:
            lines.append("  " + CD + "reading: most of the work was done in one burst, the rest was follow-up" + CX)
        else:
            lines.append("  " + CD + "reading: the work was spread out, steady hunting over time" + CX)
    if pick == 6:
        lines.append(section("6. what looks suspicious"))
        flags = 0
        if len(facts["burners"]) > 0:
            lines.append("  " + CRD + "- " + ", ".join(facts["burners"]) + " is burner mail — throwaway identity on purpose, worth a closer look" + CX)
            flags = flags + 1
        if facts["odd"] > 0:
            lines.append("  " + CYL + "- " + str(facts["odd"]) + " odd thing(s) were noted during the sweeps, odd usually means resurfaced or ghost content" + CX)
            flags = flags + 1
        if len(facts["sites_list"]) > 0 and len(facts["emails"]) == 0:
            lines.append("  " + CYL + "- sites answered but no email anywhere: either very careful, or the mail is buried in one of the profiles" + CX)
            flags = flags + 1
        if facts["nfiles"] > 1 and facts["conns"] == 0:
            lines.append("  " + CYL + "- " + str(facts["nfiles"]) + " files and zero connections: check you are not mixing two different people" + CX)
            flags = flags + 1
        if facts["shapes_fresh"] > 10:
            lines.append("  " + CYL + "- " + str(facts["shapes_fresh"]) + " fresh shapes is a lot — if some already exist on sites, someone may be copying the identity" + CX)
            flags = flags + 1
        if facts["deep_dates"] > 0 and len(facts["events"]) == 0:
            lines.append("  " + CYL + "- dates hide in the values but no timed events exist, the history is there, just unlabeled" + CX)
            flags = flags + 1
        if flags == 0:
            lines.append("  " + CG + "nothing jumps out, the picture is clean — no burners, no gaps, no ghosts" + CX)
        else:
            lines.append("  " + CD + str(flags) + " thing(s) worth a second look, listed above" + CX)
    if pick == 7:
        rep = report_lines(facts, name, files)
        lines.append(section("7. the full report"))
        where = save_report(name, rep)
        if where != "":
            lines.append("  " + CG + "written to " + CX + CY + where + CX + CD + " (plain text, safe to keep)" + CX)
        else:
            lines.append("  " + CYL + "couldn't write the report file, here it is anyway:" + CX)
        for ln in rep:
            lines.append("    " + CD + "| " + CX + CW + ln + CX)
    return lines


def report_lines(facts, name, files):
    who = name if name != "" else "unknown"
    rep = []
    rep.append("FULL RESEARCH REPORT — " + who)
    rep.append("written by the brain on " + time.strftime("%Y-%m-%d %H:%M:%S"))
    rep.append("")
    rep.append("[profile]")
    if len(facts["names"]) > 0:
        rep.append("names: " + ", ".join(facts["names"]))
    else:
        rep.append("names: none on record")
    if len(facts["users"]) > 0:
        rep.append("usernames: " + ", ".join(facts["users"]))
    else:
        rep.append("usernames: none on record")
    if len(facts["emails"]) > 0:
        rep.append("emails: " + ", ".join(facts["emails"]))
    else:
        rep.append("emails: none on record")
    if len(facts["phones"]) > 0:
        rep.append("phones: " + ", ".join(facts["phones"]))
    else:
        rep.append("phones: none on record")
    rep.append("")
    rep.append("[sites] (" + str(len(facts["sites_list"])) + " found)")
    for s in facts["sites_list"][:15]:
        rep.append("  - " + s)
    if len(facts["sites_list"]) > 15:
        rep.append("  ... and " + str(len(facts["sites_list"]) - 15) + " more")
    rep.append("")
    rep.append("[timeline] (" + str(len(facts["events"])) + " events)")
    for e in facts["events"][:15]:
        rep.append("  " + e[0] + " | " + e[1])
    if len(facts["events"]) > 15:
        rep.append("  ... and " + str(len(facts["events"]) - 15) + " more")
    rep.append("")
    rep.append("[links] (" + str(len(facts["links_list"])) + " saved)")
    for u in facts["links_list"][:10]:
        rep.append("  - " + u)
    rep.append("")
    rep.append("[shapes] " + str(facts["shapes_known"]) + " confirmed, " + str(facts["shapes_fresh"]) + " fresh to hunt")
    if len(facts["fresh"]) > 0:
        rep.append("  fresh ones to try: " + ", ".join(facts["fresh"][:8]))
    rep.append("")
    rep.append("[connections] " + str(facts["conns"]) + " shared identifier(s) tie the files together")
    rep.append("")
    rep.append("[deep scan] " + str(facts["deep_emails"]) + " email(s), " + str(facts["deep_phones"]) + " phone(s), " + str(facts["deep_urls"]) + " url(s), " + str(facts["deep_dates"]) + " date(s) pulled from nested values")
    rep.append("")
    rows, total = risk_rows(files)
    rep.append("[risk] " + str(total) + "/100")
    for r in rows:
        rep.append("  " + r[0].ljust(16) + " " + str(r[1]) + "/" + str(r[2]) + "  " + r[3])
    rep.append("")
    rep.append("[next steps]")
    if facts["shapes_fresh"] > 0:
        rep.append("  1. try the fresh shapes on the sites that answered")
    if len(facts["emails"]) > 0:
        rep.append("  2. run breach checks and dorks on the email(s)")
    rep.append("  3. rerun risk after each find to watch the score move")
    return rep


def save_report(name, rep):
    safe = safe_name(name)
    tag = safe
    if tag == "":
        tag = "unknown"
    fname = "report_" + tag + ".txt"
    if safe != "" and os.path.isdir(safe):
        fname = os.path.join(safe, fname)
    try:
        f = open(fname, "w", encoding="utf-8")
        for ln in rep:
            f.write(ln + "\n")
        f.close()
        return fname
    except Exception:
        return ""


def run_brain(name, finds, files):
    facts = pick_facts(finds)
    for f in files:
        if f["ok"] and type(f["data"]) == dict:
            facts["nfiles"] = facts["nfiles"] + 1
    for ln in brain_intro(facts, name):
        print(" " + ln)
    print()
    while True:
        try:
            a = input(" " + CY + CB + "brain" + CX + CD + " pick 1-7 > " + CX).strip()
        except EOFError:
            print()
            break
        except KeyboardInterrupt:
            print()
            break
        if a.lower() in ("q", "quit", "exit", "back", "leave"):
            print(" " + CD + "brain closed, back to the ai prompt" + CX)
            print()
            break
        if a == "":
            continue
        digits = ""
        for ch in a:
            if ch.isdigit():
                digits = digits + ch
        if digits == "" or int(digits) < 1 or int(digits) > 7:
            print(" " + CD + "pick a number from 1 to 7, or q to leave" + CX)
            continue
        pick = int(digits)
        print()
        for ln in brain_answer(pick, facts, name, files):
            print(" " + ln)
        print()
        print(" " + CD + "pick another 1-7, or q to leave" + CX)
        print()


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
        if d.get("user") or d.get("name"):
            if "shape forge" not in plan:
                plan.append("shape forge")
        if "items" in d:
            if "cross match" not in plan:
                plan.append("cross match")
    if len(files) > 1 and "cross match" not in plan:
        plan.append("cross match")
    if len(files) > 1 and "connection map" not in plan:
        plan.append("connection map")
    if "deep scan" not in plan:
        plan.append("deep scan")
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
    nsites = 0
    if "site map" in findings_all:
        nsites = len(findings_all["site map"])
    nevents = 0
    if "timeline" in findings_all:
        nevents = len(findings_all["timeline"].get("events", []))
    nlinks = 0
    if "link digger" in findings_all:
        nlinks = len(findings_all["link digger"].get("urls", []))
    nident = 0
    if "identity builder" in findings_all:
        ib = findings_all["identity builder"]
        nident = len(ib.get("users", [])) + len(ib.get("names", [])) + len(ib.get("emails", [])) + len(ib.get("phones", [])) + len(ib.get("shapes", []))
    nrep = 0
    if "cross match" in findings_all:
        nrep = len(findings_all["cross match"])
    lines.append(section("research summary"))
    lines.append("  " + CD + "files held    " + CX + bar_num(len(held), 20, 12) + " " + CY + str(len(held)) + CX)
    lines.append("  " + CD + "sites found   " + CX + bar_num(nsites, 20, 12) + " " + CY + str(nsites) + CX)
    lines.append("  " + CD + "events timed  " + CX + bar_num(nevents, 20, 12) + " " + CY + str(nevents) + CX)
    lines.append("  " + CD + "links dug     " + CX + bar_num(nlinks, 20, 12) + " " + CY + str(nlinks) + CX)
    lines.append("  " + CD + "identity bits " + CX + bar_num(nident, 15, 12) + " " + CY + str(nident) + CX)
    lines.append("  " + CD + "cross matches " + CX + bar_num(nrep, 10, 12) + " " + CY + str(nrep) + CX)
    nconn = 0
    if "connection map" in findings_all:
        nconn = len(findings_all["connection map"])
    lines.append("  " + CD + "connections   " + CX + bar_num(nconn, 10, 12) + " " + CY + str(nconn) + CX)
    ndeep = 0
    if "deep scan" in findings_all:
        ds = findings_all["deep scan"]
        ndeep = len(ds.get("emails", [])) + len(ds.get("phones", [])) + len(ds.get("urls", [])) + len(ds.get("dates", []))
    lines.append("  " + CD + "deep finds    " + CX + bar_num(ndeep, 30, 12) + " " + CY + str(ndeep) + CX)
    if "identity builder" in findings_all and len(findings_all["identity builder"].get("burners", [])) > 0:
        lines.append("  " + CRD + "watch out: burner mail in the mix (" + ", ".join(findings_all["identity builder"]["burners"]) + ")" + CX)
    payload = {"target": name, "saved": time.strftime("%Y-%m-%d %H:%M:%S"), "plan": plan, "folder": folder, "moved": moved, "findings": findings_all}
    where = save_research(name, payload)
    if where != "":
        lines.append(CD + "[saved]" + CX + " " + CG + "full research written to " + CX + CY + where + CX)
    else:
        lines.append(CD + "[saved]" + CX + " " + CYL + "couldn't write the research file" + CX)
    lines.append(CD + "[auto]" + CX + " " + CG + "research done, " + CX + CW + str(len(plan)) + CX + CG + " algorithm(s) ran, summary is above" + CX)
    lines.append(CD + "[auto]" + CX + " " + CW + "brain opens below, it knows what to do with all this info" + CX)
    global BRAIN_LAST
    BRAIN_LAST = (name, findings_all, held)
    return lines, held, findings_all


def run_research(pick, name, files):
    who = name if name != "" else "unknown"
    if pick < 1 or pick > 9:
        return ([CD + "[research]" + CX + " " + CYL + "no algorithm number " + str(pick) + CX], None, None)
    if pick == 9:
        out, held, finds = auto_research(who, files)
        return out, held, finds
    title, fn = ALGS[pick - 1]
    t, findings, lines = fn(files)
    payload = {"target": who, "saved": time.strftime("%Y-%m-%d %H:%M:%S"), "algorithm": title, "findings": findings}
    where = save_research(who, payload)
    if where != "":
        lines.append(CD + "[saved]" + CX + " " + CG + "research written to " + CX + CY + where + CX)
    else:
        lines.append(CD + "[saved]" + CX + " " + CYL + "couldn't write the research file" + CX)
    return lines, None, None


PILOT_MISSIONS = [
    ["the whole workup", "lock on, auto research everything, risk score, brain takes questions"],
    ["quick pulse", "fast facts, risk graph and stats, light and quick"],
    ["the mail hunt", "deep scan digs out hidden mail, then i hunt every @ in the files"],
    ["fresh name hunt", "shape forge forges new usernames, site map sweeps the platforms"],
    ["the web trail", "link digger pulls every url, then i hunt http in every value"],
    ["clean the folder", "find duplicate files, then arrange everything into the target folder"],
    ["tell it yourself", "one line in your own words, i map it to steps myself"],
]

PILOT_RESEARCH_SAY = {
    1: ["running the identity builder", "many files, one profile"],
    2: ["sweeping the sites for the name", "sites are where names become profiles"],
    3: ["sorting every saved event by time", "order makes the story readable"],
    4: ["digging out every link and its domains", "the web trail is where people slip"],
    5: ["cross matching the files", "same person, different files, worth checking"],
    6: ["drawing the connection map", "shows if the files are even the same person"],
    7: ["deep scan, walking every nested value", "it sees mail, phones, urls and dates flat reads miss"],
    8: ["forging username shapes from the names", "one real name gives a dozen fresh handles"],
    9: ["auto research, nine algorithms back to back", "this is where every finding comes from"],
}

PILOT_FIND_SAY = {
    "@": ["hunting every @ through all the files", "mail hides in plain text"],
    "+": ["hunting + numbers through all the files", "phones hide in notes"],
    "http": ["hunting http through every value", "urls hide in nested junk"],
}

PILOT_TAIL_SAY = {
    "risk": ["scoring the exposure at the end", "a number beats a feeling"],
    "stats": ["counting everything i hold, in bars", "you see the size of the picture"],
}

PILOT_DONE = [
    "done, that bit's in the bank.",
    "clean, noting it and moving on.",
    "got it. that adds to the picture.",
    "nice, that's the kind of thing i wanted.",
    "logged it. next move coming up.",
]


def pilot_steps_for(mission):
    steps = []
    if mission == 1:
        steps.append({"say": "pulling the fast facts first, a base line before anything deep", "why": "i need to know who we even have", "kind": "who", "arg": ""})
        steps.append({"say": "now the big one: auto research, nine algorithms back to back", "why": PILOT_RESEARCH_SAY[9][1], "kind": "research", "arg": 9})
        steps.append({"say": "scoring how exposed all of that leaves you", "why": PILOT_TAIL_SAY["risk"][1], "kind": "risk", "arg": ""})
    if mission == 2:
        steps.append({"say": "reading the fast facts on the lock", "why": "always start with what you hold", "kind": "who", "arg": ""})
        steps.append({"say": "drawing the risk graph", "why": "the fastest honest answer", "kind": "risk", "arg": ""})
        steps.append({"say": "counting everything i hold, in bars", "why": PILOT_TAIL_SAY["stats"][1], "kind": "stats", "arg": ""})
    if mission == 3:
        steps.append({"say": PILOT_RESEARCH_SAY[7][0], "why": PILOT_RESEARCH_SAY[7][1], "kind": "research", "arg": 7})
        steps.append({"say": PILOT_FIND_SAY["@"][0], "why": PILOT_FIND_SAY["@"][1], "kind": "find", "arg": "@"})
    if mission == 4:
        steps.append({"say": PILOT_RESEARCH_SAY[8][0], "why": PILOT_RESEARCH_SAY[8][1], "kind": "research", "arg": 8})
        steps.append({"say": PILOT_RESEARCH_SAY[2][0], "why": PILOT_RESEARCH_SAY[2][1], "kind": "research", "arg": 2})
    if mission == 5:
        steps.append({"say": PILOT_RESEARCH_SAY[4][0], "why": PILOT_RESEARCH_SAY[4][1], "kind": "research", "arg": 4})
        steps.append({"say": PILOT_FIND_SAY["http"][0], "why": PILOT_FIND_SAY["http"][1], "kind": "find", "arg": "http"})
    if mission == 6:
        steps.append({"say": "looking for files holding the exact same data", "why": "duplicates are dead weight and risk", "kind": "dups", "arg": ""})
        steps.append({"say": "arranging everything into the target's folder", "why": "one person, one folder, easy life", "kind": "arrange", "arg": ""})
    return steps


def pilot_parse(text, name, files):
    words = []
    for w in text.lower().split():
        w2 = w.strip(",.!?;:")
        if w2 != "":
            words.append(w2)
    steps = []
    tgt = ""
    for w in words:
        for kn in known_names(files):
            if w == kn.lower() and tgt == "":
                tgt = kn
    if tgt != "" and tgt != name:
        steps.append({"say": "locking onto " + tgt + " first", "why": "you named it, i focus there", "kind": "target", "arg": tgt})
    hits = []
    for w in words:
        if w in ("workup", "everything", "full", "auto", "research", "all"):
            hits.append("workup")
        if w in ("risk", "exposed", "exposure", "score", "leak"):
            hits.append("risk")
        if w in ("mail", "emails", "email"):
            hits.append("mail")
        if w in ("phone", "phones", "number", "numbers"):
            hits.append("phone")
        if w in ("name", "names", "username", "usernames", "handle", "handles", "shape", "shapes", "imperson", "impersonator"):
            hits.append("names")
        if w in ("web", "link", "links", "url", "urls", "online", "search"):
            hits.append("web")
        if w in ("clean", "dup", "dups", "double", "doubles", "tidy", "arrange", "sort", "folder"):
            hits.append("clean")
        if w in ("recent", "when", "timeline", "history", "story"):
            hits.append("story")
        if w in ("stats", "stat", "size", "count", "counts"):
            hits.append("stats")
    picks = []
    finds = []
    tails = []
    fresh_hits = []
    for h in hits:
        if h not in fresh_hits:
            fresh_hits.append(h)
    for h in fresh_hits:
        if h == "workup":
            picks.append(9)
            tails.append("risk")
        if h == "risk":
            steps.append({"say": "reading the fast facts first", "why": "context before the score", "kind": "who", "arg": ""})
            tails.append("risk")
        if h == "mail":
            picks.append(7)
            finds.append("@")
        if h == "phone":
            picks.append(7)
            finds.append("+")
        if h == "names":
            picks.append(8)
            picks.append(2)
        if h == "web":
            picks.append(4)
            finds.append("http")
        if h == "clean":
            steps.append({"say": "looking for files holding the exact same data", "why": "duplicates are dead weight", "kind": "dups", "arg": ""})
            steps.append({"say": "arranging everything into the target's folder", "why": "one person, one folder", "kind": "arrange", "arg": ""})
        if h == "story":
            steps.append({"say": "reading the newest saved events", "why": "the quick story before the full one", "kind": "recent", "arg": ""})
            picks.append(3)
        if h == "stats":
            tails.append("stats")
    fresh = []
    for p in picks:
        if p not in fresh:
            fresh.append(p)
    for p in fresh:
        steps.append({"say": PILOT_RESEARCH_SAY[p][0], "why": PILOT_RESEARCH_SAY[p][1], "kind": "research", "arg": p})
    for w in ("@", "+", "http"):
        if w in finds:
            steps.append({"say": PILOT_FIND_SAY[w][0], "why": PILOT_FIND_SAY[w][1], "kind": "find", "arg": w})
    fresh_tails = []
    for tl in tails:
        if tl not in fresh_tails:
            fresh_tails.append(tl)
    for tl in fresh_tails:
        steps.append({"say": PILOT_TAIL_SAY[tl][0], "why": PILOT_TAIL_SAY[tl][1], "kind": tl, "arg": ""})
    if len(steps) == 1 and steps[0]["kind"] == "target":
        steps.append({"say": "reading the fast facts on " + tgt, "why": "always start with what you hold", "kind": "who", "arg": ""})
    if len(steps) == 0:
        return None
    return steps


def pilot_do_step(step, name, files):
    kind = step["kind"]
    arg = step["arg"]
    out = {"lines": [], "files": None, "name": None, "finds": None}
    if kind == "who":
        out["lines"] = who_lines(name, files)
    if kind == "risk":
        out["lines"] = risk_lines(files)
    if kind == "stats":
        out["lines"] = stats_lines(files)
    if kind == "recent":
        out["lines"] = recent_lines(files)
    if kind == "dups":
        out["lines"] = dups_lines(files)
    if kind == "find":
        out["lines"] = find_lines(arg, files)
    if kind == "target":
        found = find_name_files(arg)
        if len(found) > 0:
            out["lines"] = target_lines(arg, files)
            out["name"] = arg
            out["files"] = found
        else:
            out["lines"] = [CYL + "no files for " + arg + ", keeping the target as is" + CX]
    if kind == "arrange":
        safe, moved = arrange_folder(name)
        if safe == "":
            out["lines"] = [CYL + "nothing to arrange, no target folder yet" + CX]
        else:
            out["lines"] = [CG + "tucked " + str(len(moved)) + " file(s) into " + CX + CY + safe + "/" + CX]
            for m in moved:
                out["lines"].append("  " + CD + "- " + CX + CW + m + CX)
    if kind == "research":
        lines, newfiles, finds = run_research(arg, name, files)
        out["lines"] = lines
        out["files"] = newfiles
        out["finds"] = finds
    return out


def run_pilot(name, files):
    print()
    print(" " + CD + "────────" + CX + " " + CY + CB + "THE PILOT" + CX + " " + CD + "────────" + CX)
    print(" " + CD + "you talk, i work. pick a mission, or say it in your own" + CX)
    print(" " + CD + "words. i build a plan, show it to you, and only run it" + CX)
    print(" " + CD + "when you say go. every step shows up right here." + CX)
    print()
    cur = name
    held = files
    print(" " + CW + "the missions:" + CX)
    i = 1
    for m in PILOT_MISSIONS:
        print(" " + CY + str(i) + "." + CX + " " + CW + m[0] + CX + CD + " — " + m[1] + CX)
        i = i + 1
    print()
    while True:
        print(" " + CD + "pick 1-7, or say a mission in your own words. " + CX + CY + "q" + CX + CD + " leaves" + CX)
        try:
            a = input(" " + CY + CB + "pilot" + CX + CD + " > " + CX).strip()
        except EOFError:
            print()
            return cur, held
        except KeyboardInterrupt:
            print()
            return cur, held
        if a.lower() in ("q", "quit", "exit", "back", "leave"):
            print(" " + CD + "pilot standing down, back to the ai prompt" + CX)
            print()
            return cur, held
        if a == "":
            continue
        steps = []
        mission = ""
        digits = ""
        for ch in a:
            if ch.isdigit():
                digits = digits + ch
        if digits != "" and int(digits) >= 1 and int(digits) <= 7 and len(a) <= 2:
            if int(digits) == 7:
                print(" " + CD + "[pilot] tell me the mission in your own words, one line:" + CX)
                try:
                    a2 = input(" " + CY + CB + "pilot" + CX + CD + " your mission > " + CX).strip()
                except EOFError:
                    print()
                    return cur, held
                except KeyboardInterrupt:
                    print()
                    return cur, held
                if a2 == "":
                    continue
                a = a2
            else:
                steps = pilot_steps_for(int(digits))
                mission = PILOT_MISSIONS[int(digits) - 1][0]
        if mission == "":
            steps = pilot_parse(a, cur, held)
            mission = "your mission"
        if steps is None or len(steps) == 0:
            print(" " + CYL + "[pilot] i couldn't map that to steps yet. i understand words like:" + CX)
            print("   " + CD + "workup, risk, mail, phone, names, web, clean, story, stats, target" + CX)
            print("   " + CD + "or pick a mission number 1-7" + CX)
            print()
            continue
        print()
        print(" " + CYL + "[pilot]" + CX + " " + CW + "mission: " + mission + CX + CD + ". here's my plan, " + CX + CY + str(len(steps)) + CX + CD + " step(s):" + CX)
        i = 1
        for s in steps:
            print("   " + CY + str(i) + "." + CX + " " + CW + s["say"] + CX)
            print("      " + CD + "why: " + s["why"] + CX)
            i = i + 1
        print(" " + CD + "[pilot] say " + CX + CY + "go" + CX + CD + " (or just enter) and i run it. anything else and i hold." + CX)
        try:
            ok = input(" " + CY + CB + "pilot" + CX + CD + " go? > " + CX).strip().lower()
        except EOFError:
            print()
            return cur, held
        except KeyboardInterrupt:
            print()
            return cur, held
        if ok not in ("", "go", "g", "run", "yes", "y", "do it", "go go"):
            print(" " + CD + "[pilot] holding. the plan stays on the table whenever you want it." + CX)
            print()
            continue
        print()
        got_brain = None
        i = 0
        for s in steps:
            i = i + 1
            print(" " + CY + "[pilot]" + CX + " " + CW + "step " + str(i) + "/" + str(len(steps)) + CX + CD + " — " + s["say"] + CX)
            try:
                out = pilot_do_step(s, cur, held)
            except Exception as e:
                print(" " + CRD + "[pilot] that step tripped (" + str(e) + "), skipping it and moving on" + CX)
                print()
                continue
            show = out["lines"]
            for ln in show[:8]:
                print("   " + ln)
            if len(show) > 8:
                print("   " + CD + "... and " + str(len(show) - 8) + " more lines, the rest lives in the files (find/peek spill them)" + CX)
            if out["name"]:
                cur = out["name"]
            if out["files"] is not None:
                held = out["files"]
            if out["finds"] is not None:
                got_brain = (cur, out["finds"], held)
            print(" " + CD + "[pilot] " + PILOT_DONE[(i - 1) % len(PILOT_DONE)] + CX)
            print()
        print(" " + CG + "[pilot] mission done." + CX + " " + CD + "everything i found is saved where research always saves it." + CX)
        print()
        if got_brain is not None:
            print(" " + CD + "[pilot] and since research ran, the brain takes over now —" + CX)
            print(" " + CD + "it answers questions about everything i just did. 1-7, or q to skip." + CX)
            print()
            run_brain(got_brain[0], got_brain[1], got_brain[2])


def payload_bits(d):
    out = {"names": [], "users": [], "emails": [], "phones": [], "burners": []}
    if type(d) != dict:
        return out
    ans = d.get("answers")
    if type(ans) != dict:
        return out
    if ans.get("name"):
        out["names"].append(str(ans["name"]))
    for v2 in str(ans.get("usernames", "")).split(","):
        v2 = v2.strip()
        if v2 != "":
            out["users"].append(v2)
    if len(d.get("emails", [])) == 0:
        for e2 in str(ans.get("emails", "")).split(","):
            e2 = e2.strip().lower()
            if "@" in e2:
                out["emails"].append(e2)
    for p2 in str(ans.get("phones", "")).split(","):
        p2 = p2.strip()
        if p2 != "":
            out["phones"].append(p2)
    for e3 in d.get("emails", []):
        if type(e3) == dict and e3.get("addr"):
            out["emails"].append(str(e3["addr"]))
            if "throwaway" in str(e3.get("kind", "")):
                out["burners"].append(str(e3["addr"]))
    for dep in d.get("deep", []):
        if type(dep) == dict and dep.get("handle"):
            out["users"].append(str(dep["handle"]))
    return out


def quick_facts(files):
    names = []
    users = []
    emails = []
    phones = []
    burners = []
    sites = []
    links = []
    odd = 0
    for fname, d in all_data(files):
        uniq_add(users, d.get("user"))
        uniq_add(names, d.get("name"))
        uniq_add(emails, d.get("addr"))
        uniq_add(phones, d.get("number"))
        pb = payload_bits(d)
        for nm2 in pb["names"]:
            uniq_add(names, nm2)
        for u2 in pb["users"]:
            uniq_add(users, u2)
        for e2 in pb["emails"]:
            uniq_add(emails, e2)
        for p2 in pb["phones"]:
            uniq_add(phones, p2)
        for b2 in pb["burners"]:
            uniq_add(burners, b2)
        if d.get("domkind") == "burner mail":
            uniq_add(burners, d.get("addr"))
        for fnd in d.get("found", []):
            if type(fnd) == list and len(fnd) > 0:
                uniq_add(sites, str(fnd[0]))
        for sh in d.get("site_hits", []):
            if type(sh) == list and len(sh) > 0:
                uniq_add(sites, str(sh[0]))
        for k2 in ("links", "got"):
            for u2 in d.get(k2, []):
                if type(u2) == list and len(u2) > 1:
                    uniq_add(links, str(u2[1]))
        for o2 in d.get("odd", []):
            odd = odd + 1
    events = collect_events(files)
    facts = {"names": names, "users": users, "emails": emails, "phones": phones, "burners": burners, "sites": sites, "links": links, "odd": odd, "events": events}
    return facts


def ask_lines(qtext, name, files):
    who = who_of(name, files, "them")
    q = qtext.strip().lower()
    facts = quick_facts(files)
    lines = []
    if q == "":
        lines.append(section("ask"))
        lines.append("  " + CD + "just ask in your own words. like:" + CX)
        lines.append("    " + CY + "ask where does bob show up" + CX)
        lines.append("    " + CY + "ask what emails do we have" + CX)
        lines.append("    " + CY + "ask how exposed is bob" + CX)
        lines.append("    " + CY + "ask what happened and when" + CX)
        return lines
    if q.startswith("how does") or q.startswith("what is") or q.startswith("what does") or q.startswith("what's") or q.startswith("how do i") or q.startswith("how to use"):
        qw = " " + q.replace("'s", " ") + " "
        for k in EXPLAINS:
            if (" " + k + " ") in qw:
                return explain_lines(k)
    if "email" in q or "mail" in q:
        lines.append(section("the mail picture"))
        if len(facts["emails"]) == 0:
            lines.append("  " + CD + "no email in any file i hold. nothing to read into" + CX)
            lines.append("  " + CD + "one to fix: " + CX + CY + "hunt <username>" + CX + CD + " in the terminal, sweep files often carry mail" + CX)
            return lines
        lines.append("  " + CD + "i count " + CX + CY + str(len(facts["emails"])) + CX + CD + " email(s) on record: " + CX + CG + ", ".join(facts["emails"][:5]) + CX)
        if len(facts["burners"]) > 0:
            lines.append("  " + CRD + "and heads up: " + ", ".join(facts["burners"]) + " is throwaway mail, so there's a realer inbox hiding somewhere" + CX)
        lines.append("  " + CD + "what i'd do with them: " + CX + CY + "trust" + CX + CD + " shows which ones hold up, " + CX + CY + "ask what looks suspicious" + CX + CD + " reads the gaps" + CX)
        return lines
    if "phone" in q or "number" in q:
        lines.append(section("the phone picture"))
        if len(facts["phones"]) == 0:
            lines.append("  " + CD + "no phone anywhere in the files yet" + CX)
            lines.append("  " + CD + "they hide on profile pages — " + CX + CY + "hunt <username>" + CX + CD + " and read the titles, or " + CX + CY + "peek --file <n>" + CX + CD + " a sweep file" + CX)
            return lines
        lines.append("  " + CD + "on record: " + CX + CG + ", ".join(facts["phones"][:4]) + CX)
        lines.append("  " + CD + "a number is the loudest identifier a person can leak, " + CX + CY + "link <number> <other thing>" + CX + CD + " traces where it overlaps" + CX)
        return lines
    if "site" in q or "platform" in q or "where" in q or "account" in q or "profile" in q:
        lines.append(section("where they show up"))
        if len(facts["sites"]) == 0:
            lines.append("  " + CD + "no platforms found in the files. run a sweep first: " + CX + CY + "hunt <username>" + CX + CD + " in the terminal" + CX)
            return lines
        lines.append("  " + CD + "the name answered on " + CX + CY + str(len(facts["sites"])) + CX + CD + " platform(s): " + CX + CG + ", ".join(facts["sites"][:8]) + CX)
        if len(facts["sites"]) >= 4:
            lines.append("  " + CD + "that's a wide print — same handle in many yards means the handle is the identity" + CX)
        lines.append("  " + CD + "older copies live in the archive: " + CX + CY + "wayback <profile url>" + CX + CD + " in the terminal" + CX)
        return lines
    if "who" in q or "name" in q or "identity" in q:
        lines.append(section("who this is"))
        if len(facts["names"]) == 0 and len(facts["users"]) == 0:
            lines.append("  " + CD + "no names or handles in the files yet, i can't answer that honestly" + CX)
            return lines
        if len(facts["names"]) > 0:
            lines.append("  " + CD + "name(s) on record: " + CX + CG + ", ".join(facts["names"]) + CX)
        if len(facts["users"]) > 0:
            lines.append("  " + CD + "going by: " + CX + CG + ", ".join(facts["users"]) + CX + CD + " as handle(s)" + CX)
        lines.append("  " + CD + "how solid that is: " + CX + CY + "trust" + CX + CD + " scores every fact by how many files back it up" + CX)
        return lines
    if "when" in q or "timeline" in q or "happen" in q or "story" in q or "history" in q:
        events = facts["events"]
        lines.append(section("what happened and when"))
        if len(events) == 0:
            lines.append("  " + CD + "no timestamps in any file, so: no story yet" + CX)
            return lines
        lines.append("  " + CD + "it opens with " + CX + CW + events[0][1] + CX + CD + " on " + CX + CYL + events[0][0] + CX)
        lines.append("  " + CD + "the newest is " + CX + CW + events[-1][1] + CX + CD + " on " + CX + CYL + events[-1][0] + CX)
        lines.append("  " + CD + "the whole run: " + CX + CY + str(len(events)) + CX + CD + " event(s). " + CX + CY + "recent" + CX + CD + " lists the last few, " + CX + CY + "menu" + CX + CD + " pick 3 sorts it all" + CX)
        return lines
    if "exposed" in q or "risk" in q or "score" in q or "safe" in q or "exposure" in q:
        rows, total = risk_rows(files)
        lines.append(section("how exposed"))
        if total == 0:
            lines.append("  " + CD + "nothing to score yet, the files are thin" + CX)
            return lines
        ranked = sorted(rows, key=lambda r: -r[1])
        top = ranked[0]
        lines.append("  " + CD + "the number is " + CX + CB + str(total) + "/100" + CX + CD + ", and the wide open door is " + CX + CW + top[0] + CX + CD + " (" + str(top[1]) + "/" + str(top[2]) + ")" + CX)
        lines.append("  " + CD + top[3] + CX)
        lines.append("  " + CD + "the full graph: " + CX + CY + "risk" + CX)
        return lines
    if "suspicious" in q or "weird" in q or "odd" in q or "burner" in q or "fake" in q:
        lines.append(section("what smells"))
        flags = 0
        if len(facts["burners"]) > 0:
            lines.append("  " + CRD + "- " + ", ".join(facts["burners"]) + " is burner mail, throwaway on purpose" + CX)
            flags = flags + 1
        if facts["odd"] > 0:
            lines.append("  " + CYL + "- " + str(facts["odd"]) + " odd sweep result(s), that usually means blocked pages or ghost profiles" + CX)
            flags = flags + 1
        if len(facts["sites"]) > 0 and len(facts["emails"]) == 0:
            lines.append("  " + CYL + "- platforms answered but zero mail, that gap is either care or burial" + CX)
            flags = flags + 1
        if flags == 0:
            lines.append("  " + CG + "nothing smells off in what i hold" + CX)
        return lines
    if "many" in q or "much" in q or "count" in q or "how big" in q:
        lines.append(section("the size of it"))
        total = len(facts["names"]) + len(facts["users"]) + len(facts["emails"]) + len(facts["phones"]) + len(facts["sites"]) + len(facts["links"]) + len(facts["events"])
        lines.append("  " + CD + "all together: " + CX + CG + CB + str(total) + CX + CD + " bit(s) — " + str(len(facts["sites"])) + " sites, " + str(len(facts["emails"])) + " mail, " + str(len(facts["phones"])) + " phone, " + str(len(facts["links"])) + " links, " + str(len(facts["events"])) + " events" + CX)
        lines.append("  " + CD + "drawn in bars: " + CX + CY + "stats" + CX)
        return lines
    if "next" in q or "should" in q or "plan" in q or "do now" in q:
        lines.append(section("what i'd do next"))
        n2 = 1
        if len(facts["users"]) > 0:
            lines.append("  " + CG + str(n2) + "." + CX + " " + CD + "in the terminal: " + CX + CY + "hunt " + facts["users"][0] + CX)
            n2 = n2 + 1
        if len(facts["emails"]) > 0:
            lines.append("  " + CG + str(n2) + "." + CX + " " + CD + "in the terminal: " + CX + CY + "pwned " + facts["emails"][0] + CX)
            n2 = n2 + 1
        if len(facts["names"]) > 0:
            lines.append("  " + CG + str(n2) + "." + CX + " " + CD + "here: " + CX + CY + "menu" + CX + CD + " and pick 8, forge the name shapes" + CX)
            n2 = n2 + 1
        lines.append("  " + CG + str(n2) + "." + CX + " " + CD + "the full ready-to-paste list: " + CX + CY + "plan" + CX)
        return lines
    if "link" in q or "connect" in q or "tied" in q:
        lines.append(section("what ties together"))
        lines.append("  " + CD + "point me at two things and i trace the bridge: " + CX + CY + "link <thing one> <thing two>" + CX)
        lines.append("  " + CD + "like: " + CX + CY + "link bob github" + CX + CD + " or " + CX + CY + "link <email> <username>" + CX)
        return lines
    if "everything" in q or "summary" in q or "summarize" in q or ("tell" in q and "about" in q) or ("all" in q and "know" in q):
        lines.append(section("everything i know about " + who))
        total = len(facts["names"]) + len(facts["users"]) + len(facts["emails"]) + len(facts["phones"]) + len(facts["sites"]) + len(facts["links"]) + len(facts["events"])
        if total == 0:
            lines.append("  " + CD + "honest answer: nothing. the files i hold carry no readable osint" + CX)
            lines.append("  " + CD + "in the terminal: " + CX + CY + "hunt <anything>" + CX + CD + " builds the first file, " + CX + CY + "vault" + CX + CD + " piles it up, " + CX + CY + "ai" + CX + CD + " brings it here" + CX)
            return lines
        lines.append("  " + CD + "the raw count is " + CX + CG + CB + str(total) + CX + CD + " bit(s): " + str(len(facts["users"])) + " handle(s), " + str(len(facts["names"])) + " name(s), " + str(len(facts["emails"])) + " mail, " + str(len(facts["phones"])) + " phone, " + str(len(facts["sites"])) + " platform(s), " + str(len(facts["links"])) + " link(s), " + str(len(facts["events"])) + " event(s)" + CX)
        if len(facts["users"]) > 0:
            lines.append("  " + CD + "the handle(s): " + CX + CG + ", ".join(facts["users"]) + CX)
        if len(facts["names"]) > 0:
            lines.append("  " + CD + "the name(s): " + CX + CG + ", ".join(facts["names"]) + CX)
        if len(facts["sites"]) > 0:
            lines.append("  " + CD + "showing up on: " + CX + CY + ", ".join(facts["sites"][:8]) + CX)
        if len(facts["emails"]) > 0:
            lines.append("  " + CD + "mail on record: " + CX + CY + ", ".join(facts["emails"][:4]) + CX)
        if len(facts["burners"]) > 0:
            lines.append("  " + CRD + "and one of them is throwaway — there's a realer identity behind it" + CX)
        if len(facts["events"]) > 0:
            lines.append("  " + CD + "the record runs from " + CX + CYL + facts["events"][0][0] + CX + CD + " to " + CX + CYL + facts["events"][-1][0] + CX)
        rows2, total2 = risk_rows(files)
        if total2 > 0:
            lines.append("  " + CD + "exposure sits at " + CX + CB + str(total2) + "/100" + CX + CD + " — " + CY + "risk" + CX + CD + " draws it, " + CY + "insight" + CX + CD + " reads it" + CX)
        gist = ", a wide findable trail worth a closer look"
        if len(facts["sites"]) < 3:
            gist = ", a thin trail so far — more tools, more files"
        lines.append("  " + CD + "in one sentence: " + CX + CW + who + CX + CD + gist + CX)
        return lines
    lines.append(section("ask"))
    lines.append("  " + CD + "that one i can't map to the data. what i can answer:" + CX)
    lines.append("    " + CD + "who they are * what emails / phones / sites * what happened when" + CX)
    lines.append("    " + CD + "how exposed * what smells * how much data * what to do next" + CX)
    lines.append("  " + CD + "or just: " + CX + CY + "ask everything you know about bob" + CX + CD + " — i'll summarize" + CX)
    return lines


def insight_lines(name, files):
    who = who_of(name, files, "this person")
    facts = quick_facts(files)
    lines = []
    lines.append(section("insight — what i see in the data"))
    nobs = 0
    if len(facts["burners"]) > 0:
        lines.append("  " + CY + "* " + CX + CD + "there's throwaway mail on record (" + CX + CY + ", ".join(facts["burners"]) + CX + CD + ") — so what" + CX)
        lines.append("      " + CD + "people use burners for a reason. somewhere there's a realer inbox tied to the realer name" + CX)
        nobs = nobs + 1
    if len(facts["users"]) == 1 and len(facts["sites"]) >= 3:
        lines.append("  " + CY + "* " + CX + CD + facts["users"][0] + CX + CD + " walks the same handle across " + str(len(facts["sites"])) + " platforms — so what" + CX)
        lines.append("      " + CD + "consistency is searchable. one handle is one identity, and one identity is easy to follow or copy" + CX)
        nobs = nobs + 1
    if len(facts["sites"]) > 0 and len(facts["emails"]) == 0:
        lines.append("  " + CY + "* " + CX + CD + "platforms answered but not one email surfaced — so what" + CX)
        lines.append("      " + CD + "the mail is either carefully kept off-profiles or buried in one page worth reading closely" + CX)
        nobs = nobs + 1
    conns = {}
    try:
        t2, conns, l2 = alg_conn(files)
    except Exception:
        conns = {}
    if len(facts["sites"]) + len(facts["emails"]) > 0 and len(conns) == 0:
        lines.append("  " + CY + "* " + CX + CD + "nothing in the files overlaps — so what" + CX)
        lines.append("      " + CD + "these records may not be one person. don't merge them into one story yet" + CX)
        nobs = nobs + 1
    if len(conns) > 0:
        lines.append("  " + CY + "* " + CX + CD + str(len(conns)) + " shared identifier(s) tie the files together — so what" + CX)
        lines.append("      " + CD + "this is one person seen from several angles, each angle fills a gap in the others" + CX)
        nobs = nobs + 1
    shapes = {}
    try:
        t3, shapes, l3 = alg_names(files)
        shapes = shapes.get("shapes", {})
    except Exception:
        shapes = {}
    known = 0
    fresh = 0
    for nm in shapes:
        known = known + len(shapes[nm].get("known", []))
        fresh = fresh + len(shapes[nm].get("fresh", []))
    if known > 0:
        lines.append("  " + CY + "* " + CX + CD + str(known) + " guessed username shape(s) already exist in the data — so what" + CX)
        lines.append("      " + CD + "the naming pattern is real. new platforms will likely carry the same pattern, try the " + str(fresh) + " fresh one(s)" + CX)
        nobs = nobs + 1
    if facts["odd"] > 0:
        lines.append("  " + CY + "* " + CX + CD + str(facts["odd"]) + " odd sweep result(s) — so what" + CX)
        lines.append("      " + CD + "blocked pages and weird codes usually sit where the interesting profiles used to be" + CX)
        nobs = nobs + 1
    newest = ""
    if len(facts["events"]) > 0:
        newest = facts["events"][-1][0][:10]
    if newest != "":
        lines.append("  " + CY + "* " + CX + CD + "the newest record is from " + CX + CYL + newest + CX + CD + " — so what" + CX)
        lines.append("      " + CD + "everything after that day is unwritten. fresh sweeps are the only way forward" + CX)
        nobs = nobs + 1
    if nobs == 0:
        lines.append("  " + CD + "honest answer: too little data to see anything. feed me files first" + CX)
        return lines
    lines.append("  " + CD + "the one move that helps most right now: " + CX + CY + "plan" + CX + CD + " — i'll write the exact commands" + CX)
    return lines


def trust_lines(name, files):
    facts = quick_facts(files)
    lines = []
    lines.append(section("trust — how solid every fact is"))
    checks = []
    for kind, pile in (("name", facts["names"]), ("username", facts["users"]), ("email", facts["emails"]), ("phone", facts["phones"]), ("site", facts["sites"])):
        for v in pile:
            src = 0
            for fname, d in all_data(files):
                hay = " ".join(all_texts(d)).lower() + " " + fname.lower()
                if word_in(v, hay):
                    src = src + 1
            checks.append([kind, v, src])
    if len(checks) == 0:
        lines.append("  " + CD + "no facts to grade yet, the files are empty of them" + CX)
        return lines
    checks = sorted(checks, key=lambda c: -c[2])
    solid = 0
    shaky = 0
    for c in checks:
        if c[2] >= 2:
            word = CG + "solid" + CX
            solid = solid + 1
        else:
            word = CYL + "single source" + CX
            shaky = shaky + 1
        lines.append("  " + CD + c[0].ljust(9) + CX + CW + c[1][:34].ljust(34) + CX + CD + str(c[2]) + " file(s) back it" + CX + "  " + word)
    lines.append("  " + CD + "read: " + CX + CG + str(solid) + CX + CD + " fact(s) stand on two or more files, " + CX + CYL + str(shaky) + CX + CD + " rest on one" + CX)
    if shaky > 0:
        lines.append("  " + CD + "single-source facts are hints, not answers — corroborate before you build on them" + CX)
        lines.append("  " + CD + "the fix is boring and works: run the same hunt again with more tools, count what repeats" + CX)
    return lines


def link_trace(text, files):
    words = []
    for w in text.split():
        w2 = w.strip(",.!?;:")
        if w2 != "":
            words.append(w2.lower())
    lines = []
    lines.append(section("the bridge"))
    if len(words) < 2:
        lines.append("  " + CD + "give me two things to connect: " + CX + CY + "link <thing one> <thing two>" + CX)
        lines.append("  " + CD + "like: " + CX + CY + "link bob github" + CX + CD + " or " + CX + CY + "link <email> <username>" + CX)
        return lines
    a = words[0]
    b = words[1]
    in_a = []
    in_b = []
    for fname, d in all_data(files):
        hay = " ".join(all_texts(d)).lower() + " " + fname.lower()
        if word_in(a, hay):
            in_a.append(fname)
        if word_in(b, hay):
            in_b.append(fname)
    if len(in_a) == 0:
        lines.append("  " + CYL + "\"" + a + "\" isn't in any file i hold, so there's no bridge to trace" + CX)
        return lines
    if len(in_b) == 0:
        lines.append("  " + CYL + "\"" + b + "\" isn't in any file i hold, so there's no bridge to trace" + CX)
        return lines
    both = []
    for fname in in_a:
        if fname in in_b:
            both.append(fname)
    kind_a = "an email" if "@" in a else ("a number" if a.isdigit() else "a handle/name")
    kind_b = "an email" if "@" in b else ("a number" if b.isdigit() else "a handle/name")
    lines.append("  " + CD + a + CX + CD + " (" + kind_a + ") lives in " + CX + CY + str(len(in_a)) + CX + CD + " file(s), " + b + " (" + kind_b + ") in " + CX + CY + str(len(in_b)) + CX + CD + " file(s)" + CX)
    if len(both) > 0:
        lines.append("  " + CG + "they meet inside " + CX + CW + ", ".join(both) + CX)
        for fname, d in all_data(files):
            if fname in both:
                ties = []
                uniq_add(ties, d.get("user"))
                uniq_add(ties, d.get("name"))
                uniq_add(ties, d.get("addr"))
                uniq_add(ties, d.get("number"))
                for fnd in d.get("found", []):
                    if type(fnd) == list and len(fnd) > 0:
                        uniq_add(ties, str(fnd[0]))
                lines.append("      " + CD + fname + " ties through: " + CX + CG + ", ".join(ties[:5]) + CX)
        lines.append("  " + CD + "read: " + CX + CW + a + CX + CD + " and " + CX + CW + b + CX + CD + " sit in the same record, that's a real bridge" + CX)
    else:
        lines.append("  " + CYL + "they never share a file — no bridge in what i hold" + CX)
        lines.append("  " + CD + "that's not proof of nothing, it's proof of nothing yet. search both together:" + CX)
        lines.append("      " + CY + "in the terminal: web \"" + a + "\" \"" + b + "\"" + CX)
    return lines


def plan_lines(name, files):
    who = who_of(name, files, "the target")
    facts = quick_facts(files)
    lines = []
    lines.append(section("the plan — ready to paste, in order"))
    lines.append("  " + CD + "these run in the terminal (Main.py). each one feeds the next:" + CX)
    n2 = 1
    if len(facts["users"]) > 0:
        lines.append("  " + CG + str(n2) + "." + CX + " " + CY + "hunt " + facts["users"][0] + CX)
        lines.append("      " + CD + "sweep the handle everywhere, fresh hits fill the platform gap" + CX)
        n2 = n2 + 1
    if len(facts["emails"]) > 0:
        lines.append("  " + CG + str(n2) + "." + CX + " " + CY + "pwned " + facts["emails"][0] + CX)
        lines.append("      " + CD + "breach doors for the mail, one paste each" + CX)
        n2 = n2 + 1
    if len(facts["phones"]) > 0:
        lines.append("  " + CG + str(n2) + "." + CX + " " + CY + "phone " + facts["phones"][0] + CX)
        lines.append("      " + CD + "the digits pulled apart, lookup doors included" + CX)
        n2 = n2 + 1
    if len(facts["links"]) > 0:
        lines.append("  " + CG + str(n2) + "." + CX + " " + CY + "wayback " + facts["links"][0][:50] + CX)
        lines.append("      " + CD + "if the archive kept a copy, dead profiles come back to life" + CX)
        n2 = n2 + 1
    if len(facts["names"]) > 0:
        lines.append("  " + CG + str(n2) + "." + CX + " " + CY + "deep " + facts["names"][0] + CX)
        lines.append("      " + CD + "the slow multi-step dig on the real name, shapes and dorks included" + CX)
        n2 = n2 + 1
    lines.append("  " + CG + str(n2) + "." + CX + " " + CY + "vault" + CX + CD + "  then  " + CX + CY + "ai" + CX + CD + "  pick all" + CX)
    lines.append("      " + CD + "pile everything into the vault json, then hand it all to me here" + CX)
    n2 = n2 + 1
    lines.append("  " + CG + str(n2) + "." + CX + " " + CD + "and back here: " + CX + CY + "menu" + CX + CD + " pick 9, then " + CX + CY + "insight" + CX + CD + " and " + CX + CY + "trust" + CX)
    lines.append("      " + CD + "i re-read everything, tell you what it means and which facts hold up" + CX)
    lines.append("  " + CD + "why that order: handle first (cheapest), mail second (loudest), archive third (free history), name last (slowest)" + CX)
    return lines


EXPLAINS = {
    "hunt": ["one command that sniffs what you gave it and runs the right tool", "when you don't want to pick commands yourself"],
    "search": ["checks one username on every site in the list", "when you have a handle and want every account on it"],
    "phone": ["reads a number: country, length, mobile or not, lookup doors", "when a number is all you have"],
    "email": ["pulls an address apart: provider kind, gravatar, dorks", "when a mail is all you have"],
    "web": ["searches duckduckgo (bing as backup) for you", "when plain words beat site-by-site checking"],
    "dork": ["builds the google-dork pile for a name, run fetches results", "when you want the deep web litter: pastebins, docs, forums"],
    "deep": ["multi-step guided dig on a name: read, shapes, sites, dorks, web", "when you want the slow thorough pass with a graph at the end"],
    "ip": ["asks public registries where an ip or host lives", "when you have an ip from logs or headers"],
    "wayback": ["checks if the archive kept a copy of a url", "when a profile died but you want what it said"],
    "vault": ["writes everything collected this session into one json", "before opening ai mode, so it has material"],
    "case": ["keeps a file per target: notes, linked finds, status", "when you work one person over days"],
    "report": ["writes the whole picture into a plain text file", "when someone else needs to read what you found"],
    "doctor": ["health check: libs, files, vault, case files", "when something feels off and you want to know what"],
    "watch": ["re-checks a url and compares with what the vault remembers", "when you want to know if a profile just died or moved"],
    "ids": ["forges username variants of a handle: leet, dots, years", "when the exact handle finds nothing"],
    "pwned": ["breach-check doors for an email, no keys, plus a local vault cross-check", "when you want to know where a mail leaked"],
    "wizard": ["asks you questions one by one and runs the right tools", "when you don't feel like remembering commands"],
    "history": ["everything you ran this session, newest last", "when you lost track of what you already tried"],
    "ai": ["opens ai mode on the json files here", "when you have saved files and want them explained and connected"],
    "menu": ["the research menu inside ai mode, nine algorithms", "when you want every corner of the files examined"],
    "risk": ["scores how exposed the person is, 0 to 100, in bars", "when you want one honest number"],
    "who": ["fast facts on the locked target", "first thing after a target lock"],
    "stats": ["how much data you hold, drawn in bars", "when you want the size of the picture"],
    "find": ["searches every value in every file for a word", "when you remember a fragment but not the file"],
    "brain": ["answers 7 deep questions about the research findings", "right after auto research"],
    "pilot": ["tell it a mission, it plans and runs it step by step", "when you want the ai to do the work for you"],
    "ask": ["ask it anything in plain words, it answers from the data", "when a command name won't come to mind"],
    "insight": ["reads the findings and tells you what they mean", "when you have data but no story"],
    "trust": ["grades every fact by how many files back it up", "before you rely on anything"],
    "link": ["traces how two identifiers connect through the files", "when you suspect two things are the same person"],
    "dups": ["finds json files holding the exact same data", "before vaulting, to keep the pile clean"],
    "check": ["says what kind of osint file a json is", "before feeding it to ai mode"],
    "peek": ["opens one file and reads it right there", "when you want one file, not the whole pile"],
    "compare": ["finds what two files share and what they don't", "when two records might be the same person"],
    "bad": ["lists the unreadable files and why they broke", "when ai mode skipped something"],
    "files": ["the file list with health notes", "a quick look at what you hold"],
    "recent": ["the newest saved events", "a fast story without the full timeline"],
    "since": ["events at or after a day", "when you only care about the fresh stuff"],
    "clear": ["drops the target lock, holds every file again", "when the lock narrows you too much"],
    "target": ["locks ai mode onto one person's files", "when every other file is noise"],
    "theme": ["recolors the terminal in Main.py", "when your eyes want something else"],
    "whois": ["registration doors for a domain", "when the site itself is the clue"],
    "dossier": ["writes identity, trust, exposure, timeline and next moves into one txt file", "when you want everything in one handable file"],
    "alias": ["forges username shapes from a name and checks which already exist in the data", "when the exact handle is a dead end"],
    "why": ["reads every file and explains what it all means", "when you want the why, not just the what"],
    "story": ["turns the timeline into a narrative", "when you want to hear what happened"],
    "brief": ["five tight lines on the target, the fastest honest summary", "when you want the fastest honest summary"],
    "chat": ["back-and-forth talk that remembers the thread", "when one-shot answers are not enough"],
    "probe": ["sends the handles and mail to osint.py and receives live records back", "when you want fresh data without leaving ai mode"],
    "report": ["collects every json about the target, gets the analysis written, builds one html page", "when you want the findings as a web report you can open or send"],
}


def explain_lines(text):
    lines = []
    t = text.strip().lower()
    if t == "":
        lines.append(section("explain — what things are for"))
        lines.append("  " + CD + "ask about any command: " + CX + CY + "explain risk" + CX)
        keys = sorted(EXPLAINS)
        line = "  "
        i = 0
        for k in keys:
            line = line + CY + k.ljust(11) + CX
            i = i + 1
            if i == 6:
                lines.append(line)
                line = "  "
        if line.strip() != "":
            lines.append(line)
        return lines
    if t not in EXPLAINS:
        lines.append("  " + CYL + "no idea what \"" + t + "\" is. " + CX + CY + "explain" + CX + CYL + " alone lists what i can explain" + CX)
        return lines
    e = EXPLAINS[t]
    lines.append(section("explain — " + t))
    lines.append("  " + CD + "what: " + CX + CW + e[0] + CX)
    lines.append("  " + CD + "when: " + CX + CG + e[1] + CX)
    return lines


def profile_lines(name, files):
    who = who_of(name, files)
    facts = quick_facts(files)
    lines = []
    lines.append(hr())
    lines.append("  " + CY + CB + "THE PROFILE — " + who + CX + CD + "  one read: facts, trust, meaning" + CX)
    lines.append(hr())
    if len(facts["names"]) > 0:
        lines.append("  " + CD + "name(s)     " + CX + CG + ", ".join(facts["names"]) + CX)
    if len(facts["users"]) > 0:
        lines.append("  " + CD + "handle(s)   " + CX + CG + ", ".join(facts["users"]) + CX)
    if len(facts["emails"]) > 0:
        lines.append("  " + CD + "mail        " + CX + CG + ", ".join(facts["emails"][:4]) + CX)
    if len(facts["phones"]) > 0:
        lines.append("  " + CD + "phone(s)    " + CX + CG + ", ".join(facts["phones"][:3]) + CX)
    plat = "no platform found yet"
    if len(facts["sites"]) > 0:
        plat = str(len(facts["sites"])) + "  (" + ", ".join(facts["sites"][:6]) + ")"
    lines.append("  " + CD + "platforms   " + CX + CY + plat + CX)
    lines.append("  " + CD + "web links   " + CX + CY + str(len(facts["links"])) + CX + CD + ", events " + CY + str(len(facts["events"])) + CX)
    lines.append("")
    checks = 0
    solid = 0
    for pile in (facts["names"], facts["users"], facts["emails"], facts["phones"], facts["sites"]):
        for v in pile:
            checks = checks + 1
            src = 0
            for fname, d in all_data(files):
                hay = " ".join(all_texts(d)).lower() + " " + fname.lower()
                if word_in(v, hay):
                    src = src + 1
            if src >= 2:
                solid = solid + 1
    if checks > 0:
        pct = int(100 * solid / checks)
        lines.append("  " + CD + "backing     " + CX + CW + str(solid) + "/" + str(checks) + CX + CD + " fact(s) stand on two or more files (" + str(pct) + "%)" + CX)
        if pct >= 50:
            lines.append("  " + CD + "read        " + CX + CG + "solid enough to build on" + CX)
        else:
            lines.append("  " + CD + "read        " + CX + CYL + "mostly single-source, corroborate before trusting" + CX)
    lines.append("")
    if len(facts["burners"]) > 0:
        lines.append("  " + CRD + "watch it    " + CX + CD + "throwaway mail in the mix — the real identity hides elsewhere" + CX)
    if len(facts["sites"]) >= 3:
        lines.append("  " + CY + "the gist    " + CX + CD + "same handle in many yards — the handle IS the identity, follow it" + CX)
    else:
        lines.append("  " + CY + "the gist    " + CX + CD + "thin trail so far — " + CY + "plan" + CX + CD + " writes the exact next commands" + CX)
    lines.append("  " + CD + "deeper      " + CX + CY + "trust" + CX + CD + " grades every fact, " + CX + CY + "insight" + CX + CD + " explains the why" + CX)
    return lines


def save_dossier(who, rep):
    tag = safe_name(who)
    if tag == "":
        tag = "unknown"
    fname = "dossier_" + tag + ".txt"
    try:
        f = open(fname, "w", encoding="utf-8")
        for ln in rep:
            f.write(ln + "\n")
        f.close()
        return fname
    except Exception:
        return ""


def dossier_lines(text, files):
    arg = text.strip()
    who = who_of(arg, files)
    facts = quick_facts(files)
    lines = []
    lines.append(section("dossier — " + who))
    rows, total = risk_rows(files)
    nbits = len(facts["names"]) + len(facts["users"]) + len(facts["emails"]) + len(facts["phones"]) + len(facts["sites"]) + len(facts["links"]) + len(facts["events"])
    if nbits == 0:
        lines.append("  " + CYL + "nothing to write yet, the files hold no osint. collect things in the terminal first" + CX)
        return lines
    rep = []
    rep.append("OSINT DOSSIER — " + who)
    rep.append("built by the ai on " + time.strftime("%Y-%m-%d %H:%M:%S"))
    rep.append("")
    rep.append("[identity]")
    rep.append("names: " + (", ".join(facts["names"]) if len(facts["names"]) > 0 else "none on record"))
    rep.append("handles: " + (", ".join(facts["users"]) if len(facts["users"]) > 0 else "none on record"))
    rep.append("emails: " + (", ".join(facts["emails"]) if len(facts["emails"]) > 0 else "none on record"))
    if len(facts["burners"]) > 0:
        rep.append("burner mail: " + ", ".join(facts["burners"]))
    rep.append("phones: " + (", ".join(facts["phones"]) if len(facts["phones"]) > 0 else "none on record"))
    rep.append("platforms (" + str(len(facts["sites"])) + "): " + (", ".join(facts["sites"]) if len(facts["sites"]) > 0 else "none"))
    rep.append("")
    solid = 0
    checks = 0
    rows_t = []
    for kind, pile in (("name", facts["names"]), ("handle", facts["users"]), ("email", facts["emails"]), ("phone", facts["phones"]), ("site", facts["sites"])):
        for v in pile:
            checks = checks + 1
            src = 0
            for fname, d in all_data(files):
                hay = " ".join(all_texts(d)).lower() + " " + fname.lower()
                if word_in(v, hay):
                    src = src + 1
            if src >= 2:
                solid = solid + 1
            rows_t.append(kind + " " + v + " — " + str(src) + " file(s) back it")
    rep.append("[trust] " + str(solid) + "/" + str(checks) + " fact(s) backed by two or more files")
    for r2 in rows_t[:15]:
        rep.append("  " + r2)
    if len(rows_t) > 15:
        rep.append("  ... and " + str(len(rows_t) - 15) + " more")
    rep.append("")
    rep.append("[exposure] " + str(total) + "/100")
    for r3 in rows:
        rep.append("  " + r3[0].ljust(16) + " " + str(r3[1]) + "/" + str(r3[2]) + "  " + r3[3])
    rep.append("")
    rep.append("[timeline] (" + str(len(facts["events"])) + " events)")
    for e in facts["events"][:15]:
        rep.append("  " + e[0] + " | " + e[1])
    if len(facts["events"]) > 15:
        rep.append("  ... and " + str(len(facts["events"]) - 15) + " more")
    rep.append("")
    rep.append("[next moves — paste these in the terminal]")
    n2 = 1
    if len(facts["users"]) > 0:
        rep.append("  " + str(n2) + ". hunt " + facts["users"][0])
        n2 = n2 + 1
    if len(facts["emails"]) > 0:
        rep.append("  " + str(n2) + ". pwned " + facts["emails"][0])
        n2 = n2 + 1
    if len(facts["phones"]) > 0:
        rep.append("  " + str(n2) + ". phone " + facts["phones"][0])
        n2 = n2 + 1
    if len(facts["names"]) > 0:
        rep.append("  " + str(n2) + ". deep " + facts["names"][0])
        n2 = n2 + 1
    rep.append("  " + str(n2) + ". vault, then ai — pick all, i re-read everything")
    rep.append("")
    rep.append("[caveats]")
    rep.append("a 200 status is a guess, not proof. every line here is a hint, not a verdict.")
    rep.append("no keys, no logins, no breach dumps used. all of it came from public doors.")
    where = save_dossier(who, rep)
    lines.append("  " + CD + "the file holds: identity, trust grades, exposure score, timeline, next moves" + CX)
    lines.append("  " + CD + "bits on record: " + CX + CY + str(nbits) + CX + CD + ", exposure " + CX + CB + str(total) + "/100" + CX + CD + ", backed facts " + CX + CG + str(solid) + "/" + str(checks) + CX)
    if where != "":
        lines.append("  " + CG + "written to " + CX + CY + where + CX + CD + " — plain text, safe to hand over" + CX)
    else:
        lines.append("  " + CYL + "couldn't write the file. folder read only?" + CX)
    lines.append("  " + CD + "want it explained instead of written? " + CX + CY + "insight" + CX + CD + " and " + CX + CY + "trust" + CX + CD + " read it all out" + CX)
    return lines


def alias_lines(text, files):
    arg = text.strip()
    lines = []
    if arg == "":
        g = guess_target(files)
        if g == "":
            lines.append(section("alias forge"))
            lines.append("  " + CD + "give me a name or handle: " + CX + CY + "alias bob" + CX + CD + " — or open files that carry one first" + CX)
            return lines
        arg = g
    lines.append(section("alias forge — " + arg))
    shapes = name_shapes(arg)
    hay = ""
    for fname, d in all_data(files):
        hay = hay + " " + " ".join(all_texts(d)).lower() + " " + fname.lower()
    known = []
    fresh = []
    for c in shapes:
        if c.lower() in hay:
            known.append(c)
        else:
            fresh.append(c)
    lines.append("  " + CD + "forged " + CX + CY + str(len(shapes)) + CX + CD + " shape(s) from \"" + CX + CW + arg + CX + CD + "\":" + CX)
    if len(known) > 0:
        lines.append("  " + CG + "already in the data (" + str(len(known)) + "):" + CX)
        shown = 0
        for c in known:
            shown = shown + 1
            if shown > 6:
                lines.append("    " + CD + "... and " + str(len(known) - 6) + " more" + CX)
                break
            lines.append("    " + CG + c + CX)
    else:
        lines.append("  " + CD + "none of them appear in the files yet" + CX)
    if len(fresh) > 0:
        lines.append("  " + CY + "fresh to hunt:" + CX)
        for c in fresh[:5]:
            lines.append("    " + CY + c.ljust(24) + CX + CD + " -> in the terminal: " + CX + "hunt " + c + CX)
        if len(fresh) > 5:
            lines.append("    " + CD + "... and " + str(len(fresh) - 5) + " more" + CX)
        lines.append("  " + CD + "or sweep several at once: " + CX + "search " + arg.replace(" ", "").lower() + " fast" + CX)
    lines.append("  " + CD + "why: the exact handle finding nothing doesn't mean the person is absent — handle patterns repeat" + CX)
    return lines


def report_text(name, files):
    if llm_ready():
        print(" " + CD + "[brain] writing the report analysis..." + CX)
        got = llm_lines("write the analysis part of an intelligence report about this target. plain prose in short paragraphs, no markdown, no bullet lists. cover: who the person appears to be and how confident that is, where they are most exposed, how the files connect to each other, what is still missing, and the recommended next steps. quote the actual facts.", files)
        if got != None:
            return got.strip(), "deep read"
    facts = quick_facts(files)
    rows, total = risk_rows(files)
    data = all_data(files)
    who = name if name != "" else (facts["names"][0] if facts["names"] else "the target")
    parts = []
    p1 = "the research holds " + str(len(data)) + " file(s) about " + who + "."
    if len(facts["sites"]) > 0:
        p1 += " the trail shows up on " + ", ".join(facts["sites"][:6]) + (" and " + str(len(facts["sites"])) + " platform(s) altogether" if len(facts["sites"]) > 6 else "") + "."
    else:
        p1 += " no platform has answered yet."
    if len(facts["users"]) > 0:
        p1 += " the handles on record: " + ", ".join(facts["users"][:6]) + "."
    parts.append(p1)
    if total > 0:
        ranked = sorted(rows, key=lambda r: -r[1])
        parts.append("the exposure score is " + str(total) + "/100, and the widest open door is " + ranked[0][0] + " (" + str(ranked[0][1]) + "/" + str(ranked[0][2]) + "). " + ranked[0][3] + ".")
    else:
        parts.append("there is not enough scored data yet to say how exposed " + who + " is.")
    gaps = []
    if len(facts["emails"]) == 0:
        gaps.append("no email turned up")
    if len(facts["phones"]) == 0:
        gaps.append("no phone turned up")
    if len(facts["events"]) == 0:
        gaps.append("no dated events on record")
    parts.append("still missing: " + (", ".join(gaps) if gaps else "nothing obvious, the picture is fairly full") + ".")
    parts.append("the next move: run more tools on the handles and mail on record, probe from ai mode for fresh records, and only then write the final word.")
    return "\n\n".join(parts), "built-in read"


def why_lines(name, files):
    if not llm_ready():
        out = insight_lines(name, files)
        return [CD + "(deep read off, built-in answer)" + CX] + out
    print(" " + CD + "[brain] reading the whole pile, one moment..." + CX)
    got = llm_lines("explain what all of this says about the person: who they seem to be, how solid each part is, where they are most exposed, what the connections between the files mean, and the sharpest next move. quote the actual facts.", files)
    if got == None:
        out = insight_lines(name, files)
        return [CD + "(deep read failed, built-in answer)" + CX] + out
    return [section("the deep read")] + got.splitlines()


def story_lines(name, files):
    if not llm_ready():
        facts = quick_facts(files)
        fake = pick_facts({"timeline": {"events": facts["events"]}})
        fake["nfiles"] = len(all_data(files))
        return [CD + "(deep read off, built-in story)" + CX] + brain_answer(5, fake, name, files)
    print(" " + CD + "[brain] turning the timeline into a story, one moment..." + CX)
    got = llm_lines("tell the story of this investigation as a short narrative: what was looked at, in what order, what each find adds to the picture, and where the story is still unfinished. quote the dates and facts from the timeline.", files)
    if got == None:
        facts = quick_facts(files)
        fake = pick_facts({"timeline": {"events": facts["events"]}})
        fake["nfiles"] = len(all_data(files))
        return [CD + "(deep read failed, built-in story)" + CX] + brain_answer(5, fake, name, files)
    return [section("the story")] + got.splitlines()


def brief_lines(name, files):
    if not llm_ready():
        return [CD + "(deep read off, built-in briefing)" + CX] + profile_lines(name, files)
    print(" " + CD + "[brain] writing the briefing, one moment..." + CX)
    got = llm_lines("give a tight briefing: exactly five short lines, one fact per line, the most important things the data holds, then one final line naming the single best next move and why.", files)
    if got == None:
        return [CD + "(deep read failed, built-in briefing)" + CX] + profile_lines(name, files)
    return [section("the briefing")] + got.splitlines()


def chat_lines(text, files):
    global CHAT_HIST
    msg = text.strip()
    if msg.lower() in ("off", "reset", "clear"):
        CHAT_HIST = []
        return [CD + "[chat]" + CX + " " + CG + "thread wiped, fresh start" + CX]
    if msg == "":
        if len(CHAT_HIST) > 0:
            return [CD + "[chat]" + CX + " " + CD + "the thread holds " + str(len(CHAT_HIST)) + " turn(s). keep typing, or " + CX + CY + "chat off" + CX + CD + " wipes it" + CX]
        return [CD + "[chat]" + CX + " " + CD + "like: " + CX + CY + "chat is the twitter hit the same person as the github one?" + CX]
    if not llm_ready():
        return [CD + "[chat]" + CX + " " + CYL + LLM["why"] + CX, CD + "[chat]" + CX + " " + CD + "the rule-based " + CX + CY + "ask <question>" + CX + CD + " still works offline" + CX]
    prompt = ("research facts:\n" + digest_of(files, 1200) + "\n\nconversation so far:\n" + ("\n".join(CHAT_HIST[-6:]) if len(CHAT_HIST) > 0 else "(fresh)") + "\n\nuser: " + msg)
    ans = llm_call(prompt, brain_system(chat=True))
    if ans == None:
        return [CD + "[chat]" + CX + " " + CYL + LLM["why"] + CX]
    CHAT_HIST.append("user: " + msg)
    CHAT_HIST.append("brain: " + ans.strip()[:400])
    return [CD + "[chat turn " + str(len(CHAT_HIST) // 2) + "]" + CX] + ans.strip().splitlines()


def probe_run(name, files):
    mod = load_osint()
    lines = []
    if mod == None or not hasattr(mod, "probe_data"):
        return [CD + "[probe]" + CX + " " + CYL + "osint.py is not sitting next to AI.py, the live half is unreachable" + CX], None
    facts = quick_facts(files)
    handles = facts["users"][:3]
    if len(handles) == 0 and name != "":
        handles = [re.sub(r"[^a-z0-9]", "", name.lower())]
    emails = facts["emails"][:3]
    a = {"name": name if name != "" else (facts["names"][0] if facts["names"] else ""), "usernames": ", ".join(handles), "emails": ", ".join(emails),
         "age": "", "city": "", "phones": "", "sites": "", "words": "", "notes": "", "org": ""}
    lines.append(CD + "[probe]" + CX + " " + CD + "sending " + CX + CY + str(len(handles)) + CX + CD + " handle(s) and " + CX + CY + str(len(emails)) + CX + CD + " email(s) to the live half, it knocks on the public apis and sends back whatever sticks..." + CX)
    try:
        out = mod.probe_data(a)
    except Exception as e:
        lines.append(CD + "[probe]" + CX + " " + CYL + "the live half tripped (" + str(e) + ")" + CX)
        return lines, None
    lines.append(CD + "[probe]" + CX + " " + CG + "received back from osint.py at " + CX + CY + str(out.get("when", "?")) + CX)
    got = 0
    for d2 in out.get("deep", []):
        got = got + 1
        bits2 = [k2 + " " + str(d2[k2]) for k2 in d2 if k2 not in ("site", "handle") and d2[k2]]
        lines.append("  " + CG + str(d2.get("site", "?")).ljust(10) + CX + CW + str(d2.get("handle", "")) + CX + CD + "  " + ", ".join(bits2)[:100] + CX)
    for m2 in out.get("mails", []):
        got = got + 1
        bits3 = ["gravatar live" if m2.get("gravatar") else "no gravatar"]
        if m2.get("breaches"):
            bits3.append("in " + str(len(m2.get("breaches", []))) + " breach(es): " + ", ".join(m2.get("breaches", [])[:4]))
        lines.append("  " + CG + str(m2.get("addr", "")).ljust(24) + CX + CD + "  " + ", ".join(bits3) + CX)
    if len(out.get("shapes", [])) > 0:
        lines.append("  " + CD + "handle shapes on the lock: " + CX + CY + ", ".join(out["shapes"][:8]) + CX)
    for n2 in out.get("notes", []):
        lines.append("  " + CYL + n2 + CX)
    if got == 0:
        lines.append("  " + CD + "nothing new stuck this probe, the target is quiet right now. run more tools and probe again later" + CX)
        return lines, None
    rec = {"name": "(probe " + str(out.get("when", "")) + ", live from osint.py)", "data": out, "ok": True, "error": ""}
    lines.append("  " + CD + "the probe record is now in the pile, trust/stats/risk see it too" + CX)
    return lines, rec


def load_report():
    try:
        import importlib.util
        exact = os.path.join(os.path.dirname(os.path.abspath(__file__)), "report.py")
        spec = importlib.util.spec_from_file_location("osintreport", exact)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


def report_here(name, files):
    mod = load_report()
    if mod == None or not hasattr(mod, "build"):
        return [CD + "[report]" + CX + " " + CYL + "report.py is not sitting next to AI.py, can't build the web report" + CX]
    try:
        return mod.build(name, files)
    except Exception as e:
        return [CD + "[report]" + CX + " " + CYL + "the build tripped (" + str(e) + ")" + CX]


def run_cmd(text, files, name=""):
    t = text.strip().lower()
    if t == "":
        return {"lines": [], "name": None, "files": None}
    if t in ("help", "--help", "-h", "ai --help", "ai -h"):
        return {"lines": help_lines(), "name": None, "files": None}
    if t.startswith("check"):
        return {"lines": check_lines(text, files), "name": None, "files": None}
    if t in ("risk", "risk graph", "riskgraph"):
        return {"lines": risk_lines(files), "name": None, "files": None}
    if t == "who":
        return {"lines": who_lines(name, files), "name": None, "files": None}
    if t in ("stats", "counts"):
        return {"lines": stats_lines(files), "name": None, "files": None}
    if t.startswith("find"):
        return {"lines": find_lines(text.strip()[4:], files), "name": None, "files": None}
    if t in ("recent", "latest"):
        return {"lines": recent_lines(files), "name": None, "files": None}
    if t.startswith("since"):
        return {"lines": since_lines(text.strip()[5:], files), "name": None, "files": None}
    if t in ("files", "list"):
        return {"lines": files_lines(files), "name": None, "files": None}
    if t.startswith("peek"):
        return {"lines": peek_lines(text, files), "name": None, "files": None}
    if t.startswith("compare"):
        return {"lines": compare_lines(text, files), "name": None, "files": None}
    if t in ("bad", "broken"):
        return {"lines": bad_lines(files), "name": None, "files": None}
    if t in ("dups", "duplicates", "dupes"):
        return {"lines": dups_lines(files), "name": None, "files": None}
    if t == "a" or t.startswith("a ") or t.startswith("ask"):
        cut = 2 if (t == "a" or t.startswith("a ")) else 3
        q = text.strip()[cut:]
        if q != "" and llm_ready():
            print(" " + CD + "[brain] thinking..." + CX)
            got = llm_lines("answer this question about the target using only the facts above, and quote the facts you rely on: " + q, files)
            if got != None:
                return {"lines": [section("ask")] + got.splitlines(), "name": None, "files": None}
        return {"lines": ask_lines(q, name, files), "name": None, "files": None}
    if t in ("why", "understand", "analyze deep"):
        return {"lines": why_lines(name, files), "name": None, "files": None}
    if t in ("story", "narrative", "story so far"):
        return {"lines": story_lines(name, files), "name": None, "files": None}
    if t in ("brief", "briefing", "intel"):
        return {"lines": brief_lines(name, files), "name": None, "files": None}
    if t == "chat" or t.startswith("chat "):
        return {"lines": chat_lines(text.strip()[4:], files), "name": None, "files": None}
    if t == "probe" or t.startswith("probe "):
        ln, rec = probe_run(name, files)
        out = {"lines": ln, "name": None, "files": None}
        if rec != None:
            out["files"] = files + [rec]
        return out
    if t == "report" or t.startswith("report "):
        return {"lines": report_here(name, files), "name": None, "files": None}
    if t in ("insight", "observations", "think"):
        return {"lines": insight_lines(name, files), "name": None, "files": None}
    if t in ("profile", "analyze"):
        return {"lines": profile_lines(name, files), "name": None, "files": None}
    if t in ("trust", "confidence"):
        return {"lines": trust_lines(name, files), "name": None, "files": None}
    if t.startswith("dossier"):
        return {"lines": dossier_lines(text.strip()[7:], files), "name": None, "files": None}
    if t.startswith("alias"):
        return {"lines": alias_lines(text.strip()[5:], files), "name": None, "files": None}
    if t == "link" or t.startswith("link "):
        return {"lines": link_trace(text.strip()[5:], files), "name": None, "files": None}
    if t.startswith("explain"):
        return {"lines": explain_lines(text.strip()[7:]), "name": None, "files": None}
    if t in ("plan", "gameplan", "battle plan"):
        return {"lines": plan_lines(name, files), "name": None, "files": None}
    if t in ("tip", "tips"):
        return {"lines": tip_lines(), "name": None, "files": None}
    if t in ("brain", "advise", "what now"):
        if BRAIN_LAST is None:
            return {"lines": [CD + "[brain]" + CX + " " + CYL + "no research yet. run the " + CX + CY + "menu" + CX + CYL + " and pick 9 first, then i'll know what to say" + CX], "name": None, "files": None}
        return {"lines": [], "name": None, "files": None, "brain": True}
    if t in ("pilot", "autopilot", "mission", "agent", "go"):
        return {"lines": [], "name": None, "files": None, "pilot": True}
    if t in ("clear", "unlock", "reset"):
        fresh = read_all(all_json_files())
        return {"lines": [CD + "[clear]" + CX + " " + CG + "target dropped, holding every file again (" + CX + CY + str(len(fresh)) + CX + CG + ")" + CX], "name": None, "files": fresh}
    if t.startswith("target"):
        name = parse_name(text)
        found = find_name_files(name) if name != "" else []
        if name != "" and len(found) > 0:
            return {"lines": target_lines(name, files), "name": name.strip(), "files": found, "menu": True}
        return {"lines": target_lines(name, files), "name": None, "files": None}
    if t in ("menu", "research"):
        return {"lines": [], "name": None, "files": None, "menu": True}
    return {"lines": [CD + "[ai]" + CX + " " + CYL + "don't know that one. " + CX + CY + "AI --help" + CYL + " shows what i can do" + CX], "name": None, "files": None}


def run_mode(names, payload=None):
    os.system("")
    got = start(names)
    files = got["files"]
    lines = got["lines"]
    if payload != None and type(payload) == dict:
        handed = {"name": "(handed over from easy mode, full run for " + str(payload.get("target", "?")) + ")", "data": payload, "ok": True, "error": ""}
        files = [handed] + files
        lines = lines + [CD + "[send]" + CX + " " + CG + "osint.py handed its whole run over in person: " + CX + CY + str(payload.get("target", "?")) + CX + CG + " (" + str(len(payload.get("site_hits", []))) + " profile hits, " + str(len(payload.get("web", []))) + " links, " + str(len(payload.get("deep", []))) + " api records) — it's file 1 here" + CX]
    for ln in lines:
        print(" " + ln)
    print()
    print(" " + CD + "brain check: " + CX + brain_status())
    print()
    cur = ""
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
            res = run_cmd(a, files, cur)
        except Exception as e:
            res = {"lines": [CD + "[ai]" + CX + " " + CYL + "choked on that one (" + str(e) + ")" + CX], "name": None, "files": None}
        for ln in res["lines"]:
            print(" " + ln)
        if res.get("name"):
            cur = res["name"]
        if res.get("files") is not None:
            files = res["files"]
        if res.get("pilot"):
            cur, files = run_pilot(cur, files)
        if res.get("brain") and BRAIN_LAST is not None:
            run_brain(BRAIN_LAST[0], BRAIN_LAST[1], BRAIN_LAST[2])
        if res.get("menu"):
            pick = run_menu(cur)
            if pick is None:
                print(" " + CD + "back to the ai prompt" + CX)
            else:
                print()
                out, newfiles, finds = run_research(pick, cur, files)
                for ln in out:
                    print(" " + ln)
                print()
                if newfiles is not None:
                    files = newfiles
                if finds is not None:
                    run_brain(cur, finds, files)
                print(" " + CD + "[menu] results stay up there. open the menu again with: " + CX + CY + "menu" + CX)
                print()
        print()


def all_json_files():
    paths = []
    for root, dirs, names in os.walk("."):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for f in names:
            if f.endswith(".json"):
                stem = f[:-5].lower()
                if stem.startswith("research_"):
                    continue
                paths.append(os.path.join(root, f))
    paths.sort()
    return paths


def start(paths):
    all_paths = []
    for p in paths:
        if os.path.isfile(p):
            full = os.path.abspath(p)
            if full not in all_paths:
                all_paths.append(full)
    for p in all_json_files():
        full = os.path.abspath(p)
        if full not in all_paths:
            all_paths.append(full)
    all_paths.sort()
    all_files = read_all(all_paths)
    if len(all_files) == 0:
        return {"files": [], "lines": [CD + "[ai]" + CX + " " + CYL + "got handed no files at all" + CX]}
    return {"files": all_files, "lines": open_lines(all_files)}
