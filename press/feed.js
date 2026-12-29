import { ago, articleDate, data, element, link, localDate, market, number, pager, time, whole } from "./ui.js?v=tags1";
import { clearTweets, tweet } from "./embeds.js?v=tags1";
import { deskViews, hideDesk, loadDesk, renderDesk } from "./desk.js?v=angles1";
import { bars, storageChart } from "/charts.js?v=1";
import { allows, areaTag, mainArea, nothingOn, onPick, passesAreas, pickCountry, setChoices } from "./picker.js?v=tags1";

const list = document.querySelector("#posts");
const status = document.querySelector("#feed-status");
const summary = document.querySelector("#feed-summary");
const filters = document.querySelector("#filters");
const query = document.querySelector("#query");
const country = document.querySelector("#country");
const sort = document.querySelector("#post-sort");
const age = document.querySelector("#age");
const updates = document.querySelector("#updates");
let latest;
let shown;
let totals;
let best = [];
let tab = "posts";
let sortPicked = false;
let desk = { countries: [], beats: [] };

const tabs = document.querySelector("#views");
const sorts = {
  likes: "Most likes", comments: "Most comments", articles: "Most articles", countries: "Most countries",
  newest: "Newest first", moving: "Most new articles", heat: "Most comments per like", fewest: "Fewest likes",
};
// The feed lists some of the articles and counts all of them. A country filter leaves only the listed ones.
const places = post => (post.whole && post.countries) || new Set(post.citations.map(item => item.market).filter(Boolean)).size;
const reports = post => (post.whole && post.articles) || post.citations.length;
const LISTED = 4;
const orders = {
  likes: (a, b) => b.likes - a.likes || b.posted - a.posted,
  newest: (a, b) => b.posted - a.posted || b.likes - a.likes,
  comments: (a, b) => (b.replies ?? -1) - (a.replies ?? -1) || b.likes - a.likes,
  articles: (a, b) => reports(b) - reports(a) || b.likes - a.likes,
  countries: (a, b) => places(b) - places(a) || reports(b) - reports(a) || b.likes - a.likes,
};

// Offer only the sorts the open tab can do. Keep the reader's choice when it still applies.
function fillSorts(preferred) {
  const counted = shown?.posts.some(post => post.replies != null);
  const names = Object.keys(sorts).filter(name => tab !== "posts" || (orders[name] && (name !== "comments" || counted)));
  const wanted = sortPicked && names.includes(sort.value) ? sort.value : preferred;
  sort.replaceChildren(...names.map(name => new Option(sorts[name], name)));
  sort.value = names.includes(wanted) ? wanted : names[0];
}

function defaultAge() {
  if (!age.dataset.picked) age.value = tab === "posts" ? "6" : "96";
}

function openTab(name, preferred) {
  tab = name;
  fillSorts(preferred);
  defaultAge();
  render();
}

function drawTabs(postCount) {
  const stories = deskViews().filter(item => item.count || item.id === tab);
  const items = [...stories.map(item => ({ ...item, unit: item.count === 1 ? " story" : " stories", sort: item.sort === "reports" ? "articles" : item.sort })),
    { id: "posts", name: "Top posts", sort: "likes", count: postCount, unit: postCount === 1 ? " post" : " posts" }];
  const refocus = tabs.contains(document.activeElement);
  tabs.replaceChildren(...items.map(item => {
    const button = element("button", item.name);
    button.type = "button";
    button.append(element("span", number.format(item.count) + item.unit));
    button.setAttribute("aria-pressed", String(item.id === tab));
    button.addEventListener("click", () => {
      openTab(item.id, item.sort);
    });
    return button;
  }));
  if (refocus) tabs.querySelector("[aria-pressed=true]")?.focus();
}

function postRow(post, index) {
  const row = element("li", null, "post");
  row.dataset.id = post.id;
  const ordinal = element("span", number.format(index + 1), "rank");
  ordinal.setAttribute("aria-label", "Rank " + (index + 1));
  const head = element("div", null, "post-header");
  head.append(
    ordinal,
    link(post.url, "@" + post.author),
    element("span", number.format(post.likes) + " likes", "likes"),
    ...(post.replies != null ? [element("span", number.format(post.replies) + " comments", "likes")] : []),
    ...(post.checkedAt ? [element("span", "counted " + ago(post.checkedAt), "post-counted")] : []),
    time(post.posted, "Posted "),
  );
  const reach = places(post);
  const total = reports(post);
  if (total > 1) head.append(element("span", number.format(total) + " articles" + (reach > 1 ? " in " + reach + " countries" : ""), "likes"));
  const excerpt = element("p", whole(post.excerpt), "excerpt");
  excerpt.dir = "auto";
  row.append(areaTag(post.citations, () => keepPlace(row, index)), head, tweet(post), excerpt);
  const citations = element("ul", null, "citations");
  citations.setAttribute("aria-label", "Citing articles");
  for (const [place, item] of post.citations.entries()) {
    const source = element("li");
    source.hidden = place >= LISTED;
    const publisher = item.domain + (item.market ? " · " + market(item.market) : "");
    source.append(link(item.url, item.title.replace(/<!--.*?-->/g, "").trim() || item.domain), element("span", " · " + publisher, "citation-domain"));
    const published = articleDate(item.published ?? "");
    const dates = element("span", null, "citation-dates");
    if (published) dates.append(published);
    if (item.seenAt) dates.append(time(item.seenAt, "Found "));
    if (dates.childElementCount) source.append(dates);
    citations.append(source);
  }
  row.append(citations);
  if (total > LISTED) {
    const unlisted = total - post.citations.length;
    const all = element("button", "Show " + number.format(post.citations.length - LISTED) + " more articles", "text-button");
    all.type = "button";
    all.addEventListener("click", () => {
      for (const source of citations.children) source.hidden = false;
      if (unlisted > 0) all.replaceWith(element("span", "Plus " + number.format(unlisted) + " more not listed here.", "post-note"));
      else all.remove();
    });
    if (post.citations.length > LISTED) row.append(all);
  }
  return row;
}

// After hiding an area, put the next surviving post where the hidden one was.
let keepOpen = 0;
function keepPlace(row, index) {
  const top = row.getBoundingClientRect().top;
  const rows = [...list.children];
  const after = rows.slice(index + 1).map(item => item.dataset.id);
  keepOpen = rows.length;
  return () => {
    keepOpen = 0;
    const next = after.map(id => list.querySelector('[data-id="' + id + '"]')).find(Boolean);
    if (next) scrollBy(0, next.getBoundingClientRect().top - top);
  };
}

// Windows count back from now. If nobody has chosen one and it is nearly empty, open the next one up.
const cutoff = hours => Date.now() / 1000 - hours * 3600;
function postHours(posts) {
  if (age.dataset.picked) return Number(age.value);
  const steps = [6, 8, 16, 24, 48, 96];
  return steps.find(hours => posts.filter(post => post.posted >= cutoff(hours)).length >= 10) ?? 96;
}

const pages = pager({
  container: list, control: document.querySelector("#post-more"), pageSize: 10, row: postRow,
  onChange(displayed, total) {
    status.textContent = total
      ? number.format(total) + (total === 1 ? " ranked post" : " ranked posts")
        + (displayed < total ? " · showing " + number.format(displayed) : "") + ". Counts were right when we checked, so X may show more."
      : shown.posts.length ? (nothingOn() ? "Nothing is turned on. Pick at least one coverage area and country." : "No posts match these filters. The last collection was " + ago(shown.updatedAt) + ", so try a longer time window.") : "No qualifying posts in this collection.";
  },
});

function render() {
  if (!shown) return;
  if (tab !== "posts" && !deskViews().some(item => item.id === tab)) {
    tab = "posts";
    fillSorts("likes");
    defaultAge();
  }
  const search = query.value.trim().toLowerCase();
  const selectedCountry = country.value;
  const recent = new Set(shown.posts.map(post => post.id));
  const pool = Number(age.value) > 96 ? [...shown.posts, ...best.filter(post => !recent.has(post.id))] : shown.posts;
  const found = pool.flatMap(post => {
    const citations = post.citations.filter(item => allows("countries", item.market));
    if (!citations.length || !passesAreas(citations)) return [];
    const terms = [post.author, "@" + post.author, post.excerpt, ...citations.flatMap(item => [item.title, item.domain])];
    if (search && !terms.some(term => term.toLowerCase().includes(search))) return [];
    return [{ ...post, citations, whole: citations.length === post.citations.length }];
  });
  const hours = postHours(found);
  if (tab === "posts") age.value = String(hours);
  const matching = found.filter(post => post.posted >= cutoff(hours));
  drawCharts(age.dataset.picked ? matching : found.filter(post => post.posted >= cutoff(96)));
  clearTweets();
  drawTabs(matching.length);
  const onPosts = tab === "posts";
  document.querySelector("#post-panel").hidden = !onPosts;
  document.querySelector("#desk-panel").hidden = onPosts;
  try {
    history.replaceState(null, "", location.pathname + location.search
      + "#" + new URLSearchParams({ country: selectedCountry || "all", view: tab }));
  } catch { /* some previews block this */ }
  if (!onPosts) {
    updates.hidden = true;
    list.replaceChildren();
    renderDesk(tab);
    return;
  }
  hideDesk();
  matching.sort(orders[sort.value] ?? orders.likes);
  pages.reset(matching, keepOpen);
}

// Everything ever kept, or what the collector holds now if the archive is unavailable.
// These follow the filters. Without a chosen window they cover the last four days.
function drawCharts(posts) {
  const window = age.dataset.picked ? age.selectedOptions[0].text : "4 days";
  const span = window === "All time" ? "all time" : "the last " + window;
  const add = (map, key, amount) => map.set(key, (map.get(key) ?? 0) + amount);
  const [accounts, areas, countries] = [new Map(), new Map(), new Map()];
  for (const post of posts) {
    add(accounts, post.author, reports(post));
    add(areas, mainArea(post.citations), 1);
    for (const code of new Set(post.citations.map(item => item.market).filter(Boolean))) add(countries, code, 1);
  }
  const top = (map, limit) => [...map].sort((a, b) => b[1] - a[1]).slice(0, limit);
  const draw = (id, title, note, rows, pick) => document.querySelector(id).replaceChildren(...(rows.length ? [bars(title, note, rows, pick)] : []));
  draw("#chart-accounts", "Most cited accounts", "Articles linking their X posts, " + span + ". Click one to see the posts.",
    top(accounts, 10).map(([name, value]) => ({ label: "@" + name, name, value })), row => { query.value = row.name; openTab("posts", "articles"); });
  draw("#chart-areas", "Where the posts get covered", "Posts by main coverage area, " + span + ".", top(areas, 10).map(([label, value]) => ({ label, value })));
  draw("#chart-countries", "Countries citing the most posts", "Posts cited by at least one outlet there, " + span + ". Click one to filter.",
    top(countries, 10).map(([code, value]) => ({ label: market(code), code, value })), row => pickCountry(row.code));
  document.querySelector("#charts").hidden = false;
}
if (matchMedia("(max-width: 700px)").matches) document.querySelector("#charts").open = false;
storageChart("press").then(chart => document.querySelector("#chart-storage").replaceChildren(chart))
  .catch(() => { document.querySelector("#chart-storage").textContent = "Storage size is unavailable right now."; });

function drawSize() {
  if (!latest) return;
  const articles = totals?.articles ?? latest.sampledArticles;
  const posts = totals?.posts ?? desk.postCount;
  const parts = [number.format(articles) + " articles"];
  if (posts) parts.push(number.format(posts) + " X posts");
  parts.push(number.format(latest.configuredSources) + " news sites" + (latest.readableSources ? " (" + number.format(latest.readableSources) + " readable now)" : ""));
  const box = document.querySelector("#db-size");
  box.textContent = "In the database: " + parts.join(", ") + ".";
  box.hidden = false;
}

function setRanking(result) {
  shown = result;
  const areas = [...new Set([...desk.beats, ...result.posts.flatMap(post => post.citations.map(item => item.beat))])].sort();
  setChoices("areas", areas);
  const markets = result.posts.flatMap(post => post.citations.map(item => item.market).filter(Boolean));
  setChoices("countries", [...desk.countries, ...markets]);
  fillSorts(sort.value || "likes");
  filters.hidden = false;
  drawAge();
  summary.hidden = false;
  updates.hidden = true;
  render();
}

function drawAge() {
  if (shown) summary.textContent = "Last collected " + ago(shown.updatedAt) + ", " + localDate(shown.updatedAt) + ".";
}

async function refresh() {
  const [fresh, kept] = await Promise.allSettled([data("feed.json"), data("archive/index.json")]);
  if (kept.status === "fulfilled") totals = kept.value;
  if (fresh.status === "fulfilled" && (!latest || fresh.value.updatedAt > latest.updatedAt)) {
    latest = fresh.value;
    if (!shown) {
      await deskReady; // so the page opens on the right tab instead of jumping to it
      setRanking(latest);
    } else updates.hidden = false;
  } else if (!shown) {
    status.textContent = "The rankings are currently unavailable. This page will retry automatically.";
  }
  drawSize();
  drawAge();
}

// Anything longer than four days comes from the permanent archive, loaded when first needed.
async function loadBest() {
  if (best.length || Number(age.value) <= 96) return;
  try {
    best = (await data("archive/top.json")).posts;
    render();
  } catch { /* the last four days still show */ }
}

query.value = (new URLSearchParams(location.search).get("q") ?? "").slice(0, 160);
let typing;
query.addEventListener("input", () => {
  clearTimeout(typing);
  typing = setTimeout(render, 180);
});
sort.addEventListener("change", () => { sortPicked = true; });
age.addEventListener("change", () => {
  age.dataset.picked = "yes";
  loadBest();
});
for (const control of [age, sort]) control.addEventListener("change", render);
onPick(kind => {
  // One country on its own has its own story tabs, so open the first one that has something in it.
  if (kind !== "countries" || tab === "posts" || deskViews().some(item => item.id === tab)) return render();
  const next = deskViews().find(item => item.count);
  openTab(next?.id ?? "posts", next ? (next.sort === "reports" ? "articles" : next.sort) : "likes");
});
updates.addEventListener("click", async () => {
  updates.disabled = true;
  try { desk = await loadDesk(); } catch { /* keep the stories already open */ }
  updates.disabled = false;
  setRanking(latest);
});

const start = new URLSearchParams(location.hash.slice(1));
const deskReady = loadDesk().then(found => {
  desk = found;
  const code = start.get("country");
  if (found.countries.includes(code)) pickCountry(code);
  // Links from the directory search posts. Everyone else starts with the widest stories.
  if (start.get("view") === "posts" || query.value) return;
  const wanted = deskViews().find(item => item.id === start.get("view")) ?? deskViews().find(item => item.count);
  if (!wanted) return;
  tab = wanted.id;
  fillSorts(wanted.sort === "reports" ? "articles" : wanted.sort);
  defaultAge();
}).catch(() => { /* Top posts still works without the story tabs */ });
refresh();
setInterval(refresh, 60_000);
