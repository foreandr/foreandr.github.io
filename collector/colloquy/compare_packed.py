"""Compare two packed Colloquy builds by display name, source and YouTube ID."""

import argparse
import json
import sys
import zlib
import re
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve().parent))
from graph_pack import read, split


def snapshot(directory, aliases):
    meta = json.loads((directory / "meta.json").read_text(encoding="utf-8"))
    names_by_id = split((directory / "people.bin").read_bytes())[0].decode().splitlines()
    keys = [person_key(aliases.get(name, name)) for name in names_by_id]
    names = set(names_by_id)
    sizes, ids, counts = map(read, split((directory / "links.bin").read_bytes()))
    ties = {}
    for i, size in enumerate(sizes):
        j = 0
        for _ in range(size):
            j += next(ids)
            count = next(counts)
            key = tuple(sorted((keys[i], keys[j])))
            ties[key] = ties.get(key, 0) + count
    shows = {(show.get("handle") or show["name"]).casefold() for show in meta["shows"]}
    sizes = read(split((directory / "index.bin").read_bytes())[0])
    video_file = (directory / "videos.bin").read_bytes()
    video_ids = set()
    start = 0
    for size in sizes:
        rows = json.loads(zlib.decompress(video_file[start:start + size], -15))
        video_ids.update(row[0] for row in rows if row[0])
        start += size
    totals = {key: meta[key] for key in ("people", "videos", "links", "bytes")}
    totals["shows"] = len(meta["shows"])
    totals["largest_file"] = max(file.stat().st_size for file in directory.iterdir() if file.is_file())
    return totals, {"people": names, "shows": shows, "video_ids": video_ids}, ties


def person_key(name):
    value = unicodedata.normalize("NFKD", name.casefold())
    value = "".join(char for char in value if not unicodedata.combining(char))
    return re.sub(r"[^\w]+", " ", value).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packer", type=Path)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--aliases", type=Path, help="explicit, verified names mapped from the old build to the new")
    args = parser.parse_args()
    aliases = json.loads(args.aliases.read_text(encoding="utf-8")) if args.aliases else {}
    before, old, old_ties = snapshot(args.before, aliases)
    after, new, new_ties = snapshot(args.after, {})
    if set(aliases) - old["people"] or set(aliases.values()) - new["people"]:
        raise ValueError("An explicit alias did not match both builds")
    removed = {key: sorted(old[key] - new[key]) for key in old}
    added = {key: sorted(new[key] - old[key]) for key in old}
    weakened = {key: (count, new_ties.get(key, 0)) for key, count in old_ties.items()
                if new_ties.get(key, 0) < count}
    new_names = {person_key(name): name for name in new["people"]}
    renames = {name: new_names[person_key(name)] for name in removed["people"]
               if person_key(name) in new_names}
    renames.update(aliases)
    removed["people"] = [name for name in removed["people"] if name not in renames]
    added["people"] = [name for name in added["people"] if name not in renames.values()]
    report = {"renames": renames, "weakened": [[*key, *counts] for key, counts in sorted(weakened.items())],
              "before": before, "after": after, "removed": removed, "added": added}
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({**report, "removed": {k: len(v) for k, v in removed.items()},
                      "added": {k: len(v) for k, v in added.items()}, "weakened": len(weakened)}, indent=2))
    if any(removed.values()) or weakened or after["links"] < before["links"] or after["largest_file"] >= 100_000_000:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
