// Small charts and storage totals shared by every app on this site.
const number = new Intl.NumberFormat("en-CA");

function make(name, text, className) {
  const node = document.createElement(name);
  if (text != null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function figure(title, note) {
  const box = make("figure", null, "chart");
  const caption = make("figcaption");
  caption.append(make("strong", title));
  if (note) caption.append(make("span", note));
  box.append(caption);
  return box;
}

// rows: { label, value, text, before }. "before" draws a tick for an earlier value.
export function bars(title, note, rows, onPick) {
  const box = figure(title, note);
  const most = Math.max(...rows.map(row => Math.max(row.value, row.before ?? 0)), 1);
  const list = make("ol", null, "bars");
  for (const row of rows) {
    const item = make("li");
    const line = make(onPick ? "button" : "div", null, "bar-row");
    if (onPick) {
      line.type = "button";
      line.addEventListener("click", () => onPick(row));
    }
    const track = make("span", null, "bar-track");
    track.setAttribute("aria-hidden", "true");
    const fill = make("span", null, "fill");
    fill.style.width = Math.max(row.value ? .8 : 0, 100 * row.value / most) + "%";
    track.append(fill);
    if (row.before != null) {
      const tick = make("span", null, "tick");
      tick.style.left = 100 * row.before / most + "%";
      track.append(tick);
    }
    line.append(make("span", row.label, "bar-label"), make("span", row.text ?? number.format(row.value), "bar-value"), track);
    item.append(line);
    list.append(item);
  }
  box.append(list);
  return box;
}

// points: { label, value, text }, in time order. ends: the words under the first and last column.
export function columns(points, { title, note, ends, label } = {}) {
  const box = title ? figure(title, note) : make("figure", null, "chart mini");
  const most = Math.max(...points.map(point => point.value), 1);
  const plot = make("div", null, "columns");
  plot.setAttribute("role", "img");
  plot.setAttribute("aria-label", (label ?? title) + ". " + points.map(point => point.label + ": " + point.text).join("; "));
  const tip = make("span", null, "chart-tip");
  tip.hidden = true;
  points.forEach((point, index) => {
    const column = make("span", null, "column");
    const fill = make("span");
    fill.style.height = (point.value ? Math.max(3, 100 * point.value / most) : 0) + "%";
    column.append(fill);
    column.addEventListener("pointerenter", () => {
      tip.textContent = point.label + ": " + point.text;
      tip.style.left = 100 * (index + .5) / points.length + "%";
      tip.classList.toggle("from-right", index > points.length * .66);
      tip.classList.toggle("from-left", index < points.length * .33);
      tip.hidden = false;
    });
    plot.append(column);
  });
  plot.addEventListener("pointerleave", () => { tip.hidden = true; });
  plot.append(tip);
  box.append(plot);
  if (ends) {
    const axis = make("div", null, "column-ends");
    axis.append(make("span", ends[0]), make("span", ends[1]));
    box.append(axis);
  }
  return box;
}

export function fileSize(bytes) {
  return bytes < 1e6 ? Math.max(1, Math.round(bytes / 1e3)) + " KB" : (bytes / 1e6).toFixed(bytes < 1e8 ? 1 : 0) + " MB";
}

// ---- storage: what each app keeps, read from the repository itself

const REPO = "https://api.github.com/repos/foreandr/foreandr.github.io/git/trees/";
export const STORES = {
  penumbra: [["penumbra-data", { "c/": "Conversations", "": "List of people" }]],
  "money-flows": [["money-flows-data", { "d/": "Details of every name", "e/": "Records behind every link", "": "Names, links and findings" }], ["money-flows-past", { "": "Ten years of totals" }]],
  science: [["science-data", { "p/": "Titles and links", "": "Retractions" }]],
  press: [["press-data", { "archive/articles/": "Every article read", "archive/posts/": "Every X post cited", "archive/": "Best posts and totals", "history/": "Past rankings", "spread-history/": "Past stories", "": "Latest data" }]],
  youtube: [["youtube-data", { state: "Channels and videos followed", "": "What this page shows" }]],
  sentience: [["city-data", { "": "Toronto city files" }], ["world-data", { "": "World Bank, regions and places" }], ["country-data", { "": "Fresh country figures" }], ["sky-data", { sats: "Satellite orbits", "": "Recorded flights" }], ["main", { "sentience/data/": "Saved maps and figures", "sentience/": "The app itself" }]],
  graph: [["main", { "graph/data/tiles": "The map, in squares", "graph/data/videos": "Every video, once", "graph/data/people": "People and search", "graph/data/links": "Who is linked to whom", "graph/data/": "Shows and topics", "graph/": "The app itself" }]],
};

async function tree(branch) {
  const key = "tree-" + branch;
  try {
    const saved = JSON.parse(localStorage.getItem(key));
    if (Date.now() - saved.at < 30 * 60_000) return saved.files;
  } catch { /* nothing saved yet */ }
  const reply = await fetch(REPO + branch + "?recursive=1", { signal: AbortSignal.timeout(15000) });
  if (!reply.ok) throw new Error("GitHub did not answer");
  const files = (await reply.json()).tree.filter(item => item.type === "blob").map(item => [item.path, item.size]);
  try { localStorage.setItem(key, JSON.stringify({ at: Date.now(), files })); } catch { /* asked again next time */ }
  return files;
}

export async function stored(app) {
  const totals = new Map();
  let count = 0;
  for (const [branch, names] of STORES[app]) {
    for (const [path, size] of await tree(branch)) {
      const start = Object.keys(names).find(name => path.startsWith(name));
      if (start == null) continue;
      totals.set(names[start], (totals.get(names[start]) ?? 0) + size);
      count += 1;
    }
  }
  const parts = [...totals].map(([label, value]) => ({ label, value, text: fileSize(value) })).sort((a, b) => b.value - a.value);
  return { parts, count, bytes: parts.reduce((sum, part) => sum + part.value, 0) };
}

export async function storageChart(app) {
  const found = await stored(app);
  return bars("Storage used: " + fileSize(found.bytes), "Compressed size of the " + number.format(found.count) + " files this app keeps on GitHub.", found.parts);
}
