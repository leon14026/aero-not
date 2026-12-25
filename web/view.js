// Draws the wing and tail on a plain 2D canvas: no graphics card, no WebGL.
const RAD = Math.PI / 180;
const VIEWS = { "3d": [-0.62, 0.5], top: [Math.PI, Math.PI / 2], front: [0, 0], side: [Math.PI / 2, 0] };

// Load colours: blue pushes down, pale is no load, brown pushes up. For the fin: blue left, brown right.
export const BANDS = ["#123f7a", "#2f6fb3", "#6fa3d3", "#b5d0e6", "#f2f1ec", "#f3d29b", "#e5a045", "#bd6717", "#7a3606"];
// Airflow colours, slow to fast (or low to high pressure), in the order flow software usually uses.
// An odd number, so undisturbed air sits in the middle of the green one and not on a line.
export const FLOW = ["#1d2f8f", "#2458c5", "#2a86d9", "#35b0d6", "#3fc7ab", "#74d06c", "#d3dc4a", "#f5c033", "#f2932b", "#e35d25", "#b82a1f"];
const between = (list, v) => { // [index, how far to the next one], held at the ends
  let i = 0;
  while (i < list.length - 2 && v > list[i + 1]) i++;
  return [i, Math.min(1, Math.max(0, (v - list[i]) / (list[i + 1] - list[i])))];
};
// The solver's panel values, blended between panel centres so the bands have smooth edges.
function reader(grid, chord) {
  return (along, back) => {
    const [i, f] = between(grid.span, along), [j, g] = between(chord, back), p = grid.push;
    return (p[i][j] * (1 - g) + p[i][j + 1] * g) * (1 - f) + (p[i + 1][j] * (1 - g) + p[i + 1][j + 1] * g) * f;
  };
}

function naca(name) { // stand-in shape until the solver sends the real one
  const m = /^naca(\d)(\d)(\d\d)$/.exec(name) || [0, 2, 4, 12];
  const [c, p, t] = [m[1] / 100, m[2] / 10, m[3] / 100], n = 14, up = [], low = [];
  for (let i = 0; i <= n; i++) {
    const x = (1 - Math.cos(Math.PI * i / n)) / 2;
    const h = 5 * t * (0.2969 * Math.sqrt(x) - 0.126 * x - 0.3516 * x * x + 0.2843 * x ** 3 - 0.1036 * x ** 4);
    const y = !p ? 0 : x < p ? c / p ** 2 * (2 * p * x - x * x) : c / (1 - p) ** 2 * (1 - 2 * p + 2 * p * x - x * x);
    up.unshift([x, y + h]); if (i) low.push([x, y - h]);
  }
  return up.concat(low);
}

const LAST = BANDS.length - 1;
const level = (v, top) => (v / top + 1) * BANDS.length / 2; // 0 to 9 along the colours; whole numbers are contour lines
// Keep the part of a flat patch on one side of a contour line. Each corner is [x, y, level].
function cut(patch, at, above) {
  const out = [], inside = (p) => (above ? p[2] >= at : p[2] <= at);
  patch.forEach((p, i) => {
    const q = patch[(i + 1) % patch.length];
    if (inside(p)) out.push(p);
    if (inside(p) !== inside(q)) { const t = (at - p[2]) / (q[2] - p[2]); out.push([p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]), at]); }
  });
  return out;
}

export function createView(canvas) {
  let turn = [...VIEWS["3d"]], design = null, outlines = {}, neutral = null, load = null, air = null;
  const ctx = canvas.getContext("2d");
  const shape = (name) => outlines[name] || naca(name);

  // x is back, y is right, z is up, in metres
  function section(points, chord, twist, x, y, z) {
    const a = -twist * RAD;
    return points.map(([u, v]) => {
      const px = u * chord, pz = v * chord;
      return [x + px * Math.cos(a) - pz * Math.sin(a), y, z + px * Math.sin(a) + pz * Math.cos(a)];
    });
  }
  function surface(points, half, at, name) {
    const faces = [], n = load ? 12 : 8, rows = [];
    const read = load && [-1, 1].map((s) => load.parts[name + (s < 0 ? "_left" : "_right")]).map((g) => g && reader(g, load.chord));
    for (let i = -n; i <= n; i++) rows.push(at(points, Math.abs(i) / n, half * i / n));
    for (let i = 0; i < 2 * n; i++) for (let j = 0; j < points.length; j++) {
      const k = (j + 1) % points.length;
      const face = [rows[i][j], rows[i + 1][j], rows[i + 1][k], rows[i][k]];
      if (read) {
        const side = read[i < n ? 0 : 1], a = Math.abs(i - n) / n, b = Math.abs(i + 1 - n) / n, u = points[j][0], v = points[k][0];
        face.load = [side(a, u), side(b, u), side(b, v), side(a, v)];
      }
      faces.push(face);
    }
    return faces.concat([rows[0], rows[2 * n]]);
  }

  function contour(patch) {
    const all = patch.map((p) => p[2]), hold = (v) => Math.max(0, Math.min(LAST, v));
    const from = hold(Math.floor(Math.min(...all))), to = hold(Math.floor(Math.max(...all)));
    for (let b = from; b <= to; b++) {
      let part = patch;
      if (b > from) part = cut(part, b, true);
      if (b < to) part = cut(part, b + 1, false);
      if (part.length < 3) continue;
      ctx.beginPath(); part.forEach((p, i) => ctx[i ? "lineTo" : "moveTo"](p[0], p[1])); ctx.closePath();
      ctx.fillStyle = ctx.strokeStyle = BANDS[b]; ctx.lineWidth = 0.8; ctx.fill(); ctx.stroke();
      const line = b > from ? part.filter((p) => p[2] === b) : [];
      if (line.length === 2) { ctx.beginPath(); ctx.moveTo(line[0][0], line[0][1]); ctx.lineTo(line[1][0], line[1][1]); ctx.strokeStyle = "rgba(22,50,74,.55)"; ctx.lineWidth = 0.9; ctx.stroke(); }
    }
  }

  function draw() {
    const w = canvas.clientWidth, h = canvas.clientHeight, dpr = window.devicePixelRatio || 1;
    if (!w || !h) return;
    canvas.width = w * dpr; canvas.height = h * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, w, h);
    if (!design) return;
    const g = design, half = g.span / 2, tx = half * Math.tan(g.sweep * RAD), tz = half * Math.tan(g.dihedral * RAD);
    const wing = surface(shape(g.airfoil), half, (p, f, y) =>
      section(p, g.root + (g.tip - g.root) * f, g.incidence - g.washout * f, tx * f, y, tz * f), "wing");
    const tail = surface(shape(g.tailAirfoil), g.tailSpan / 2, (p, f, y) => section(p, g.tailChord, g.tailIncidence, g.tailX, y, g.tailZ), "tail");
    const fin = [];
    if (g.finHeight > 0) {
      const part = load && load.parts.fin, read = part && reader(part, load.chord), n = load ? 12 : 6, m = load ? 12 : 4;
      const at = (i, j) => [g.finX + g.finChord * j / m, 0, g.finZ + g.finHeight * i / n];
      for (let i = 0; i < n; i++) for (let j = 0; j < m; j++) {
        const face = [at(i, j), at(i, j + 1), at(i + 1, j + 1), at(i + 1, j)];
        if (load) face.load = [[i, j], [i, j + 1], [i + 1, j + 1], [i + 1, j]].map(([a, b]) => (read ? read(a / n, b / m) : 0));
        fin.push(face);
      }
    }
    const [yaw, pitch] = turn, cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
    const mid = [(g.tailX + g.tailChord) / 2, 0, (tz + g.tailZ) / 2];
    // returns right, up, and depth towards the viewer, who looks from the front
    const spin = ([x, y, z]) => {
      x -= mid[0]; y -= mid[1]; z -= mid[2];
      const r = -y * cy + x * sy, f = -x * cy - y * sy;
      return [r, z * cp - f * sp, f * cp + z * sp];
    };
    const faces = wing.concat(tail, fin).map((f) => Object.assign(f.map(spin), { load: f.load }));
    if (air) for (const line of air.lines) for (let i = 1; i < line.length; i++) {
      faces.push(Object.assign([line[i - 1], line[i]].map(([x, y, z]) => spin([x, y, z])), { speed: (line[i - 1][3] + line[i][3]) / 2 }));
    }
    let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
    for (const f of faces) for (const [x, y] of f) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
    const scale = Math.min((w - 40) / (x1 - x0 || 1), (h - 30) / (y1 - y0 || 1), h * 1.6 / g.span * 1.6);
    const put = ([x, y]) => [w / 2 + (x - (x0 + x1) / 2) * scale, h / 2 - (y - (y0 + y1) / 2) * scale];

    ctx.strokeStyle = "#7f96a5"; ctx.lineWidth = 2; ctx.setLineDash([7, 5]); ctx.beginPath();
    ctx.moveTo(...put(spin([-0.5 * g.root, 0, 0]))); ctx.lineTo(...put(spin([g.tailX + g.tailChord * 0.5, 0, g.tailZ]))); ctx.stroke(); ctx.setLineDash([]);

    faces.sort((a, b) => a.reduce((s, p) => s + p[2], 0) / a.length - b.reduce((s, p) => s + p[2], 0) / b.length);
    for (const f of faces) {
      if (f.speed !== undefined) {
        ctx.beginPath(); ctx.moveTo(...put(f[0])); ctx.lineTo(...put(f[1])); ctx.lineWidth = 2; ctx.lineCap = "round";
        ctx.strokeStyle = FLOW[Math.max(0, Math.min(FLOW.length - 1, Math.floor((f.speed - air.low) / (air.high - air.low) * FLOW.length)))];
        ctx.stroke(); continue;
      }
      const [a, b, , d] = f, u = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], v = [d[0] - a[0], d[1] - a[1], d[2] - a[2]];
      const n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]], l = Math.hypot(...n) || 1;
      const lit = Math.abs(n[0] * 0.2 + n[1] * 0.75 + n[2] * 0.6) / l, c = (lo, hi) => Math.round(lo + (hi - lo) * lit);
      ctx.fillStyle = ctx.strokeStyle = `rgb(${c(88, 247)},${c(125, 251)},${c(155, 253)})`; ctx.lineWidth = 0.8;
      if (f.load) { contour(f.map((p, i) => [...put(p), level(f.load[i], load.top)])); continue; }
      ctx.beginPath(); f.forEach((p, i) => ctx[i ? "lineTo" : "moveTo"](...put(p))); ctx.closePath(); ctx.fill(); ctx.stroke();
    }
    // planform edges, so the shape reads against the grid
    ctx.strokeStyle = "#16324a"; ctx.lineWidth = 1.3;
    const edge = (pts) => { ctx.beginPath(); pts.forEach((p, i) => ctx[i ? "lineTo" : "moveTo"](...put(spin(p)))); ctx.stroke(); };
    const tilt = (x, c, t, y, z) => [[x, y, z], [x + c * Math.cos(t * RAD), y, z - c * Math.sin(t * RAD)]];
    const [rl, rt] = tilt(0, g.root, g.incidence, 0, 0), ends = [-half, half].map((y) => tilt(tx, g.tip, g.incidence - g.washout, y, tz));
    edge([rt, ends[0][1], ends[0][0], rl, ends[1][0], ends[1][1], rt]);
    const te = [-1, 1].map((s) => tilt(g.tailX, g.tailChord, g.tailIncidence, s * g.tailSpan / 2, g.tailZ));
    edge([te[0][0], te[1][0], te[1][1], te[0][1], te[0][0]]);
    if (g.finHeight > 0) { const z = g.finZ, top = z + g.finHeight, back = g.finX + g.finChord; edge([[g.finX, 0, z], [g.finX, 0, top], [back, 0, top], [back, 0, z], [g.finX, 0, z]]); }

    if (neutral !== null) {
      const [x, y] = put(spin([neutral, 0, 0]));
      ctx.beginPath(); ctx.arc(x, y, 7, 0, 7); ctx.fillStyle = "#fff"; ctx.fill(); ctx.lineWidth = 3; ctx.strokeStyle = "#1f5fa8"; ctx.stroke();
    }
    const [x, y] = put(spin([g.cg, 0, 0]));
    ctx.beginPath(); ctx.arc(x, y, 8, 0, 7); ctx.fillStyle = "#fff"; ctx.fill();
    ctx.fillStyle = "#16324a";
    for (const s of [-Math.PI / 2, Math.PI / 2]) { ctx.beginPath(); ctx.moveTo(x, y); ctx.arc(x, y, 8, s, s + Math.PI / 2); ctx.fill(); }
    ctx.beginPath(); ctx.arc(x, y, 8, 0, 7); ctx.lineWidth = 1.6; ctx.strokeStyle = "#16324a"; ctx.stroke();
  }

  let from = null, onturn = () => {};
  const rotate = (dx, dy) => { turn = [turn[0] + dx, Math.max(-1.57, Math.min(1.57, turn[1] + dy))]; onturn(); draw(); };
  canvas.addEventListener("pointerdown", (e) => { from = [e.clientX, e.clientY]; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener("pointermove", (e) => { if (from) { rotate((e.clientX - from[0]) / 160, (e.clientY - from[1]) / 160); from = [e.clientX, e.clientY]; } });
  for (const t of ["pointerup", "pointercancel"]) canvas.addEventListener(t, () => { from = null; });
  canvas.addEventListener("keydown", (e) => {
    const k = { ArrowLeft: [-0.12, 0], ArrowRight: [0.12, 0], ArrowUp: [0, -0.12], ArrowDown: [0, 0.12] }[e.key];
    if (k) { e.preventDefault(); rotate(...k); }
  });
  new ResizeObserver(draw).observe(canvas);
  return {
    show(d) { design = d; draw(); },
    load(l) { load = l; draw(); }, // { parts, chord, top } or null for the plain drawing
    air(a) { air = a; draw(); }, // { lines, low, high } or null
    neutral(x) { neutral = x; draw(); },
    outlines(o) { outlines = { ...outlines, ...o }; draw(); },
    has: (n) => n in outlines,
    look(v) { turn = [...VIEWS[v]]; draw(); },
    onturn(f) { onturn = f; },
  };
}
