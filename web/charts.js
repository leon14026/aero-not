// Line charts as SVG. Give a chart lines, and optionally a shaded band, upright marks and a level line.
const NS = "http://www.w3.org/2000/svg";
export function svg(tag, attrs, text) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (text !== undefined) e.textContent = text;
  return e;
}
export const num = (x) => (x === null ? "n/a" : String(Number(x.toPrecision(3))));
const round = (span, parts) => { const raw = span / parts, p = 10 ** Math.floor(Math.log10(raw)); return [1, 2, 5, 10].find((k) => k * p >= raw) * p; };
const tidy = (v) => String(Number(v.toFixed(6)));

// lines: [{ x, y, color, dash }], band: { x, low, high }, marks: [{ x, text }], level: { y, text }
export function chart({ label, lines, band = null, marks = [], level = null, unit = "", from = null, top = null }) {
  const W = 480, H = 250, L = 48, B = 30, xs = lines.flatMap((l) => l.x), ys = lines.flatMap((l) => l.y).concat(band ? [...band.low, ...band.high] : [], level ? [level.y] : []);
  const a = Math.min(...xs), z = Math.max(...xs), low0 = from ?? Math.min(...ys), step = round(((top ?? Math.max(...ys)) - low0) || 1, 5);
  const low = Math.floor(low0 / step + 1e-9) * step, high = Math.ceil((top ?? Math.max(...ys)) / step - 1e-9) * step;
  const x = (v) => L + (v - a) / (z - a) * (W - L - 14), y = (v) => 22 + (high - Math.min(Math.max(v, low), high)) / (high - low) * (H - B - 22);
  const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": label });
  for (let v = low; v <= high + step / 2; v += step) s.append(svg("line", { x1: L, x2: W - 14, y1: y(v), y2: y(v), stroke: Math.abs(v) < step / 2 ? "#7f96a5" : "#d9e3e9", "stroke-width": 1.2 }),
    svg("text", { x: L - 7, y: y(v) + 5, "text-anchor": "end" }, tidy(v)));
  const gap = round(z - a, 6);
  for (let v = Math.ceil(a / gap - 1e-9) * gap; v <= z + 1e-9; v += gap) s.append(svg("text", { x: Math.min(x(v), W - 16), y: H - 8, "text-anchor": "middle" }, tidy(v) + unit));
  const path = (px, py) => px.map((v, i) => `${i ? "L" : "M"}${x(v).toFixed(1)} ${y(py[i]).toFixed(1)}`).join("");
  if (band) s.append(svg("path", { d: path([...band.x, ...[...band.x].reverse()], [...band.high, ...[...band.low].reverse()]) + "Z", fill: "#1f5fa8", "fill-opacity": 0.16 }));
  if (level) s.append(svg("line", { x1: L, x2: W - 14, y1: y(level.y), y2: y(level.y), stroke: "#b3261e", "stroke-width": 2 }), svg("text", { x: W - 16, y: y(level.y) - 6, "text-anchor": "end" }, level.text));
  for (const m of marks) if (m.x >= a && m.x <= z) {
    const at = x(m.x), side = at > W - 110 ? "end" : at < L + 60 ? "start" : "middle";
    s.append(svg("line", { x1: at, x2: at, y1: 18, y2: H - B, stroke: "#526777", "stroke-width": 1.5, "stroke-dasharray": "3 4" }), svg("text", { x: at, y: 13, "text-anchor": side }, m.text));
  }
  for (const l of lines) s.append(svg("path", { d: path(l.x, l.y), fill: "none", stroke: l.color, "stroke-width": l.thin ? 2 : 3, "stroke-linejoin": "round", ...(l.dash ? { "stroke-dasharray": l.dash } : {}) }));
  // An upright cursor and dots, moved by the page.
  const cursor = svg("line", { y1: 22, y2: H - B, stroke: "#16324a", "stroke-width": 2, visibility: "hidden" }), dots = svg("g", {});
  s.append(cursor, dots);
  return { svg: s, move(v, points = []) {
    cursor.setAttribute("x1", x(v)); cursor.setAttribute("x2", x(v)); cursor.setAttribute("visibility", "visible");
    dots.replaceChildren(...points.map((p) => svg("circle", { cx: x(v), cy: y(p), r: 5, fill: "#16324a", stroke: "#fff", "stroke-width": 1.5 })));
  }, hide() { cursor.setAttribute("visibility", "hidden"); dots.replaceChildren(); } };
}
