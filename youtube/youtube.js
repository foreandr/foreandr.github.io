import { bars, columns, storageChart } from "/charts.js?v=5";
import { ago, element, link, market, number, pager, setOptions } from "/press/ui.js?v=tags1";

const source = "https://raw.githubusercontent.com/foreandr/foreandr.github.io/youtube-data/trends.json";
const day = new Intl.DateTimeFormat("en-CA", { weekday: "short", hour: "numeric" });
const $ = id => document.querySelector("#" + id);
const [query, theme, country, age, length, sort, status, list] =
  ["query", "theme", "country", "age", "length", "sort", "status", "videos"].map($);
const HOUR = 3600;
let feed;
let byId = new Map();
let view = "stories";

function stored(name) {
  try { return JSON.parse(localStorage.getItem(name) ?? "[]").filter(item => typeof item === "string"); } catch { return []; }
}
function store(name, value) {
  try { localStorage.setItem(name, JSON.stringify([...value])); } catch { /* works until the page closes */ }
}
const hidden = new Set(stored("youtube-hidden"));
let watched = stored("youtube-watch");

const short = new Intl.NumberFormat("en-CA", { notation: "compact", maximumFractionDigits: 1 });
const plural = (count, word) => number.format(count) + " " + word + (count === 1 ? "" : "s");
const reach = video => video.views / Math.max(1000, video.subs);
const heat = video => 1000 * (video.comments ?? 0) / Math.max(1, video.views);

const videoSorts = {
  gain: ["Most views an hour", (a, b) => (b.gain ?? -1) - (a.gain ?? -1) || b.views - a.views],
  views: ["Most views", (a, b) => b.views - a.views],
  comments: ["Most comments", (a, b) => (b.comments ?? -1) - (a.comments ?? -1)],
  likes: ["Most likes", (a, b) => (b.likes ?? -1) - (a.likes ?? -1)],
  heat: ["Most comments per view", (a, b) => heat(b) - heat(a)],
  reach: ["Biggest for its channel", (a, b) => reach(b) - reach(a)],
  newest: ["Newest first", (a, b) => b.posted - a.posted],
};
const storySorts = {
  channels: ["Most channels", (a, b) => b.channels - a.channels || b.views - a.views],
  gain: ["Most views an hour", (a, b) => b.gain - a.gain],
  views: ["Most views", (a, b) => b.views - a.views],
  comments: ["Most comments", (a, b) => b.comments - a.comments],
  newest: ["Newest first", (a, b) => b.newest - a.newest],
};
const views = {
  stories: { name: "Stories", sort: "channels", sorts: storySorts },
  growing: { name: "Growing fastest", sort: "gain", sorts: videoSorts, test: video => video.gain > 0 },
  top: { name: "Top videos", sort: "views", sorts: videoSorts, test: () => true },
  small: { name: "Small channel, big video", sort: "reach", sorts: videoSorts, test: video => video.views >= 20000 && video.subs > 0 && reach(video) >= 2 },
};

// Whole words, so "ice" does not match "police". Scripts without spaces match anywhere.
function finder(text) {
  const term = text.trim().toLowerCase();
  if (!term) return () => true;
  const safe = term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const pattern = /^[\p{Script=Latin}\p{N}\s'&.-]+$/u.test(term) ? new RegExp("(?<![\\p{L}\\p{N}])" + safe, "iu") : new RegExp(safe, "iu");
  return video => pattern.test(video.title) || pattern.test(video.channel);
}

const recent = (posted, hours = Number(age.value)) => posted >= Date.now() / 1000 - hours * HOUR;

function videoFilter() {
  const found = finder(query.value);
  return video => recent(video.posted) && !hidden.has(video.theme)
    && (!theme.value || video.theme === theme.value) && (!country.value || video.country === country.value)
    && (!length.value || (length.value === "short") === (video.seconds <= 180)) && found(video);
}

function matching(name) {
  const passes = videoFilter();
  if (name !== "stories") return feed.videos.filter(video => views[name].test(video) && passes(video));
  // A story shows if any of its videos passes. Its own theme decides whether it is hidden.
  return feed.stories.filter(story => !hidden.has(story.theme) && (!theme.value || story.theme === theme.value)
    && story.videos.some(id => byId.has(id) && passes({ ...byId.get(id), theme: story.theme })));
}

function themeTag(name) {
  const tag = element("span", null, "area-tag");
  const button = element("button", "Hide");
  button.type = "button";
  button.setAttribute("aria-label", "Hide all " + name);
  button.addEventListener("click", () => {
    hidden.add(name);
    store("youtube-hidden", hidden);
    render();
    $("hidden-themes").querySelector("button")?.focus({ preventScroll: true });
  });
  tag.append(element("span", name), button);
  return tag;
}

function clock(total) {
  const parts = [Math.floor(total / HOUR), Math.floor(total % HOUR / 60), total % 60];
  if (!parts[0]) parts.shift();
  return parts.map((part, index) => index ? String(part).padStart(2, "0") : part).join(":");
}

function facts(pairs) {
  const line = element("p");
  pairs.filter(Boolean).forEach(([value, label], index) => line.append(index ? " · " : "", element("b", value), " " + label));
  return line;
}

// ---- players. Each one costs tens of megabytes, so only a few near the middle of the screen exist at once.
const LIMIT = matchMedia("(max-width: 700px)").matches ? 2 : 6;
const byTap = Boolean(navigator.connection?.saveData);
const near = new Set();
const loaded = new Set();
let playing;
let settling;

function mount(box, autoplay) {
  if (loaded.has(box)) return;
  const frame = element("iframe");
  frame.src = "https://www.youtube-nocookie.com/embed/" + box.dataset.video + "?rel=0" + (autoplay ? "&autoplay=1" : "");
  frame.title = box.dataset.title;
  frame.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen";
  frame.allowFullscreen = true;
  frame.referrerPolicy = "strict-origin-when-cross-origin";
  box.append(frame);
  box.classList.add("on");
  loaded.add(box);
}

function unmount(box) {
  box.querySelector("iframe")?.remove();
  box.classList.remove("on");
  loaded.delete(box);
  if (playing === box) playing = null;
}

function settle() {
  for (const box of [...near, ...loaded]) {
    if (box.isConnected) continue;
    near.delete(box);
    unmount(box);
    watcher.unobserve(box);
  }
  const middle = innerHeight / 2;
  const distance = box => { const { top, bottom } = box.getBoundingClientRect(); return Math.abs((top + bottom) / 2 - middle); };
  const room = LIMIT - (playing ? 1 : 0);
  const wanted = byTap ? [] : [...near].filter(box => box !== playing).sort((a, b) => distance(a) - distance(b)).slice(0, room);
  for (const box of [...loaded]) if (box !== playing && !wanted.includes(box)) unmount(box);
  wanted.forEach(box => mount(box, false));
}

// Waits for the scroll to stop, so flying past a hundred videos loads none of them.
function soon() {
  clearTimeout(settling);
  settling = setTimeout(settle, 350);
}
const watcher = new IntersectionObserver(entries => {
  for (const entry of entries) entry.isIntersecting ? near.add(entry.target) : near.delete(entry.target);
  soon();
});
addEventListener("scroll", soon, { passive: true });
// Clicking into a player moves focus to it, which is how the page knows which one to keep.
addEventListener("blur", () => setTimeout(() => {
  const box = document.activeElement?.closest?.(".player");
  if (box) playing = box;
}));

function player(video) {
  const box = element("div", null, "player");
  box.dataset.video = video.id;
  box.dataset.title = video.title;
  const press = element("button", null, "thumb");
  press.type = "button";
  press.setAttribute("aria-label", "Play " + video.title);
  const image = element("img");
  image.src = "https://i.ytimg.com/vi/" + video.id + "/mqdefault.jpg";
  image.alt = "";
  image.loading = "lazy";
  press.append(image, element("span", video.live ? "LIVE" : clock(video.seconds), "length"));
  press.addEventListener("click", () => {
    if (playing && playing !== box) unmount(playing);
    playing = box;
    mount(box, true);
    soon();
  });
  box.append(press);
  watcher.observe(box);
  return box;
}

function videoCard(video) {
  const card = element("li", null, "video");
  const address = "https://www.youtube.com/watch?v=" + video.id;
  const title = element("h3");
  title.dir = "auto";
  title.append(link(address, video.title));
  const channel = element("p");
  channel.append(link("https://www.youtube.com/channel/" + video.channelId, video.channel),
    (video.subs ? " · " + short.format(video.subs) + " subscribers" : "") + (video.country ? " · " + market(video.country) : ""));
  card.append(player(video), title, channel,
    facts([[short.format(video.views), "views"], video.comments != null && [short.format(video.comments), "comments"], video.likes != null && [short.format(video.likes), "likes"]]),
    facts([video.gain > 0 && ["+" + short.format(video.gain), "views an hour"], ["", "posted " + ago(video.posted)]]), themeTag(video.theme));
  return card;
}

function storyRow(story) {
  const row = element("li", null, "story");
  const body = element("div", null, "story-body");
  const lead = byId.get(story.videos.find(id => byId.has(id)));
  const title = element("h3", story.title);
  title.dir = "auto";
  const foot = element("div", null, "story-foot");
  const open = element("button", "Show the videos", "text-button");
  open.type = "button";
  open.setAttribute("aria-expanded", "false");
  const videos = element("ul", null, "videos");
  videos.hidden = true;
  open.addEventListener("click", () => {
    if (!videos.childElementCount) videos.append(...story.videos.filter(id => byId.has(id)).map(id => videoCard(byId.get(id))));
    videos.hidden = !videos.hidden;
    open.textContent = videos.hidden ? "Show the videos" : "Hide the videos";
    open.setAttribute("aria-expanded", String(!videos.hidden));
  });
  foot.append(themeTag(story.theme), element("span", "Shared words: " + story.words.join(", "), "muted"), open);
  body.append(title, facts([[number.format(story.channels), "channels"], [number.format(story.count), "videos"], [short.format(story.views), "views"],
    [short.format(story.comments), "comments"], story.gain > 0 && ["+" + short.format(story.gain), "views an hour"]]));
  if (story.timeline) {
    const step = 72 / story.timeline.length;
    body.append(columns(story.timeline.map((value, index) => ({
      value, text: plural(value, "video"), label: "6 hours from " + day.format((feed.updatedAt - (story.timeline.length - index) * step * HOUR) * 1000),
    })), { ends: ["3 days ago", "Last check"], label: "Videos posted every six hours" }));
  }
  if (story.angles?.length) {
    const angles = element("ul", null, "angles");
    for (const angle of story.angles) {
      const item = element("li");
      const go = link("https://www.youtube.com/watch?v=" + angle.videos[0], angle.title);
      go.dir = "auto";
      item.append(go, " " + plural(angle.channels, "channel"));
      angles.append(item);
    }
    body.append(element("p", "Angles", "angles-title"), angles);
  }
  body.append(foot);
  if (lead) row.append(player(lead));
  row.append(body, videos);
  return row;
}

const pages = pager({
  container: list, control: $("more"), pageSize: 24, row: item => item.videos ? storyRow(item) : videoCard(item),
  onChange(shown, total) {
    const waiting = view === "growing" && !feed.videos.some(video => video.gain != null);
    status.textContent = total ? (view === "stories" ? (total === 1 ? "1 story" : number.format(total) + " stories") : plural(total, "video")) + (shown < total ? ", showing " + number.format(shown) : "") + ". Last collected " + ago(feed.updatedAt) + "."
      : waiting ? "Growth needs two collections to compare. Check back after the next one." : "Nothing matches these filters. Last collected " + ago(feed.updatedAt) + ".";
  },
});

function drawWatch() {
  $("watch-list").replaceChildren(...watched.map(word => {
    const found = finder(word);
    const item = element("li");
    const pick = element("button", word + " " + number.format(feed.videos.filter(video => recent(video.posted) && found(video)).length));
    const on = query.value.trim().toLowerCase() === word;
    pick.type = "button";
    pick.setAttribute("aria-pressed", String(on));
    pick.addEventListener("click", () => {
      query.value = on ? "" : word;
      if (!on && view === "stories") open("top");
      else render();
    });
    const drop = element("button", "✕");
    drop.type = "button";
    drop.setAttribute("aria-label", "Stop watching " + word);
    drop.addEventListener("click", () => {
      watched = watched.filter(other => other !== word);
      store("youtube-watch", watched);
      drawWatch();
    });
    item.append(pick, drop);
    return item;
  }));
}

function drawHidden() {
  const note = $("hidden-themes");
  note.hidden = !hidden.size;
  const show = element("button", "Show everything", "text-button");
  show.type = "button";
  show.addEventListener("click", () => { hidden.clear(); store("youtube-hidden", hidden); render(); });
  note.replaceChildren("Hidden: " + [...hidden].sort().join(", ") + ". ", show);
}

function render() {
  $("views").replaceChildren(...Object.entries(views).map(([name, item]) => {
    const button = element("button", item.name);
    button.type = "button";
    button.append(element("span", number.format(matching(name).length)));
    button.setAttribute("aria-pressed", String(name === view));
    button.addEventListener("click", () => { open(name); $("views").querySelector("[aria-pressed=true]").focus(); });
    return button;
  }));
  list.classList.toggle("stories-view", view === "stories");
  drawWatch();
  drawHidden();
  pages.reset(matching(view).sort(views[view].sorts[sort.value][1]));
}

function open(name) {
  view = name;
  sort.replaceChildren(...Object.entries(views[name].sorts).map(([key, [label]]) => new Option(label, key)));
  sort.value = views[name].sort;
  try { history.replaceState(null, "", "#" + name); } catch { /* some previews block this */ }
  render();
}

// The bars are for everything collected, not just what the filters leave.
function drawCharts() {
  const grid = $("charts").querySelector("div");
  const made = [];
  if (feed.rising?.length) made.push(bars("Names taking off this week", "Channels using the name in the last three days. The dark tick is the four days before that. Click one to see its videos.",
    feed.rising.map(item => ({ label: item.word.replace(/(^|\s)\p{L}/gu, letter => letter.toUpperCase()), value: item.now, before: item.before, text: number.format(item.now) + ", was " + number.format(item.before), word: item.word })),
    row => { query.value = row.word.split(" ").at(-1); open("top"); $("views").scrollIntoView({ block: "start" }); }));
  if (feed.themes?.length) made.push(bars("Views by theme", "All videos posted in the last two days. Click a theme to filter.",
    feed.themes.slice(0, 12).map(item => ({ label: item.theme, value: item.views, text: short.format(item.views) + " views, " + short.format(item.videos) + " videos" })),
    row => { theme.value = row.label; if (theme.value !== row.label) theme.value = ""; render(); }));
  grid.replaceChildren(...made);
  if ($("charts").hidden && matchMedia("(max-width: 700px)").matches) $("charts").open = false;
  $("charts").hidden = false;
  storageChart("youtube").then(chart => grid.append(chart)).catch(() => grid.append(element("p", "Storage size is unavailable right now.", "muted")));
}

async function read() {
  const options = { cache: "no-cache", signal: AbortSignal.timeout(20000) };
  const packed = await fetch(source + ".gz", options);
  if (packed.ok) return new Response(packed.body.pipeThrough(new DecompressionStream("gzip")));
  return fetch(source, options); // how it was published before
}

async function load() {
  try {
    const reply = await read();
    if (reply.status === 404) {
      status.textContent = "The first collection has not run yet.";
      return;
    }
    if (!reply.ok) throw new Error("Unavailable");
    const next = await reply.json();
    if (feed && next.updatedAt <= feed.updatedAt) return;
    const first = !feed;
    feed = next;
    byId = new Map(feed.videos.map(video => [video.id, video]));
    setOptions(theme, "All themes", [...new Set(feed.videos.map(video => video.theme))].sort().map(name => [name, name]));
    setOptions(country, "All countries", [...new Set(feed.videos.map(video => video.country).filter(Boolean))].map(code => [code, market(code)]).sort((a, b) => a[1].localeCompare(b[1])));
    $("size").textContent = "Watching " + number.format(feed.read ?? feed.channels) + " channels and following " + number.format(feed.tracked) + " videos from the last week.";
    for (const id of ["size", "filters", "watch"]) $(id).hidden = false;
    drawCharts();
    if (first) open(views[location.hash.slice(1)] ? location.hash.slice(1) : feed.stories.length ? "stories" : "top");
    else render();
  } catch {
    if (!feed) status.textContent = "The videos are unavailable right now. This page will retry.";
  }
}

let typing;
query.addEventListener("input", () => { clearTimeout(typing); typing = setTimeout(render, 180); });
for (const control of [theme, country, age, length, sort]) control.addEventListener("change", render);
$("watch-form").addEventListener("submit", event => {
  event.preventDefault();
  const word = $("watch-word").value.trim().toLowerCase();
  if (word && !watched.includes(word)) watched.push(word);
  $("watch-word").value = "";
  store("youtube-watch", watched);
  drawWatch();
});
load();
setInterval(load, 300_000);
