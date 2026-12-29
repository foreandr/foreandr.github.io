"""Find what is trending across tens of thousands of YouTube channels. Plain Python, no AI, no API key.

Every run:
  1. Finds channels: Wikidata's list of YouTube channels, plus channels YouTube recommends beside trending videos.
  2. Reads the newest uploads of every channel that is due, with yt-dlp. Busy channels are due every run.
  3. Opens the most promising recent videos for exact views, likes and comments, and measures growth.
  4. Groups videos from different channels that share headline words into stories.

If YouTube starts refusing requests, the run stops early and publishes what it has.
"""
import collections
import concurrent.futures
import gzip
import http.client
import itertools
import json
import lzma
import math
import re
import sys
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

HOUR, DAY = 3600, 86400
KEEP = 7 * DAY                 # how long a video is followed
MIN_SUBSCRIBERS = 10_000
MAX_CHANNELS = 80_000
NEW_PER_RUN = 1500             # recommended channels added each run
DISCOVER_EVERY = 3 * DAY
PROCESSES, THREADS = 4, 3      # reading pages is mostly parsing, so one process is not enough
SWEEP_SECONDS, DETAIL_SECONDS = 70 * 60, 20 * 60
DETAILS = 6000                 # videos opened for exact numbers each run
AGENT = "foreandr-youtube-trends/1.0 (https://foreandr.github.io)"


class Refused(Exception):
    """YouTube asked for a sign-in or said too many requests."""


class Gone(Exception):
    """The channel was removed."""


# ---------- YouTube

class YouTube:
    def __init__(self):
        self.local = threading.local()

    def tool(self):
        if not hasattr(self.local, "tool"):
            import yt_dlp

            class Quiet:
                def debug(self, _): pass
                info = warning = error = debug

            self.local.tool = yt_dlp.YoutubeDL({
                "quiet": True, "logger": Quiet(), "socket_timeout": 15, "retries": 1, "extractor_retries": 1,
                "extract_flat": True, "playlistend": 30, "extractor_args": {"youtubetab": {"approximate_date": [""]}}})
        return self.local.tool

    def ask(self, action):
        try:
            return action()
        except Exception as problem:
            text = str(problem)
            if re.search(r"confirm you.re not a bot|HTTP Error 429|Too Many Requests", text, re.I):
                raise Refused from None
            if re.search(r"terminated|removed because|does not exist|not available", text, re.I):
                raise Gone from None
            raise

    def uploads(self, channel):
        """Channel name and newest videos. Views are rounded here, and dates are to the hour or day."""
        try:
            page = self.ask(lambda: self.tool().extract_info(f"https://www.youtube.com/channel/{channel}/videos", download=False))
        except (Refused, Gone):
            raise
        except Exception as problem:
            if "does not have a" in str(problem):
                return {"name": "", "videos": []}
            raise
        return {"name": page.get("channel") or "", "videos": [
            {"id": v["id"], "title": v["title"], "posted": int(v["timestamp"]), "views": v["view_count"],
             "seconds": int(v.get("duration") or 0), "live": v.get("live_status") == "is_live"}
            for v in page["entries"] if v and v.get("title") and v.get("timestamp") and v.get("view_count") is not None
            and v.get("live_status") != "is_upcoming"]}

    def details(self, video):
        page = self.ask(lambda: self.tool().get_info_extractor("YoutubeTab")._call_api("next", {"videoId": video}, video))
        return read_details(json.dumps(page))


def amount(text):
    """'5.6K' is 5600."""
    found = re.match(r"([\d.,]+)\s*([KMB]?)", text or "")
    return round(float(found[1].replace(",", "")) * {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}[found[2]]) if found else None


def read_details(page):
    def find(pattern):
        found = re.search(pattern, page)
        return amount(found[1]) if found else None
    return {"views": find(r'"viewCount": \{"simpleText": "([\d,]+)'),
            "likes": find(r"along with ([\d,]+) other"),
            "comments": find(r'"contextualInfo": \{"runs": \[\{"text": "([^"]+)'),
            "subscribers": find(r'"subscriberCountText": \{.{0,200}?"simpleText": "([\d.,]+[KMB]?) subscriber'),
            "channels": set(re.findall(r'"browseId": "(UC[\w-]{22})"', page))}


SITE = None


def read_one(site, kind, item):
    try:
        return item, "read", getattr(site, kind)(item)
    except Refused:
        return item, "refused", None
    except Gone:
        return item, "gone", None
    except Exception as problem:
        return item, "failed", str(problem)[:200]


def read_batch(kind, items):
    """Runs in a helper process."""
    global SITE
    SITE = SITE or YouTube()
    with concurrent.futures.ThreadPoolExecutor(THREADS) as pool:
        return list(pool.map(lambda item: read_one(SITE, kind, item), items))


def spread_out(site, kind, items, seconds, use):
    """Read items in parallel and hand each page to use(). Stops at the time limit or when YouTube refuses."""
    stop, tally, reasons = time.monotonic() + seconds, collections.Counter(), collections.Counter()

    def take(rows):
        for item, outcome, page in rows:
            tally[outcome] += 1
            if outcome in ("read", "gone"):
                use(item, page)
            elif outcome == "failed":
                reasons[re.sub(r"\S*" + re.escape(item) + r"\S*", "ITEM", page)] += 1

    def refused():
        # Failing at nearly everything is a refusal too, whatever YouTube calls it.
        return tally["refused"] >= 20 or tally["failed"] > 40 + tally["read"]

    if not isinstance(site, YouTube):  # tests
        for item in items:
            if not refused():
                take([read_one(site, kind, item)])
        return dict(tally)
    size = THREADS * 4
    batches = iter([items[i:i + size] for i in range(0, len(items), size)])
    with concurrent.futures.ProcessPoolExecutor(PROCESSES) as pool:
        waiting = {pool.submit(read_batch, kind, batch) for batch in itertools.islice(batches, PROCESSES * 2)}
        while waiting:
            done, waiting = concurrent.futures.wait(waiting, return_when=concurrent.futures.FIRST_COMPLETED)
            for job in done:
                take(job.result())
                if time.monotonic() < stop and not refused() and (batch := next(batches, None)):
                    waiting.add(pool.submit(read_batch, kind, batch))
    if reasons:
        print("Failures:", reasons.most_common(3))
    if refused():
        print("::warning::YouTube started refusing requests, so this part stopped early.")
    return dict(tally, skipped=len(items) - sum(tally.values()))


# ---------- 1. finding channels

THEME_WORDS = [  # checked in order against what Wikidata says a channel's owner is
    ("Sports", "football|soccer|basketball|sport|athlete|cricket|baseball|hockey|wrestl|boxer|boxing|martial art|tennis|racing|olympic|rugby|golf"),
    ("Music", "music|singer|rapper|band|record label|songwriter|composer|hip hop|rock|pop|dj|guitarist|orchestra"),
    ("Gaming", "video game|esports|gamer|streamer|game industry"),
    ("News & politics", "news|journalis|politic|government|ministry|broadcaster|television station|television channel|television network|radio station|magazine|activist|parliament|president|lawyer|military"),
    ("Comedy", "comedian|humor|comedy|satir"),
    ("Film & TV", "actor|actress|film|television|animation|cinema|anime|media franchise|voice"),
    ("Science & education", "scien|universit|educat|teacher|museum|academic|engineer|physic|historian|mathemat|space|professor|library"),
    ("Food", "chef|cook|food|restaurant|baker"),
    ("Fashion & beauty", "fashion|model|beauty|make-up|cosmetic"),
    ("Tech", "technolog|software|computer|electronics|programmer"),
    ("Business", "business|bank|finance|entrepreneur|econom|automotive|company|enterprise|corporation"),
    ("Religion", "relig|church|pastor|imam|priest|theolog"),
]
TITLE_WORDS = [  # a clear word in the title beats the channel's own theme
    ("Sports", r"nfl|nba|nhl|mlb|ufc|wwe|fifa|premier league|champions league|touchdown|knockout|goals?|matchday|cricket|la liga|serie a|grand prix|formula 1|playoffs?"),
    ("Gaming", r"minecraft|fortnite|roblox|gta|gameplay|playstation|xbox|nintendo|esports|call of duty|valorant|pok[eé]mon|speedrun|walkthrough"),
    ("Music", r"official (?:music )?video|official audio|lyrics?|lyric video|remix|music video|album|acoustic|karaoke"),
    ("News & politics", r"breaking|election|president|prime minister|parliament|congress|senate|ukraine|gaza|israel|ceasefire|airstrikes?|war|supreme court|protests?|trump|putin|tariffs?|noticias"),
    ("Film & TV", r"(?:official )?(?:teaser |final )?trailer|full movie|episode|netflix|box office"),
    ("Food", r"recipes?|cooking|baking|street food"),
    ("Tech", r"iphone|android|smartphone|laptop|nvidia|artificial intelligence|chatgpt|unboxing"),
]
THEME_WORDS = [(name, re.compile(r"\b(?:" + words + ")", re.I)) for name, words in THEME_WORDS]
TITLE_WORDS = [(name, re.compile(r"(?<!\w)(?:" + words + r")(?!\w)", re.I)) for name, words in TITLE_WORDS]


def owner_theme(labels):
    """The theme most of the owner's descriptions point to."""
    votes = collections.Counter()
    for label in labels:
        votes.update({next((name for name, words in THEME_WORDS if words.search(label)), ""): 1})
    votes.pop("", None)
    return votes.most_common(1)[0][0] if votes else ""


def theme(title, channel_theme):
    return next((name for name, words in TITLE_WORDS if words.search(title)), channel_theme or "Other")


def wikidata(query, opener=urllib.request.urlopen):
    request = urllib.request.Request("https://query.wikidata.org/sparql", data=urllib.parse.urlencode({"query": query}).encode(),
                                     headers={"User-Agent": AGENT, "Accept": "application/sparql-results+json"})
    for wait in (5, 20, 0):
        try:
            with opener(request, timeout=90) as reply:
                rows = json.load(reply)["results"]["bindings"]
            time.sleep(1)
            return [{name: cell["value"] for name, cell in row.items()} for row in rows]
        except (OSError, ValueError, http.client.HTTPException) as problem:
            failure = type(problem).__name__
            time.sleep(wait)
    print(f"::warning::Wikidata did not answer: {failure}")
    return []


def wikidata_channels(ask=wikidata):
    found, owners = {}, collections.defaultdict(list)
    bounds = [MIN_SUBSCRIBERS, 20_000, 50_000, 100_000, 200_000, 500_000, 1_500_000, 10 ** 12]
    for low, high in zip(bounds, bounds[1:]):
        for row in ask(f"SELECT ?i ?c ?n {{?i p:P2397 ?s. ?s ps:P2397 ?c; pq:P3744 ?n. FILTER(?n>={low} && ?n<{high})}}"):
            if re.fullmatch(r"UC[\w-]{22}", row["c"]):
                entry = found.setdefault(row["c"], {"s": 0, "c": "", "th": ""})
                entry["s"] = max(entry["s"], int(float(row["n"])))
                owners[row["i"].rsplit("/", 1)[-1]].append(row["c"])

    def chunked(items, query, size=400):
        items = sorted(item for item in items if re.fullmatch(r"Q\d+", item))
        for start in range(0, len(items), size):
            yield from ask(query.replace("ITEMS", " ".join("wd:" + item for item in items[start:start + size])))

    # Small batches, because Wikidata times out when asked about everyone at once.
    kinds = collections.defaultdict(set)
    for row in chunked(owners, "SELECT DISTINCT ?i ?co ?y {VALUES ?i {ITEMS} {?i wdt:P17|wdt:P27|wdt:P495 ?x. ?x wdt:P297 ?co} "
                               "UNION {?i wdt:P106|wdt:P31|wdt:P136|wdt:P452 ?y}}"):
        owner = row["i"].rsplit("/", 1)[-1]
        if "co" in row:
            for channel in owners[owner]:
                found[channel]["c"] = found[channel]["c"] or row["co"]
        elif "y" in row:
            kinds[owner].add(row["y"].rsplit("/", 1)[-1])
    labels = {row["y"].rsplit("/", 1)[-1]: row["l"] for row in chunked(
        {kind for group in kinds.values() for kind in group}, 'SELECT ?y ?l {VALUES ?y {ITEMS} ?y rdfs:label ?l. FILTER(LANG(?l)="en")}')}
    for owner, group in kinds.items():
        for channel in owners[owner]:
            found[channel]["th"] = found[channel]["th"] or owner_theme(labels.get(kind, "") for kind in group)
    print(f"{sum(bool(e['th']) for e in found.values())} have a theme and {sum(bool(e['c']) for e in found.values())} a country.")
    return found


def add_channel(state, channel, **known):
    if channel in state["channels"]:
        state["channels"][channel].update({k: v for k, v in known.items() if v})
    elif channel not in state["gone"] and len(state["channels"]) < MAX_CHANNELS:
        state["channels"][channel] = {"s": 0, "t": "", "c": "", "th": "", "k": 0, "p": 0, **known}


# ---------- 2. new uploads

def due(entry, now):
    """Channels that posted lately are read every run. Quiet ones are only looked in on."""
    quiet = now - entry["p"]
    wait = 0 if quiet < 3 * DAY else DAY / 2 if quiet < 30 * DAY else 3 * DAY if quiet < 180 * DAY else 14 * DAY
    return now - entry["k"] >= wait


def sweep(site, state, now, seconds):
    def use(channel, page):
        entry = state["channels"][channel]
        if page is None:
            entry["gone"] = True
            return
        entry["k"], entry["t"] = now, page["name"] or entry["t"]
        entry["p"] = max((v["posted"] for v in page["videos"]), default=entry["p"])
        for video in page["videos"]:
            if video["posted"] > now - KEEP:
                save_video(state, channel, video, now)
    # Never read first, then whoever has waited longest; bigger channels break ties.
    queue = sorted((c for c, e in state["channels"].items() if due(e, now)),
                   key=lambda c: (state["channels"][c]["k"], -state["channels"][c]["s"]))
    print(f"Reading {len(queue)} of {len(state['channels'])} channels.", flush=True)
    result = spread_out(site, "uploads", queue, seconds, use)
    for channel in [c for c, e in state["channels"].items() if e.get("gone")]:
        del state["channels"][channel]
        state["gone"].append(channel)
    return result


def save_video(state, channel, video, now):
    old = state["videos"].get(video["id"])
    if old:
        # Rounded views only replace exact ones when they are clearly ahead. The first date is the closest.
        old.update(t=video["title"], v=max(old["v"], video["views"]), live=video["live"])
        return
    state["videos"][video["id"]] = {"t": video["title"], "ch": channel, "p": min(video["posted"], now), "v": video["views"],
                                    "l": None, "c": None, "k": now, "d": video["seconds"], "live": video["live"]}


# ---------- 3. exact numbers

def worth_opening(state, now, limit):
    """Videos gaining the most for their age, and the ones that have waited longest."""
    def weight(i):
        v = state["videos"][i]
        return (v["v"] + 300) / max(1, (now - v["p"]) / HOUR) * (1 + (now - v.get("x", v["p"])) / (6 * HOUR))
    return sorted(state["videos"], key=weight, reverse=True)[:limit]


def open_videos(site, state, now, seconds):
    recommended = collections.Counter()

    def use(i, page):
        video = state["videos"][i]
        if page is None or page["views"] is None:
            return
        if "e" in video and now - video["x"] >= HOUR / 2:
            video["g"] = round(max(0, page["views"] - video["e"]) * HOUR / (now - video["x"]))
        video.update(v=page["views"], e=page["views"], x=now, k=now, l=page["likes"], c=page["comments"])
        if page["subscribers"]:
            state["channels"].get(video["ch"], {})["s"] = page["subscribers"]
        recommended.update(page["channels"])
    result = spread_out(site, "details", worth_opening(state, now, DETAILS), seconds, use)
    new = [c for c, _ in recommended.most_common() if c not in state["channels"]][:NEW_PER_RUN]
    for channel in new:
        add_channel(state, channel)
    return result, len(new)


# ---------- 4. stories

STOP = set("""the and for with you your this that from are was were has have had not but how why what when who will can all out new now
its his her they them their our more most just about into over after before than then here there get got one two day video official live full
shorts short episode part vs ft feat best top first last ever ive dont cant part2 trailer teaser highlights update news today breaking watch
latest reaction review vlog music song audio lyrics lyric clip hd 4k forecast 2025 2026 2027 que los las del por con para una como mas pero sin sobre
este esta hoy der die das und ist mit von ein eine les des une est pour dans sur avec qui pas dos uma com não nao mais por video vídeo oficial
yang dan ini itu dengan untuk viral know need needs far too details way collection special report says said good songs song kids cartoon lyrical
nonstop jukebox hits party episodes season season1 clips compilation make makes made see really ever never every some back take again still
think want going did does doing during while year years week month minutes hours days time end start look world people man woman life things
december dec january jan monday tuesday wednesday thursday friday saturday sunday diciembre dezembro décembre aralık bölüm fragmanı
hai hain mein aur kya film movie teaser scene scenes behind bts funniest moments explained interview podcast night morning evening tonight في من على""".split())
# Letters, plus the vowel signs that Hindi, Bengali, Thai, Arabic and Hebrew write as separate marks.
MARKS = "\u0300-\u036f\u0591-\u05c7\u0610-\u061a\u064b-\u065f\u0900-\u0903\u093a-\u094f\u0951-\u0957\u0962\u0963\u0981-\u0983\u09bc-\u09cd\u09d7\u0a01-\u0dff\u0e31-\u0e4e\u200c\u200d"
WORD = re.compile(rf"[^\W_][\w'{MARKS}]*")


def words(title):
    text = re.sub(r"https?://\S+|[#@]\w+", " ", title.lower()).replace("’", "'")
    found = [re.sub(r"'s$|'", "", w) for w in WORD.findall(text)]
    return {w for w in found if len(w) > (2 if w[0].isascii() else 1) and w not in STOP and not w.isdigit()}


def timeline(rows, now, hours, step=6):
    """Videos posted in each six hours, oldest first."""
    bins = [0] * (hours // step)
    for r in rows:
        bins[-1 - min(len(bins) - 1, int(max(0, now - r["p"]) / HOUR / step))] += 1
    return bins


def join(groups, bags, worth):
    """Second pass: compare whole groups, so the pieces of one big story meet."""
    vectors, by_word = {}, collections.defaultdict(list)
    for lead in sorted((g for g in groups if len(groups[g]["ids"]) > 1), key=lambda g: -len(groups[g]["ids"])):
        ids = groups[lead]["ids"]
        # Only words most of the group shares.
        tally = collections.Counter(w for i in ids for w in bags[i] if w in worth)
        vector = {w: worth[w] * n / len(ids) for w, n in tally.items() if n > 1 and n >= len(ids) * .3}
        size = math.sqrt(sum(x * x for x in vector.values()))
        if len(vector) < 2:
            continue
        near = collections.Counter()
        for w in vector:
            for other in by_word[w]:
                near[other] += 1
        best, score = None, .5
        for other, same in near.items():
            if same > 1:
                alike = sum(x * vectors[other][0].get(w, 0) for w, x in vector.items()) / (size * vectors[other][1])
                if alike > score:
                    best, score = other, alike
        if best:
            groups[best]["ids"] += ids
            del groups[lead]
        else:
            vectors[lead] = vector, size
            for w in vector:
                by_word[w].append(lead)


def surges(videos, now, hours=72):
    """How many times more channels use each word now than earlier in the week.

    Only channels with videos from both periods count, or busy channels, whose older uploads
    we never saw, would make every news word look new.
    """
    cut = now - hours * HOUR
    sides = [collections.defaultdict(set), collections.defaultdict(set)]
    seen = [set(), set()]
    for v in videos.values():
        seen[v["p"] > cut].add(v["ch"])
    both = seen[0] & seen[1]
    for v in videos.values():
        if v["ch"] in both:
            for word in words(v["t"]):
                sides[v["p"] > cut][word].add(v["ch"])
    # With little history there is nothing to compare, so nothing is ruled out.
    if len(both) < 200:
        return None
    return {word: len(now_using) / (len(sides[0].get(word, ())) + 2) for word, now_using in sides[1].items()}


def names(videos):
    """Words written with a capital even in sentence-case titles: people, places, brands."""
    upper, seen = collections.Counter(), collections.Counter()
    for v in videos.values():
        title = [w.strip("'") for w in re.findall(r"[^\W\d_][\w']*", v["t"].replace("’", "'"))]
        if sum(w[0].islower() for w in title if len(w) > 3) < 3:
            continue  # Title Case and ALL CAPS say nothing
        for word in title[1:]:
            low = re.sub(r"'s$|'", "", word.lower())
            seen[low] += 1
            upper[low] += word[0].isupper()
    return {w for w, n in seen.items() if n >= 5 and upper[w] / n > .85}


def gather(groups, recent, bags, surge, proper):
    """Third pass: a name that suddenly appears everywhere is one big event, so its pieces go together.

    Returns the pieces of each gathered story, as (lead, size), so the page can list its angles.
    """
    users = collections.defaultdict(set)
    for i, bag in bags.items():
        for word in bag & proper:
            users[word].add(i)
    channels = {w: len({recent[i]["ch"] for i in ids}) for w, ids in users.items()}
    anchors = sorted((w for w in users if channels[w] >= 30 and surge.get(w, 0) >= 4), key=lambda w: -channels[w])
    parent = {}
    for n, word in enumerate(anchors):  # "havana" mostly appears with "cuba", so it is the same event
        parent[word] = word
        for bigger in anchors[:n]:
            if parent[bigger] == bigger and (len(users[word] & users[bigger]) >= .4 * len(users[word])
                                             or len(bigger) > 3 and word.startswith(bigger)):
                parent[word] = bigger
                break
    pieces = collections.defaultdict(list)
    for lead, group in groups.items():
        votes = collections.Counter(w for i in group["ids"] for w in {parent[a] for a in bags[i] if a in parent})
        if votes and votes.most_common(1)[0][1] >= .5 * len(group["ids"]):
            pieces[votes.most_common(1)[0][0]].append(lead)
    angles = {}
    for leads in pieces.values():
        leads.sort(key=lambda g: -len({recent[i]["ch"] for i in groups[g]["ids"]}))
        main = leads[0]
        angles[main] = [list(groups[g]["ids"]) for g in leads]
        for other in leads[1:]:
            groups[main]["ids"] += groups[other]["ids"]
            del groups[other]
    return angles


def rising(videos, now, surge, proper, hours=72):
    """Names more channels are using now than earlier in the week, for the chart."""
    cut, sides = now - hours * HOUR, [collections.defaultdict(set), collections.defaultdict(set)]
    titles = collections.defaultdict(set)
    for i, v in videos.items():
        for word in words(v["t"]) & proper:
            sides[v["p"] > cut][word].add(v["ch"])
            if v["p"] > cut:
                titles[word].add(i)
    found = sorted((w for w, c in sides[1].items() if len(c) >= 25 and (len(w) > 3 or not w.isascii()) and surge.get(w, 0) >= 1.5 and len(c) >= 2 * len(sides[0][w])),
                   key=lambda w: -len(sides[1][w]))
    kept = {}
    for word in found:  # a word that rides along with a bigger one is the same news
        partner = next((k for k in kept if len(titles[word] & titles[k]) >= .4 * len(titles[word]) or word.startswith(k)), None)
        if not partner:
            kept[word] = word
        elif len(titles[word] & titles[partner]) >= .6 * len(titles[partner]) and kept[partner] == partner:
            kept[partner] = f"{partner} {word}"  # "sheikh" and "hasina"
    return [{"word": label, "now": len(sides[1][w]), "before": len(sides[0][w])} for w, label in list(kept.items())[:12]]


def find_stories(videos, now, hours=72):
    """Videos join the closest bigger one when their titles share at least two telling words."""
    recent = {i: v for i, v in videos.items() if v["p"] > now - hours * HOUR}
    bags = {i: words(v["t"]) for i, v in recent.items()}
    # Count channels, not videos, so one channel's repeated series name is not a trend.
    users = collections.defaultdict(set)
    for i, bag in bags.items():
        for word in bag:
            users[word].add(recent[i]["ch"])
    total = max(2, len({v["ch"] for v in recent.values()}))
    worth = {w: math.log(total / len(c)) for w, c in users.items() if 2 <= len(c) <= max(20, total * .15)}
    leads, groups = collections.defaultdict(list), {}
    for i in sorted(recent, key=lambda i: -recent[i]["v"]):
        bag = {w for w in bags[i] if w in worth}
        if len(bag) < 2:
            continue
        size = math.sqrt(sum(worth[w] ** 2 for w in bag))
        shared = collections.Counter()
        for w in bag:
            for lead in leads[w]:
                shared[lead] += 1
        best, score = None, .42
        for lead, same in shared.items():
            if same < 2:
                continue
            other = groups[lead]
            near = sum(worth[w] ** 2 for w in bag & other["bag"]) / (size * other["size"])
            if near > score:
                best, score = lead, near
        if best:
            groups[best]["ids"].append(i)
        else:
            groups[i] = {"bag": bag, "size": size, "ids": [i]}
            for w in bag:
                leads[w].append(i)
    join(groups, bags, worth)
    surge, angles = surges(videos, now, hours), {}
    if surge:
        angles = gather(groups, recent, bags, surge, names(recent))

    def typical(ids, top=8):
        """The most ordinary headline in a group, not the loudest."""
        shared = {w for w, _ in collections.Counter(w for i in ids for w in bags[i] if w in worth).most_common(top)}
        return max(ids, key=lambda i: (len(shared & bags[i]) / (len(bags[i]) + 3), recent[i]["v"]))
    stories = []
    for lead, group in groups.items():
        rows = [recent[i] for i in group["ids"]]
        channels = {r["ch"] for r in rows}
        if len(channels) < 3:
            continue
        tally = collections.Counter(w for i in group["ids"] for w in bags[i] if w in worth)
        # Weekly formats and evergreen topics share words too. A story needs one that is new this week.
        common = [w for w, n in tally.items() if n >= .4 * len(rows)]
        if surge and max((surge.get(w, 0) for w in common), default=0) < 1.5:
            continue
        parts = [ids for ids in angles.get(lead, []) if len({recent[i]["ch"] for i in ids}) >= 3][:8]
        stories.append({"id": lead, "title": recent[typical(group["ids"], 4 if parts else 8)]["t"], "words": sorted(tally, key=lambda w: (-tally[w], -worth[w], w))[:4],
                        "theme": (collections.Counter(r["th"] for r in rows if r["th"] != "Other") or collections.Counter(["Other"])).most_common(1)[0][0],
                        "channels": len(channels), "count": len(rows), "views": sum(r["v"] for r in rows),
                        "comments": sum(r["c"] or 0 for r in rows), "gain": sum(r.get("g", 0) for r in rows),
                        "newest": max(r["p"] for r in rows), "timeline": timeline(rows, now, hours), "videos": sorted(group["ids"], key=lambda i: -recent[i]["v"])[:12],
                        "angles": [{"title": recent[typical(ids)]["t"], "channels": len({recent[i]["ch"] for i in ids}),
                                    "videos": sorted(ids, key=lambda i: -recent[i]["v"])[:6]} for ids in parts[1:]]})
    return sorted(stories, key=lambda s: (-s["channels"], -s["views"]))[:300]


# ---------- output

def published(state, now):
    # A channel Wikidata says nothing about takes the theme its own titles point to most.
    votes = collections.defaultdict(collections.Counter)
    for v in state["videos"].values():
        votes[v["ch"]][theme(v["t"], "")] += 1

    def of(channel):
        known = state["channels"].get(channel, {})
        if known.get("th"):
            return known["th"]
        named = theme(known.get("t", ""), "") if re.search(r"\w", known.get("t", "")) else "Other"
        if named != "Other":
            return named
        if re.search(r"\b(?:news|noticias|khobor|samachar|haber|berita|tv)\b", known.get("t", ""), re.I):
            return "News & politics"
        counts = votes[channel]
        best = max((c for c in counts if c != "Other"), key=counts.get, default="")
        return best if best and counts[best] >= max(2, .2 * sum(counts.values())) else ""
    themes = {channel: of(channel) for channel in votes}
    videos = {i: {**v, "th": theme(v["t"], themes[v["ch"]])} for i, v in state["videos"].items()}
    keep = set()
    def best(pool, limit):
        for field in ("v", "c", "l", "g"):
            keep.update(sorted(pool, key=lambda i: -(videos[i].get(field) or 0))[:limit])
    for hours in (6, 24, 48, 168):
        pool = [i for i, v in videos.items() if v["p"] > now - hours * HOUR]
        best(pool, 150)
        by_theme = collections.defaultdict(list)
        for i in pool:
            by_theme[videos[i]["th"]].append(i)
        for group in by_theme.values():
            best(group, 25)
    # Videos far bigger than their channel.
    def reach(i):
        return videos[i]["v"] / max(1000, state["channels"].get(videos[i]["ch"], {}).get("s") or 1000)
    keep.update(sorted((i for i in videos if videos[i]["v"] >= 20_000), key=reach, reverse=True)[:200])
    stories = find_stories(videos, now)
    for story in stories:
        keep.update(story["videos"])
        for angle in story["angles"]:
            keep.update(angle["videos"])
    rows = []
    for i in keep:
        v = videos[i]
        channel = state["channels"].get(v["ch"], {})
        rows.append({"id": i, "title": v["t"], "channel": channel.get("t") or "Unknown channel", "channelId": v["ch"], "subs": channel.get("s", 0),
                     "country": channel.get("c", ""), "posted": v["p"], "views": v["v"], "likes": v["l"], "comments": v["c"],
                     "gain": v.get("g"), "checked": v["k"], "theme": v["th"], "seconds": v["d"], "live": v["live"]})
    return {"updatedAt": now, "channels": len(state["channels"]), "read": sum(c["k"] > 0 for c in state["channels"].values()),
            "tracked": len(videos), "rising": rising(videos, now, surges(videos, now) or {}, names(videos)),
            "themes": theme_totals(videos, now), "videos": sorted(rows, key=lambda r: -r["views"]), "stories": stories}


def theme_totals(videos, now):
    """Videos and views per theme over two days, for the chart."""
    totals = collections.defaultdict(lambda: [0, 0])
    for v in videos.values():
        if v["p"] > now - 2 * DAY:
            totals[v["th"]][0] += 1
            totals[v["th"]][1] += v["v"]
    return [{"theme": name, "videos": n, "views": views} for name, (n, views) in sorted(totals.items(), key=lambda x: -x[1][1])]


# ---------- saving

def columns(table):
    """{id: {field: value}} as one list per field. Alike values sit together, so it compresses far better."""
    fields = sorted({name for row in table.values() for name in row})
    return {"ids": list(table), "fields": {name: [row.get(name) for row in table.values()] for name in fields}}


def rebuild(saved, required=()):
    fields = saved["fields"]
    # A missing field was saved as null. Likes and comments really can be null.
    return {i: {name: values[n] for name, values in fields.items() if values[n] is not None or name in required}
            for n, i in enumerate(saved["ids"])}


def save(state, path):
    videos = dict(sorted(state["videos"].items(), key=lambda x: (x[1]["ch"], -x[1]["p"])))
    order = {channel: n for n, channel in enumerate(state["channels"])}
    packed = {**state, "channels": columns(state["channels"]),
              "videos": columns({i: {**v, "ch": order[v["ch"]]} for i, v in videos.items()})}
    path.write_bytes(lzma.compress(json.dumps(packed, ensure_ascii=False, separators=(",", ":")).encode(), preset=9))


def load(folder):
    path, old = folder / "state.json.xz", folder / "state.json.gz"
    if path.exists():
        state = json.loads(lzma.decompress(path.read_bytes()))
        channels = state["channels"]["ids"]
        state["channels"] = rebuild(state["channels"])
        state["videos"] = rebuild(state["videos"], ("l", "c"))
        for v in state["videos"].values():
            v["ch"] = channels[v["ch"]]
        return state
    if old.exists():
        return json.loads(gzip.decompress(old.read_bytes()))
    return {"channels": {}, "videos": {}, "gone": []}


def collect(state, site, now, find=wikidata_channels, sweep_seconds=SWEEP_SECONDS, detail_seconds=DETAIL_SECONDS):
    known = min(sum(bool(c[field]) for c in state["channels"].values()) for field in ("th", "c"))
    if now - state.get("discovered", 0) > DISCOVER_EVERY or known < len(state["channels"]) / 5:
        found = find()
        for channel, known in found.items():
            add_channel(state, channel, **known)
        if len(found) > 1000:
            state["discovered"] = now
        print(f"Wikidata lists {len(found)} channels.", flush=True)
    state["videos"] = {i: v for i, v in state["videos"].items() if v["p"] > now - KEEP}
    print("Channels:", sweep(site, state, now, sweep_seconds), flush=True)
    state["videos"] = {i: v for i, v in state["videos"].items() if v["ch"] in state["channels"]}
    result, new = open_videos(site, state, now, detail_seconds)
    print("Videos:", result, f"{new} new channels found.", flush=True)
    return published(state, now)


def main(folder, *limits):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    state = load(folder)
    result = collect(state, YouTube(), int(time.time()), **dict(zip(("sweep_seconds", "detail_seconds"), map(int, limits))))
    if not result["videos"]:
        raise SystemExit("No videos were collected.")
    save(state, folder / "state.json.xz")
    for old in ("state.json.gz", "trends.json"):
        (folder / old).unlink(missing_ok=True)
    # The page unpacks this itself.
    (folder / "trends.json.gz").write_bytes(gzip.compress(json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
    print(f"Published {len(result['videos'])} videos and {len(result['stories'])} stories from {len(state['videos'])} recent videos.")


if __name__ == "__main__":
    main(*sys.argv[1:])
