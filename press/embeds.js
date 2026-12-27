import { element } from "./ui.js?v=press-directory";

const provider = "https://platform.twitter.com";
const minimumFrameWidth = 250;
const entries = new Map();
const windows = new Map();
const visibility = "IntersectionObserver" in window
  ? new IntersectionObserver(changes => {
      for (const change of changes) {
        const state = entries.get(change.target);
        if (!state) continue;
        if (change.isIntersecting && change.intersectionRect.height > 0) mount(state);
        else unmount(state);
      }
    })
  : null;

const sizeObserver = "ResizeObserver" in window
  ? new ResizeObserver(changes => {
      for (const { target } of changes) {
        const state = entries.get(target);
        if (state && target.clientWidth !== state.width) fit(state);
      }
    })
  : null;

function fit(state) {
  const width = state.target.clientWidth;
  if (!width || state.failed) return;
  state.width = width;
  const scale = Math.min(1, width / minimumFrameWidth);
  state.target.style.height = Math.ceil(state.height * scale) + "px";
  if (state.iframe) {
    state.iframe.style.width = scale < 1 ? minimumFrameWidth + "px" : "100%";
    state.iframe.style.transform = scale < 1 ? "scale(" + scale + ")" : "";
  }
}

function mount(state) {
  if (state.iframe || state.failed) return;
  state.sized = false;
  state.rendered = false;
  const iframe = element("iframe");
  iframe.title = "X post by @" + state.author;
  iframe.referrerPolicy = "no-referrer";
  iframe.allowFullscreen = true;
  iframe.allow = "picture-in-picture; encrypted-media";
  iframe.src = provider + "/embed/Tweet.html?lang=en&dnt=true&id=" + state.id;
  iframe.height = String(state.height);
  state.target.dataset.state = "loading";
  state.target.replaceChildren(iframe);
  state.iframe = iframe;
  fit(state);
  state.window = iframe.contentWindow;
  windows.set(state.window, state);
  state.timeout = setTimeout(() => {
    unmount(state);
    state.failed = true;
    state.target.style.height = "";
    state.target.dataset.embedded = "false";
    state.target.dataset.state = "unavailable";
    state.target.textContent = "X embed unavailable";
  }, 12000);
}

function unmount(state) {
  if (!state.iframe) return;
  clearTimeout(state.timeout);
  windows.delete(state.window);
  state.iframe.remove();
  state.iframe = null;
  state.window = null;
  state.target.dataset.state = "idle";
}

window.addEventListener("message", event => {
  if (event.origin !== provider) return;
  const state = windows.get(event.source);
  if (!state?.iframe) return;
  let message = event.data;
  if (typeof message === "string") {
    try { message = JSON.parse(message); } catch { return; }
  }
  const embed = message?.["twttr.embed"];
  const detail = embed?.params?.[0];
  if (String(detail?.data?.tweet_id) !== state.id) return;
  if (embed.method === "twttr.private.resize" && Number.isFinite(detail.height) && detail.height >= 80) {
    state.height = Math.min(4500, Math.ceil(detail.height) + 2);
    state.iframe.height = String(state.height);
    fit(state);
    state.sized = true;
  }
  if (embed.method === "twttr.private.rendered") state.rendered = true;
  if (state.sized && state.rendered) {
    clearTimeout(state.timeout);
    state.target.dataset.state = "ready";
    state.target.dataset.embedded = "true";
  }
});

export function tweet(post) {
  const target = element("div", null, "embed-slot");
  const id = /^https:\/\/x\.com\/\w+\/status\/(\d+)$/.exec(post.url)?.[1];
  if (!visibility || !id || (post.id && post.id !== id)) {
    target.hidden = true;
    return target;
  }
  entries.set(target, { target, id, author: post.author, height: 80 });
  visibility.observe(target);
  sizeObserver?.observe(target);
  return target;
}

export function clearTweets() {
  for (const [target, state] of entries) {
    visibility.unobserve(target);
    sizeObserver?.unobserve(target);
    unmount(state);
  }
  entries.clear();
}
