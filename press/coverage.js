import { data, element, link, market, number, pager } from "./ui.js?v=press-directory";

const dialog = document.querySelector("#coverage-modal");
const coverage = document.querySelector(".coverage-list");
const heading = document.querySelector("#modal-title");
const status = document.querySelector("#modal-status");
const search = document.querySelector("#modal-search");
const directory = document.querySelector("#modal-directory");
const list = document.querySelector("#modal-publishers");
const more = document.querySelector("#modal-more");
let sources;
let loadPromise;
let beat = "";
let opener;

const pages = pager({
  container: list, control: more, pageSize: 30,
  row(source) {
    const item = element("li");
    item.append(link(source.url, source.domain), element("span", market(source.market)));
    return item;
  },
  onChange(shown, total) {
    if (!total) status.textContent = "No publishers match this search.";
    else status.textContent = number.format(total) + (total === 1 ? " publisher" : " publishers")
      + (shown < total ? " · showing " + number.format(shown) : "");
  },
});

function render() {
  if (!sources || !dialog.open) return;
  const term = search.value.trim().toLowerCase();
  pages.reset(sources.filter(source => source.beat === beat &&
    (!term || source.domain.toLowerCase().includes(term) || market(source.market).toLowerCase().includes(term))));
}

async function openCoverage(trigger) {
  opener = trigger;
  beat = new URL(trigger.href).searchParams.get("beat");
  heading.textContent = beat;
  directory.href = trigger.href;
  search.value = "";
  pages.reset([]);
  status.textContent = "Loading publishers…";
  dialog.showModal();
  try {
    loadPromise ??= data("publishers.json");
    sources ??= (await loadPromise).publishers;
    render();
  } catch {
    loadPromise = null;
    if (dialog.open) status.textContent = "The publisher list is currently unavailable.";
  }
}

if (typeof dialog.showModal === "function") {
  for (const anchor of coverage.querySelectorAll("a")) anchor.setAttribute("aria-haspopup", "dialog");
  coverage.addEventListener("click", event => {
    const trigger = event.target.closest("a");
    if (!trigger || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey ||
        event.shiftKey || event.altKey) return;
    event.preventDefault();
    openCoverage(trigger);
  });
  search.addEventListener("input", render);
  dialog.addEventListener("click", event => {
    if (event.target === dialog) dialog.close();
  });
  dialog.addEventListener("close", () => {
    pages.reset([]);
    opener?.focus();
  });
}
