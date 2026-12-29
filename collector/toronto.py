"""Build one small file per few blocks of Toronto from the city's open records, for Sentience.

Joins building permits, development applications, restaurant inspections and apartment
registrations to the city's own address points. Names of people and builders are never kept,
and permits on private houses are left out on purpose.
Usage: python collector/toronto.py OUT_FOLDER [FOLDER_WITH_DOWNLOADS]
"""
import collections, csv, datetime, json, re, sys, tempfile, urllib.request
from pathlib import Path

CKAN = "https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/"
FILES = {
    "permits.csv": "dfce3b7b-4f17-4a9d-9155-5e390a5ffa97",
    "cleared.csv": "b41c3e9e-4d2d-4b09-a789-9569d8da407c",
    "apps.csv": "77f8a66a-bd43-40e6-b6c9-12a2b03a5032",
    "apt.csv": "97b8b7a4-baca-49c7-915d-335322dbcf95",
    "score.csv": "7fa98ab2-7412-43cd-9270-cb44dd75b573",
    "dine.json": "e9df9d33-727e-4758-9a84-67ebefec1453",
    "addr.csv": "64d4e54b-738f-4cd9-a9e7-8050fac8a52f",
}
CELL_LON, CELL_LAT = 0.006, 0.004
SINCE = str(datetime.date.today().year - 5)
HOUSE = re.compile(r"\bsfd\b|detached|semi|townhouse|row house|laneway|garden suite|2 unit|duplex|triplex|accessory", re.I)
csv.field_size_limit(10**8)

def fetch(folder):
    for name, rid in FILES.items():
        with urllib.request.urlopen(CKAN + "resource_show?id=" + rid, timeout=60) as r:
            url = json.load(r)["result"]["url"]
        urllib.request.urlretrieve(url, folder / name)
        print("downloaded", name, flush=True)

def rows(path):
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:
        yield from csv.DictReader(f)

def clean(v):
    v = re.sub(r"\s+", " ", v or "").strip()
    return "" if v == "None" else v

def cut(v, n):
    v = clean(v)
    return v if len(v) <= n else v[:n].rsplit(" ", 1)[0] + "..."

ABBR = {"STREET": "ST", "AVENUE": "AVE", "ROAD": "RD", "DRIVE": "DR", "BOULEVARD": "BLVD", "CRESCENT": "CRES", "COURT": "CRT", "CT": "CRT",
        "PLACE": "PL", "TERRACE": "TER", "LANE": "LANE", "SQUARE": "SQ", "PARKWAY": "PKWY", "EAST": "E", "WEST": "W", "NORTH": "N", "SOUTH": "S"}
def key(num, street):
    num = re.match(r"\d+", clean(num))
    if not num: return None
    words = re.sub(r"[^A-Z0-9 ]", "", clean(street).upper()).split()
    return num[0] + " " + " ".join(ABBR.get(w, w) for w in words)

def main(out, src):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    by_id, by_key = {}, {}
    for r in rows(src / "addr.csv"):
        lon, lat = json.loads(r["geometry"])["coordinates"][0] if '[[' in r["geometry"] else json.loads(r["geometry"])["coordinates"]
        a = [clean(r["ADDRESS_FULL"]), round(lon, 5), round(lat, 5), clean(r["PLACE_NAME"])]
        by_id[r["ADDRESS_POINT_ID"]] = a
        by_key.setdefault(key(r["ADDRESS_NUMBER"], r["LINEAR_NAME_FULL"]), a)
    print("addresses", len(by_id), flush=True)
    book = collections.defaultdict(lambda: collections.defaultdict(list)); lost = collections.Counter(); kept = collections.Counter()
    spot = {}
    def put(a, kind, rec):
        k = (a[0], a[1], a[2]); spot[k] = a; book[k][kind].append(rec); kept[kind] += 1

    for name in ("permits.csv", "cleared.csv"):
        for r in rows(src / name):
            if HOUSE.search(r["STRUCTURE_TYPE"] + " " + r["CURRENT_USE"]) or clean(r["STATUS"]) in ("Cancelled", "Refused", "Application Withdrawn"):
                lost["house or dropped permit"] += 1; continue
            when = clean(r["ISSUED_DATE"]) or clean(r["APPLICATION_DATE"])
            if when[:4] < SINCE: continue
            a = by_id.get(clean(r["GEO_ID"])) or by_key.get(key(r["STREET_NUM"], " ".join((r["STREET_NAME"], r["STREET_TYPE"], r["STREET_DIRECTION"]))))
            if not a: lost["permit without an address"] += 1; continue
            cost = re.sub(r"[^\d.]", "", r["EST_CONST_COST"])
            put(a, "p", [when[:10], clean(r["PERMIT_TYPE"]), cut(r["DESCRIPTION"], 170), clean(r["STATUS"]), round(float(cost)) if cost and float(cost) > 1 else 0, clean(r["PERMIT_NUM"])])
    for r in rows(src / "apps.csv"):
        when = clean(r["DATE_SUBMITTED"])[:10]
        if when[:4] < str(int(SINCE) - 3) : continue
        a = by_key.get(key(r["STREET_NUM"], " ".join((r["STREET_NAME"], r["STREET_TYPE"], r["STREET_DIRECTION"]))))
        if not a: lost["application without an address"] += 1; continue
        put(a, "a", [when, clean(r["APPLICATION_TYPE"]), cut(r["DESCRIPTION"], 260), clean(r["STATUS"])])
    score = {}
    for r in rows(src / "score.csv"):
        e = [clean(r["EVALUATION COMPLETED ON"])[:10], clean(r["CURRENT BUILDING EVAL SCORE"])]
        if e[1] and e > score.get(r["RSN"], ["", ""]): score[r["RSN"]] = e
    for r in rows(src / "apt.csv"):
        m = re.match(r"\s*(\d+)[\dA-Z\-]*\s+(.*)", r["SITE_ADDRESS"])
        a = m and by_key.get(key(m[1], m[2]))
        if not a: lost["apartment without an address"] += 1; continue
        put(a, "b", [clean(r["YEAR_BUILT"]), clean(r["CONFIRMED_STOREYS"]), clean(r["CONFIRMED_UNITS"]), clean(r["PROPERTY_TYPE"]).title(), clean(r["SPRINKLER_SYSTEM"]), clean(r["AIR_CONDITIONING_TYPE"]).title(), *score.get(r["RSN"], ["", ""])])
    places = {}
    for r in json.loads((src / "dine.json").read_text()):
        p = places.setdefault(r["estId"], [r["estName"], r["address"], r["latitude"], r["longitude"], {}])
        if not r["inspectionDate"]: continue
        v = p[4].setdefault(r["inspectionDate"], [r["inspectionStatus"], 0, 0])
        s = (r["severity"] or "")[:1]
        v[1] += s in "MSC" and bool(s); v[2] += s == "C"
    for n, addr, lat, lon, seen in places.values():
        if not seen or not lat or not lon: lost["restaurant without a location"] += 1; continue
        street = clean(re.sub(r"\s(None\s)?[A-Z]\d[A-Z] ?\d[A-Z]\d.*$", "", addr)); hist = sorted(seen.items(), reverse=True)[:4]
        put([street, round(float(lon), 5), round(float(lat), 5), ""], "d", [clean(n).title(), [[d, *v] for d, v in hist]])

    cells = collections.defaultdict(list)
    for k, kinds in book.items():
        rec = {t: sorted(v, reverse=True)[:12] if t in "pa" else v for t, v in kinds.items()}
        for t in "pa":
            if len(kinds.get(t, ())) > 12: rec[t + "n"] = len(kinds[t])
        if spot[k][3]: rec["n"] = spot[k][3]
        cells[f"{int((k[1] + 80) / CELL_LON)}_{int((k[2] - 43) / CELL_LAT)}"].append([*k, rec])
    for c, v in cells.items():
        (out / f"{c}.json").write_text(json.dumps(v, separators=(",", ":"), ensure_ascii=False))
    (out / "index.json").write_text(json.dumps({"made": datetime.date.today().isoformat(), "since": SINCE, "cells": sorted(cells), "counts": kept}, separators=(",", ":")))
    print("kept", dict(kept), "lost", dict(lost), "cells", len(cells), "places", len(book))

if __name__ == "__main__":
    if len(sys.argv) > 2: main(sys.argv[1], Path(sys.argv[2]))
    else:
        with tempfile.TemporaryDirectory() as t: fetch(Path(t)); main(sys.argv[1], Path(t))
