import { ago, data, element, link, localDate, market, number, pager, whole } from "./ui.js?v=tags1";
import { clearTweets, tweet } from "./embeds.js?v=tags1";
import { allows, areaOf, areaTag, nothingOn, passesAreas } from "./picker.js?v=tags1";

const $ = id => document.querySelector("#" + id);
const [nation, query, sort, age, status, detail] =
  ["country", "query", "post-sort", "age", "desk-status", "detail"].map($);
const HOUR = 3600;
const RECENT = 12;
const ENOUGH = 20; // fewer matched articles than this, or under half as many stories, says nothing about what a country is missing
const narrow = matchMedia("(max-width: 860px)");
let feed;
let view = "";
let chosen = "";
let live = true;

const plural = (count, word, many = word + "s") => number.format(count) + " " + (count === 1 ? word : many);
const place = code => (/^(US|GB|NL|PH|AE|DO|CZ)$/.test(code) ? "the " : "") + market(code);

// Words that mean a country beyond its own name. Names in other languages come from the browser.
const extra = {
  AU: "australian australians", BR: "brazilian brasileño brasileiro", CA: "canadian canadians canadien canadienne canadiense ottawa toronto alberta quebec carney",
  CN: "chinese beijing", CO: "colombian colombiano", DE: "german germans berlin", ES: "spanish madrid", FR: "french paris",
  GB: "british uk britain london", GR: "greek athens", IE: "irish dublin", IL: "israeli israelis", IN: "indian indians delhi modi",
  IT: "italian rome", JP: "japanese tokyo", KR: "korean seoul", MX: "mexican mexicano sheinbaum", PK: "pakistani", PL: "polish warsaw",
  RU: "russian moscow putin", TR: "turkish ankara", UA: "ukrainian kyiv zelensky zelenskyy", US: "american americans u.s. washington trump",
  VE: "venezuelan caracas",
};
const tongues = ["en", "es", "fr", "pt", "de", "it", "pl", "el", "ru", "uk", "tr", "nl", "ro", "sr", "ar", "hi", "ja", "ko", "zh", "he"];
const patterns = new Map();

function about(code) {
  if (!patterns.has(code)) {
    const words = new Set((extra[code] ?? "").split(" ").filter(Boolean));
    for (const tongue of tongues) {
      try { words.add(new Intl.DisplayNames([tongue], { type: "region" }).of(code)); } catch { /* unknown code */ }
    }
    const escaped = [...words].map(word => word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
    patterns.set(code, new RegExp("(?<!\\p{L})(?:" + escaped.join("|") + ")(?!\\p{L})", "iu"));
  }
  return patterns.get(code);
}

const countries = story => story.places ??= [...new Set(story.pickups.map(item => item.market))];
const gained = story => story.gained ??= new Set(story.pickups
  .filter(item => item.seenAt > feed.updatedAt - RECENT * HOUR).map(item => item.group)).size;
const newest = story => Math.max(...story.posts.map(post => post.posted));
const runs = (story, code) => countries(story).includes(code);
const abroad = (story, code) => story.pickups.filter(item => item.market !== code && about(code).test(item.title));

function viewList() {
  const code = nation.value;
  if (!code) return [
    { id: "wide", name: "In the most countries", sort: "countries", test: story => countries(story).length > 1,
      note: "Stories covered in two or more countries." },
    { id: "moving", name: "Growing in the last " + RECENT + " hours", sort: "moving", test: story => gained(story) > 1,
      note: "Two or more new articles showed up in that time, so more outlets are still jumping on it." },
    { id: "quiet", name: "Few likes, lots of coverage", sort: "reports", test: story => story.reports > 2 && story.likes < 1000,
      note: "Three or more articles, but the X post behind it has under 1,000 likes. You would miss these if you only watched what trends." },
  ];
  const { gap, read, stories: matched } = feed.nations[code] ?? { gap: null, read: 0, stories: 0 };
  const few = matched < ENOUGH / 2 || feed.stories.reduce((sum, story) => sum + story.pickups.filter(item => item.market === code).length, 0) < ENOUGH;
  const name = place(code);
  const list = [
    { id: "missing", name: "Big elsewhere, not found in " + name, sort: "countries",
      test: story => !runs(story, code) && story.reports > 2,
      note: "Three or more articles elsewhere used an X post about these. We found none doing that on the " + plural(read, "site")
        + " we read in " + name + ". They may still have covered it without linking the post, so check first."
        + (gap ? " Over this archive, " + gap.followed + " of " + gap.opened + " gaps like this were picked up there within 48 hours." : "") },
    { id: "home", name: "Running in " + name, sort: "reports", test: story => runs(story, code),
      note: "Stories with at least one article from " + name + ". Open one to compare the local angle with everyone else’s."
        + (few ? " We only matched " + plural(matched, "story", "stories") + " here, too few to say what " + name + " is missing." : "") },
    { id: "about", name: "About " + name + ", from abroad", sort: "reports", test: story => abroad(story, code).length > 0,
      note: "Foreign outlets naming " + name + " in the headline." },
  ];
  return few ? list.slice(1) : list;
}

function titleFor(story) {
  if (view !== "about") return { title: story.title, domain: story.titleFrom };
  const hits = abroad(story, nation.value);
  const best = hits.find(item => item.lang === "en") ?? hits[0];
  return best ?? { title: story.title, domain: story.titleFrom };
}

function lanes(story) {
  const box = element("div");
  const rows = new Map();
  const groups = new Set();
  const sorted = [...story.pickups].sort((a, b) => a.seenAt - b.seenAt);
  const hour = item => Math.max(0, (item.seenAt - story.started) / HOUR);
  const span = Math.max(24, Math.ceil(hour(sorted.at(-1)) / 24) * 24);
  for (const item of sorted) {
    if (!rows.has(item.market)) rows.set(item.market, []);
    rows.get(item.market).push([item, groups.has(item.group)]);
    groups.add(item.group);
  }
  let hidden = 0;
  [...rows].forEach(([code, items], index) => {
    if (index >= 8 && code !== nation.value) { hidden++; return; }
    const lane = element("div", null, "lane" + (code === nation.value ? " home" : ""));
    const track = element("div", null, "track");
    for (const [item, copy] of items) {
      const dot = element("span", null, copy ? "dot copy" : "dot");
      dot.style.left = hour(item) / span * 100 + "%";
      dot.title = item.domain + ", found " + Math.round(hour(item)) + "h after the first post";
      track.append(dot);
    }
    lane.append(element("span", market(code)), track);
    box.append(lane);
  });
  const scale = element("div", null, "lane");
  const ticks = element("div", null, "ticks");
  ticks.append(element("span", "First post"), element("span", span / 2 + "h"), element("span", span + "h"));
  scale.append(element("span"), ticks);
  box.append(scale);
  if (hidden) box.append(element("p", plural(hidden, "more country", "more countries") + " below.", "muted"));
  if (story.pickups.length > story.reports) box.append(element("p", "Hollow dots ran the same headline as another site.", "muted"));
  return box;
}

function framing(story) {
  const list = element("dl", null, "framing");
  const byPlace = Map.groupBy
    ? Map.groupBy(story.pickups, item => item.market)
    : story.pickups.reduce((map, item) => map.set(item.market, [...(map.get(item.market) ?? []), item]), new Map());
  const order = [...byPlace].sort((a, b) => (b[0] === nation.value) - (a[0] === nation.value) || b[1].length - a[1].length);
  for (const [code, items] of order) {
    list.append(element("dt", market(code) + (items.length > 1 ? " (" + items.length + ")" : "")));
    for (const item of items) {
      const row = element("dd");
      row.append(link(item.url, item.title || item.domain), element("span", " " + item.domain));
      if (item.lang && item.lang !== "en" && item.lang !== "und") {
        row.append(" ", link("https://translate.google.com/?sl=auto&tl=en&op=translate&text=" + encodeURIComponent(item.title), "Translate"));
      }
      list.append(row);
    }
  }
  return list;
}

function brief(story) {
  const { title } = titleFor(story);
  const lines = [title, "", plural(story.reports, "article") + " in " + plural(countries(story).length, "country", "countries")
    + ": " + countries(story).map(market).join(", ") + "."];
  if (nation.value && !runs(story, nation.value)) lines.push("No article linking the post found in " + place(nation.value) + " in our sample. Check before calling it a gap.");
  lines.push("As of " + localDate(feed.updatedAt) + ".", "", "Source posts:");
  for (const post of story.posts) lines.push("@" + post.author + " " + post.url);
  lines.push("", "Coverage:");
  for (const item of story.pickups.slice(0, 12)) lines.push(item.domain + " (" + market(item.market) + "): " + item.title, item.url);
  return lines.join("\n");
}

function fillDetail(story) {
  const heading = titleFor(story);
  const facts = element("p", plural(story.reports, "different article") + " across " + plural(story.pickups.length, "outlet") + " in "
    + plural(countries(story).length, "country", "countries") + ". Headline from " + heading.domain + ".", "muted");
  const actions = element("div", null, "actions");
  const copy = element("button", "Copy brief", "secondary-button");
  copy.type = "button";
  copy.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(brief(story)); copy.textContent = "Copied"; }
    catch { copy.textContent = "Copy blocked by browser"; }
    setTimeout(() => { copy.textContent = "Copy brief"; }, 1800);
  });
  actions.append(copy);
  clearTweets();
  const sources = element("div");
  for (const post of story.posts) {
    const row = element("div", null, "source");
    row.append(link(post.url, "@" + post.author), element("span", " " + plural(post.likes, "like") + (post.replies != null ? ", " + plural(post.replies, "comment") : "") + ", " + localDate(post.posted), "muted"),
      tweet(post), element("p", whole(post.excerpt), "excerpt"));
    sources.append(row);
  }
  if (story.postCount > story.posts.length) {
    sources.append(element("p", "Plus " + plural(story.postCount - story.posts.length, "other post") + " cited in this coverage.", "muted"));
  }
  const angles = element("ul", null, "angles");
  for (const angle of story.angles ?? []) {
    const item = element("li");
    item.append(link(angle.url, angle.title), element("span", " " + angle.domain + ", " + plural(angle.outlets, "outlet"), "muted"));
    angles.append(item);
  }
  detail.replaceChildren(element("h2", heading.title), facts, actions,
    ...(story.angles ? [element("h3", "Angles inside this story"), angles] : []),
    element("h3", story.posts.length > 1 ? "The posts behind it" : "The post behind it"), sources,
    element("h3", "When each country picked it up"), lanes(story),
    element("h3", "How each country headlined it"), framing(story));
  for (const node of detail.querySelectorAll("h2, dd a:first-child, .excerpt")) node.dir = "auto";
  detail.scrollTop = 0;
}

function select(story, button) {
  for (const other of document.querySelectorAll(".pick[aria-expanded=true]")) other.setAttribute("aria-expanded", "false");
  if (narrow.matches && chosen === story.id && !detail.hidden && button.parentElement.contains(detail)) {
    clearTweets();
    detail.hidden = true;
    chosen = "";
    return;
  }
  chosen = story.id;
  button.setAttribute("aria-expanded", "true");
  fillDetail(story);
  detail.hidden = false;
  if (narrow.matches) button.parentElement.append(detail);
  else document.querySelector(".desk").append(detail);
}

function row(story) {
  const item = element("li");
  const button = element("button", null, "pick");
  button.type = "button";
  button.dataset.id = story.id;
  button.setAttribute("aria-expanded", "false");
  const text = element("span");
  const names = countries(story).filter(code => code !== nation.value).map(market);
  const facts = [names.slice(0, 3).join(", ") + (names.length > 3 ? " +" + (names.length - 3) : "")];
  if (sort.value === "heat" && story.heat != null) facts.push(number.format(story.heat) + " comments per 100 likes");
  else if (story.replies != null) facts.push(plural(story.replies, "comment"));
  if (["likes", "fewest"].includes(sort.value)) facts.push(plural(story.likes, "like"));
  if (gained(story)) facts.push(gained(story) + " new in " + RECENT + "h");
  const name = element("strong", titleFor(story).title);
  name.dir = "auto";
  text.append(name, element("small", facts.filter(Boolean).join(" · ")));
  const count = element("b", number.format(story.reports));
  count.title = plural(story.reports, "article");
  button.append(count, text);
  button.addEventListener("click", () => select(story, button));
  item.append(button, areaTag(story.pickups));
  return item;
}

const pages = pager({
  container: $("stories"), control: $("story-more"), pageSize: 20, row,
  onChange(displayed, total) {
    status.textContent = total
      ? plural(total, "story", "stories") + (!age.dataset.picked || Number(age.value) >= 96 ? " from the last four days" : "") + (displayed < total ? ", showing " + number.format(displayed) : "") + ". The big number is how many articles we found."
      : (nothingOn() ? "Nothing is turned on. Pick at least one coverage area and country." : "No stories match. Try another view or clear the filters.");
  },
});

const orders = {
  countries: (a, b) => countries(b).length - countries(a).length || b.reports - a.reports,
  reports: (a, b) => b.reports - a.reports || countries(b).length - countries(a).length,
  moving: (a, b) => gained(b) - gained(a) || b.reports - a.reports,
  newest: (a, b) => newest(b) - newest(a),
  comments: (a, b) => (b.replies ?? -1) - (a.replies ?? -1),
  heat: (a, b) => (b.heat ?? -1) - (a.heat ?? -1) || (b.replies ?? -1) - (a.replies ?? -1),
  most: (a, b) => b.likes - a.likes,
  likes: (a, b) => a.likes - b.likes || b.reports - a.reports,
};

function passes(story) {
  const term = query.value.trim().toLowerCase();
  // The short default is for Top posts. Stories take longer to spread, so they start at four days.
  const hours = age.dataset.picked ? Number(age.value) : 96;
  // With one country picked, its own tabs decide what belongs. "Not found there" needs the others.
  const inPlace = nation.value ? story.pickups : story.pickups.filter(item => allows("countries", item.market));
  return inPlace.length > 0 && passesAreas(inPlace)
    && (hours >= 96 || newest(story) >= (live ? Date.now() / 1000 : feed.updatedAt) - hours * HOUR)
    && (!term || [...story.pickups.flatMap(item => [item.title, item.domain]), ...story.posts.flatMap(post => ["@" + post.author, post.excerpt])]
      .some(text => text.toLowerCase().includes(term)));
}

// Tabs for the chosen country, with counts under the current filters.
export function deskViews() {
  if (!feed) return [];
  const pool = feed.stories.filter(passes);
  return viewList().map(item => ({ ...item, count: pool.filter(item.test).length }));
}

export function hideDesk() {
  detail.hidden = true;
  chosen = "";
}

export function renderDesk(id) {
  const current = viewList().find(item => item.id === id);
  view = id;
  $("desk-note").textContent = current.note;
  hideDesk();
  document.querySelector(".desk").append(detail);
  pages.reset(feed.stories.filter(story => passes(story) && current.test(story)).sort(orders[({ articles: "reports", likes: "most", fewest: "likes" })[sort.value] ?? sort.value] ?? orders.reports));
  if (!narrow.matches) $("stories").querySelector(".pick")?.click();
}

export async function loadDesk() {
  live = true;
  try {
    feed = await data("spread.json");
    // A new collector needs a few crawls before it has enough stories to be useful.
    if (feed.version !== 2 || feed.stories.length < 30) throw new Error("Not enough live stories yet");
  } catch {
    live = false;
    const saved = await fetch("/press/archive.json");
    if (!saved.ok) throw new Error("No data");
    feed = await saved.json();
  }
  // Some sites leave HTML comments in their headlines.
  for (const story of feed.stories) {
    for (const item of [story, ...story.pickups]) item.title = item.title.replace(/<!--.*?-->/g, "").trim();
  }
  $("edition").textContent = live ? "Last collected " + ago(feed.updatedAt) + ", " + localDate(feed.updatedAt) + "."
    : "Live stories are still building up, so these tabs show a saved archive that ends " + localDate(feed.updatedAt) + ". Top posts is live.";
  return {
    live,
    postCount: live ? feed.stats.posts : 0,
    countries: Object.keys(feed.nations),
    beats: [...new Set(feed.stories.flatMap(story => story.pickups.map(areaOf)))],
  };
}

narrow.addEventListener("change", () => { if (feed && view && !$("desk-panel").hidden) renderDesk(view); });
