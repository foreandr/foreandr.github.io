import io
import json
import random
import unittest
import urllib.error
import urllib.parse

import youtube as yt

NOW = 1798524000
iso = lambda t: yt.datetime.datetime.fromtimestamp(t, yt.datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
CHANNELS = [f"UC{n:022d}" for n in range(1200)]


class Fake:
    """A small YouTube. Channel n has uploaded one video, n minutes ago."""

    def __init__(self):
        self.calls, self.grown, self.extra = [], 1, set()

    def __call__(self, request, timeout=0):
        url = urllib.parse.urlsplit(request.full_url)
        q = dict(urllib.parse.parse_qsl(url.query))
        self.calls.append((url.path.split("/")[-1], request))
        return io.BytesIO(json.dumps(getattr(self, url.path.split("/")[-1])(q)).encode())

    def sparql(self, q):
        rows = CHANNELS if ">=30000 " in q["query"] else []
        return {"results": {"bindings": [{"c": {"value": c}, "n": {"value": "50000"}} for c in rows]}}

    def channels(self, q):
        return {"items": [{"id": c, "snippet": {"title": "Ch " + c[-3:], "country": "CA"}, "statistics": {
            "videoCount": str(5 + (c in self.extra)), "subscriberCount": "50000"}} for c in q["id"].split(",")]}

    def playlistItems(self, q):
        n = int(q["playlistId"][2:])
        return {"items": [{"contentDetails": {"videoId": f"v{n}", "videoPublishedAt": iso(NOW - n * 60 - 60)}},
                          {"contentDetails": {"videoId": f"old{n}", "videoPublishedAt": iso(NOW - 30 * yt.DAY)}}]}

    def videos(self, q):
        if "chart" in q:
            return {"items": []}
        return {"items": [self.video(i) for i in q["id"].split(",")]}

    def video(self, i):
        n = int(i[1:])
        title = f"Toronto subway tunnel flooding strands riders {n}" if n < 6 else f"Topic{n} alpha{n} thing{n}"
        return {"id": i, "snippet": {"title": title, "channelId": CHANNELS[n], "channelTitle": f"Ch {n}", "categoryId": "25",
                "publishedAt": iso(NOW - n * 60 - 60)}, "contentDetails": {"duration": "PT1M5S"},
                "statistics": {"viewCount": str((2000 - n) * self.grown), "commentCount": "7"}}


class Collect(unittest.TestCase):
    def run_once(self, fake, state, now=NOW):
        return yt.collect(state, "secret-key", now, fake)

    def test_two_runs(self):
        yt.time.sleep = lambda _: None
        fake, state = Fake(), {"channels": {}, "videos": {}}
        first = self.run_once(fake, state)
        self.assertEqual(first["channels"], 1200)
        self.assertGreater(first["tracked"], 500)
        self.assertNotIn("old1", state["videos"])
        self.assertTrue(all("secret-key" not in r.full_url for _, r in fake.calls))
        story = first["stories"][0]
        self.assertEqual((story["channels"], story["theme"]), (6, "News & politics"))
        self.assertLessEqual(set(story["words"]), {"toronto", "subway", "tunnel", "flooding", "strands", "riders"})
        # Second run: numbers doubled two hours later, and one channel uploaded.
        fake.grown, fake.extra = 2, {CHANNELS[3]}
        fake.calls.clear()
        second = self.run_once(fake, state, NOW + 7200)
        video = next(v for v in second["videos"] if v["id"] == "v0")
        self.assertEqual((video["views"], video["gain"], video["likes"], video["comments"]), (4000, 1000, None, 7))
        read = [r for kind, r in fake.calls if kind == "playlistItems"]
        self.assertIn("UU" + CHANNELS[3][2:], read[0].full_url)
        self.assertFalse([1 for kind, _ in fake.calls if kind == "sparql"])

    def test_a_run_never_spends_more_than_its_share(self):
        yt.time.sleep = lambda _: None
        fake, state = Fake(), {"channels": {}, "videos": {}, "day": "", "used": 0}
        yt.collect(state, "k", NOW, fake)
        spent = sum(kind != "sparql" for kind, _ in fake.calls)
        self.assertEqual(spent, state["used"])
        for step in range(1, 30):
            before = state["day"], state["used"]
            yt.collect(state, "k", NOW + step * 4 * yt.HOUR, fake)
            self.assertLessEqual(state["used"], yt.DAILY_UNITS)

    def test_quota_errors_stop_the_run(self):
        def full(request, timeout=0):
            raise urllib.error.HTTPError("u", 403, "x", {}, io.BytesIO(b'{"error":{"errors":[{"reason":"quotaExceeded"}]}}'))
        with self.assertRaises(yt.OutOfUnits):
            yt.Api("k", 10, full).get("videos")

    def test_small_things(self):
        self.assertEqual([yt.seconds(x) for x in ("PT1H2M3S", "P1DT1S", "PT45S", None)], [3723, 86401, 45, 0])
        self.assertEqual(yt.words("Trump's NEW video about Toronto #shorts 2026"), {"trump", "toronto"})

    def test_stories_are_fast_enough(self):
        rng, vocab = random.Random(1), [f"word{n}" for n in range(9000)]
        videos = {f"v{n}": {"t": " ".join(rng.choices(vocab, k=8)), "ch": f"c{n % 15000}", "p": NOW - 60, "v": n, "c": 1, "th": "Music"} for n in range(60000)}
        start = yt.time.monotonic()
        yt.find_stories(videos, NOW)
        self.assertLess(yt.time.monotonic() - start, 120)


if __name__ == "__main__":
    unittest.main()
