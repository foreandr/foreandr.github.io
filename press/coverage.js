import { data, element, link, market, number, pager } from "./ui.js?v=press-directory";

const dialog = document.querySelector("#coverage-modal");
const trigger = document.querySelector("#coverage-trigger");
const choices = document.querySelector("#coverage-choices");
const publishers = document.querySelector("#coverage-publishers");
const back = document.querySelector("#coverage-back");
const heading = document.querySelector("#modal-title");
const status = document.querySelector("#modal-status");
const search = document.querySelector("#modal-search");
const directory = document.querySelector("#modal-directory");
const list = document.querySelector("#modal-publishers");
const more = document.querySelector("#modal-more");
let sources;
let loadPromise;
let beat = "";
let selectedArea;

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
  if (!sources || !dialog.open || !beat) return;
  const term = search.value.trim().toLowerCase();
  pages.reset(sources.filter(source => source.beat === beat &&
    (!term || source.domain.toLowerCase().includes(term) || market(source.market).toLowerCase().includes(term))));
}

function chooseCoverage() {
  beat = "";
  heading.textContent = "Coverage areas";
  publishers.hidden = true;
  choices.hidden = false;
  pages.reset([]);
}

async function openPublishers(anchor) {
  selectedArea = anchor;
  const area = new URL(anchor.href).searchParams.get("beat");
  beat = area;
  heading.textContent = area;
  directory.href = anchor.href;
  search.value = "";
  choices.hidden = true;
  publishers.hidden = false;
  publishers.scrollTop = 0;
  back.focus();
  pages.reset([]);
  status.textContent = "Loading publishers…";
  try {
    loadPromise ??= data("publishers.json");
    sources ??= (await loadPromise).publishers;
    render();
  } catch {
    loadPromise = null;
    if (dialog.open && beat === area) status.textContent = "The publisher list is currently unavailable.";
  }
}

function primaryClick(event) {
  return !event.defaultPrevented && event.button === 0 && !event.metaKey && !event.ctrlKey &&
    !event.shiftKey && !event.altKey;
}

if (typeof dialog.showModal === "function") {
  trigger.setAttribute("aria-haspopup", "dialog");
  trigger.setAttribute("aria-controls", "coverage-modal");
  trigger.addEventListener("click", event => {
    if (!primaryClick(event)) return;
    event.preventDefault();
    chooseCoverage();
    dialog.showModal();
    choices.scrollTop = 0;
  });
  choices.addEventListener("click", event => {
    const anchor = event.target.closest("a");
    if (!anchor || !primaryClick(event)) return;
    event.preventDefault();
    openPublishers(anchor);
  });
  back.addEventListener("click", () => {
    chooseCoverage();
    selectedArea?.focus();
  });
  search.addEventListener("input", render);
  dialog.addEventListener("click", event => {
    if (event.target === dialog) dialog.close();
  });
  dialog.addEventListener("close", () => {
    chooseCoverage();
    trigger.focus();
  });
}
