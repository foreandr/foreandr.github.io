// Topics moving between shows. The counting happens in collector/spread.py; this lists the waves and plays them on the map.
import { columns } from "/charts.js?v=3";
const FILE = "https://raw.githubusercontent.com/foreandr/foreandr.github.io/desk-data/topics.json";
const num = n => n.toLocaleString("en-CA"), date = (d, year = true) => new Date(d * 864e5).toLocaleDateString("en-CA", { month: "short", day: "numeric", ...(year ? { year: "numeric" } : {}), timeZone: "UTC" });

export function spreading({ meta, map, el, put, tabs, some, wait, video, showOn, areas, setLink }) {
  let data = null, timer = 0;
  const get = () => data ??= fetch(window.TOPICS ?? FILE).then(r => { if (!r.ok) throw Error(r.status); return r.json(); }).catch(e => { data = null; throw e; });
  const stop = () => { cancelAnimationFrame(timer); timer = 0; };
  const show = i => meta.shows[i], hue = i => { const a = areas[show(i).area]; return a ? `rgb(${a.rgb})` : "#8a93a5"; };
  /** Little columns, one a week. */
  const spark = (Q, t) => { const from = Math.max(0, Math.floor(t.d0 / 7) - Q.wk0 - 6), c = t.c.slice(from, Math.max(from + 24, Math.floor(t.d1 / 7) - Q.wk0 + 5)), m = Math.max(...c), w = 96 / c.length; const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.setAttribute("viewBox", "0 0 96 22"); s.setAttribute("class", "wave"); s.setAttribute("aria-hidden", "true"); s.innerHTML = c.map((n, i) => n ? `<rect x="${(i * w).toFixed(2)}" y="${(22 - n / m * 22).toFixed(1)}" width="${Math.max(.8, w - .4).toFixed(2)}" height="${(n / m * 22).toFixed(1)}"/>` : "").join(""); return s; };

  async function list() {
    stop(); map.clear(); setLink(null);
    const still = wait(); let Q;
    put(el("p", {}, "Loading topics."));
    try { Q = await get(); } catch { if (still()) put(el("p", {}, "The topics didn't load. Try again in a minute.")); return; }
    if (!still()) return;
    const row = t => el("button", { class: "row", onclick: () => one(t.n) }, el("strong", {}, t.n), el("em", {}, spark(Q, t)), el("small", {}, `${t.shows} shows, ten of them in ${t.ten} days`));
    const T = Q.T, end = (Q.wk0 + T[0].c.length) * 7, now = T.filter(t => t.left >= .35 && t.d1 >= end - 28 && !t.season).sort((a, b) => b.left * b.shows - a.left * a.shows);
    put(el("button", { class: "back", onclick: () => showOn.home() }, "← All topics"), el("h2", {}, "What's spreading"),
      el("p", {}, "Subjects that jumped from show to show. Pick one to watch it cross the map."),
      tabs([
        ...(now.length ? [["Now", () => some(now, row, 12)]] : []),
        ["Biggest", () => some(T, row, 12)],
        ["Fastest", () => some(T.filter(t => t.shows >= 10 && !t.season).sort((a, b) => a.ten - b.ten || b.shows - a.shows), row, 12)],
        ...(Q.early.length ? [["Early shows", () => [el("p", {}, "Shows that keep turning up near the front of the line, compared with shows that post about as often."), ...some(Q.early.filter(e => e[3] < -1.6), ([s, , n]) => el("button", { class: "row", onclick: () => showOn.person(show(s).p, true) }, el("strong", {}, show(s).name), el("small", {}, `Early on ${n} topics`)), 12)]]] : []),
      ]),
      el("details", { class: "about" }, el("summary", {}, "How this works"),
        el("p", {}, `No AI. It counts words in ${num(Q.episodes)} episode titles, from ${Q.from} to ${Q.to}, after taking out the guests and each show's own name. ${num(Q.tested)} phrases were on nine or more shows, and these are the ones that ran far above their own past.`),
        el("p", {}, "It reads titles, not what was said, so earlier mentions inside an episode are missed. “First” means first among the shows on this map.")));
  }

  async function one(name) {
    stop();
    const still = wait(); let Q;
    try { Q = await get(); } catch { return list(); }
    if (!still()) return;
    const t = Q.T.find(t => t.n.toLowerCase() === name.toLowerCase()); if (!t) return list();
    setLink(t.n);
    const path = t.path, seat = new Map(), people = [], links = [];
    path.forEach(([s, d, , via], i) => { const o = show(s); if (o.p < 0 || !o.at) return; seat.set(s, people.length); people.push([o.p, o.host, o.at, s, o.videos, 1, i]); if (via >= 0 && seat.has(via)) links.push([seat.get(via), people.length - 1, 4, 1, i]); });
    const big = Math.min(2.1, Math.max(1.15, 9 / Math.sqrt(path.length)));
    const upTo = (i, live) => map.light(people.filter(p => p[6] <= i).map(p => p.with(5, live && p[6] === i ? 2.2 * big : p[6] ? big : 1.5 * big)), links.filter(l => l[4] <= i), false);     // the newest one swells
    const clock = el("output", { class: "clock" }), play = el("button", { class: "more play" }, "Play it"), rows = el("ul", { class: "rows path" });
    const all = () => { if (people.length) upTo(path.length); clock.textContent = ""; play.textContent = "Play it"; };
    const line = ([s, d, v, via, , title], i) => el("li", { "data-i": i }, el("button", { class: "row", onclick: event => { const li = event.currentTarget.parentNode, x = li.querySelector(".hold"); if (x) return x.remove(); li.append(el("div", { class: "hold" }, video([v, title || show(s).name, 0, d, 0, 0, s]), el("button", { class: "back", onclick: () => showOn.person(show(s).p, true) }, "See this show on the map"))); } },
      el("strong", {}, el("i", { class: "spot", style: `background:${hue(s)}` }), show(s).name), el("em", {}, !i ? "First" : d === t.d0 ? "Same day" : "+" + (d - t.d0) + (d - t.d0 === 1 ? " day" : " days")), el("small", {}, title), via >= 0 ? el("small", { class: "via" }, `Same guest as ${show(via).name}`) : null));
    play.onclick = () => {
      if (timer) { stop(); return all(); }
      const from = t.d0, span = Math.max(1, path.at(-1)[1] - from), ms = Math.min(20000, 7000 + path.length * 170), begin = performance.now(); let was = -1;
      play.textContent = "Stop"; map.home();
      const step = now => {
        const day = from + span * Math.min(1, (now - begin) / ms); let i = -1; while (i + 1 < path.length && path[i + 1][1] <= day) i++;
        clock.textContent = `${date(Math.floor(day))}, ${i + 1} show${i ? "s" : ""}`;
        if (i !== was) { was = i; if (people.some(p => p[6] <= i)) upTo(i, true); rows.querySelector(".on")?.classList.remove("on"); rows.children[i]?.classList.add("on"); }
        if (now - begin < ms + 900) timer = requestAnimationFrame(step); else { timer = 0; all(); rows.querySelector(".on")?.classList.remove("on"); }
      };
      timer = requestAnimationFrame(step);
    };
    const k0 = Math.max(0, Math.floor(t.d0 / 7) - Q.wk0 - 8), k1 = Math.min(t.c.length, Math.floor(t.d1 / 7) - Q.wk0 + 6), weeks = t.c.slice(k0, k1).map((n, i) => { const d = date((Q.wk0 + k0 + i) * 7); return { label: "Week of " + d, value: n, text: n + (n === 1 ? " show" : " shows") }; });
    const more = path.length > 40 ? el("button", { class: "more", onclick: () => { rows.append(...path.slice(40).map((p, i) => line(p, i + 40))); more.remove(); } }, `Show the other ${path.length - 40}`) : null;
    rows.append(...path.slice(0, 40).map(line));
    put(el("button", { class: "back", onclick: list }, "← What's spreading"), el("h2", {}, t.n), t.also.length ? el("p", {}, "Also: " + t.also.filter(a => a.toLowerCase() !== t.n.toLowerCase()).slice(0, 4).join(", ")) : null,
      showOn.facts([["shows", num(t.shows)], ["episodes", num(t.eps)], ["days to ten shows", num(t.ten)]]),
      el("div", { class: "player-bar" }, play, clock),
      columns(weeks, { title: "Shows a week", ends: [date((Q.wk0 + k0) * 7), date((Q.wk0 + k1 - 1) * 7)] }),
      t.boost ? el("p", { class: "verdict " + (t.boost >= 1.1 ? "up" : t.boost <= .9 ? "down" : "") }, t.boost >= 1.1 ? `These episodes got ${t.boost.toFixed(1)} times the show's usual views.` : t.boost <= .9 ? `These episodes got ${Math.round(100 - t.boost * 100)}% fewer views than usual.` : "These episodes got about the usual views.") : null,
      t.guest > 1 ? el("p", {}, `${t.guest} shows had a guest who'd already been on an earlier show here. Lines on the map join those.`) : null,
      el("h3", {}, "Who had it, in order"), rows, more);
    map.home(); all();
  }
  return { list, one, stop };
}
