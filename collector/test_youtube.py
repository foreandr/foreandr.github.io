import json
import tempfile
import unittest
from pathlib import Path

import youtube as yt

NOW = 1798524000
CHANNELS = [f"UC{n:022d}" for n in range(300)]


class Fake:
    """A small YouTube. Channel n uploaded one video n minutes ago. Channel 299 was removed."""
    grown, refuse = 1, False

    def __init__(self):
        self.read, self.opened = [], []

    def uploads(self, channel):
        self.read.append(channel)
        if self.refuse:
            raise yt.Refused
        n = int(channel[2:])
        if n == 299:
            raise yt.Gone
        title = f"Toronto subway tunnel flooding strands riders {n}" if n < 6 else f"Topic{n} alpha{n} thing{n}"
        old = 60 * yt.DAY if n >= 200 else 0
        return {"name": f"Ch {n}", "videos": [{"id": f"v{n}", "title": title, "posted": NOW - n * 60 - 60 - old, "views": 2000 - n, "seconds": 65, "live": False}]}

    def details(self, video):
        self.opened.append(video)
        return {"views": (2001 - int(video[1:])) * self.grown, "likes": 5, "comments": 7, "subscribers": 1234, "channels": {"UC" + "z" * 22}}


def find():
    return {c: {"s": 50000, "c": "CA", "th": "News & politics"} for c in CHANNELS}


def run(site, state, now=NOW):
    return yt.collect(state, site, now, find, 60, 60)


class Collect(unittest.TestCase):
    def test_two_runs(self):
        site, state = Fake(), {"channels": {}, "videos": {}, "gone": []}
        first = run(site, state)
        self.assertEqual((first["tracked"], first["read"], len(site.read)), (200, 299, 300))
        self.assertEqual(state["gone"], [CHANNELS[299]])
        self.assertIn("UC" + "z" * 22, state["channels"])  # found beside a video
        story = first["stories"][0]
        self.assertEqual((story["channels"], story["theme"], story["comments"]), (6, "News & politics", 42))
        site.grown, site.read = 2, []
        site.uploads_z = None
        state["channels"].pop("UC" + "z" * 22)
        second = run(site, state, NOW + 7200)
        video = next(v for v in second["videos"] if v["id"] == "v0")
        self.assertEqual((video["views"], video["gain"], video["comments"], video["subs"], video["channel"]), (4002, 1000, 7, 1234, "Ch 0"))
        self.assertEqual(len(site.read), 200)  # quiet channels are not due yet

    def test_it_stops_when_refused_and_forgets_nothing(self):
        site, state = Fake(), {"channels": {}, "videos": {}, "gone": []}
        run(site, state)
        site.refuse, site.read = True, []
        self.assertEqual(run(site, state, NOW + 7200)["tracked"], 200)
        self.assertLess(len(site.read), 40)

    def test_reading_a_video_page(self):
        page = json.dumps({"viewCount": {"simpleText": "1,472,765 views"}, "a": "like this video along with 72,345 other people",
                           "contextualInfo": {"runs": [{"text": "5.6K"}]}, "browseId": "UC" + "a" * 22})
        self.assertEqual(yt.read_details(page), {"views": 1472765, "likes": 72345, "comments": 5600, "subscribers": None, "channels": {"UC" + "a" * 22}})
        self.assertIsNone(yt.read_details("{}")["comments"])

    def test_saving_loses_nothing(self):
        state = {"channels": {}, "videos": {}, "gone": []}
        run(Fake(), state)
        state["videos"]["v0"].update(l=None, g=0)
        folder = Path(tempfile.mkdtemp())
        yt.save(state, folder / "state.json.xz")
        self.assertEqual(yt.load(folder), state)

    def test_themes(self):
        self.assertEqual(yt.owner_theme(["human", "singer", "songwriter", "actor"]), "Music")
        self.assertEqual(yt.owner_theme(["human", "YouTuber"]), "")
        self.assertEqual([yt.theme(*x) for x in (("NFL Week 16 recap", "Film & TV"), ("Warming up the oven", "Food"), ("My day", ""))], ["Sports", "Food", "Other"])

    def test_words(self):
        self.assertEqual(yt.words("Trump's NEW video about Toronto #shorts 2026"), {"trump", "toronto"})


if __name__ == "__main__":
    unittest.main()
