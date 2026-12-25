// Compare two designs: the referee's checks side by side, and four identical tests in the game's motion code.
import { apart, trials } from "./trials.js";

const $ = (id) => document.getElementById(id);
const make = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const css = (v) => (v === "CAN'T SAY" ? "CANT" : v), tidy = (t) => t.replace("'", "’");
const num = (x) => (x === null ? "n/a" : String(Number(x.toPrecision(3))));
const STORE = "aeronaut.compare", SIDES = ["a", "b"];
let fields = {};
const designs = { a: null, b: null }, answers = { a: null, b: null };

// --- The solver ---
const worker = new Worker("worker.js", { type: "module" }), waiting = new Map();
let nextId = 1, ready = false, version = 0;
const ask = (kind, text) => new Promise((done) => { waiting.set(nextId, done); worker.postMessage({ id: nextId++, kind, text }); });
const tell = (text, bar = false) => { $("status").hidden = false; $("loadText").textContent = text; $("progress").hidden = !bar; };
worker.onerror = (e) => tell(`The solver did not start: ${e.message || "the browser could not run it"}.`);
worker.onmessage = ({ data }) => {
  if (data.kind === "downloading") tell("Downloading about 48 MB, once. Later visits use the copy your browser keeps.", true);
  else if (data.kind === "progress") $("progress").value = data.percent;
  else if (data.kind === "ready") { ready = true; run(); }
  else if (data.kind === "broken") tell(`The solver did not start: ${data.text}. Check your connection, then reload the page.`);
  else { waiting.get(data.id)(data.crash ? { ok: false, problems: [`The solver stopped: ${data.crash}`], questions: [] } : data.answer); waiting.delete(data.id); }
};

async function run() {
  const mine = ++version;
  try { localStorage.setItem(STORE, JSON.stringify(designs)); } catch { /* private window */ }
  $("out").hidden = true;
  for (const s of SIDES) {
    const S = s.toUpperCase(), d = designs[s];
    $("name" + S).textContent = d ? (typeof d.name === "string" && d.name) || "No name" : s === "a" ? "First design" : "Second design";
    $("label" + S).textContent = "";
  }
  if (!ready) return;
  if (!designs.a || !designs.b) return tell("Choose two designs to compare.");
  tell("Checking both designs.");
  const wrong = [];
  for (const s of SIDES) {
    const text = JSON.stringify(designs[s]), checked = await ask("check", text), flown = checked.ok ? await ask("fly", text) : checked;
    if (mine !== version) return;
    if (checked.ok) {
      const r = checked.result;
      $("label" + s.toUpperCase()).replaceChildren(make("span", { className: css(r.verdict), textContent: tidy(r.words) }));
    }
    if (!flown.ok) wrong.push(`${$("name" + s.toUpperCase()).textContent}: ${flown.problems.concat(flown.questions.map((q) => q.replace(/^[^:]*: /, ""))).join(" ")}`);
    else answers[s] = { result: checked.result, model: flown.model, ...trials(flown.model) };
  }
  if (wrong.length) return tell(wrong.join(" "));
  $("status").hidden = true;
  show(answers.a, answers.b);
}

// --- The four tests ---
const TESTS = [
  { key: "pull", line: "pull", title: "Pull the nose up for 1 second, then let go", axis: "Nose, degrees", unit: "°", x: "s", least: 2,
    say: "nose rise after a 1 second pull", read: (n) => `rises ${num(n.pull)}°${n.after > 2 ? `, then ${num(n.after)}° more after letting go` : ""}` },
  { key: "swing", line: "gust", title: "A half-second gust from the side", axis: "Sideways angle, degrees", unit: "°", x: "s", least: 1,
    say: "sideways swing after a gust", read: (n) => `swings ${num(n.swing)}° after the gust has passed` },
  { key: "bank", line: "bank", title: "Half a second of roll control", axis: "Bank, degrees", unit: "°", x: "s", least: 2,
    say: "bank from the same roll control", read: (n) => `banks ${num(n.bank)}° in half a second` },
  { key: "run", line: "run", title: "Take-off at full power", axis: "Speed, m/s", unit: " m", x: "m", least: 2,
    say: "take-off run", read: (n) => (n.run === null ? "never leaves the ground" : `leaves the ground after ${num(n.run)} m`) },
];
const alike = (t, a, b) => a !== null && b !== null && (Math.abs(a - b) < t.least || apart(a, b) < 0.05);

function show(a, b) {
  const out = $("out");
  out.hidden = false;
  out.replaceChildren();
  const ranked = TESTS.filter((t) => !alike(t, a.numbers[t.key], b.numbers[t.key])).sort((p, q) => apart(a.numbers[q.key], b.numbers[q.key]) - apart(a.numbers[p.key], b.numbers[p.key]));
  const value = (t, n) => (n[t.key] === null ? "none" : num(n[t.key]) + t.unit), top = ranked[0];
  out.append(make("p", { className: "gist", textContent: top ? `Biggest difference: ${top.say}, ${value(top, a.numbers)} for the first and ${value(top, b.numbers)} for the second.` : "These two would feel almost the same to fly." }));
  out.append(make("p", { className: "changed", textContent: changes() }));
  out.append(make("div", { className: "charts" }, ...TESTS.map((t) => make("section", { className: "chart" }, make("h3", { textContent: t.title }),
    make("p", { textContent: t.axis }), chart(t, a.lines[t.line], b.lines[t.line]),
    make("p", { className: "read", textContent: `First ${t.read(a.numbers)}. Second ${t.read(b.numbers)}.` })))));
  out.append(checks(a, b));
  out.append(make("p", { className: "fine", textContent: "The tests use the flying game’s motion, with nobody correcting, so they compare two designs and do not predict exact flight. Control strength is estimated the same way for every design. They decide no label. The checks above are the referee’s own best guesses and labels." }));
  const guessed = [...new Set([...a.model.guesses, ...b.model.guesses])];
  if (guessed.length) out.append(make("p", { className: "fine", textContent: `Estimated in at least one of them: ${guessed.join(", ")}.` }));
}

// What differs between the two files, in the words of the checker's form.
const flat = (o, before = "", out = {}) => { for (const [k, v] of Object.entries(o)) if (v && typeof v === "object" && !Array.isArray(v)) flat(v, before + k + ".", out); else out[before + k] = v; return out; };
function changes() {
  const a = flat(designs.a), b = flat(designs.b), part = (k) => (/^(wing|tail|fin)\./.exec(k)?.[1] ?? "");
  const keys = [...new Set([...Object.keys(a), ...Object.keys(b)])].filter((k) => k !== "name" && k !== "assumed" && JSON.stringify(a[k]) !== JSON.stringify(b[k]));
  const listed = keys.includes("parts");
  if (listed) for (const k of ["mass_kg", "cg_x_m"]) if (keys.includes(k)) keys.splice(keys.indexOf(k), 1); // they follow from the list
  if (!keys.length) return "The two designs have the same values.";
  const show = (v, u) => (v === undefined || v === null ? "not given" : `${v}${u ? " " + u : ""}`);
  const said = keys.slice(0, 5).map((k) => { if (k === "parts") return a[k] && b[k] ? "the parts list" : "only one has a parts list"; const f = fields[k] || { label: k }; const name = part(k) && !f.label.toLowerCase().includes(part(k)) ? `${part(k)} ${f.label.toLowerCase()}` : f.label.toLowerCase(); return `${name} from ${show(a[k], f.unit)} to ${show(b[k], f.unit)}`; });
  return `Different: ${said.join("; ")}${keys.length > 5 ? `; and ${keys.length - 5} more` : ""}.`;
}

function checks(a, b) {
  const body = make("tbody"), cell = (c) => make("td", {}, ...(c ? [make("span", { className: css(c.verdict), textContent: tidy(c.words) }),
    make("small", { textContent: c.best === null ? "no number" : `${num(c.best)}${c.unit === "x" ? "×" : c.unit === "deg" ? "°" : c.unit === "% chord" ? "% of chord" : c.unit.startsWith("%") ? c.unit : c.unit ? " " + c.unit : ""}` })] : [make("small", { textContent: "Not checked" })]));
  const stall = make("th", { textContent: "Stall speed", scope: "row" });
  body.append(make("tr", {}, stall, ...[a, b].map((s) => make("td", { textContent: `${num(s.numbers.stall)} m/s` }))));
  const keys = [...new Set([...a.result.checks, ...b.result.checks].map((c) => c.key))];
  for (const k of keys) {
    const [p, q] = [a, b].map((s) => s.result.checks.find((c) => c.key === k));
    body.append(make("tr", {}, make("th", { textContent: (p || q).title, scope: "row" }), cell(p), cell(q)));
  }
  const head = make("tr", {}, ...["Check", "First", "Second"].map((t) => make("th", { textContent: t, scope: "col" })));
  return make("section", { className: "sides" }, make("h3", { textContent: "The referee’s checks" }), make("table", {}, make("thead", {}, head), body));
}

const NS = "http://www.w3.org/2000/svg";
function svg(tag, attrs, text) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (text !== undefined) e.textContent = text;
  return e;
}
const round = (span, parts) => { const raw = span / parts, p = 10 ** Math.floor(Math.log10(raw)); return [1, 2, 5, 10].find((k) => k * p >= raw) * p; };
function chart(t, a, b) {
  const W = 480, H = 230, L = 44, B = 28, all = [...a, ...b], end = Math.max(...all.map((p) => p[0])) || 1;
  // A design that runs away would squash the other line flat, so the picture stops at 90 degrees.
  const cap = t.x === "s" ? 90 : Infinity, ys = all.map((p) => Math.max(-cap, Math.min(cap, p[1])));
  let high = Math.max(0, ...ys), low = Math.min(0, ...ys);
  const step = round(Math.max(high - low, 1), 5);
  high = Math.ceil(high / step - 1e-9) * step; low = Math.floor(low / step + 1e-9) * step;
  const x = (v) => L + v / end * (W - L - 14), y = (v) => 10 + (high - v) / (high - low) * (H - B - 10);
  const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `${t.title}. The text below gives the result for each design.` });
  for (let v = low; v <= high + step / 2; v += step) s.append(svg("line", { x1: L, x2: W - 14, y1: y(v), y2: y(v), stroke: Math.abs(v) < step / 2 ? "#7f96a5" : "#d9e3e9", "stroke-width": 1.2 }),
    svg("text", { x: L - 7, y: y(v) + 5, "text-anchor": "end" }, num(Math.abs(v) < step / 2 ? 0 : v)));
  const gap = round(end, 5);
  for (let v = 0; v <= end + 1e-9; v += gap) s.append(svg("text", { x: x(v), y: H - 8, "text-anchor": "middle" }, `${num(v)} ${t.x}`));
  for (const [line, look] of [[a, { stroke: "#1f5fa8" }], [b, { stroke: "#c2500a", "stroke-dasharray": "9 5" }]]) {
    const inside = line.slice(0, 1 + (line.findIndex((p) => Math.abs(p[1]) > cap) + 1 || line.length));
    s.append(svg("path", { d: inside.map(([u, v], i) => `${i ? "L" : "M"}${x(u).toFixed(1)} ${y(Math.max(-cap, Math.min(cap, v))).toFixed(1)}`).join(""), fill: "none", "stroke-width": 3, "stroke-linejoin": "round", ...look }));
  }
  return s;
}

// --- Choosing the designs ---
const sound = (d) => { if (!d || typeof d !== "object" || Array.isArray(d)) throw new Error("not a design"); return d; };
const set = (side, d) => { designs[side] = sound(d); run(); };
let toastTimer = 0, side = "a";
const toast = (text) => { $("toast").textContent = text; clearTimeout(toastTimer); toastTimer = setTimeout(() => { $("toast").textContent = ""; }, 5000); };
const example = async (f) => (await fetch("examples/" + f)).json();
for (const s of SIDES) {
  const S = s.toUpperCase();
  $("open" + S).addEventListener("click", () => { side = s; $("file").click(); });
  $("select" + S).addEventListener("change", async (e) => { const f = e.target.value; e.target.value = ""; if (f) set(s, await example(f)); });
}
$("file").addEventListener("change", async () => {
  const f = $("file").files[0]; $("file").value = "";
  if (!f) return;
  try { set(side, JSON.parse(await f.text())); } catch { toast("That is not a design file. Open a .json file saved from the checker or a Claude chat."); }
});
$("swap").addEventListener("click", () => { [designs.a, designs.b] = [designs.b, designs.a]; run(); });

for (const g of await (await fetch("fields.json")).json()) for (const f of g.fields) fields[f.key] = f;
for (const x of (await (await fetch("manifest.json")).json()).examples) for (const S of ["A", "B"]) $("select" + S).append(make("option", { value: x.file, textContent: `${x.name}: ${x.label}` }));
try { const old = JSON.parse(localStorage.getItem(STORE)) || {}; for (const s of SIDES) if (old[s]) designs[s] = sound(old[s]); } catch { /* none, damaged, or a private window */ }
const decode = (t) => new TextDecoder().decode(Uint8Array.from(atob(t.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0)));
const link = /^#design=([\w-]+)$/.exec(location.hash);
if (link) { // from the checker: keep the first design, and put this one beside it
  try {
    const d = sound(JSON.parse(decode(link[1])));
    if (!designs.a) designs.a = d; else if (JSON.stringify(designs.a) !== JSON.stringify(d)) designs.b = d;
  } catch { toast("That link holds no design."); }
  history.replaceState(null, "", location.pathname);
}
if (!designs.a) designs.a = await example("trainer.json");
if (!designs.b) designs.b = await example(designs.a.name === "Student trainer" ? "nose_heavy.json" : "trainer.json");
run();
