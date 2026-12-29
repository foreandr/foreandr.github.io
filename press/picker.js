import { element, market, number } from "./ui.js?v=tags1";

// Each filter is { mode, set }. "all" shows everything, "only" shows the set, "except" hides it.
// Keeping the mode means areas and countries that first appear later land on the right side.
const names = { areas: "Coverage areas", countries: "Countries" };
const everything = { areas: "All areas", countries: "All countries" };
const filters = { areas: { mode: "all", set: new Set() }, countries: { mode: "all", set: new Set() } };
const choices = { areas: [], countries: [] };
const allAreas = [
  "Adult industry", "Cars", "Economics", "Fashion", "Feminism & gender",
  "Film & TV", "Finance", "Food", "Gaming", "Logistics & trade",
  "Manosphere & men's issues", "Music & pop culture", "Politics", "Science & environment", "Sports",
  "Technology", "War & conflict", "World news",
];
const label = { areas: value => value, countries: market };
const store = "press-filters";
const dialog = document.querySelector("#picker");
const list = document.querySelector("#picker-list");
const search = document.querySelector("#picker-search");
const nation = document.querySelector("#country");
let open = "areas";
let changed = () => {};

try {
  const saved = JSON.parse(localStorage.getItem(store) ?? "{}");
  for (const kind of Object.keys(filters)) {
    if (["only", "except"].includes(saved[kind]?.mode) && Array.isArray(saved[kind].set) && saved[kind].set.length) {
      filters[kind] = { mode: saved[kind].mode, set: new Set(saved[kind].set.map(String)) };
    }
  }
} catch { /* storage can be blocked; the filters still work */ }

export function allows(kind, value) {
  const { mode, set } = filters[kind];
  return mode === "all" || set.has(value) === (mode === "only");
}

export const nothingOn = () => Object.values(filters).some(filter => filter.mode === "only" && !filter.set.size);

// General outlets file stories under sections, so use the link's section when it has one.
const sections = [
  ["Sports", /(?:^|-)(?:sports?|deportes?|esportes?|desporto|sporty?|sporten|spor|futbol|football|futebol|fodbold|fotbal|fudbal|nogomet|voetbal|fussball|calcio|soccer|basketball|baseball|wwe|cricket|nfl|nba|nhl|mlb|ufc|tennis|hockey|rugby|golf)(?:-|$)/],
  ["Politics", /(?:^|-)(?:politics|politica|politique|politik|politika|polityka|elections?|elecciones)(?:-|$)/],
  ["Technology", /(?:^|-)(?:tech|technology|tecnologia|technologie|technik)(?:-|$)/],
  ["Film & TV", /(?:^|-)(?:entertainment|entretenimiento|bollywood|movies|cinema|television)(?:-|$)/],
  ["Economics", /(?:^|-)(?:business|economy|economia|economie|wirtschaft)(?:-|$)/],
];

export function areaOf(item) {
  if (item.beat !== "World news") return item.beat;
  try {
    const { hostname, pathname } = new URL(item.url);
    const parts = [hostname.split(".")[0], ...pathname.split("/").slice(1, -1)].map(part => part.toLowerCase());
    return sections.find(([, words]) => parts.some(part => part.length < 30 && words.test(part)))?.[0] ?? item.beat;
  } catch {
    return item.beat;
  }
}

// The area most of the coverage comes from. A named beat beats "World news" in a tie.
export function mainArea(items) {
  const tally = new Map();
  for (const item of items) tally.set(areaOf(item), (tally.get(areaOf(item)) ?? 0) + 1);
  return [...tally].sort((a, b) => b[1] - a[1] || (a[0] === "World news") - (b[0] === "World news") || a[0].localeCompare(b[0]))[0]?.[0];
}

// "Only tech": any tech coverage is enough. "All but sports": drop it when sports is its main area.
export function passesAreas(items) {
  const { mode } = filters.areas;
  if (mode === "all") return true;
  if (mode === "only") return items.some(item => allows("areas", areaOf(item)));
  return allows("areas", mainArea(items));
}

function summary(kind) {
  const { mode, set } = filters[kind];
  if (mode === "all") return everything[kind];
  const picked = [...set].map(label[kind]).sort((a, b) => a.localeCompare(b));
  if (!picked.length) return "None";
  const short = picked.length < 3 ? picked.join(", ") : number.format(picked.length);
  if (mode === "except") return "All but " + short;
  return picked.length < 3 ? short : short + " selected";
}

function sync() {
  const { mode, set } = filters.countries;
  nation.value = mode === "only" && set.size === 1 ? [...set][0] : "";
  for (const kind of Object.keys(filters)) document.querySelector("#open-" + kind).textContent = summary(kind);
}

function apply(kind, on) {
  const all = choices[kind];
  if (all.every(value => on.has(value))) filters[kind] = { mode: "all", set: new Set() };
  else if (on.size > all.length / 2) filters[kind] = { mode: "except", set: new Set(all.filter(value => !on.has(value))) };
  else filters[kind] = { mode: "only", set: on };
  save();
  sync();
  changed(kind);
}

function save() {
  try {
    localStorage.setItem(store, JSON.stringify(Object.fromEntries(Object.entries(filters)
      .map(([name, filter]) => [name, { mode: filter.mode, set: [...filter.set] }]))));
  } catch { /* not saved, still applied */ }
}

const toast = document.querySelector("#undo");

function hideArea(area) {
  const before = filters.areas;
  const next = current("areas");
  next.delete(area);
  apply("areas", next);
  toast.querySelector("span").textContent = area + " is hidden.";
  toast.querySelector("#undo-hide").onclick = () => {
    toast.hidden = true;
    filters.areas = before;
    save();
    sync();
    changed("areas");
  };
  toast.hidden = false;
}

// Says which area an item is filed under, with a button to switch that whole area off.
export function areaTag(items, onHide) {
  const area = mainArea(items);
  const tag = element("span", null, "area-tag");
  tag.append(element("span", area));
  if (allows("areas", area)) {
    const button = element("button", "Hide");
    button.type = "button";
    button.setAttribute("aria-label", "Hide all " + area);
    button.title = "Hide all " + area;
    button.addEventListener("click", () => {
      const settle = onHide?.(area);
      hideArea(area);
      settle?.();
      toast.querySelector("#undo-hide").focus({ preventScroll: true });
    });
    tag.append(button);
  }
  return tag;
}

const current = kind => new Set(choices[kind].filter(value => allows(kind, value)));

function draw() {
  document.querySelector("#picker-title").textContent = names[open];
  for (const kind of Object.keys(filters)) {
    document.querySelector("#show-" + kind).setAttribute("aria-pressed", String(kind === open));
  }
  const term = search.value.trim().toLowerCase();
  const on = current(open);
  document.querySelector("#picker-count").textContent = number.format(on.size) + " of " + number.format(choices[open].length) + " on";
  list.replaceChildren(...choices[open]
    .map(value => [value, label[open](value)])
    .filter(([, name]) => name.toLowerCase().includes(term))
    .sort((a, b) => a[1].localeCompare(b[1]))
    .map(([value, name]) => {
      const row = element("li");
      const tick = element("label");
      const box = element("input");
      box.type = "checkbox";
      box.checked = on.has(value);
      box.dataset.value = value;
      box.addEventListener("change", () => {
        const next = current(open);
        if (box.checked) next.add(value);
        else next.delete(value);
        update(next, value);
      });
      tick.append(box, element("span", name));
      const only = element("button", "Only");
      only.type = "button";
      only.setAttribute("aria-label", "Show only " + name);
      only.addEventListener("click", () => update(new Set([value]), value));
      row.append(tick, only);
      return row;
    }));
}

function update(next, focus) {
  const top = list.scrollTop;
  apply(open, next);
  draw();
  list.scrollTop = top;
  if (focus) [...list.querySelectorAll("input")].find(box => box.dataset.value === focus)?.focus();
}

function show(kind) {
  open = kind;
  toast.hidden = true;
  search.value = "";
  draw();
  if (!dialog.open) dialog.showModal();
}

export function setChoices(kind, values) {
  choices[kind] = [...new Set([...(kind === "areas" ? allAreas : []), ...values, ...filters[kind].set])];
  sync();
  if (dialog.open) draw();
}

export function pickCountry(code) {
  filters.countries = { mode: "only", set: new Set([code]) };
  sync();
}

export function onPick(listener) {
  changed = listener;
}

for (const kind of Object.keys(filters)) {
  document.querySelector("#open-" + kind).addEventListener("click", () => show(kind));
  document.querySelector("#show-" + kind).addEventListener("click", () => show(kind));
}
document.querySelector("#picker-all").addEventListener("click", () => update(new Set(choices[open])));
document.querySelector("#picker-none").addEventListener("click", () => update(new Set()));
search.addEventListener("input", draw);
document.querySelector("#undo-close").addEventListener("click", () => { toast.hidden = true; });
dialog.addEventListener("click", event => { if (event.target === dialog) dialog.close(); });
sync();
