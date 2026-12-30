"""Posts two findings a day to X through its official API, then records how each post does. No AI.

  python poster/post.py post    pick a finding, draw it, post it (or only preview it when not live)
  python poster/post.py watch   read the numbers for recent posts
  python poster/post.py due post|watch   is there anything to do? (saves signing in for nothing)
  python poster/post.py login   swap the saved sign-in for a two-hour pass

X replaces the sign-in token every time it is used, so the newest one is kept in the x-posts branch, encrypted
with the first one, and pushed before anything else happens. Nothing is posted unless the secret X_REFRESH_TOKEN
exists and X_LIVE is "on".

What may be posted is a short list: official Toronto and Canadian statistics that passed the news desk's tests.
Nothing about a named person, a company or one address. What people did with earlier posts, and which ones Andre
deleted, nudges the order. It can never let a finding past the rules.
"""
import base64, hashlib, json, math, os, random, re, statistics, sys, time, urllib.request
OUT = os.environ.get("OUT", "x-out"); STATE = f"{OUT}/state.json"; API = "https://api.x.com/2"
CLIENT = "VG1PSTNuZ0VVX0lGX0NpbnlyRVM6MTpjaQ"   # public: it only names the app. The app is a public client, so there is no app secret
SEED = os.environ.get("X_REFRESH_TOKEN", "").strip()
PASS = os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "x-pass"); TOKEN = f"{OUT}/token.enc"
LIVE = bool(SEED) and os.environ.get("X_LIVE", "").strip().lower() == "on"
FAMILIES = {"hood", "dash", "cma", "slide", "world", "reg"}   # "spot" is left out: it points at one address
MIN_SCORE, DAY, LIMIT = .5, 86400, 280

PER_DAY, GAP = 2, DAY / 4      # at most two a day, never closer than six hours
def full(posts, now): return any(now - p["at"] < GAP for p in posts) or sum(now - p["at"] < .8 * DAY for p in posts) >= PER_DAY

def load():
    try: return json.load(open(STATE))
    except FileNotFoundError: return {"posts": []}
def save(s): os.makedirs(OUT, exist_ok=True); json.dump(s, open(STATE, "w"), ensure_ascii=False, indent=1)
def x(method, path, **kw):
    import requests
    r = requests.request(method, API + path, headers={"Authorization": "Bearer " + open(PASS).read()}, timeout=60, **kw)
    if not r.ok: raise SystemExit(f"X said {r.status_code}: {r.text[:400]}")
    return r.json()

def login():
    import requests
    from cryptography.fernet import Fernet
    box = Fernet(base64.urlsafe_b64encode(hashlib.sha256(b"x-posts:" + SEED.encode()).digest())); seed = hashlib.sha256(SEED.encode()).hexdigest(); token = SEED
    if os.path.exists(TOKEN):
        try: old = json.loads(box.decrypt(open(TOKEN, "rb").read())); token = old["token"] if old["seed"] == seed else SEED   # a newly pasted token wins
        except Exception: pass
    r = requests.post(API + "/oauth2/token", data={"grant_type": "refresh_token", "refresh_token": token, "client_id": CLIENT}, timeout=60)
    if not r.ok: raise SystemExit(f"X refused the sign-in ({r.status_code}). Run the sign-in tool again and replace X_REFRESH_TOKEN.")
    d = r.json(); print("::add-mask::" + d["access_token"]); os.makedirs(OUT, exist_ok=True)
    open(TOKEN, "wb").write(box.encrypt(json.dumps({"token": d.get("refresh_token", token), "seed": seed}).encode()))
    with os.fdopen(os.open(PASS, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f: f.write(d["access_token"])
    print("Signed in to X.")

def family(f): return f["id"].split(":")[0]
def topic(f): p = f["id"].split(":"); return p[0] + ":" + (p[1] if len(p) > 1 else "")
def allowed(f): return f.get("scope") in ("toronto", "canada") and family(f) in FAMILIES and f["s"] >= MIN_SCORE and f["c"]["k"] in ("line", "bars", "strip")

def title(f):
    """The desk's headline, made to stand alone: name the city, and claim a record rather than "never"."""
    h = re.sub(r"\b(has|have) never been (higher|lower)", lambda m: ("is" if m[1] == "has" else "are") + " at a record " + ("high" if m[2] == "higher" else "low"), f["h"])
    if "one place accounts for" in h: h = h.replace("one place", "one place, filed under " + f["c"]["s"][0]["n"].lower() + ",").replace("% of it", "% of reports")
    return f"Toronto: {h[0].lower() + h[1:]}" if family(f) == "dash" else h

def words(f):
    """The post: the finding, its numbers, the warning that goes with it, and the source. Never cut mid-sentence."""
    h = title(f)
    t = re.sub(r" ?Each (dot|small map)[^.]*\.", "", f["t"]); t = re.sub(r"^(\d)(\d{3}) reports", r"\1,\2 reports", t)
    parts = [h, t, f.get("w") or "", "Source: " + f["src"]]
    whole = "\n\n".join(p for p in parts if p)
    if len(whole) > LIMIT and parts[2]:   # the warning goes on the picture when it does not fit in the text
        whole = "\n\n".join(p for i, p in enumerate(parts) if p and i != 2)
    return whole if len(whole) <= LIMIT and not re.search(r"\w\.(com|ca|org|net|io)\b", whole) else None

def worth(p):
    """What people did with a post. Being seen counts, and doing something about it counts more: a like is worth
    one, a reply, repost, save or profile visit three. Logs, so one lucky hit cannot take over."""
    m = p["seen"][-1]; acts = m["likes"] + 3 * (m["replies"] + m["reposts"] + m["saves"] + m["profile"])
    return math.log1p(m["views"]) + math.log1p(acts)

def lift(posts):
    """How each family of finding does against the usual post, pulled hard toward zero while posts are few.
    A post Andre deletes counts against its family at once, however well it was doing."""
    got = [(p["family"], worth(p)) for p in posts if p.get("seen") and not p.get("deleted") and time.time() - p["at"] > 2 * DAY]
    up = {}
    if len(got) >= 12:
        mid = statistics.median(v for _, v in got)
        up = {k: .2 * sum(v - mid for g, v in got if g == k) / (5 + sum(g == k for g, _ in got)) for k in {g for g, _ in got}}
    for p in posts:
        if p.get("deleted"): up[p["family"]] = up.get(p["family"], 0) - .1
    return {k: max(-.25, min(.15, v)) for k, v in up.items()}

def choose(finds, posts):
    done = {p["id"] for p in posts}; late = [p["topic"] for p in posts[-10:]] + [p["topic"] for p in posts if p.get("deleted")]; last = [p["family"] for p in posts[-2:]]
    pool = [f for f in finds if allowed(f) and f["id"] not in done and topic(f) not in late and words(f)]
    varied = [f for f in pool if family(f) not in last] or pool
    if not varied: return None
    if len(posts) % 4 == 3: return random.choice(varied)          # one in four ignores what has worked
    up = lift(posts); return max(varied, key=lambda f: f["s"] + up.get(family(f), 0))

def draw(f, path):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt, textwrap
    ink, dim, go, soft = "#0b0b10", "#5d636a", "#00804b", "#cfd6d2"; c = f["c"]; u = c.get("u", "")
    def n(v): s = f"{v:,.0f}" if abs(v) >= 100 else f"{v:,.1f}" if abs(v) >= 3 else f"{v:,.2f}"; s = re.sub(r"\.0+$", "", s); return f"${s}" if u == "$" else f"{s}{'th' if 10 < v % 100 < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(v % 10, 'th')}" if u == "rank" else s + ("%" if u == "%" else "")
    plt.rcParams["font.family"] = "DejaVu Sans"; plt.rcParams["text.parse_math"] = False
    fig = plt.figure(figsize=(12, 6.75), dpi=125, facecolor="white"); head = title(f)
    lines = textwrap.wrap(head, 46)[:3]; fig.text(.05, .94, "\n".join(lines), size=27, weight="bold", color=ink, va="top", linespacing=1.12)
    top = .94 - .072 * len(lines) - .05; ax = fig.add_axes([.05, .17, .87, top - .17])
    for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(soft); ax.set_yticks([]); ax.tick_params(length=0, labelsize=14, labelcolor=dim)
    if c["k"] == "line":
        ends = []
        for s in c["s"]:
            p = [(c["x0"] + i * c.get("step", 1), v) for i, v in enumerate(s["v"]) if v is not None]
            if not p: continue
            hi = s.get("hi") or len(c["s"]) == 1; ax.plot(*zip(*p), color=go if hi else soft if c.get("many") else "#9aa39e", lw=4.5 if hi else 1.2 if c.get("many") else 2.5, zorder=3 if hi else 1, solid_capstyle="round")
            if hi or not c.get("many"): ends.append([p[-1], s["n"], hi])
            if hi and (len(c["s"]) == 1 or c.get("many")): ax.annotate(n(p[0][1]), p[0], xytext=(0, 14), textcoords="offset points", size=15, color=dim)
        if c.get("flip"): ax.invert_yaxis()
        else: ax.set_ylim(bottom=min(0, ax.get_ylim()[0]))
        lo, hi_ = ax.get_ylim(); gap = (hi_ - lo) * .19; ends.sort(key=lambda e: (e[0][1] - lo) / (hi_ - lo)); y = None
        for (px, py), name, hi in ends:
            y = py if y is None or (py - y) / gap >= 1 else y + gap
            ax.annotate(n(py) + ("\n" + "\n".join(textwrap.wrap(name, 20)) if len(ends) > 1 else ""), (px, y), xytext=(10, 0), textcoords="offset points", size=17 if hi else 14, weight="bold" if hi else "normal", color=go if hi else dim, va="center", linespacing=1.15, annotation_clip=False)
        a, b = ax.get_xlim(); ax.set_xlim(a, b + (b - a) * (.3 if len(ends) > 1 else .09)); ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(7, integer=True))
        ax.set_xticks([k for k in ax.get_xticks() if a <= k <= max(e[0][0] for e in ends)])
    elif c["k"] == "bars":
        r = c["rows"]; me = next((i for i, q in enumerate(r) if q[2]), -99); ax.bar(range(len(r)), [q[1] for q in r], color=[go if q[2] else soft for q in r], width=.78); ax.set_xticks([]); mx = max(abs(q[1]) for q in r)
        for i, q in enumerate(r):
            if q[2] or (i in (0, len(r) - 1) and abs(i - me) > 7): ax.text(i, max(q[1], 0) + mx * .02, f"{q[0]}\n{n(q[1])}", ha="left" if i < 3 else "right" if i > len(r) - 4 else "center", va="bottom", size=17 if q[2] else 13, weight="bold" if q[2] else "normal", color=go if q[2] else dim, bbox=dict(fc="white", ec="none", pad=1, alpha=.8))
        ax.set_ylim(min(0, min(q[1] for q in r)) * 1.1, mx * 1.28)
    else:
        v = [q for q in c["v"] if q is not None]; i = c.get("hi"); mark = c["v"][i] if isinstance(i, int) else None; who = c["names"][i] + "\n" if isinstance(i, int) and c.get("names") else ""
        ax.scatter(v, [random.Random(k).uniform(-.5, .5) for k in range(len(v))], s=[0 if q == mark else 190 for q in v], color="#9aa39e", alpha=.45, linewidths=0); ax.set_ylim(-1.3, 1.5)
        if mark is not None: ax.scatter([mark], [0], s=420, color=go, zorder=3); ax.annotate(who + n(mark), (mark, .28), ha="right" if mark > (min(v) + max(v)) / 2 else "left", size=19, weight="bold", color=go)
        ax.xaxis.set_major_formatter(lambda q, _: n(q))
    foot = "\n".join(textwrap.wrap(f.get("w") or "", 105)[:2]); fig.text(.05, .095, foot, size=13, color=dim, va="top"); fig.text(.05, .025, "Source: " + f["src"], size=13, color=dim); fig.text(.95, .025, "foreandr.github.io", size=13, color=dim, ha="right")
    fig.savefig(path); plt.close(fig)

def post():
    s = load(); d = json.load(open(os.environ["FINDINGS"])) if os.environ.get("FINDINGS") else json.load(urllib.request.urlopen(f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/desk-data/sentience.json", timeout=60))
    if time.time() - time.mktime(time.strptime(d["made"][:16], "%Y-%m-%dT%H:%M")) > 4 * DAY: raise SystemExit("The findings are over four days old. Not posting.")
    if full(s["posts"], time.time()): return print("Already posted enough for now.")
    f = choose(d["f"], s["posts"])
    if not f: return print("Nothing passed the rules today.")
    text = words(f); os.makedirs(OUT, exist_ok=True); draw(f, f"{OUT}/latest.png"); open(f"{OUT}/latest.txt", "w").write(text); print(text)
    if not LIVE: return print("\nPreview only: X_REFRESH_TOKEN is missing or X_LIVE is not on.")
    m = x("POST", "/media/upload", json={"media": base64.b64encode(open(f"{OUT}/latest.png", "rb").read()).decode(), "media_category": "tweet_image", "media_type": "image/png"})
    r = x("POST", "/tweets", json={"text": text, "media": {"media_ids": [str(m["data"]["id"])]}})
    s["posts"].append({"x": r["data"]["id"], "id": f["id"], "topic": topic(f), "family": family(f), "score": f["s"], "text": text, "at": int(time.time()), "seen": []}); save(s); print("Posted", r["data"]["id"])

def waiting(s, now): return [p for p in s["posts"] if not p.get("deleted") and (a := now - p["at"]) < 14 * DAY and (not p["seen"] or now - p["seen"][-1]["t"] > (2.5 * 3600 if a < 2 * DAY else 23 * 3600))]
def due():
    s = load(); yes = LIVE and (bool(waiting(s, time.time())) if sys.argv[2] == "watch" else not full(s["posts"], time.time()))
    print("signin=" + ("yes" if yes else "no"))

def watch():
    s = load(); now = time.time(); due = waiting(s, now)
    if not (LIVE and due): return print("Nothing to read.")
    got = x("GET", "/tweets", params={"ids": ",".join(p["x"] for p in due[:100]), "tweet.fields": "public_metrics,non_public_metrics"}); gone = {e.get("resource_id") for e in got.get("errors", []) if "not-found" in e.get("type", "")}; got = {t["id"]: t for t in got.get("data", [])}
    for p in due:
        if p["x"] in gone: p["deleted"] = int(now); print("Deleted by Andre:", p["x"])
        if p["x"] in got:
            m = got[p["x"]].get("public_metrics", {}); q = got[p["x"]].get("non_public_metrics", {})
            p["seen"].append({"t": int(now), "views": m.get("impression_count") or q.get("impression_count") or 0, "likes": m.get("like_count", 0), "reposts": m.get("retweet_count", 0) + m.get("quote_count", 0), "replies": m.get("reply_count", 0), "saves": m.get("bookmark_count", 0), "profile": q.get("user_profile_clicks", 0)})
    save(s); print("Read", len(got), "posts")

if __name__ == "__main__": {"post": post, "watch": watch, "due": due, "login": login}[sys.argv[1]]()
