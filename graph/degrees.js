// Six degrees: the shortest chain between two people. links.json lists every link once, so it's only fetched when this is used.
let ready = null;

/** Every person's links as [id, videos together, id, videos together, ...] */
export function network(load) {
  return ready ??= load("links.json").then(rows => {
    const all = rows.map(row => [...row]);
    rows.forEach((row, i) => { for (let k = 0; k < row.length; k += 2) all[row[k]].push(i, row[k + 1]); });
    return all;
  }).catch(error => { ready = null; throw error; });
}

/** Steps from one person to everyone, walking around the people in avoid. */
export function reach(all, from, avoid = new Set()) {
  const steps = new Int16Array(all.length).fill(-1), line = [from];
  steps[from] = 0;
  for (let i = 0; i < line.length; i++) {
    const row = all[line[i]];
    for (let k = 0; k < row.length; k += 2) if (steps[row[k]] < 0 && !avoid.has(row[k])) { steps[row[k]] = steps[line[i]] + 1; line.push(row[k]); }
  }
  return steps;
}

/** The shortest chain. When several are as short, the one whose pairs made the most videos together. */
export function chain(all, from, to, avoid) {
  const steps = reach(all, from, avoid);
  if (steps[to] < 0) return { steps, path: null };
  const best = new Map([[to, [0, null]]]);
  let layer = [to];
  for (let d = steps[to] - 1; d >= 0; d--) {
    const next = new Set();
    for (const id of layer) {
      const row = all[id], score = best.get(id)[0];
      for (let k = 0; k < row.length; k += 2) if (steps[row[k]] === d) {
        const total = score + Math.log2(1 + row[k + 1]);
        if (total > (best.get(row[k])?.[0] ?? -1)) best.set(row[k], [total, id]);
        next.add(row[k]);
      }
    }
    layer = [...next];
  }
  const path = [];
  for (let id = from; id != null; id = best.get(id)[1]) path.push(id);
  return { steps, path };
}
