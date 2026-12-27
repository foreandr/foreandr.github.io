import { articleDate, data, element, link, localDate, market, number, pager, setOptions, time } from "./ui.js?v=press-directory";
import { clearTweets, tweet } from "./embeds.js?v=app-grid";

const list = document.querySelector("#posts");
const status = document.querySelector("#feed-status");
const summary = document.querySelector("#feed-summary");
const filters = document.querySelector("#filters");
const query = document.querySelector("#query");
const beat = document.querySelector("#beat");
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

function postRow(post, index) {
  const row = element("li", null, "post");
  const ordinal = element("span", number.format(index + 1), "rank");
  ordinal.setAttribute("aria-label", "Rank " + (index + 1));
  const head = element("div", null, "post-header");
  head.append(
    ordinal,
    link(post.url, "@" + post.author),
    element("span", number.format(post.likes) + " likes", "likes"),
    time(post.posted, "Posted "),
  );
  row.append(head, tweet(post), element("p", post.excerpt, "excerpt"));
  if (post.checkedAt) row.append(element("span", "Likes checked " + localDate(post.checkedAt), "post-note"));
  const citations = element("ul", null, "citations");
  citations.setAttribute("aria-label", "Citing articles");
  for (const item of post.citations) {
    const source = element("li");
    const publisher = item.domain + (item.market ? " · " + market(item.market) : "");
    source.append(link(item.url, item.title || item.domain), element("span", " · " + publisher, "citation-domain"));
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
      : shown.posts.length ? "No posts match these filters." : "No qualifying posts in this collection.";
  },
});

function render() {
  if (!shown) return;
  const search = query.value.trim().toLowerCase();
  const earliest = shown.updatedAt - Number(age.value) * 3600;
  const selectedCountry = country.value;
  const selectedArea = beat.value;
  const matching = shown.posts.flatMap(post => {
    if (post.posted < earliest) return [];
    const scopedCitations = post.citations.filter(item =>
      (!selectedCountry || item.market === selectedCountry) && (!selectedArea || item.beat === selectedArea));
    if (!scopedCitations.length) return [];
    const citations = selectedCountry ? scopedCitations : post.citations;
    const terms = [post.author, "@" + post.author, post.excerpt, ...citations.flatMap(item => [item.title, item.domain])];
    if (search && !terms.some(term => term.toLowerCase().includes(search))) return [];
    return [selectedCountry ? { ...post, citations } : post];
  });
  matching.sort(sort.value === "newest"
    ? (a, b) => b.posted - a.posted || b.likes - a.likes
    : (a, b) => b.likes - a.likes || b.posted - a.posted);
  clearTweets();
  pages.reset(matching);
}

function setRanking(result, timestamp = "") {
  shown = result;
  activeTimestamp = timestamp;
  snapshot.value = timestamp;
  const areas = [...new Set(result.posts.flatMap(post => post.citations.map(item => item.beat)))].sort();
  setOptions(beat, "All coverage areas", areas.map(area => [area, area]));
  const countries = new Set(result.posts.flatMap(post => post.citations.map(item => item.market).filter(Boolean)));
  if (country.value) countries.add(country.value);
  const countryOptions = [...countries].map(code => [code, market(code)]);
  countryOptions.sort((a, b) => a[1].localeCompare(b[1]));
  setOptions(country, "Worldwide", countryOptions);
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
for (const control of [beat, country, age, sort]) control.addEventListener("change", render);
snapshot.addEventListener("change", () => {
  asOf.value = "";
  selectRanking(snapshot.value);
});
dateButton.addEventListener("click", findSnapshot);
asOf.addEventListener("keydown", event => {
  if (event.key === "Enter") findSnapshot();
});
updates.addEventListener("click", () => selectRanking(""));
refresh();
setInterval(refresh, 60_000);
