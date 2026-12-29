"""Save where our spacecraft are and what is about to pass Earth, from NASA JPL, for Sentience.
Usage: python collector/space.py OUT_FOLDER
"""
import datetime, json, sys, time, urllib.parse, urllib.request
from pathlib import Path

CRAFT = {"Voyager 1": -31, "Voyager 2": -32, "New Horizons": -98, "Pioneer 10": -23, "Pioneer 11": -24, "James Webb telescope": -170,
         "Parker Solar Probe": -96, "Solar Orbiter": -144, "Juno": -61, "Europa Clipper": -159, "Juice": -28, "Psyche": -255, "Lucy": -49,
         "Hera": -91, "BepiColombo": -121, "Musk's Tesla": -143205}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Sentience (github.com/foreandr)"}), timeout=60) as r:
        return r.read().decode()

FAST = {-96, -144, -121}  # close to the Sun and quick, so weekly points are too coarse

def track(code, days):
    """Positions from the Sun in AU, one a week, or daily for the fast ones. Mission files end at different dates, so try shorter spans."""
    today = datetime.date.today()
    for ahead in days:
        q = dict(format="text", COMMAND=f"'{code}'", OBJ_DATA="'NO'", MAKE_EPHEM="'YES'", EPHEM_TYPE="'VECTORS'", CENTER="'500@10'",
                 START_TIME=f"'{today - datetime.timedelta(35)}'", STOP_TIME=f"'{today + datetime.timedelta(ahead)}'", STEP_SIZE="'1d'" if code in FAST else "'7d'",
                 VEC_TABLE="'1'", OUT_UNITS="'AU-D'", REF_PLANE="'FRAME'", CSV_FORMAT="'YES'")
        t = get("https://ssd.jpl.nasa.gov/api/horizons.api?" + urllib.parse.urlencode(q))
        time.sleep(0.5)
        if "$$SOE" in t:
            out = []
            for line in t.split("$$SOE")[1].split("$$EOE")[0].strip().splitlines():
                c = line.split(",")
                out.append([float(c[0])] + [round(float(x), 6) for x in c[2:5]])
            return out
    return None

def main(folder):
    out = Path(folder); out.mkdir(parents=True, exist_ok=True); craft = {}
    for name, code in CRAFT.items():
        try:
            t = track(code, (371, 182, 63, 14))
            if t: craft[name] = t
            print(name, len(t or []), flush=True)
        except Exception as e:
            print(name, type(e).__name__, e, flush=True)
    d = json.loads(get("https://ssd-api.jpl.nasa.gov/cad.api?dist-max=0.05&date-min=now&date-max=%2B60&diameter=true&sort=date"))
    f = {k: i for i, k in enumerate(d["fields"])}
    near = [[r[f["des"]], float(r[f["jd"]]), float(r[f["dist"]]), float(r[f["v_rel"]]), float(r[f["h"]] or 0), float(r[f["diameter"]] or 0)] for r in d.get("data", [])]
    if len(craft) < 6: sys.exit("too few spacecraft answered, keeping the last file")
    (out / "space.json").write_text(json.dumps({"at": round(time.time()), "craft": craft, "near": near}, separators=(",", ":")))
    print("spacecraft", len(craft), "passes", len(near))

if __name__ == "__main__":
    main(sys.argv[1])
