import { ago, element, link, market, number, pager, setOptions } from "/press/ui.js?v=tags1";

const source = "https://raw.githubusercontent.com/foreandr/foreandr.github.io/youtube-data/trends.json";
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

function videoCard(video) {
  const card = element("li", null, "video");
  const address = "https://www.youtube.com/watch?v=" + video.id;
  const thumb = link(address, "");
  thumb.className = "thumb";
  thumb.tabIndex = -1;
  thumb.setAttribute("aria-hidden", "true");
  const image = element("img");
  image.src = "https://i.ytimg.com/vi/" + video.id + "/mqdefault.jpg";
  image.alt = "";
  image.loading = "lazy";
  thumb.append(image, element("span", video.live ? "LIVE" : clock(video.seconds), "length"));
  const title = element("h3");
  title.dir = "auto";
  title.append(link(address, video.title));
  const channel = element("p");
  channel.append(link("https://www.youtube.com/channel/" + video.channelId, video.channel),
    (video.subs ? " · " + short.format(video.subs) + " subscribers" : "") + (video.country ? " · " + market(video.country) : ""));
  card.append(thumb, title, channel,
    facts([[short.format(video.views), "views"], video.comments != null && [short.format(video.comments), "comments"], video.likes != null && [short.format(video.likes), "likes"]]),
    facts([video.gain > 0 && ["+" + short.format(video.gain), "views an hour"], ["", "posted " + ago(video.posted)]]), themeTag(video.theme));
  return card;
}

function storyRow(story) {
  const row = element("li", null, "story");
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
  row.append(title, facts([[number.format(story.channels), "channels"], [number.format(story.count), "videos"], [short.format(story.views), "views"],
    [short.format(story.comments), "comments"], story.gain > 0 && ["+" + short.format(story.gain), "views an hour"]]), foot, videos);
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

async function load() {
  try {
    const reply = await fetch(source, { cache: "no-cache", signal: AbortSignal.timeout(20000) });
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
