// Draws the wing and tail on a plain 2D canvas: no graphics card, no WebGL.
const RAD = Math.PI / 180;
const VIEWS = { "3d": [-0.62, 0.5], top: [Math.PI, Math.PI / 2], front: [0, 0], side: [Math.PI / 2, 0] };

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

export function createView(canvas) {
  let turn = [...VIEWS["3d"]], design = null, outlines = {}, neutral = null;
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
  function surface(points, half, at) {
    const faces = [], n = 8, rows = [];
    for (let i = -n; i <= n; i++) rows.push(at(points, Math.abs(i) / n, half * i / n));
    for (let i = 0; i < 2 * n; i++) for (let j = 0; j < points.length; j++) {
      const k = (j + 1) % points.length;
      faces.push([rows[i][j], rows[i + 1][j], rows[i + 1][k], rows[i][k]]);
    }
    return faces.concat([rows[0], rows[2 * n]]);
  }

  function draw() {
    const w = canvas.clientWidth, h = canvas.clientHeight, dpr = window.devicePixelRatio || 1;
    if (!w || !h) return;
    canvas.width = w * dpr; canvas.height = h * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, w, h);
    if (!design) return;
    const g = design, half = g.span / 2, tx = half * Math.tan(g.sweep * RAD), tz = half * Math.tan(g.dihedral * RAD);
    const wing = surface(shape(g.airfoil), half, (p, f, y) =>
      section(p, g.root + (g.tip - g.root) * f, g.incidence - g.washout * f, tx * f, y, tz * f));
    const tail = surface(shape(g.tailAirfoil), g.tailSpan / 2, (p, f, y) => section(p, g.tailChord, g.tailIncidence, g.tailX, y, g.tailZ));
    const [yaw, pitch] = turn, cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
    const mid = [(g.tailX + g.tailChord) / 2, 0, (tz + g.tailZ) / 2];
    // returns right, up, and depth towards the viewer, who looks from the front
    const spin = ([x, y, z]) => {
      x -= mid[0]; y -= mid[1]; z -= mid[2];
      const r = -y * cy + x * sy, f = -x * cy - y * sy;
      return [r, z * cp - f * sp, f * cp + z * sp];
    };
    const faces = wing.concat(tail).map((f) => f.map(spin));
    let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
    for (const f of faces) for (const [x, y] of f) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
    const scale = Math.min((w - 80) / (x1 - x0 || 1), (h - 100) / (y1 - y0 || 1), h * 1.6 / g.span * 1.6);
    const put = ([x, y]) => [w / 2 + (x - (x0 + x1) / 2) * scale, h / 2 - (y - (y0 + y1) / 2) * scale];

    ctx.strokeStyle = "#7f96a5"; ctx.lineWidth = 2; ctx.setLineDash([7, 5]); ctx.beginPath();
    ctx.moveTo(...put(spin([-0.5 * g.root, 0, 0]))); ctx.lineTo(...put(spin([g.tailX + g.tailChord * 0.5, 0, g.tailZ]))); ctx.stroke(); ctx.setLineDash([]);

    faces.sort((a, b) => a.reduce((s, p) => s + p[2], 0) / a.length - b.reduce((s, p) => s + p[2], 0) / b.length);
    for (const f of faces) {
      const [a, b, , d] = f, u = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], v = [d[0] - a[0], d[1] - a[1], d[2] - a[2]];
      const n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]], l = Math.hypot(...n) || 1;
      const lit = Math.abs(n[0] * 0.2 + n[1] * 0.75 + n[2] * 0.6) / l, c = (lo, hi) => Math.round(lo + (hi - lo) * lit);
      ctx.fillStyle = ctx.strokeStyle = `rgb(${c(88, 247)},${c(125, 251)},${c(155, 253)})`; ctx.lineWidth = 0.8;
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
    neutral(x) { neutral = x; draw(); },
    outlines(o) { outlines = { ...outlines, ...o }; draw(); },
    has: (n) => n in outlines,
    look(v) { turn = [...VIEWS[v]]; draw(); },
    onturn(f) { onturn = f; },
  };
}
