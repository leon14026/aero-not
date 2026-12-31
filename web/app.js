import { findDesign } from "./paste.js";
import { slicePanel } from "./slice.js";
import { BANDS, FLOW, createView } from "./view.js";

const $ = (id) => document.getElementById(id);
const make = (tag, props = {}, ...kids) => {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...kids);
  return e;
};
const css = (v) => (v === "CAN'T SAY" ? "CANT" : v);
const tidy = (t) => t.replaceAll("'", "’");
const num = (x) => (x === null ? "n/a" : Math.abs(x) >= 1000 ? Math.round(x).toLocaleString("en") : String(Number(x.toPrecision(3))));
const STORE = "aeronaut.design";

let design = {}, inputs = {}, extras = {}, parts = [], last = null, ready = false, broken = false;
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
  const out = {}, listed = parts.length ? { parts } : {};
  for (const [k, v] of Object.entries({ name: $("name").value.trim() || undefined, ...design, ...extras, ...listed })) {
    if ((parts.length && FROM_PARTS.includes(k)) || (k === "thrust_n" && powered())) continue;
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
  const flat = flatten(raw);
  let marked = Array.isArray(flat.assumed) ? flat.assumed : [];
  design = {}; extras = {};
  $("name").value = typeof flat.name === "string" ? flat.name : "";
  for (const [k, f] of Object.entries(inputs)) {
    f.input.value = flat[k] ?? "";
    f.guess.setAttribute("aria-pressed", marked.includes(k));
    if (flat[k] !== undefined && flat[k] !== null) design[k] = flat[k];
  }
  parts = Array.isArray(flat.parts) ? flat.parts.filter((p) => p && typeof p === "object").map((p) => ({ ...p })) : [];
  // "parts" with no part marked means the whole list is a guess. Marking each one lets the buttons take them off one by one.
  if (parts.length && marked.includes("parts")) {
    if (!parts.some((p) => p.guess === true)) for (const p of parts) p.guess = true;
    marked = marked.filter((k) => k !== "parts");
  }
  $("partsBox").open = parts.length > 0;
  drawParts();
  // Fields this page does not know are kept, so the solver can point them out.
  for (const [k, v] of Object.entries(flat)) if (!inputs[k] && k !== "parts" && k !== "name" && k !== "assumed") extras[k] = v;
  extras.assumed = marked;
  changed();
}

function buildForm(groups) {
  for (const g of groups) {
    const box = make("details", { open: !g.closed }, make("summary", { textContent: g.title }));
    for (const f of g.fields) {
      const id = "f-" + f.key.replace(".", "-");
      const input = f.options ? make("select", { id }, make("option", { value: "", textContent: "not given" }), ...f.options.map((o) => make("option", { value: o, textContent: o })))
        : make("input", { id, type: f.text ? "text" : "number", step: "any", placeholder: f.default ?? "" });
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

// --- The parts list ---
const FROM_PARTS = ["mass_kg", "cg_x_m"];
const powered = () => Object.keys(design).some((k) => k.startsWith("power.") && design[k] !== undefined && design[k] !== "");
function drawParts() {
  const cell = (p, key, label, unit, scale, step) => {
    const input = make("input", { type: "number", step: "any", value: Number.isFinite(p[key]) ? Number((p[key] * scale).toPrecision(6)) : "" });
    input.addEventListener("input", () => { if (input.value.trim() === "") delete p[key]; else p[key] = Number((Number(input.value) / scale).toPrecision(9)); changed(); });
    input.addEventListener("keydown", (e) => {
      const way = { ArrowUp: 1, ArrowDown: -1 }[e.key];
      if (!way) return;
      e.preventDefault(); input.value = Number(((Number(input.value) || 0) + way * step).toFixed(4)); input.dispatchEvent(new Event("input"));
    });
    return make("label", {}, make("span", { textContent: `${label}, ${unit}` }), input);
  };
  $("parts").replaceChildren(...parts.map((p, i) => {
    const name = make("input", { type: "text", maxLength: 60, value: typeof p.name === "string" ? p.name : "", placeholder: `Part ${i + 1}` });
    name.setAttribute("aria-label", `Name of part ${i + 1}`);
    name.addEventListener("input", () => { p.name = name.value; changed(); });
    const guess = make("button", { type: "button", className: "guess", textContent: "?", title: "Mark this part as a guess" });
    guess.setAttribute("aria-label", "This part is a guess"); guess.setAttribute("aria-pressed", p.guess === true);
    guess.addEventListener("click", () => { if (p.guess) delete p.guess; else p.guess = true; guess.setAttribute("aria-pressed", p.guess === true); changed(); });
    const drop = make("button", { type: "button", className: "guess", textContent: "×", title: "Remove this part" });
    drop.setAttribute("aria-label", `Remove part ${i + 1}`);
    drop.addEventListener("click", () => { parts.splice(i, 1); drawParts(); changed(); });
    return make("div", { className: "part" }, make("div", { className: "who" }, name, guess, drop),
      make("div", { className: "nums" }, cell(p, "mass_kg", "Weight", "g", 1000, 1), cell(p, "x_m", "Position", "m", 1, 0.005), cell(p, "length_m", "Length", "m", 1, 0.01)));
  }));
  for (const k of FROM_PARTS) { // these come from the list while there is one
    const f = inputs[k];
    f.input.disabled = f.guess.disabled = parts.length > 0;
    if (!parts.length) f.input.value = design[k] ?? "";
  }
  if (!parts.length) inputs.pitch_inertia_kg_m2.input.placeholder = "";
}
$("addPart").addEventListener("click", () => { parts.push({ name: "" }); drawParts(); changed(); $("parts").lastElementChild.querySelector("input").focus(); });
$("usualParts").addEventListener("click", () => { // names and places from the drawing; the weights are left for the owner
  const v = (k, d) => (Number.isFinite(design[k]) ? design[k] : d), r = (x) => Number(x.toFixed(3));
  const chord = v("wing.root_chord_m", 0.25), tail = v("tail.x_m", 0.8), tc = v("tail.chord_m", 0.15), long = v("length_m", tail + tc + chord), nose = Math.max(tail + tc, v("fin.x_m", tail) + v("fin.chord_m", 0)) - long;
  const have = new Set(parts.map((p) => String(p.name).toLowerCase()));
  for (const [name, x, length] of [["Wing", chord * 0.42, chord], ["Tail", tail + tc / 2, tc], ["Fin and rudder", v("fin.x_m", tail) + v("fin.chord_m", tc) / 2, v("fin.chord_m", tc)], ["Body", nose + long / 2, long],
    ["Motor and propeller", nose + 0.03, 0.06], ["Speed controller", nose * 0.6, 0.06], ["Battery", nose * 0.45, 0.12], ["Receiver", chord * 0.3, 0.04], ["Servos", chord, 0.03], ["Landing gear", chord * 0.5, 0.1]])
    if (!have.has(name.toLowerCase())) parts.push({ name, x_m: r(x), length_m: r(length) });
  drawParts(); changed();
});

// --- Checking ---
let timer = 0, version = 0, busy = false;
function changed() {
  version++;
  $("verdict").classList.add("stale");
  const motor = powered(), push = inputs.thrust_n.input; // the motor sets the thrust while it is filled in
  inputs.thrust_n.guess.disabled = push.disabled = motor;
  push.placeholder = motor ? "motor" : "";
  push.value = motor ? "" : design.thrust_n ?? "";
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
    tailIncidence: v("tail.incidence_deg", 0), tailAirfoil: String(design["tail.airfoil"] || "naca0012").toLowerCase(), cg: parts.length ? last?.result.balance.cg_x_m ?? 0 : v("cg_x_m", 0),
  };
  Object.assign(g, { finHeight: v("fin.height_m", 0), finChord: v("fin.chord_m", 0), finX: v("fin.x_m", g.tailX) });
  g.finZ = g.tailZ > 0.5 * g.finHeight ? 0 : g.tailZ;  // same rule as physics.fin_base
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
  $("partsError").textContent = "";
  if (parts.length) {
    const n = last?.result.balance;
    for (const [k, value] of [["mass_kg", n?.mass_kg], ["cg_x_m", n?.cg_x_m]]) inputs[k].input.value = value ?? "";
    inputs.pitch_inertia_kg_m2.input.placeholder = n ? num(n.pitch_inertia_kg_m2) : "";
    drawing();
  }
  paint(answer.ok ? answer.loads : null, answer.ok);
  view.neutral(answer.ok ? answer.result.numbers.neutral_point_x_m : null);
  $("npKey").hidden = !answer.ok;
  if (!answer.ok) return showProblems(box, answer);

  const r = answer.result, list1 = (ok) => r.checks.filter(ok).map((c) => c.title.replace(/^./, (x) => x.toLowerCase())).join(", ");
  const why = r.outside_model.length ? "This design is outside what the model covers, so no check can be trusted."
    : r.verdict === "PASS" ? r.meaning
    : `${tidy(r.meaning)} Because of: ${list1((c) => c.verdict === r.verdict && c.certain === r.certain)}.`;
  const other = r.guess && r.guess.exact && r.guess.if_exact !== r.words;
  box.append(make("div", { className: "headline" }, make("h2", { className: css(r.verdict), textContent: tidy(r.words) }), make("p", { textContent: why }),
    ...(other ? [make("p", { className: "guessed exact" }, "If your guessed weights turn out right: ", make("strong", { textContent: tidy(r.guess.if_exact) }), ". The label above allows for them being off.")] : [])));
  if (r.outside_model.length) box.append(make("ul", { className: "reasons" }, ...r.outside_model.map((t) => make("li", { textContent: t }))));
  for (const c of r.checks) box.append(row(c));
  if (r.guess) box.append(make("p", { className: "guessed", textContent: tidy(r.guess.text + (other ? "" : " " + r.guess.exact)) }));
  const todo = nextSteps(r.next);
  if (todo) box.append(todo);
  box.append(make("p", { className: "key", textContent: "Each bar is the likely range, with a tick at the best guess. The shaded zone is where it passes. Ranges for airfoil lift and drag come from wind tunnel tests (the UIUC Low-Speed Airfoil Test program), and those for pitch and sideways stability from whole aircraft; the rest are engineering estimates." }));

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
  const rest = r.assumed.filter((k) => !(r.guess && ["parts", "mass_kg", "cg_x_m"].includes(k))); // the ranges already allow for those
  if (rest.length) notes.append(make("p", { className: "guessed", textContent: `Guessed: ${rest.map((k) => (/^(wing|tail|fin)/.exec(k)?.[0] ?? "") + " " + (inputs[k]?.label.toLowerCase() ?? (k === "parts" ? "some weights in the parts list" : k))).join(", ").replace(/ +/g, " ").trim()}. The label is only as good as these.` }));
  box.append(make("div", { className: "after" }, make("div", {}, make("h3", { textContent: "Key numbers" }), list), notes));

  box.append(balancePanel(r.balance));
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

function nextSteps({ fill, change, own }) {
  const lists = [["To make the answer firmer", fill.length ? fill : own ? [own] : []], ["To move it away from its limits, try one of these. It is checked again as you type", change]].filter(([, rows]) => rows.length);
  return lists.length ? make("section", { className: "next" }, make("h3", { textContent: "What to do next" }),
    ...lists.flatMap(([title, rows]) => [make("h4", { textContent: title }), make("ul", {}, ...rows.map((t) => make("li", { textContent: tidy(t) })))])) : null;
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
  const other = [], all = problems;
  const mark = (k, text) => {
    const f = inputs[k];
    if (!f) return other.push(text);
    f.box.open = true; f.row.classList.add("bad"); f.input.setAttribute("aria-invalid", "true"); f.error.textContent = text;
  };
  const listed = questions.filter((q) => q.startsWith("parts: ")).map((q) => q.slice(7).replace(" weigh, in kg?", " weigh, in grams?")).concat(problems.filter((p) => /^(Part '|The parts )/.test(p)));
  if (listed.length) {
    $("partsBox").open = true;
    $("partsError").textContent = listed.slice(0, 4).join(" ") + (listed.length > 4 ? ` And ${listed.length - 4} more.` : "");
  }
  questions = questions.filter((q) => !q.startsWith("parts: "));
  problems = problems.filter((p) => !listed.includes(p));
  for (const q of questions) { const i = q.indexOf(": "); mark(q.slice(0, i), q.slice(i + 2)); }
  for (const p of problems) {
    const bad = /^Airfoil '(.+?)' was/.exec(p)?.[1]; // the solver names the airfoil, not the field
    if (bad) {
      for (const k of ["wing.airfoil", "tail.airfoil"]) if (String(design[k] || "").trim().toLowerCase() === bad) mark(k, p);
    } else mark(/^'([^']+)'/.exec(p)?.[1], p.replace(/^'([^']+)'/, (m, k) => inputs[k]?.label || m));
  }
  const n = box.ownerDocument.querySelectorAll(".field.bad").length;
  box.append(make("div", { className: "headline" }, make("h2", { textContent: "Not checked yet" }),
    make("p", { textContent: listed.length ? "The parts list is not finished. Look for the red note under it." : n ? `${n} ${n === 1 ? "field needs" : "fields need"} your attention. Look for the red notes in the form.` : "The design needs a fix first." })));
  if (other.length) box.append(make("ul", { className: "reasons" }, ...other.map((t) => make("li", { textContent: t }))));
  // The form has no place for these, so without this button they could not be removed.
  const strange = all.map((p) => ({ field: /^Unknown field '(.+?)'\./.exec(p)?.[1], guess: /^Unknown field '(.+?)' in 'assumed'/.exec(p)?.[1], part: /^Part '.*' has an unknown field '(.+)'\.$/.exec(p)?.[1] }))
    .filter((x) => x.field || x.guess || x.part);
  if (!strange.length) return;
  const drop = make("button", { type: "button", textContent: "Leave out what Aeronaut does not know" });
  drop.addEventListener("click", () => {
    for (const { field, guess, part } of strange) {
      if (field) delete extras[field];
      if (guess) extras.assumed = extras.assumed.filter((k) => k !== guess);
      if (part) for (const x of parts) delete x[part];
    }
    changed();
  });
  box.append(make("div", { className: "buttons" }, drop));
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
// --- Weight and balance ---
function balancePanel(b) {
  const box = make("section", { className: "motion balance" }, make("h3", { textContent: "Weight and balance" }));
  const room = b.window_x_m, mm = (x) => `${Math.round(x * 1000)} mm`;
  box.append(make("p", { textContent: !room ? "No balance point passes the stability check for certain."
    : `The balance point is at ${mm(b.cg_x_m)}. The stability check passes for certain from ${mm(room[0])} to ${mm(room[1])}, so ${b.side === "inside"
      ? `you have ${mm(b.cg_x_m - room[0])} of room forward and ${mm(room[1] - b.cg_x_m)} back.` : b.side === "ahead" ? `it is ${mm(room[0] - b.cg_x_m)} too far forward to be certain.` : `it is ${mm(b.cg_x_m - room[1])} too far back to be certain.`}` }));
  if (!b.parts) { box.append(make("p", { className: "fineprint", textContent: "Fill in the parts list to see which parts matter most, and what to move." })); return box; }
  box.append(balancePlot(b));
  const off = b.side === "ahead" || b.side === "behind", body = make("tbody");
  for (const p of [...b.parts].sort((x, y) => y.mass_kg - x.mass_kg)) {
    const th = make("th", { textContent: p.name + (p.guess ? " (guess)" : ""), scope: "row" });
    const cells = [`${num(p.mass_kg * 1000)} g`, `${Math.round(p.share_pct)}%`, `${Math.round(p.spread_pct)}%`, `${num(Number((p.cg_shift_per_cm * 1000).toPrecision(2)))} mm`];
    if (off) cells.push(p.shape ? "Part of the shape" : p.move_m === null ? "Cannot do it alone" : `Move ${mm(Math.abs(p.move_m))} ${p.move_m > 0 ? "back" : "forward"}`);
    body.append(make("tr", {}, th, ...cells.map((t) => make("td", { textContent: t }))));
  }
  const head = make("tr", {}, ...["Part", "Weight", "Share of weight", "Share of pitch inertia", "Balance shift per 10 mm moved", ...(off ? ["To fix the balance"] : [])].map((t) => make("th", { textContent: t, scope: "col" })));
  box.append(make("div", { className: "stress" }, make("table", {}, make("thead", {}, head), body)),
    make("p", { className: "fineprint", textContent: "Pitch inertia is how hard the nose is to start and stop moving. Parts far from the balance point count most. Height, glue and wiring are left out unless you list them." }));
  return box;
}
function balancePlot(b) { // the aircraft from the side as one line, nose on the left, with each part's weight as a circle
  const W = 640, H = 150, y = 74, ends = b.parts.flatMap((p) => [p.x_m - p.length_m / 2, p.x_m + p.length_m / 2]);
  const a = Math.min(b.nose_x_m ?? Infinity, ...ends), z = Math.max(b.end_x_m, ...ends), x = (v) => 24 + (v - a) / (z - a) * (W - 48);
  const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, class: "plot", role: "img", "aria-label": "Where the weight sits from nose to tail. The table below gives each part." });
  if (b.window_x_m) s.append(svg("rect", { x: x(b.window_x_m[0]), y: 14, width: Math.max(x(b.window_x_m[1]) - x(b.window_x_m[0]), 2), height: 118, fill: "#a9c3d3" }));
  s.append(svg("line", { x1: x(a), x2: x(z), y1: y, y2: y, stroke: "#7f96a5", "stroke-width": 2 }));
  const most = Math.max(...b.parts.map((p) => p.mass_kg)), low = [];
  for (const p of [...b.parts].sort((u, v) => v.mass_kg - u.mass_kg)) {
    const c = svg("circle", { cx: x(p.x_m), cy: y, r: Math.max(3, 30 * Math.sqrt(p.mass_kg / most)), fill: "#1f5fa8", "fill-opacity": 0.28, stroke: "#1f5fa8", "stroke-width": 1.5 });
    c.append(svg("title", {}, `${p.name}, ${num(p.mass_kg * 1000)} g`)); s.append(c);
  }
  [...b.parts].sort((u, v) => v.mass_kg - u.mass_kg).forEach((p) => { // name the heaviest where there is room
    const at = x(p.x_m), wide = p.name.length * 7 + 8;
    if (low.length < 6 && low.every(([o, w]) => Math.abs(o - at) > (w + wide) / 2) && at - wide / 2 > 0 && at + wide / 2 < W) { low.push([at, wide]); s.append(svg("text", { x: at, y: 122, "text-anchor": "middle" }, p.name)); }
  });
  s.append(svg("line", { x1: x(b.cg_x_m), x2: x(b.cg_x_m), y1: 14, y2: 104, stroke: "#16324a", "stroke-width": 3 }));
  s.append(svg("text", { x: 24, y: 144 }, "Nose"), svg("text", { x: W - 24, y: 144, "text-anchor": "end" }, "Tail"), svg("text", { x: x(b.cg_x_m), y: 11, "text-anchor": "middle" }, "Balance point"));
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
$("paste").addEventListener("click", async () => {
  $("answerError").textContent = "";
  $("chat").showModal();
  if (!$("request").textContent) $("request").textContent = await (await fetch("request.txt")).text();
});
$("copyRequest").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText($("request").textContent); toast("Prompt copied. Paste it into the chat."); $("copyRequest").textContent = "Copied. Copy again"; }
  catch { $("requestBox").open = true; getSelection().selectAllChildren($("request")); $("answerError").textContent = "The browser did not allow copying. The prompt is selected above: copy it yourself."; }
});
$("useAnswer").addEventListener("click", () => {
  const text = $("answer").value, found = findDesign(text, decode);
  $("answerError").textContent = found ? "" : !text.trim() ? "Paste the chat’s answer first." : text.includes("NUMBER") ? "That is the prompt itself. Send it to the chat, then paste what the chat answers."
    : "There is no design in that text that can be read. It should have a block that starts with { and ends with }. Ask the chat to send the JSON again.";
  if (!found) return;
  load(found);
  $("answer").value = "";
  $("chat").close();
  toast(`Opened ${$("name").value || "the design"}`);
});
$("closeChat").addEventListener("click", () => $("chat").close());
$("save").addEventListener("click", () => download(slug() + ".json", file()));
for (const page of ["fly", "analyze", "compare"]) $(page).addEventListener("click", () => { location.href = `${page}.html#design=` + encode(JSON.stringify(nested())); });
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
