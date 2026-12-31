"""Find upload IDs absent from the archived copy of each existing channel."""

import argparse
import json
from pathlib import Path


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("channels", type=Path)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    indexed = {path.stem.casefold(): path for path in args.inventory.glob("*.json")}
    results = []
    for path in args.channels.glob("*.json"):
        show = load(path)
        handle = show["handle"]
        listing = indexed.get(handle.lstrip("@").casefold())
        if not listing:
            continue
        old = {row["id"] for row in show["videos"]}
        newest = max((row["timestamp"] or 0 for row in show["videos"]), default=0)
        channel = load(listing)
        missed = [row for row in channel["videos"] if row["id"] not in old]
        results.append({
            "show": show["channel"], "handle": handle, "archive_file": path.name,
            "archived": len(old), "listed": len(channel["videos"]), "unseen": len(missed),
            "recent": sum((row["timestamp"] or 0) > newest for row in missed),
            "videos_to_review": missed,
        })
    results.sort(key=lambda row: row["handle"].casefold())
    pending = args.output.with_suffix(".tmp")
    pending.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    pending.replace(args.output)
    print(len(results), "existing channels checked;", sum(row["unseen"] for row in results), "unseen upload IDs")


if __name__ == "__main__":
    main()
