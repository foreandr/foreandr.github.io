"""Find what is trending across tens of thousands of YouTube channels. Plain Python, no AI.

Every run:
  1. Finds channels: Wikidata's list of YouTube channels, plus YouTube's own popular charts.
  2. Asks for every channel's video count, 50 channels per request, to see who uploaded.
  3. Reads the newest uploads of those channels.
  4. Refreshes views, likes and comments on recent videos, and measures how fast they grow.
  5. Groups videos from different channels that share headline words into stories.

Needs a free YouTube Data API key in YOUTUBE_API_KEY. The free allowance is 10,000 units a day
and every request here costs one unit, so each run spends only its share of what is left.
"""
import collections
import datetime
import gzip
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

HOUR, DAY = 3600, 86400
DAILY_UNITS = 9500          # of 10,000, leaving room for a run by hand
RUNS_PER_DAY = 6
KEEP = 7 * DAY              # how long a video is followed
MIN_SUBSCRIBERS = 30_000
DISCOVER_EVERY = 3 * DAY
REGIONS = "US CA GB AU IN PK NG ZA IE DE FR ES IT NL PL SE TR UA BR MX AR CO JP KR ID PH EG SA".split()
THEMES = {"1": "Film & animation", "2": "Cars", "10": "Music", "15": "Pets & animals", "17": "Sports", "19": "Travel & events",
          "20": "Gaming", "22": "People & blogs", "23": "Comedy", "24": "Entertainment", "25": "News & politics",
          "26": "How-to & style", "27": "Education", "28": "Science & tech", "29": "Nonprofits & activism"}
AGENT = "foreandr-youtube-trends/1.0 (https://foreandr.github.io)"


class OutOfUnits(Exception):
    pass


class Api:
    """Counts units, stops at the limit, and never prints the key."""

    def __init__(self, key, limit, opener=urllib.request.urlopen):
        self.key, self.limit, self.used, self.open = key, limit, 0, opener

    def get(self, path, **params):
        if self.used >= self.limit:
            raise OutOfUnits
        url = f"https://www.googleapis.com/youtube/v3/{path}?" + urllib.parse.urlencode(params)
        request = urllib.request.Request(url, headers={"X-Goog-Api-Key": self.key, "User-Agent": AGENT})
        for attempt in range(3):
            self.used += 1
            try:
                with self.open(request, timeout=20) as reply:
                    return json.load(reply)
            except urllib.error.HTTPError as problem:
                try:
                    reason = json.loads(problem.read())["error"]["errors"][0]["reason"]
                except (ValueError, KeyError, IndexError):
                    reason = ""
                if reason in ("quotaExceeded", "dailyLimitExceeded"):
                    raise OutOfUnits from None
                if problem.code == 404:
                    return {"items": []}
                if problem.code < 500 and reason not in ("rateLimitExceeded", "userRateLimitExceeded"):
                    raise RuntimeError(f"YouTube refused {path}: {problem.code} {reason}") from None
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                pass
            time.sleep(2 ** attempt)
        return {"items": []}


def chunks(items, size=50):
    items = list(items)
    return (items[i:i + size] for i in range(0, len(items), size))


def count(box, name):
    """YouTube sends numbers as text and leaves out hidden ones."""
    return int(box[name]) if name in box else None


def seconds(text):
    found = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", text or "")
    if not found:
        return 0
    d, h, m, s = (int(part or 0) for part in found.groups())
    return d * DAY + h * HOUR + m * 60 + s


def stamp(text):
    return int(datetime.datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp())


# ---------- 1. finding channels

def wikidata_channels(opener=urllib.request.urlopen):
    found = {}
    bounds = [30_000, 100_000, 300_000, 1_000_000, 10 ** 12]
    for low, high in zip(bounds, bounds[1:]):
        query = ("SELECT ?c ?n {?i p:P2397 ?s. ?s ps:P2397 ?c; pq:P3744 ?n. "
                 f"FILTER(?n>={low} && ?n<{high})}}")
        request = urllib.request.Request("https://query.wikidata.org/sparql?query=" + urllib.parse.quote(query),
                                         headers={"User-Agent": AGENT, "Accept": "application/sparql-results+json"})
        try:
            with opener(request, timeout=90) as reply:
                rows = json.load(reply)["results"]["bindings"]
        except (OSError, ValueError) as problem:
            print(f"::warning::Wikidata did not answer for {low}+: {type(problem).__name__}")
            continue
        for row in rows:
            channel = row["c"]["value"]
            if re.fullmatch(r"UC[\w-]{22}", channel):
                found[channel] = max(found.get(channel, 0), int(float(row["n"]["value"])))
        time.sleep(2)
    return found


def add_channel(state, channel, subscribers=0):
    state["channels"].setdefault(channel, {"s": subscribers, "n": None, "t": "", "c": ""})


def read_charts(api, state, now):
    for region in REGIONS:
        reply = api.get("videos", part="snippet,statistics,contentDetails", chart="mostPopular", regionCode=region, maxResults=50)
        for item in reply.get("items", []):
            add_channel(state, item["snippet"]["channelId"])
            save_video(state, item, now)


# ---------- 2 and 3. who uploaded, and what

def sweep(api, state):
    """Channels whose video count went up since last time, and channels seen for the first time."""
    changed, first = [], []
    ordered = sorted(state["channels"], key=lambda c: -state["channels"][c]["s"])
    for group in chunks(ordered):
        reply = api.get("channels", part="snippet,statistics", id=",".join(group), maxResults=50)
        for item in reply.get("items", []):
            entry, numbers = state["channels"][item["id"]], item["statistics"]
            videos = count(numbers, "videoCount") or 0
            entry.update(s=count(numbers, "subscriberCount") or 0, t=item["snippet"]["title"], c=item["snippet"].get("country", ""))
            entry["seen"] = videos
            if entry["n"] is None:
                entry["n"] = videos  # watched from now on, whether or not there are units left to read it today
                first.append(item["id"])
            elif videos > entry["n"]:
                changed.append(item["id"])
            elif videos < entry["n"]:
                entry["n"] = videos  # something was deleted
    return changed, first


def read_uploads(api, state, found, now):
    """New video ids. A channel is only marked as read once its uploads were."""
    changed, first = found
    fresh = set()
    # Bigger channels go first, but the longer one waits the higher it climbs, so small ones get read too.
    def weight(c):
        return -(state["channels"][c]["s"] + 1000) * (now - state["channels"][c].get("r", now - 2 * DAY))
    for channel in sorted(changed, key=weight) + sorted(first, key=weight):
        reply = api.get("playlistItems", part="contentDetails", playlistId="UU" + channel[2:], maxResults=50)
        for item in reply.get("items", []):
            box = item["contentDetails"]
            if "videoPublishedAt" in box and stamp(box["videoPublishedAt"]) > now - KEEP and box["videoId"] not in state["videos"]:
                fresh.add(box["videoId"])
        state["channels"][channel].update(n=state["channels"][channel]["seen"], r=now)
        if len(fresh) >= 50:  # save as we go, so running out of units loses nothing
            refresh(api, state, fresh, now)
            fresh.clear()
    refresh(api, state, fresh, now)


# ---------- 4. numbers

def save_video(state, item, now):
    about, numbers = item["snippet"], item.get("statistics", {})
    posted, views = stamp(about["publishedAt"]), count(numbers, "viewCount")
    if views is None or posted <= now - KEEP or about.get("liveBroadcastContent") == "upcoming":
        state["videos"].pop(item["id"], None)
        return
    old = state["videos"].get(item["id"])
    video = {"t": about["title"], "ch": about["channelId"], "cn": about["channelTitle"], "p": posted, "v": views,
             "l": count(numbers, "likeCount"), "c": count(numbers, "commentCount"), "k": now,
             "th": THEMES.get(about.get("categoryId"), "Other"), "d": seconds(item.get("contentDetails", {}).get("duration")),
             "live": about.get("liveBroadcastContent") == "live",
             "la": (about.get("defaultAudioLanguage") or about.get("defaultLanguage") or "")[:2]}
    if old and now - old["k"] >= HOUR / 2:
        video["g"] = round(max(0, views - old["v"]) * HOUR / (now - old["k"]))  # views an hour since the last check
    elif old and "g" in old:
        video["g"] = old["g"]
    state["videos"][item["id"]] = video


def refresh(api, state, ids, now):
    for group in chunks(ids):
        reply = api.get("videos", part="snippet,statistics,contentDetails", id=",".join(group), maxResults=50)
        returned = set()
        for item in reply.get("items", []):
            returned.add(item["id"])
            save_video(state, item, now)
        if reply.get("items"):
            for missing in set(group) - returned:  # deleted or made private
                state["videos"].pop(missing, None)


def due(state, now, limit):
    """Which videos to recheck: the newest and the biggest, weighted by how old the count is."""
    def weight(entry):
        age = max(1, (now - entry["p"]) / HOUR)
        return (entry["v"] + 500) / age * (now - entry["k"])
    waiting = [i for i, entry in state["videos"].items() if now - entry["k"] > HOUR]
    return sorted(waiting, key=lambda i: -weight(state["videos"][i]))[:limit]


# ---------- 5. stories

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
                        "theme": collections.Counter(r["th"] for r in rows).most_common(1)[0][0],
                        "channels": len(channels), "count": len(rows), "views": sum(r["v"] for r in rows),
                        "comments": sum(r["c"] or 0 for r in rows), "gain": sum(r.get("g", 0) for r in rows),
                        "newest": max(r["p"] for r in rows), "videos": group["ids"][:12]})
    return sorted(stories, key=lambda s: (-s["channels"], -s["views"]))[:300]


# ---------- output

def published(state, now):
    videos = state["videos"]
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
        rows.append({"id": i, "title": v["t"], "channel": v["cn"], "channelId": v["ch"], "subs": channel.get("s", 0),
                     "country": channel.get("c", ""), "posted": v["p"], "views": v["v"], "likes": v["l"], "comments": v["c"],
                     "gain": v.get("g"), "checked": v["k"], "theme": v["th"], "seconds": v["d"], "live": v["live"], "lang": v["la"]})
    return {"updatedAt": now, "channels": len(state["channels"]),
            "tracked": len(videos), "videos": sorted(rows, key=lambda r: -r["views"]), "stories": stories}


def allowance(state, now):
    """This run's share of today's units. The allowance resets at midnight Pacific."""
    day = datetime.datetime.fromtimestamp(now, ZoneInfo("America/Los_Angeles"))
    if state.get("day") != day.date().isoformat():
        state.update(day=day.date().isoformat(), used=0)
    runs_left = max(1, math.ceil((24 - day.hour) / (24 / RUNS_PER_DAY)))
    return max(0, (DAILY_UNITS - state["used"]) // runs_left)


def collect(state, key, now, opener=urllib.request.urlopen):
    api = Api(key, allowance(state, now), opener)
    if now - state.get("discovered", 0) > DISCOVER_EVERY:
        found = wikidata_channels(opener)
        for channel, subscribers in found.items():
            add_channel(state, channel, subscribers)
        if found:
            state["discovered"] = now
    state["videos"] = {i: v for i, v in state["videos"].items() if v["p"] > now - KEEP}
    try:
        read_charts(api, state, now)
        refresh(api, state, due(state, now, api.limit // 5 * 50), now)
        read_uploads(api, state, sweep(api, state), now)
    except OutOfUnits:
        print("Used this run's share of the free allowance. The next run carries on from here.")
    finally:
        state["used"] += api.used
    print(f"{len(state['channels'])} channels, {len(state['videos'])} videos followed, {api.used} units, {state['used']} today.")
    return published(state, now)


def main(folder):
    key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if not key:
        print("::notice::No YOUTUBE_API_KEY secret yet, so nothing was collected.")
        return
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    saved = folder / "state.json.gz"
    state = json.loads(gzip.decompress(saved.read_bytes())) if saved.exists() else {"channels": {}, "videos": {}}
    result = collect(state, key, int(time.time()))
    saved.write_bytes(gzip.compress(json.dumps(state, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
    if not result["videos"]:
        raise SystemExit("No videos were collected.")
    (folder / "trends.json").write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"Published {len(result['videos'])} videos and {len(result['stories'])} stories.")


if __name__ == "__main__":
    main(sys.argv[1])
