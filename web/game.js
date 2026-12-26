// The flying game: scenery, controls and rules. The motion is in flight.js, the numbers come from the engine.
import { airflow, angles, clamp, course, fly, launch, levelWings, park, passed, steadiness, turn, windSeen } from "./flight.js";

const $ = (id) => document.getElementById(id);
const touchy = matchMedia("(pointer: coarse)").matches;
const STORE = "aeronaut.design", BEST = "aeronaut.best";
const canvas = $("sky"), ctx = canvas.getContext("2d");
let model = null, label = "", ship = null, hoops = [], next = 0, hits = 0, mode = "loading", wind = "breeze", start = "runway", gust = [0, 0, 0], steady = [0, 0, 0];
let stick = { pitch: 0, roll: 0, yaw: 0, throttle: 0 }, keys = new Set(), touch = null, camera = null, spinner = 0, stalledAt = -9;

// --- The solver ---
const worker = new Worker("worker.js", { type: "module" });
let solverReady = false, waitingFor = null;
worker.onerror = (e) => trouble("The solver did not start", e.message || "The browser could not run it.");
worker.onmessage = ({ data }) => {
  if (data.kind === "downloading") $("cardText").textContent = "Downloading about 48 MB, once. Later visits use the copy your browser keeps.";
  else if (data.kind === "progress") $("progress").value = data.percent;
  else if (data.kind === "ready") { solverReady = true; if (waitingFor) prepare(waitingFor); }
  else if (data.kind === "broken") trouble("The solver did not start", `${data.text}. Check your connection, then reload the page.`);
  else if (data.crash) trouble("This design cannot be flown", `The solver stopped: ${data.crash}`);
  else if (!data.answer.ok) trouble("This design is not finished", data.answer.problems.concat(data.answer.questions.map((q) => q.replace(/^[^:]*: /, ""))).join(" "));
  else if (data.id === asked) ready(data.answer);
};
let asked = 0;
function prepare(design) {
  waitingFor = design;
  mode = "loading"; ship = null;
  card("Getting your aircraft ready", solverReady ? "Working out how it flies." : "Starting the solver.");
  $("progress").hidden = solverReady; $("setup").hidden = true; $("feel").hidden = true; $("dials").hidden = $("gauges").hidden = true;
  if (solverReady) worker.postMessage({ id: ++asked, kind: "fly", text: JSON.stringify(design) });
}
function ready(answer) {
  model = answer.model; label = answer.words;
  $("who").textContent = `${model.name}. Aeronaut says: ${label.replace("'", "’")}`;
  $("guesses").textContent = `Estimated here, so not proof of how the real one flies: ${model.guesses.join(", ")}.`;
  $("setup").hidden = false; $("progress").hidden = true;
  reset();
  $("feel").textContent = answer.feel ? `What to expect: ${answer.feel}` : ""; $("feel").hidden = !answer.feel;
  card("Ready to fly", intro(), "Fly");
}
const intro = () => `${start === "runway" ? "Take off" : `You start in the air at ${model.cruise_speed.toFixed(0)} m/s`}, fly the ${hoops.length} hoops round the circuit, then land back on the runway.`;
function trouble(title, text) { mode = "loading"; $("feel").hidden = true; card(title, text); $("progress").hidden = true; $("setup").hidden = true; }
function card(title, text, button) {
  $("card").hidden = false; $("cardTitle").textContent = title; $("cardText").textContent = text;
  if (button) { $("go").textContent = button; $("go").focus({ preventScroll: true }); }
  $("again").hidden = mode !== "paused";
  $("card").scrollTop = 0;
}

// --- Playing ---
function reset() {
  const grounded = start === "runway";
  trail = []; air = [0, 0, 0];
  ship = grounded ? park(model) : launch(model); hoops = course(model); next = 0; hits = 0; cheer = -9; news = ""; gust = [0, 0, 0]; stalledAt = -9; camera = null;
  stick = { pitch: 0, roll: 0, yaw: 0, throttle: grounded ? 0 : model.throttle };
  showLever();
  // Runways point into the wind, so it comes from ahead, up to 35 degrees off.
  const far = Math.PI + (Math.random() - 0.5) * 1.2, blow = { calm: 0, breeze: 0.12, gusty: 0.22 }[wind] * model.cruise_speed;
  steady = [blow * Math.cos(far), blow * Math.sin(far), 0];
  mode = "ready"; $("dials").hidden = $("gauges").hidden = false; $("alarm").textContent = "";
}
function go() {
  if (!model) return;
  if (touchy) document.documentElement.requestFullscreen?.({ navigationUI: "hide" }).catch(() => {}); // more room. iPhones do not offer it
  if (mode === "paused") { mode = "flying"; $("card").hidden = true; return; }
  reset(); mode = "flying"; $("card").hidden = true; keys.clear(); document.activeElement?.blur();
}
function pause() { letGo(); if (mode === "flying") { mode = "paused"; card("Paused", "Take your time.", "Carry on"); } }
function over() {
  const time = ship.time, all = hits === hoops.length;
  mode = "over";
  let text = ship.state === "landed" ? `Touched down at ${Math.max(0, ship.sink).toFixed(1)} m/s downwards${ship.home ? "" : " and stopped on the grass"}, after ${hits} of ${hoops.length} hoops.` : `${ship.why} You flew through ${hits} of ${hoops.length} hoops in ${time.toFixed(0)} s.`;
  if (ship.state === "crashed") {
    if (model.Cm_alpha > 0) text += " This design is tail-heavy, so its nose never comes back by itself. Move the balance point forward in the checker and try again.";
    else if (model.Cn_beta <= 0) text += " Its fin is too small to hold it straight. Make the fin bigger in the checker and try again.";
    else if (time - stalledAt < 4) text += ` It stalled first: below about ${model.stall_speed.toFixed(0)} m/s, or with the nose pulled up hard, the wing stops holding it.`;
  }
  if (all) text += best();
  card(ship.state === "landed" ? (all && ship.home ? "Full circuit, back on the runway" : all ? "All hoops, and a landing" : "Landed") : "Crashed", text, "Fly again");
}
function best() {
  const key = `${model.name}|${wind}|${start}`, time = finish;
  let all = {};
  try { all = JSON.parse(localStorage.getItem(BEST)) || {}; } catch { /* private window */ }
  const old = all[key];
  if (!(old <= time)) { all[key] = time; try { localStorage.setItem(BEST, JSON.stringify(all)); } catch { /* private window */ } }
  return ` Course time ${time.toFixed(1)} s${old === undefined ? "." : time < old ? `, beating your ${old.toFixed(1)} s.` : `. Your best is ${old.toFixed(1)} s.`}`;
}
let trail = [], air = [0, 0, 0], finish = 0, cheer = -9, news = "";
function play(dt) {
  const on = (...names) => (names.some((k) => keys.has(k)) ? 1 : 0), ease = (now, want, rate) => now + clamp(want - now, -rate * dt, rate * dt);
  let up = on("ArrowUp") - on("ArrowDown"), over_ = on("ArrowRight") - on("ArrowLeft");
  if (touch) { up = touch.up; over_ = touch.right; }
  if ($("pull").checked) up = -up;
  // Part of the elevator, built up slowly: in test flights, more than this made the nose swing up and down.
  // A thumb on the screen can be more exact than a key, so it gets more.
  stick.pitch = ease(stick.pitch, up * (touch ? 0.45 : 0.3), up ? 1.0 : 3.2);
  stick.yaw = ease(stick.yaw, on("d", "D") - on("a", "A"), 4);
  const lever = on("w", "W") - on("s", "S");
  if (lever) { stick.throttle = clamp(stick.throttle + lever * 0.6 * dt, 0, 1); showLever(); }
  stick.steer = clamp(over_ + stick.yaw, -1, 1);
  if (ship.ground) over_ = 0; // on the wheels the same keys steer instead of banking
  stick.roll = $("help").checked ? levelWings(model, ship, over_) : ease(stick.roll, over_ * 0.6, 4);

  const rough = { calm: 0, breeze: 0.04, gusty: 0.13 }[wind] * model.cruise_speed, keep = Math.exp(-dt / 0.9);
  gust = gust.map((v, i) => v * keep + (Math.random() + Math.random() + Math.random() - 1.5) * 2 * rough * (i === 2 ? 0.7 : 1) * Math.sqrt(1 - keep * keep));
  const from = [...ship.at], near = clamp(-ship.at[2] / 8, 0.25, 1); // less wind close to the ground
  air = steady.map((v, i) => (v + gust[i]) * near);
  fly(model, ship, stick, air, dt);
  if (ship.ground) trail = [];
  else trail.push({ time: ship.time, ...airflow(model, ship) });
  while (trail.length && trail[0].time < ship.time - 2) trail.shift();
  if (ship.stalled > 0.5) stalledAt = ship.time;
  const how = next < hoops.length ? passed(hoops[next], from, ship.at) : 0;
  if (how) {
    hoops[next].missed = how < 0;
    next++; if (how > 0) hits++;
    cheer = ship.time;
    news = how > 0 ? `Hoop ${next}` : `Missed hoop ${next}${next < hoops.length ? ": on to the next" : ""}`;
    if (next === hoops.length) { finish = ship.time; news = hits === next ? "All hoops! Now land it" : `${hits} of ${next} hoops. Now land it`; }
  }
  if (ship.state !== "flying") over();
}

// --- Drawing: a plain 2D canvas, far things first ---
let W = 0, H = 0, F = 0, follow = 0.16, sharp = touchy ? 1.5 : 2, slow = 0;
const HAZE = [186, 214, 230];
const mix = (c, far) => { const f = clamp(far / 700, 0, 0.92); return `rgb(${c.map((v, i) => Math.round(v + (HAZE[i] - v) * f)).join(",")})`; };
function look() { // the camera follows behind, without rolling
  const { yaw } = angles(ship.q), away = clamp(model.span * 3.1, 3.5, 22), speed = turn(ship.q, ship.v), flat = Math.hypot(speed[0], speed[1]);
  const way = flat > 2 ? Math.atan2(speed[1], speed[0]) : yaw;
  const want = [ship.at[0] - Math.cos(way) * away, ship.at[1] - Math.sin(way) * away, Math.min(ship.at[2] - away * 0.3, -1.2)];
  camera = camera ? camera.map((v, i) => v + (want[i] - v) * follow) : want;
  const d = ship.at.map((v, i) => v - camera[i]);
  d[2] -= away * 0.08;
  const far = Math.hypot(d[0], d[1]), a = Math.atan2(d[1], d[0]), p = Math.atan2(-d[2], far);
  return { ca: Math.cos(a), sa: Math.sin(a), cp: Math.cos(p), sp: Math.sin(p), p };
}
function draw() {
  const dpr = Math.min(window.devicePixelRatio || 1, sharp), w = canvas.clientWidth, h = canvas.clientHeight;
  if (!w || !h) return;
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) { canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr); }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  [W, H, F] = [w, h, Math.min(w * 0.95, h * 1.25)];
  if (!ship) { ctx.fillStyle = "#a9cfe6"; ctx.fillRect(0, 0, W, H); return; }
  const eye = look();
  // right, up, and distance ahead of the camera
  const see = ([x, y, z]) => {
    const a = x - camera[0], b = y - camera[1], c = -(z - camera[2]), ahead = a * eye.ca + b * eye.sa;
    return [-a * eye.sa + b * eye.ca, c * eye.cp - ahead * eye.sp, ahead * eye.cp + c * eye.sp];
  };
  const spot = ([r, u, f]) => [W / 2 + r / f * F, H * 0.5 - u / f * F];
  const near = 0.3;
  const shape = (points, fill, line, closed = true) => {
    let v = points.map(see);
    if (v.some((p) => p[2] < near)) { // cut away what is behind the camera
      const kept = [];
      v.forEach((p, i) => { const q = v[(i + 1) % v.length]; if (p[2] >= near) kept.push(p); if (p[2] >= near !== q[2] >= near && (closed || i < v.length - 1)) { const t = (near - p[2]) / (q[2] - p[2]); kept.push(p.map((e, k) => e + t * (q[k] - e))); } });
      v = kept;
    }
    if (v.length < 2) return;
    ctx.beginPath(); v.forEach((p, i) => ctx[i ? "lineTo" : "moveTo"](...spot(p)));
    if (closed) ctx.closePath();
    if (fill) { ctx.fillStyle = fill; ctx.fill(); }
    if (line) { ctx.strokeStyle = line[0]; ctx.lineWidth = line[1]; ctx.stroke(); }
  };

  const horizon = H * 0.5 + Math.tan(eye.p) * F, sky = ctx.createLinearGradient(0, horizon - H, 0, horizon);
  sky.addColorStop(0, "#4f94c9"); sky.addColorStop(1, `rgb(${HAZE})`);
  ctx.fillStyle = sky; ctx.fillRect(0, 0, W, H);
  if (horizon < H) { const g = ctx.createLinearGradient(0, horizon, 0, H); g.addColorStop(0, mix([112, 156, 84], 600)); g.addColorStop(1, "#6f9c55"); ctx.fillStyle = g; ctx.fillRect(0, Math.max(0, horizon), W, H); }

  const T = 40, cx = Math.round(camera[0] / T), cy = Math.round(camera[1] / T);
  for (let i = -13; i <= 13; i++) for (let j = -13; j <= 13; j++) if ((i + cx + j + cy) % 2) {
    const x = (cx + i) * T, y = (cy + j) * T, far = Math.hypot(x - camera[0], y - camera[1]);
    if (far > T * 13 || see([x, y, 0])[2] < -T * 1.5) continue;
    shape([[x - T / 2, y - T / 2, 0], [x + T / 2, y - T / 2, 0], [x + T / 2, y + T / 2, 0], [x - T / 2, y + T / 2, 0]], mix([99, 143, 74], far));
  }
  runway(shape);
  // the aircraft's shadow, straight below
  const parts = airframe(), height = -ship.at[2];
  for (const p of parts) if (p.shade) shape(p.points.map(([x, y]) => [x, y, -0.02]), `rgba(20,45,25,${clamp(0.4 - height / 160, 0.1, 0.4)})`);

  const things = [];
  for (const t of trees) { if (Math.abs(t.y) < ship.gear.width * 1.5 + 8 && t.x < ship.gear.length * 2) continue; const far = Math.hypot(t.x - camera[0], t.y - camera[1]); if (far < 520) things.push({ far: see([t.x, t.y, 0])[2], draw: () => tree(t, far, shape, eye) }); }
  const pole = [30, ship.gear.width / 2 + 7]; // the windsock, beside the start of the runway
  things.push({ far: see([...pole, 0])[2], draw: () => sock(pole, shape) });
  hoops.forEach((o, i) => things.push({ far: see(o.at)[2], draw: () => hoop(o, i, shape, see, spot) }));
  for (const p of parts) things.push({ far: p.points.reduce((s, q) => s + see(q)[2], 0) / p.points.length + (p.lift || 0), draw: () => shape(p.points, p.fill, ["rgba(22,50,74,.55)", 0.8]) });
  things.sort((a, b) => b.far - a.far);
  for (const t of things) if (t.far > -3) t.draw();
  if (next < hoops.length && mode === "flying") pointer(see(hoops[next].at));
  dials();
}
const trees = (() => { // the same wood every time
  let seed = 7;
  const r = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  return Array.from({ length: 420 }, () => ({ x: r() * 2200 - 1100, y: r() * 1500 - 550, h: 5 + r() * 7, c: r() }));
})();
function runway(shape) {
  const { length, width } = ship.gear, w = width / 2, flat = (a, b, l, r, c) => shape([[a, l, 0], [b, l, 0], [b, r, 0], [a, r, 0]], c);
  for (let x = -5; x < length; x += 20) flat(x, Math.min(x + 20.3, length), -w, w, mix([104, 110, 114], Math.hypot(x - camera[0], camera[1])));
  for (let x = 12; x < length - 8; x += 12) flat(x, x + 5, -width * 0.015, width * 0.015, "#eef1ee");
  for (const end of [-2, length - 6]) for (let k = -3; k <= 3; k++) flat(end, end + 5, (k - 0.28) * w * 0.27, (k + 0.28) * w * 0.27, "#eef1ee");
}
function tree(t, far, shape, eye) {
  const [rx, ry] = [-eye.sa, eye.ca], w = t.h * 0.27, at = (s, z) => [t.x + rx * s, t.y + ry * s, -z];
  shape([at(-w * 0.12, 0), at(w * 0.12, 0), at(w * 0.12, t.h * 0.3), at(-w * 0.12, t.h * 0.3)], mix([92, 72, 52], far));
  shape([at(-w, t.h * 0.2), at(w, t.h * 0.2), at(0, t.h)], mix([44 + t.c * 24, 96 + t.c * 26, 58], far));
}
function sock([x, y], shape) { // it points downwind and lifts as the wind grows. How far it lifts is only a picture
  const high = 5, blow = Math.hypot(steady[0], steady[1]), way = blow ? Math.atan2(steady[1], steady[0]) : 0, lift = clamp(blow / 5, 0, 1) * 1.45 + 0.06;
  const at = (f, r) => { const l = 3.4 * f, out = Math.sin(lift) * l, down = Math.cos(lift) * l; return [x + Math.cos(way) * (out + Math.cos(lift) * r), y + Math.sin(way) * (out + Math.cos(lift) * r), -high + down - Math.sin(lift) * r]; };
  shape([[x, y, 0], [x, y, -high - 0.3]], null, ["#5b6a74", 2.5], false);
  for (let i = 0; i < 5; i++) { const [a, b] = [i / 5, (i + 1) / 5], r = (f) => 0.55 - 0.3 * f; shape([at(a, r(a)), at(b, r(b)), at(b, -r(b)), at(a, -r(a))], i % 2 ? "#fff" : "#f26a1c", ["rgba(22,50,74,.4)", 0.8]); }
}
function hoop(o, i, shape, see, spot) {
  const [nx, ny] = [-Math.sin(o.way), Math.cos(o.way)], ring = Array.from({ length: 32 }, (_, k) => { const a = k / 16 * Math.PI, c = Math.cos(a) * o.size; return [o.at[0] + nx * c, o.at[1] + ny * c, o.at[2] - Math.sin(a) * o.size]; });
  const far = see(o.at)[2], wide = clamp(F * 0.35 / Math.max(far, 1), 1.5, 16);
  shape(ring, null, ["rgba(22,50,74,.5)", wide + 2]);
  shape(ring, null, [o.missed ? "#c0392b" : i < next ? "#2c8f64" : i === next ? "#f28a1c" : "#ffffff", wide]);
}
function pointer([r, u, f]) { // an arrow at the edge when the next hoop is out of sight
  const x = W / 2 + r / f * F, y = H / 2 - u / f * F;
  if (f > 1 && x > 30 && x < W - 30 && y > 30 && y < H - 30) return;
  const a = Math.atan2(f > 1 ? -u : -u * 0.4, r || 0.01), px = W / 2 + Math.cos(a) * (W / 2 - 60), py = H / 2 + Math.sin(a) * (H / 2 - 90);
  ctx.save(); ctx.translate(px, py); ctx.rotate(a);
  ctx.beginPath(); ctx.moveTo(24, 0); ctx.lineTo(-12, -16); ctx.lineTo(-5, 0); ctx.lineTo(-12, 16); ctx.closePath();
  ctx.fillStyle = "#f28a1c"; ctx.fill(); ctx.strokeStyle = "#fff"; ctx.lineWidth = 2.5; ctx.stroke(); ctx.restore();
}
function airframe() { // the design's own shape, placed in the world
  const g = model.shape, rad = Math.PI / 180, cg = g["cg_x_m"], out = [];
  const place = ([x, y, z]) => { const p = turn(ship.q, [cg - x, y, -z]); return p.map((v, i) => v + ship.at[i]); }; // design axes: x back, z up
  const add = (points, colour, extra = {}) => {
    const p = points.map(place), a = p[1].map((v, i) => v - p[0][i]), b = p[p.length - 1].map((v, i) => v - p[0][i]);
    const n = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], lit = 0.68 + 0.32 * Math.abs(n[2] * 0.85 + n[0] * 0.3) / (Math.hypot(...n) || 1);
    out.push({ points: p, fill: `rgb(${colour.map((c) => Math.round(c * lit))})`, ...extra });
  };
  const half = g["wing.span_m"] / 2, sweep = Math.tan(g["wing.sweep_deg"] * rad), rise = Math.tan(g["wing.dihedral_deg"] * rad);
  const root = g["wing.root_chord_m"], tip = g["wing.tip_chord_m"], white = [246, 247, 244], red = [226, 92, 38];
  for (const s of [-1, 1]) for (let i = 0; i < 4; i++) {
    const [a, b] = [i / 4, (i + 1) / 4], edge = (f) => { const y = half * f, c = root + (tip - root) * f; return [[y * sweep, s * y, y * rise], [y * sweep + c, s * y, y * rise]]; };
    const [p, q] = edge(a), [t, u] = edge(b);
    add([p, t, u, q], i === 3 ? red : white, { shade: true });
  }
  const th = g["tail.span_m"] / 2, tx = g["tail.x_m"], tc = g["tail.chord_m"], tz = g["tail.z_m"];
  for (const s of [-1, 1]) add([[tx, 0, tz], [tx, s * th, tz], [tx + tc, s * th, tz], [tx + tc, 0, tz]], white, { shade: true });
  const fx = g["fin.x_m"], fc = g["fin.chord_m"], fz = g["fin.z_m"], fh = fz + g["fin.height_m"];
  add([[fx, 0, fz], [fx + fc * 0.25, 0, fh], [fx + fc, 0, fh], [fx + fc, 0, fz]], red);
  const end = Math.max(tx + tc, fx + fc), nose = end - g.length_m, d = g.body_depth_m, w = d * 0.36, mid = root * 0.9;
  const cutAt = (x, dy, top, low) => [[x, -dy, top], [x, dy, top], [x, dy, low], [x, -dy, low]];
  const rings = [cutAt(nose, w * 0.6, -d * 0.25, -d * 0.7), cutAt(Math.min(0, nose * 0.4), w, 0, -d), cutAt(mid, w, 0, -d), cutAt(end, w * 0.3, 0.01, -d * 0.2)];
  for (let i = 0; i < 3; i++) for (let k = 0; k < 4; k++) add([rings[i][k], rings[i][(k + 1) % 4], rings[i + 1][(k + 1) % 4], rings[i + 1][k]], [214, 222, 226], { shade: k === 0 });
  add(rings[0], [70, 86, 98]);
  const wheel = 0.022 * g["wing.span_m"], dark = [50, 58, 64];
  for (const [x, y, z] of ship.gear.legs.slice(0, 3)) {
    const ax = cg - x, hip = [ax, y * 0.35, -d * 0.7];
    add([[hip[0] - 0.006, hip[1], hip[2]], [hip[0] + 0.012, hip[1], hip[2]], [ax + 0.006, y, -z + wheel], [ax - 0.006, y, -z + wheel]], [150, 160, 166]);
    add(Array.from({ length: 10 }, (_, k) => [ax + Math.cos(k * 0.628) * wheel, y, -z + wheel + Math.sin(k * 0.628) * wheel]), dark);
  }
  const pr = clamp(g["wing.span_m"] * 0.075, 0.05, 0.9), hub = -d * 0.45;
  for (const s of [0, Math.PI]) { const a = spinner + s; add([[nose - 0.01, 0, hub], [nose - 0.01, Math.cos(a - 0.16) * pr, hub + Math.sin(a - 0.16) * pr], [nose - 0.01, Math.cos(a + 0.16) * pr, hub + Math.sin(a + 0.16) * pr]], [40, 50, 60]); }
  return out;
}
function dials() {
  $("speed").textContent = `${ship.speed.toFixed(0)} m/s`; $("height").textContent = `${Math.max(0, -ship.at[2]).toFixed(0)} m`;
  $("power").textContent = `${Math.round(stick.throttle * 100)}%`; $("hoops").textContent = `${hits} of ${hoops.length}`; $("clock").textContent = `${ship.time.toFixed(0)} s`;
  gauges();
  const lift = ship.gear.lift.toFixed(0), go_ = !ship.flown && (stick.throttle < 0.95 ? (touchy ? "Push the throttle all the way up" : "Hold W for full power") : ship.speed < ship.gear.lift ? `Lift off at ${lift} m/s` : "Nose up");
  const alarm = mode !== "flying" ? "" : go_ ? go_ : ship.ground ? (stick.throttle > 0.02 ? "Close the throttle to stop" : "Braking") : ship.stalled > 0.5 ? "Stalled: nose down" : ship.time - cheer < (next === hoops.length ? 3 : 1.4) ? news : "";
  if ($("alarm").textContent !== alarm) $("alarm").textContent = alarm;
}
// Both gauges read the motion that is already worked out. They decide nothing.
const dial = (name) => { const box = $(name), find = (q) => box.querySelector(q); return { box, word: find("b"), dot: find(".dot"), trail: find(".trail"), arrow: find(".arrow") }; };
const steadyDial = dial("steady"), windDial = dial("wind");
const say = (el, text) => { if (el.textContent !== text) el.textContent = text; };
function gauges() {
  const spot = ({ up, side }) => { const x = side * 37, y = -up * 37, k = Math.min(1, 40 / (Math.hypot(x, y) || 1)); return [x * k, y * k].map((v) => v.toFixed(1)); };
  const word = ship.ground ? "On wheels" : steadiness(trail, ship.stalled), [x, y] = trail.length ? spot(trail[trail.length - 1]) : [0, 0];
  say(steadyDial.word, word); steadyDial.box.classList.toggle("warn", word !== "Steady" && !ship.ground);
  steadyDial.dot.setAttribute("cx", x); steadyDial.dot.setAttribute("cy", y);
  steadyDial.trail.setAttribute("points", trail.map((p) => spot(p).join(",")).join(" "));
  const seen = windSeen(ship, air);
  say(windDial.word, seen.from === "Calm" ? "Calm" : `${seen.from} ${seen.speed.toFixed(0)}`);
  windDial.arrow.style.display = seen.from === "Calm" ? "none" : "";
  // The arrow sits on the side the wind comes from and points at the aircraft.
  windDial.arrow.setAttribute("transform", `rotate(${(Math.atan2(-seen.right, seen.ahead * -1) * 180 / Math.PI).toFixed(0)})`);
}
let last = 0;
function frame(now) {
  const dt = Math.min((now - last) / 1000, 0.05); last = now;
  follow = 1 - Math.exp(-dt * 10.5); // the same at any frame rate
  if (mode === "flying" && dt > 0) { // a phone that cannot keep up gets a less sharp picture, not a slower one
    slow += ((dt > 0.024 ? 1 : 0) - slow) * 0.03;
    if (slow > 0.5 && sharp > 1) { sharp = Math.max(1, sharp - 0.5); slow = 0; }
  }
  document.body.classList.toggle("flying", mode === "flying");
  if (mode === "flying") { spinner += (6 + stick.throttle * 34) * dt; play(dt); }
  draw();
  requestAnimationFrame(frame);
}

// --- Controls ---
const GAME = ["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", " ", "w", "a", "s", "d", "W", "A", "S", "D"];
addEventListener("keydown", (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  const typing = /^(INPUT|SELECT|BUTTON|A)$/.test(e.target.tagName) && mode !== "flying";
  if (e.key === " " && !typing) { e.preventDefault(); if (!e.repeat) { if (mode === "flying") pause(); else if (mode !== "loading") go(); } return; }
  if ((e.key === "r" || e.key === "R") && mode !== "loading" && !e.repeat) { mode = "ready"; go(); return; }
  if (mode === "flying" && GAME.includes(e.key)) { e.preventDefault(); keys.add(e.key); }
});
addEventListener("keyup", (e) => { keys.delete(e.key); keys.delete(e.key.toLowerCase()); keys.delete(e.key.toUpperCase()); });
addEventListener("blur", () => { keys.clear(); pause(); });
document.addEventListener("fullscreenchange", () => { if (!document.fullscreenElement) pause(); });
document.addEventListener("visibilitychange", () => { if (document.hidden) pause(); });
$("go").addEventListener("click", go);
const thumbs = () => { $("nose").textContent = $("pull").checked ? "pull down" : "push up"; };
$("pull").addEventListener("change", thumbs); thumbs();
$("pause").addEventListener("click", pause);
$("again").addEventListener("click", () => { mode = "ready"; go(); });
document.querySelectorAll("[data-wind]").forEach((b) => b.addEventListener("click", () => {
  wind = b.dataset.wind;
  document.querySelectorAll("[data-wind]").forEach((o) => o.setAttribute("aria-pressed", o === b));
  if (mode === "paused") mode = "ready"; // new wind means a new flight
}));
document.querySelectorAll("[data-start]").forEach((b) => b.addEventListener("click", () => {
  start = b.dataset.start;
  document.querySelectorAll("[data-start]").forEach((o) => o.setAttribute("aria-pressed", o === b));
  if (mode !== "loading") { reset(); card("Ready to fly", intro(), "Fly"); }
}));
// Touch: the stick jumps to wherever the right thumb lands, so nobody has to look for it. The left thumb slides the throttle.
const zone = $("zone"), pad = $("stick"), knob = pad.firstElementChild, REACH = 52;
let thumb = null;
const soft = (v) => { const size = Math.abs(v); return size < 0.08 ? 0 : Math.sign(v) * ((size - 0.08) / 0.92) ** 1.4; }; // gentle near the middle
function drag(e) {
  let x = (e.clientX - thumb.x) / REACH, y = (thumb.y - e.clientY) / REACH;
  const far = Math.max(1, Math.hypot(x, y));
  x /= far; y /= far;
  touch = { right: soft(x), up: soft(y) };
  knob.style.transform = `translate(${x * REACH}px, ${-y * REACH}px)`;
}
function letGo() { thumb = touch = null; knob.style.transform = pad.style.transform = ""; }
zone.addEventListener("pointerdown", (e) => {
  if (thumb) return;
  zone.setPointerCapture(e.pointerId);
  const r = pad.getBoundingClientRect(), box = zone.getBoundingClientRect(), half = r.width / 2;
  const x = clamp(e.clientX, box.left + half, box.right - half), y = clamp(e.clientY, box.top + half, box.bottom - half);
  thumb = { id: e.pointerId, x, y };
  pad.style.transform = `translate(${x - r.left - half}px, ${y - r.top - half}px)`;
  drag(e);
});
zone.addEventListener("pointermove", (e) => { if (thumb?.id === e.pointerId) drag(e); });
for (const t of ["pointerup", "pointercancel", "lostpointercapture"]) zone.addEventListener(t, (e) => { if (thumb?.id === e.pointerId) letGo(); });
const lever = $("lever"), slider = lever.querySelector("input");
function showLever() { $("lever").querySelector("input").value = stick.throttle * 100; $("lever").style.setProperty("--power", stick.throttle); }
const slide = (e) => { const r = lever.getBoundingClientRect(); stick.throttle = clamp((r.bottom - 26 - e.clientY) / (r.height - 52), 0, 1); showLever(); };
lever.addEventListener("pointerdown", (e) => { e.preventDefault(); lever.setPointerCapture(e.pointerId); slide(e); });
lever.addEventListener("pointermove", (e) => { if (lever.hasPointerCapture(e.pointerId)) slide(e); });
slider.addEventListener("input", () => { stick.throttle = slider.value / 100; showLever(); });
addEventListener("contextmenu", (e) => { if (touchy) e.preventDefault(); }); // a long press is not a menu here

// --- Which design ---
const design = (raw) => { if (!raw || typeof raw !== "object" || Array.isArray(raw)) throw new Error("not a design"); return raw; };
const decode = (t) => new TextDecoder().decode(Uint8Array.from(atob(t.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0)));
$("open").addEventListener("click", () => $("file").click());
$("file").addEventListener("change", async () => {
  const f = $("file").files[0]; $("file").value = "";
  if (!f) return;
  try { prepare(design(JSON.parse(await f.text()))); } catch { trouble("That is not a design file", "Open a .json file saved from the checker or from a Claude chat."); }
});
$("examples").addEventListener("change", async (e) => { const name = e.target.value; e.target.value = ""; if (name) prepare(await (await fetch("examples/" + name)).json()); });
for (const x of (await (await fetch("manifest.json")).json()).examples) $("examples").append(Object.assign(document.createElement("option"), { value: x.file, textContent: `${x.name}: ${x.label}` }));
let first = null;
const link = /^#design=([\w-]+)$/.exec(location.hash);
try { first = design(JSON.parse(link ? decode(link[1]) : localStorage.getItem(STORE))); } catch { /* none, damaged, or a private window */ }
prepare(first || await (await fetch("examples/trainer.json")).json());
requestAnimationFrame(frame);
