// The report on the home page: what each app took in this hour, today and this week, how often it runs and what it keeps.
// collector/status.py counts it from the published data every hour.
import { fileSize } from "/charts.js?v=mf1";
const box = document.getElementById("now"), HOUR = 3600, full = new Intl.NumberFormat("en-CA");
const short = n => n >= 1e6 ? (n / 1e6).toFixed(n < 1e7 ? 1 : 0) + "M" : n >= 1e4 ? Math.round(n / 1e3) + "K" : full.format(n);
const ago = s => s < 90 * 60 ? Math.max(1, Math.round(s / 60)) + " min ago" : s < 36 * HOUR ? Math.round(s / HOUR) + " h ago" : Math.round(s / 86400) + " days ago";
// app, what one record is, how often it runs, hours before it counts as late
const APPS_ = [["provenance", "Provenance", "news articles read", "About twice a day", 30], ["sentience", "Sentience", "flight positions, city and country figures refreshed", "Daily to weekly", 40], ["colloquy", "Colloquy", "videos and fights sorted", "When I add shows", 0], ["groundswell", "Groundswell", "YouTube videos posted", "Every 3 to 4 hours", 9], ["money-flows", "Money Flows", "payments, donations and jobs linked", "Weekly", 200], ["erratum", "Erratum", "new retractions", "Daily", 40]];
const el = (tag, attrs, ...kids) => { const node = document.createElement(tag); for (const [k, v] of Object.entries(attrs ?? {})) if (v) node.setAttribute(k, v); node.append(...kids.filter(k => k != null)); return node; };

const now = Date.now() / 1000, midnight = (() => {          // the start of today in Toronto
  const p = Object.fromEntries(new Intl.DateTimeFormat("en-CA", { timeZone: "America/Toronto", hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" }).formatToParts(new Date()).map(x => [x.type, +x.value]));
  return now - p.hour * HOUR - p.minute * 60 - p.second;
})();
const since = (hours, from) => Object.entries(hours ?? {}).reduce((sum, [hour, n]) => sum + (+hour + HOUR > from ? n : 0), 0);
const cell = (n, name) => el("td", { class: (n ? "" : "none ") + (name ?? ""), title: n ? full.format(n) : "" }, n ? short(n) : "–");

fetch("https://raw.githubusercontent.com/foreandr/foreandr.github.io/status-data/status.json", { cache: "no-cache" }).then(reply => { if (!reply.ok) throw new Error(reply.status); return reply.json(); }).then(d => {
  const APPS = APPS_.filter(([key]) => d.size[key]);
  const row = ([key, name, what, often, late]) => {
    const h = d.hours[key], gone = now - d.last[key];
    return el("tr", null, el("th", { scope: "row" }, name, el("small", null, what)), cell(since(h, now - HOUR), "wide"), cell(since(h, midnight)), cell(since(h, now - 7 * 24 * HOUR)),
      el("td", { class: "wide" }, often, el("small", late && gone > late * HOUR ? { class: "late" } : null, d.last[key] ? "last " + ago(gone) : "")), el("td", null, fileSize(d.size[key])));
  };
  const runs = from => Object.entries(d.runs ?? {}).reduce((sum, [hour, [n]]) => sum + (+hour + HOUR > from ? n : 0), 0);
  const kept = Object.entries(d.stats).reduce((sum, [, v]) => sum + (Array.isArray(v) ? v[1] : 0), 0), pass = Object.values(d.stats).reduce((sum, v) => sum + (Array.isArray(v) ? v[0] : 0), 0);
  const step = (n, text) => el("li", null, el("b", null, n), text);
  box.replaceChildren(
    el("table", null,
      el("thead", null, el("tr", null, el("th", { scope: "col" }, "Came in"), el("th", { scope: "col", class: "wide" }, "Past hour"), el("th", { scope: "col", class: "on" }, "Today"), el("th", { scope: "col" }, "7 days"), el("th", { scope: "col", class: "wide" }, "Runs"), el("th", { scope: "col" }, "Stored"))),
      el("tbody", null, ...APPS.map(row)),
      el("tfoot", null, el("tr", null, el("th", { scope: "row" }, "Collection jobs"), cell(runs(now - HOUR), "wide"), cell(runs(midnight)), cell(runs(now - 7 * 24 * HOUR)), el("td", { class: "wide" }, ""), el("td", null, fileSize(d.total))))),
    el("ol", { "aria-label": "How stories are found" }, step(short(pass), "statistical checks, across every tool"), step(full.format(kept), "stand out and go to the news desks"), step("Up to 8", "a day opened by an AI, which tries to prove them wrong"), step(full.format(d.posts), "posted to X so far")));
  box.hidden = false;
}).catch(() => { /* the box stays hidden */ });
