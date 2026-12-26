import { data, element, link, localDate, market, number, pager, setOptions, time } from "../ui.js?v=press-directory";

const filters = document.querySelector("#directory-filters");
const search = document.querySelector("#publisher-query");
const beat = document.querySelector("#publisher-beat");
const region = document.querySelector("#publisher-market");
const sort = document.querySelector("#publisher-sort");
const status = document.querySelector("#publisher-status");
const table = document.querySelector("#publisher-table");
const rows = document.querySelector("#publisher-rows");
const params = new URLSearchParams(location.search);
const alphabet = new Intl.Collator("en", { numeric: true });
let publishers = [];
let updatedAt = 0;

function byDomain(first, second) {
  return alphabet.compare(first.domain, second.domain);
}

const sorts = {
  az: byDomain,
  za: (a, b) => byDomain(b, a),
  beat: (a, b) => alphabet.compare(a.beat, b.beat) || byDomain(a, b),
  market: (a, b) => alphabet.compare(a.marketName, b.marketName) || byDomain(a, b),
  checked: (a, b) => b.checkedAt - a.checkedAt || byDomain(a, b),
  articles: (a, b) => b.sampledArticles - a.sampledArticles || byDomain(a, b),
  citations: (a, b) => b.citingArticles - a.citingArticles || byDomain(a, b),
};

function row(publisher) {
  const tr = element("tr");
  const domain = element("th");
  domain.scope = "row";
  domain.append(link(publisher.url, publisher.domain));
  const citations = element("td");
  const count = number.format(publisher.citingArticles);
  if (publisher.citingArticles) {
    citations.append(link("/press/?q=" + encodeURIComponent(publisher.domain), count));
    citations.firstChild.setAttribute("aria-label", "Search ranked posts from " + publisher.domain);
  } else {
    citations.textContent = count;
  }
  const checked = element("td");
  if (publisher.checkedAt) {
    checked.append(time(publisher.checkedAt));
    if (!publisher.reachable) checked.append(element("span", "Unavailable on last check", "source-state"));
  } else {
    checked.textContent = "Awaiting first check";
  }
  tr.append(
    domain,
    element("td", publisher.beat),
    element("td", publisher.marketName),
    element("td", number.format(publisher.sampledArticles)),
    citations,
    checked,
  );
  return tr;
}

const pages = pager({
  container: rows, control: document.querySelector("#publisher-more"), pageSize: 45, row,
  onChange(shown, total) {
    table.hidden = total === 0;
    const updated = " Directory updated " + localDate(updatedAt) + ".";
    status.textContent = total
      ? "Showing " + number.format(shown) + " of " + number.format(total) + " matching publishers." + updated
      : "No publishers match these filters.";
  },
});

function render() {
  const term = search.value.trim().toLowerCase();
  const matching = publishers.filter(publisher => {
    return (!beat.value || publisher.beat === beat.value)
      && (!region.value || publisher.market === region.value)
      && (!term || publisher.searchText.includes(term));
  });
  pages.reset(matching.sort(sorts[sort.value] ?? byDomain));
}

async function initialize() {
  try {
    const snapshot = await data("publishers.json");
    updatedAt = snapshot.updatedAt;
    publishers = snapshot.publishers.map(publisher => {
      const marketName = market(publisher.market);
      return { ...publisher, marketName, searchText: [publisher.domain, publisher.beat, publisher.market, marketName].join(" ").toLowerCase() };
    });
    const areas = [...new Set(publishers.map(publisher => publisher.beat))].sort(alphabet.compare);
    const markets = Array.from(new Map(publishers.map(publisher => [publisher.market, publisher.marketName])));
    markets.sort((a, b) => alphabet.compare(a[1], b[1]));
    setOptions(beat, "All coverage areas", areas.map(area => [area, area]));
    setOptions(region, "All markets", markets);
    if (areas.includes(params.get("beat"))) beat.value = params.get("beat");
    if (markets.some(([code]) => code === params.get("market"))) region.value = params.get("market");
    search.value = (params.get("q") ?? "").slice(0, 160);
    filters.hidden = false;
    render();
  } catch {
    status.textContent = "The publisher directory is currently unavailable. Retrying shortly.";
    setTimeout(initialize, 30_000);
  }
}

search.addEventListener("input", render);
for (const control of [beat, region, sort]) control.addEventListener("change", render);
initialize();
