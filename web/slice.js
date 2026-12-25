// The slice through the wing: speed or pressure contours, with the paths the air follows.
// Every number comes from the solver. This only blends between its grid points to draw.
import { FLOW } from "./view.js";

const nice = (v) => [0.5, 1, 2, 3, 5, 7.5, 10, 15, 20, 30, 50, 75, 100, 150, 200, 300, 500, 750, 1000, 2000, 5000].find((t) => t >= v) || v;

export function slicePanel(make, swatches, num, onWhere) {
  const canvas = make("canvas"), key = make("p", { className: "loadkey" }), read = make("p", { className: "read" });
  const note = make("p", { className: "key" }), body = make("div", {}, canvas, key, read, note);
  const wait = make("p", { textContent: "Tracing the air…" });
  let data = null, kind = "speed", where = "halfway out";
  canvas.setAttribute("role", "img");
  const group = (label, items, pick) => {
    const g = make("div", { className: "views" });
    g.setAttribute("role", "group"); g.setAttribute("aria-label", label);
    const press = (v) => { for (const b of g.children) b.setAttribute("aria-pressed", b.value === v); };
    for (const [v, text] of items) {
      const b = make("button", { type: "button", value: v, textContent: text });
      b.addEventListener("click", () => { press(v); pick(v); });
      g.append(b);
    }
    press(items[0][0]);
    return [g, press];
  };
  const [kinds] = group("What to show", [["speed", "Speed"], ["pressure", "Pressure"]], (v) => { kind = v; draw(); });
  const [places, pressPlace] = group("Where to cut the wing", [["near the body", "Near the body"], ["halfway out", "Halfway out"], ["near the tip", "Near the tip"]],
    (v) => { where = v; onWhere(v); });
  pressPlace(where);
  const box = make("section", { className: "slice" }, make("h3", { textContent: "Air around the wing" }), make("div", { className: "pick" }, kinds, places), wait, body);
  body.hidden = true;

  function range() {
    const v = data[kind], base = kind === "speed" ? data.cruise_speed : 0;
    const off = v.map((x) => Math.abs(x - base)).sort((a, b) => a - b), k = nice(off[Math.floor(off.length * 0.985)]);
    return [kind === "speed" ? Math.max(0, base - k) : base - k, base + k];
  }
  // Value at a place in the picture, from 0 to 1 across and down.
  function at(u, w) {
    const { wide: W, tall: H } = data, v = data[kind];
    const x = Math.min(W - 1.001, Math.max(0, u * (W - 1))), y = Math.min(H - 1.001, Math.max(0, w * (H - 1)));
    const i = Math.floor(x), j = Math.floor(y), f = x - i, g = y - j, o = j * W + i;
    return (v[o] * (1 - f) + v[o + 1] * f) * (1 - g) + (v[o + W] * (1 - f) + v[o + W + 1] * f) * g;
  }
  function draw() {
    if (!data || !canvas.clientWidth) return;
    const [x0, x1, y0, y1] = data.view, ratio = (y1 - y0) / (x1 - x0), dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = Math.round(canvas.clientWidth * dpr), h = Math.round(w * ratio), ctx = canvas.getContext("2d");
    canvas.width = w; canvas.height = h; canvas.style.aspectRatio = `${w} / ${h}`;
    const [low, high] = range(), n = FLOW.length, rgb = FLOW.map((c) => [1, 3, 5].map((k) => parseInt(c.slice(k, k + 2), 16)));
    const image = ctx.createImageData(w, h), px = image.data;
    let above = new Int8Array(w).fill(-1);
    for (let y = 0; y < h; y++) {
      const row = new Int8Array(w);
      for (let x = 0; x < w; x++) {
        const b = Math.max(0, Math.min(n - 1, Math.floor((at(x / (w - 1), y / (h - 1)) - low) / (high - low) * n)));
        row[x] = b;
        const line = (x && row[x - 1] !== b) || (above[x] >= 0 && above[x] !== b) ? 0.72 : 1, o = (y * w + x) * 4;
        px[o] = rgb[b][0] * line; px[o + 1] = rgb[b][1] * line; px[o + 2] = rgb[b][2] * line; px[o + 3] = 255;
      }
      above = row;
    }
    ctx.putImageData(image, 0, 0);
    const put = ([x, y]) => [(x - x0) / (x1 - x0) * w, (y1 - y) / (y1 - y0) * h];
    const path = (pts) => { ctx.beginPath(); pts.forEach((p, i) => ctx[i ? "lineTo" : "moveTo"](...put(p))); };
    ctx.strokeStyle = "rgba(255,255,255,.8)"; ctx.lineWidth = 1.3 * dpr;
    for (const l of data.lines) { path(l); ctx.stroke(); }
    path(data.outline); ctx.closePath(); ctx.fillStyle = "#f4f7f9"; ctx.fill(); ctx.strokeStyle = "#16324a"; ctx.lineWidth = 1.6 * dpr; ctx.stroke();

    const unit = kind === "speed" ? "m/s" : "Pa", sign = (v) => (kind === "pressure" && v > 0 ? "+" : "") + num(v);
    key.replaceChildren(make("span", { textContent: `${sign(low)} ${unit}` }), swatches(FLOW), make("span", { textContent: `${sign(high)} ${unit}` }),
      make("small", { textContent: kind === "speed" ? `The air arrives from the left at ${num(data.cruise_speed)} m/s.` : "Compared with the air far away. Lower pressure above the wing than below it holds the plane up." }));
    canvas.setAttribute("aria-label", `Slice through the wing ${data.where}. The air speeds up to ${num(data.fastest)} m/s over the surface, from ${num(data.cruise_speed)} m/s.`);
    read.textContent = `Fastest at the surface: ${num(data.fastest)} m/s. Point at the picture to read a value.`;
    note.textContent = "Air without friction, so there is no wake behind the wing and no sign of stalling. Ansys or SolidWorks would show both.";
  }
  canvas.addEventListener("pointermove", (e) => {
    if (!data) return;
    const r = canvas.getBoundingClientRect(), u = (e.clientX - r.left) / r.width, w = (e.clientY - r.top) / r.height, was = kind;
    if (ctxInside(e, r)) { read.textContent = "Inside the wing."; return; }
    kind = "speed"; const s = at(u, w); kind = "pressure"; const p = at(u, w); kind = was;
    read.textContent = `Here: ${num(s)} m/s, ${p > 0 ? "+" : ""}${num(p)} Pa.`;
  });
  function ctxInside(e, r) {
    const [x0, x1, y0, y1] = data.view, x = x0 + (e.clientX - r.left) / r.width * (x1 - x0), y = y1 - (e.clientY - r.top) / r.height * (y1 - y0);
    let hit = false;
    data.outline.forEach(([ax, ay], i, all) => { const [bx, by] = all[(i + 1) % all.length]; if ((ay > y) !== (by > y) && x < (bx - ax) * (y - ay) / (by - ay) + ax) hit = !hit; });
    return hit;
  }
  new ResizeObserver(() => { if (data && Math.abs(canvas.width / Math.min(window.devicePixelRatio || 1, 2) - canvas.clientWidth) > 1) draw(); }).observe(box);
  return {
    box,
    show(air) {
      data = air && air.slice;
      body.hidden = !data; wait.hidden = !!data;
      wait.textContent = "No airflow picture: this design is stalled, cannot hold level flight, or is outside the model.";
      draw();
    },
  };
}
