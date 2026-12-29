// The map: camera, squares, drawing and picking. 2D is the same scene as 3D, looked at from straight above with its height flattened.

const FOV = 38 * Math.PI / 180, PAPER = [247, 245, 238];
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const smooth = (a, b, v) => { const t = clamp((v - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };

/** A steady colour for show i, dark enough to read on paper. */
export function colour(i) {
  const hue = (i * 137.508 + 150) % 360, light = [.5, .42, .56][i % 3], chroma = [.13, .11, .12][i % 3];
  const a = chroma * Math.cos(hue * Math.PI / 180), b = chroma * Math.sin(hue * Math.PI / 180);
  const l = (light + .3963377774 * a + .2158037573 * b) ** 3, m = (light - .1055613458 * a - .0638541728 * b) ** 3, s = (light - .0894841775 * a - 1.291485548 * b) ** 3;
  return [4.0767416621 * l - 3.3077115913 * m + .2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s, -.0041960863 * l - .7034186147 * m + 1.707614701 * s]
    .map(v => Math.round(255 * clamp(v <= .0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - .055, 0, 1)));
}

const SHARED = `#version 300 es
precision highp float;
uniform vec3 uCam, uRight, uDown, uFwd; uniform vec2 uHalf, uMid; uniform float uLens, uDeep, uDist, uAlpha, uYear, uPaint, uDpr, uFog, uSize, uLong;
vec3 eye(vec3 p) { vec3 d = vec3(p.xy, p.z * uDeep) - uCam; return vec3(dot(d, uRight), dot(d, uDown), dot(d, uFwd)); }
vec4 place(vec3 e, vec2 off) { vec2 s = (e.xy * uLens / e.z + off + uMid) / uHalf; return vec4(s.x * e.z, -s.y * e.z, (e.z - uDist * .5) * e.z / (e.z + uDist * 4.), e.z); }
vec3 heat(float b) { if (b <= 0.) return vec3(.72, .73, .69); float t = clamp(log2(b) / 1.8, -1., 1.); vec3 mid = vec3(.74, .735, .69); return t < 0. ? mix(mid, vec3(.12, .37, .64), -t) : mix(mid, vec3(.76, .27, .05), t); }
float fog(float z) { return uFog * smoothstep(uDist * 1.05, uDist * 3.2, z); }
`;
const NODE_V = SHARED + `
layout(location=0) in vec2 corner; layout(location=1) in vec3 pos; layout(location=2) in float size; layout(location=3) in vec4 tint; layout(location=4) in float boost; layout(location=5) in float born;
out vec2 vAt; out vec3 vCol; out float vPx, vA;
void main() {
  vec3 e = eye(pos); float px = size * uSize * clamp(uDist / e.z, .35, 2.4);
  vPx = px; vAt = corner * (px + 1.5); vCol = mix(tint.rgb, heat(boost), uPaint); vA = uAlpha * (1. - .85 * fog(e.z));
  gl_Position = (e.z < uDist * .02 || born > uYear) ? vec4(2., 2., 2., 1.) : place(e, vAt * uDpr);
}`;
const NODE_F = `#version 300 es
precision highp float; in vec2 vAt; in vec3 vCol; in float vPx, vA; uniform float uSoft; out vec4 outCol;
void main() {
  float d = length(vAt);
  if (uSoft > 0.) { float a = smoothstep(vPx, vPx * .985, d) * .075 + smoothstep(2., 0., abs(d - vPx + 1.)) * .22; outCol = vec4(vCol * a * vA, a * vA); return; }
  float a = smoothstep(vPx + .7, vPx - .7, d), rim = smoothstep(vPx - 1.9, vPx - .7, d);
  if (a * vA < .02) discard;
  vec3 c = mix(vCol, vec3(.97, .96, .93), rim * .85); outCol = vec4(c * a * vA, a * vA);
}`;
const LINE_V = SHARED + `
layout(location=0) in vec2 corner; layout(location=1) in vec3 a; layout(location=2) in vec3 b; layout(location=3) in float width; layout(location=4) in vec4 tint; layout(location=5) in float boost; layout(location=6) in float born;
out vec4 vCol; out float vSide, vW, vT; flat out float vLen;
void main() {
  vec3 p = eye(a), q = eye(b); float near = uDist * .02;
  if ((p.z < near && q.z < near) || born > uYear) { gl_Position = vec4(2., 2., 2., 1.); return; }
  if (p.z < near) p = mix(p, q, (near - p.z) / (q.z - p.z)); if (q.z < near) q = mix(q, p, (near - q.z) / (p.z - q.z));
  vec2 s = p.xy * uLens / p.z, t = q.xy * uLens / q.z, dir = t - s; float len = length(dir); dir = len > .001 ? dir / len : vec2(1., 0.);
  vLen = len / uDpr; vT = corner.x * .5 + .5; vW = width * .5; vSide = corner.y * (vW + 1.);
  vec3 e = corner.x > 0. ? q : p;
  float strong = uPaint > .5 && boost > 0. ? .35 + .65 * min(1., abs(log2(boost)) / 1.3) : 1.;
  vCol = vec4(mix(tint.rgb, heat(boost), uPaint), tint.a * strong * uAlpha * (1. - .9 * fog(e.z)));
  gl_Position = place(e, vec2(-dir.y, dir.x) * vSide * uDpr);
}`;
const LINE_F = `#version 300 es
precision highp float; in vec4 vCol; in float vSide, vW, vT; flat in float vLen; uniform float uLong; out vec4 outCol;
void main() { float end = min(vT, 1. - vT) * vLen, a = vCol.a * mix(1., mix(.09, 1., exp(-end / 130.)), uLong * smoothstep(260., 620., vLen)) * smoothstep(vW + .75, vW - .5, abs(vSide)); if (a < .004) discard; outCol = vec4(vCol.rgb * a, a); }`;

export function view({ meta, load, gl: canvas, names, tip, status }) {
  const gl = canvas.getContext("webgl2", { antialias: true, alpha: false, powerPreference: "high-performance" });
  if (!gl) throw new Error("WebGL 2 is off");
  const pen = names.getContext("2d");
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  const shows = meta.shows.map((show, i) => ({ ...show, i, rgb: colour(i) }));
  const api = { onPick: () => {}, shows };

  // ---- programs and buffers
  let nodes, lines, quad, tiles = new Map(), roads, glow = null;
  function program(vertex, fragment) {
    const made = gl.createProgram();
    for (const [type, text] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]]) {
      const shader = gl.createShader(type);
      gl.shaderSource(shader, text);
      gl.compileShader(shader);
      gl.attachShader(made, shader);
    }
    gl.linkProgram(made);
    if (!gl.getProgramParameter(made, gl.LINK_STATUS)) throw new Error("WebGL program: " + gl.getProgramInfoLog(made));
    const at = {};
    for (let i = gl.getProgramParameter(made, gl.ACTIVE_UNIFORMS) - 1; i >= 0; i--) { const name = gl.getActiveUniform(made, i).name; at[name] = gl.getUniformLocation(made, name); }
    return { made, at };
  }
  // Each batch is one buffer: nodes are 7 numbers, lines 10. The colour is packed into the space of one number.
  function batch(rows, shape) {
    const step = shape.reduce((sum, n) => sum + n, 0), data = new Float32Array(rows.length * step), bytes = new Uint8Array(data.buffer), paint = shape.length === 5 ? 4 : 7;
    rows.forEach((row, i) => row.forEach((value, k) => { if (k === paint) bytes.set(value, (i * step + k) * 4); else data[i * step + k] = value; }));
    const vao = gl.createVertexArray(), buffer = gl.createBuffer();
    gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, quad);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
    let offset = 0;
    shape.forEach((n, i) => {
      gl.enableVertexAttribArray(i + 1);
      if (offset === paint) gl.vertexAttribPointer(i + 1, 4, gl.UNSIGNED_BYTE, true, step * 4, offset * 4);
      else gl.vertexAttribPointer(i + 1, n, gl.FLOAT, false, step * 4, offset * 4);
      gl.vertexAttribDivisor(i + 1, 1);
      offset += n;
    });
    gl.bindVertexArray(null);
    return { vao, buffer, count: rows.length };
  }
  const NODE = [3, 1, 1, 1, 1], LINE = [3, 3, 1, 1, 1, 1];
  const drop = made => { if (made) { gl.deleteVertexArray(made.vao); gl.deleteBuffer(made.buffer); } };
  const showSize = show => 7 + 1.5 * Math.sqrt(Math.sqrt(show.people + 1)) * 1.6;
  const roadList = (() => {                                 // each show's strongest ties, so far out it's a map and not a hairball
    const by = new Map(shows.map(show => [show.p, show])), count = new Map(), out = [];
    for (const [a, b, shared, together] of [...meta.roads].sort((x, y) => y[2] + 3 * y[3] - x[2] - 3 * x[3])) {
      const x = by.get(a), y = by.get(b);
      if (!x || !y || (count.get(a) ?? 0) >= 3 && (count.get(b) ?? 0) >= 3) continue;
      count.set(a, (count.get(a) ?? 0) + 1); count.set(b, (count.get(b) ?? 0) + 1);
      out.push({ road: true, a: x, b: y, p: x.at, q: y.at, shared, together });
    }
    return out;
  })();
  function build() {
    nodes = program(NODE_V, NODE_F); lines = program(LINE_V, LINE_F);
    quad = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, quad);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    const most = Math.max(...roadList.map(road => road.shared + 3 * road.together), 1);
    roads = batch(roadList.map(r => [...r.p, ...r.q, 1 + 5 * Math.sqrt((r.shared + 3 * r.together) / most), [...r.a.rgb.map((v, i) => (v + r.b.rgb[i]) / 2), 85], 0, 0]), LINE);
    tiles = new Map();
  }

  // ---- camera
  const cam = { x: meta.left + meta.side / 2, y: meta.top + meta.side / 2, z: 0, dist: meta.side * 1.6, yaw: 0, pitch: 0, deep: 0 };
  let W = 1, H = 1, dpr = 1, lens = 1, eye, right, down, fwd, is3 = false, paint = 0, limit = meta.years[1], fine = 260, dirty = true, chosen = null, flight = null, grow = 1;
  function aim() {
    const c = Math.cos(cam.yaw), s = Math.sin(cam.yaw), cp = Math.cos(cam.pitch), sp = Math.sin(cam.pitch);
    right = [c, s, 0]; down = [-s * cp, c * cp, sp]; fwd = [s * sp, -c * sp, cp];
    eye = [cam.x - fwd[0] * cam.dist, cam.y - fwd[1] * cam.dist, cam.z * cam.deep - fwd[2] * cam.dist];
    lens = H / 2 / Math.tan(FOV / 2);
  }
  const free = () => {                                      // the part of the window the side panel doesn't cover
    const folded = document.body.classList.contains("folded"), phone = innerWidth <= 860;
    return folded ? { x: 0, y: -14, w: W, h: H - 70 } : phone ? { x: 0, y: -H * .23, w: W, h: H * .54 } : { x: -196, y: -14, w: W - 392, h: H - 70 };
  };
  const out = [0, 0, 0];
  function project(p) {
    const x = p[0] - eye[0], y = p[1] - eye[1], z = p[2] * cam.deep - eye[2], deep = x * fwd[0] + y * fwd[1] + z * fwd[2];
    out[0] = mid.x + (x * right[0] + y * right[1] + z * right[2]) * lens / deep;
    out[1] = mid.y + (x * down[0] + y * down[1] + z * down[2]) * lens / deep;
    out[2] = deep;
    return out;
  }
  const mid = { x: 0, y: 0 };
  function ground(sx, sy) {                                  // the point under the mouse, on the flat plane through the middle of the view
    const u = (sx - mid.x) / lens, v = (sy - mid.y) / lens, ray = fwd.map((f, i) => f + right[i] * u + down[i] * v);
    if (Math.abs(ray[2]) < .15) return null;
    const t = (cam.z * cam.deep - eye[2]) / ray[2];
    return t > 0 && t < cam.dist * 6 ? [eye[0] + ray[0] * t, eye[1] + ray[1] * t] : null;
  }
  const fit = () => { const room = free(); return meta.side * (H / 2 / Math.tan(FOV / 2)) / Math.min(room.w, room.h) * 1.02; };
  const range = () => [9, fit() * 1.8];
  const touch = () => { dirty = true; };
  function zoom(by, sx = mid.x, sy = mid.y) {
    flight = null;
    const [a, b] = range(), before = ground(sx, sy), next = clamp(cam.dist * by, a, b);
    if (cam.deep > .5 && by < 1) {                           // head for the height of whoever is near the mouse
      const hit = nearest(sx, sy, 90);
      if (hit?.p) cam.z += (hit.p[2] - cam.z) * .22;
    }
    cam.dist = next;
    aim();
    const after = ground(sx, sy);
    if (before && after) { cam.x += before[0] - after[0]; cam.y += before[1] - after[1]; }
    hold();
    touch();
  }
  function hold() { cam.x = clamp(cam.x, meta.left, meta.left + meta.side); cam.y = clamp(cam.y, meta.top, meta.top + meta.side); }
  function slide(dx, dy) {                                   // pixels
    flight = null;
    const k = cam.dist / lens, tilt = 1 / Math.max(.35, Math.abs(Math.cos(cam.pitch))) * (Math.cos(cam.pitch) < 0 ? -1 : 1), c = Math.cos(cam.yaw), s = Math.sin(cam.yaw);
    cam.x -= (dx * c - dy * tilt * s) * k; cam.y -= (dx * s + dy * tilt * c) * k;
    hold(); touch();
  }
  function turn(dx, dy) { flight = null; cam.yaw -= dx * .006; cam.pitch = clamp(cam.pitch + dy * .006, -1.45, 1.45); touch(); }
  function fly(to, ms = 900) {
    const end = { ...cam, ...to };
    if (still.matches) { Object.assign(cam, end); flight = null; return touch(); }
    const from = { ...cam }, far = Math.hypot(end.x - cam.x, end.y - cam.y), hop = Math.max(0, Math.log(far / Math.max(from.dist, end.dist) + 1e-9)) * .5;
    flight = { from, end, hop, ms: ms * (1 + .35 * hop), start: 0 };
    touch();
  }
  function glide(now) {
    if (!flight) return;
    flight.start ||= now;
    const t = clamp((now - flight.start) / flight.ms, 0, 1), e = t < .5 ? 4 * t ** 3 : 1 - (2 - 2 * t) ** 3 / 2, { from, end, hop } = flight;
    for (const name of ["x", "y", "z", "yaw", "pitch", "deep"]) cam[name] = from[name] + (end[name] - from[name]) * e;
    cam.dist = Math.exp(Math.log(from.dist) + (Math.log(end.dist) - Math.log(from.dist)) * e + hop * Math.sin(Math.PI * e));
    if (t === 1) flight = null;
    dirty = true;
  }

  // ---- squares
  let shown = [], asked = 0, stamp = 0, retry = new Map();
  function make(name, raw) {
    const [kids, rows, heights] = raw, people = [], links = [];
    for (const [id, label, x, y, z, home, count, on, boost, born, ties] of rows) {
      const host = shows.find(show => show.p === id);
      const person = { id, name: label, p: [x, y, z], home, count, on, boost, born, host, size: host ? showSize(host) : 2.6 + 1.5 * Math.log2(count) + 1.1 * Math.min(6, on - 1), width: 0 };
      people.push(person);
      for (let i = 0; i < ties.length; i += 8) links.push({ a: person, id: ties[i], p: person.p, q: [ties[i + 1], ties[i + 2], ties[i + 3]], n: ties[i + 4], boost: ties[i + 5], home: ties[i + 6], born: ties[i + 7] });
    }
    return {
      name, kids, heights, people, links, used: stamp, alpha: 0,
      nodes: batch(people.map(p => [...p.p, p.size, [...shows[p.home].rgb, 255], p.boost, p.born]), NODE),
      lines: batch(links.map(l => [...l.p, ...l.q, .8 + .75 * Math.log2(l.n), [...shows[l.home].rgb, Math.min(190, 62 + 34 * Math.log2(l.n))], l.boost, l.born]), LINE),
    };
  }
  function want(name) {
    if (tiles.has(name) || asked >= 10 || (retry.get(name) ?? 0) > stamp) return;
    asked++;
    tiles.set(name, null);
    load("t/" + name + ".json").then(raw => { tiles.set(name, make(name, raw)); }, () => { tiles.delete(name); retry.set(name, stamp + 240); }).finally(() => { asked--; touch(); });
  }
  function choose() {                                        // which squares to draw: on screen, and big enough to read
    stamp++;
    shown = [];
    const sides = [[lens, 0, mid.x + 50], [-lens, 0, W - mid.x + 50], [0, lens, mid.y + 50], [0, -lens, H - mid.y + 50]].map(p => p.map(v => v / Math.hypot(...p)));   // the four edges of what the camera sees
    const line = [{ d: 0, x: 0, y: 0, low: -meta.side / 3, high: meta.side / 3, px: 1e9 }], missing = [];
    while (line.length) {
      const at = line.pop(), name = at.d + "_" + at.x + "_" + at.y, tile = tiles.get(name);
      if (!tile) { if (!tiles.has(name)) missing.push([at.px, name]); continue; }
      tile.used = stamp;
      tile.alpha = at.d ? smooth(fine, fine * 1.4, at.px) : 1;
      shown.push(tile);
      const side = meta.side / 2 ** (at.d + 1);
      for (let k = 0; k < 4; k++) {
        if (!(tile.kids >> k & 1)) continue;
        const x = at.x * 2 + (k & 1), y = at.y * 2 + (k >> 1), [low, high] = tile.heights[k] || [0, 0];
        const cx = meta.left + (x + .5) * side - eye[0], cy = meta.top + (y + .5) * side - eye[1], cz = (low + high) / 2 * cam.deep - eye[2];
        const r = Math.hypot(side * .71, (high - low) / 2 * cam.deep), depth = cx * fwd[0] + cy * fwd[1] + cz * fwd[2];
        if (depth < -r) continue;
        const near = Math.max(depth - Math.min(r, side) * .5 * cam.deep, cam.dist * .3), px = side * lens / near;
        if (px < fine) continue;
        const sx = cx * right[0] + cy * right[1] + cz * right[2], sy = cx * down[0] + cy * down[1] + cz * down[2];
        if (sides.some(([ax, ay, az]) => sx * ax + sy * ay + depth * az < -r)) continue;
        line.push({ d: at.d + 1, x, y, low, high, px });
      }
    }
    if (shown.length > 90) { shown.sort((a, b) => b.alpha - a.alpha); shown.length = 90; }
    missing.sort((a, b) => b[0] - a[0]);
    for (const [, name] of missing) want(name);
    if (tiles.size > 260) {                                  // let go of squares nobody has looked at for the longest
      const old = [...tiles].filter(([, t]) => t && t.used < stamp - 30).sort((a, b) => a[1].used - b[1].used).slice(0, tiles.size - 200);
      for (const [name, tile] of old) { drop(tile.nodes); drop(tile.lines); tiles.delete(name); }
    }
  }

  // ---- drawing
  let discs = null;
  function draw() {
    aim();
    const room = free();
    mid.x = W / 2 + room.x; mid.y = H / 2 + room.y;
    choose();
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.clearColor(PAPER[0] / 255, PAPER[1] / 255, PAPER[2] / 255, 1);
    gl.depthMask(true);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    const far = smooth(.34, .75, cam.dist / fit()), quiet = chosen ? .2 : 1;
    grow = 1 - .42 * far;
    const use = kind => {
      gl.useProgram(kind.made);
      const at = kind.at;
      gl.uniform3fv(at.uCam, eye); gl.uniform3fv(at.uRight, right); gl.uniform3fv(at.uDown, down); gl.uniform3fv(at.uFwd, fwd);
      gl.uniform2f(at.uHalf, canvas.width / 2, canvas.height / 2);
      gl.uniform1f(at.uLens, lens * dpr); gl.uniform1f(at.uDeep, cam.deep); gl.uniform1f(at.uDist, cam.dist); gl.uniform1f(at.uYear, limit); gl.uniform1f(at.uPaint, paint); gl.uniform1f(at.uDpr, dpr); gl.uniform1f(at.uFog, cam.deep);
      gl.uniform2f(at.uMid, room.x * dpr, room.y * dpr);
      gl.uniform1f(at.uAlpha, 1); gl.uniform1f(at.uSize, grow); gl.uniform1f(at.uLong, 1);
      return at;
    };
    const put = (made, at, alpha) => { if (!made?.count || alpha < .01) return; gl.uniform1f(at.uAlpha, alpha); gl.bindVertexArray(made.vao); gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, made.count); };

    // each show's territory
    drop(discs);
    let at = use(nodes);
    gl.uniform1f(at.uSoft, 1);
    gl.disable(gl.DEPTH_TEST);
    discs = batch(shows.filter(s => s.p >= 0).map(s => { const deep = project(s.at)[2]; return deep < cam.dist * .05 ? [0, 0, 0, 0, [0, 0, 0, 0], 0, 1e5] : [...s.at, s.r * 1.06 * lens / deep / clamp(cam.dist / deep, .35, 2.4) / grow, [...s.rgb, 255], 0, 0]; }), NODE);
    gl.uniform1f(at.uPaint, 0);
    put(discs, at, .45 + .55 * far);
    gl.uniform1f(at.uSoft, 0);

    const linesAll = () => {
      const at = use(lines);
      gl.uniform1f(at.uLong, 0); put(roads, at, far * quiet * (limit < meta.years[1] ? .35 : 1)); gl.uniform1f(at.uLong, 1);
      for (const tile of shown) put(tile.lines, at, tile.alpha * quiet * (1 - .72 * far));
      if (glow) { gl.disable(gl.DEPTH_TEST); gl.uniform1f(at.uLong, glow.links.length > 40 ? .6 : 0); put(glow.lines, at, 1); }
    };
    const nodesAll = () => {
      const at = use(nodes);
      gl.uniform1f(at.uSoft, 0);
      for (let i = shown.length - 1; i >= 0; i--) put(shown[i].nodes, at, shown[i].alpha * (chosen ? .3 : 1));
      if (glow) put(glow.nodes, at, 1);
    };
    if (cam.deep > .02) {
      gl.enable(gl.DEPTH_TEST);
      gl.depthFunc(gl.LEQUAL);
      nodesAll();
      gl.depthMask(false);
      linesAll();
      gl.depthMask(true);
      if (glow) { gl.disable(gl.DEPTH_TEST); const at = use(nodes); put(glow.nodes, at, 1); }
    } else { linesAll(); nodesAll(); }
    gl.bindVertexArray(null);
    label(far);
    const seen = shown.reduce((sum, tile) => sum + (tile.alpha > .05 ? tile.people.length : 0), 0);
    status.textContent = `Drawing ${seen.toLocaleString("en-CA")} of ${meta.people.toLocaleString("en-CA")} people`;
    api.stats = { seen, squares: shown.length, kept: tiles.size, links: shown.reduce((sum, tile) => sum + tile.links.length, 0) };
  }

  // ---- names, drawn over the map, most important first, skipping any that would overlap
  const grid = new Set();
  function label(far) {
    pen.setTransform(dpr, 0, 0, dpr, 0, 0);
    pen.clearRect(0, 0, W, H);
    pen.lineJoin = "round";
    pen.textBaseline = "middle";
    grid.clear();
    const list = [];
    for (const tile of shown) if (tile.alpha > .45) for (const person of tile.people) if (person.born <= limit) list.push([person, tile.alpha]);
    list.sort((a, b) => a[0].id - b[0].id);
    const special = glow ? glow.people.slice(0, 40) : [];
    const pass = [...special.map(p => [p, 1, true]), ...list.map(([p, a]) => [p, chosen ? a * .3 : a, false])];
    const most = W < 700 ? 34 : 95;
    let drawn = 0, tries = 0;
    for (const [person, alpha, strong] of pass) {
      if (drawn >= most || ++tries > 1400) break;
      const [x, y, deep] = project(person.p);
      if (deep < cam.dist * .05 || x < -40 || x > W + 40 || y < 0 || y > H + 10) continue;
      const host = person.host, scale = clamp(cam.dist / deep, .35, 2.4), size = host ? 13.5 + Math.min(9, Math.sqrt(host.people) * .42) : strong ? 13 : 12;
      const font = host ? `600 ${size}px Georgia, serif` : `${strong ? 650 : 500} ${size}px system-ui, sans-serif`;
      pen.font = font;
      if (!person.width) person.width = pen.measureText(person.name).width;
      const w = person.width, r = person.size * scale * grow, left = host ? x - w / 2 : x + r + 4, top = host ? y + r + size * .75 : y;
      const x0 = Math.floor((left - 3) / 14), x1 = Math.floor((left + w + 3) / 14), y0 = Math.floor((top - size * .6) / 9), y1 = Math.floor((top + size * .6) / 9);
      let clear = true;
      for (let i = x0; clear && i <= x1; i++) for (let j = y0; j <= y1; j++) if (grid.has(i * 4096 + j)) { clear = false; break; }
      if (!clear) continue;
      for (let i = x0; i <= x1; i++) for (let j = y0; j <= y1; j++) grid.add(i * 4096 + j);
      pen.globalAlpha = alpha * (cam.deep > .5 ? clamp(1.5 - deep / cam.dist * .42, .12, 1) : 1);
      pen.lineWidth = 3.5;
      pen.strokeStyle = "#f7f5ee";
      pen.fillStyle = "#1b2822";
      pen.strokeText(person.name, left, top);
      pen.fillText(person.name, left, top);
      drawn++;
    }
    pen.globalAlpha = 1;
  }

  // ---- picking
  function nearest(sx, sy, reach = 9, lit = false) {
    let best = null, score = reach;
    const test = person => {
      if (person.born > limit) return;
      const [x, y, deep] = project(person.p);
      if (deep < cam.dist * .05) return;
      const d = Math.hypot(x - sx, y - sy) - person.size * grow * clamp(cam.dist / deep, .35, 2.4);
      if (d < score - (d < 0 ? 0 : .01) && (d >= 0 || !best || deep < best.deep || score >= 0)) { score = Math.max(d, -1); best = { person, p: person.p, deep }; }
    };
    if (glow) glow.people.forEach(test);
    if (!best && !lit) for (const tile of shown) if (tile.alpha > .3) tile.people.forEach(test);
    return best;
  }
  function nearLine(sx, sy, reach = 6) {
    let best = null, score = reach;
    const test = link => {
      if (link.born > limit) return;
      let [ax, ay, ad] = project(link.p);
      const [bx, by, bd] = project(link.q);
      if (ad < cam.dist * .05 || bd < cam.dist * .05) return;
      const dx = bx - ax, dy = by - ay, t = clamp(((sx - ax) * dx + (sy - ay) * dy) / (dx * dx + dy * dy || 1), 0, 1), d = Math.hypot(ax + dx * t - sx, ay + dy * t - sy);
      if (d < score) { score = d; best = link; }
    };
    if (glow) glow.links.forEach(test);
    if (best) return best;
    if (cam.dist / fit() > .5) roadList.forEach(test);
    if (!best && !chosen) for (const tile of shown) if (tile.alpha > .4) tile.links.forEach(test);
    return best;
  }
  const known = id => { for (const tile of shown) for (const person of tile.people) if (person.id === id) return person.name; return shows.find(show => show.p === id)?.host; };
  const times = n => n === 1 ? "1 video together" : n.toLocaleString("en-CA") + " videos together";
  const boostText = b => !b ? "" : b >= 1.1 ? b.toFixed(1) + "× the usual views" : b <= .9 ? Math.round(100 - 100 * b) + "% fewer views than usual" : "about the usual views";
  let over = null;
  function hover(sx, sy) {
    // whoever is lit up comes first, then their lines, then everyone else
    let dot = glow && nearest(sx, sy, 9, true), link = dot || !glow ? null : nearLine(sx, sy, 5);
    if (!dot && !link) { dot = nearest(sx, sy); link = dot ? null : nearLine(sx, sy); }
    over = dot ? { person: dot.person.id } : link ? { pair: link.road ? [link.a.p, link.b.p] : [link.a.id, link.id] } : null;
    canvas.classList.toggle("hit", !!over);
    if (!over) { tip.hidden = true; return; }
    const title = document.createElement("b"), rest = [];
    if (dot) { const p = dot.person; title.textContent = p.name; rest.push(p.host ? `${p.host.name}, ${p.host.guests.toLocaleString("en-CA")} guests` : `${p.count === 1 ? "1 video" : p.count + " videos"} on ${p.on === 1 ? shows[p.home].name : p.on + " shows"}`, boostText(p.boost)); }
    else if (link.road) { title.textContent = link.a.host + " and " + link.b.host; rest.push(`${link.shared} guests in common`, link.together ? times(link.together) : ""); }
    else { title.textContent = link.a.name + " and " + (link.name ?? known(link.id) ?? "someone off screen"); rest.push(times(link.n), boostText(link.boost)); }
    tip.replaceChildren(title, ...rest.filter(Boolean).flatMap((text, i) => i ? [document.createElement("br"), text] : [text]));
    tip.hidden = false;
    const box = tip.getBoundingClientRect();
    tip.style.left = Math.min(sx + 14, innerWidth - box.width - 8) + "px";
    tip.style.top = Math.min(sy + 16, innerHeight - box.height - 8) + "px";
  }

  // ---- mouse, touch and keys
  const down_ = new Map();
  let moved = 0, spread = null;
  canvas.addEventListener("pointerdown", event => {
    canvas.focus({ preventScroll: true });
    if (event.button === 1) event.preventDefault();
    canvas.setPointerCapture(event.pointerId);
    down_.set(event.pointerId, { x: event.clientX, y: event.clientY, button: event.button, shift: event.shiftKey });
    if (down_.size === 1) moved = 0;
    spread = null;
    tip.hidden = true;
  });
  canvas.addEventListener("mousedown", event => { if (event.button === 1) event.preventDefault(); });   // no autoscroll
  canvas.addEventListener("auxclick", event => event.preventDefault());
  canvas.addEventListener("contextmenu", event => event.preventDefault());
  let pending = null;
  canvas.addEventListener("pointermove", event => {
    const held = down_.get(event.pointerId);
    if (!held) { if (event.pointerType === "mouse") { pending = [event.clientX, event.clientY]; wake(); } return; }
    const dx = event.clientX - held.x, dy = event.clientY - held.y;
    held.x = event.clientX; held.y = event.clientY;
    moved += Math.abs(dx) + Math.abs(dy);
    if (down_.size === 1) {
      if (moved > 4) { canvas.classList.add("drag"); if (is3 && (held.button !== 0 || held.shift)) turn(dx, dy); else slide(dx, dy); }
    } else if (down_.size === 2) {
      const [a, b] = [...down_.values()], now = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, far: Math.hypot(a.x - b.x, a.y - b.y) };
      if (spread) { zoom(spread.far / now.far, now.x, now.y); if (is3) turn(now.x - spread.x, now.y - spread.y); else slide(now.x - spread.x, now.y - spread.y); }
      spread = now;
    }
  });
  const lift = event => {
    const held = down_.get(event.pointerId);
    down_.delete(event.pointerId);
    spread = null;
    canvas.classList.remove("drag");
    if (held && event.type === "pointerup" && held.button === 0 && moved <= 4 && !down_.size) { hover(event.clientX, event.clientY); tip.hidden = true; api.onPick(over); }
  };
  canvas.addEventListener("pointerup", lift);
  canvas.addEventListener("pointercancel", lift);
  canvas.addEventListener("pointerleave", () => { pending = null; tip.hidden = true; });
  canvas.addEventListener("wheel", event => { event.preventDefault(); tip.hidden = true; zoom(Math.exp(clamp(event.deltaY * [1, 18, 300][event.deltaMode], -240, 240) * (event.ctrlKey ? .008 : .0016)), event.clientX, event.clientY); }, { passive: false });
  canvas.addEventListener("dblclick", event => zoom(.5, event.clientX, event.clientY));
  const keys = new Set(), MOVE = { KeyW: [0, 1], ArrowUp: [0, 1], KeyS: [0, -1], ArrowDown: [0, -1], KeyA: [1, 0], ArrowLeft: [1, 0], KeyD: [-1, 0], ArrowRight: [-1, 0] };
  addEventListener("keydown", event => {
    if (event.target.closest?.("input, textarea, select") || event.ctrlKey || event.metaKey || event.altKey) return;
    if (event.code.startsWith("Arrow") && event.target !== canvas) return;       // arrows still scroll the panel
    if (MOVE[event.code]) { keys.add(event.code); event.preventDefault(); wake(); }
    if (event.key === "+" || event.key === "=") zoom(.8);
    if (event.key === "-") zoom(1.25);
  });
  addEventListener("keyup", event => keys.delete(event.code));
  addEventListener("blur", () => keys.clear());

  // ---- the loop only runs while something is changing
  let running = false, last = 0;
  function frame(now) {
    const gap = Math.min(50, now - last || 16);
    last = now;
    if (keys.size) { let x = 0, y = 0; for (const code of keys) { x += MOVE[code][0]; y += MOVE[code][1]; } if (x || y) slide(x * gap * .95, y * gap * .95); }
    glide(now);
    if (pending && !down_.size) { if (dirty) aim(); hover(...pending); pending = null; }
    if (dirty && !gl.isContextLost()) { dirty = false; draw(); }
    if (dirty || keys.size || flight || pending) requestAnimationFrame(frame); else running = false;
  }
  function wake() { if (!running) { running = true; last = performance.now(); requestAnimationFrame(frame); } }
  const mark = touch;
  setInterval(() => { if (dirty) wake(); }, 30);                    // picks up squares that arrive between frames
  for (const name of ["pointermove", "wheel", "keydown", "pointerdown"]) addEventListener(name, () => { if (dirty) wake(); }, { passive: true });

  function size() {
    W = innerWidth; H = innerHeight; dpr = Math.min(2, devicePixelRatio || 1);
    for (const layer of [canvas, names]) { layer.width = Math.round(W * dpr); layer.height = Math.round(H * dpr); }
    aim(); mark(); wake();
  }
  addEventListener("resize", size);
  canvas.addEventListener("webglcontextlost", event => event.preventDefault());
  canvas.addEventListener("webglcontextrestored", () => { build(); discs = null; const was = chosen; chosen = glow = null; if (was) api.light(...was); mark(); wake(); });
  build();
  size();
  cam.dist = fit();
  aim();

  // ---- what the panel and buttons call
  const reach = r => r * 2.3 * lens / Math.min(free().w, free().h);
  Object.assign(api, {
    cam, lit: () => glow, redraw: draw, project: p => { aim(); return [...project(p)]; }, tiles: () => shown,
    room() { mark(); wake(); },
    sees(p) { aim(); const [x, y] = project(p), room = free(); return Math.abs(x - mid.x) < room.w / 2 - 20 && Math.abs(y - mid.y) < room.h / 2 - 40; },
    deep(on) { is3 = on; aim(); if (on) cam.z = nearest(mid.x, mid.y, 260)?.p[2] ?? 0; fly(on ? { deep: 1, pitch: .95, yaw: cam.yaw || .35 } : { deep: 0, pitch: 0, yaw: 0 }, 1100); wake(); },
    paint(which) { paint = which; mark(); wake(); },
    year(value) { limit = value; mark(); wake(); },
    detail(value) { fine = 420 - 320 * value; mark(); wake(); },
    home() { fly({ x: meta.left + meta.side / 2, y: meta.top + meta.side / 2, z: 0, dist: fit() }); wake(); },
    /** Lights up a person or a pair. people: [id, name, p, home, count]; links: [index a, index b, n, boost] */
    light(people, links, frameIt) {
      if (glow) { drop(glow.nodes); drop(glow.lines); }
      chosen = [people, links];
      const made = people.map(([id, name, p, home, count]) => { const host = shows.find(show => show.p === id); return { id, name, p, home, count, host, on: 1, boost: 0, born: 0, width: 0, size: host ? showSize(host) : 4 + 1.5 * Math.log2(count || 1) }; });
      const ties = links.map(([a, b, n, boost]) => ({ a: made[a], id: made[b].id, name: made[b].name, p: made[a].p, q: made[b].p, n, boost, home: made[b].host ? made[b].home : made[a].home, born: 0 }));
      made[0].size += 3;
      glow = { people: made, links: ties, nodes: batch(made.map(m => [...m.p, m.size, [...shows[m.home].rgb, 255], m.boost, 0]), NODE), lines: batch(ties.map(l => [...l.p, ...l.q, 1.3 + Math.log2(l.n), [...shows[l.home].rgb, 170], l.boost, 0]), LINE) };
      if (frameIt) {
        const box = made.slice(0, frameIt === "pair" ? 2 : 40), xs = box.map(m => m.p[0]), ys = box.map(m => m.p[1]);
        let r, x, y, z = made[0].p[2];
        if (made[0].host && frameIt !== "pair") { x = made[0].p[0]; y = made[0].p[1]; r = made[0].host.r; }
        else if (frameIt === "pair") { x = (Math.min(...xs) + Math.max(...xs)) / 2; y = (Math.min(...ys) + Math.max(...ys)) / 2; z = (box[0].p[2] + box[1].p[2]) / 2; r = Math.max(22, Math.hypot(xs[1] - xs[0], ys[1] - ys[0]) * .6); }
        else { x = made[0].p[0]; y = made[0].p[1]; r = clamp(Math.hypot(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)) * .5, 26, 170); }
        fly({ x, y, z, dist: clamp(reach(r), ...range()) });
      }
      mark(); wake();
    },
    clear() { if (glow) { drop(glow.nodes); drop(glow.lines); } glow = null; chosen = null; mark(); wake(); },
  });
  return api;
}
