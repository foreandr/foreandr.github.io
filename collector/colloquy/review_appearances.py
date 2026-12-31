"""Prepare and apply title reviews for channels on Colloquy's must-add list."""

import json
import random
from pathlib import Path


def reviewed_videos(videos, appearances):
    """Represent each verified appearance once, using its chosen original upload."""
    by_id = {video["id"]: video for video in videos}
    used = set()
    result = []
    for appearance in appearances:
        primary = appearance["primary"]
        ids = {primary, *appearance.get("clips", [])}
        if ids & used or ids - by_id.keys():
            raise ValueError(f"Duplicate or unknown upload in appearance {primary}")
        if not appearance.get("evidence") or not appearance.get("people"):
            raise ValueError(f"Missing evidence or participants for {primary}")
        used.update(ids)
        result.append({
            **by_id[primary], "people": list(dict.fromkeys(appearance["people"])),
            "verified": True, "evidence": appearance["evidence"],
            "debate": bool(appearance.get("debate")),
        })
    return result


def sample(source, target):
    rng = random.Random(20261231)
    channels = {}
    for path in sorted(source.glob("*.json")):
        channel = json.loads(path.read_text(encoding="utf-8"))
        videos = rng.sample(channel["videos"], min(20, len(channel["videos"])))
        channels[channel["handle"]] = [
            {"id": video["id"], "title": video["title"], "predicted": video.get("people", []), "actual": None}
            for video in videos
        ]
    if target.exists():
        raise FileExistsError(target)
    target.write_text(json.dumps(channels, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    import sys

    sample(Path(sys.argv[1]), Path(sys.argv[2]))
