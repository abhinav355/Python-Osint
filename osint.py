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

TAGLINES = ["answer what you know, skip the rest", "blanks are fine", "you type, i do the running", "the lab file remembers every run"]
WAITLINES = ["running the plan...", "knocking on doors...", "this part takes a bit...", "cross-checking everything..."]
EMPTYLINES = ["nothing came back, happens sometimes", "quiet run, nothing stuck", "cold run, try more usernames next time"]
ASKSTYLE = ["short answers are fine, blank skips the question", "one answer per line, blank = skip", "the org answer unlocks domain lookups, fill it if you know it"]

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
    ("org", "work / school", "company, school or club tied to them? helps with domains and dorks", "like: university of leeds"),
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
    ("huggingface", "https://huggingface.co/{}"), ("mastodon", "https://mastodon.social/@{}"), ("bluesky", "https://bsky.app/profile/{}"), ("vk", "https://vk.com/{}"),
    ("ok", "https://ok.ru/{}"), ("behance", "https://www.behance.net/{}"), ("codewars", "https://www.codewars.com/users/{}"), ("lastfm", "https://www.last.fm/user/{}"),
    ("dribbble", "https://dribbble.com/{}"), ("itch", "https://{}.itch.io"), ("xing", "https://www.xing.com/profile/{}"), ("flickr", "https://www.flickr.com/people/{}"),
    ("500px", "https://500px.com/p/{}"), ("unsplash", "https://unsplash.com/@{}"), ("wattpad", "https://www.wattpad.com/user/{}"), ("substack", "https://{}.substack.com"),
    ("buymeacoffee", "https://buymeacoffee.com/{}"), ("slideshare", "https://www.slideshare.net/{}"),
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

NUMLINKS = [("whatsapp", "https://wa.me/{}"), ("truecaller", "https://www.truecaller.com/search/global/{}"), ("google it", "https://www.google.com/search?q=%22{}%22"), ("sync me", "https://www.sync.me/search/?number={}"), ("numlookup", "https://www.numlookup.com/?number={}")]
MAILDOORS = [("have i been pwned", "https://haveibeenpwned.com/account/{a}"), ("epieos", "https://epieos.com/?q={a}"), ("pastebin dork", "https://www.google.com/search?q=%22{a}%22+site%3Apastebin.com"), ("google everything", "https://www.google.com/search?q=%22{a}%22"), ("skype or discord", "https://www.google.com/search?q=%22{a}%22+%28skype+OR+discord+OR+slack%29")]

DORKBITS = [("pastebin", "{u} site:pastebin.com"), ("linkedin", "{u} site:linkedin.com"),
            ("social", "{u} (site:twitter.com OR site:reddit.com OR site:instagram.com)"), ("docs", "{u} (filetype:pdf OR filetype:doc OR filetype:xls)"),
            ("forums", "{u} (inurl:forum OR inurl:thread OR inurl:topic)"), ("video", "{u} (site:youtube.com OR site:vimeo.com)"),
            ("news", "{u} (news OR article OR interview OR obituary)"), ("wiki", "{u} (site:wikipedia.org OR site:wikidata.org)"),
            ("resumes", "{u} (cv OR resume OR \"curriculum vitae\")"), ("leaks", "{u} (site:ghostbin.com OR site:controlc.com OR site:paste.ee)")]

PASTEBINS = [("pastebin", "site:pastebin.com"), ("ghostbin", "site:ghostbin.com"), ("controlc", "site:controlc.com"), ("paste.ee", "site:paste.ee"), ("textbin", "site:textbin.xyz")]
PROVSETS = ["gmail.com", "hotmail.com", "outlook.com", "yahoo.com"]
PHONETYPES = {"44": {"7": "uk mobile", "1": "uk landline", "2": "uk landline", "3": "uk landline", "8": "uk freephone or business"},
              "1": {"9": "often toll or voip", "2": "often landline", "3": "often landline", "4": "often landline"},
              "61": {"4": "australia mobile"}, "49": {"15": "germany mobile", "16": "germany mobile", "17": "germany mobile"},
              "33": {"6": "france mobile", "7": "france mobile"}, "34": {"6": "spain mobile", "7": "spain mobile"}}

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

def md5hash(s):
    return hashlib.md5(s.encode("utf-8")).hexdigest()

def meta_of(htm):
    m = re.search(r'<meta[^>]+name="description"[^>]+content="([^"]*)"', htm)
    if m == None:
        m = re.search(r'<meta[^>]+property="og:description"[^>]+content="([^"]*)"', htm)
    if m == None:
        m = re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]*)"', htm)
    return strip_tags(m.group(1))[:120] if m else ""

def relme_of(htm):
    out = []
    for m in re.finditer(r'<a[^>]+href="(https?://[^"]+)"[^>]*>', htm):
        back = htm[max(0, m.start() - 140):m.start()]
        if 'rel="me"' in back or "rel='me'" in back:
            out.append(m.group(1))
    return list(dict.fromkeys(out))[:8]

def emails_in(htm):
    raw = re.findall(r"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}", htm.lower())
    skip = ("example.com", "sentry", "wixpress", "@2x", "@3x", ".png", ".jpg", ".gif", ".webp", ".svg", "domain.com", "email.com")
    return [e for e in dict.fromkeys(raw) if not any(s in e for s in skip)][:8]

def social_in(htm):
    out = []
    for m in re.finditer(r'https?://(?:www\.)?(twitter|x|instagram|facebook|linkedin|tiktok|youtube|github)\.com/[A-Za-z0-9_.\-]{2,40}', htm):
        out.append(m.group(0).rstrip("/"))
    return list(dict.fromkeys(out))[:8]

def registrar_of(d):
    for ent in d.get("entities", []):
        if "registrar" in (ent.get("roles") or []):
            for v in ((ent.get("vcardArray") or [None, []])[1] or []):
                if len(v) > 3 and v[0] == "fn":
                    return str(v[3])
    return ""

def gh_commit_mails(events):
    mails = []
    for e2 in events:
        for cm in ((e2.get("payload") or {}).get("commits") or []):
            em = str(((cm.get("author") or {}).get("email")) or "")
            if em != "" and "noreply" not in em and "users.noreply.github.com" not in em:
                mails.append(em)
    return list(dict.fromkeys(mails))[:8]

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
        forms += [f + l, f + "." + l, f + "_" + l, f + "-" + l, l + f, l + "." + f, f[0] + l, f[0] + "." + l, f + l[:1], f + "_" + l[:1]]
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
    return list(dict.fromkeys(f for f in forms if f != ""))[:16]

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
    hasorg = a.get("org", "").strip() != ""
    emails = answer_list(a, "emails")
    phones = answer_list(a, "phones")
    words = answer_list(a, "words")
    shapes = shapes_for(a)
    handles = best_handles(a)
    owndoms = [e for e in emails if e.split("@", 1)[-1] not in FREEPROV and e.split("@", 1)[-1] not in DISPOSABLE]
    steps.append(["recall", "check the lab file for older runs on this one"])
    if hasname or len(answer_list(a, "usernames")) > 0:
        steps.append(["read", "read the answers, guess birth years"])
    if requests != None and hasname:
        steps.append(["names", "look up the first name in the public name apis"])
    if len(shapes) > 0:
        steps.append(["shapes", "make " + str(len(shapes)) + " handle versions to try"])
    if requests != None and len(shapes) > 0:
        steps.append(["sweep", "check " + str(len(pick_sites(a)) * len(handles)) + " profiles on the big sites"])
    if requests != None and len(handles) > 0:
        steps.append(["deep", "pull github, gitlab, reddit, keybase, mastodon, chess and bluesky records"])
    if requests != None and (hasname or len(handles) > 0 or len(words) > 0):
        steps.append(["mentions", "search reddit and hacker news for talk about them"])
    if requests != None and len(handles) > 0:
        steps.append(["cross", "cross-check the api findings against your answers"])
    if len(emails) > 0:
        steps.append(["mails", "break down the emails, gravatar, avatar, emailrep"])
    if requests != None and len(emails) > 0:
        steps.append(["faces", "reverse image doors for their avatar"])
    if requests != None and hasname and len(a.get("name", "").split()) >= 2:
        steps.append(["mailvars", "guess 32 email spellings and test them against gravatar"])
    if requests != None and (len(owndoms) > 0 or hasorg):
        steps.append(["domains", "rdap the domains, pull the homepages, harvest emails and socials"])
    if len(phones) > 0:
        steps.append(["phone", "read the numbers, country codes and phone dorks"])
    if requests != None and (hasname or len(words) > 0 or hascity):
        steps.append(["web", "web search for name, city and keywords"])
        steps.append(["dorks", "run the " + str(len(DORKBITS)) + " google dorks"])
    if requests != None and (len(handles) > 0 or len(emails) > 0):
        steps.append(["pastes", "dig the paste sites for handles and emails"])
    if requests != None and hasname:
        steps.append(["wiki", "check wikipedia and wikidata for the name"])
    if requests != None and len(handles) > 0:
        steps.append(["wayback", "check the wayback machine for archived profile pages"])
    if requests != None and len(shapes) > len(handles):
        steps.append(["again", "second sweep with the spare handle variants"])
    steps.append(["timeline", "sort every date found into one timeline"])
    steps.append(["report", "write the report, the hits csv and the payload"])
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
            "deep": [], "recall": [], "names": {}, "mentions": [], "domains": [], "mailvars": [],
            "wayback": [], "relme": [], "timeline": [], "extras": [], "avatar": ""}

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
    if a.get("org", "").strip() != "":
        res["notes"].append("org: " + a.get("org", "").strip())
        print("  org noted -> goes into domain guesses and the dorks")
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
                    meta = meta_of(r.text)
                    res["site_hits"].append([s[0], url, ttl, meta])
                    found = found + 1
                    show_hit(s[0], url, ttl)
                    if s[0] in ("github", "mastodon"):
                        mine = relme_of(r.text)
                        if len(mine) > 0:
                            res["relme"] += [(s[0] + "/" + h, x) for x in mine]
                            print("      " + D + "self-declared links: " + ", ".join(mine[:3]) + R)
                    if meta != "":
                        print("      " + D + "page says: " + meta[:80] + R)
                elif kind == "maybe":
                    res["site_hits"].append([s[0], url, ttl + " (generic title, maybe)", ""])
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
            h = md5hash(addr)
            r = geturl("https://www.gravatar.com/avatar/" + h + "?d=404&s=80", 8)
            grav = r != None and r.status_code == 200
            if grav:
                d = json_get("https://www.gravatar.com/" + h + ".json")
                if d != None and len(d.get("entry", [])) > 0:
                    prof = d["entry"][0]
        rep = None
        if requests != None and dom not in DISPOSABLE:
            rep = json_get("https://emailrep.io/" + addr, 8)
            if rep != None and rep.get("status") != None:
                rep = None
        res["emails"].append({"addr": addr, "kind": kind, "gravatar": grav, "profile": (prof or {}), "rep": (rep or {})})
        print("  " + tag("info") + " " + B + addr + R + D + " " + kind + R + ("  " + GB + "gravatar exists" + R if grav else ""))
        print("      " + D + note + R)
        if rep != None and rep.get("reputation"):
            profs2 = ", ".join(str(x) for x in (rep.get("profiles") or [])[:6])
            print("      " + D + "emailrep: " + str(rep.get("reputation")) + " reputation, " + ("suspicious, " if rep.get("suspicious") else "not flagged, ") + str(rep.get("references", 0)) + " references" + (", seen on " + profs2 if profs2 != "" else "") + R)
        xb = None
        if requests != None and dom not in DISPOSABLE:
            xb = json_get("https://api.xposedornot.com/v1/check-email/" + addr, 8)
        if xb != None and str(xb.get("exposed", "")).lower() == "true":
            brs = ((xb.get("breaches_summary") or {}).get("breaches")) or (xb.get("breaches") or [])
            print("      " + RD + "in " + str(len(brs)) + " known breach(es): " + ", ".join(str(x)[:28] for x in brs[:5]) + R)
            res["emails"][-1]["breaches"] = [str(x) for x in brs[:12]]
        elif xb != None:
            print("      " + D + "not in the public breach db xposedornot checks" + R)
        if prof != None:
            print("      " + GB + "gravatar profile: " + str(prof.get("displayName") or "?") + R + D + ("  in " + str(prof.get("currentLocation")) if prof.get("currentLocation") else "") + R)
            accs = prof.get("accounts") or []
            if len(accs) > 0:
                print("      " + D + "linked there: " + ", ".join(str(x.get("shortname") or x.get("domain")) for x in accs[:6]) + R)
        if grav and res["avatar"] == "":
            pic = geturl("https://www.gravatar.com/avatar/" + h + "?d=404&s=400", 10)
            if pic != None and pic.status_code == 200 and len(pic.content) > 500:
                fname = "easy_avatar_" + safe_name(local)[:20] + ".jpg"
                try:
                    f = open(fname, "wb")
                    f.write(pic.content)
                    f.close()
                    res["avatar"] = fname
                    res["extras"].append(fname)
                    print("      " + GB + "avatar saved: " + fname + R)
                    print("      " + D + "reverse image it at: yandex.com/images/search?rpt=imageview&url=gravatar.com/avatar/" + h + R)
                except:
                    pass
        for label, tpl in MAILDOORS[:3]:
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
        kindn = (PHONETYPES.get(cc) or {}).get(restn[:1], "")
        pretty = ("+" + cc + " ") if cc != "" else ""
        for i in range(0, len(restn), 3):
            pretty = pretty + restn[i:i + 3] + " "
        res["phones"].append({"number": "+" + num, "country": country, "digits": len(num), "type": kindn})
        print("  " + tag("info") + " " + B + "+" + num + R + D + " " + country + (" (+" + cc + ")" if cc != "" else "") + ", " + str(len(num)) + " digits" + (("  " + kindn) if kindn != "" else "") + R)
        for label, tpl in NUMLINKS[:2]:
            link = tpl.format(num) if label == "whatsapp" else tpl.format("%2B" + num)
            print("      " + C + label.ljust(12) + R + " " + B + link + R)
        for label, dtext in (("number dork", '"' + "+" + num + '"'), ("apps dork", '"' + num + '" (whatsapp OR telegram OR signal)')):
            link = "https://www.google.com/search?q=" + qurl(dtext)
            res["dorks"].append([label, dtext, link])
            print("      " + C + label.ljust(12) + R + " " + B + link[:96] + R)
        got = ddg_lookup('"' + "+" + num + '"')
        gotn = 0
        for r2 in got[:4]:
            res["web"].append([r2[0], r2[1], r2[2], "phone: +" + num])
            gotn = gotn + 1
        if gotn > 0:
            print("      " + tag("ok") + " " + str(gotn) + " page(s) mention this number, added to the web pile")
        else:
            print("      " + D + "no public pages mention this number" + R)
        time.sleep(random.randint(3, 6) / 10)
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
            if r[2] != "":
                print("      " + D + r[2][:100] + R)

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
    org = a.get("org", "").strip()
    if org != "":
        for label, tpl in (("org link", '"' + org + '" ("' + base + '")'), ("org docs", '"' + org + '" (' + base + ') (filetype:pdf OR filetype:doc)')):
            link = "https://www.google.com/search?q=" + qurl(tpl)
            res["dorks"].append([label, tpl, link])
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
    city = a.get("city", "").strip().lower()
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
        if not match and city != "" and rec.get("city", ""):
            match = city in str(rec.get("city", "")).lower()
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
        if len(rec.get("phones", [])) > 0:
            print("      " + D + "numbers: " + ", ".join(str(x) for x in rec["phones"][:2]) + R)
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
                   "followers": d.get("followers"), "since": str(d.get("created_at", ""))[:10],
                   "bio": d.get("bio"), "company": d.get("company")}
            res["deep"].append(rec)
            hits = hits + 1
            if rec["since"]:
                res["timeline"].append({"when": rec["since"], "what": "github account made for " + h})
            print("  " + tag("ok") + " github " + W + h + R + D + "  repos " + str(d.get("public_repos")) + ", since " + rec["since"] + ", followers " + str(d.get("followers")) + R)
            for k2, w2 in (("name", "name"), ("bio", "bio"), ("location", "location"), ("company", "company"), ("blog", "blog")):
                if d.get(k2):
                    print("      " + D + w2 + ": " + str(d[k2])[:70] + R)
            if d.get("email"):
                print("      " + GB + "email: " + str(d["email"]) + R)
            ev = json_get("https://api.github.com/users/" + h + "/events/public?per_page=40", 12)
            if ev != None and isinstance(ev, list):
                mails = gh_commit_mails(ev)
                if len(mails) > 0:
                    rec["commit_mails"] = mails
                    print("      " + GB + "emails leaked in commits: " + ", ".join(mails[:4]) + R)
                    res["notes"].append("github commit emails for " + h + ": " + ", ".join(mails))
            rps = json_get("https://api.github.com/users/" + h + "/repos?per_page=5&sort=updated", 10)
            if rps != None and isinstance(rps, list) and len(rps) > 0:
                rec["repo_list"] = [str(x.get("name", "")) + " (" + str(x.get("language", "?")) + ")" for x in rps[:5]]
                print("      " + D + "latest repos: " + ", ".join(rec["repo_list"]) + R)
        time.sleep(random.randint(3, 6) / 10)
        d = json_get("https://www.reddit.com/user/" + h + "/about.json")
        if d != None and (d.get("data") or {}).get("id"):
            data = d["data"]
            rec = {"site": "reddit", "handle": h, "karma": data.get("total_karma"),
                   "verified": data.get("verified"), "since": ""}
            try:
                if data.get("created_utc"):
                    rec["since"] = str(datetime.datetime.fromtimestamp(float(data["created_utc"])))[:10]
            except:
                pass
            res["deep"].append(rec)
            hits = hits + 1
            if rec["since"]:
                res["timeline"].append({"when": rec["since"], "what": "reddit account made for " + h})
            print("  " + tag("ok") + " reddit " + W + h + R + D + "  karma " + str(data.get("total_karma")) + (", since " + rec["since"] if rec["since"] else "") + R)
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
            if rec["since"]:
                res["timeline"].append({"when": rec["since"], "what": "mastodon account made for " + h})
            print("  " + tag("ok") + " mastodon " + W + h + R + D + "  " + str(d.get("display_name") or "?") + ", since " + rec["since"] + R)
        time.sleep(random.randint(3, 6) / 10)
        d = json_get("https://gitlab.com/api/v4/users?username=" + h, 8)
        if d != None and isinstance(d, list) and len(d) > 0:
            u2 = d[0]
            rec = {"site": "gitlab", "handle": h, "name": u2.get("name"), "since": str(u2.get("created_at", ""))[:10], "state": u2.get("state")}
            res["deep"].append(rec)
            hits = hits + 1
            if rec["since"]:
                res["timeline"].append({"when": rec["since"], "what": "gitlab account made for " + h})
            print("  " + tag("ok") + " gitlab " + W + h + R + D + "  " + str(u2.get("name") or "?") + ", " + str(u2.get("state", "?")) + ", since " + rec["since"] + R)
        time.sleep(random.randint(3, 6) / 10)
        d = json_get("https://api.chess.com/pub/player/" + h, 8)
        if d != None and d.get("player_id"):
            rec = {"site": "chess", "handle": h, "name": d.get("name"), "title": d.get("title"),
                   "loc": d.get("location"), "since": str(d.get("joined", ""))[:10], "status": d.get("status")}
            res["deep"].append(rec)
            hits = hits + 1
            if rec["since"]:
                res["timeline"].append({"when": rec["since"], "what": "chess.com account made for " + h})
            print("  " + tag("ok") + " chess " + W + h + R + D + "  " + str(d.get("name") or "?") + (("  " + str(d.get("title"))) if d.get("title") else "") + ", since " + rec["since"] + R)
        time.sleep(random.randint(3, 6) / 10)
        d = json_get("https://public.api.bsky.app/xrpc/com.atproto.identity.resolveHandle?handle=" + h + ".bsky.social", 8)
        if d != None and d.get("did"):
            p = json_get("https://public.api.bsky.app/xrpc/app.bsky.actor.getProfile?actor=" + str(d["did"]), 8)
            if p != None and p.get("did"):
                rec = {"site": "bluesky", "handle": h, "did": str(p.get("did")), "name": p.get("displayName"),
                       "followers": p.get("followersCount"), "posts": p.get("postsCount"),
                       "since": str(p.get("createdAt", ""))[:10]}
                res["deep"].append(rec)
                hits = hits + 1
                if rec["since"]:
                    res["timeline"].append({"when": rec["since"], "what": "bluesky account made for " + h})
                print("  " + tag("ok") + " bluesky " + W + h + R + D + ".bsky.social  " + str(p.get("displayName") or "?") + ", followers " + str(p.get("followersCount")) + ", since " + rec["since"] + R)
        time.sleep(random.randint(3, 6) / 10)
    res["counts"]["deep"] = hits
    if hits == 0:
        print("  " + tag("warn") + " none of the apis knew these handles")
    else:
        print("  " + tag("ok") + " " + str(hits) + " api record(s) pulled, saved for the report")
    print()

def step_names(a, res):
    words = a.get("name", "").strip().split()
    if len(words) == 0 or requests == None:
        print("  " + D + "no name given, name apis skipped" + R)
        return
    first = squash(words[0])
    if first == "":
        print("  " + D + "name is not plain letters, name apis skipped" + R)
        return
    print("  " + D + "public name apis on the first word: " + R + C + first + R)
    out = {"first": first}
    d = json_get("https://api.genderize.io/?name=" + first, 8)
    if d != None and d.get("gender"):
        out["gender"] = str(d.get("gender")) + ", " + str(int(float(d.get("probability", 0)) * 100)) + "% sure of " + str(d.get("count")) + " samples"
        print("  " + tag("info") + " genderize: " + W + out["gender"] + R)
    time.sleep(random.randint(2, 4) / 10)
    d = json_get("https://api.agify.io/?name=" + first, 8)
    if d != None and d.get("age"):
        out["avg_age"] = d.get("age")
        yr = datetime.datetime.now().year
        exp = yr - int(out["avg_age"])
        print("  " + tag("info") + " agify: " + W + str(out["avg_age"]) + " is the average age for this name" + R + D + ", so most of them were born around " + str(exp) + R)
        for y in birth_years(a):
            if y.isdigit() and abs(int(y) - exp) <= 4:
                print("  " + tag("ok") + " your age guess (" + y + ") agrees with the name stats")
                res["notes"].append("agify average age " + str(out["avg_age"]) + " agrees with the year " + y)
    time.sleep(random.randint(2, 4) / 10)
    d = json_get("https://api.nationalize.io/?name=" + first, 8)
    if d != None and d.get("country"):
        cs = d.get("country", [])[:3]
        out["countries"] = [str(c.get("country_id", "")) + " " + str(int(float(c.get("probability", 0)) * 100)) + "%" for c in cs]
        print("  " + tag("info") + " nationalize: " + W + ", ".join(out["countries"]) + R)
    if len(out) > 1:
        res["names"] = out
        res["counts"]["names"] = 1
        res["notes"].append("name apis on " + first + ": " + json.dumps(out))
    else:
        print("  " + D + "name apis came back empty" + R)
    print()

def step_mentions(a, res):
    if requests == None:
        print("  " + D + "no requests lib, mentions skipped" + R)
        return
    terms = []
    name = a.get("name", "").strip()
    if name != "":
        terms.append('"' + name + '"')
    for h in res["handles"][:2]:
        terms.append('"' + h + '"')
    for w in answer_list(a, "words")[:1]:
        terms.append('"' + w + '"')
    terms = list(dict.fromkeys(terms))[:3]
    if len(terms) == 0:
        print("  " + D + "nothing to search for, mentions skipped" + R)
        return
    print("  " + D + "listening for talk about: " + R + C + " * ".join(t.strip('"') for t in terms) + R)
    for t in terms:
        d = json_get("https://www.reddit.com/search.json?q=" + t.replace(" ", "+") + "&limit=4&sort=relevance", 10)
        if d != None:
            for ch in (d.get("data") or {}).get("children", []):
                x = ch.get("data") or {}
                if str(x.get("title", "")) != "":
                    res["mentions"].append({"src": "reddit", "q": t, "title": str(x.get("title", ""))[:100],
                                            "sub": str(x.get("subreddit", "")), "link": "https://www.reddit.com" + str(x.get("permalink", ""))})
        time.sleep(random.randint(2, 4) / 10)
        d = json_get("https://hn.algolia.com/api/v1/search?query=" + t.replace(" ", "+") + "&hitsPerPage=4", 10)
        if d != None:
            for x in d.get("hits", []):
                t2 = str(x.get("title") or x.get("story_title") or "")
                if t2 != "":
                    res["mentions"].append({"src": "hn", "q": t, "title": t2[:100], "sub": "hacker news",
                                            "link": str(x.get("url") or ("https://news.ycombinator.com/item?id=" + str(x.get("objectID", ""))))})
        time.sleep(random.randint(2, 4) / 10)
    for h in res["handles"][:2]:
        d = json_get("https://hn.algolia.com/api/v1/users/" + h, 8)
        if d != None and d.get("username"):
            res["mentions"].append({"src": "hn-user", "q": h, "title": "hn user " + str(d.get("username")) + ", karma " + str(d.get("karma")),
                                    "sub": "hacker news", "link": "https://news.ycombinator.com/user?id=" + str(d.get("username"))})
            print("  " + tag("ok") + " hacker news user: " + W + str(d.get("username")) + R + D + "  karma " + str(d.get("karma")) + R)
        time.sleep(random.randint(2, 4) / 10)
    res["counts"]["mentions"] = len(res["mentions"])
    if len(res["mentions"]) == 0:
        print("  " + tag("warn") + " nobody mentions these words on reddit or hn, or the apis are grumpy today")
    else:
        print("  " + tag("ok") + " " + str(len(res["mentions"])) + " mention(s) in public talk, top ones:")
        for m2 in res["mentions"][:6]:
            print("    " + G + m2["src"] + R + " " + W + m2["title"][:66] + R + D + "  " + m2["sub"] + R)
    print()

def step_mailvars(a, res):
    words = a.get("name", "").strip().lower().split()
    if len(words) < 2 or requests == None:
        print("  " + D + "needs a first and last name plus requests, email guessing skipped" + R)
        return
    f, l = squash(words[0]), squash(words[-1])
    if f == "" or l == "":
        print("  " + D + "name too odd to make guesses, skipped" + R)
        return
    pats = [f + "." + l, f + l, l + "." + f, f[0] + l, f + "_" + l, l + f, f[0] + "." + l, f + l[:1]]
    cands = [p + "@" + pr for p in pats for pr in PROVSETS][:32]
    print("  " + D + "trying " + str(len(cands)) + " likely spellings, gravatar is the oracle (a hit means the mailbox probably exists)" + R)
    live = 0
    tried = 0
    for addr in cands:
        tried = tried + 1
        sys.stdout.write("\r  " + pbar(tried, len(cands)) + "   ")
        sys.stdout.flush()
        r = geturl("https://www.gravatar.com/avatar/" + md5hash(addr) + "?d=404&s=40", 6)
        if r != None and r.status_code == 200:
            live = live + 1
            res["mailvars"].append({"addr": addr, "via": "gravatar"})
            print("\r" + " " * 70)
            print("  " + tag("ok") + " " + B + addr + R + D + " has a gravatar, the mailbox probably exists" + R)
        time.sleep(random.randint(1, 3) / 10)
    print("\r" + " " * 70 + "\r  " + pbar(tried, len(cands)))
    res["counts"]["mailvars"] = live
    if live == 0:
        print("  " + tag("meh") + " none of the guesses have a gravatar, that proves nothing on its own")
    else:
        print("  " + tag("ok") + " " + str(live) + " guess(es) look real, run the breach doors on them in the report")
    print()

def step_domains(a, res):
    if requests == None:
        print("  " + D + "no requests lib, domains skipped" + R)
        return
    doms = []
    for e2 in res["emails"]:
        if e2.get("kind") == "own domain":
            doms.append(str(e2.get("addr", "")).split("@", 1)[1])
    org = a.get("org", "").strip()
    so = squash(org)
    if so != "" and len(so) >= 4:
        doms += [so + ".com", so + ".org"]
        low = org.lower()
        if "univer" in low or "school" in low or "college" in low:
            doms += [so + ".ac.uk", so + ".edu"]
    doms = [d2 for d2 in dict.fromkeys(doms) if "." in d2][:4]
    if len(doms) == 0:
        print("  " + D + "no own-domain emails and no org to guess from, domains skipped" + R)
        return
    print("  " + D + "domain records and homepages for: " + R + C + ", ".join(doms) + R)
    for dom in doms:
        rec = {"domain": dom, "emails": [], "social": []}
        print("  " + C + dom + R)
        d = json_get("https://rdap.org/domain/" + dom, 10)
        if d != None and d.get("ldhName"):
            evs = {str(x.get("eventAction", "")): str(x.get("date", ""))[:10] for x in d.get("events", [])}
            rec["registered"] = evs.get("registration", "")
            rec["changed"] = evs.get("last changed", "")
            rec["status"] = ", ".join(str(x) for x in d.get("status", [])[:3])
            rec["nameservers"] = [str(x.get("ldhName", "")) for x in d.get("nameservers", [])[:4]]
            rec["registrar"] = registrar_of(d)
            print("      " + D + "registered " + (rec["registered"] or "?") + (("  by " + rec["registrar"]) if rec["registrar"] else "") + "  status " + (rec["status"] or "?") + R)
            if len(rec["nameservers"]) > 0:
                print("      " + D + "nameservers: " + ", ".join(rec["nameservers"]) + R)
            if rec["registered"]:
                res["timeline"].append({"when": rec["registered"], "what": "domain " + dom + " registered"})
        else:
            rec["rdap"] = False
            print("      " + D + "rdap says nothing (unregistered or the lookup was blocked)" + R)
        r = geturl("https://" + dom, 10)
        if r != None and r.status_code == 200:
            ttl = page_title(r.text)
            rec["site_title"] = ttl
            rec["emails"] = emails_in(r.text)
            rec["social"] = social_in(r.text)
            print("      " + D + "homepage live: " + (ttl[:70] or "(no title)") + R)
            if len(rec["emails"]) > 0:
                print("      " + GB + "emails on the page: " + ", ".join(rec["emails"][:5]) + R)
            if len(rec["social"]) > 0:
                print("      " + D + "social links on the page: " + ", ".join(rec["social"][:5]) + R)
        res["domains"].append(rec)
        time.sleep(random.randint(3, 6) / 10)
    res["counts"]["domains"] = len(res["domains"])
    print()

def step_pastes(a, res):
    if requests == None:
        print("  " + D + "no requests lib, paste dig skipped" + R)
        return
    needles = [h for h in res["handles"][:2]]
    if len(res["emails"]) > 0:
        needles.append(str(res["emails"][0].get("addr", "")))
    needles = [n2 for n2 in needles if n2 != ""]
    if len(needles) == 0:
        print("  " + D + "no handle or email to dig for, paste dig skipped" + R)
        return
    print("  " + D + "digging paste sites for: " + R + C + ", ".join(needles) + R)
    hitsn = 0
    for n2 in needles:
        for label, site in PASTEBINS[:3]:
            got = ddg_lookup('"' + n2 + '" ' + site)
            for r2 in got[:3]:
                res["web"].append([r2[0], r2[1], r2[2], "paste: " + label])
                hitsn = hitsn + 1
            if hitsn > 12:
                break
        if hitsn > 12:
            break
        time.sleep(random.randint(2, 4) / 10)
    res["counts"]["pastes"] = hitsn
    if hitsn == 0:
        print("  " + tag("meh") + " nothing of theirs turned up on the paste sites (or the search engine hid it)")
    else:
        print("  " + tag("ok") + " " + str(hitsn) + " paste hit(s) added to the web pile, read them before they vanish")
    print()

def step_wiki(a, res):
    name = a.get("name", "").strip()
    if name == "" or requests == None:
        print("  " + D + "no name, wiki check skipped" + R)
        return
    print("  " + D + "checking wikipedia and wikidata for: " + R + C + name + R)
    wn = 0
    d = json_get("https://en.wikipedia.org/w/api.php?action=opensearch&search=" + name.replace(" ", "+") + "&limit=4&format=json", 8)
    if d != None and isinstance(d, list) and len(d) > 3:
        for t2, u2 in zip(d[1], d[3]):
            res["web"].append([str(t2), str(u2), "wikipedia", "wiki: " + name])
            wn = wn + 1
            print("  " + tag("ok") + " wikipedia: " + W + str(t2)[:66] + R)
    d = json_get("https://www.wikidata.org/w/api.php?action=wbsearchentities&search=" + name.replace(" ", "+") + "&language=en&format=json&limit=4", 8)
    if d != None:
        for x in (d.get("search") or []):
            res["mentions"].append({"src": "wikidata", "q": name, "title": str(x.get("label", "")) + " -- " + str(x.get("description", ""))[:80],
                                    "sub": "wikidata", "link": str(x.get("concepturi", ""))})
            wn = wn + 1
            print("  " + tag("ok") + " wikidata: " + W + str(x.get("label", ""))[:40] + R + D + "  " + str(x.get("description", ""))[:60] + R)
    res["counts"]["wiki"] = wn
    if wn == 0:
        print("  " + tag("meh") + " no wiki matches on the name, good to know they are not notable yet")
    print()

def step_wayback(a, res):
    if requests == None or len(res["handles"]) == 0:
        print("  " + D + "nothing to archive-check, skipped" + R)
        return
    hosts = [("github.com/{}", "github"), ("twitter.com/{}", "twitter"), ("instagram.com/{}", "instagram"), ("facebook.com/{}", "facebook")]
    print("  " + D + "asking the wayback machine for archived copies of their profile pages" + R)
    foundn = 0
    for h in res["handles"][:2]:
        for tpl, name in hosts:
            url = tpl.format(h)
            d = json_get("https://archive.org/wayback/available?url=" + url, 8)
            if d != None:
                snap = (d.get("archived_snapshots") or {}).get("closest") or {}
                if snap.get("available"):
                    ts = str(snap.get("timestamp", ""))
                    when2 = (ts[:4] + "-" + ts[4:6] + "-" + ts[6:8]) if len(ts) == 14 else ts
                    res["wayback"].append({"handle": h, "site": name, "url": url, "snapshot": str(snap.get("url", "")), "when": when2})
                    foundn = foundn + 1
                    print("  " + tag("ok") + " " + name + "/" + h + R + D + "  archived " + when2 + "  " + str(snap.get("url", ""))[:66] + R)
            time.sleep(random.randint(2, 4) / 10)
    res["counts"]["wayback"] = foundn
    if foundn == 0:
        print("  " + tag("meh") + " no archived copies of these profile pages")
    else:
        print("  " + tag("ok") + " " + str(foundn) + " archived page(s), old snapshots show past usernames, bios and friend lists")
    print()

def step_again(a, res):
    if requests == None:
        print("  " + D + "no requests lib, second pass skipped" + R)
        return
    more = [s for s in res["shapes"] if s not in res["handles"]][:4]
    if len(more) == 0:
        print("  " + D + "no spare handle variants, second pass skipped" + R)
        return
    pool = pick_sites(a)[:6]
    total = len(more) * len(pool)
    print("  " + D + "second pass with the other variants: " + R + C + ", ".join(more) + R + D + " (" + str(total) + " checks)" + R)
    found = 0
    maybe = 0
    done = 0
    base_words = [w for w in a.get("name", "").lower().split() if len(w) >= 3]
    for h in more:
        hwords = base_words + [w for w in re.split(r"[^a-z0-9]+", h) if len(w) >= 3]
        for s in pool:
            done = done + 1
            url = s[1].format(h)
            r = geturl(url, 6)
            code = r.status_code if r != None else 0
            sys.stdout.write("\r  " + pbar(done, total) + "   ")
            sys.stdout.flush()
            if code == 200:
                ttl = page_title(r.text)
                kind = classify(ttl, hwords)
                if kind == "hit":
                    res["site_hits"].append([s[0], url, ttl, meta_of(r.text)])
                    found = found + 1
                    show_hit(s[0], url, ttl)
                elif kind == "maybe":
                    res["site_hits"].append([s[0], url, ttl + " (generic title, maybe)", ""])
                    maybe = maybe + 1
            time.sleep(random.randint(2, 4) / 10)
    print("\r" + " " * 60 + "\r  " + pbar(done, total))
    res["counts"]["second"] = found
    if found == 0 and maybe == 0:
        print("  " + tag("meh") + " the spare variants came up empty too")
    elif found == 0:
        print("  " + tag("meh") + " no solid hits on the spare variants, " + str(maybe) + " generic-title page(s)")
    else:
        print("  " + tag("ok") + " " + str(found) + " more live profile(s) from the second pass")
    print()

def step_timeline(a, res):
    tl = []
    for y in birth_years(a):
        tl.append({"when": y, "what": "birth year guess"})
    for d2 in res["deep"]:
        if d2.get("since"):
            tl.append({"when": str(d2["since"])[:10], "what": str(d2.get("site", "?")) + " account for " + str(d2.get("handle", "?"))})
    for d2 in res["domains"]:
        if d2.get("registered"):
            tl.append({"when": str(d2["registered"]), "what": "domain " + str(d2.get("domain", "")) + " registered"})
    for w2 in res["wayback"]:
        if w2.get("when"):
            tl.append({"when": str(w2["when"]), "what": "archive snapshot of " + str(w2.get("site", "")) + "/" + str(w2.get("handle", ""))})
    tl = [x for x in tl if x["when"] != ""]
    tl.sort(key=lambda x: x["when"])
    if len(tl) == 0:
        print("  " + D + "no dates turned up anywhere, timeline empty" + R)
        return
    print("  " + str(len(tl)) + " dated event(s), oldest first:")
    for x in tl:
        print("    " + C + str(x["when"]) + R + "  " + W + str(x["what"])[:64] + R)
    res["timeline"] = tl
    res["counts"]["timeline"] = len(tl)
    print()

def step_report(a, res):
    tname = safe_name(target_of(a, res))
    stamp = str(datetime.datetime.now())[:16]
    L = []
    L.append("easy mode report -- " + str(target_of(a, res)))
    L.append("made " + stamp + " by osint.py, everything below came from public pages")
    L.append("")
    L.append("-- answers given")
    for key, label, prompt, hint in QUESTIONS:
        v = a.get(key, "")
        if v != "":
            L.append("  " + label + ": " + v)
    if len(res["years"]) > 0:
        L.append("  birth year guesses: " + ", ".join(res["years"]))
    if res.get("names"):
        L.append("  name apis: " + json.dumps(res["names"], ensure_ascii=False))
    if len(res["notes"]) > 0:
        L.append("")
        L.append("-- notes from the run")
        for n2 in res["notes"]:
            L.append("  * " + str(n2))
    if len(res["shapes"]) > 0:
        L.append("")
        L.append("-- handle shapes tried")
        L.append("  " + ", ".join(res["shapes"]))
    if len(res["site_hits"]) > 0:
        L.append("")
        L.append("-- profiles found")
        for s2 in res["site_hits"]:
            L.append("  " + str(s2[0]) + "  " + str(s2[1]))
            if len(s2) > 2 and s2[2]:
                L.append("      " + str(s2[2]))
    if len(res["emails"]) > 0:
        L.append("")
        L.append("-- emails")
        for e2 in res["emails"]:
            bits2 = [str(e2.get("kind", ""))]
            if e2.get("gravatar"):
                bits2.append("gravatar exists")
            if (e2.get("rep") or {}).get("reputation"):
                bits2.append("rep " + str(e2["rep"]["reputation"]))
            L.append("  " + str(e2.get("addr", "")) + "  (" + ", ".join(bits2) + ")")
            for b2 in (e2.get("breaches") or [])[:10]:
                L.append("      in breach: " + str(b2))
    if len(res["mailvars"]) > 0:
        L.append("")
        L.append("-- email guesses that look real (gravatar oracle)")
        for m2 in res["mailvars"]:
            L.append("  " + str(m2.get("addr", "")))
    if len(res["phones"]) > 0:
        L.append("")
        L.append("-- numbers")
        for p2 in res["phones"]:
            L.append("  " + str(p2.get("number", "")) + "  " + str(p2.get("country", "")) + (("  " + str(p2.get("type"))) if p2.get("type") else ""))
    if len(res["deep"]) > 0:
        L.append("")
        L.append("-- api records")
        for d2 in res["deep"]:
            rest2 = {k2: v2 for k2, v2 in d2.items() if k2 not in ("site", "handle")}
            L.append("  " + str(d2.get("site", "?")) + " / " + str(d2.get("handle", "?")) + ": " + json.dumps(rest2, ensure_ascii=False))
    if len(res["mentions"]) > 0:
        L.append("")
        L.append("-- mentions in public talk")
        for m2 in res["mentions"][:20]:
            L.append("  [" + str(m2.get("src", "")) + "] " + str(m2.get("title", ""))[:90])
            L.append("      " + str(m2.get("link", "")))
    if len(res["domains"]) > 0:
        L.append("")
        L.append("-- domains")
        for d2 in res["domains"]:
            L.append("  " + str(d2.get("domain", "")) + "  registered " + str(d2.get("registered", "?")) + (("  by " + str(d2.get("registrar"))) if d2.get("registrar") else ""))
            for e3 in (d2.get("emails") or [])[:6]:
                L.append("      email found on page: " + str(e3))
    if len(res["wayback"]) > 0:
        L.append("")
        L.append("-- archived pages")
        for w2 in res["wayback"]:
            L.append("  " + str(w2.get("site", "")) + "/" + str(w2.get("handle", "")) + "  snapshot " + str(w2.get("when", "")))
            L.append("      " + str(w2.get("snapshot", "")))
    if len(res["timeline"]) > 0:
        L.append("")
        L.append("-- timeline")
        for x2 in res["timeline"]:
            L.append("  " + str(x2.get("when", "")) + "  " + str(x2.get("what", "")))
    if len(res["relme"]) > 0:
        L.append("")
        L.append("-- self-declared (rel=me) profile links")
        for r4 in res["relme"]:
            L.append("  " + str(r4[0]) + " -> " + str(r4[1]))
    if len(res["web"]) > 0:
        L.append("")
        L.append("-- web links (" + str(len(res["web"])) + ", first 30)")
        for w3 in res["web"][:30]:
            L.append("  " + str(w3[0])[:80])
            L.append("      " + str(w3[1]))
    if len(res["dorks"]) > 0:
        L.append("")
        L.append("-- dorks to run by hand")
        for d3 in res["dorks"]:
            L.append("  [" + str(d3[0]) + "] " + str(d3[1]))
    if len(res["recall"]) > 0:
        L.append("")
        L.append("-- older lab runs on this target")
        for r3 in res["recall"]:
            L.append("  " + str(r3.get("when", "")) + "  sites: " + ", ".join(str(x) for x in r3.get("sites", [])[:8]))
    try:
        rname = "easy_report_" + tname + ".txt"
        f = open(rname, "w", encoding="utf-8")
        f.write("\n".join(L))
        f.close()
        res["extras"].append(rname)
        print(" " + tag("ok") + " report written: " + C + rname + R + D + " (" + str(len(L)) + " lines, the ai mode and future you can read it)" + R)
    except:
        print(" " + RD + "couldnt write the report file" + R)
    cname = "easy_hits_" + tname + ".csv"
    rows = ['"site","url","title"']
    for s2 in res["site_hits"]:
        def q2(x):
            return '"' + str(x).replace('"', '""') + '"'
        rows.append(",".join([q2(s2[0]), q2(s2[1]), q2(s2[2] if len(s2) > 2 else "")]))
    try:
        f = open(cname, "w", encoding="utf-8")
        f.write("\n".join(rows))
        f.close()
        res["extras"].append(cname)
        print(" " + tag("ok") + " hits csv: " + C + cname + R + D + " (" + str(len(rows) - 1) + " rows, opens in any spreadsheet)" + R)
    except:
        pass
    print()

def next_moves(a, res):
    moves = []
    for s2 in res["site_hits"]:
        if "generic title" in str(s2[2]):
            moves.append("open " + str(s2[1]) + " by hand, the page title was too generic to trust")
            break
    gravn = [e2 for e2 in res["emails"] if e2.get("gravatar")]
    if len(gravn) > 0:
        moves.append("run the breach doors on " + str(gravn[0]["addr"]) + ", a live gravatar means that mailbox is real")
    breached = [e2 for e2 in res["emails"] if e2.get("breaches")]
    if len(breached) > 0:
        moves.append("the breach list for " + str(breached[0]["addr"]) + " is in the payload, each breach name leads to what leaked")
    if len(res["mailvars"]) > 0:
        moves.append("the guessed addresses with gravatars are worth checking as recovery emails, carefully and only where you have the right to")
    if len(res["wayback"]) > 0:
        moves.append("open the archived snapshots, old bios and usernames tell a lot")
    if len(res["domains"]) > 0:
        moves.append("check the domain records in the payload, registration dates and nameservers narrow down who runs it")
    if len(res["web"]) > 0:
        moves.append("read the top web links, snippets often name the workplace or school")
    if len(res["relme"]) > 0:
        moves.append("follow the self-declared (rel=me) links, those connect profiles the person confirmed themselves")
    if len(res["deep"]) > 0:
        moves.append("github commit emails and keybase proofs are already in the payload, they often expose more handles")
    if len(res["mentions"]) > 0:
        moves.append("read the mentions list, reddit and hn threads often drop old usernames and places")
    if res.get("names"):
        moves.append("the name apis read the first name as " + str(res["names"].get("gender", "?")) + ", around " + str(res["names"].get("avg_age", "?")) + " years old on average -- sanity-check that against your guess")
    if len(res["recall"]) > 0:
        moves.append("you ran this target before, compare the site lists between runs to spot new accounts")
    if len(res["avatar"]) > 0:
        moves.append("the avatar is saved as " + str(res["avatar"]) + ", run it through a reverse image search from your own machine")
    if len(moves) == 0:
        moves.append("not much landed this run. add keywords, old usernames or a city and go again, the lab file remembers this one")
    print()
    print(" " + HC + "what i would do next" + R)
    for m2 in moves[:6]:
        print("  " + C + "->" + R + " " + m2)
    print()

def step_cross(a, res):
    checks = 0
    agreed = 0
    print("  " + D + "cross-checking what the apis found against what you told me" + R)
    name = a.get("name", "").strip().lower()
    city = a.get("city", "").strip().lower()
    have = [str(e2.get("addr", "")).lower() for e2 in res["emails"]]
    for d2 in res["deep"]:
        site = str(d2.get("site", ""))
        fname = str(d2.get("name") or "")
        if fname != "" and name != "":
            checks = checks + 1
            if fname.lower().split()[0] in name or name in fname.lower():
                agreed = agreed + 1
                print("  " + tag("ok") + " " + site + " says their name is " + W + fname + R + D + " -- fits what you gave" + R)
            else:
                print("  " + tag("warn") + " " + site + " says their name is " + W + fname + R + D + " -- doesnt match, could be someone else or a nickname" + R)
                res["notes"].append(site + " name mismatch: " + fname)
        loc = str(d2.get("loc") or "")
        if loc != "" and city != "":
            checks = checks + 1
            if city.split(",")[0].strip() in loc.lower() or loc.lower() in city:
                agreed = agreed + 1
                print("  " + tag("ok") + " " + site + " location " + W + loc + R + D + " -- matches your city" + R)
            else:
                print("  " + tag("hmm") + " " + site + " location " + W + loc + R + D + " -- doesnt match " + city + ", maybe they moved or it is a different person" + R)
                res["notes"].append(site + " location difference: " + loc)
        mails2 = [str(d2.get("mail") or "")] + [str(x) for x in (d2.get("commit_mails") or [])]
        for e2 in mails2:
            if "@" in e2 and e2.lower() not in have:
                local, dom = e2.lower().split("@", 1)
                kind3 = "throwaway" if dom in DISPOSABLE else ("free mail" if dom in FREEPROV else "own domain")
                res["emails"].append({"addr": e2.lower(), "kind": kind3 + ", found by the apis", "gravatar": False, "profile": {}, "rep": {}})
                have.append(e2.lower())
                checks = checks + 1
                print("  " + tag("ok") + " new email discovered: " + B + e2.lower() + R + D + "  (" + site + ", " + kind3 + ")" + R)
    if checks == 0:
        print("  " + D + "nothing found yet to cross-check" + R)
    else:
        print("  " + tag("info") + " " + str(agreed) + " of " + str(checks) + " checks agreed with your answers, disagreements noted for the report")
        res["counts"]["cross"] = checks
    print()

def step_faces(a, res):
    if requests == None:
        print("  " + D + "no requests lib, face search skipped" + R)
        return
    urls = []
    for e2 in res["emails"]:
        if e2.get("gravatar"):
            urls.append("https://www.gravatar.com/avatar/" + md5hash(str(e2["addr"])) + "?s=400")
            break
    if res["avatar"] != "":
        urls.append("(saved locally as " + res["avatar"] + ", reverse image it straight from the file)")
    if len(urls) == 0:
        print("  " + D + "no avatar of theirs turned up, face search skipped" + R)
        return
    print("  " + D + "reverse image doors for their picture:" + R)
    for u2 in urls:
        if u2.startswith("http"):
            print("      " + C + "yandex".ljust(8) + R + " https://yandex.com/images/search?rpt=imageview&url=" + u2)
            print("      " + C + "bing".ljust(8) + R + " https://www.bing.com/images/search?view=detailv2&iss=sbi&q=imgurl:" + u2)
            print("      " + C + "google".ljust(8) + R + " https://www.google.com/search?q=" + qurl(u2) + "&tbm=isch")
            for label, link in (("yandex", "https://yandex.com/images/search?rpt=imageview&url=" + u2), ("bing", "https://www.bing.com/images/search?view=detailv2&iss=sbi&q=imgurl:" + u2)):
                res["dorks"].append(["face " + label, u2, link])
        else:
            print("      " + D + u2 + R)
    print("  " + D + "a hit on those finds every site that ever reused the same picture" + R)
    print()

STEPS = {"recall": step_recall, "read": step_read, "names": step_names, "shapes": step_shapes, "sweep": step_sweep,
         "deep": step_deep, "mentions": step_mentions, "cross": step_cross, "mails": step_mails, "faces": step_faces,
         "mailvars": step_mailvars, "domains": step_domains, "phone": step_phone, "web": step_web, "dorks": step_dorks,
         "pastes": step_pastes, "wiki": step_wiki, "wayback": step_wayback, "again": step_again,
         "timeline": step_timeline, "report": step_report}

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
    print("  " + D + "total: " + R + W + str(len(res["site_hits"])) + R + D + " profiles, " + W + str(len(res["web"])) + R + D + " links, " + W + str(len(res["deep"])) + R + D + " api records, " + W + str(len(res["mentions"])) + R + D + " mentions, " + W + str(len(res["notes"])) + R + D + " notes" + R)
    print("  " + D + "lab file now holds " + str(len(lab_load())) + " target(s) for later runs" + R)
    print()

def safe_name(s):
    return (re.sub(r"[^a-z0-9]", "_", s.lower()).strip("_")[:24]) or "target"

def target_of(a, res):
    cands = [a.get("name", "").strip(), (res["handles"][0] if res["handles"] else ""),
             (answer_list(a, "emails")[0].split("@")[0] if answer_list(a, "emails") else "")]
    return next((x for x in cands if x != ""), "target")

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

def save_all(payload):
    files = []
    stamp = str(datetime.datetime.now())[:16]
    tgt = str(payload.get("target", "") or "target")
    aname, rname = "easy_answers.json", "easy_osint_" + safe_name(payload.get("target", "target")) + ".json"
    payload["files"] = [aname, rname]
    payload["when"] = stamp
    try:
        f = open(aname, "w", encoding="utf-8")
        f.write(tagged_text({"target": tgt, "when": stamp, "answers": payload["answers"]}))
        f.close()
        files.append(aname)
    except:
        print(" " + RD + "couldnt write " + aname + ", folder read only?" + R)
    try:
        out = {"target": tgt}
        for k, v in payload.items():
            if k != "target":
                out[k] = v
        f = open(rname, "w", encoding="utf-8")
        f.write(tagged_text(out))
        f.close()
        files.append(rname)
        print(" " + tag("ok") + " saved " + C + rname + R + D + " (ai mode reads this one) and " + C + aname + R)
    except:
        print(" " + RD + "couldnt write " + rname + ", the run happened but the file didnt" + R)
    lab_save({"when": stamp, "target": payload.get("target", "target"),
              "city": payload.get("answers", {}).get("city", ""),
              "handles": list(dict.fromkeys(answer_list(payload["answers"], "usernames") + payload.get("shapes", [])[:3])),
              "emails": answer_list(payload["answers"], "emails"),
              "phones": answer_list(payload["answers"], "phones"),
              "sites": [s[0] for s in payload.get("site_hits", [])],
              "files": payload.get("files", []),
              "extras": payload.get("extra_files", [])})
    return files

def probe_data(a):
    res = new_results()
    res["shapes"] = shapes_for(a)
    res["handles"] = best_handles(a)
    out = {"probe": True, "when": str(datetime.datetime.now())[:16], "target": target_of(a, res),
           "deep": [], "mails": [], "shapes": res["shapes"], "notes": []}
    if requests == None:
        out["notes"].append("no requests lib on this machine, live checks skipped, shapes only")
        return out
    for h in res["handles"]:
        d = json_get("https://api.github.com/users/" + h)
        if d != None and d.get("message") == None:
            out["deep"].append({"site": "github", "handle": h, "name": d.get("name"), "loc": d.get("location"), "repos": d.get("public_repos"), "since": str(d.get("created_at", ""))[:10]})
        time.sleep(random.randint(2, 4) / 10)
        d = json_get("https://www.reddit.com/user/" + h + "/about.json")
        if d != None and (d.get("data") or {}).get("id"):
            out["deep"].append({"site": "reddit", "handle": h, "karma": d["data"].get("total_karma")})
        time.sleep(random.randint(2, 4) / 10)
        d = json_get("https://mastodon.social/api/v1/accounts/lookup?acct=" + h)
        if d != None and d.get("id"):
            out["deep"].append({"site": "mastodon", "handle": h, "name": d.get("display_name"), "posts": d.get("statuses_count")})
        time.sleep(random.randint(2, 4) / 10)
        d = json_get("https://gitlab.com/api/v4/users?username=" + h)
        if d != None and isinstance(d, list) and len(d) > 0:
            out["deep"].append({"site": "gitlab", "handle": h, "name": d[0].get("name"), "state": d[0].get("state")})
        time.sleep(random.randint(2, 4) / 10)
        d = json_get("https://api.chess.com/pub/player/" + h)
        if d != None and d.get("player_id"):
            out["deep"].append({"site": "chess", "handle": h, "name": d.get("name"), "title": d.get("title")})
        time.sleep(random.randint(2, 4) / 10)
    for addr in [x.strip().lower() for x in answer_list(a, "emails")][:3]:
        if "@" not in addr:
            continue
        local, dom = addr.split("@", 1)
        rec = {"addr": addr, "kind": "throwaway" if dom in DISPOSABLE else ("free mail" if dom in FREEPROV else "own domain"), "gravatar": False, "breaches": []}
        r = geturl("https://www.gravatar.com/avatar/" + md5hash(addr) + "?d=404&s=40", 6)
        rec["gravatar"] = r != None and r.status_code == 200
        xb = json_get("https://api.xposedornot.com/v1/check-email/" + addr, 8)
        if xb != None and str(xb.get("exposed", "")).lower() == "true":
            brs = ((xb.get("breaches_summary") or {}).get("breaches")) or (xb.get("breaches") or [])
            rec["breaches"] = [str(x) for x in brs[:8]]
        out["mails"].append(rec)
        time.sleep(random.randint(2, 4) / 10)
    return out

def ai_handoff(files, payload=None):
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
            if payload != None:
                mod.run_mode(files, payload)
            else:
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
    next_moves(answers, res)
    payload = {"tool": "osint lab easy mode", "target": target_of(answers, res),
               "answers": answers, "years": res["years"], "plan": [s[0] for s in plan],
               "steps_done": res["steps_done"], "notes": res["notes"], "shapes": res["shapes"],
               "site_hits": res["site_hits"], "emails": res["emails"], "phones": res["phones"],
               "web": res["web"], "dorks": res["dorks"], "counts": res["counts"],
               "deep": res["deep"], "recall": res["recall"], "names": res["names"],
               "mentions": res["mentions"], "domains": res["domains"], "mailvars": res["mailvars"],
               "wayback": res["wayback"], "relme": res["relme"], "timeline": res["timeline"],
               "avatar": res["avatar"], "extra_files": res["extras"]}
    files = save_all(payload)
    print("\n " + D + "steps ran: " + W + ", ".join(res["steps_done"]) + R)
    if len(res["extras"]) > 0:
        print(" " + D + "also saved: " + C + ", ".join(res["extras"]) + R)
    ai_handoff(files, payload)
    print(" " + D + "want it as a web page? " + C + "webreport" + R + D + " here collects every json about " + C + payload.get("target", "the target") + R + D + " and builds one html report" + R)
    return payload

if os.path.abspath(sys.argv[0]) == os.path.abspath(__file__):
    p = run_wizard()
    if p:
        print(" " + D + "payload returned, " + str(len(json.dumps(p))) + " bytes" + R)
    else:
        print(" " + D + "no payload" + R)
