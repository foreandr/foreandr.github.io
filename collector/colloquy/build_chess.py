"""Aggregate selected, licensed elite chess games into one record per player pair."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import unicodedata

SOURCE = "https://database.chessmont.com/en/"
ARCHIVE = "https://www.kaggle.com/datasets/chessmontdb/chessmont-big-dataset?select=pgnmentor.pgn.zst"
LICENCE = "https://creativecommons.org/licenses/by-sa/4.0/"
SOURCE_NOTE = (
    "Chessmont Open Database (PGN Mentor archive) and Lichess broadcasts. "
    "Games aggregated by player pair; moves and annotations omitted."
)
BROADCASTS = {"238ze7J9": "fide-womens-world-chess-championship-2025",
              "qfkdt8mn": "fide-world-chess-championship-2026"}
FIDE_NAMES = {"46616543": "Gukesh Dommaraju", "14205483": "Javokhir Sindarov",
              "8603006": "Ju Wenjun", "8603642": "Tan Zhongyi"}
TAG = re.compile(r'^\[(\w+) "(.*)"\]')

# Abbreviated labels below are tied to named championship opponents and the
# official FIDE Candidates 2024 roster. Other abbreviated labels are skipped.
ALIASES = {
    "abasov,n": "Nijat Abasov", "anand,v": "Viswanathan Anand",
    "aronian,l": "Levon Aronian", "carlsen,m": "Magnus Carlsen",
    "caruana,f": "Fabiano Caruana", "gelfand,b": "Boris Gelfand",
    "goryachkina,a": "Aleksandra Goryachkina", "grischuk,a": "Alexander Grischuk",
    "gukesh,d": "Gukesh Dommaraju", "kramnik,v": "Vladimir Kramnik",
    "leko,p": "Péter Lékó", "morozevich,a": "Alexander Morozevich",
    "nakamura,hi": "Hikaru Nakamura", "nepomniachtchi,i": "Ian Nepomniachtchi",
    "praggnanandhaa,r": "Rameshbabu Praggnanandhaa", "svidler,p": "Peter Svidler",
    "topalov,v": "Veselin Topalov", "vidit,s": "Vidit Gujrathi",
    "capablanca,jose raul": "José Raúl Capablanca",
    "ding,liren": "Ding Liren", "fischer,robert james": "Bobby Fischer",
    "janowsky,dawid markelowicz": "Dawid Janowski", "kasparov,gary": "Garry Kasparov",
    "kortschnoj,viktor": "Viktor Korchnoi", "leko,peter": "Péter Lékó",
    "marshall,frank james": "Frank Marshall", "polgar,zsuzsa": "Susan Polgar",
    "reshevsky,samuel herman": "Samuel Reshevsky", "rudenko,liudmila": "Lyudmila Rudenko",
    "short,nigel d": "Nigel Short", "steinitz,william": "Wilhelm Steinitz",
    "tal,mihail": "Mikhail Tal", "zukertort,johannes hermann": "Johannes Zukertort",
}

SELECTED = re.compile(
    r"World Championship (?!9th$)\d+(?:st|nd|rd|th)(?:-KK\d)?|"
    r"PCA-World Championship|WCh(?: 20\d{2})?|WCh-FIDE|"
    r"WCh Women (?:2020|2023)|WCh Women TB 2020|WCh Rapid (?:TB \d{4}|Tiebreak)|"
    r"FIDE (?:Women's World (?:Chess )?Championship Match 2025|World Championship Match 2026)|"
    r"FIDE Candidates 2024|Wch \(Women\)(?: Pitsunda/Tbilisi)?"
)
RESULT = {"1-0": 0, "1/2-1/2": 1, "0-1": 2}


def identity(label):
    label = unicodedata.normalize("NFC", label.strip())
    if "," in label:
        surname, given = [part.strip() for part in label.split(",", 1)]
        if match := ALIASES.get(f"{surname},{given}".casefold()):
            return match
        if len(re.sub(r"[^\w]", "", given)) < 3 or not surname:
            return None
        return f"{given} {surname}"
    return label if len(label.split()) > 1 else None


def games(input_path, broadcasts):
    with input_path.open(encoding="utf-8") as source:
        for line in source:
            yield json.loads(line)
    for path in broadcasts:
        if path.stem not in BROADCASTS:
            raise ValueError(f"Unknown broadcast source: {path.name}")
        header = {}
        with path.open(encoding="utf-8-sig") as source:
            for line in source:
                if match := TAG.match(line):
                    if match[1] == "Event" and header:
                        yield header
                        header = {}
                    header[match[1]] = match[2]
        if header:
            yield header


def aggregate(input_path, broadcasts=()):
    pairs = {}
    seen = {}
    skipped = Counter()
    for game in games(input_path, broadcasts):
        event = game["Event"].strip()
        year = game["Date"][:4]
        score = RESULT.get(game["Result"])
        if not SELECTED.fullmatch(event) or not year.isdigit() or score is None:
            continue
        white = FIDE_NAMES.get(game.get("WhiteFideId")) or identity(game["White"])
        black = FIDE_NAMES.get(game.get("BlackFideId")) or identity(game["Black"])
        if not white or not black or white == black:
            skipped["unresolved identity"] += 1
            continue
        left, right = sorted((white, black), key=str.casefold)
        key = (event, int(year), game.get("Round"), white, black)
        if key in seen:
            if seen[key] != score:
                raise ValueError(f"Conflicting results for {key}")
            skipped["duplicate game"] += 1
            continue
        seen[key] = score
        pair = pairs.setdefault((left, right), {"results": [0, 0, 0], "events": Counter()})
        pair["results"][score if white == left else 2 - score] += 1
        pair["events"][(event, int(year))] += 1
    rows = []
    for players, pair in sorted(pairs.items()):
        wins, draws, losses = pair["results"]
        years = [year for _, year in pair["events"]]
        rows.append({
            "kind": "chess", "players": players, "games": wins + draws + losses,
            "wins": wins, "draws": draws, "losses": losses,
            "first_year": min(years), "last_year": max(years),
            "events": [
                {"event": event, "year": year, "games": count}
                for (event, year), count in sorted(pair["events"].items(),
                                                  key=lambda item: (-item[1], -item[0][1], item[0][0]))[:5]
            ],
        })
    return rows, skipped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("headers", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--broadcast", action="append", default=[], type=Path)
    args = parser.parse_args()
    rows, skipped = aggregate(args.headers, args.broadcast)
    stats = {
        "games": sum(row["games"] for row in rows), "pairs": len(rows),
        "players": len({name for row in rows for name in row["players"]}),
        "first_year": min(row["first_year"] for row in rows),
        "last_year": max(row["last_year"] for row in rows), "skipped": skipped,
    }
    result = {
        "kind": "chess", "licence": LICENCE,
        "source": {"project": SOURCE, "archive": ARCHIVE, "attribution": SOURCE_NOTE,
                   "broadcasts": [f"https://lichess.org/broadcast/{BROADCASTS[path.stem]}/{path.stem}"
                                  for path in args.broadcast]},
        "totals": stats, "pairs": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_suffix(".tmp")
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    temp.replace(args.output)
    print(json.dumps(stats))


if __name__ == "__main__":
    main()
