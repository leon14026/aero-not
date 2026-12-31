// The Analyze page. Every number comes from the engine (aeronot/analysis.py); this file only draws it.
import { chart, num, svg } from "./charts.js";

const $ = (id) => document.getElementById(id);
const make = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const STORE = "aeronaut.design", BLUE = "#1f5fa8", ORANGE = "#c2500a", PURPLE = "#5a4fa3", GREEN = "#17704c", GREY = "#526777";
const two = (r) => `${num(r[0])} to ${num(r[1])}`, pct = (x) => `${Math.round(x * 100)}%`;

const worker = new Worker("worker.js", { type: "module" });
let ready = false, design = null, asked = 0, a = null, moves = [];
const tell = (text, bar = false) => { $("status").hidden = false; $("out").hidden = true; $("loadText").textContent = text; $("progress").hidden = !bar; };
worker.onerror = (e) => tell(`The solver did not start: ${e.message || "the browser could not run it"}.`);
worker.onmessage = ({ data }) => {
  if (data.kind === "downloading") tell("Downloading about 48 MB, once. Later visits use the copy your browser keeps.", true);
  else if (data.kind === "progress") $("progress").value = data.percent;
  else if (data.kind === "ready") { ready = true; run(); }
  else if (data.kind === "broken") tell(`The solver did not start: ${data.text}. Check your connection, then reload the page.`);
  else if (data.id !== asked) return;
  else if (data.crash) tell(`The solver stopped: ${data.crash}`);
  else if (!data.answer.ok) tell(`This design cannot be analyzed yet. ${data.answer.problems.concat(data.answer.questions.map((q) => q.replace(/^[^:]*: /, ""))).join(" ")}`);
  else show(data.answer);
};
function run() {
  if (!ready || !design) return;
  tell("Flying it at every speed.");
  worker.postMessage({ id: ++asked, kind: "analyze", text: JSON.stringify(design) });
}

const key = (...items) => make("p", { className: "key" }, ...items.map(([text, color, look, band]) => { const s = make("span", { textContent: text, className: band ? "band" : "" }); s.style.setProperty("--c", color); s.style.setProperty("--look", look || "solid"); return s; }));
const box = (title, axis, c, ...rest) => make("section", { className: "chart" }, make("h3", { textContent: title }), make("p", { textContent: axis }), c.svg, ...rest);

const under = (x, y, top) => { const keep = x.map((_, i) => i).filter((i) => y[i] !== null && y[i] <= top); return { x: keep.map((i) => x[i]), y: keep.map((i) => y[i]) }; };
// Flight time, distance and top speed. Returns what follows the speed slider.
function motorPart(t, x, marks) {
  $("motorFacts").replaceChildren(); $("motor").replaceChildren();
  if (!t) { $("motorText").textContent = "Fill in the motor, propeller and battery in the checker to see flight time, distance and top speed."; return []; }
  const c = t.cruise, s = t.still, end = (v) => (v === null ? "not able to hold level flight" : num(v));
  const likely = (r, unit) => `Likely ${end(r[0])} to ${end(r[2])}${unit}.`;
  const fact = (title, big, text) => make("div", {}, make("h3", { textContent: title }), make("strong", { textContent: big }), make("p", { textContent: text }));
  const add = (title, r, unit, extra) => $("motorFacts").append(fact(title, r ? `${num(r.value[1])} ${unit}` : "None", r ? `At ${num(r.speed)} m/s. ${likely(r.value, ` ${unit}`)}${extra || ""}` : "It cannot hold level flight."));
  add("Longest flight", t.longest, "min"); add("Farthest flight", t.farthest, "km");
  $("motorFacts").append(fact("In cruise", c.minutes[1] === null ? "None" : `${num(c.minutes[1])} min`, c.minutes[1] === null ? "Full throttle is not enough to cruise at this speed." : `${likely(c.minutes, " min")} ${num(c.km[1])} km. ${num(c.watts)} W from the battery, ${num(c.throttle_pct)}% throttle.`),
    fact("Top speed", t.top_speed[1] === null ? "None" : `${num(t.top_speed[1])} m/s`, t.top_speed[1] === null ? "It cannot hold level flight." : likely(t.top_speed, " m/s")));
  $("motorText").textContent = `Standing still at full throttle it pulls about ${num(s.thrust)} N, ${num(s.per_weight)} times its own weight, at ${num(s.amps)} A.`
    + (s.too_much ? ` That is over the motor's limit of ${num(s.limit)} A. Use a smaller propeller or fewer cells.` : s.limit ? ` The motor's limit is ${num(s.limit)} A.` : " Check that against the limits of your motor and speed controller.")
    + (t.make === "other" ? " The ranges are wide because the propeller is not marked as an APC: other makes with the same printed size can pull very differently." : "")
    + (t.notes.length ? ` Take extra care with ${t.notes.join(" and ")}.` : "");
  if (t.minutes[1].every((v) => v === null)) return [];
  const one = (r, label, title, axis) => {
    const ok = x.map((_, i) => i).filter((i) => r.every((k) => k[i] !== null)), pick = (k) => ok.map((i) => k[i]), best = under(x, r[1], Infinity);
    const ch = chart({ label, from: 0, lines: [{ ...best, color: BLUE }], band: ok.length ? { x: pick(x), low: pick(r[0]), high: pick(r[2]) } : null, marks });
    $("motor").append(box(title, axis, ch, key(["Best guess", BLUE], ["Likely range", BLUE, "solid", true])));
    return (i) => { if (r[1][i] === null) ch.hide(); else ch.move(x[i], [r[1][i]]); };
  };
  return [one(t.minutes, "Flight time against speed.", "Flight time", "Minutes, against speed in m/s"), one(t.km, "Distance against speed.", "Distance", "Kilometres, against speed in m/s")];
}

// Pale to dark as a part nears its limit, then red once it stalls.
const STEPS = ["#e3edf6", "#bfd5ea", "#8fb6da", "#5b92c5", "#2f6dab", "#174a80"], shade = (u) => (u >= 100 ? "#b3261e" : STEPS[Math.min(5, Math.floor(u / 100 * 6))]);
function planform(m, used) {
  const [span, root, tip, sweep] = m.wing, half = span / 2, back = half * Math.tan(sweep * Math.PI / 180), W = 480, k = (W - 20) / span;
  const front = Math.min(0, back), H = (Math.max(root, back + tip) - front) * k + 50, s = svg("svg", { viewBox: `0 0 ${W} ${H.toFixed(0)}`, role: "img", "aria-label": "The wing from above, coloured by how much of its lift limit each part uses. The text below gives the highest." });
  const n = m.span.length, edges = Array.from({ length: n + 1 }, (_, i) => (1 - Math.cos(Math.PI * i / n)) / 2); // the solver's own strips
  for (const side of [-1, 1]) for (let i = 0; i < n; i++) {
    const at = (f) => [W / 2 + side * f * half * k, 25 + (back * f - front) * k, (root + (tip - root) * f) * k], [x0, y0, c0] = at(edges[i]), [x1, y1, c1] = at(edges[i + 1]);
    s.append(svg("path", { d: `M${x0} ${y0}L${x1} ${y1}L${x1} ${y1 + c1}L${x0} ${y0 + c0}Z`, fill: shade(used[i]), stroke: "#fbfdfe", "stroke-width": 1 }));
  }
  const f = m.start, c = root + (tip - root) * f;
  for (const side of [-1, 1]) s.append(svg("circle", { cx: W / 2 + side * f * half * k, cy: 25 + (back * f - front + c / 2) * k, r: 7, fill: "none", stroke: "#b3261e", "stroke-width": 2.5 }));
  s.append(svg("text", { x: W / 2, y: H - 7, "text-anchor": "middle" }, "Red circles: where the stall starts"));
  return s;
}
const scale = () => { const p = make("p", { className: "steps" }, "0% "); for (const c of STEPS) { const i = make("i"); i.style.background = c; p.append(i); } const r = make("i"); r.style.background = "#b3261e"; p.append(" 100% ", r, " stalled"); return p; };

function show(answer) {
  a = answer.analysis;
  $("status").hidden = true; $("out").hidden = false;
  $("who").textContent = `${a.name}. Aeronaut says: ${answer.words.replace("'", "’")}`;
  const bare = a.drag_known ? "" : " Body drag was not given, so the real aircraft does worse than this.", slow = a.slow;
  const fact = (title, big, text) => make("div", {}, make("h3", { textContent: title }), make("strong", { textContent: big }), make("p", { textContent: text }));
  $("facts").replaceChildren(
    fact("Glides farthest at", `${num(a.glide.speed)} m/s`, `${num(a.glide.ratio[1])} m forward for each metre down, likely ${two([a.glide.ratio[0], a.glide.ratio[2]])}.${a.glide.speed < slow.speed ? ` Close to the stall: keep above ${num(slow.speed)} m/s.` : ""}${bare}`),
    slow.too_close ? fact("Stays up longest at about", `${num(slow.speed)} m/s`, `The air takes ${num(slow.power[1])} W there. Least power is at ${num(a.longest.speed)} m/s, but that is too close to the stall to hold.${bare}`)
      : fact("Stays up longest at", `${num(a.longest.speed)} m/s`, `The air takes ${num(a.longest.power[1])} W there, likely ${two([a.longest.power[0], a.longest.power[2]])}.${bare}`),
    fact("Your cruise speed", `${num(a.cruise_speed)} m/s`, `The air takes ${num(a.cruise_power[1])} W, ${num(a.cruise_power[1] / slow.power[1])} times what it takes at ${num(slow.speed)} m/s.`));

  const x = a.speed, marks = [{ x: a.cruise_speed, text: "Cruise" }];
  const ceiling = Math.max(...a.drag[2]);
  const drag = chart({ label: "Drag against speed. The text above the charts gives the values at the chosen speed.", unit: "", from: 0, lines: [
    { x, y: a.parts.lift, color: ORANGE, dash: "8 5", thin: true }, { x, y: a.parts.friction, color: GREEN, dash: "2 4", thin: true },
    ...(a.drag_known ? [{ x, y: a.parts.body, color: GREY, dash: "12 4 2 4", thin: true }] : []), ...(a.motor ? [{ ...under(x, a.motor.full[1], ceiling), color: PURPLE, dash: "14 5" }] : []), { x, y: a.drag[1], color: BLUE }], band: { x, low: a.drag[0], high: a.drag[2] }, marks, top: ceiling });
  const power = chart({ label: "Power the air takes against speed.", from: 0, lines: [{ x, y: a.power[1], color: BLUE }], band: { x, low: a.power[0], high: a.power[2] }, marks });
  $("sweep").replaceChildren(
    box("Drag in level flight", "Newtons, against speed in m/s", drag, key(["All drag", BLUE], ["Likely range", BLUE, "solid", true], ["From making lift", ORANGE, "dashed"], ["Friction on wing and tail", GREEN, "dotted"], ...(a.drag_known ? [["Body", GREY, "dashed"]] : []), ...(a.motor ? [["Full throttle gives", PURPLE, "dashed"]] : []))),
    box("Power the air takes", "Watts, against speed in m/s", power, key(["Best guess", BLUE], ["Likely range", BLUE, "solid", true])));

  const engine = motorPart(a.motor, x, marks);
  const m = a.map, out = m.span.map((v) => v * 100);
  $("stallText").textContent = `The stall starts ${m.words}, about ${pct(m.start)} of the way to the tip. ` + (m.outer_left_pct < 8
    ? "The outer wing is almost at its limit at that moment, so expect a wing to drop. More washout (tips twisted nose-down) or a wider tip gives it more in hand."
    : `At that moment the outer wing, where ailerons usually sit, still has about ${Math.round(m.outer_left_pct)}% of its lift limit in hand, which helps you stay level.`);
  const wingAt = () => a.map.used[Number($("speed").value)].map((v) => v * 100);
  const stallBox = $("stall");
  const wing = () => chart({ label: `How much of its lift limit each part of the wing uses, from the body to the tip. The highest is ${Math.round(Math.max(...wingAt()))}%.`, unit: "%", from: 0, top: 120, level: { y: 100, text: "Stalls here" },
    lines: [{ x: out, y: m.first.map((v) => v * 100), color: GREY, dash: "4 4", thin: true }, { x: out, y: wingAt(), color: BLUE }] });
  const words = make("p", { className: "read" });
  const drawWing = () => { const c = wing(); stallBox.replaceChildren(box("Lift limit used", "Percent of what that part can hold, from the body (left) to the tip (right)", c, key(["At the chosen speed", BLUE], ["When the stall starts", GREY, "dashed"])), make("section", { className: "chart" }, make("h3", { textContent: "The wing from above" }), make("p", { textContent: "Colour shows how much of its lift limit each part uses at the chosen speed" }), planform(m, wingAt()), scale(), words)); };

  const [s, c] = a.airfoils;
  $("foilTitle").textContent = `Airfoil: ${a.airfoil}`;
  const against = (v, what) => (v === null ? [] : [v ? `${Math.abs(v)}% ${v < 0 ? "less" : "more"} ${what}` : `the same ${what}`]);
  const found = a.tunnel ? [...against(a.tunnel.lift_pct, "maximum lift"), ...against(a.tunnel.drag_pct, "friction drag")].join(" and ") : "";
  $("foilText").textContent = `At this size and speed, its maximum lift coefficient near the stall is about ${num(s.top[1])}, likely ${two([s.top[0], s.top[2]])}, reached at ${num(s.top_angle)}°. ` + (found
    ? `Wind tunnel tests of this airfoil found ${found} than the model behind these curves${a.tunnel.lift_pct === null ? "" : ", and the numbers above allow for that"}.`
    : "We have not compared this airfoil with wind tunnel tests at this speed, so the range comes from the ones we have.");
  const styles = [[s, { color: ORANGE, dash: "8 5" }], [c, { color: BLUE }]], names = key([`${s.title}, Reynolds number ${Math.round(s.reynolds / 1000)},000`, ORANGE, "dashed"], [`${c.title}, ${Math.round(c.reynolds / 1000)},000`, BLUE]);
  $("foil").replaceChildren(
    box("Lift against angle", "Lift coefficient, against angle of attack in degrees. Curves stop at the stall", chart({ label: "Airfoil lift against angle.", unit: "°", lines: styles.map(([f, l]) => ({ x: f.angle, y: f.lift, ...l })) }), names),
    box("Friction drag against lift", "Drag coefficient, against lift coefficient", chart({ label: "Airfoil friction drag against lift.", from: 0, lines: styles.map(([f, l]) => ({ x: f.lift, y: f.drag, ...l })) }), names.cloneNode(true)));
  $("fine").textContent = `Level flight with nobody turning or climbing. ${a.weight_guessed ? "The weight is partly a guess, and the ranges here do not allow for that. " : ""}${a.motor ? "Flight times are for still air, landing with 20% of the charge left, and leave out what the camera, radio and servos use. Low ends of the ranges put more drag, a worse propeller and a worse speed controller together." : "Power is what the air takes: the motor, speed controller and propeller lose more on top."} The wing map leaves out the body and the propeller’s wash. This page decides no label.`;

  moves = [...engine, (i) => drag.move(x[i], [a.drag[1][i]]), (i) => power.move(x[i], [a.power[1][i]]), drawWing, (i) => {
    const most = Math.max(...m.used[i]), at = m.span[m.used[i].indexOf(most)];
    words.textContent = `At ${num(x[i])} m/s the hardest working part of the wing is ${pct(at)} of the way out, at ${pct(most)} of its limit. The wing flies at ${num(a.angle[i])}° with a lift coefficient of ${num(a.lift[i])}.`;
  }];
  const pick = $("speed");
  pick.max = x.length - 1;
  pick.value = x.reduce((b, v, i) => (Math.abs(v - a.cruise_speed) < Math.abs(x[b] - a.cruise_speed) ? i : b), 0);
  move();
}
function move() {
  const i = Number($("speed").value), v = a.speed[i], ratio = a.glide.ratio[1] * a.glide.drag / a.drag[1][i];
  $("speedText").textContent = `${v.toFixed(1)} m/s`;
  $("speed").setAttribute("aria-valuetext", `${v.toFixed(1)} metres per second`);
  $("now").textContent = `Drag ${num(a.drag[1][i])} N. Power ${num(a.power[1][i])} W. Glides ${num(ratio)} m per metre down.` + (v < a.stall_speed[2] ? " May already be stalled." : "");
  if (a.motor) $("now").textContent += a.motor.minutes[1][i] === null ? " Too fast for this motor." : ` Flies ${num(a.motor.minutes[1][i])} min and ${num(a.motor.km[1][i])} km on ${num(a.motor.watts[i])} W.`;
  for (const f of moves) f(i);
}
$("speed").addEventListener("input", move);

// --- Which design ---
const sound = (d) => { if (!d || typeof d !== "object" || Array.isArray(d)) throw new Error("not a design"); return d; };
let timer = 0;
const toast = (text) => { $("toast").textContent = text; clearTimeout(timer); timer = setTimeout(() => { $("toast").textContent = ""; }, 5000); };
$("open").addEventListener("click", () => $("file").click());
$("file").addEventListener("change", async () => {
  const f = $("file").files[0]; $("file").value = "";
  if (!f) return;
  try { design = sound(JSON.parse(await f.text())); run(); } catch { toast("That is not a design file. Open a .json file saved from the checker or a Claude chat."); }
});
$("examples").addEventListener("change", async (e) => { const f = e.target.value; e.target.value = ""; if (f) { design = await (await fetch("examples/" + f)).json(); run(); } });
for (const x of (await (await fetch("manifest.json")).json()).examples) $("examples").append(make("option", { value: x.file, textContent: `${x.name}: ${x.label}` }));
const decode = (t) => new TextDecoder().decode(Uint8Array.from(atob(t.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0)));
const link = /^#design=([\w-]+)$/.exec(location.hash);
try { design = sound(JSON.parse(link ? decode(link[1]) : localStorage.getItem(STORE))); } catch { /* none, damaged, or a private window */ }
design ||= await (await fetch("examples/trainer.json")).json();
run();
