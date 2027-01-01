// Reads Colloquy's packed files (collector/graph_pack.py writes them). Every video is kept once, and names, links and
// search all come from one list of people. The two big files are read in pieces, so a click costs a few kilobytes.
const inflate = async bytes => new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate-raw"))).arrayBuffer());
const text = bytes => new TextDecoder().decode(bytes);
/** Whole numbers, seven bits to a byte, small ones first. */
function ints(b) {
  let n = 0;
  for (const c of b) n += c < 128;
  const out = new Int32Array(n);
  for (let p = 0, i = 0; p < b.length; i++) {
    let x = 0, m = 1, c;
    do { c = b[p++]; x += (c & 127) * m; m *= 128; } while (c > 127);
    out[i] = x % 2 ? -(x + 1) / 2 : x / 2;
  }
  return out;
}
const starts = sizes => { const at = new Float64Array(sizes.length + 1); sizes.forEach((size, i) => { at[i + 1] = at[i] + size; }); return at; };

export function store(folder, meta) {
  const url = name => folder + name + "?" + meta.made, once = {}, whole = {}, first = {};
  const ask = async (name, init) => { const reply = await fetch(url(name), init); if (!reply.ok) throw new Error(name + " " + reply.status); return reply; };
  const keep = (name, make) => once[name] ??= make().catch(error => { delete once[name]; throw error; });
  const columns = async name => {
    const b = await inflate(await (await ask(name)).arrayBuffer()), head = 4 + new DataView(b.buffer).getUint32(0, true), [, ...sizes] = ints(b.subarray(4, head));
    let at = head;
    return sizes.map(size => b.subarray(at, at += size));
  };
  /** Bytes from one of the big files. A server that ignores ranges sends it all, so that is kept and cut up here. */
  async function piece(name, from, to) {
    await first[name]?.catch(() => {});                      // the first request shows whether ranges work
    if (whole[name]) return (await whole[name]).slice(from, to);
    const wait = ask(name, { headers: { range: `bytes=${from}-${to - 1}` } }).then(reply => { if (reply.status !== 206) whole[name] ??= reply.arrayBuffer(); return reply; });
    first[name] ??= wait;
    const reply = await wait;
    return reply.status === 206 ? reply.arrayBuffer() : (await whole[name]).slice(from, to);
  }

  /** How many different people each person is linked to. */
  const degrees = async () => new Uint16Array((await inflate(await (await ask("degree.bin")).arrayBuffer())).buffer);

  const index = () => keep("index", async () => {
    const [blocks, d, x, y, sizes] = (await columns("index.bin")).map(ints), at = starts(sizes), squares = new Map();
    d.forEach((depth, i) => squares.set(depth + "_" + x[i] + "_" + y[i], [at[i], at[i + 1]]));
    return { blocks: starts(blocks), squares };
  });
  async function square(name) {
    const spot = (await index()).squares.get(name);
    if (!spot) throw new Error("no square " + name);
    return JSON.parse(text(await inflate(await piece("tiles.bin", ...spot))));
  }

  const people = () => keep("people", async () => {
    const [names, x, y, z, home, count, seen] = await columns("people.bin"), n = ints(count), list = ints(seen), at = starts(n);
    for (let i = 0; i < n.length; i++) for (let k = at[i] + 1; k < at[i + 1]; k++) list[k] += list[k - 1];
    return { names: text(names).split("\n"), x: ints(x), y: ints(y), z: ints(z), home: ints(home), n, videos: i => list.subarray(at[i], at[i + 1]) };
  });

  // blocks of videos: the last 60 stay in memory
  const blocks = new Map();
  async function videos(list) {
    const { blocks: at } = await index(), need = [...new Set(Array.from(list, v => Math.floor(v / meta.block)))], held = new Map();
    const missing = need.filter(b => { if (!blocks.has(b)) return true; held.set(b, blocks.get(b)); return false; }), runs = [];
    for (const b of missing) { const run = runs.at(-1); if (run && at[b] - at[run[1] + 1] < 12000) run[1] = b; else runs.push([b, b]); }      // neighbours come in one request
    for (const [first, last] of runs) {
      const bytes = piece("videos.bin", at[first], at[last + 1]);
      for (let b = first; b <= last; b++) {
        const block = bytes.then(got => inflate(got.slice(at[b] - at[first], at[b + 1] - at[first]))).then(got => JSON.parse(text(got)));
        block.catch(() => blocks.delete(b));
        blocks.set(b, block); held.set(b, block);
      }
    }
    const got = new Map(await Promise.all(need.map(async b => [b, await held.get(b)])));
    while (blocks.size > 60) blocks.delete(blocks.keys().next().value);
    return Array.from(list, v => got.get(Math.floor(v / meta.block))[v % meta.block]);
  }

  /** One person: name, place, home show, their videos and everyone in those videos. */
  const made = new Map();
  function person(id) {
    if (made.has(id)) return made.get(id);
    const wait = (async () => {
      const all = await people(), rows = await videos(all.videos(id)), ties = new Map();
      for (const row of rows) for (const other of row[7]) if (other !== id) {
        let tie = ties.get(other);
        if (!tie) ties.set(other, tie = [0, 0, 0, 0]);
        tie[0]++; tie[1] += row[2];
        if (row[5]) { tie[2] += Math.log(row[5]); tie[3]++; }
      }
      const at = i => [all.x[i] / 10, all.y[i] / 10, all.z[i] / 10];
      return { n: all.names[id], at: at(id), h: all.home[id],
        v: rows.map(row => [...row.slice(0, 7), row[7].filter(other => other !== id)]).sort((a, b) => b[2] - a[2]),
        l: [...ties].map(([i, [n, views, sum, rated]]) => [i, all.names[i], n, rated ? Math.exp(sum / rated) : 0, views, ...at(i), all.home[i]]).sort((a, b) => b[2] - a[2] || b[4] - a[4]) };
    })();
    made.set(id, wait);
    wait.catch(() => made.delete(id));
    while (made.size > 12) made.delete(made.keys().next().value);
    return wait;
  }

  // search: every name in plain letters, one string per person
  const LETTERS = { ł: "l", ø: "o", đ: "d", ß: "ss", æ: "ae", œ: "oe", ı: "i", ð: "d", þ: "th" };
  const plain = name => name.toLowerCase().replace(/[łøđßæœıðþ]/g, c => LETTERS[c]).normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9 ]+/g, " ").trim();
  const keys = () => keep("keys", async () => (await people()).names.map(name => " " + plain(name).replace(/ +/g, " ")));
  const apart = name => name.replace(/([a-z])(?=[A-Z])/g, "$1 ");
  const titles = () => keep("titles", async () => meta.shows.filter(show => show.p >= 0 && !show.fight).map(show => [show.p, plain(show.name) !== plain(show.host) && show.name, " " + plain(show.name + " " + apart(show.name) + " " + apart(show.handle || "")).replace(/ +/g, " "), plain(show.name).replace(/^the | podcast$/g, "")]));
  /** People whose own name, or their show's name, has a word starting with each word typed, most videos first: [id, name, x, y, z, home, videos, the show if that's what matched] */
  async function find(typed) {
    const words = plain(typed).split(/\s+/).filter(Boolean).map(word => " " + word);
    if (!words.some(word => word.length > 2)) return [];
    const list = await keys(), all = await people(), hits = [];
    list.forEach((name, i) => { if (words.every(word => name.includes(word))) hits.push(i); });
    const own = new Set(hits), by = new Map(), whole = plain(typed).replace(/^the | podcast$/g, ""), first = new Set();
    for (const [i, name, letters, short] of await titles()) if (words.every(word => letters.includes(word))) { if (!own.has(i)) { hits.push(i); own.add(i); if (name) by.set(i, name); } if (short === whole) { first.add(i); if (name) by.set(i, name); } }
    return hits.sort((a, b) => first.has(b) - first.has(a) || all.n[b] - all.n[a]).map(i => [i, all.names[i], all.x[i] / 10, all.y[i] / 10, all.z[i] / 10, all.home[i], all.n[i], by.get(i)]);
  }

  /** Every link once: rows[i] lists [id, videos together, ...] */
  async function links() {
    const [sizes, ids, counts] = (await columns("links.bin")).map(ints);
    let k = 0;
    return Array.from(sizes, n => { const row = []; for (let id = 0, i = 0; i < n; i++, k++) row.push(id += ids[k], counts[k]); return row; });
  }
  return { degrees, square, person, find, links, key: plain, warm: () => keys().catch(() => {}) };
}
