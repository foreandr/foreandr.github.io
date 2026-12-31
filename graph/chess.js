/** Optional chess records. Keep game counts outside the video store. */
export function chessLayer({ meta, find, key, url }) {
  let state = null;
  let active = false;
  let loading = null;

  async function load() {
    const response = await fetch(url);
    if (!response.ok) throw new Error("Chess records: " + response.status);
    const data = await response.json();
    if (data.kind !== "chess") throw new Error("Invalid chess records");

    const names = [...new Set(data.pairs.flatMap(pair => pair.players))];
    const resolved = [];
    for (const name of names) {
      const hits = (await find(name)).filter(hit => key(hit[1]) === key(name));
      if (hits.length === 1) resolved.push([name, hits[0]]);
    }
    const ids = new Map(resolved.map(([name, hit]) => [name, hit[0]]));
    const home = resolved[0]?.[1][5] ?? 0;
    const anchor = resolved[0]?.[1].slice(2, 5) ?? [0, 0, 0];
    const extras = new Map();
    for (const name of names) {
      if (ids.has(name)) continue;
      const id = meta.people + extras.size, angle = extras.size * 2.4, radius = 140 + 59 * Math.sqrt(extras.size);
      const at = [anchor[0] + radius * Math.cos(angle), anchor[1] + radius * Math.sin(angle), anchor[2]];
      ids.set(name, id);
      extras.set(id, { n: name, at, h: home, v: [], l: [], chessOnly: true });
    }

    const nodes = new Map(resolved.map(([name, hit]) => [ids.get(name), [ids.get(name), hit[1], hit.slice(2, 5), hit[5], hit[6]]]));
    for (const [id, extra] of extras) nodes.set(id, [id, extra.n, extra.at, extra.h, 1]);
    const byPerson = new Map(), byPair = new Map();
    const pairs = data.pairs.map(pair => ({ ...pair, a: ids.get(pair.players[0]), b: ids.get(pair.players[1]) }))
      .filter(pair => pair.a !== pair.b);
    for (const pair of pairs) {
      const { a, b } = pair;
      byPair.set(pairKey(a, b), pair);
      for (const id of [a, b]) {
        if (!byPerson.has(id)) byPerson.set(id, []);
        byPerson.get(id).push(pair);
      }
    }
    return { data, pairs, extras, nodes, byPerson, byPair };
  }

  const pairKey = (a, b) => a < b ? a + "/" + b : b + "/" + a;
  return {
    enabled: () => active,
    async toggle() {
      if (active) { active = false; return false; }
      loading ??= load().catch(error => { loading = null; throw error; });
      state = await loading;
      active = true;
      return true;
    },
    overview: () => active ? state : null,
    person: id => active ? state.extras.get(id) : null,
    forPerson: id => active ? state.byPerson.get(id) ?? [] : [],
    pair: (a, b) => active ? state.byPair.get(pairKey(a, b)) : null,
    find(typed) {
      if (!active) return [];
      const words = key(typed).split(/\s+/).filter(Boolean);
      if (!words.some(word => word.length > 1)) return [];
      return [...state.extras].filter(([, p]) => words.every(word => (" " + key(p.n)).includes(" " + word)))
        .map(([id, p]) => [id, p.n, ...p.at, p.h, 0, "Chess player"]);
    },
    network(base) {
      if (!active) return base;
      const combined = base.slice();
      for (let i = 0; i < state.extras.size; i++) combined.push([]);
      for (const [id, pairs] of state.byPerson) {
        const existing = combined[id];
        const seen = new Set(existing.filter((_, index) => index % 2 === 0));
        combined[id] = existing.concat(pairs.flatMap(pair => {
          const other = pair.a === id ? pair.b : pair.a;
          return seen.has(other) ? [] : [other, 1];
        }));
      }
      return combined;
    },
  };
}
