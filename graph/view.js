// The map: camera, squares, drawing and picking. 2D is the same scene as 3D, looked at from straight above with its height flattened.

const FOV = 38 * Math.PI / 180, NIGHT = [9, 11, 16];
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const smooth = (a, b, v) => { const t = clamp((v - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };

const LINEAR = v => v <= .0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - .055;
/** A colour from lightness and two opponent axes, or null when a screen can't show it. */
function colour(light, a, b) {
  const l = (light + .3963377774 * a + .2158037573 * b) ** 3, m = (light - .1055613458 * a - .0638541728 * b) ** 3, s = (light - .0894841775 * a - 1.291485548 * b) ** 3;
  const rgb = [4.0767416621 * l - 3.3077115913 * m + .2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s, -.0041960863 * l - .7034186147 * m + 1.707614701 * s];
  return rgb.some(v => v < -.002 || v > 1.002) ? null : rgb.map(v => Math.round(255 * LINEAR(clamp(v, 0, 1))));
}
const fits = (light, chroma, hue) => { for (let c = chroma; ; c -= .01) { const rgb = colour(light, c * Math.cos(hue), c * Math.sin(hue)); if (rgb || c <= 0) return rgb ?? [128, 128, 128]; } };
/** The colour of a place on the map. Every topic has a stretch of the colour wheel next to its neighbours' stretches, and colours run into each other in between.
 *  So nobody's colour is picked: it comes from where their connections put them, and people close together look alike. */
function painter(areas) {
  const tinted = areas.filter(area => area.hue >= 0).map(area => ({ ...area, turn: area.hue * Math.PI / 180 }));
  return (p, alone, id = 0) => {
    const speck = ((id * 2654435761 >>> 0) % 1000 / 1000 - .5) * .07;      // a little of their own
    if (alone || !tinted.length) return fits(.6 + speck, .018, 4.6);
    let sum = 0, a = 0, b = 0, light = 0;
    for (const { x, y, r, turn } of tinted) {
      const dx = (p[0] - x) / r, dy = (p[1] - y) / r, d = dx * dx + dy * dy, w = 1 / (.03 + d * d * d), h = turn + .34 * clamp(dx, -1, 1);
      sum += w; a += w * Math.cos(h); b += w * Math.sin(h); light += w * (.73 - .085 * clamp(dy, -1, 1));
    }
    return fits(light / sum + speck, .05 + .125 * Math.hypot(a, b) / sum, Math.atan2(b, a));
  };
}

const SHARED = `#version 300 es
precision highp float;
uniform vec3 uCam, uRight, uDown, uFwd; uniform vec2 uHalf, uMid; uniform float uLens, uDeep, uDist, uAlpha, uYear, uPaint, uDpr, uFog, uSize, uLong, uGrow, uTime, uFlow, uBend, uFar, uKeep, uReal;
vec3 eye(vec3 p) { vec3 d = vec3(p.xy, p.z * uDeep) - uCam; return vec3(dot(d, uRight), dot(d, uDown), dot(d, uFwd)); }
vec4 place(vec3 e, vec2 off) { vec2 s = (e.xy * uLens / e.z + off + uMid) / uHalf; return vec4(s.x * e.z, -s.y * e.z, (e.z - uDist * .5) * e.z / (e.z + uDist * 4.), e.z); }
vec3 heat(float b) { if (b <= 0.) return vec3(.36, .39, .45); float t = clamp(log2(b) / 1.8, -1., 1.); vec3 mid = vec3(.46, .48, .53); return t < 0. ? mix(mid, vec3(.22, .56, 1.), -t) : mix(mid, vec3(1., .48, .16), t); }
float kept(float rank) { return uKeep > 0. ? 1. - smoothstep(uKeep * .8, uKeep, rank) : 1.; }
float fog(float z) { return uFog * smoothstep(uDist * 1.05, uDist * 3.2, z); }
`;
const NODE_V = SHARED + `
layout(location=0) in vec2 corner; layout(location=1) in vec3 pos; layout(location=2) in float size; layout(location=3) in vec4 tint; layout(location=4) in float boost; layout(location=5) in float born; layout(location=6) in float rank;
out vec2 vAt; out vec3 vCol; out float vPx, vA;
void main() {
  vec3 e = eye(pos); float on = kept(rank), px = uReal > 0. ? size * uLens / uDpr / e.z : on * size * uSize * uGrow * mix(1., pow(clamp(size / 36., .05, 1.), 1.9), uFar) * clamp(uDist / e.z, .3, 3.2);
  vPx = px; vAt = corner * (px + 1.5); vCol = mix(tint.rgb, heat(boost), uPaint); vA = uAlpha * on * (1. - .85 * fog(e.z));
  gl_Position = (e.z < uDist * .02 || born > uYear || on < .01) ? vec4(2., 2., 2., 1.) : place(e, vAt * uDpr);
  gl_Position.z -= .007 * gl_Position.w;               // people sit in front of the lines that end on them
}`;
const NODE_F = `#version 300 es
precision highp float; in vec2 vAt; in vec3 vCol; in float vPx, vA; uniform float uSoft; out vec4 outCol;
void main() {
  float d = length(vAt);
  if (uSoft > 1.5) { float t = max(0., 1. - d / vPx), a = t * t * (3. - 2. * t) * .2 + smoothstep(1.4, 0., abs(d - vPx * .985)) * .1; outCol = vec4(vCol * a * vA, 0.); return; }   // a show's glow
  if (uSoft > .5) { float t = max(0., 1. - d / vPx), a = t * t * t * .5; outCol = vec4(vCol * a * vA, 0.); return; }                                 // the light around a person
  float a = smoothstep(vPx + .7, vPx - .7, d); if (a * vA < .02) discard;
  vec3 c = mix(vCol, vec3(1.), .28 * smoothstep(vPx, 0., length(vAt + vPx * .3))) * mix(1., .86, smoothstep(vPx * .4, vPx, d));
  outCol = vec4(c * a * vA, a * vA);
}`;
const BEND = .11, STEPS = 12;
const LINE_V = SHARED + `
layout(location=0) in vec2 corner; layout(location=1) in vec3 a; layout(location=2) in vec3 b; layout(location=3) in float width; layout(location=4) in vec4 tint; layout(location=5) in vec4 tint2; layout(location=6) in float boost; layout(location=7) in float born; layout(location=8) in float rank;
out vec4 vCol; out float vSide, vW, vT; flat out float vLen, vSeed;
vec3 curve(float t) { vec2 d = b.xy - a.xy; vec3 c = vec3((a.xy + b.xy) * .5 + vec2(-d.y, d.x) * uBend, (a.z + b.z) * .5); return mix(mix(a, c, t), mix(c, b, t), t); }
void main() {
  float near = uDist * .04, on = kept(rank); vec3 p = eye(a), q = eye(b), e = eye(curve(corner.x)), f = eye(curve(corner.x + .02));
  if (p.z < near || q.z < near || e.z < near || f.z < near || born > uYear || on < .01) { gl_Position = vec4(2., 2., 2., 1.); return; }
  vec2 dir = f.xy / f.z - e.xy / e.z; float len = length(dir); dir = len > 1e-7 ? dir / len : vec2(1., 0.);
  vSeed = fract(sin(dot(a.xy + b.yx, vec2(12.9898, 78.233))) * 43758.5453);
  vLen = distance(p.xy / p.z, q.xy / q.z) * uLens / uDpr; vT = corner.x; vW = width * .5; vSide = corner.y * (vW + 1.);
  float strong = uPaint > .5 && boost > 0. ? .4 + .8 * min(1., abs(log2(boost)) / 1.3) : 1.;
  vCol = vec4(mix(mix(tint.rgb, tint2.rgb, smoothstep(.1, .9, corner.x)), heat(boost), uPaint), tint.a * strong * on * uAlpha * (1. - .9 * fog(e.z)));
  gl_Position = place(e, vec2(-dir.y, dir.x) * vSide * uDpr);
}`;
const LINE_F = `#version 300 es
precision highp float; in vec4 vCol; in float vSide, vW, vT; flat in float vLen, vSeed; uniform float uLong, uTime, uFlow; out vec4 outCol;
void main() { float end = min(vT, 1. - vT) * vLen, a = vCol.a * mix(1., mix(.1, 1., exp(-end / 150.)), uLong * smoothstep(260., 620., vLen)) * smoothstep(vW + .75, vW - .5, abs(vSide)); float edge = smoothstep(vW + .75, vW - .5, abs(vSide));
  if (uFlow > 0. && vSeed < uFlow && vLen > 30.) {          // a spark running along the line
    float at = fract(uTime * (.05 + 70. / (vLen + 260.)) + vSeed * 17.), behind = (at - vT) * vLen;
    a += edge * vCol.a * 3.2 * (behind > 0. ? exp(-behind / 34.) : exp(behind / 3.)) * smoothstep(0., .08, at) * smoothstep(1., .92, at);
  }
  if (a < .003) discard; outCol = vec4(vCol.rgb * a, min(1., a) * .35); }`;

const FULL_V = `#version 300 es
layout(location=0) in vec2 corner; out vec2 uv; void main() { uv = corner * .5 + .5; gl_Position = vec4(corner, 0., 1.); }`;
const SHRINK_F = `#version 300 es
precision highp float; in vec2 uv; uniform sampler2D uMap; uniform vec2 uStep; uniform float uCut; out vec4 outCol;
void main() {
  vec3 c = texture(uMap, uv).rgb * 4.; for (int i = 0; i < 4; i++) c += texture(uMap, uv + uStep * vec2(i < 2 ? -1. : 1., i % 2 == 0 ? -1. : 1.)).rgb;
  c /= 8.; float top = max(c.r, max(c.g, c.b)); outCol = vec4(c * smoothstep(uCut, uCut + .35, top + step(uCut, 0.)), 1.);
}`;
const GROW_F = `#version 300 es
precision highp float; in vec2 uv; uniform sampler2D uMap; uniform vec2 uStep; uniform float uGain; out vec4 outCol;
void main() {
  vec3 c = vec3(0.);
  c += texture(uMap, uv + uStep * vec2(-2., 0.)).rgb + texture(uMap, uv + uStep * vec2(2., 0.)).rgb + texture(uMap, uv + uStep * vec2(0., -2.)).rgb + texture(uMap, uv + uStep * vec2(0., 2.)).rgb;
  c += 2. * (texture(uMap, uv + uStep).rgb + texture(uMap, uv - uStep).rgb + texture(uMap, uv + uStep * vec2(1., -1.)).rgb + texture(uMap, uv + uStep * vec2(-1., 1.)).rgb);
  outCol = vec4(c / 12. * uGain, 0.);
}`;
const FINAL_F = `#version 300 es
precision highp float; in vec2 uv; uniform sampler2D uMap, uBloom; uniform float uGain, uDeep; out vec4 outCol;
void main() {
  vec2 q = uv - .5; vec3 c = texture(uMap, uv).rgb + texture(uBloom, uv).rgb * uGain;
  float top = max(c.r, max(c.g, c.b)); if (top > .75) c *= (.75 + .3 * (1. - exp((.75 - top) / .5))) / top;      // too bright keeps its colour instead of burning white
  c *= 1. - (.25 + .3 * uDeep) * smoothstep(.35, .95, length(q) * 1.25);
  float grain = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) - .5;   // hides banding in the dark
  outCol = vec4(c + grain / 160., 1.);
}`;

export function view({ meta, square, gl: canvas, names, tip, status }) {
  const gl = canvas.getContext("webgl2", { antialias: true, alpha: false, powerPreference: "high-performance" });
  if (!gl) throw new Error("WebGL 2 is off");
  const pen = names.getContext("2d");
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  const areas = (meta.areas ?? []).map((area, i) => ({ ...area, i })), paintAt = painter(areas), lone = areas.findIndex(area => area.hue < 0);
  const shows = meta.shows.map((show, i) => ({ ...show, i, rgb: paintAt(show.at, show.area === lone, show.p) }));
  for (const area of areas) area.rgb = area.hue < 0 ? [150, 156, 168] : paintAt([area.x, area.y], false);
  const rings_ = new Set(shows.filter(show => show.fight).map(show => show.p));      // promotions aren't people: they hold their fighters together but aren't drawn
  const hostOf = new Map(shows.map(show => [show.p, show])), tone = (p, home, id) => paintAt(p, shows[home].area === lone, id);
  const api = { onPick: () => {}, shows, areas };

  // ---- programs and buffers
  let nodes, lines, shrink, widen, final, stars, rings, target = null, clock = 0, orbit = true, quad, strip, plain, tiles = new Map(), roads, glow = null, cells = null, ringKey = "", wash;
  let keep = 400, goal = 400, ease = 1, more = 1, share = 1;      // how many shows are up, how many we're heading for, how hard this computer finds it, the slider, and the part of the lines that's drawn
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
  // Each batch is one buffer: nodes are 8 numbers, lines 12, and the last one is a rank. A colour is packed into the space of one number.
  function batch(rows, shape) {
    const step = shape.reduce((sum, n) => sum + n, 0), data = new Float32Array(rows.length * step), bytes = new Uint8Array(data.buffer), line = shape === LINE, paints = line ? [7, 8] : [4];
    rows.forEach((row, i) => row.forEach((value, k) => { if (paints.includes(k)) bytes.set(value, (i * step + k) * 4); else data[i * step + k] = value; }));
    const vao = gl.createVertexArray(), buffer = gl.createBuffer();
    gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, line ? strip : quad);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
    let offset = 0;
    shape.forEach((n, i) => {
      gl.enableVertexAttribArray(i + 1);
      if (paints.includes(offset)) gl.vertexAttribPointer(i + 1, 4, gl.UNSIGNED_BYTE, true, step * 4, offset * 4);
      else gl.vertexAttribPointer(i + 1, n, gl.FLOAT, false, step * 4, offset * 4);
      gl.vertexAttribDivisor(i + 1, 1);
      offset += n;
    });
    gl.bindVertexArray(null);
    return { vao, buffer, count: rows.length, corners: line ? STEPS * 2 + 2 : 4 };
  }
  const NODE = [3, 1, 1, 1, 1, 1], LINE = [3, 3, 1, 1, 1, 1, 1, 1];
  const drop = made => { if (made) { gl.deleteVertexArray(made.vao); gl.deleteBuffer(made.buffer); } };
  // Who goes first when there isn't room for every show. Each topic gets its share of the dots, biggest shows first, and small topics get a few extra, so the map keeps its shape with any number of them.
  {
    const turn = areas.map(() => 0), many = areas.map(() => 0);
    for (const show of shows) if (show.p >= 0) many[show.area] = (many[show.area] ?? 0) + 1;
    shows.filter(show => show.p >= 0).sort((a, b) => a.p - b.p).map(show => { const i = turn[show.area] = (turn[show.area] ?? 0) + 1; return [i / (many[show.area] || 1) ** .8 - (show.fight ? 9 : 0), show]; }).sort((a, b) => a[0] - b[0] || a[1].p - b[1].p).forEach(([, show], i) => { show.rank = i; });
  }
  const ranked = shows.filter(show => show.p >= 0 && !show.fight).sort((a, b) => a.rank - b.rank), rankOf = new Map(shows.filter(show => show.p >= 0).map(show => [show.p, show.rank]));
  const below = (list, top) => { let a = 0, b = list.length; while (a < b) { const m = a + b >> 1; if (list[m].rank < top) a = m + 1; else b = m; } return a; };      // how many of a sorted list are under a rank
  const showSize = show => 11 + 2.7 * Math.sqrt(Math.sqrt(show.people + 1));
  const labels = [...areas].filter(area => area.name).sort((a, b) => (b.hue >= 0) - (a.hue >= 0) || b.n - a.n);
  const shade = new Map();
  const vast = Math.max(1, meta.w / 72000);                  // a bigger map is seen from closer in, relative to its size
  let away = 0;                                              // how far out we are, 0 to 1, on a map with hundreds of shows: the small ones shrink to points and the big ones stand out
  const radius = (size, deep) => size * grow * (1 + away * (clamp(size / 36, .05, 1) ** 1.9 - 1)) * clamp(dist / deep, .3, 3.2);
  const crowd = clamp(Math.sqrt(34 / shows.length), .42, 1);      // 1 with a few dozen shows, less with hundreds: smaller dots and fewer lines from far out
  const roadList = (() => {                                 // each show's strongest ties, so far out it's a map and not a hairball
    const by = new Map(shows.map(show => [show.p, show])), count = new Map(), out = [], top = crowd < .6 ? 1 : 3;
    for (const [a, b, shared, together] of meta.roads.map(r => [r, (r[2] + 3 * r[3]) / (crowd < 1 ? Math.sqrt((by.get(r[0])?.guests + 9) * (by.get(r[1])?.guests + 9)) : 1)]).sort((x, y) => y[1] - x[1]).map(x => x[0])) {
      const x = by.get(a), y = by.get(b);
      if (!x || !y || x.fight || y.fight || (count.get(a) ?? 0) >= top && (count.get(b) ?? 0) >= top) continue;
      count.set(a, (count.get(a) ?? 0) + 1); count.set(b, (count.get(b) ?? 0) + 1);
      out.push({ road: true, a: x, b: y, p: x.at, q: y.at, shared, together, rank: Math.max(x.rank, y.rank) });
    }
    return out.sort((x, y) => x.rank - y.rank);
  })();
  function build() {
    nodes = program(NODE_V, NODE_F); lines = program(LINE_V, LINE_F);
    shrink = program(FULL_V, SHRINK_F); widen = program(FULL_V, GROW_F); final = program(FULL_V, FINAL_F); target = null;
    quad = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, quad);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    plain = gl.createVertexArray();
    gl.bindVertexArray(plain);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    gl.bindVertexArray(null);
    strip = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, strip);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(Array.from({ length: STEPS + 1 }, (_, i) => [i / STEPS, -1, i / STEPS, 1]).flat()), gl.STATIC_DRAW);
    const most = Math.max(...roadList.map(road => road.shared + 3 * road.together), 1);
    roads = batch(roadList.map(r => [...r.p, ...r.q, (1 + 3.4 * Math.sqrt((r.shared + 3 * r.together) / most)) * (crowd < 1 ? .62 : 1), [...r.a.rgb, 120], [...r.b.rgb, 0], 0, 0, r.rank]), LINE);
    tiles = new Map(); cells = null; ringKey = ""; rings = null;
    wash = batch(areas.filter(area => area.hue >= 0).map(area => [area.x, area.y, 0, area.r * 1.25, [...area.rgb, 255], 0, 0]), NODE);
    let seed = 7;
    const chance = () => (seed = seed * 16807 % 2147483647) / 2147483647, middle = [meta.left + meta.side / 2, meta.top + meta.side / 2];
    stars = batch(Array.from({ length: 1400 }, () => {
      const up = chance() * 2 - 1, turn = chance() * 6.283, far = meta.side * (1.7 + 1.6 * chance()), flat = Math.sqrt(1 - up * up), light = 90 + 150 * chance() ** 3;
      return [middle[0] + far * flat * Math.cos(turn), middle[1] + far * flat * Math.sin(turn), far * up, 2 + 4 * chance() ** 6, [light * .86, light * .92, light, 255], 0, 0];
    }), NODE);
  }
  /** Circles around the shows in the middle of the 3D view. Only a few dozen, made again when those change. */
  function circle() {
    const some = ranked.filter(s => s.rank < keep && s.seen).sort((a, b) => a.off - b.off).slice(0, 36).sort((a, b) => a.p - b.p), key = some.map(s => s.p).join();
    if (key === ringKey) return;
    ringKey = key; drop(rings);
    rings = batch(some.flatMap(s => { const n = s.p; return [0, 1, 2].flatMap(ring => {      // three tilted circles, like a gyroscope
      const tilt = [.2, 1.25, 2.2][ring] + n, lean = [.35, 1.15, 1.35][ring], R = s.r * 1.1, around = 72;
      const at = i => { const t = i / around * 6.2832, x = Math.cos(t) * R, y = Math.sin(t) * R; return [s.at[0] + x * Math.cos(tilt) - y * Math.cos(lean) * Math.sin(tilt), s.at[1] + x * Math.sin(tilt) + y * Math.cos(lean) * Math.cos(tilt), s.at[2] + y * Math.sin(lean)]; };
      return Array.from({ length: around }, (_, i) => [...at(i), ...at(i + 1), 1.1, [...s.rgb, ring ? 34 : 80], [...s.rgb, 0], 0, 0]);
    }); }), LINE);
  }
  // The picture is drawn off screen, its bright parts are shrunk, blurred and added back, and that goes on the page.
  function surface(w, h, multi) {
    const float = !!gl.getExtension("EXT_color_buffer_float") && !!gl.getExtension("OES_texture_float_linear"), kind = float ? gl.RGBA16F : gl.RGBA8, frame = gl.createFramebuffer(), map = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, map);
    gl.texStorage2D(gl.TEXTURE_2D, 1, kind, w, h);
    for (const [name, value] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, name, value);
    gl.bindFramebuffer(gl.FRAMEBUFFER, frame);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, map, 0);
    const made = { frame, map, w, h, buffers: [] };
    if (multi) {
      made.sharp = gl.createFramebuffer();
      gl.bindFramebuffer(gl.FRAMEBUFFER, made.sharp);
      const samples = Math.min(4, ...(gl.getInternalformatParameter(gl.RENDERBUFFER, kind, gl.SAMPLES) ?? [0]).slice(0, 1));
      for (const [format, slot] of [[kind, gl.COLOR_ATTACHMENT0], [gl.DEPTH_COMPONENT24, gl.DEPTH_ATTACHMENT]]) {
        const buffer = gl.createRenderbuffer();
        gl.bindRenderbuffer(gl.RENDERBUFFER, buffer);
        gl.renderbufferStorageMultisample(gl.RENDERBUFFER, samples, format, w, h);
        gl.framebufferRenderbuffer(gl.FRAMEBUFFER, slot, gl.RENDERBUFFER, buffer);
        made.buffers.push(buffer);
      }
    }
    return made;
  }
  function targets() {
    if (target?.[0].w === canvas.width && target[0].h === canvas.height) return;
    for (const old of target ?? []) { gl.deleteFramebuffer(old.frame); gl.deleteTexture(old.map); if (old.sharp) gl.deleteFramebuffer(old.sharp); old.buffers.forEach(b => gl.deleteRenderbuffer(b)); }
    target = [surface(canvas.width, canvas.height, true)];
    for (let i = 1; i <= 5; i++) target.push(surface(Math.max(2, canvas.width >> i), Math.max(2, canvas.height >> i)));
  }
  function finish() {
    const [main] = target;
    gl.disable(gl.DEPTH_TEST);
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, main.sharp);
    gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, main.frame);
    gl.blitFramebuffer(0, 0, main.w, main.h, 0, 0, main.w, main.h, gl.COLOR_BUFFER_BIT, gl.NEAREST);
    gl.invalidateFramebuffer(gl.READ_FRAMEBUFFER, [gl.COLOR_ATTACHMENT0, gl.DEPTH_ATTACHMENT]);
    gl.bindVertexArray(plain);
    const pass = (kind, from, to, set) => {
      gl.useProgram(kind.made);
      gl.bindFramebuffer(gl.FRAMEBUFFER, to?.frame ?? null);
      gl.viewport(0, 0, to?.w ?? canvas.width, to?.h ?? canvas.height);
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, from.map);
      gl.uniform1i(kind.at.uMap, 0);
      set(kind.at);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    };
    gl.disable(gl.BLEND);
    for (let i = 1; i < target.length; i++) pass(shrink, target[i - 1], target[i], at => { gl.uniform2f(at.uStep, 1 / target[i - 1].w, 1 / target[i - 1].h); gl.uniform1f(at.uCut, i === 1 ? .35 : 0); });
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    for (let i = target.length - 1; i > 1; i--) pass(widen, target[i], target[i - 1], at => { gl.uniform2f(at.uStep, .5 / target[i].w, .5 / target[i].h); gl.uniform1f(at.uGain, .85); });
    gl.disable(gl.BLEND);
    pass(final, main, null, at => {
      gl.activeTexture(gl.TEXTURE1);
      gl.bindTexture(gl.TEXTURE_2D, target[1].map);
      gl.uniform1i(at.uBloom, 1);
      gl.uniform1f(at.uGain, .2 - .05 * cam.deep);
      gl.uniform1f(at.uDeep, cam.deep);
    });
    gl.bindVertexArray(null);
  }

  // ---- camera
  const cam = { x: meta.left + meta.side / 2, y: meta.top + meta.side / 2, z: 0, dist: meta.side * 1.6, yaw: 0, pitch: 0, deep: 0 };
  let W = 1, H = 1, dpr = 1, lens = 1, flatLens = 1, dist = 1, eye, right, down, fwd, is3 = false, paint = 0, limit = meta.years[1], fine = 260, dirty = true, chosen = null, flight = null, grow = 1;
  function aim() {
    const c = Math.cos(cam.yaw), s = Math.sin(cam.yaw), cp = Math.cos(cam.pitch), sp = Math.sin(cam.pitch);
    right = [c, s, 0]; down = [-s * cp, c * cp, sp]; fwd = [s * sp, -c * sp, cp];
        const wide = 1 - .42 * cam.deep;                       // a wider lens from closer in, so 3D has real depth and the middle keeps its size
    flatLens = H / 2 / Math.tan(FOV / 2); lens = flatLens * wide; dist = cam.dist * wide;
    eye = [cam.x - fwd[0] * dist, cam.y - fwd[1] * dist, cam.z * cam.deep - fwd[2] * dist];
  }
  const free = () => {                                      // the part of the window the side panel doesn't cover
    const folded = document.body.classList.contains("folded"), phone = innerWidth <= 860;
    if (phone) return folded ? { x: 0, y: -14, w: W, h: H - 70 } : { x: 0, y: -H * .23, w: W, h: H * .54 };
    const left = folded ? 0 : 392, desk = document.body.classList.contains("desk-on") && innerWidth > 1180 ? 392 : 0;
    return { x: (left - desk) / 2, y: desk ? -40 : -14, w: W - left - desk, h: H - (desk ? 124 : 70) };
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
    return t > 0 && t < dist * 6 ? [eye[0] + ray[0] * t, eye[1] + ray[1] * t] : null;
  }
  const fit = () => { const room = free(); return Math.max((meta.w + 60) / room.w, (meta.h + 60) / room.h) * (crowd < .6 ? 1.07 : 1) * (H / 2 / Math.tan(FOV / 2)); };
  const range = () => [22, fit() * 1.25];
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
    const k = dist / lens, tilt = 1 / Math.max(.35, Math.abs(Math.cos(cam.pitch))) * (Math.cos(cam.pitch) < 0 ? -1 : 1), c = Math.cos(cam.yaw), s = Math.sin(cam.yaw);
    cam.x -= (dx * c - dy * tilt * s) * k; cam.y -= (dx * s + dy * tilt * c) * k;
    hold(); touch();
  }
  function turn(dx, dy) { flight = null; cam.yaw += dx * .006; cam.pitch = clamp(cam.pitch - dy * .006, -1.45, 1.45); touch(); }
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
      if (rings_.has(id)) continue;
      const host = hostOf.get(id);
      const person = { id, rank: host ? rankOf.get(id) : 0, name: label, p: [x, y, z], home, count, on, boost, born, host, size: host ? showSize(host) : 2.6 + 1.5 * Math.log2(count) + 1.1 * Math.min(6, on - 1), width: 0 };
      people.push(person);
      for (let i = 0; i < ties.length; i += 8) if (!rings_.has(ties[i])) links.push({ a: person, id: ties[i], p: person.p, q: [ties[i + 1], ties[i + 2], ties[i + 3]], n: ties[i + 4], boost: ties[i + 5], home: ties[i + 6], born: ties[i + 7] });
    }
    if (name === "0_0_0") { split(people, links); return { name, kids, heights, people: [], links: [], used: stamp, alpha: 0 }; }
    links.sort((a, b) => b.n - a.n);
    return {
      name, kids, heights, people, links, used: stamp, alpha: 0,
      nodes: batch(people.map(p => [...p.p, p.size, [...tone(p.p, p.home, p.id), 255], p.boost, p.born]), NODE),
      lines: batch(links.map(l => [...l.p, ...l.q, .8 + .75 * Math.log2(l.n), [...tone(l.p, l.a.home, l.a.id), Math.min(170, 54 + 32 * Math.log2(l.n))], [...tone(l.q, l.home, l.id), 0], l.boost, l.born]), LINE),
    };
  }
  /** Every show, in a grid of cells, best ranked first. A line between two shows belongs to the lower ranked of them, so it comes up with the second of its ends. */
  function split(people, links) {
    const by = new Map(), ACROSS = 12, size = meta.side / ACROSS, cell = p => { const x = clamp(Math.floor((p[0] - meta.left) / size), 0, ACROSS - 1), y = clamp(Math.floor((p[1] - meta.top) / size), 0, ACROSS - 1), k = y * ACROSS + x; if (!by.has(k)) by.set(k, { people: [], links: [], low: 0, high: 0, x: meta.left + (x + .5) * size, y: meta.top + (y + .5) * size }); return by.get(k); };
    const order = (a, b) => a.rank - b.rank;
    for (const person of people) { const c = cell(person.p); c.people.push(person); c.low = Math.min(c.low, person.p[2]); c.high = Math.max(c.high, person.p[2]); }
    for (const link of links) { const other = rankOf.get(link.id) ?? 0, late = other > link.a.rank; link.rank = late ? other : link.a.rank; cell(late ? link.q : link.p).links.push(link); }
    for (const c of cells ?? []) { drop(c.nodes); drop(c.lines); drop(c.discs); }
    cells = [...by.values()].map(c => {
      c.people.sort(order); c.links.sort(order);
      return { ...c, name: "cell", alpha: 1, reach: size * .71,
        nodes: batch(c.people.map(p => [...p.p, p.size, [...tone(p.p, p.home, p.id), 255], p.boost, p.born, p.rank]), NODE),
        discs: batch(c.people.map(p => [...p.p, p.host.r * 1.12, [...p.host.rgb, 255], 0, 0, p.rank]), NODE),
        lines: batch(c.links.map(l => [...l.p, ...l.q, .8 + .75 * Math.log2(l.n), [...tone(l.p, l.a.home, l.a.id), Math.min(170, 54 + 32 * Math.log2(l.n))], [...tone(l.q, l.home, l.id), 0], l.boost, l.born, l.rank]), LINE) };
    });
  }
  /** How many shows to draw: as many as the screen can hold where you're looking. Zoomed out that's a few hundred of the biggest, and the rest come in as you get closer. */
  function crowdFor() {
    const close = 1 - smooth(.12, .9, cam.dist / fit()), room = clamp(W * H / 1.75e6, .3, 1.6), most = Math.round((1250 + 50 * close) * room * more * ease);
    let n = 0, top = ranked.length + 1;
    for (const show of ranked) {
      const [x, y, deep] = project(show.at);
      show.seen = deep > dist * .05 && x > -40 && x < W + 40 && y > -40 && y < H + 40;
      show.off = Math.hypot(x - mid.x, y - mid.y);
      if (show.seen && ++n === most) top = show.rank + 1;
    }
    goal = n <= most ? shows.length * 1.3 : top * 1.1;
    const next = still.matches || Math.abs(goal - keep) < 3 ? goal : Math.exp(Math.log(keep) + (Math.log(goal) - Math.log(keep)) * .22);
    if (next !== keep) { keep = next; dirty = true; }
  }
  function want(name) {
    if (tiles.has(name) || asked >= 10 || (retry.get(name) ?? 0) > stamp) return;
    asked++;
    tiles.set(name, null);
    square(name).then(raw => { tiles.set(name, make(name, raw)); }, () => { tiles.delete(name); retry.set(name, stamp + 240); }).finally(() => { asked--; touch(); });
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
        const near = Math.max(depth - Math.min(r, side) * .5 * cam.deep, dist * .3), px = side * lens / near;
        if (px < fine) continue;
        const sx = cx * right[0] + cy * right[1] + cz * right[2], sy = cx * down[0] + cy * down[1] + cz * down[2];
        if (sides.some(([ax, ay, az]) => sx * ax + sy * ay + depth * az < -r)) continue;
        line.push({ d: at.d + 1, x, y, low, high, px });
      }
    }
    api.asked = shown.length;
    if (shown.length > 220) shown = shown.map((t, i) => [t, i]).sort((a, b) => b[0].alpha - a[0].alpha || a[0].name.length - b[0].name.length || (a[0].name < b[0].name ? -1 : 1)).slice(0, 220).map(x => x[0]);      // same ones every time, or squares would blink
    crowdFor();
    const root = shown.findIndex(tile => tile.name === "0_0_0");
    if (root >= 0) shown.splice(root, 1, ...(cells ?? []).filter(c => {
      const cx = c.x - eye[0], cy = c.y - eye[1], cz = (c.low + c.high) / 2 * cam.deep - eye[2], R = Math.hypot(c.reach, (c.high - c.low) / 2 * cam.deep) + 400, depth = cx * fwd[0] + cy * fwd[1] + cz * fwd[2];
      if (depth < -R) return false;
      const sx = cx * right[0] + cy * right[1] + cz * right[2], sy = cx * down[0] + cy * down[1] + cz * down[2];
      return !sides.some(([ax, ay, az]) => sx * ax + sy * ay + depth * az < -R);
    }));
    let lines_ = 0;
    for (const tile of shown) { tile.up = tile.name === "cell" ? below(tile.people, keep) : tile.people.length; tile.ties = tile.name === "cell" ? below(tile.links, keep) : tile.links.length; lines_ += tile.ties; }
    share = Math.min(1, (2200 + 2600 * (1 - smooth(.05, .5, cam.dist / fit()))) * more * ease / Math.max(1, lines_));
    for (const tile of shown) tile.ties = Math.ceil(tile.ties * share);
    missing.sort((a, b) => b[0] - a[0]);
    for (const [, name] of missing) want(name);
    if (tiles.size > 420) {                                  // let go of squares nobody has looked at for the longest
      const old = [...tiles].filter(([, t]) => t && t.used < stamp - 30).sort((a, b) => a[1].used - b[1].used).slice(0, tiles.size - 340);
      for (const [name, tile] of old) { drop(tile.nodes); drop(tile.lines); tiles.delete(name); }
    }
  }

  // ---- drawing
  let coarse = false, sharp = false, fineness = 1;           // on a computer that can't keep up, the picture is drawn a little coarser while it moves and sharp again when it stops
  function draw() {
    coarse = coarse ? ease < .7 : ease < .45;
    fineness = dpr * (coarse && !sharp ? .7 : 1);
    const wide = Math.round(W * fineness), high = Math.round(H * fineness);
    if (canvas.width !== wide || canvas.height !== high) { canvas.width = wide; canvas.height = high; }
    aim();
    const room = free();
    mid.x = W / 2 + room.x; mid.y = H / 2 + room.y;
    choose();
    targets();
    gl.bindFramebuffer(gl.FRAMEBUFFER, target[0].sharp);
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.clearColor(NIGHT[0] / 255, NIGHT[1] / 255, NIGHT[2] / 255, 1);
    gl.depthMask(true);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    const far = smooth(.34, .75, cam.dist / fit()), quiet = chosen ? .1 : 1;
    grow = (1 - .42 * far) * (W < 700 ? .72 : 1); away = crowd < .6 ? smooth(.03, .34, cam.dist / fit() * vast) : 0;
    const use = kind => {
      gl.useProgram(kind.made);
      const at = kind.at;
      gl.uniform3fv(at.uCam, eye); gl.uniform3fv(at.uRight, right); gl.uniform3fv(at.uDown, down); gl.uniform3fv(at.uFwd, fwd);
      gl.uniform2f(at.uHalf, canvas.width / 2, canvas.height / 2);
      gl.uniform1f(at.uLens, lens * fineness); gl.uniform1f(at.uDeep, cam.deep); gl.uniform1f(at.uDist, dist); gl.uniform1f(at.uYear, limit); gl.uniform1f(at.uPaint, paint); gl.uniform1f(at.uDpr, fineness); gl.uniform1f(at.uFog, cam.deep);
      gl.uniform2f(at.uMid, room.x * fineness, room.y * fineness);
      gl.uniform1f(at.uAlpha, 1); gl.uniform1f(at.uSize, grow); gl.uniform1f(at.uGrow, 1); gl.uniform1f(at.uLong, 1); gl.uniform1f(at.uTime, clock); gl.uniform1f(at.uFlow, 0); gl.uniform1f(at.uBend, BEND); gl.uniform1f(at.uFar, away); gl.uniform1f(at.uKeep, keep); gl.uniform1f(at.uReal, 0);
      return at;
    };
    const put = (made, at, alpha, count = made?.count) => { if (!count || alpha < .01) return; gl.uniform1f(at.uAlpha, alpha); gl.bindVertexArray(made.vao); gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, made.corners, count); };

    if (cam.deep > .02) { const at = use(nodes); gl.disable(gl.DEPTH_TEST); gl.uniform1f(at.uFog, 0); gl.uniform1f(at.uPaint, 0); gl.uniform1f(at.uSize, 1); gl.uniform1f(at.uFar, 0); put(stars, at, cam.deep); }
    // each show's glow, then the light around people, both added on top of the dark
    let at = use(nodes);
    gl.disable(gl.DEPTH_TEST);
    gl.uniform1f(at.uPaint, 0); gl.uniform1f(at.uReal, 1);
    gl.uniform1f(at.uSoft, 1); put(wash, at, (chosen ? .15 : .6) * far * (1 - cam.deep));       // a wash of colour where a topic is, so it holds together with fewer dots
    gl.uniform1f(at.uSoft, 2);
    for (const tile of shown) if (tile.discs) put(tile.discs, at, chosen ? .4 : .55 + .45 * far, tile.up);
    const halos = () => {
      const at = use(nodes);
      gl.uniform1f(at.uSoft, 1);
      gl.uniform1f(at.uGrow, 3.4);
      for (const tile of shown) put(tile.nodes, at, tile.alpha * (chosen ? .12 : (.8 - .35 * cam.deep) * (1 - .35 * away)), tile.up);
      if (glow) put(glow.nodes, at, .9 * clamp(260 / glow.links.length, .06, 1));
    };

    const linesAll = () => {
      const at = use(lines);
      gl.uniform1f(at.uLong, 0);
      if (cam.deep > .02) { gl.uniform1f(at.uPaint, 0); gl.uniform1f(at.uBend, 0); circle(); put(rings, at, cam.deep * (chosen ? .35 : 1)); gl.uniform1f(at.uBend, BEND); gl.uniform1f(at.uPaint, paint); }
      gl.uniform1f(at.uFlow, still.matches ? 0 : 1); put(roads, at, far * quiet * (1 - .55 * away) * (limit < meta.years[1] ? .35 : 1), below(roadList, keep)); gl.uniform1f(at.uLong, 1);
      gl.uniform1f(at.uFlow, still.matches ? 0 : .3 * cam.deep);
      for (const tile of shown) put(tile.lines, at, tile.alpha * quiet * (1 - .72 * away * (1 - far)) * (1 - (.72 + .22 * (crowd < 1)) * far) * (1 - .4 * cam.deep), tile.ties);
      if (glow) { gl.disable(gl.DEPTH_TEST); gl.uniform1f(at.uFlow, still.matches ? 0 : glow.links.length > 60 ? .25 : 1); gl.uniform1f(at.uLong, glow.links.length > 40 ? .6 : 0); put(glow.lines, at, 1); }
    };
    const nodesAll = () => {
      const at = use(nodes);
      gl.uniform1f(at.uSoft, 0);
      for (let i = shown.length - 1; i >= 0; i--) {
        const alpha = shown[i].alpha * (chosen ? .22 : 1);
        gl.depthMask(alpha > .6);                            // faint people don't hide the lines behind them
        put(shown[i].nodes, at, alpha, shown[i].up);
      }
      gl.depthMask(true);
      if (glow) put(glow.nodes, at, 1);
    };
    if (cam.deep > .02) {
      gl.enable(gl.DEPTH_TEST);
      gl.depthFunc(gl.LEQUAL);
      gl.depthMask(false);
      halos();
      gl.depthMask(true);
      gl.enable(gl.DEPTH_TEST);
      nodesAll();
      gl.depthMask(false);
      linesAll();
      gl.depthMask(true);
      if (glow) { gl.disable(gl.DEPTH_TEST); const at = use(nodes); put(glow.nodes, at, 1); }
    } else { linesAll(); halos(); nodesAll(); }
    gl.bindVertexArray(null);
    finish();
    label(far);
    const seen = shown.reduce((sum, tile) => sum + (tile.alpha > .05 ? tile.up : 0), 0);
    status.textContent = `Drawing ${seen.toLocaleString("en-CA")} of ${meta.people.toLocaleString("en-CA")} people`;
    api.stats = { seen, squares: shown.length, kept: tiles.size, links: shown.reduce((sum, tile) => sum + tile.ties, 0), keep: Math.round(keep), ease };
  }

  // ---- names, drawn over the map, most important first, skipping any that would overlap
  const named = Object.assign(new Map(), { last: 0, rest: new Map(), timer: 0 });          // names that are up, and how far they've faded in
  function label(far) {
    pen.setTransform(dpr, 0, 0, dpr, 0, 0);
    pen.clearRect(0, 0, W, H);
    pen.lineJoin = "round";
    pen.textBaseline = "middle";
    const now = performance.now(), step = still.matches ? 1 : clamp((now - named.last) / 170, .05, 1), took = [], seen = new Set();
    named.last = now;
    const list = [];
    for (const tile of shown) if (tile.alpha > .45) for (let i = 0; i < tile.up; i++) { const person = tile.people[i]; if (person.born <= limit && person.rank < keep * .9) list.push([person, tile.alpha]); }
    list.sort((a, b) => a[0].id - b[0].id);
    const near = 1 - smooth(.4, .56, cam.dist / fit());      // from far out there are only topics; people's names come in as you get closer
    const special = glow ? glow.people.slice(0, 40) : [];
    const pass = [...special.map(p => [p, 1, true]), ...(near > .02 ? list.map(([p, a]) => [p, (chosen ? a * .3 : a) * near, false]) : [])].filter(([p]) => !p.host?.brand && !p.host?.fight);
    const most = Math.round((W < 700 ? 20 : 42) + (W < 700 ? 14 : 48) * smooth(.3, .06, cam.dist / fit() * vast)), around = away > .3, dots = [];
    if (around) for (const show of ranked) {
      if (show.rank >= keep) break;
      if (!show.seen) continue;                   // from far out a name never covers another show
      const [x, y, deep] = project(show.at), r = radius(showSize(show), deep) - 1;
      if (show.p >= 0 && deep > dist * .05 && r > 4.5) dots.push([x - r, y - r, x + r, y + r]);
    }
    // Exact boxes, measured well past the edge of the screen, so moving the map moves the names and nothing else.
    // A name that's already up needs less room than a new one, so it doesn't flicker when things turn or zoom.
    const hits = (box, pad) => { for (const o of took) if (box[0] - pad < o[2] && box[2] + pad > o[0] && box[1] - pad < o[3] && box[3] + pad > o[1]) return true; return false; };
    const blocked = (box, pad) => { for (const o of dots) if (box[0] - pad < o[2] && box[2] + pad > o[0] && box[1] - pad < o[3] && box[3] + pad > o[1]) return true; return false; };
    let drawn = 0;
    const room = free();
    // the topics, written over the map from far out
    for (const area of labels) {
      const { name, n, rgb } = area, [x, y, deep] = project([area.x, area.y, 0]), out_ = 1 - near, hot = over?.area === area.i;
      if (deep < dist * .05 || out_ < .02) continue;
      const size = clamp(10.5 + 1.05 * Math.sqrt(n), 13, 24) * (W < 700 ? .68 : 1);
      pen.font = `600 ${size}px Geist, system-ui, sans-serif`;
      pen.letterSpacing = "-.02em";
      // a long name on two lines
      const words = name.split(" "), cut = words.length > 2 ? words.slice(1).reduce((best, _, i) => { const long = Math.max(words.slice(0, i + 1).join(" ").length, words.slice(i + 1).join(" ").length); return long < best[0] ? [long, i + 1] : best; }, [99, 1])[1] : 9, rows = [words.slice(0, cut).join(" "), words.slice(cut).join(" ")].filter(Boolean);
      const w = Math.max(...rows.map(row => pen.measureText(row).width)), h = size * 1.12 * rows.length, box = area.box = [x - w / 2 - 6, y - h / 2 - 2, x + w / 2 + 6, y + h / 2 + 2];
      const up = shade.get(name) ?? 0, slack = up > .5 ? -6 : 2, clear = !took.some(o => box[0] - slack < o[2] && box[2] + slack > o[0] && box[1] - slack < o[3] && box[3] + slack > o[1]);
      const now = clamp(up + (clear ? step : -step), 0, 1);      // they fade, and one that's up needs less room to stay
      if (now !== up) dirty = true;
      shade.set(name, now);
      if (clear) took.push(box); else area.box = null;
      if (!now) continue;
      pen.globalAlpha = now * out_ * (chosen ? .25 : 1) * clamp(Math.max((x - w / 2 - 130) / 40, (y - h / 2 - 60) / 24), 0, 1);
      pen.textAlign = "center";
      pen.lineWidth = 6; pen.strokeStyle = "rgba(9, 11, 16, .78)"; pen.fillStyle = hot ? "#fff" : `rgb(${rgb.map(v => Math.round(v + (255 - v) * .62))})`;
      rows.forEach((row, i) => { const top = y + (i - (rows.length - 1) / 2) * size * 1.12; pen.strokeText(row, x, top); pen.fillText(row, x, top); });
      pen.textAlign = "left"; pen.letterSpacing = "0px";
    }
    for (const [person, alpha, strong] of pass) {
      if (seen.has(person.id)) continue;
      const [x, y, deep] = project(person.p);
      if (deep < dist * .05 || x < -260 || x > W + 260 || y < -90 || y > H + 90) continue;
      const inside = x > -40 && x < mid.x + room.w / 2 && y > 0 && y < mid.y + room.h / 2 + 30, was = named.get(person.id);
      if (inside && drawn >= most * (was?.on ? 2 : 1)) continue;
      const host = person.host, size = host ? 13 + Math.min(6, Math.sqrt(host.people) * .24) - 2 * (away > .5) : strong ? 13 : 12, r = radius(person.size, deep);
      const font = `${host || strong ? 600 : 450} ${size}px Geist, system-ui, sans-serif`;
      if (!person.width) { pen.font = font; person.width = pen.measureText(person.name).width; }
      const w = person.width, spots = host ? [[-w / 2, r + size * .85], ...(around ? [[r + 5, 0], [-w - r - 5, 0], [-w / 2, -r - size * .8]] : [])] : [[r + 4, 0]];
      const order = was?.on && was.spot ? [was.spot, ...spots.keys()] : [...spots.keys()], pad = was?.on ? (cam.deep > .02 ? -5 : -1.5) : cam.deep > .02 ? 7 : 4;       // in 3D names pass each other, so let them brush
      if (!was?.on && now - (named.rest.get(person.id) ?? -1e9) < 900) continue;                                        // one that just made way waits before coming back
      const box = k => [x + spots[k][0] - 2, y + spots[k][1] - size * .58, x + spots[k][0] + w + 2, y + spots[k][1] + size * .58];
      let spot = order.find(k => k < spots.length && !hits(box(k), pad) && !blocked(box(k), pad));
      if (spot === undefined) { if (host && person.id < 5 && around && away < .3) spot = 0; else continue; }          // the few biggest are always named
      took.push(box(spot));
      seen.add(person.id);
      if (inside) drawn++;
      named.set(person.id, { on: true, fade: was ? was.fade : inside ? 0 : 1, spot, person, alpha, strong, font, size });
    }
    pen.lineWidth = 4;
    pen.strokeStyle = "rgba(9, 11, 16, .82)";
    for (const [id, name] of named) {
      if (!seen.has(id) && name.on) {
        name.on = false; named.rest.set(id, now);
        clearTimeout(named.timer); named.timer = setTimeout(() => { if (named.rest.size > 2000) named.rest.clear(); touch(); }, 950);
      }
      name.fade = clamp(name.fade + (name.on ? step : -step), 0, 1);
      if (!name.on && !name.fade) { named.delete(id); continue; }
      if (name.fade < 1) dirty = true;
      const { person, size } = name, [x, y, deep] = project(person.p), r = radius(person.size, deep), w = person.width;
      if (deep < dist * .05 || x < -260 || x > W + 260 || y < -40 || y > H + 40) { if (!name.on) named.delete(id); continue; }
      const [dx, dy] = !person.host ? [r + 4, 0] : [[-w / 2, r + size * .85], [r + 5, 0], [-w - r - 5, 0], [-w / 2, -r - size * .8]][name.spot], left = x + dx, top = y + dy;
      const title = clamp(Math.max((left - 130) / 40, (top - 70) / 24), 0, 1) * clamp(Math.max((left - 250) / 40, (H - 120 - top) / 24), 0, 1);               // the page's own title and small print stay readable
      const alpha = name.alpha * name.fade * title * (cam.deep > .5 ? clamp(1.5 - deep / dist * .42, .12, 1) : 1);
      if (alpha < .02) continue;
      pen.globalAlpha = alpha;
      pen.font = name.font;
      pen.fillStyle = person.host || name.strong ? "#ffffff" : "#c9cfda";
      pen.strokeText(person.name, left, top);
      pen.fillText(person.name, left, top);
    }
    pen.textAlign = "left";
    pen.globalAlpha = 1;
  }

  // ---- picking
  function nearest(sx, sy, reach = 9, lit = false) {
    let best = null, score = reach;
    const test = person => {
      if (person.born > limit) return;
      const [x, y, deep] = project(person.p);
      if (deep < dist * .05) return;
      const d = Math.hypot(x - sx, y - sy) - radius(person.size, deep);
      if (d < score - (d < 0 ? 0 : .01) && (d >= 0 || !best || deep < best.deep || score >= 0)) { score = Math.max(d, -1); best = { person, p: person.p, deep }; }
    };
    if (glow) for (const p of glow.people) if (!rings_.has(p.id)) test(p);
    if (!best && !lit) for (const tile of shown) if (tile.alpha > .3) for (let i = 0; i < tile.up; i++) if (tile.people[i].rank < keep * .92) test(tile.people[i]);
    return best;
  }
  function nearLine(sx, sy, reach = 6) {
    let best = null, score = reach;
    const test = link => {
      if (link.born > limit) return;
      const { p, q } = link, wx = q[0] - p[0], wy = q[1] - p[1], c = [(p[0] + q[0]) / 2 - wy * BEND, (p[1] + q[1]) / 2 + wx * BEND, (p[2] + q[2]) / 2];
      let [ax, ay, ad] = project(p);
      const [bx, by, bd] = project(q), slack = Math.hypot(bx - ax, by - ay) * .12 + score;
      if (ad < dist * .05 || bd < dist * .05 || sx < Math.min(ax, bx) - slack || sx > Math.max(ax, bx) + slack || sy < Math.min(ay, by) - slack || sy > Math.max(ay, by) + slack) return;
      for (let i = 1; i <= 10; i++) {                        // ten short straight pieces are close enough to the curve
        const t = i / 10, u = 1 - t, [x, y] = project(p.map((v, k) => u * u * v + 2 * u * t * c[k] + t * t * q[k]));
        const dx = x - ax, dy = y - ay, s = clamp(((sx - ax) * dx + (sy - ay) * dy) / (dx * dx + dy * dy || 1), 0, 1), d = Math.hypot(ax + dx * s - sx, ay + dy * s - sy);
        if (d < score) { score = d; best = link; }
        ax = x; ay = y;
      }
    };
    if (glow) glow.links.forEach(test);
    if (best) return best;
    if (cam.dist / fit() > .5) for (let i = 0, n = below(roadList, keep); i < n; i++) test(roadList[i]);
    if (!best && !chosen) for (const tile of shown) if (tile.alpha > .4) for (let i = 0; i < tile.ties; i++) test(tile.links[i]);
    return best;
  }
  const known = id => { const host = hostOf.get(id)?.host; if (host) return host; for (const tile of shown) for (const person of tile.people) if (person.id === id) return person.name; };
  const times = n => n === 1 ? "Together once" : "Together " + n.toLocaleString("en-CA") + " times";
  const boostText = b => !b ? "" : b >= 1.1 ? b.toFixed(1) + "× the usual views" : b <= .9 ? Math.round(100 - 100 * b) + "% fewer views than usual" : "about the usual views";
  let over = null;
  /** From far out the thing to click is a topic, not a dot three pixels wide. */
  function topicAt(sx, sy) {
    if (cam.dist / fit() < .48) return null;
    const on = labels.find(({ box }) => box && sx > box[0] && sx < box[2] && sy > box[1] && sy < box[3]);
    if (on) return on;
    let best = null, score = 1.12;
    for (const area of labels) { const [x, y, deep] = project([area.x, area.y, 0]), d = Math.hypot(x - sx, y - sy) / Math.max(24, area.r * lens / deep); if (d < score) { score = d; best = area; } }
    return best;
  }
  function hover(sx, sy) {
    const was = over?.area, area = glow && nearest(sx, sy, 9, true) ? null : topicAt(sx, sy);
    if (area) {
      over = { area: area.i };
      if (was !== area.i) touch();
      canvas.classList.add("hit");
      tip.hidden = true;
      return;
    }
    if (was !== undefined) touch();
    // whoever is lit up comes first, then their lines, then everyone else
    let dot = glow && nearest(sx, sy, 9, true), link = dot || !glow ? null : nearLine(sx, sy, 5);
    if (!dot && !link) { dot = nearest(sx, sy); link = dot ? null : nearLine(sx, sy); }
    over = dot ? { person: dot.person.id } : link ? { pair: link.road ? [link.a.p, link.b.p] : [link.a.id, link.id] } : null;
    canvas.classList.toggle("hit", !!over);
    if (!over) { tip.hidden = true; return; }
    const title = document.createElement("b"), rest = [];
    if (dot) { const p = dot.person; title.textContent = p.name; rest.push(p.id >= meta.people ? "Chess player" : p.host ? `${p.host.name}, ${p.host.guests.toLocaleString("en-CA")} guests` : `${p.count === 1 ? "Once" : p.count + " times"} on ${p.on === 1 ? shows[p.home].name : p.on + " shows"}`, boostText(p.boost)); }
    else if (link.road) { title.textContent = link.a.host + " and " + link.b.host; rest.push(`${link.shared} guests in common`, link.together ? times(link.together) : ""); }
    else { title.textContent = link.a.name + " and " + (link.name ?? known(link.id) ?? "someone off screen"); rest.push(link.kind === "chess" ? link.n.toLocaleString("en-CA") + (link.n === 1 ? " chess game" : " chess games") : times(link.n), boostText(link.boost)); }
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
  let slow = 0, calm = 0, before = 0, linger = 0;          // it keeps ticking a moment after the last change, to time the frames
  function pace(gap) {                                       // frames that keep coming late mean fewer dots and lines, and they come back when there's time to spare
    if (gap > 400 || api.steady) return;                    // steady: for tests
    slow = gap > 30 ? slow + 1 : Math.max(0, slow - .5); calm = gap < 19 ? calm + 1 : 0;
    if (slow > 5 && ease > .3) { ease = Math.max(.3, ease * .8); slow = 0; }
    else if (calm > 90 && ease < 1) { ease = Math.min(1, ease * 1.12); calm = 45; }
  }
  function frame(now) {
    if (before) pace(now - before);
    before = now;
    const gap = Math.min(50, now - last || 16);
    last = now;
    if (keys.size) { let x = 0, y = 0; for (const code of keys) { x += MOVE[code][0]; y += MOVE[code][1]; } if (x || y) slide(x * gap * .95, y * gap * .95); }
    glide(now);
    const alive = !still.matches && !document.hidden && (is3 || chosen);
    if (alive) { clock = (clock + gap / 1000) % 3600; dirty = true; if (is3 && orbit && !flight && !down_.size && !keys.size && !over) cam.yaw += gap * .00006; }
    if (pending && !down_.size) { if (dirty) aim(); hover(...pending); pending = null; }
    if (dirty && !gl.isContextLost()) { dirty = false; sharp = false; linger = now + 250; draw(); }
    else if (coarse && !sharp && !alive && now >= linger && !gl.isContextLost()) { sharp = true; draw(); }
    if (dirty || alive || keys.size || flight || pending || now < linger) requestAnimationFrame(frame); else { running = false; before = 0; }
  }
  function wake() { if (!running) { running = true; last = performance.now(); requestAnimationFrame(frame); } }
  const mark = touch;
  setInterval(() => { if (dirty) wake(); }, 30);                    // picks up squares that arrive between frames
  for (const name of ["pointermove", "wheel", "keydown", "pointerdown"]) addEventListener(name, () => { if (dirty) wake(); }, { passive: true });

  function size() {
    W = innerWidth; H = innerHeight; dpr = Math.min(2, devicePixelRatio || 1);
    names.width = Math.round(W * dpr); names.height = Math.round(H * dpr);
    aim(); mark(); wake();
  }
  addEventListener("resize", size);
  document.addEventListener("visibilitychange", () => { mark(); wake(); });
  canvas.addEventListener("webglcontextlost", event => event.preventDefault());
  canvas.addEventListener("webglcontextrestored", () => { build(); target = null; const was = chosen; chosen = glow = null; if (was) api.light(...was); mark(); wake(); });
  build();
  size();
  cam.dist = fit();
  aim();

  // ---- what the panel and buttons call
  let whole = false;                                        // showing everything: keep it that way when a panel opens or closes
  for (const kind of ["pointerdown", "wheel"]) canvas.addEventListener(kind, () => { whole = false; }, { passive: true });
  const reach = r => r * 2.2 * flatLens / Math.min(free().w, free().h);
  Object.assign(api, {
    cam, lit: () => glow, redraw: draw, project: p => { aim(); return [...project(p)]; }, tiles: () => shown,
    room() { if (whole && !chosen) api.home(); mark(); wake(); },
    sees(p) { aim(); const [x, y] = project(p), room = free(); return Math.abs(x - mid.x) < room.w / 2 - 20 && Math.abs(y - mid.y) < room.h / 2 - 40; },
    deep(on) { is3 = on; aim(); if (on) cam.z = nearest(mid.x, mid.y, 260)?.p[2] ?? 0; const wide = cam.dist > fit() * .7; if (on && wide) cam.z = 0; fly(on ? { deep: 1, ...(wide ? { x: meta.left + meta.side / 2, y: meta.top + meta.side / 2, z: 0, dist: fit() * 1.22 } : {}), pitch: .8, yaw: cam.yaw || .35 } : { deep: 0, pitch: 0, yaw: 0 }, 1100); wake(); },
    paint(which) { paint = which; mark(); wake(); },
    year(value) { limit = value; mark(); wake(); },
    detail(value) { fine = 420 - 320 * value; more = 4 ** (value * 2 - 1); mark(); wake(); },
    /** The opening shot: one show, close enough to see its guests, with its neighbours at the edges. */
    open(name) {
      const show = shows.find(s => s.host === name) ?? shows.reduce((a, b) => a.r > b.r ? a : b), dist = clamp(reach(show.r * 1.12), ...range());
      Object.assign(cam, { x: show.at[0], y: show.at[1], z: show.at[2], dist: still.matches ? dist : Math.min(dist * 1.7, range()[1]) });
      fly({ dist }, 1800);
      wake();
    },
    /** Flies to one topic. */
    topic(i) { whole = false; const area = areas[i]; if (cam.deep > .5) cam.z = 0; fly({ x: area.x, y: area.y, z: 0, dist: clamp(reach(area.r), range()[0], fit() * .38) }, 1200); wake(); },
    /** The opening shot: everything, drifting in a little. */
    start() { whole = true; Object.assign(cam, { x: meta.left + meta.side / 2, y: meta.top + meta.side / 2, z: 0, dist: fit() * (still.matches ? 1 : 1.22) }); fly({ dist: fit() }, 1500); wake(); },
    orbit(on) { orbit = on; mark(); wake(); },
    zoom(by) { whole = false; flight = null; fly({ dist: clamp(cam.dist * by, ...range()) }, 280); wake(); },
    home() { whole = true; fly({ x: meta.left + meta.side / 2, y: meta.top + meta.side / 2, z: 0, dist: fit() * (is3 ? 1.22 : 1) }); wake(); },
    /** Lights up a person or a pair. people: [id, name, p, home, count]; links: [index a, index b, n, boost, kind?] */
    light(people, links, frameIt) {
      if (glow) { drop(glow.nodes); drop(glow.lines); }
      chosen = [people, links];
      links = links.filter(([a, b]) => !rings_.has(people[a][0]) && !rings_.has(people[b][0]));
      const made = people.map(([id, name, p, home, count, swell = 1]) => { const host = shows.find(show => show.p === id); return { id, name, p, home, count, host, on: 1, boost: 0, born: 0, width: 0, size: (host ? showSize(host) : 4 + 1.5 * Math.log2(count || 1)) * swell }; });
      const ties = links.map(([a, b, n, boost, kind]) => ({ a: made[a], id: made[b].id, name: made[b].name, p: made[a].p, q: made[b].p, n, boost, kind, home: made[b].home, born: 0 }));
      made[0].size += 3;
      const thin = clamp(Math.sqrt(260 / ties.length), .3, 1);      // thousands of lines from one circle would be a solid blob
      glow = { people: made, links: ties, nodes: batch(made.map(m => [...m.p, rings_.has(m.id) ? 0 : m.size, [...tone(m.p, m.home, m.id), 255], m.boost, 0]), NODE), lines: batch(ties.map(l => [...l.p, ...l.q, (1.3 + Math.log2(l.n)) * thin, [...tone(l.p, l.a.home, l.a.id), 175 * thin ** 1.6], [...tone(l.q, l.home, l.id), 0], l.boost, 0]), LINE) };
      if (frameIt) {
        whole = false;
        const box = made.slice(0, frameIt === "pair" ? 2 : 40), xs = box.map(m => m.p[0]), ys = box.map(m => m.p[1]);
        let r, x, y, z = made[0].p[2];
        if (frameIt === "path") { x = (Math.min(...xs) + Math.max(...xs)) / 2; y = (Math.min(...ys) + Math.max(...ys)) / 2; z = made.reduce((sum, m) => sum + m.p[2], 0) / made.length; r = Math.max(30, (Math.max(...xs) - Math.min(...xs)) * .55, (Math.max(...ys) - Math.min(...ys)) * .55); }
        else if (made[0].host && frameIt !== "pair") { x = made[0].p[0]; y = made[0].p[1]; r = made[0].host.r; }
        else if (frameIt === "pair") { x = (Math.min(...xs) + Math.max(...xs)) / 2; y = (Math.min(...ys) + Math.max(...ys)) / 2; z = (box[0].p[2] + box[1].p[2]) / 2; r = Math.max(22, Math.hypot(xs[1] - xs[0], ys[1] - ys[0]) * .6); }
        else { x = made[0].p[0]; y = made[0].p[1]; r = clamp(Math.hypot(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)) * .5, 26, 420); }
        fly({ x, y, z, dist: clamp(reach(r), ...range()) });
      }
      mark(); wake();
    },
    clear() { if (glow) { drop(glow.nodes); drop(glow.lines); } glow = null; chosen = null; mark(); wake(); },
  });
  return api;
}
