import collections
import io
import json
import re
from pathlib import Path

import zstandard

root = Path("work/chess-pgn")
archive = root / "chessmont-pgnmentor.pgn.zst"
matches = re.compile(
    r"world.*ch(?:ampionship)?|worldch|\bwch\b|wc[ -]?(?:18|19|20)\d{2}|"
    r"candidates|tata steel|wijk aan zee|linares|sinquefield|norway chess|"
    r"london 18(?:51|62|83)|anderssen.*(?:morphy|steinitz)|morphy.*anderssen", re.I
)
tag = re.compile(r'^\[(\w+) "(.*)"\]')
headers = {}
counts = collections.Counter()

def emit(output):
    if {"White", "Black", "Date", "Result"} <= headers.keys():
        counts[headers["Event"], headers["Date"][:4]] += 1
        output.write(json.dumps(headers, ensure_ascii=False) + "\n")

temporary = root / "elite-headers.tmp"
with zstandard.open(archive, "rb") as source, io.TextIOWrapper(source, encoding="utf-8", errors="replace") as lines, temporary.open("w", encoding="utf-8") as output:
    for line in lines:
        if line.startswith('[Event "'):
            emit(output)
            event = line[8:].rstrip('\r\n"]')
            headers = {"Event": event} if matches.search(event) else {}
        elif headers and line.startswith("[") and (match := tag.match(line)):
            headers[match[1]] = match[2]
    emit(output)
temporary.replace(root / "elite-headers.jsonl")
(root / "elite-events.json").write_text(json.dumps([[*key, count] for key, count in sorted(counts.items())], indent=2), encoding="utf-8")
print(len(counts), sum(counts.values()), "candidate game records")
