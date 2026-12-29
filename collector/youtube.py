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
import json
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
WORKERS = 8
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


def spread_out(work, items, seconds):
    """Run work over items in parallel. Stops at the time limit, or once YouTube keeps refusing."""
    stop, refused, lock = time.monotonic() + seconds, [0], threading.Lock()

    def one(item):
        if time.monotonic() > stop or refused[0] >= 20:
            return "skipped"
        try:
            work(item)
            return "read"
        except Refused:
            with lock:
                refused[0] += 1
            return "refused"
        except Exception as problem:
            return type(problem).__name__
    with concurrent.futures.ThreadPoolExecutor(WORKERS) as pool:
        tally = collections.Counter(pool.map(one, items))
    if refused[0] >= 20:
        print("::warning::YouTube started refusing requests, so this part stopped early.")
    return dict(tally)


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
        except (OSError, ValueError) as problem:
            failure = type(problem).__name__
            time.sleep(wait)
    print(f"::warning::Wikidata did not answer: {failure}")
    return []


def wikidata_channels(ask=wikidata):
    found, kinds = {}, collections.defaultdict(set)
    bounds = [MIN_SUBSCRIBERS, 20_000, 50_000, 100_000, 200_000, 500_000, 1_500_000, 10 ** 12]
    for low, high in zip(bounds, bounds[1:]):
        base = f"?i p:P2397 ?s. ?s ps:P2397 ?c; pq:P3744 ?n. FILTER(?n>={low} && ?n<{high})"
        for row in ask(f"SELECT ?c ?n {{{base}}}"):
            if re.fullmatch(r"UC[\w-]{22}", row["c"]):
                entry = found.setdefault(row["c"], {"s": 0, "c": "", "th": ""})
                entry["s"] = max(entry["s"], int(float(row["n"])))
        for row in ask(f"SELECT DISTINCT ?c ?co {{{base} ?i wdt:P17|wdt:P27|wdt:P495 ?x. ?x wdt:P297 ?co}}"):
            if row["c"] in found:
                found[row["c"]]["c"] = found[row["c"]]["c"] or row["co"]
        for row in ask(f"SELECT DISTINCT ?c ?y {{{base} ?i wdt:P106|wdt:P31|wdt:P136|wdt:P452 ?y}}"):
            kinds[row["c"]].add(row["y"].rsplit("/", 1)[-1])
    every = sorted({kind for group in kinds.values() for kind in group if kind.startswith("Q")})
    labels = {}
    for start in range(0, len(every), 400):
        values = " ".join("wd:" + kind for kind in every[start:start + 400])
        for row in ask(f'SELECT ?y ?l {{VALUES ?y {{{values}}} ?y rdfs:label ?l. FILTER(LANG(?l)="en")}}'):
            labels[row["y"].rsplit("/", 1)[-1]] = row["l"]
    for channel, group in kinds.items():
        if channel in found:
            found[channel]["th"] = owner_theme(labels.get(kind, "") for kind in group)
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
    def read(channel):
        entry = state["channels"][channel]
        try:
            page = site.uploads(channel)
        except Gone:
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
    result = spread_out(read, queue, seconds)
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
    recommended, lock = collections.Counter(), threading.Lock()

    def read(i):
        video, page = state["videos"][i], site.details(i)
        if page["views"] is None:
            return
        if "e" in video and now - video["x"] >= HOUR / 2:
            video["g"] = round(max(0, page["views"] - video["e"]) * HOUR / (now - video["x"]))
        video.update(v=page["views"], e=page["views"], x=now, k=now, l=page["likes"], c=page["comments"])
        if page["subscribers"]:
            state["channels"].get(video["ch"], {})["s"] = page["subscribers"]
        with lock:
            recommended.update(page["channels"])
    result = spread_out(read, worth_opening(state, now, DETAILS), seconds)
    new = [c for c, _ in recommended.most_common() if c not in state["channels"]][:NEW_PER_RUN]
    for channel in new:
        add_channel(state, channel)
    return result, len(new)


# ---------- 4. stories

STOP = set("""the and for with you your this that from are was were has have had not but how why what when who will can all out new now
its his her they them their our more most just about into over after before than then here there get got one two day video official live full
shorts short episode part vs ft feat best top first last ever ive dont cant part2 trailer teaser highlights update news today breaking watch
latest reaction review vlog music song audio lyrics lyric clip hd 4k 2025 2026 2027 que los las del por con para una como mas pero sin sobre
este esta hoy der die das und ist mit von ein eine les des une est pour dans sur avec qui pas dos uma com não nao mais por video vídeo oficial
yang dan ini itu dengan untuk viral""".split())


def words(title):
    text = re.sub(r"https?://\S+|[#@]\w+", " ", title.lower()).replace("’", "'")
    found = [re.sub(r"'s$|'", "", w) for w in re.findall(r"[^\W_][\w']*", text)]
    return {w for w in found if (len(w) > 2 or not w.isascii()) and w not in STOP and not w.isdigit()}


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
    worth = {w: math.log(total / len(c)) for w, c in users.items() if 2 <= len(c) <= max(20, total * .05)}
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
    stories = []
    for lead, group in groups.items():
        rows = [recent[i] for i in group["ids"]]
        channels = {r["ch"] for r in rows}
        if len(channels) < 3:
            continue
        tally = collections.Counter(w for i in group["ids"] for w in group["bag"] & bags[i])
        stories.append({"id": lead, "title": recent[lead]["t"], "words": sorted(tally, key=lambda w: (-tally[w], -worth[w], w))[:4],
                        "theme": (collections.Counter(r["th"] for r in rows if r["th"] != "Other") or collections.Counter(["Other"])).most_common(1)[0][0],
                        "channels": len(channels), "count": len(rows), "views": sum(r["v"] for r in rows),
                        "comments": sum(r["c"] or 0 for r in rows), "gain": sum(r.get("g", 0) for r in rows),
                        "newest": max(r["p"] for r in rows), "videos": group["ids"][:12]})
    return sorted(stories, key=lambda s: (-s["channels"], -s["views"]))[:300]


# ---------- output

def published(state, now):
    videos = {i: {**v, "th": theme(v["t"], state["channels"].get(v["ch"], {}).get("th"))} for i, v in state["videos"].items()}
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
    rows = []
    for i in keep:
        v = videos[i]
        channel = state["channels"].get(v["ch"], {})
        rows.append({"id": i, "title": v["t"], "channel": channel.get("t") or "Unknown channel", "channelId": v["ch"], "subs": channel.get("s", 0),
                     "country": channel.get("c", ""), "posted": v["p"], "views": v["v"], "likes": v["l"], "comments": v["c"],
                     "gain": v.get("g"), "checked": v["k"], "theme": v["th"], "seconds": v["d"], "live": v["live"]})
    return {"updatedAt": now, "channels": len(state["channels"]), "read": sum(c["k"] > 0 for c in state["channels"].values()),
            "tracked": len(videos), "videos": sorted(rows, key=lambda r: -r["views"]), "stories": stories}


def collect(state, site, now, find=wikidata_channels, sweep_seconds=SWEEP_SECONDS, detail_seconds=DETAIL_SECONDS):
    if now - state.get("discovered", 0) > DISCOVER_EVERY:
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
    saved = folder / "state.json.gz"
    state = json.loads(gzip.decompress(saved.read_bytes())) if saved.exists() else {"channels": {}, "videos": {}, "gone": []}
    result = collect(state, YouTube(), int(time.time()), **dict(zip(("sweep_seconds", "detail_seconds"), map(int, limits))))
    if not result["videos"]:
        raise SystemExit("No videos were collected.")
    saved.write_bytes(gzip.compress(json.dumps(state, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
    (folder / "trends.json").write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"Published {len(result['videos'])} videos and {len(result['stories'])} stories from {len(state['videos'])} recent videos.")


if __name__ == "__main__":
    main(*sys.argv[1:])
