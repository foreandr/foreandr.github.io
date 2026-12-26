const base = "https://raw.githubusercontent.com/foreandr/foreandr.github.io/refs/heads/press-data/";
export const number = new Intl.NumberFormat("en-CA");
const instant = new Intl.DateTimeFormat(undefined, {
  year: "numeric", month: "short", day: "numeric",
  hour: "numeric", minute: "2-digit", timeZoneName: "short",
});
const calendar = new Intl.DateTimeFormat(undefined, {
  year: "numeric", month: "short", day: "numeric", timeZone: "UTC",
});
const regions = new Intl.DisplayNames(["en"], { type: "region" });

export async function data(path) {
  const response = await fetch(base + path, { cache: "no-cache", signal: AbortSignal.timeout(12000) });
  if (!response.ok) throw new Error("Data unavailable");
  return response.json();
}

export function element(tag, content, className) {
  const node = document.createElement(tag);
  if (content != null) node.textContent = content;
  if (className) node.className = className;
  return node;
}

export function link(url, label) {
  if (!url.startsWith("https://") && !url.startsWith("/press/")) return element("span", label);
  const anchor = element("a", label);
  anchor.href = url;
  return anchor;
}

export function localDate(timestamp) {
  return instant.format(timestamp * 1000);
}

export function time(timestamp, prefix = "") {
  const node = element("time", prefix + localDate(timestamp));
  node.dateTime = new Date(timestamp * 1000).toISOString();
  return node;
}

export function articleDate(raw) {
  const value = raw.trim();
  const timestamp = Date.parse(value);
  if (!Number.isFinite(timestamp)) return null;
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    const node = element("time", "Published " + calendar.format(timestamp));
    node.dateTime = value;
    return node;
  }
  return time(timestamp / 1000, "Published ");
}

export function market(code) {
  return /^[A-Z]{2}$/.test(code) ? regions.of(code) : code;
}

export function setOptions(select, first, pairs) {
  const selected = select.value;
  select.replaceChildren(new Option(first, ""), ...pairs.map(([value, name]) => new Option(name, value)));
  if (pairs.some(([value]) => value === selected)) select.value = selected;
}

export function pager({ container, control, pageSize, row, onChange }) {
  let matches = [];
  let shown = 0;
  const observer = "IntersectionObserver" in window
    ? new IntersectionObserver(entries => {
        if (entries.some(entry => entry.isIntersecting)) append();
      }, { rootMargin: "220px" })
    : null;

  function append() {
    observer?.unobserve(control);
    const end = Math.min(shown + pageSize, matches.length);
    const fragment = document.createDocumentFragment();
    for (; shown < end; shown++) fragment.append(row(matches[shown], shown));
    container.append(fragment);
    control.hidden = shown === matches.length;
    if (!control.hidden) observer?.observe(control);
    onChange?.(shown, matches.length);
  }

  control.querySelector("button").addEventListener("click", append);

  return {
    reset(next) {
      matches = next;
      shown = 0;
      container.replaceChildren();
      append();
    },
  };
}
