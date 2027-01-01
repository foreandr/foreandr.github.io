// Colloquy. The map is cut into squares, and each depth splits a square in four. Only the squares
// on screen and big enough to read are fetched, drawn and kept, so the size of the whole graph doesn't matter.
import { store } from "./store.js?v=4";
import { view } from "./view.js?v=18";
import { panels } from "./panel.js?v=13";
import { chessLayer } from "./chess.js";

const $ = id => document.getElementById(id);
const DATA = new URLSearchParams(location.search).get("data") === "test" ? "test/" : "data/";

async function start() {
  const reply = await fetch(DATA + "meta.json", { cache: "no-cache" });
  if (!reply.ok) throw new Error("meta.json " + reply.status);
  const meta = await reply.json(), data = store(DATA, meta), { key } = data;
  const ties = await data.degrees().catch(() => null);          // the size of everyone's circle
  const chess = meta.chess ? chessLayer({ meta, find: data.find, key, url: DATA + "chess.json" }) : null;
  const person = id => chess?.person(id) ?? data.person(id);
  const find = async name => [...await data.find(name), ...(chess?.find(name) ?? [])];
  const map = view({ meta, ties, square: data.square, gl: $("gl"), names: $("names"), tip: $("tip"), status: $("status") });
  const panel = panels({ meta, person, find, links: data.links, map, chess, body: $("body") });
  map.onPick = hit => {
    unfold();
    if (!hit) panel.home();
    else if (hit.area !== undefined) panel.topic(hit.area, true);
    else if (hit.pair) panel.pair(...hit.pair, "seek");
    else panel.person(hit.person);
  };

  const phone = matchMedia("(max-width: 860px)");
  function fold(on) {
    document.body.classList.toggle("folded", on);
    $("fold").textContent = on ? "Show details" : "Hide";
    $("fold").setAttribute("aria-expanded", !on);
    map.room();
  }
  const unfold = () => { if (document.body.classList.contains("folded")) fold(false); };
  $("fold").onclick = () => fold(!document.body.classList.contains("folded"));
  phone.addEventListener("change", () => map.room());
  if (phone.matches) fold(true);

  const choose = (group, pick) => group.addEventListener("click", event => {
    const button = event.target.closest("button");
    if (!button) return;
    for (const other of group.children) other.setAttribute("aria-pressed", other === button);
    pick(+button.dataset.v);
  });
  const touch = matchMedia("(pointer: coarse)").matches;
  const help = deep => { $("keys").textContent = touch ? "" : deep ? "W A S D or drag to move, scroll to zoom, middle-click drag to turn" : "W A S D or drag to move, scroll to zoom"; };
  help(false);
  choose($("flat"), which => { map.deep(which === 3); help(which === 3); $("orbit").hidden = which !== 3; });
  choose($("paint"), which => { map.paint(which); $("scale").hidden = !which; });

  const [first, last] = meta.years, year = $("year");
  Object.assign(year, { min: first, max: last, value: last });
  let playing = 0;
  const stop = () => { clearInterval(playing); playing = 0; $("play").textContent = "Play"; };
  const show = () => { $("year-out").textContent = year.value; map.year(+year.value); };
  year.oninput = () => { stop(); show(); };
  $("play").onclick = () => {
    if (playing) return stop();
    if (+year.value >= last) year.value = first;
    show();
    $("play").textContent = "Pause";
    playing = setInterval(() => { year.value = +year.value + 1; show(); if (+year.value >= last) stop(); }, last - first > 40 ? 180 : 900);
  };
  $("year-out").textContent = last;
  $("orbit").onclick = () => { const on = $("orbit").getAttribute("aria-pressed") !== "true"; $("orbit").setAttribute("aria-pressed", on); $("orbit").textContent = on ? "Stop turning" : "Turn slowly"; map.orbit(on); };
  $("spread").onclick = () => { unfold(); panel.waves.list(); };
  if (chess) {
    const toggle = document.createElement("button");
    toggle.textContent = "Chess";
    toggle.id = "chess-toggle";
    toggle.setAttribute("aria-pressed", "false");
    $("six").after(toggle);
    toggle.onclick = async () => {
      toggle.disabled = true;
      try {
        const on = await chess.toggle();
        toggle.setAttribute("aria-pressed", on);
        unfold();
        if (on) panel.chess();
        else panel.home();
      } catch {
        $("status").textContent = "Chess records could not load. Try again.";
      } finally {
        toggle.disabled = false;
      }
    };
  }
  $("six").onclick = () => { unfold(); panel.six(); };
  $("whole").onclick = () => { panel.home(); map.home(); };
  $("in").onclick = () => map.zoom(.6);
  $("out").onclick = () => map.zoom(1.6);
  $("detail").oninput = event => map.detail(+event.target.value);

  // search box
  let hits = [], at = -1, turn = 0;
  const box = $("q"), list = $("hits");
  box.addEventListener("focus", data.warm, { once: true });
  const close = () => { list.hidden = true; box.setAttribute("aria-expanded", "false"); box.removeAttribute("aria-activedescendant"); at = -1; };
  const mark = () => { [...list.children].forEach((item, i) => item.setAttribute("aria-selected", i === at)); if (at >= 0) { box.setAttribute("aria-activedescendant", "hit" + at); list.children[at].scrollIntoView({ block: "nearest" }); } };
  const go = row => { close(); box.value = ""; box.blur(); unfold(); panel.person(row[0], true); };
  box.oninput = async () => {
    const mine = ++turn, found = await find(box.value);
    if (mine !== turn) return;
    hits = found.slice(0, 12);
    at = hits.length ? 0 : -1;
    list.replaceChildren(...hits.map((row, i) => {
      const item = document.createElement("li"), count = document.createElement("span");
      item.id = "hit" + i;
      item.setAttribute("role", "option");
      count.textContent = row[7] === "Chess player" ? "Chess player" :
        row[6] === 1 ? "once" : row[6].toLocaleString("en-CA") + " times";
      if (row[7] && row[7] !== "Chess player") { const by = document.createElement("small"); by.textContent = row[1]; const both = document.createElement("div"); both.append(row[7], by); item.append(both, count); } else item.append(row[1], count);
      item.onpointerdown = event => { event.preventDefault(); go(row); };
      return item;
    }));
    if (!hits.length && key(box.value).length > 1) { const none = document.createElement("li"); none.textContent = "No person or show by that name"; list.append(none); }
    list.hidden = !list.children.length;
    box.setAttribute("aria-expanded", !list.hidden);
    mark();
  };
  box.onkeydown = event => {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") { event.preventDefault(); if (hits.length) { at = (at + (event.key === "ArrowDown" ? 1 : -1) + hits.length) % hits.length; mark(); } }
    if (event.key === "Escape") { close(); box.blur(); }
  };
  box.onblur = close;
  $("search").onsubmit = event => { event.preventDefault(); if (hits[Math.max(0, at)] && box.value) go(hits[Math.max(0, at)]); };
  addEventListener("keydown", event => {
    if (event.key === "/" && !event.target.closest("input")) { event.preventDefault(); box.focus(); }
    if (event.key === "Escape" && !event.target.closest("input")) panel.home();
  });

  // links to a person or a pair
  const asked = new URLSearchParams(location.search), exact = async name => (await find(name)).find(row => key(row[1]) === key(name));
  const who = asked.get("who") && await exact(asked.get("who")), other = asked.get("with") && await exact(asked.get("with")), end = asked.get("to") && await exact(asked.get("to"));
  document.fonts.load("600 14px Geist").then(() => map.room());
  const topic = asked.has("topic") ? map.areas.findIndex(area => area.name === asked.get("topic")) : -1;
  map.start();
  if (who && end) panel.six(who[0], end[0]);
  else if (who && other) panel.pair(who[0], other[0], true);
  else if (who) panel.person(who[0], true);
  else if (asked.get("spread")) panel.waves.one(asked.get("spread"));
  else if (topic >= 0) panel.topic(topic, true);
  else panel.home();
  // the news desk, shared with the other apps
  const deskSide = $("desk"), openDesk = on => { document.body.classList.toggle("desk-on", on); $("desk-open").hidden = on; try { localStorage.setItem("colloquy-desk", on ? "1" : "0"); } catch { /* private window */ } map.room(); };
  const desk = Desk.mount(deskSide, { app: "colloquy", theme: "dark", scroll: deskSide, src: "https://raw.githubusercontent.com/foreandr/foreandr.github.io/desk-data/colloquy.json", close: () => openDesk(false), goText: story => story.go?.topic ? "Watch it spread" : "Show on the map",
    can: story => story.go?.who || story.go?.topic || story.go?.show !== undefined,
    async go(story) {
      if (innerWidth <= 1180) openDesk(false);
      unfold();
      if (story.go.topic) return panel.waves.one(story.go.topic);
      if (story.go.show !== undefined) return panel.person(story.go.show, true);
      const [a, b] = await Promise.all(story.go.who.map(exact));
      if (a && b) panel.pair(a[0], b[0], true); else if (a) panel.person(a[0], true);
    } });
  $("desk-open").onclick = () => openDesk(true);
  let kept = "1"; try { kept = localStorage.getItem("colloquy-desk") ?? "1"; } catch { /* private window */ }
  openDesk(innerWidth > 1180 && kept === "1"); desk.load();
  window.graph = map;                                  // for tests
}

start().catch(error => {
  console.error(error);
  $("body").textContent = /webgl/i.test(error.message) ? "This map needs WebGL 2, which this browser has turned off." : "The map data didn't load. Refresh the page to try again.";
});
