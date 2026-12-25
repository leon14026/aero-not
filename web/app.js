import { slicePanel } from "./slice.js";
import { BANDS, FLOW, createView } from "./view.js";

const $ = (id) => document.getElementById(id);
const make = (tag, props = {}, ...kids) => {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...kids);
  return e;
};
const css = (v) => (v === "CAN'T SAY" ? "CANT" : v);
const tidy = (t) => t.replace("'", "’");
const num = (x) => (x === null ? "n/a" : Math.abs(x) >= 1000 ? Math.round(x).toLocaleString("en") : String(Number(x.toPrecision(3))));
const STORE = "aeronaut.design";

let design = {}, inputs = {}, extras = {}, last = null, ready = false, broken = false;
const view = createView($("canvas"));

// --- The solver ---
const worker = new Worker("worker.js", { type: "module" });
const waiting = new Map();
let nextId = 1;
const ask = (kind, text) => new Promise((done) => { waiting.set(nextId, done); worker.postMessage({ id: nextId++, kind, text }); });
const fail = (text) => {
  broken = true;
  $("progress").hidden = true;
  $("loading").hidden = false;
  $("result").setAttribute("aria-busy", "false");
  $("loadText").textContent = `The solver did not start: ${text}. Check your connection, then reload the page.`;
};
worker.onerror = (e) => fail(e.message || "the browser could not run it");
let downloading = false;
worker.onmessage = ({ data }) => {
  if (data.kind === "downloading") downloading = true;
  else if (data.kind === "progress") {
    $("progress").value = data.percent;
    $("loadText").textContent = `${data.text}.${downloading ? " Downloading about 48 MB, once. Later visits use the copy your browser keeps." : ""}`;
  } else if (data.kind === "ready") { ready = true; $("loading").hidden = true; check(); }
  else if (data.kind === "broken") fail(data.text);
  else {
    waiting.get(data.id)(data.crash ? { ok: false, problems: [`The solver stopped: ${data.crash}`], questions: [] } : data.answer);
    waiting.delete(data.id);
  }
};

// --- The form and the design file ---
function flatten(o, prefix = "", out = {}) {
  for (const [k, v] of Object.entries(o)) {
    if (v && typeof v === "object" && !Array.isArray(v)) flatten(v, prefix + k + ".", out);
    else out[prefix + k] = v;
  }
  return out;
}
function nested() {
  const out = {};
  for (const [k, v] of Object.entries({ name: $("name").value.trim() || undefined, ...design, ...extras })) {
    if (v === undefined || v === "" || (Array.isArray(v) && !v.length)) continue;
    const dot = k.indexOf(".");
    if (dot < 0) out[k] = v; else (out[k.slice(0, dot)] ??= {})[k.slice(dot + 1)] = v;
  }
  return out;
}
const file = () => JSON.stringify(nested(), null, 2) + "\n";
const guesses = () => Object.keys(inputs).filter((k) => inputs[k].guess.getAttribute("aria-pressed") === "true");

function load(raw) {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) throw new Error("not a design");
  const flat = flatten(raw), marked = Array.isArray(flat.assumed) ? flat.assumed : [];
  design = {}; extras = {};
  $("name").value = typeof flat.name === "string" ? flat.name : "";
  for (const [k, f] of Object.entries(inputs)) {
    f.input.value = flat[k] ?? "";
    f.guess.setAttribute("aria-pressed", marked.includes(k));
    if (flat[k] !== undefined && flat[k] !== null) design[k] = flat[k];
  }
  // Fields this page does not know are kept, so the solver can point them out.
  for (const [k, v] of Object.entries(flat)) if (!inputs[k] && k !== "name" && k !== "assumed") extras[k] = v;
  extras.assumed = marked;
  changed();
}

function buildForm(groups) {
  for (const g of groups) {
    const box = make("details", { open: !g.closed }, make("summary", { textContent: g.title }));
    for (const f of g.fields) {
      const id = "f-" + f.key.replace(".", "-");
      const input = make("input", { id, type: f.text ? "text" : "number", step: "any", placeholder: f.default ?? "" });
      const guess = make("button", { type: "button", className: "guess", textContent: "?", title: "Mark as a guess" });
      guess.setAttribute("aria-label", `${f.label} is a guess`);
      guess.setAttribute("aria-pressed", "false");
      const error = make("p", { className: "error", id: id + "-error" });
      input.setAttribute("aria-describedby", error.id);
      const row = make("div", { className: "field" + (f.text ? " text" : "") },
        make("label", { htmlFor: id, textContent: f.label }), input,
        ...(f.text ? [] : [make("span", { className: "unit", textContent: f.unit })]), guess,
        ...(f.hint ? [make("small", { textContent: f.hint })] : []), error);
      input.addEventListener("input", () => {
        const v = input.value.trim();
        design[f.key] = v === "" ? undefined : f.text ? v : Number(v);
        changed();
      });
      if (!f.text) input.addEventListener("keydown", (e) => { // arrow keys move by a sensible amount
        const way = { ArrowUp: 1, ArrowDown: -1 }[e.key];
        if (!way) return;
        e.preventDefault();
        input.value = Number(((Number(input.value) || Number(f.default) || 0) + way * f.step).toFixed(4));
        input.dispatchEvent(new Event("input"));
      });
      guess.addEventListener("click", () => {
        guess.setAttribute("aria-pressed", guess.getAttribute("aria-pressed") !== "true");
        extras.assumed = guesses();
        changed();
      });
      inputs[f.key] = { input, guess, error, row, box, label: f.label };
      box.append(row);
    }
    $("groups").append(box);
  }
}

// --- Checking ---
let timer = 0, version = 0, busy = false;
function changed() {
  version++;
  $("verdict").classList.add("stale");
  try { localStorage.setItem(STORE, file()); } catch { /* private window */ }
  drawing();
  air = null;
  clearTimeout(timer);
  timer = setTimeout(check, 350);
}
function drawing() {
  const v = (k, d) => (Number.isFinite(design[k]) ? design[k] : d);
  const g = {
    span: v("wing.span_m", 1.5), root: v("wing.root_chord_m", 0.25), tip: v("wing.tip_chord_m", 0.2), airfoil: String(design["wing.airfoil"] || "naca2412").toLowerCase(),
    sweep: v("wing.sweep_deg", 0), dihedral: v("wing.dihedral_deg", 0), incidence: v("wing.incidence_deg", 0), washout: v("wing.washout_deg", 0),
    tailSpan: v("tail.span_m", 0.5), tailChord: v("tail.chord_m", 0.15), tailX: v("tail.x_m", 0.8), tailZ: v("tail.z_m", 0),
    tailIncidence: v("tail.incidence_deg", 0), tailAirfoil: String(design["tail.airfoil"] || "naca0012").toLowerCase(), cg: v("cg_x_m", 0),
  };
  Object.assign(g, { finHeight: v("fin.height_m", 0), finChord: v("fin.chord_m", 0), finX: v("fin.x_m", g.tailX) });
  if (g.span > 0 && g.root > 0 && g.tailSpan > 0 && Math.abs(g.sweep) < 80 && Math.abs(g.dihedral) < 80) view.show(g);
  return [g.airfoil, g.tailAirfoil];
}
async function check() {
  if (!ready || broken || busy) return;
  busy = true;
  $("result").setAttribute("aria-busy", "true");
  let mine;
  do {
    mine = version;
    const answer = await ask("check", file());
    if (mine === version) show(answer);
  } while (mine !== version);
  busy = false;
  $("result").setAttribute("aria-busy", "false");
  if (last) getAir();
  const need = drawing().filter((n) => !view.has(n));
  if (need.length) {
    const r = await ask("outline", JSON.stringify(need));
    if (r.ok) view.outlines(r.outlines);
  }
}

function show(answer) {
  const box = $("verdict");
  box.classList.remove("stale");
  box.replaceChildren();
  for (const f of Object.values(inputs)) { f.error.textContent = ""; f.row.classList.remove("bad"); f.input.removeAttribute("aria-invalid"); }
  last = answer.ok ? answer : null;
  paint(answer.ok ? answer.loads : null, answer.ok);
  view.neutral(answer.ok ? answer.result.numbers.neutral_point_x_m : null);
  $("npKey").hidden = !answer.ok;
  if (!answer.ok) return showProblems(box, answer);

  const r = answer.result, list1 = (ok) => r.checks.filter(ok).map((c) => c.title.replace(/^./, (x) => x.toLowerCase())).join(", ");
  const why = r.outside_model.length ? "This design is outside what the model covers, so no check can be trusted."
    : r.verdict === "PASS" ? r.meaning
    : `${tidy(r.meaning)} Because of: ${list1((c) => c.verdict === r.verdict && c.certain === r.certain)}.`;
  box.append(make("div", { className: "headline" }, make("h2", { className: css(r.verdict), textContent: tidy(r.words) }), make("p", { textContent: why })));
  if (r.outside_model.length) box.append(make("ul", { className: "reasons" }, ...r.outside_model.map((t) => make("li", { textContent: t }))));
  for (const c of r.checks) box.append(row(c));
  box.append(make("p", { className: "key", textContent: "Each bar is the likely range, with a tick at the best guess. The shaded zone is where it passes. Ranges for airfoil lift and drag come from wind tunnel tests; the rest are engineering estimates." }));

  box.append(airBox);
  const n = r.numbers, bare = r.drag_known ? "" : ", no body";
  const facts = [["Stall speed", num(n.stall_speed_ms) + " m/s"], ["Angle of attack in cruise", num(n.alpha_cruise_deg) + "°"],
    ["Drag in cruise" + bare, num(n.drag_n) + (n.drag_n === null ? "" : " N")], ["Lift-to-drag ratio" + bare, num(n.lift_to_drag)],
    ["Neutral point", num(n.neutral_point_x_m) + " m"], ["Wing area", num(n.wing_area_m2) + " m²"],
    ["Aspect ratio", num(n.aspect_ratio)], ["Reynolds number", num(n.reynolds_cruise)]];
  const list = make("dl");
  for (const [k, v] of facts) list.append(make("dt", { textContent: k }), make("dd", { textContent: v }));
  const notes = make("div", {}, make("h3", { textContent: "Not checked" }),
    make("p", { textContent: r.not_checked.join("; ").replace(/^./, (c) => c.toUpperCase()) + "." }));
  if (r.assumed.length) notes.append(make("p", { className: "guessed", textContent: `Guessed: ${r.assumed.map((k) => (/^(wing|tail|fin)/.exec(k)?.[0] ?? "") + " " + (inputs[k]?.label.toLowerCase() ?? k)).join(", ").replace(/ +/g, " ").trim()}. The label is only as good as these.` }));
  box.append(make("div", { className: "after" }, make("div", {}, make("h3", { textContent: "Key numbers" }), list), notes));

  if (r.motion && r.motion.curve.length > 2) {
    const settle = r.motion.settle_s;
    box.append(make("section", { className: "motion" }, make("h3", { textContent: "After a bump" }),
      make("p", { textContent: settle === null ? "The nose does not come back by itself." : `The nose settles in about ${Number(settle.toPrecision(2))} s. This is the best guess, with nobody touching the controls.` }), plot(r.motion.curve)));
  }

  const stress = make("button", { type: "button", className: "main", textContent: "Run stress test" });
  const save = make("button", { type: "button", textContent: "Save report" });
  const out = make("div", { className: "stress" });
  save.addEventListener("click", () => download(`${slug()}-report.md`, last.report + (last.stress ? "\n\n" + last.stress : "") + "\n"));
  stress.addEventListener("click", async () => {
    const mine = version, current = last;
    stress.disabled = true; stress.textContent = "Running 7 scenarios…";
    const a = await ask("stress", file());
    if (mine !== version) return;
    stress.disabled = false; stress.textContent = "Run stress test";
    if (!a.ok) { toast(a.problems.concat(a.questions).join(" ")); return; }
    current.stress = a.report;
    out.replaceChildren(stressTable(a.rows));
    out.scrollIntoView({ block: "nearest" });
  });
  box.append(make("div", { className: "buttons" }, stress, save), out);
}

// --- The airflow pictures. Asked for after each check, so the label never waits for them. ---
let air = null, station = "halfway out";
const swatches = (colours) => make("span", { className: "bands" }, ...colours.map((c) => { const b = make("i"); b.style.background = c; return b; }));
const panel = slicePanel(make, swatches, num, (where) => { station = where; getAir(); });
const airBox = panel.box;
async function getAir() {
  const mine = version, wanted = station;
  const r = await ask("air", JSON.stringify({ design: nested(), where: wanted }));
  if (mine !== version || wanted !== station) return;
  air = r.ok ? r.air : null;
  panel.show(air);
  if (colour === "air") paint(loads, !!last);
}

// --- The coloured load picture ---
let loads = null, colour = "cruise";
function paint(next, checked = true) {
  loads = next;
  const parts = loads && loads[colour], key = $("loadKey");
  document.querySelectorAll("[data-load]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.load === colour));
  key.hidden = colour === "plain" || !checked;
  key.replaceChildren();
  view.air(null);
  if (colour === "air") {
    view.load(null);
    if (key.hidden) return;
    if (!air) { key.append(make("span", { textContent: loads ? "Tracing the air…" : "No airflow picture: this design is stalled, cannot hold level flight, or is outside the model." })); return; }
    const v = air.cruise_speed, low = v * 0.88, high = v * 1.12;
    view.air({ lines: air.lines, low, high });
    key.append(make("span", { textContent: `Slower, ${num(low)} m/s` }), swatches(FLOW), make("span", { textContent: `Faster, ${num(high)} m/s` }),
      make("small", { textContent: "Paths of the air past the wing and tail in cruise. Body, propeller and friction are left out." }));
    return;
  }
  if (!parts) {
    view.load(null);
    if (!key.hidden) key.append(make("span", { textContent: !loads ? "No load picture: this design is stalled, cannot hold level flight, or is outside the model."
      : "Fill in the fin to see a sideways push." }));
    return;
  }
  // The very front edge always peaks, so the scale follows most of the surface instead.
  const all = Object.values(parts).flatMap((p) => p.push.flat()).map(Math.abs).sort((a, b) => a - b);
  const typical = all[Math.floor(all.length * 0.8)], top = [0.1, 0.2, 0.3, 0.5, 0.75, 1, 1.5, 2, 3, 5].find((t) => t >= typical) || 5;
  view.load({ parts, chord: loads.chord, top });
  const side = colour === "sideways";
  key.append(make("span", { textContent: side ? "Down (fin: left)" : "Pushes down" }),
    swatches(BANDS),
    make("span", { textContent: side ? "Up (fin: right)" : "Pushes up" }),
    make("small", { textContent: `Darkest is ${top}× the pressure of the oncoming air, or more. ${side ? `Air arriving from ${loads.slip_deg}° to the aircraft's right.` : "Level flight at cruise speed."}` }));
}
document.querySelectorAll("[data-load]").forEach((b) => b.addEventListener("click", () => { colour = b.dataset.load; paint(loads, !!last); }));

function showProblems(box, { problems, questions }) {
  const other = [];
  const mark = (k, text) => {
    const f = inputs[k];
    if (!f) return other.push(text);
    f.box.open = true; f.row.classList.add("bad"); f.input.setAttribute("aria-invalid", "true"); f.error.textContent = text;
  };
  for (const q of questions) { const i = q.indexOf(": "); mark(q.slice(0, i), q.slice(i + 2)); }
  for (const p of problems) {
    const bad = /^Airfoil '(.+?)' was/.exec(p)?.[1]; // the solver names the airfoil, not the field
    if (bad) {
      for (const k of ["wing.airfoil", "tail.airfoil"]) if (String(design[k] || "").trim().toLowerCase() === bad) mark(k, p);
    } else mark(/^'([^']+)'/.exec(p)?.[1], p.replace(/^'([^']+)'/, (m, k) => inputs[k]?.label || m));
  }
  const n = box.ownerDocument.querySelectorAll(".field.bad").length;
  box.append(make("div", { className: "headline" }, make("h2", { textContent: "Not checked yet" }),
    make("p", { textContent: n ? `${n} ${n === 1 ? "field needs" : "fields need"} your attention. Look for the red notes in the form.` : "The design needs a fix first." })));
  if (other.length) box.append(make("ul", { className: "reasons" }, ...other.map((t) => make("li", { textContent: t }))));
}

const NS = "http://www.w3.org/2000/svg";
function svg(tag, attrs, text) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (text !== undefined) e.textContent = text;
  return e;
}
const FILL = { PASS: "#17704c", SLUGGISH: "#5a4fa3", DYNAMIC: "#c2570c", CATASTROPHIC: "#b3261e", CANT: "url(#hatch)" };
function row(c) {
  const pass = c.scale.find((z) => z.label === "PASS"), { from, to } = pass;
  const limit = from !== null && to !== null ? `${num(from)} to ${num(to)}` : from !== null ? `at least ${num(from)}` : `at most ${num(to)}`;
  const unit = c.unit === "x" ? "×" : c.unit === "deg" ? "°" : c.unit === "% chord" ? "% of chord" : c.unit ? " " + c.unit : "";
  const el = make("div", { className: "check" },
    make("h3", { textContent: c.title }, make("span", { textContent: `Pass: ${limit}${unit}` })),
    bar(c, limit), make("strong", { className: css(c.verdict), textContent: tidy(c.words) }));
  if (c.note) el.append(make("p", { className: "note", textContent: c.note }));
  return el;
}
function bar(c, limit) {
  const s = svg("svg", { class: "bar", role: "img", "aria-label": c.best === null ? "No number available" : `Best guess ${num(c.best)}, likely between ${num(c.low)} and ${num(c.high)}. Passes at ${limit}. ${c.words}.` });
  if ([c.low, c.best, c.high].includes(null)) return s;
  const edges = c.scale.map((z) => z.from).filter((v) => v !== null), pass = c.scale.find((z) => z.label === "PASS");
  // Show the pass zone, plus any other line close enough to matter.
  const near = edges.filter((v) => v === pass.from || v === pass.to || (v >= c.low - (c.high - c.low) && v <= c.high + (c.high - c.low)));
  const marks = [c.low, c.high, ...near];
  let a = Math.min(...marks), b = Math.max(...marks);
  const pad = (b - a) * 0.13 || 1; a -= pad; b += pad;
  const at = (v) => (v - a) / (b - a) * 100, pc = (v) => v.toFixed(2) + "%";
  const lo = pass.from === null ? 0 : at(pass.from), hi = pass.to === null ? 100 : at(pass.to);
  s.append(svg("defs", {}));
  s.firstChild.innerHTML = '<pattern id="hatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="7" height="7" fill="#b9c4cc"/><rect width="2.6" height="7" fill="#4a5a66"/></pattern>';
  s.append(svg("rect", { x: 0, y: 17, width: "100%", height: 12, fill: "#d3dee5" }),
    svg("rect", { x: pc(lo), y: 17, width: pc(hi - lo), height: 12, fill: "#a9c3d3" }));
  s.append(svg("rect", { x: pc(at(c.low)), y: 17, width: pc(Math.max(at(c.high) - at(c.low), 0.6)), height: 12, fill: FILL[css(c.verdict)], opacity: c.certain ? 1 : 0.72 }));
  const own = (v) => v === pass.from || v === pass.to;
  for (const v of near) {
    if (!own(v) && near.some((o) => own(o) && Math.abs(at(o) - at(v)) < 7)) continue; // their numbers would overlap
    s.append(svg("line", { x1: pc(at(v)), x2: pc(at(v)), y1: 12, y2: 34, stroke: "#16324a", "stroke-width": 2 }),
      svg("text", { x: pc(at(v)), y: 45, "text-anchor": "middle", class: "lim" }, num(v)));
  }
  s.append(svg("line", { x1: pc(at(c.best)), x2: pc(at(c.best)), y1: 14, y2: 32, stroke: "#fff", "stroke-width": 5 }),
    svg("line", { x1: pc(at(c.best)), x2: pc(at(c.best)), y1: 14, y2: 32, stroke: "#1b2d3b", "stroke-width": 2 }),
    svg("text", { x: pc(at(c.best)), y: 10, "text-anchor": "middle" }, num(c.best)));
  return s;
}
function plot(points) {
  const W = 640, H = 170, L = 44, B = 30, end = points[points.length - 1][0];
  const top = Math.max(1, ...points.map((p) => p[1])), low = Math.min(-0.25, ...points.map((p) => p[1]));
  const x = (t) => L + t / end * (W - L - 12), y = (v) => 10 + (top - v) / (top - low) * (H - B - 10);
  const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, class: "plot", role: "img", "aria-label": `Nose angle over ${num(end)} seconds after a bump, starting at full tilt and ending near ${num(points[points.length - 1][1])} of it.` });
  s.append(svg("line", { x1: L, x2: W - 12, y1: y(0), y2: y(0), stroke: "#7f96a5", "stroke-width": 1.5, "stroke-dasharray": "6 5" }),
    svg("text", { x: L - 8, y: y(0) + 5, "text-anchor": "end" }, "level"), svg("text", { x: L - 8, y: y(1) + 9, "text-anchor": "end" }, "up"));
  const step = [0.05, 0.1, 0.2, 0.5, 1, 2].find((v) => end / v <= 7) || 2;
  for (let t = 0; t <= end + 1e-9; t += step) s.append(svg("line", { x1: x(t), x2: x(t), y1: H - B, y2: H - B + 5, stroke: "#526777" }), svg("text", { x: x(t), y: H - 8, "text-anchor": "middle" }, `${num(Number(t.toFixed(2)))} s`));
  s.append(svg("path", { d: points.map(([t, v], i) => `${i ? "L" : "M"}${x(t).toFixed(1)} ${y(v).toFixed(1)}`).join(""), fill: "none", stroke: "#1f5fa8", "stroke-width": 3, "stroke-linejoin": "round" }));
  return s;
}
function stressTable(rows) {
  const body = make("tbody");
  for (const r of rows) {
    const worst = r.checks.filter((c) => c.verdict === r.verdict && c.certain === r.certain && c.verdict !== "PASS").map((c) => c.title);
    const th = make("th", { textContent: r.scenario }); th.scope = "row";
    body.append(make("tr", {}, th, make("td", {}, make("strong", { className: css(r.verdict), textContent: tidy(r.words) })),
      make("td", { textContent: r.outside_model.length ? "Outside what the model covers" : worst.join(", ") || "Nothing" })));
  }
  const head = make("tr", {}, ...["Scenario", "Label", "Decided by"].map((t) => make("th", { textContent: t, scope: "col" })));
  return make("div", {}, make("h3", { textContent: "Stress test" }), make("table", {}, make("thead", {}, head), body));
}

// --- Files, links, buttons ---
let toastTimer = 0;
function toast(text) { $("toast").textContent = text; clearTimeout(toastTimer); toastTimer = setTimeout(() => { $("toast").textContent = ""; }, 5000); }
const slug = () => ($("name").value.trim().toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "-").replace(/^-|-$/g, "") || "design");
function download(name, text) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  make("a", { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
const encode = (t) => btoa(String.fromCharCode(...new TextEncoder().encode(t))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const decode = (t) => new TextDecoder().decode(Uint8Array.from(atob(t.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0)));

$("name").addEventListener("input", changed);
$("form").addEventListener("submit", (e) => e.preventDefault());
$("open").addEventListener("click", () => $("file").click());
$("file").addEventListener("change", async () => {
  const f = $("file").files[0];
  $("file").value = "";
  if (!f) return;
  try { load(JSON.parse(await f.text())); toast(`Opened ${f.name}`); } catch { toast(`${f.name} is not a design file. Open a .json file saved from here or from a Claude chat.`); }
});
$("save").addEventListener("click", () => download(slug() + ".json", file()));
for (const page of ["fly", "compare"]) $(page).addEventListener("click", () => { location.href = `${page}.html#design=` + encode(JSON.stringify(nested())); });
$("share").addEventListener("click", async () => {
  const link = location.href.split("#")[0] + "#design=" + encode(JSON.stringify(nested()));
  try { await navigator.clipboard.writeText(link); toast("Link copied. It holds the whole design."); } catch { location.hash = link.split("#")[1]; toast("Copy the link from the address bar."); }
});
$("examples").addEventListener("change", async (e) => {
  const name = e.target.value;
  e.target.value = "";
  if (name) load(await (await fetch("examples/" + name)).json());
});
const press = (v) => document.querySelectorAll("[data-view]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.view === v));
document.querySelectorAll("[data-view]").forEach((b) => b.addEventListener("click", () => { press(b.dataset.view); view.look(b.dataset.view); }));
view.onturn(() => press("3d"));

function fromLink() {
  const m = /^#design=([\w-]+)$/.exec(location.hash);
  if (!m) return false;
  history.replaceState(null, "", location.pathname + location.search);
  try { load(JSON.parse(decode(m[1]))); return true; } catch { toast("That link is damaged, so its design could not be opened."); return false; }
}
addEventListener("hashchange", fromLink);

const [groups, manifest] = await Promise.all(["fields.json", "manifest.json"].map(async (u) => (await fetch(u)).json()));
buildForm(groups);
for (const x of manifest.examples) $("examples").append(make("option", { value: x.file, textContent: `${x.name}: ${x.label}` }));
if (!fromLink()) {
  let saved = null;
  try { saved = JSON.parse(localStorage.getItem(STORE)); } catch { /* none, or a private window */ }
  load(saved || await (await fetch("examples/trainer.json")).json());
}
