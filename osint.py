import sys, os, json, time, random, re, datetime, hashlib

try:
    import requests
except:
    requests = None

R = "\033[0m"; C = "\033[96m"; G = "\033[92m"; Y = "\033[93m"
B = "\033[94m"; D = "\033[90m"; RD = "\033[91m"
HC = "\033[1;95m"; GB = "\033[1;92m"; W = "\033[97m"
HR = "\033[38;5;98m"

UA = "Mozilla/5.0 (X11; Linux x86_64; rv:120.0) Gecko/20100101 Firefox/120.0"
HDRS = {"User-Agent": UA}

TAGLINES = ["answer what you know, skip the rest", "blanks are fine", "you type, i do the running"]
WAITLINES = ["running the plan...", "knocking on doors...", "this part takes a bit..."]
EMPTYLINES = ["nothing came back, happens sometimes", "quiet run, nothing stuck"]
ASKSTYLE = ["short answers are fine, blank skips the question", "one answer per line, blank = skip"]

QUESTIONS = [
    ("name", "full name", "their full name? first and last helps", "like: john smith"),
    ("age", "age or year", "how old are they, or birth year?", "like: 27 or 1998"),
    ("city", "city / country", "where they live or lived?", "like: leeds, uk"),
    ("usernames", "usernames", "usernames or handles you remember, comma apart", "like: jsmith, goldfish99"),
    ("emails", "emails", "email addresses, comma apart", "like: jsmith@gmail.com, j98@outlook.com"),
    ("phones", "phone numbers", "phone numbers, comma apart", "like: +447700900123"),
    ("sites", "sites", "sites you know they were on, comma apart", "like: github, steam, instagram"),
    ("words", "keywords", "nicknames, bands, games, anything tied to them?", "like: chess, minecraft"),
    ("notes", "anything else", "anything else worth searching? one free line", "plain words is fine"),
]

SITESET = [
    ("github", "https://github.com/{}"), ("gitlab", "https://gitlab.com/{}"), ("dev.to", "https://dev.to/{}"),
    ("medium", "https://medium.com/@{}"), ("reddit", "https://www.reddit.com/user/{}"), ("twitter", "https://twitter.com/{}"),
    ("instagram", "https://www.instagram.com/{}"), ("facebook", "https://www.facebook.com/{}"), ("tiktok", "https://www.tiktok.com/@{}"),
    ("youtube", "https://www.youtube.com/@{}"), ("twitch", "https://www.twitch.tv/{}"), ("telegram", "https://t.me/{}"),
    ("steam", "https://steamcommunity.com/id/{}"), ("chess", "https://www.chess.com/member/{}"), ("lichess", "https://lichess.org/@/{}"),
    ("soundcloud", "https://soundcloud.com/{}"), ("spotify", "https://open.spotify.com/user/{}"), ("letterboxd", "https://letterboxd.com/{}"),
    ("myanimelist", "https://myanimelist.net/profile/{}"), ("goodreads", "https://www.goodreads.com/{}"), ("pinterest", "https://www.pinterest.com/{}"),
    ("tumblr", "https://{}.tumblr.com"), ("imgur", "https://imgur.com/user/{}"), ("linktree", "https://linktr.ee/{}"),
    ("about.me", "https://about.me/{}"), ("keybase", "https://keybase.io/{}"), ("dockerhub", "https://hub.docker.com/u/{}"),
    ("pypi", "https://pypi.org/user/{}"), ("kaggle", "https://www.kaggle.com/{}"), ("deviantart", "https://www.deviantart.com/{}"),
    ("huggingface", "https://huggingface.co/{}"), ("mastodon", "https://mastodon.social/@{}"),
]

FREEPROV = ["gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "live.com", "proton.me", "protonmail.com", "icloud.com", "aol.com", "gmx.com", "yandex.com", "zoho.com"]
DISPOSABLE = ["mailinator.com", "10minutemail.com", "guerrillamail.com", "tempmail.com", "temp-mail.org", "yopmail.com", "trashmail.com", "getnada.com", "grr.la"]

CCODES = {
    "1": "usa or canada", "7": "russia or kazakhstan", "20": "egypt", "27": "south africa", "30": "greece", "31": "netherlands",
    "32": "belgium", "33": "france", "34": "spain", "39": "italy", "40": "romania", "41": "switzerland", "44": "uk", "45": "denmark",
    "46": "sweden", "47": "norway", "48": "poland", "49": "germany", "51": "peru", "52": "mexico", "53": "cuba", "54": "argentina",
    "55": "brazil", "56": "chile", "57": "colombia", "58": "venezuela", "61": "australia", "62": "indonesia", "63": "philippines",
    "64": "new zealand", "65": "singapore", "66": "thailand", "81": "japan", "82": "south korea", "84": "vietnam", "86": "china",
    "90": "turkey", "91": "india", "92": "pakistan", "93": "afghanistan", "94": "sri lanka", "98": "iran", "212": "morocco",
    "216": "tunisia", "233": "ghana", "234": "nigeria", "254": "kenya", "256": "uganda", "351": "portugal", "353": "ireland",
    "358": "finland", "380": "ukraine", "420": "czech republic", "506": "costa rica", "591": "bolivia", "598": "uruguay",
    "852": "hong kong", "880": "bangladesh", "961": "lebanon", "962": "jordan", "964": "iraq", "966": "saudi arabia",
    "971": "uae", "972": "israel", "977": "nepal", "995": "georgia", "998": "uzbekistan",
}

NUMLINKS = [("whatsapp", "https://wa.me/{}"), ("truecaller", "https://www.truecaller.com/search/global/{}"), ("google it", "https://www.google.com/search?q=%22{}%22")]
MAILDOORS = [("have i been pwned", "https://haveibeenpwned.com/account/{a}"), ("epieos", "https://epieos.com/?q={a}"), ("pastebin dork", "https://www.google.com/search?q=%22{a}%22+site%3Apastebin.com")]

DORKBITS = [("pastebin", "{u} site:pastebin.com"), ("linkedin", "{u} site:linkedin.com"),
            ("social", "{u} (site:twitter.com OR site:reddit.com OR site:instagram.com)"), ("docs", "{u} (filetype:pdf OR filetype:doc OR filetype:xls)")]

NAMEPAL = ["\033[38;5;39m", "\033[38;5;51m", "\033[38;5;87m", "\033[38;5;99m", "\033[38;5;176m", "\033[38;5;205m"]

def sect(t):
    left = " " + t + " "
    print("\n" + HR + "--" + HC + left + HR + ("-" * max(4, 56 - len(left) - 2)) + R)

def kv(k, v, w=12):
    print("  " + D + k.ljust(w) + R + " " + str(v))

def tag(kind):
    return {"ok": GB + "[+]" + R, "meh": Y + "[~]" + R,
            "info": C + "[i]" + R, "warn": Y + "[!]" + R, "hmm": D + "[?]" + R}[kind]

def pick(items):
    return random.choice(items)

def digits(s):
    return "".join(ch for ch in s if ch.isdigit())

def squash(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())

def qurl(q):
    q = q.replace("%", "%25").replace('"', "%22").replace(":", "%3A")
    return q.replace("(", "%28").replace(")", "%29").replace(" ", "+")

def geturl(u, t=8):
    if requests == None:
        return None
    try:
        return requests.get(u, headers=HDRS, timeout=t)
    except:
        return None

def json_get(u, t=8):
    r = geturl(u, t)
    if r == None or r.status_code != 200:
        return None
    try:
        return json.loads(r.text)
    except:
        return None

def strip_tags(s):
    out = re.sub(r"<[^>]*>", "", s)
    out = out.replace("&amp;", "&").replace("&quot;", '"').replace("&#39;", "'").replace("&nbsp;", " ")
    return " ".join(out.split())

def page_title(htm):
    a = htm.find("<title")
    if a == -1:
        return ""
    b = htm.find("</title>", a)
    gt = htm.find(">", a)
    return strip_tags(htm[gt + 1:b])[:90] if b != -1 and gt != -1 else ""

def fixlink(u):
    if "uddg=" in u:
        u = u.split("uddg=")[1].split("&")[0].replace("%3A", ":").replace("%2F", "/").replace("%3F", "?").replace("%3D", "=").replace("%26", "&")
    return ("https:" + u if u.startswith("//") else u).replace("&amp;", "&")

def grab(p):
    a = p.find('href="')
    b = p.find('"', a + 6)
    c = p.find(">", b)
    d = p.find("</a>", c)
    if a == -1 or b == -1 or c == -1 or d == -1:
        return None
    return (strip_tags(p[c + 1:d]), p[a + 6:b])

def ddg_results(r):
    snips = []
    for p in r.text.split('class="result__snippet"')[1:]:
        c = p.find(">")
        d = p.find("</a>")
        if d == -1:
            d = p.find("</td>")
        if c != -1 and d != -1:
            snips.append(strip_tags(p[c + 1:d])[:260])
    got = []
    for i, p in enumerate(r.text.split('class="result__a"')[1:]):
        g = grab(p)
        if g == None or g[0] == "":
            continue
        got.append([g[0][:120], fixlink(g[1]), snips[i] if i < len(snips) else ""])
        if len(got) == 10:
            break
    return got

def bing_results(r):
    got = []
    for p in r.text.split('<li class="b_algo"')[1:]:
        h2 = p.find("<h2")
        if h2 == -1:
            continue
        g = grab(p[h2:h2 + 1200])
        if g == None or g[0] == "":
            continue
        pe = p.find("<p", p.find("</a>"))
        desc = ""
        if pe != -1 and p.find("</p>", pe) != -1:
            desc = strip_tags(p[p.find(">", pe) + 1:p.find("</p>", pe)])[:260]
        got.append([g[0][:120], g[1].replace("&amp;", "&"), desc])
        if len(got) == 10:
            break
    return got

def ddg_lookup(q):
    r = geturl("https://html.duckduckgo.com/html/?q=" + q.replace(" ", "+"), 12)
    got = ddg_results(r) if r != None and r.status_code == 200 else []
    if len(got) > 0:
        return got
    r = geturl("https://www.bing.com/search?q=" + q.replace(" ", "+") + "&count=15", 12)
    return bing_results(r) if r != None and r.status_code == 200 else []

def pbar(done, total, width=24):
    total = max(total, 1)
    filled = min(max(int(round(width * done / total)), 0), width)
    pct = str(int(100 * done / total)).rjust(3)
    return G + "*" * filled + D + "*" * (width - filled) + R + D + " " + pct + "% * " + str(done) + "/" + str(total) + R

def answer_list(a, key):
    return [b.strip() for b in a.get(key, "").split(",") if b.strip() != ""]

def birth_years(a):
    years = []
    raw = a.get("age", "").strip()
    if raw == "":
        return years
    d = digits(raw)
    yr = datetime.datetime.now().year
    if len(d) == 4:
        years.append(d)
    elif len(d) == 2 and len(raw.replace(" ", "")) == 2:
        years += ["19" + d, "20" + d, str(yr - int(d)), str(yr - int(d) - 1)]
    elif 1 <= len(d) <= 3:
        years += [str(yr - int(d)), str(yr - int(d) - 1)]
    return list(dict.fromkeys(years))

def shapes_for(a):
    forms = []
    words = a.get("name", "").strip().lower().split()
    usernames = [h.lower() for h in answer_list(a, "usernames")]
    base = ""
    if len(words) >= 2:
        f, l = words[0], words[-1]
        base = f + l
        forms += [f + l, f + "." + l, f + "_" + l, f + "-" + l, l + f, f[0] + l, f + l[:1]]
    elif len(words) == 1:
        base = squash(words[0])
        forms += [base, base + "_", "_" + base, "the" + base]
    elif len(usernames) > 0:
        base = usernames[0]
    forms += usernames
    for w in answer_list(a, "words"):
        sw = squash(w)
        if len(sw) >= 3:
            forms.append(sw)
    for y in birth_years(a):
        if base != "":
            forms += [base + y, base + y[-2:]]
    return list(dict.fromkeys(f for f in forms if f != ""))[:14]

def pick_sites(a):
    want = [s.lower() for s in answer_list(a, "sites")]
    pool = [s for s in SITESET if s[0] in want]
    return pool if len(want) > 0 and len(pool) > 0 else SITESET[:30]

def best_handles(a):
    handles = [h.lower() for h in answer_list(a, "usernames")]
    return (handles + [s for s in shapes_for(a) if s not in handles])[:3]

def ask_questions():
    sect("questions")
    print("  " + D + pick(ASKSTYLE) + R)
    print()
    answers = {}
    n = 0
    for key, label, prompt, hint in QUESTIONS:
        n = n + 1
        try:
            a = input("  " + HC + str(n) + "/" + str(len(QUESTIONS)) + " " + W + prompt + R + D + "  (" + hint + ")\n   > " + R).strip()
        except EOFError:
            print()
            a = ""
        except KeyboardInterrupt:
            print()
            try:
                b = input("  " + Y + "stop the whole thing? enter = yes, n = keep going: " + R).strip().lower()
            except (EOFError, KeyboardInterrupt):
                print()
                b = "y"
            if not b.startswith("n"):
                return None
            a = ""
        if a.lower() in ("skip", "-", "none"):
            a = ""
        if a != "" and ((key == "emails" and "@" not in a) or (key == "phones" and len(digits(a)) < 7)):
            print("   " + tag("warn") + " " + D + "that doesnt look like a " + key + " but keeping it anyway" + R)
        answers[key] = a
    print()
    return answers

def show_summary(a):
    sect("your answers")
    given = 0
    for key, label, prompt, hint in QUESTIONS:
        v = a.get(key, "")
        if v != "":
            given = given + 1
        kv(label, (W + v + R) if v != "" else (D + "skipped" + R))
    print()
    if given == 0:
        print(" " + tag("meh") + " you skipped everything, nothing to run")
    else:
        print(" " + D + str(given) + " of " + str(len(QUESTIONS)) + " answered" + R)
    print()

def build_plan(a):
    steps = []
    hasname = a.get("name", "").strip() != ""
    hascity = a.get("city", "").strip() != ""
    emails = answer_list(a, "emails")
    phones = answer_list(a, "phones")
    words = answer_list(a, "words")
    shapes = shapes_for(a)
    steps.append(["recall", "check the lab file for older runs on this one"])
    if hasname or len(answer_list(a, "usernames")) > 0:
        steps.append(["read", "read the answers, guess birth years"])
    if len(shapes) > 0:
        steps.append(["shapes", "make " + str(len(shapes)) + " handle versions to try"])
    if requests != None and len(shapes) > 0:
        steps.append(["sweep", "check " + str(len(pick_sites(a)) * len(best_handles(a))) + " profiles on the big sites"])
    if requests != None and len(best_handles(a)) > 0:
        steps.append(["deep", "pull github, reddit, keybase and mastodon records for the handles"])
    if len(emails) > 0:
        steps.append(["mails", "break down the emails, check gravatar"])
    if len(phones) > 0:
        steps.append(["phone", "read the numbers and country codes"])
    if requests != None and (hasname or len(words) > 0 or hascity):
        steps.append(["web", "web search for name, city and keywords"])
        steps.append(["dorks", "run the google dorks"])
    return steps

def show_plan(plan):
    sect("plan")
    n = 1
    for s in plan:
        print("  " + C + str(n) + "." + R + " " + W + s[0] + R + D + " - " + s[1] + R)
        n = n + 1
    print()
    if requests == None:
        print(" " + tag("warn") + " no requests lib so the net steps are off. " + C + "pip install requests" + R + D + " to turn them on" + R)
        print()
    print(" " + D + "it runs on its own from here. ctrl-c skips the step you're on, the rest keeps going\n" + R)

def new_results():
    return {"notes": [], "shapes": [], "site_hits": [], "emails": [], "phones": [],
            "web": [], "dorks": [], "counts": {}, "steps_done": [], "years": [], "handles": [],
            "deep": [], "recall": []}

def step_read(a, res):
    name = a.get("name", "").strip()
    if name != "":
        w = name.split()
        if len(w) == 1:
            res["notes"].append("one word name, could be a handle")
            print("  one word -> reads more like a handle than a name")
        else:
            res["notes"].append(str(len(w)) + " words, looks like a real name")
            print("  " + str(len(w)) + " words -> looks like a real name")
        if digits(name) != "":
            res["notes"].append("digits inside the name, maybe a birth year in there")
            print("  digits in the name -> maybe a birth year tucked in")
    years = birth_years(a)
    if len(years) > 0:
        res["years"] = years
        print("  birth year guess: " + G + ", ".join(years) + R + D + " (used as handle suffixes)" + R)
    if a.get("city", "").strip() != "":
        res["notes"].append("location: " + a.get("city", "").strip())
        print("  location noted, goes into the web searches")
    for k2, word2 in (("emails", "email(s)"), ("phones", "number(s)")):
        if len(answer_list(a, k2)) > 0:
            res["notes"].append(str(len(answer_list(a, k2))) + " " + word2 + " to check")
    print("  notes made: " + str(len(res["notes"])))

def step_shapes(a, res):
    res["shapes"] = shapes_for(a)
    print("  " + str(len(res["shapes"])) + " handle versions to try:")
    line = "   "
    for s in res["shapes"]:
        line = line + G + s + R + D + "  " + R
        if len(line) > 68:
            print(line)
            line = "   "
    if line.strip() != "":
        print(line)
    res["counts"]["shapes"] = len(res["shapes"])
    res["handles"] = best_handles(a)
    print("  sweep will use: " + C + ", ".join(res["handles"]) + R)

BADTITLES = ("not found", "doesn't exist", "page not found", "content not available", "error", "oops")

def classify(ttl, words):
    low = ttl.lower()
    if any(x in low for x in BADTITLES):
        return "miss"
    return "hit" if any(w in low for w in words) else "maybe"

def show_hit(name, url, ttl):
    print("\r" + " " * 60)
    print("  " + tag("ok") + " " + HC + name + R + " " + B + url + R + ("\n      " + D + ttl + R if ttl != "" else ""))

def step_sweep(a, res):
    handles = res["handles"]
    pool = pick_sites(a)
    total = len(pool) * len(handles)
    print("  " + D + pick(WAITLINES) + R + D + " (" + str(total) + " checks, this is the slow one)" + R)
    found = 0
    done = 0
    maybe = 0
    for h in handles:
        words = [w for w in re.split(r"[^a-z0-9]+", h) if len(w) >= 3]
        words = words + [w for w in a.get("name", "").lower().split() if len(w) >= 3]
        for s in pool:
            done = done + 1
            url = s[1].format(h)
            r = geturl(url, 6)
            code = r.status_code if r != None else 0
            sys.stdout.write("\r  " + pbar(done, total) + "   ")
            sys.stdout.flush()
            if code == 200:
                ttl = page_title(r.text)
                kind = classify(ttl, words)
                if kind == "hit":
                    res["site_hits"].append([s[0], url, ttl])
                    found = found + 1
                    show_hit(s[0], url, ttl)
                elif kind == "maybe":
                    res["site_hits"].append([s[0], url, ttl + " (generic title, maybe)"])
                    maybe = maybe + 1
            time.sleep(random.randint(2, 5) / 10)
    print("\r" + " " * 60 + "\r  " + pbar(done, total))
    print()
    res["counts"]["sites"] = found
    res["counts"]["maybe"] = maybe
    if found == 0 and maybe == 0:
        print("  " + tag("warn") + " " + pick(EMPTYLINES))
    elif found == 0:
        print("  " + tag("meh") + " no solid hits, but " + str(maybe) + " pages came back with generic titles, worth opening by hand")
    else:
        print("  " + tag("ok") + " " + str(found) + " live profiles found" + (", " + str(maybe) + " more just generic titles" if maybe > 0 else ""))
    print()

def step_mails(a, res):
    addrs = [x.strip().lower() for x in answer_list(a, "emails")]
    for addr in addrs:
        if "@" not in addr:
            print("  " + tag("hmm") + " " + D + addr + " has no @ in it, skipped" + R)
            continue
        local, dom = addr.split("@", 1)
        if dom in DISPOSABLE:
            kind = "throwaway"
            note = Y + "burner mail" + R + D + ", dont expect much history on it" + R
        elif dom in FREEPROV:
            kind = "free mail"
            note = D + "big provider, says nothing on its own" + R
        else:
            kind = "own domain"
            note = C + "own domain" + R + D + ", company or school or personal, worth a look" + R
        grav = False
        prof = None
        if requests != None and local != "" and dom != "":
            h = hashlib.md5(addr.encode("utf-8")).hexdigest()
            r = geturl("https://www.gravatar.com/avatar/" + h + "?d=404&s=80", 8)
            grav = r != None and r.status_code == 200
            if grav:
                d = json_get("https://www.gravatar.com/" + h + ".json")
                if d != None and len(d.get("entry", [])) > 0:
                    prof = d["entry"][0]
        res["emails"].append({"addr": addr, "kind": kind, "gravatar": grav, "profile": (prof or {})})
        print("  " + tag("info") + " " + B + addr + R + D + " " + kind + R + ("  " + GB + "gravatar exists" + R if grav else ""))
        print("      " + D + note + R)
        if prof != None:
            print("      " + GB + "gravatar profile: " + str(prof.get("displayName") or "?") + R + D + ("  in " + str(prof.get("currentLocation")) if prof.get("currentLocation") else "") + R)
            accs = prof.get("accounts") or []
            if len(accs) > 0:
                print("      " + D + "linked there: " + ", ".join(str(x.get("shortname") or x.get("domain")) for x in accs[:6]) + R)
        for label, tpl in MAILDOORS[:2]:
            print("      " + C + label.ljust(20) + R + " " + B + tpl.replace("{a}", qurl(addr).replace("+", "%20")) + R)
    res["counts"]["emails"] = len(res["emails"])
    print("  emails read: " + str(len(res["emails"])) + " of " + str(len(addrs)))

def step_phone(a, res):
    nums = answer_list(a, "phones")
    for raw in nums:
        num = digits(raw)
        if len(num) < 7:
            print("  " + tag("hmm") + " " + D + raw + " is too short for a number, skipped" + R)
            continue
        cc = ""
        for ln in (3, 2, 1):
            if num[:ln] in CCODES:
                cc = num[:ln]
                break
        country = CCODES.get(cc, "unknown code")
        restn = num[len(cc):] if cc != "" else num
        pretty = ("+" + cc + " ") if cc != "" else ""
        for i in range(0, len(restn), 3):
            pretty = pretty + restn[i:i + 3] + " "
        res["phones"].append({"number": "+" + num, "country": country, "digits": len(num)})
        print("  " + tag("info") + " " + B + "+" + num + R + D + " " + country + (" (+" + cc + ")" if cc != "" else "") + ", " + str(len(num)) + " digits" + R)
        for label, tpl in NUMLINKS[:2]:
            link = tpl.format(num) if label == "whatsapp" else tpl.format("%2B" + num)
            print("      " + C + label.ljust(12) + R + " " + B + link + R)
    res["counts"]["phones"] = len(res["phones"])
    print("  numbers read: " + str(len(res["phones"])) + " of " + str(len(nums)))

def web_words(a):
    words = []
    name = a.get("name", "").strip()
    city = a.get("city", "").strip()
    if name != "":
        words.append('"' + name + '" "' + city + '"' if city else '"' + name + '"')
        if city != "":
            words.append('"' + name.split()[0] + " " + city + '"')
    elif city != "":
        words.append('"' + city + '"')
    for w in answer_list(a, "words"):
        words.append('"' + w + '"')
    return list(dict.fromkeys(words))[:5]

def step_web(a, res):
    queries = web_words(a)
    print("  " + D + "searching for: " + R + C + " * ".join(q.strip('"') for q in queries[:3]) + R)
    gotn = 0
    for q in queries:
        for r in ddg_lookup(q):
            res["web"].append([r[0], r[1], r[2], q])
            gotn = gotn + 1
        time.sleep(random.randint(3, 6) / 10)
    res["counts"]["web"] = gotn
    if gotn == 0:
        print("  " + tag("warn") + " nothing came back")
    else:
        print("  " + tag("ok") + " " + str(gotn) + " links found, top ones:")
        for shown, r in enumerate(res["web"][:6]):
            print("    " + G + str(shown + 1) + "." + R + " " + W + r[0][:70] + R)
            print("      " + B + r[1][:90] + R)

def step_dorks(a, res):
    base = ""
    if a.get("name", "").strip() != "":
        base = a.get("name", "").strip()
    elif len(res["shapes"]) > 0:
        base = res["shapes"][0]
    elif len(answer_list(a, "words")) > 0:
        base = answer_list(a, "words")[0]
    if base == "":
        print("  " + tag("hmm") + " nothing to dork on, skipped")
        return
    print("  " + D + "dorks on:" + R + " " + W + base + R)
    for label, tpl in DORKBITS:
        query = tpl.replace("{u}", '"' + base + '"')
        link = "https://www.google.com/search?q=" + qurl(query)
        res["dorks"].append([label, query, link])
        print("    " + C + label.ljust(12) + R + " " + B + link[:96] + R)
    fetchn = 0
    for label, tpl in DORKBITS[:2]:
        got = ddg_lookup(tpl.replace("{u}", '"' + base + '"'))
        for r in got:
            res["web"].append([r[0], r[1], r[2], "dork: " + label])
            fetchn = fetchn + 1
        time.sleep(random.randint(3, 6) / 10)
    res["counts"]["dorks"] = fetchn
    print("  links fetched from the dorks: " + str(fetchn))

LABFILE = "easy_lab.json"

def lab_load():
    try:
        f = open(LABFILE, "r", encoding="utf-8")
        data = json.load(f)
        f.close()
        return data if isinstance(data, list) else []
    except:
        return []

def lab_save(rec):
    lab = [x for x in lab_load() if x.get("target") != rec.get("target")]
    lab.append(rec)
    try:
        f = open(LABFILE, "w", encoding="utf-8")
        json.dump(lab[-50:], f, indent=2, ensure_ascii=False)
        f.close()
        print(" " + tag("ok") + " lab file updated: " + C + LABFILE + R + D + " (" + str(min(len(lab), 50)) + " targets kept for later runs)" + R)
    except:
        pass

def step_recall(a, res):
    lab = lab_load()
    name = a.get("name", "").strip().lower()
    emails = [e.lower() for e in answer_list(a, "emails")]
    handles = [h.lower() for h in answer_list(a, "usernames")]
    known = []
    for rec in lab:
        t = str(rec.get("target", "")).lower()
        match = (name != "" and (name in t or t in name))
        if not match and len(handles) > 0:
            match = any(h in [x.lower() for x in rec.get("handles", [])] for h in handles)
        if not match and len(emails) > 0:
            match = any(e in [x.lower() for x in rec.get("emails", [])] for e in emails)
        if match:
            known.append(rec)
    if len(known) == 0:
        print("  " + D + "no older runs on this one, lab file holds " + str(len(lab)) + " target(s)" + R)
        return
    print("  " + tag("ok") + " " + str(len(known)) + " older run(s) on this target, pulling them up:")
    for rec in known[:5]:
        print("    " + C + str(rec.get("when", "?")) + R + "  " + W + str(rec.get("target", "?")) + R)
        if len(rec.get("handles", [])) > 0:
            print("      " + D + "handles: " + ", ".join(str(x) for x in rec["handles"][:4]) + R)
        if len(rec.get("emails", [])) > 0:
            print("      " + D + "emails: " + ", ".join(str(x) for x in rec["emails"][:2]) + R)
        if len(rec.get("sites", [])) > 0:
            print("      " + D + "sites found: " + ", ".join(str(x) for x in rec["sites"][:5]) + R)
    res["recall"] = known
    res["notes"].append(str(len(known)) + " older lab runs matched this target")
    print()

def step_deep(a, res):
    handles = res["handles"]
    if len(handles) == 0:
        print("  " + D + "no handles to ask about, skipped" + R)
        return
    print("  " + D + "asking the json apis about: " + R + C + ", ".join(handles) + R)
    hits = 0
    for h in handles:
        d = json_get("https://api.github.com/users/" + h)
        if d != None and d.get("message") == None:
            rec = {"site": "github", "handle": h, "name": d.get("name"), "loc": d.get("location"),
                   "blog": d.get("blog"), "mail": d.get("email"), "repos": d.get("public_repos"),
                   "followers": d.get("followers"), "since": str(d.get("created_at", ""))[:10]}
            res["deep"].append(rec)
            hits = hits + 1
            print("  " + tag("ok") + " github " + W + h + R + D + "  repos " + str(d.get("public_repos")) + ", since " + rec["since"] + ", followers " + str(d.get("followers")) + R)
            if d.get("name"):
                print("      " + D + "name: " + str(d["name"]) + R)
            if d.get("location"):
                print("      " + D + "location: " + str(d["location"]) + R)
            if d.get("blog"):
                print("      " + D + "blog: " + str(d["blog"]) + R)
            if d.get("email"):
                print("      " + GB + "email: " + str(d["email"]) + R)
        time.sleep(random.randint(3, 6) / 10)
        d = json_get("https://www.reddit.com/user/" + h + "/about.json")
        if d != None and (d.get("data") or {}).get("id"):
            data = d["data"]
            rec = {"site": "reddit", "handle": h, "karma": data.get("total_karma"),
                   "verified": data.get("verified"), "since": str(data.get("created_utc", ""))}
            res["deep"].append(rec)
            hits = hits + 1
            print("  " + tag("ok") + " reddit " + W + h + R + D + "  karma " + str(data.get("total_karma")) + R)
        time.sleep(random.randint(3, 6) / 10)
        d = json_get("https://keybase.io/_/api/1.0/user/lookup.json?username=" + h + "&fields=profile,proofs_summary")
        if d != None and d.get("them") != None:
            them = d["them"]
            proofs = (them.get("proofs_summary") or {}).get("all", [])
            rec = {"site": "keybase", "handle": h, "name": (them.get("profile") or {}).get("full_name"),
                   "proofs": [str(p.get("proof_type", "")) + ":" + str(p.get("name", "")) for p in proofs[:6]]}
            res["deep"].append(rec)
            hits = hits + 1
            print("  " + tag("ok") + " keybase " + W + h + R + D + "  proofs " + str(len(proofs)) + R)
            if len(proofs) > 0:
                print("      " + D + ", ".join(str(p.get("proof_type", "")) + " " + str(p.get("name", "")) for p in proofs[:4]) + R)
        time.sleep(random.randint(3, 6) / 10)
        d = json_get("https://mastodon.social/api/v1/accounts/lookup?acct=" + h)
        if d != None and d.get("id"):
            rec = {"site": "mastodon", "handle": h, "name": d.get("display_name"),
                   "since": str(d.get("created_at", ""))[:10], "posts": d.get("statuses_count")}
            res["deep"].append(rec)
            hits = hits + 1
            print("  " + tag("ok") + " mastodon " + W + h + R + D + "  " + str(d.get("display_name") or "?") + ", since " + str(d.get("created_at", ""))[:10] + R)
        time.sleep(random.randint(3, 6) / 10)
    res["counts"]["deep"] = hits
    if hits == 0:
        print("  " + tag("warn") + " none of the apis knew these handles")
    else:
        print("  " + tag("ok") + " " + str(hits) + " api record(s) pulled, saved for the report")
    print()

STEPS = {"recall": step_recall, "read": step_read, "shapes": step_shapes, "sweep": step_sweep,
         "deep": step_deep, "mails": step_mails, "phone": step_phone, "web": step_web, "dorks": step_dorks}

def end_chart(res):
    sect("results")
    counts = res["counts"]
    total = sum(counts.values())
    if total == 0:
        print("  " + D + "everything came back empty this run" + R)
    else:
        biggest = max(max(counts.values()), 1)
        for k in counts:
            fill = int(round(24 * counts[k] / biggest))
            col = pick(NAMEPAL)
            print("  " + col + k.ljust(8) + R + " " + col + ("*" * fill) + R + D + ("*" * (24 - fill)) + R + " " + str(counts[k]))
    print("  " + D + "total: " + R + W + str(len(res["site_hits"])) + R + D + " profiles, " + W + str(len(res["web"])) + R + D + " links, " + W + str(len(res["deep"])) + R + D + " api records, " + W + str(len(res["notes"])) + R + D + " notes" + R)
    print()

def safe_name(s):
    return (re.sub(r"[^a-z0-9]", "_", s.lower()).strip("_")[:24]) or "target"

def target_of(a, res):
    cands = [a.get("name", "").strip(), (res["handles"][0] if res["handles"] else ""),
             (answer_list(a, "emails")[0].split("@")[0] if answer_list(a, "emails") else "")]
    return next((x for x in cands if x != ""), "target")

def save_all(payload):
    files = []
    stamp = str(datetime.datetime.now())[:16]
    aname, rname = "easy_answers.json", "easy_osint_" + safe_name(payload.get("target", "target")) + ".json"
    payload["files"] = [aname, rname]
    payload["when"] = stamp
    try:
        f = open(aname, "w", encoding="utf-8")
        json.dump({"when": stamp, "target": payload["target"], "answers": payload["answers"]}, f, indent=2, ensure_ascii=False)
        f.close()
        files.append(aname)
    except:
        print(" " + RD + "couldnt write " + aname + ", folder read only?" + R)
    try:
        f = open(rname, "w", encoding="utf-8")
        json.dump(payload, f, indent=2, ensure_ascii=False)
        f.close()
        files.append(rname)
        print(" " + tag("ok") + " saved " + C + rname + R + D + " (ai mode reads this one) and " + C + aname + R)
    except:
        print(" " + RD + "couldnt write " + rname + ", the run happened but the file didnt" + R)
    lab_save({"when": stamp, "target": payload.get("target", "target"),
              "handles": list(dict.fromkeys(answer_list(payload["answers"], "usernames") + payload.get("shapes", [])[:3])),
              "emails": answer_list(payload["answers"], "emails"),
              "phones": answer_list(payload["answers"], "phones"),
              "sites": [s[0] for s in payload.get("site_hits", [])],
              "files": payload.get("files", [])})
    return files

def ai_handoff(files):
    if len(files) < 2:
        return
    print()
    try:
        b = input(" " + D + "run ai mode on them now? enter = yes, n = no: " + R).strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        b = "n"
    if b.startswith("n"):
        print(" " + D + "ok, they're saved in this folder, the " + C + "ai" + R + D + " command can read them later" + R)
        print()
        return
    mod = None
    try:
        import importlib.util
        exact = os.path.join(os.path.dirname(os.path.abspath(__file__)), "AI.py")
        spec = importlib.util.spec_from_file_location("AI", exact)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception:
        mod = None
    if mod != None and hasattr(mod, "run_mode"):
        try:
            mod.run_mode(files)
        except KeyboardInterrupt:
            print("\n " + D + "ai mode closed" + R)
        except Exception as e:
            print(" " + RD + "ai mode failed: " + R + str(e))
            print(" " + D + "files are saved anyway, the " + C + "ai" + R + D + " command can read them" + R)
    else:
        print(" " + Y + "AI.py not found" + R + D + ", files are saved though, the " + C + "ai" + R + D + " command reads them later" + R)
    print()

def run_wizard():
    sect("easy mode")
    print(" " + D + pick(TAGLINES) + R)
    print()
    answers = ask_questions()
    if answers is None:
        print(" " + D + "closed, nothing ran" + R)
        print()
        return None
    show_summary(answers)
    if all(v == "" for v in answers.values()):
        return None
    plan = build_plan(answers)
    if len(plan) == 0:
        print(" " + tag("meh") + " not enough to build a plan. give at least a name, username, email, number or some keywords")
        print()
        return None
    show_plan(plan)
    try:
        b = input(" " + D + "enter = run it, n = bail: " + R).strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        b = "n"
    if b.startswith("n"):
        print(" " + D + "bailing, nothing ran or saved" + R)
        print()
        return None
    res = new_results()
    i = 0
    for s in plan:
        i = i + 1
        sect("step " + str(i) + "/" + str(len(plan)) + " * " + s[0])
        try:
            STEPS[s[0]](answers, res)
            res["steps_done"].append(s[0])
        except KeyboardInterrupt:
            print("\n " + Y + "step cut short, the rest keeps going" + R)
            res["steps_done"].append(s[0] + " (cut short)")
        except Exception as e:
            print("\n " + RD + "step failed: " + R + str(e))
            print(" " + D + "skipping it, the rest keeps going" + R)
    end_chart(res)
    payload = {"tool": "osint lab easy mode", "target": target_of(answers, res),
               "answers": answers, "years": res["years"], "plan": [s[0] for s in plan],
               "steps_done": res["steps_done"], "notes": res["notes"], "shapes": res["shapes"],
               "site_hits": res["site_hits"], "emails": res["emails"], "phones": res["phones"],
               "web": res["web"], "dorks": res["dorks"], "counts": res["counts"],
               "deep": res["deep"], "recall": res["recall"]}
    files = save_all(payload)
    print("\n " + D + "steps ran: " + W + ", ".join(res["steps_done"]) + R)
    ai_handoff(files)
    return payload

if os.path.abspath(sys.argv[0]) == os.path.abspath(__file__):
    p = run_wizard()
    if p:
        print(" " + D + "payload returned, " + str(len(json.dumps(p))) + " bytes" + R)
    else:
        print(" " + D + "no payload" + R)
