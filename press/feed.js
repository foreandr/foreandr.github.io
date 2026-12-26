const feedUrl = "https://raw.githubusercontent.com/foreandr/foreandr.github.io/press-data/feed.json";
const list = document.querySelector("#posts");
const status = document.querySelector("#feed-status");
const summary = document.querySelector("#feed-summary");
const filters = document.querySelector("#filters");
const query = document.querySelector("#query");
const beat = document.querySelector("#beat");
const number = new Intl.NumberFormat("en-CA");
const date = new Intl.DateTimeFormat("en-CA", { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" });
let posts = [];
let lastUpdate = 0;

function element(tag, content, className) {
  const node = document.createElement(tag);
  if (content) node.textContent = content;
  if (className) node.className = className;
  return node;
}

function link(url, label) {
  const address = new URL(url);
  if (address.protocol !== "https:") return element("span", label);
  const anchor = element("a", label);
  anchor.href = address.href;
  return anchor;
}

function postRow(post, rank) {
  const row = element("li", "", "post");
  const ordinal = element("span", number.format(rank), "rank");
  ordinal.setAttribute("aria-label", "Rank " + rank);
  const body = element("div");
  const head = element("div", "", "post-header");
  const posted = element("time", date.format(post.posted * 1000) + " UTC");
  posted.dateTime = new Date(post.posted * 1000).toISOString();
  head.append(link(post.url, "@" + post.author), element("span", number.format(post.likes) + " likes", "likes"), posted);
  const citations = element("ul", "", "citations");
  citations.setAttribute("aria-label", "Citing articles");
  for (const item of post.citations) {
    const source = element("li");
    source.append(link(item.url, item.title || item.domain), element("span", " · " + item.domain, "citation-domain"));
    citations.append(source);
  }
  body.append(head, element("p", post.excerpt, "excerpt"), citations);
  row.append(ordinal, body);
  return row;
}

function render() {
  const search = query.value.trim().toLowerCase();
  const visible = posts.flatMap((post, index) => {
    if (beat.value && !post.citations.some(item => item.beat === beat.value)) return [];
    const terms = [post.author, post.excerpt, ...post.citations.flatMap(item => [item.title, item.domain])];
    if (search && !terms.some(term => term.toLowerCase().includes(search))) return [];
    return [postRow(post, index + 1)];
  });
  list.replaceChildren(...visible);
  status.textContent = visible.length
    ? number.format(visible.length) + (visible.length === 1 ? " ranked post" : " ranked posts")
    : posts.length ? "No posts match these filters." : "No qualifying posts in the latest collection.";
}

async function refresh() {
  try {
    const response = await fetch(feedUrl, { cache: "no-cache" });
    if (!response.ok) throw new Error("Feed unavailable");
    const data = await response.json();
    if (!Array.isArray(data.posts) || !Number.isFinite(data.updatedAt)) throw new Error("Invalid feed");
    if (data.updatedAt <= lastUpdate) return;
    lastUpdate = data.updatedAt;
    posts = data.posts;
    const categories = [...new Set(posts.flatMap(post => post.citations.map(item => item.beat)))].sort();
    const selected = beat.value;
    beat.replaceChildren(new Option("All coverage areas", ""), ...categories.map(name => new Option(name, name)));
    if (categories.includes(selected)) beat.value = selected;
    filters.hidden = posts.length === 0;
    summary.textContent = "Collected " + date.format(data.updatedAt * 1000) + " UTC · "
      + number.format(data.sampledArticles) + " sampled articles · "
      + number.format(data.configuredSources) + " publisher sites in the rotation";
    summary.hidden = false;
    render();
  } catch {
    if (!lastUpdate) status.textContent = "The rankings are currently unavailable. This page will retry automatically.";
  }
}

query.addEventListener("input", render);
beat.addEventListener("change", render);
refresh();
setInterval(refresh, 60_000);
