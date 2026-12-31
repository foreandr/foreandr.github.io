"""Turns the morning's leads into one email you can take in at a glance, without reading. The best one gets a short headline,
two or three giant numbers, charts and three one-line facts. Then a short list of what else is on the desk, from every app. The full notes go in an attached file.
Run: python collector/lead_email.py lead.json OUT_FOLDER   (needs matplotlib, fonttools, brotli)
Writes email.html, email.txt, notes.txt, preview.html (opens in a browser) and att0.png, att1.png...
The html shows the pictures as cid:att0, cid:att1, so attach them inline first, in that order, then notes.txt.
Gmail's connector strips background colours, so nothing here may depend on one.
It stops with an error if anything on the page is too long to scan. Move the extra words to "notes".

lead.json: {
 "headline": "ten words or fewer",
 "numbers": [["+25%", "at the two jails", "hot|cool|"]],          two or three, labels of five words or fewer
 "charts": [                                                     one or two, titles of seven words or fewer
  {"type": "line", "title": "", "alt": "the chart in words", "x": [2018, ...], "band": [2020, 2021, "pandemic"],
   "series": [{"name": "Toronto South", "v": [...], "hi": true}]},
  {"type": "bars", "title": "", "alt": "", "rows": [["Jails", 25, true], ["Rest of city", -6]], "unit": "%"},
  {"type": "map", "title": "", "alt": "", "points": [[lat, lon, "label", size, "left|right"]]}],          Toronto
 "facts": [["New?", "..."], ["Catch", "..."], ["Ask", "..."]],     twelve words or fewer each
 "also": [{"tag": "Canada", "h": "twelve words or fewer", "n": "one number", "state": "Checked|Still checking", "url": "https://..."}],     up to six
 "button": ["words", "url"],
 "notes": {"why": "...", "catches": ["..."], "ask": ["..."], "sources": [["name", "url"]]}}
"""
import html, io, json, sys
from pathlib import Path
import matplotlib; matplotlib.use("Agg"); matplotlib.rcParams["text.parse_math"] = False      # dollar signs are dollar signs
import matplotlib.pyplot as plt
from matplotlib import font_manager
HERE = Path(__file__).resolve().parent.parent
INK, SOFT, FAINT, HOT, GREEN, PAPER = "#17231f", "#5c6964", "#d9ddd3", "#c4500f", "#1d4f3f", "#ffffff"
def font(weight):
    """The site's own typeface, unpacked from the web font."""
    try:
        from fontTools.ttLib import TTFont; from fontTools.varLib.instancer import instantiateVariableFont
        f = TTFont(HERE / "sentience/vendor/schibsted-grotesk-latin-wght-normal.woff2"); f.flavor = None; f = instantiateVariableFont(f, {"wght": weight}); p = Path("/tmp") / f"desk{weight}.ttf"; f.save(p); return font_manager.FontProperties(fname=str(p))
    except Exception as e: print("plain font:", e); return font_manager.FontProperties(weight="bold" if weight > 500 else "normal")
R, B = font(450), font(700)
def words(ax_fig, x, y, s, size, color=INK, f=R, **k): return ax_fig.text(x, y, s, fontproperties=f, fontsize=size, color=color, **k)
def frame(c, h):
    fig = plt.figure(figsize=(4.7, h), dpi=240, facecolor=PAPER); return fig
def clean(ax):
    for s in ax.spines.values(): s.set_visible(False)
    ax.set_facecolor(PAPER); ax.tick_params(length=0)
def line(c):
    fig = frame(c, 2.9); ax = fig.add_axes([.02, .11, .69, .82]); clean(ax); x = c["x"]; top = max(max(s["v"]) for s in c["series"])
    step = next(s for s in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 5000, 10**4, 10**5, 10**6) if top / s <= 4.5); ax.set_ylim(0, top * 1.1); ax.set_xlim(x[0] - .15, x[-1] + .1)
    if c.get('band'): b0, b1, bt = c['band']; ax.axvspan(b0 - .5, b1 + .5, color='#f1f0e8', lw=0, zorder=-1); words(ax, (b0 + b1) / 2, top * 1.07, bt, 9.5, SOFT, ha='center', va='top')
    for t in range(0, int(top * 1.1) + 1, step): ax.axhline(t, color=FAINT, lw=.8, zorder=0); words(ax, x[0] - .12, t + top * .015, f"{t:,}" if t else "", 9, SOFT)
    for s in c["series"]:
        col = HOT if s.get("hi") else GREEN; ax.plot(x, s["v"], color=col, lw=2.6, solid_capstyle="round", solid_joinstyle="round", zorder=3); ax.plot(x[-1], s["v"][-1], "o", color=col, ms=7, mec=PAPER, mew=1.5, zorder=4, clip_on=False)
        words(ax, x[-1] + (x[-1] - x[0]) * .035, s["v"][-1], f"{s['v'][-1]:,}", 19, col, B, va="bottom"); words(ax, x[-1] + (x[-1] - x[0]) * .035, s["v"][-1] - top * .012, s["name"], 11, INK, R, va="top")
    for i, v in enumerate(x):
        if (len(x) - 1 - i) % (1 if len(x) < 6 else 2 if len(x) < 10 else 5): continue
        words(ax, v, -top * .035, str(v), 10, SOFT, ha="center" if i else "left", va="top")
    ax.set_xticks([]); ax.set_yticks([]); return fig
def bars(c):
    n = len(c["rows"]); fig = frame(c, .5 + .55 * n); ax = fig.add_axes([.34, .04, .56, .92]); clean(ax); v = [r[1] for r in c["rows"]]; m = max(map(abs, v)); lo = min(0, min(v)); ax.set_ylim(n - .5, -.5); ax.set_xlim(lo - (m * .16 if lo else 0), max(0, max(v)) + m * .16); ax.axvline(0, color=SOFT, lw=1)
    for i, r in enumerate(c["rows"]):
        hot = len(r) > 2 and r[2]; ax.barh(i, r[1], height=.5, color=HOT if hot else "#9bb0a5"); u = c.get("unit", ""); ax.annotate(f"{'+' if u == '%' and r[1] > 0 else ''}{r[1]:,}{u}".replace("-", "\u2212"), (r[1], i), xytext=(6 if r[1] >= 0 else -6, 0), textcoords="offset points", ha="left" if r[1] >= 0 else "right", va="center", fontproperties=B, fontsize=12, color=HOT if hot else INK)
        fig.text(.02, ax.get_position().y0 + ax.get_position().height * (1 - (i + .5) / n), r[0], fontproperties=R, fontsize=11, color=INK, va="center")
    ax.set_xticks([]); ax.set_yticks([]); return fig
def toronto(c):
    fig = frame(c, 2.75); ax = fig.add_axes([.01, .01, .98, .98]); clean(ax); ax.set_aspect(1 / .7236)
    for f in json.loads((HERE / "sentience/data/toronto.json").read_text())["features"]:
        g = f["geometry"]
        for poly in g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]: ax.fill([p[0] for p in poly[0]], [p[1] for p in poly[0]], fc="#e9ece4", ec=PAPER, lw=.7)
    big = max(p[3] for p in c["points"])
    for p in c["points"]:
        la, lo, name, size = p[:4]; left = len(p) > 4 and p[4] == "left"; r = 26 * (size / big) ** .5; ax.plot(lo, la, "o", ms=r, color=HOT, alpha=.85, mec=PAPER, mew=1.2)
        for t, f, dy, s, col in ((f"{size:,}", B, 1, 18, HOT), (name, R, -1, 11.5, INK)): ax.annotate(t, (lo, la), xytext=((-1 if left else 1) * (r / 2 + 6), dy), textcoords="offset points", ha="right" if left else "left", va="bottom" if dy > 0 else "top", fontproperties=f, fontsize=s, color=col)
    ax.set_xticks([]); ax.set_yticks([]); return fig
DRAW = {"line": line, "bars": bars, "map": toronto}

def main():
    L = json.loads(Path(sys.argv[1]).read_text()); out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True); e = html.escape
    long = [f"{w} ({len(t.split())} words, {n} allowed): {t}" for w, t, n in [("headline", L["headline"], 10)] + [("number label", x[1], 5) for x in L["numbers"]] + [("chart title", c["title"], 7) for c in L["charts"]] + [("fact", f[1], 12) for f in L["facts"]] + [("also", a["h"], 12) for a in L.get("also", [])] if len(t.split()) > n]
    if long or len(L["charts"]) > 2 or len(L["numbers"]) > 3 or len(L["facts"]) > 3 or len(L.get("also", [])) > 6: sys.exit("Too much to scan:\n" + "\n".join(long or ["too many charts, numbers or facts"]))
    F = "font-family:Helvetica,Arial,sans-serif;"; S = "font-family:Georgia,'Times New Roman',serif;"; o = []
    row = lambda inner, pad: o.append(f'<tr><td style="padding:{pad}">{inner}</td></tr>')
    row(f'<div style="{S}font-size:32px;line-height:37px;font-weight:bold;color:{INK}">{e(L["headline"])}</div>', "26px 26px 0")
    w = 100 // len(L["numbers"]); row('<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>' + "".join(f'<td width="{w}%" valign="top"><div style="{F}font-size:52px;line-height:56px;font-weight:bold;letter-spacing:-2px;color:{HOT if d == "hot" else GREEN if d == "cool" else INK}">{e(n)}</div><div style="{F}font-size:16px;line-height:21px;color:{INK}">{e(t)}</div></td>' for n, t, d in L["numbers"]) + "</tr></table>", "18px 26px 0")
    for i, c in enumerate(L["charts"]):
        fig = DRAW[c["type"]](c); fig.savefig(out / f"att{i}.png", facecolor=PAPER); plt.close(fig)
        row(f'<div style="{F}font-size:17px;line-height:23px;font-weight:bold;color:{INK};padding-bottom:6px">{e(c["title"])}</div><img src="cid:att{i}" width="548" alt="{e(c["alt"], quote=True)}" style="display:block;width:100%;max-width:548px;height:auto;border:0">', "28px 26px 0")
    row('<table role="presentation" width="100%" cellpadding="0" cellspacing="0">' + "".join(f'<tr><td width="74" valign="top" style="{F}font-size:16px;line-height:22px;font-weight:bold;color:{HOT};padding:10px 0;border-top:1px solid {FAINT}">{e(a)}</td><td style="{F}font-size:16px;line-height:22px;color:{INK};padding:10px 0;border-top:1px solid {FAINT}">{e(b)}</td></tr>' for a, b in L["facts"]) + "</table>", "24px 26px 0")
    if L.get("also"):
        cell = lambda a: f'<tr><td valign="top" style="{F}font-size:16px;line-height:22px;color:{INK};padding:11px 12px 11px 0;border-top:1px solid {FAINT}"><span style="font-size:13px;color:{SOFT}">{e(a["tag"])} &middot; <span style="color:{GREEN if a["state"] == "Checked" else HOT}">{e(a["state"])}</span></span><br><a href="{e(a["url"], quote=True)}" style="color:{INK};text-decoration:none;font-weight:bold">{e(a["h"])}</a></td><td align="right" valign="middle" style="{F}font-size:24px;line-height:28px;font-weight:bold;letter-spacing:-.5px;color:{INK};white-space:nowrap;border-top:1px solid {FAINT}">{e(a["n"])}</td></tr>'
        row(f'<div style="{S}font-size:24px;line-height:30px;font-weight:bold;color:{INK};padding-bottom:8px">Also on the desk</div><table role="presentation" width="100%" cellpadding="0" cellspacing="0">' + "".join(map(cell, L["also"])) + "</table>", "26px 26px 0")
    row(f'<a href="{e(L["button"][1], quote=True)}" style="{F}display:inline-block;border:2px solid {GREEN};color:{GREEN};text-decoration:none;font-size:16px;font-weight:bold;padding:11px 18px;border-radius:6px">{e(L["button"][0])}</a>', "16px 26px 26px")
    body = f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f1f0e8"><tr><td align="center" style="padding:16px 8px"><table role="presentation" width="600" cellpadding="0" cellspacing="0" style="width:100%;max-width:600px;background:{PAPER};border-radius:8px;text-align:left">' + "".join(o) + "</table></td></tr></table>"
    (out / "email.html").write_text(body); (out / "preview.html").write_text('<meta charset="utf-8"><meta name="viewport" content="width=device-width"><body style="margin:0">' + body.replace("cid:att0", "att0.png").replace("cid:att1", "att1.png"))
    N = L["notes"]; top = [L["headline"], "\n".join(f"{n} {t}" for n, t, _ in L["numbers"])]
    (out / "email.txt").write_text("\n\n".join(top + ["\n".join(f"{a}: {b}" for a, b in L["facts"])] + (["ALSO ON THE DESK\n" + "\n".join(f'- {a["h"]} ({a["n"]}). {a["tag"]}, {a["state"].lower()}. {a["url"]}' for a in L["also"])] if L.get("also") else []) + [L["button"][1]]))
    (out / "notes.txt").write_text("\n\n".join(top + ["CHARTS\n" + "\n".join("- " + c["alt"] for c in L["charts"]), "WHY IT COULD BE A STORY\n" + N["why"], "WHAT COULD SINK IT\n" + "\n".join("- " + x for x in N["catches"]), "WHO TO ASK\n" + "\n".join("- " + x for x in N["ask"]), "SOURCES\n" + "\n".join(f"- {n}: {u}" for n, u in N["sources"])]))
if __name__ == "__main__": main()
