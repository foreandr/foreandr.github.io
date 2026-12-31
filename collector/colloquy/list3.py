"""List channel uploads and completed streams with resumable per-tab checkpoints."""

import argparse
import json
import re
from pathlib import Path

import yt_dlp


BLOCK = re.compile(r"not a bot|HTTP(?: Error)?\s*(?:403|429)\b|too many requests", re.I)


class YouTubeBlocked(Exception):
    pass


class Log:
    def debug(self, message):
        pass

    def info(self, message):
        pass

    def warning(self, message):
        if BLOCK.search(message):
            raise YouTubeBlocked(message)

    error = warning


def save(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("limit", type=int)
    parser.add_argument("threads", type=int, help="legacy argument; requests are serial so blocks stop immediately")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    checkpoints = args.output / "tabs"
    checkpoints.mkdir(exist_ok=True)
    options = {
        "socket_timeout": 20, "extract_flat": True, "quiet": True,
        "extractor_retries": 0, "retries": 0, "logger": Log(),
        "extractor_args": {"youtubetab": {"approximate_date": [""]}},
    }
    for show in json.loads(args.source.read_text(encoding="utf-8")):
        handle = show["h"]
        if not re.fullmatch(r"@[\w.-]+", handle):
            raise ValueError(f"Invalid channel handle: {handle}")
        target = args.output / f"{handle[1:]}.json"
        if target.exists():
            continue
        tabs = []
        for tab in ("videos", "streams"):
            checkpoint = checkpoints / f"{handle[1:]}.{tab}.json"
            if not checkpoint.exists():
                try:
                    with yt_dlp.YoutubeDL({**options, "playlistend": show.get("list_limit", args.limit)}) as downloader:
                        info = downloader.extract_info(f"https://www.youtube.com/{handle}/{tab}", download=False)
                        entries = [
                            {key: video.get(key) for key in ("id", "title", "duration", "view_count", "timestamp")}
                            for video in info["entries"]
                            if video and video.get("id") and video.get("live_status") not in ("is_live", "is_upcoming")
                        ]
                    result = {
                        "channel": info.get("channel"), "channel_id": info.get("channel_id"),
                        "resolved_handle": info.get("uploader_id"),
                        "about": (info.get("description") or "")[:1500],
                        "subs": info.get("channel_follower_count") or show.get("s"),
                        "videos": entries,
                    }
                except (YouTubeBlocked, yt_dlp.utils.DownloadError) as error:
                    message = str(error).lower()
                    if isinstance(error, YouTubeBlocked) or BLOCK.search(message):
                        print(f"BLOCKED at {handle}/{tab}. Completed tabs saved.", flush=True)
                        return 2
                    if tab != "streams" or "does not have a streams tab" not in message:
                        print(f"Pending {handle}/{tab}: {error}", flush=True)
                        break
                    result = {"videos": []}
                save(checkpoint, result)
            tabs.append(json.loads(checkpoint.read_text(encoding="utf-8")))
        if len(tabs) != 2:
            continue
        channel_id = tabs[0].get("channel_id")
        if show.get("channel_id", channel_id) != channel_id or tabs[1].get("channel_id", channel_id) != channel_id:
            print(f"Pending {handle}: channel identity did not match", flush=True)
            continue
        videos = {video["id"]: video for tab in reversed(tabs) for video in tab["videos"]}
        rows = sorted(videos.values(), key=lambda video: video.get("timestamp") or 0, reverse=True)
        save(target, {**tabs[0], "handle": handle, "videos": rows})
        print(f"{handle}: {len(rows)} uploads and streams", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
