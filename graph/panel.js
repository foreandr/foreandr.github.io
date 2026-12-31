// The side panel: what stands out, one person, one pair, or two shows.
import { bars, columns, storageChart } from "/charts.js?v=5";

const num = value => Math.round(value).toLocaleString("en-CA");
const short = value => value >= 1e9 ? (value / 1e9).toFixed(1) + "B" : value >= 1e6 ? (value / 1e6).toFixed(value < 1e7 ? 1 : 0) + "M" : value >= 1e3 ? Math.round(value / 1e3) + "K" : String(value);
const plural = (n, one, many = one + "s") => num(n) + " " + (n === 1 ? one : many);
const middle = list => { const row = [...list].sort((a, b) => a - b), n = row.length; return n ? (row[n >> 1] + row[(n - 1) >> 1]) / 2 : 0; };
const mean = list => { const row = list.filter(Boolean); return row.length ? Math.exp(row.reduce((sum, b) => sum + Math.log(b), 0) / row.length) : 0; };
const factor = b => !b ? "" : b >= 1 ? "×" + b.toFixed(1) : "×" + b.toFixed(2);
const heat = b => b >= 1.1 ? "hot" : b && b <= .9 ? "cold" : "";
const when = day => !day ? "" : Date.parse(meta_.made) / 864e5 - day > 360 ? "around " + new Date(day * 864e5).getUTCFullYear() : new Date(day * 864e5).toLocaleDateString("en-CA", { month: "short", year: "numeric", timeZone: "UTC" });
const date = day => new Date(day * 864e5).toLocaleDateString("en-CA", { month: "short", year: "numeric", timeZone: "UTC" });
let meta_ = null;
const length = min => min >= 60 ? Math.floor(min / 60) + "h " + String(min % 60).padStart(2, "0") + "m" : min + "m";

function el(name, attrs, ...kids) {
  const node = document.createElement(name);
  for (const [key, value] of Object.entries(attrs ?? {})) {
    if (value == null || value === false) continue;
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key === "class") node.className = value;
    else node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...kids.flat(9).filter(kid => kid != null && kid !== false && kid !== ""));
  return node;
}

import { network, reach, chain } from "./degrees.js?v=2";
import { spreading } from "./spread.js?v=3";

export function panels({ meta, person, find, links, map, chess, body }) {
  meta_ = meta;                                             // for when()
  let turn = 0, waves = null;
  const shows = meta.shows, showOf = id => shows.findIndex(show => show.p === id);
  const wait = () => { waves?.stop(); const mine = ++turn; return () => mine === turn; };
  const put = (...kids) => { body.replaceChildren(...kids.flat(9).filter(Boolean)); body.scrollTop = 0; };
  const areas = map.areas, spot = area => el("i", { class: "spot", style: `background:rgb(${area.rgb})` });
  const out = () => { home(); map.home(); };
  /** The way back: all topics, then the topic this person is in. */
  const back = home_ => { const area = areas[shows[home_]?.area]; return el("nav", { class: "crumbs", "aria-label": "Back" }, el("button", { class: "back", onclick: out }, "← All topics"), area?.name ? el("button", { class: "back", onclick: () => topic(area.i, true) }, spot(area), area.name) : null); };
  const link = (names, join = "with") => { const q = new URLSearchParams(location.search), data = q.get("data"), next = new URLSearchParams(); if (data) next.set("data", data); if (names) { next.set("who", names[0]); if (names[1]) next.set(join, names[1]); } history.replaceState(null, "", location.pathname + (next.size ? "?" + next : "")); document.title = (names ? names.join(" and ") + " | " : "") + "Colloquy"; };
  const linkTopic = name => { link(null); const q = new URLSearchParams(location.search); q.set("topic", name); history.replaceState(null, "", location.pathname + "?" + q); document.title = name + " | Colloquy"; };
  const failed = () => put(back(), el("p", {}, "That didn't load. Check your connection and try again."));

  function verdict(boost, rated, who, both, all = rated) {
    if (!boost || !rated) return el("p", { class: "verdict" }, "Not enough videos around these to say how the views compare.");
    const thin = rated < 3 ? ` That's from only ${plural(rated, "video")}, so don't read much into it.` : rated < all ? ` Based on the ${num(rated)} of ${num(all)} with enough to compare.` : "";
    const text = boost >= 1.1 ? `${who} ${both ? "get" : "gets"} ${boost.toFixed(1)} times the views these shows usually got around then.`
      : boost <= .9 ? `${who} ${both ? "get" : "gets"} ${Math.round(100 - 100 * boost)}% fewer views than these shows usually got around then.` : `${who} ${both ? "get" : "gets"} about the views these shows usually got around then.`;
    return el("p", { class: "verdict " + (boost >= 1.1 ? "up" : boost <= .9 ? "down" : "") }, text + thin);
  }
  const facts = rows => el("dl", { class: "facts" }, rows.map(([label, value]) => el("div", {}, el("dd", {}, value), el("dt", {}, label))));

  function tabs(list) {
    const strip = el("div", { class: "tabs", role: "tablist" }), hold = el("div");
    const open = i => { [...strip.children].forEach((tab, k) => tab.setAttribute("aria-selected", i === k)); hold.replaceChildren(...[list[i][1]()].flat(9)); };
    list.forEach(([label], i) => strip.append(el("button", { role: "tab", onclick: () => open(i) }, label)));
    open(0);
    return [strip, hold];
  }
  /** A long list that adds rows only when asked, so a show with 1,500 guests costs no more than one with 15. */
  function some(rows, draw, step = 20) {
    const list = el("ul", { class: "rows" }), more = el("button", { class: "more" });
    let at = 0;
    const add = () => { list.append(...rows.slice(at, at + step).map(row => el("li", {}, draw(row)))); at += step; more.hidden = at >= rows.length; more.textContent = `Show ${Math.min(step, rows.length - at)} more of ${num(rows.length - at)}`; };
    more.onclick = add;
    add();
    return [list, more];
  }

  function video(row, names) {
    const [id, title, views, day, min, boost, show] = row;
    if (!id) return el("div", { class: "bout" }, el("strong", {}, title), el("small", {}, [date(day), title.includes(shows[show].name) ? "" : shows[show].name].filter(Boolean).join(", ")));     // a fight that isn't on YouTube
    const image = el("img", { src: `https://i.ytimg.com/vi/${id}/mqdefault.jpg`, alt: "", loading: "lazy", decoding: "async" });
    image.onerror = () => image.remove();
    return el("button", { class: "video", onclick: event => {
      const item = event.currentTarget.parentNode, old = body.querySelector(".player");
      if (old) old.replaceWith(old.was);                       // one player at a time
      const player = el("div", { class: "player" }, el("iframe", { src: `https://www.youtube-nocookie.com/embed/${id}?autoplay=1`, title, allow: "autoplay; encrypted-media; picture-in-picture; fullscreen", referrerpolicy: "strict-origin-when-cross-origin" }), el("small", {}, title, " ", el("a", { href: "https://www.youtube.com/watch?v=" + id, target: "_blank", rel: "noopener" }, "Watch on YouTube")));
      player.was = event.currentTarget;
      item.replaceChildren(player);
    } }, el("span", { class: "thumb" }, image, min ? el("span", {}, length(min)) : null),
      el("span", {}, el("strong", {}, title), el("small", {}, views ? `${short(views)} views` : "Views not public", day ? ", " + (shows[show].fight ? date : when)(day) : "", boost ? [", ", el("span", { class: heat(boost), title: "Views against what this show usually got around then" }, factor(boost) + " usual")] : null), el("small", {}, shows[show].name)));
  }
  const videos = rows => {
    const box = el("div"), sorts = { "Most viewed": (a, b) => b[2] - a[2], "Newest": (a, b) => b[3] - a[3], "Beat the usual": (a, b) => b[5] - a[5] };
    if (rows.length < 3) return some(rows, video);
    box.append(...tabs(Object.entries(sorts).map(([label, by]) => [label, () => some([...rows].sort(by), video)])));
    return box;
  };
  const fought = row => shows[row[6]].fight, talked = row => !fought(row);
  /** Wins and losses in the fights on the map. */
  function record(name, rows) {
    const plain = name.replace(/ \((fighter|boxer)\)$/, ""), won = rows.filter(row => row[1].startsWith(plain + " beat ")).length, lost = rows.filter(row => row[1].includes(" beat " + plain)).length;
    return [won, lost, rows.length - won - lost];
  }
  function years(rows, title) {
    const by = new Map();
    for (const row of rows) if (row[3]) { const y = new Date(row[3] * 864e5).getUTCFullYear(); by.set(y, (by.get(y) ?? 0) + 1); }
    if (rows.length < 5 || by.size < 2) return null;
    const first = Math.min(...by.keys()), last = Math.max(...by.keys()), points = [];
    for (let y = first; y <= last; y++) points.push({ label: String(y), value: by.get(y) ?? 0, text: rows.some(fought) ? num(by.get(y) ?? 0) : plural(by.get(y) ?? 0, "video") });
    return columns(points, { title, ends: [String(first), String(last)] });
  }

  // ---- what stands out
  const pairRow = ([a, nameA, b, nameB, n, boost, views]) => el("button", { class: "row", onclick: () => pair(a, b, true) }, el("strong", {}, `${nameA} and ${nameB}`), el("em", { class: heat(boost) }, factor(boost)), el("small", {}, `${plural(n, "video")} together${views ? `, about ${short(views)} views each` : ""}`));
  const manRow = ([id, name, on, count, boost]) => el("button", { class: "row", onclick: () => one(id, true) }, el("strong", {}, name), el("em", { class: heat(boost) }, factor(boost)), el("small", {}, `${plural(count, "video")} on ${plural(on, "show")}`));
  function home() {
    wait();
    map.clear();
    link(null);
    const charts = el("div");
    const topicRow = area => el("button", { class: "row topic", onclick: () => topic(area.i, true) }, spot(area), el("strong", {}, area.name), el("em", {}, num(area.count)));
    put(el("h2", {}, "Who talks to whom"),
      el("p", {}, "Pick a topic to zoom in, then click a person to see everyone they've talked to or fought."),
      el("ul", { class: "rows" }, areas.filter(area => area.name).sort((a, b) => (b.hue >= 0) - (a.hue >= 0) || b.count - a.count).map(area => el("li", {}, topicRow(area)))),
      el("button", { class: "more", onclick: () => six() }, "Six degrees: connect any two people"),
      el("button", { class: "more", onclick: () => waves.list() }, "What's spreading: watch a subject jump between shows"),
      el("h3", {}, "What stands out"),
      tabs([
        ["Top pairs", () => [el("p", {}, "Pairs whose long videos beat what the same show usually got around that time. At least three videos each."), ...some(meta.best, pairRow, 12)]],
        ["Top guests", () => [el("p", {}, "Guests on four or more shows, by how their episodes do against each show's usual."), ...some(meta.draw, manRow, 12)]],
        ["Connected", () => [el("p", {}, "Guests who have been on the most different shows."), ...some(meta.bridges, manRow, 12)]],
        ["Rivals", () => [el("p", {}, "Who fought each other the most."), ...some(meta.rivals, ([a, nameA, b, nameB, n]) => el("button", { class: "row", onclick: () => pair(a, b, true) }, el("strong", {}, `${nameA} and ${nameB}`), el("em", {}, num(n)), el("small", {}, "fights")), 12)]],
        ["Regulars", () => [el("p", {}, "Pairs with the most videos."), ...some(meta.most, pairRow, 12)]],
      ]),
      bars("Biggest circles", "Different guests found on each podcast.", shows.filter(show => !show.fight).sort((a, b) => b.guests - a.guests).slice(0, 12).map(show => ({ label: show.host, value: show.guests, show })), row => one(row.show.p, true)),
      charts,
      el("details", { class: "about" }, el("summary", {}, "How this works"),
        el("p", {}, `${num(meta.people)} people and ${num(meta.links)} links between them, from ${num(meta.videos)} videos on ${num(shows.filter(show => !show.fight).length)} podcasts and ${num(meta.fights)} fights in ${shows.filter(show => show.fight).length} promotions.`),
        el("p", {}, "Nobody sorted people into topics by hand. Shows that share guests are pulled together, the groups that form got a name, and colour follows position: people near each other look alike, and one topic's colour runs into the next one's."),
        el("p", {}, "A Python script lists every video on each channel. A name-finding model picks people out of titles and descriptions, and rules decide whether each one is a guest or only talked about. Videos where that isn't clear are left out, so some guests are missing and a few are wrong."),
        el("p", {}, "“Usual” is the middle view count of the 40 nearest uploads of the same kind on the same channel, so an old video isn't compared with a new one. It shows what went together, not what caused it: a big week in the news lifts views too. Rogan's numbers swing the most, since many of his 2020 to 2024 episodes have few views on YouTube and the famous ones have millions."),
        el("p", {}, "Apart from Lex Fridman's channel, older channels generally used a 20-minute cutoff. Reviewed interviews, debates, and other appearances can be shorter. YouTube upload dates are approximate."),
        el("p", {}, "Fights come from the record tables on fighters' Wikipedia pages and the UFC's own results, with videos from the promotions' YouTube channels where the fight is up. Boxing only has bouts where both fighters have a Wikipedia page. Someone who shares a name with a podcast guest is kept apart, marked “(fighter)” or “(boxer)”, unless it's clearly the same person."),
        el("p", {}, "Data collected " + new Date(meta.made).toLocaleString("en-CA", { dateStyle: "long", timeStyle: "short" }) + ".")));
    storageChart("graph").then(chart => charts.append(chart), () => charts.append(el("p", {}, "Map data: " + (meta.bytes / 1e6).toFixed(1) + " MB.")));
  }

  // ---- one topic
  function topic(i, frame = false) {
    const area = areas[i], fights = shows.some(show => show.area === i && show.fight), hosts = shows.filter(show => show.area === i && !show.fight && show.p >= 0).sort((a, b) => b.guests - a.guests);
    if (!area) return home();
    wait();
    map.clear();
    linkTopic(area.name);
    if (frame) map.topic(i);
    const host = show => el("button", { class: "row", onclick: () => one(show.p, true) }, el("strong", {}, show.host), el("em", {}, num(show.guests)), el("small", {}, show.name === show.host ? "guests" : show.name));
    const man = ([id, name, n]) => el("button", { class: "row", onclick: () => one(id, true) }, el("strong", {}, name), el("em", {}, num(n)), el("small", {}, fights ? "promotions and shows here" : "shows here"));
    const lists = [["Hosts", () => [el("p", {}, "By how many different guests they've had."), ...some(hosts, host, 12)]], ["Guests", () => [el("p", {}, fights ? "Who turns up in the most different promotions and shows here." : "Who has been on the most different shows here."), ...some(area.people, man, 12)]]];
    if (fights) lists.reverse()[0][0] = "Fighters";
    put(el("button", { class: "back", onclick: out }, "← All topics"), el("h2", { class: "titled" }, spot(area), area.name),
      el("p", {}, area.hue < 0 ? "These hosts share no guests with anyone else on the map, so nothing pulls them toward a topic." : fights ? `${num(area.count)} people, linked by who fought whom and who went on whose show.` : `${plural(hosts.length, "host")} and ${num(area.count)} people, grouped because they share guests.`),
      area.people.length ? tabs(lists) : some(hosts, host, 12),
      area.near.filter(j => areas[j].name).length ? [el("h3", {}, "Closest topics"), el("ul", { class: "rows" }, area.near.filter(j => areas[j].name).map(j => el("li", {}, el("button", { class: "row topic", onclick: () => topic(j, true) }, spot(areas[j]), el("strong", {}, areas[j].name), el("em", {}, num(areas[j].count))))))] : null);
  }

  // ---- six degrees
  const STEPS = ["", "one step", "two steps", "three steps", "four steps", "five steps", "six steps"];
  /** A box to pick a person in, with the matches listed under it. */
  function chooser(label, chosen, done) {
    const id = "six-" + label.toLowerCase(), list = el("ul", { class: "rows found" }), box = el("input", { id, type: "search", placeholder: "Type a name", autocomplete: "off", value: chosen });
    let turn = 0, hits = [];
    const show = async () => {
      const mine = ++turn, text = box.value.trim(), found = text === chosen ? [] : await find(text);
      if (mine !== turn) return;
      hits = found.slice(0, 6);
      list.replaceChildren(...hits.map(row => el("li", {}, el("button", { type: "button", class: "row", onclick: () => done(row[0]) }, el("strong", {}, row[1]), el("small", {}, row[7] === "Chess player" ? row[7] : (row[7] ? row[7] + ", " : "") + plural(row[6], "video"))))),
        ...(!hits.length && text.length > 1 && text !== chosen ? [el("li", { class: "none" }, "Nobody by that name")] : []));
    };
    box.addEventListener("input", show);
    box.addEventListener("focus", () => box.select());
    box.addEventListener("keydown", event => { if (event.key === "Enter" && hits[0]) { event.preventDefault(); done(hits[0][0]); } });
    return el("div", { class: "chooser" }, el("label", { for: id }, label), box, list);
  }
  async function six(a = null, b = null, avoid = []) {
    const mine = wait(), title = el("h2", {}, "Six degrees");
    let all, ends;
    try { [all, ...ends] = await Promise.all([network(links), a == null ? null : person(a), b == null ? null : person(b)]); } catch { return mine() && failed(); }
    if (!mine()) return;
    all = chess?.network(all) ?? all;
    const [from, to] = ends;
    const random = () => {                                  // two people worth guessing about: known enough, and not next to each other
      const pool = [...shows].filter(show => !show.fight && show.p >= 0).sort((p, q) => q.guests - p.guests).slice(0, 250).map(show => show.p);
      for (let i = shows.length; i < Math.min(all.length, shows.length + 900); i++) pool.push(i);
      for (let tries = 0; ; tries++) {
        const x = pool[Math.floor(Math.random() * pool.length)], steps = reach(all, x), far = pool.filter(i => steps[i] >= 3);
        if (far.length || tries > 20) return six(x, far.length ? far[Math.floor(Math.random() * far.length)] : pool.find(i => i !== x));
      }
    };
    const form = [chooser("From", from?.n ?? "", id => six(id, b === id ? null : b)), chooser("To", to?.n ?? "", id => six(a === id ? null : a, id)),
      el("div", { class: "pair" }, el("button", { class: "more", onclick: random }, "Random pair"), from && to ? el("button", { class: "more", onclick: () => six(b, a, avoid) }, "Swap") : null)];
    if (chess?.enabled()) form.push(el("small", {}, "Chess links included"));
    if (!from || !to) {
      map.clear();
      put(back(), title, el("p", {}, "Pick two people and see how few conversations or fights it takes to get from one to the other."), form);
      return body.querySelector(from ? "#six-to" : "#six-from")?.focus({ preventScroll: true });
    }
    const { steps, path } = chain(all, a, b, new Set(avoid));
    let people;
    try { people = await Promise.all([...(path ?? [])].map(person)); } catch { return mine() && failed(); }
    const skipped = await Promise.all(avoid.map(async id => [id, (await person(id)).n]));
    if (!mine()) return;
    link([from.n, to.n], "to");
    const around = skipped.length ? el("p", {}, "Going around ", ...skipped.flatMap(([id, name], i) => [i ? ", " : "", el("button", { class: "text", title: "Allow " + name + " again", onclick: () => six(a, b, avoid.filter(x => x !== id)) }, name)]), ". Click a name to allow it again.") : null;
    if (!path) { map.clear(); return put(back(), title, form, el("p", { class: "verdict" }, avoid.length ? `There's no way from ${from.n} to ${to.n} without going through someone you've ruled out.` : `Nothing on the map links ${from.n} to ${to.n}.`), around); }
    const shared = people.slice(1).map((who, i) => {
      const other = people[i], [small, id] = who.v.length < other.v.length ? [who, path[i]] : [other, path[i + 1]];
      return small.v.filter(row => row[7].includes(id));
    });
    const games = people.slice(1).map((_, i) => chess?.pair(path[i], path[i + 1]));
    map.light(people.map((who, i) => [path[i], who.n, who.at, who.h, who.v.length]), shared.map((rows, i) => !rows.length && games[i] ? [i, i + 1, games[i].games, 0, "chess"]
      : [i, i + 1, rows.length + 3, mean(rows.map(row => row[5]))]), "path");
    const n = path.length - 1, rows = people.flatMap((who, i) => [
      el("li", { class: "stop" }, el("i", { style: `background:rgb(${map.shows[who.h].rgb})` }), el("button", { class: "text", onclick: () => one(path[i], true) }, who.n),
        i && i < n ? el("button", { class: "around", onclick: () => six(a, b, [...avoid, path[i]]) }, "Go around") : null),
      i < n ? el("li", { class: "leg" }, shared[i].length ? video(shared[i][0]) : null, games[i] && !shared[i].length ?
        el("button", { class: "back", onclick: () => pair(path[i], path[i + 1], true) }, plural(games[i].games, "chess game")) : null, shared[i].length > 1 ? el("button", { class: "back", onclick: () => pair(path[i], path[i + 1], true) }, `All ${num(shared[i].length)} times together`) : null) : null]);
    const count = [];
    for (const d of steps) if (d > 0) count[d] = (count[d] ?? 0) + 1;
    put(back(), title, form,
      el("p", { class: "verdict" }, n === 1 ? `${from.n} and ${to.n} are directly linked.` : `${from.n} is ${STEPS[n] ?? n + " steps"} from ${to.n}.`), around,
      el("ol", { class: "chain" }, rows),
      columns(count.slice(1).map((value, i) => ({ label: plural(i + 1, "step"), value: value ?? 0, text: plural(value ?? 0, "person", "people") })), { title: `How far everyone is from ${from.n}`, ends: ["1 step", plural(count.length - 1, "step")] }),
      el("p", {}, `${num((count[1] ?? 0) + (count[2] ?? 0) + (count[3] ?? 0))} of ${num(all.length - 1)} people are within three steps. The furthest is ${count.length - 1}.`));
  }

  function chessRecord(record) {
    if (!record) return null;
    return [el("h3", {}, "Chess record"),
      facts([["games", num(record.games)], [record.players[0] + " wins", num(record.wins)],
        ["draws", num(record.draws)], [record.players[1] + " wins", num(record.losses)]]),
      el("p", {}, record.first_year === record.last_year ? record.first_year : record.first_year + "–" + record.last_year),
      el("ul", { class: "rows" }, record.events.map(event => el("li", {}, event.event + " " + event.year + " · " + plural(event.games, "game"))))];
  }

  function chessOpponents(id) {
    const records = chess?.forPerson(id) ?? [];
    if (!records.length) return null;
    return [el("h3", {}, "Chess opponents"), ...some([...records].sort((a, b) => b.games - a.games), record => {
      const other = id === record.a ? record.b : record.a;
      const label = id === record.a ? record.players[1] : record.players[0];
      return el("button", { class: "row", onclick: () => pair(id, other, true) }, el("strong", {}, label),
        el("small", {}, plural(record.games, "game")));
    })];
  }

  function chessOverview() {
    wait();
    const layer = chess?.overview();
    if (!layer) return home();
    const { data, pairs, nodes } = layer;
    const list = [...nodes.values()], indices = new Map(list.map((row, index) => [row[0], index]));
    map.light(list, pairs.map(pair => [indices.get(pair.a), indices.get(pair.b), pair.games, 0, "chess"]), "path");
    put(back(), el("h2", {}, "Chess history"),
      facts([["players", num(data.totals.players)], ["player pairs", num(data.totals.pairs)], ["games", num(data.totals.games)]]),
      el("p", {}, data.totals.first_year + "–" + data.totals.last_year + ". Select a pair for results."),
      ...some([...pairs].sort((a, b) => b.games - a.games), record => el("button", { class: "row", onclick: () => pair(record.a, record.b, true) },
        el("strong", {}, record.players.join(" and ")), el("small", {}, plural(record.games, "game"))), 16),
      el("p", {}, data.source.attribution, " ", el("a", { href: data.source.project }, "Data source"), " · ",
        el("a", { href: data.licence }, "CC BY-SA 4.0"),
        ...data.source.broadcasts.map((url, index) => [" · ", el("a", { href: url }, "Lichess broadcast " + (index + 1))])));
  }

  // ---- one person
  async function one(id, frame = false) {
    const mine = wait();
    let who;
    try { who = await person(id); } catch { return mine() && failed(); }
    if (!mine() || !who) return;
    if (who.chessOnly) {
      map.light([[id, who.n, who.at, who.h, 1]], [], frame && "person");
      return put(back(), el("h2", {}, who.n), chessOpponents(id),
        el("button", { class: "more", onclick: () => six(id) }, "How far from someone else?"));
    }
    const ring_ = p => shows.some(s => s.fight && s.p === p), ties = showOf(id) >= 0 ? who.l : who.l.filter(t => !ring_(t[0])), slot = showOf(id), show = shows[slot], near = ties.slice(0, 1500);
    map.light([[id, who.n, who.at, who.h, who.v.length], ...near.map(t => [t[0], t[1], [t[5], t[6], t[7]], t[8], t[2]])], near.map((t, i) => [0, i + 1, t[2], t[3]]), frame && "person");
    link([who.n]);
    const bouts = who.v.filter(fought), [won, lost, other] = record(who.n, bouts), ring = show?.fight;
    const guest = who.v.filter(row => row[6] !== slot && talked(row)), rated = guest.filter(row => row[5]), boost = mean(rated.map(row => row[5])), on = new Set(guest.map(row => row[6]));
    const tie = t => el("button", { class: "row", onclick: () => pair(id, t[0], true) }, el("strong", {}, t[1]), el("em", { class: heat(t[3]) }, factor(t[3])), el("small", {}, `${plural(t[2], ring || shows.some(s => s.fight && s.p === t[0]) ? "fight" : bouts.length ? "time" : "video")}${t[4] ? `, ${short(t[4])} views in total` : ""}`));
    const better = ties.filter(t => t[2] >= 2 && t[3]).sort((a, b) => b[3] - a[3]);
    put(back(who.h), el("h2", {}, who.n),
      ring ? el("p", {}, `${num(show.videos)} fights between ${num(show.guests)} fighters. The ${num(who.v.length)} ${who.v.length < show.videos ? "with the most views or the newest are" : "are all"} listed here.`) : show ? el("p", {}, `${show.host === show.name ? "" : `Hosts ${show.name}. `} Guests were found in ${num(show.videos)} of its ${num(show.all)} videos checked.`) : null,
      guest.length ? verdict(boost, rated.length, show ? "As a guest elsewhere, " + who.n : "An episode with " + who.n, false, guest.length) : null,
      facts(ring ? [["fights", num(show.videos)], ["fighters", num(show.guests)], ["with video", num(who.v.filter(row => row[0]).length)]] : bouts.length ? [[won ? "wins" : "wins", num(won)], ["losses", num(lost)], other ? ["draws or unknown", num(other)] : ["fights here", num(bouts.length)], ...(guest.length ? [["podcast videos", num(guest.length)]] : [])] : show ? [["guests", num(ties.length)], ["shows visited", num(on.size)], ["videos", num(show.videos + guest.length)]] : [["videos", num(who.v.length)], ["shows", num(on.size)], ["total views", short(who.v.reduce((sum, row) => sum + row[2], 0))]]),
      years(who.v, ring ? "Listed fights by year" : show ? "Videos found by year" : bouts.length === who.v.length ? "Fights by year" : "Appearances by year"),
      ring ? null : el("button", { class: "more", onclick: () => six(id) }, "How far from someone else?"),
      el("h3", {}, ring ? "Fighters" : show ? "Guests" : bouts.length === who.v.length ? "Fought" : bouts.length ? "Fought or appeared with" : "Appeared with"),
      better.length > 2 ? tabs([["Most together", () => some(ties, tie, 8)], ["Best for views", () => [el("p", {}, "Two or more videos together."), ...some(better, tie, 8)]], ["Most views", () => some([...ties].sort((a, b) => b[4] - a[4]), tie, 8)]]) : some(ties, tie, 8),
      bouts.length ? [el("h3", {}, "Fights"), ...some([...bouts].sort((a, b) => ring ? b[2] - a[2] || b[3] - a[3] : b[3] - a[3]), video)] : null,
      chessOpponents(id),
      bouts.length < who.v.length ? [el("h3", {}, "Videos"), videos(bouts.length ? who.v.filter(talked) : who.v)] : null);
  }

  // ---- two people
  async function pair(a, b, frame = false) {
    const mine = wait();
    let x, y;
    try { [x, y] = await Promise.all([person(a), person(b)]); } catch { return mine() && failed(); }
    if (!mine() || !x || !y) return;
    if (showOf(b) >= 0 && showOf(a) < 0) { [a, b] = [b, a]; [x, y] = [y, x]; }
    const small = x.v.length < y.v.length ? [x, b] : [y, a], rows = small[0].v.filter(row => row[7].includes(small[1])).sort((p, q) => fought(q) - fought(p)), bouts = rows.filter(fought), both = bouts.length === rows.length, rated = rows.filter(row => row[5]), boost = mean(rated.map(row => row[5]));
    const other = new Map(y.l.map(t => [t[0], t])), common = x.l.filter(t => other.has(t[0]) && t[0] !== a && t[0] !== b).map(t => ({ t, sum: t[4] + other.get(t[0])[4], n: t[2] + other.get(t[0])[2] })).sort((p, q) => q.sum - p.sum);
    const extra = common.slice(0, 60), games = chess?.pair(a, b);
    map.light([[a, x.n, x.at, x.h, x.v.length], [b, y.n, y.at, y.h, y.v.length], ...extra.map(({ t }) => [t[0], t[1], [t[5], t[6], t[7]], t[8], t[2]])],
      [...(rows.length ? [[0, 1, rows.length + 3, boost]] : games ? [[0, 1, games.games, 0, "chess"]] : []), ...extra.flatMap(({ t }, i) => [[0, i + 2, 1, t[3]], [1, i + 2, 1, other.get(t[0])[3]]])], (frame === "seek" ? !(map.sees(x.at) && map.sees(y.at)) : frame) && "pair");
    link([x.n, y.n]);
    const views = rows.map(row => row[2]).filter(Boolean);
    put(back(x.h), el("h2", {}, el("button", { class: "text", onclick: () => one(a, true) }, x.n), " and ", el("button", { class: "text", onclick: () => one(b, true) }, y.n)),
      rows.length && bouts.length ? [facts([[bouts.length === 1 ? "fight" : "fights", num(bouts.length)], ...(showOf(a) >= 0 || showOf(b) >= 0 ? [] : [["won by " + x.n.split(" ").pop(), num(record(x.n, bouts)[0])], ["won by " + y.n.split(" ").pop(), num(record(y.n, bouts)[0])]])]), el("h3", {}, "Fights"), ...some(bouts.sort((p, q) => q[3] - p[3]), video), both ? null : [el("h3", {}, "Videos together"), videos(rows.filter(talked))]].flat()
        : rows.length ? [verdict(boost, rated.length, "Videos with both", true, rows.length), facts([["videos together", num(rows.length)], ["views, typical video", short(middle(views))], ["total views", short(views.reduce((s, v) => s + v, 0))]]), years(rows, "Together by year"), el("h3", {}, "Videos together"), videos(rows)].flat()
        : games ? null : el("p", {}, "No video with both of them was found. They're linked through the guests they share."),
      chessRecord(games),
      common.length ? [el("h3", {}, showOf(a) >= 0 && showOf(b) >= 0 ? `${plural(common.length, "guest")} in common` : `${plural(common.length, "person", "people")} in common`),
        ...some(common, ({ t, n, sum }) => el("button", { class: "row", onclick: () => one(t[0], true) }, el("strong", {}, t[1]), el("em", {}, short(sum)), el("small", {}, `${plural(n, "video")} between the two, by total views`)), 10)] : null);
  }
  const setLink = name => { link(null); if (!name) return; const q = new URLSearchParams(location.search); q.set("spread", name); history.replaceState(null, "", location.pathname + "?" + q); document.title = name + ", spreading | Colloquy"; };
  waves = spreading({ meta, map, el, put, tabs, some, wait, video, areas, setLink, showOn: { person: one, facts, home: out } });
  return { home, topic, person: one, pair, six, chess: chessOverview, waves };
}
