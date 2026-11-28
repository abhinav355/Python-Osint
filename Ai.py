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


def make_plan(files):
    plan = []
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
        plan.append({"num": num, "name": f["name"], "note": note})
        num = num + 1
    return plan


def ready_only(files):
    ready = []
    for f in files:
        if f["ok"]:
            ready.append(f)
    return ready


def start(paths):
    if len(paths) == 0:
        return {"files": [], "plan": [], "ready": []}
    all_files = read_all(paths)
    plan = make_plan(all_files)
    ready = ready_only(all_files)
    return {"files": all_files, "plan": plan, "ready": ready}
