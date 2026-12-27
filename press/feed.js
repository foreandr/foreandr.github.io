import { articleDate, data, element, link, localDate, market, number, pager, setOptions, time } from "./ui.js?v=press-directory";
import { clearTweets, tweet } from "./embeds.js?v=app-grid";
import { deskViews, hideDesk, loadDesk, renderDesk } from "./desk.js?v=5";
import { allows, nothingOn, onPick, passesAreas, pickCountry, setChoices } from "./picker.js?v=2";

const list = document.querySelector("#posts");
const status = document.querySelector("#feed-status");
const summary = document.querySelector("#feed-summary");
const filters = document.querySelector("#filters");
const query = document.querySelector("#query");
const country = document.querySelector("#country");
const sort = document.querySelector("#post-sort");
const age = document.querySelector("#age");
const archiveControls = document.querySelector("#archive-controls");
const snapshot = document.querySelector("#snapshot");
const asOf = document.querySelector("#as-of");
const dateButton = document.querySelector("#apply-date");
const updates = document.querySelector("#updates");
const report = new Map();
let latest;
let shown;
let activeTimestamp = "";
let available = [];
let selectionVersion = 0;
let tab = "posts";
let sortPicked = false;
let desk = { countries: [], beats: [] };

const tabs = document.querySelector("#views");
const sorts = {
  likes: "Most likes", comments: "Most comments", articles: "Most articles", countries: "Most countries",
  newest: "Newest first", moving: "Most new articles", heat: "Most comments per like", fewest: "Fewest likes",
};
const places = post => new Set(post.citations.map(item => item.market).filter(Boolean)).size;
const orders = {
  likes: (a, b) => b.likes - a.likes || b.posted - a.posted,
  newest: (a, b) => b.posted - a.posted || b.likes - a.likes,
  comments: (a, b) => (b.replies ?? -1) - (a.replies ?? -1) || b.likes - a.likes,
  articles: (a, b) => b.citations.length - a.citations.length || b.likes - a.likes,
  countries: (a, b) => places(b) - places(a) || b.citations.length - a.citations.length || b.likes - a.likes,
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
  const items = [{ id: "posts", name: "Top posts", sort: "likes", count: postCount },
    ...stories.map(item => ({ ...item, sort: item.sort === "reports" ? "articles" : item.sort }))];
  const refocus = tabs.contains(document.activeElement);
  tabs.replaceChildren(...items.map(item => {
    const button = element("button", item.name);
    button.type = "button";
    button.append(element("span", number.format(item.count)));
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
  const ordinal = element("span", number.format(index + 1), "rank");
  ordinal.setAttribute("aria-label", "Rank " + (index + 1));
  const head = element("div", null, "post-header");
  head.append(
    ordinal,
    link(post.url, "@" + post.author),
    element("span", number.format(post.likes) + " likes", "likes"),
    ...(post.replies != null ? [element("span", number.format(post.replies) + " comments", "likes")] : []),
    time(post.posted, "Posted "),
  );
  const reach = places(post);
  if (post.citations.length > 1) head.append(element("span", post.citations.length + " articles" + (reach > 1 ? " in " + reach + " countries" : ""), "likes"));
  row.append(head, tweet(post), element("p", post.excerpt, "excerpt"));
  if (post.checkedAt) row.append(element("span", "Likes checked " + localDate(post.checkedAt), "post-note"));
  const citations = element("ul", null, "citations");
  citations.setAttribute("aria-label", "Citing articles");
  for (const item of post.citations) {
    const source = element("li");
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
  return row;
}

const pages = pager({
  container: list, control: document.querySelector("#post-more"), pageSize: 10, row: postRow,
  onChange(displayed, total) {
    status.textContent = total
      ? number.format(total) + (total === 1 ? " ranked post" : " ranked posts")
        + (displayed < total ? " · showing " + number.format(displayed) : "")
      : shown.posts.length ? (nothingOn() ? "Nothing is turned on. Pick at least one coverage area and country." : "No posts match these filters. Try a longer time window.") : "No qualifying posts in this collection.";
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
  const earliest = shown.updatedAt - Number(age.value) * 3600;
  const selectedCountry = country.value;
  const matching = shown.posts.flatMap(post => {
    if (post.posted < earliest) return [];
    const citations = post.citations.filter(item => allows("countries", item.market));
    if (!citations.length || !passesAreas(citations)) return [];
    const terms = [post.author, "@" + post.author, post.excerpt, ...citations.flatMap(item => [item.title, item.domain])];
    if (search && !terms.some(term => term.toLowerCase().includes(search))) return [];
    return [{ ...post, citations }];
  });
  clearTweets();
  drawTabs(matching.length);
  const onPosts = tab === "posts";
  document.querySelector("#post-panel").hidden = !onPosts;
  document.querySelector("#desk-panel").hidden = onPosts;
  try {
    history.replaceState(null, "", location.pathname + location.search
      + (onPosts && !selectedCountry ? "" : "#" + new URLSearchParams({ country: selectedCountry || "all", view: tab })));
  } catch { /* some previews block this */ }
  if (!onPosts) {
    updates.hidden = true;
    list.replaceChildren();
    renderDesk(tab);
    return;
  }
  hideDesk();
  matching.sort(orders[sort.value] ?? orders.likes);
  pages.reset(matching);
}

// What the collector holds right now. It keeps the last four days.
function drawSize() {
  if (!latest) return;
  const parts = [number.format(latest.sampledArticles) + " articles"];
  if (desk.postCount) parts.push(number.format(desk.postCount) + " X posts");
  parts.push(number.format(latest.configuredSources) + " news sites");
  const box = document.querySelector("#db-size");
  box.textContent = "In the database: " + parts.join(", ") + ". Covers the last 4 days.";
  box.hidden = false;
}

function setRanking(result, timestamp = "") {
  shown = result;
  activeTimestamp = timestamp;
  snapshot.value = timestamp;
  const areas = [...new Set([...desk.beats, ...result.posts.flatMap(post => post.citations.map(item => item.beat))])].sort();
  setChoices("areas", areas);
  const markets = result.posts.flatMap(post => post.citations.map(item => item.market).filter(Boolean));
  setChoices("countries", [...desk.countries, ...markets]);
  fillSorts(sort.value || "likes");
  filters.hidden = false;
  summary.textContent = (timestamp ? "Snapshot " : "Collected ") + localDate(result.updatedAt)
    + " · " + number.format(result.sampledArticles) + " sampled articles";
  summary.hidden = false;
  updates.hidden = Boolean(timestamp) || latest.updatedAt <= result.updatedAt;
  render();
}

async function selectRanking(timestamp) {
  const request = ++selectionVersion;
  if (!timestamp) {
    if (latest) setRanking(latest);
    return;
  }
  status.textContent = "Loading the saved ranking…";
  try {
    if (!report.has(timestamp)) report.set(timestamp, await data("history/" + timestamp + ".json"));
    if (request === selectionVersion) setRanking(report.get(timestamp), timestamp);
  } catch {
    if (request !== selectionVersion) return;
    snapshot.value = activeTimestamp;
    status.textContent = "That saved ranking is unavailable.";
  }
}

async function refresh() {
  const [fresh, saved] = await Promise.allSettled([data("feed.json"), data("history/index.json")]);
  if (fresh.status === "fulfilled" && (!latest || fresh.value.updatedAt > latest.updatedAt)) {
    latest = fresh.value;
    drawSize();
    if (!shown) setRanking(latest);
    else if (!activeTimestamp) updates.hidden = false;
  } else if (!shown) {
    status.textContent = "The rankings are currently unavailable. This page will retry automatically.";
  }
  if (saved.status === "fulfilled" && latest) {
    available = saved.value.timestamps.filter(Number.isSafeInteger).sort((a, b) => b - a);
    const dates = available.filter(timestamp => timestamp < latest.updatedAt || String(timestamp) === activeTimestamp);
    setOptions(snapshot, "Live ranking", dates.map(timestamp => [String(timestamp), localDate(timestamp)]));
    archiveControls.hidden = dates.length === 0;
  }
}

function findSnapshot() {
  const target = new Date(asOf.value).getTime() / 1000;
  if (!Number.isFinite(target) || target > Date.now() / 1000) {
    status.textContent = "Choose a date and time in the past.";
    return;
  }
  if (latest && target >= latest.updatedAt) {
    selectRanking("");
    return;
  }
  const match = available.find(timestamp => timestamp <= target);
  if (match) {
    selectRanking(String(match));
  } else if (available.length) {
    status.textContent = "The first saved ranking is from " + localDate(available.at(-1)) + ".";
  }
}

query.value = (new URLSearchParams(location.search).get("q") ?? "").slice(0, 160);
query.addEventListener("input", render);
sort.addEventListener("change", () => { sortPicked = true; });
age.addEventListener("change", () => { age.dataset.picked = "yes"; });
for (const control of [age, sort]) control.addEventListener("change", render);
onPick(kind => {
  // One country on its own has its own story tabs, so open the first one that has something in it.
  if (kind !== "countries" || tab === "posts" || deskViews().some(item => item.id === tab)) return render();
  const next = deskViews().find(item => item.count);
  openTab(next?.id ?? "posts", next ? (next.sort === "reports" ? "articles" : next.sort) : "likes");
});
snapshot.addEventListener("change", () => {
  asOf.value = "";
  selectRanking(snapshot.value);
});
dateButton.addEventListener("click", findSnapshot);
asOf.addEventListener("keydown", event => {
  if (event.key === "Enter") findSnapshot();
});
updates.addEventListener("click", () => selectRanking(""));

const start = new URLSearchParams(location.hash.slice(1));
refresh();
loadDesk().then(found => {
  desk = found;
  drawSize();
  if (shown) setRanking(shown, activeTimestamp);
  const code = start.get("country");
  if (found.countries.includes(code)) pickCountry(code);
  const wanted = deskViews().find(item => item.id === start.get("view"));
  if (wanted) openTab(wanted.id, wanted.sort === "reports" ? "articles" : wanted.sort);
  else render();
}).catch(() => { /* Top posts still works without the story tabs */ });
setInterval(refresh, 60_000);
