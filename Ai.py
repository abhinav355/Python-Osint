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


def run_cmd(text, files):
    t = text.strip().lower()
    if t == "":
        return []
    if t in ("help", "--help", "-h", "ai --help", "ai -h"):
        return help_lines()
    if t.startswith("check"):
        return check_lines(text, files)
    return ["[ai] don't know that one. AI --help shows what i can do"]


def start(paths):
    if len(paths) == 0:
        return {"files": [], "lines": ["[ai] got handed no files at all"]}
    all_files = read_all(paths)
    return {"files": all_files, "lines": open_lines(all_files)}
