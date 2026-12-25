// The motion of the aircraft: six directions, 480 small steps a second. No drawing and no page in here,
// so the tests can fly it too. Every coefficient comes from the engine (aeronot/flight.py).
// Axes: x forward, y right, z down. The world is the same: north, east, down, with the ground at z = 0.

const STEP = 1 / 480;
export const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const finite = (v) => v.every(Number.isFinite);

// Turn a vector by a quaternion [w, x, y, z] (body to world), or back again.
export function turn([w, x, y, z], [a, b, c]) {
  const tx = 2 * (y * c - z * b), ty = 2 * (z * a - x * c), tz = 2 * (x * b - y * a);
  return [a + w * tx + y * tz - z * ty, b + w * ty + z * tx - x * tz, c + w * tz + x * ty - y * tx];
}
export const back = ([w, x, y, z], v) => turn([w, -x, -y, -z], v);
export function fromAngles(roll, pitch, yaw) {
  const [cr, sr, cp, sp, cy, sy] = [roll, pitch, yaw].flatMap((v) => [Math.cos(v / 2), Math.sin(v / 2)]);
  return [cr * cp * cy + sr * sp * sy, sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy];
}
export function angles([w, x, y, z]) {
  return { roll: Math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y)), pitch: Math.asin(clamp(2 * (w * y - z * x), -1, 1)),
    yaw: Math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z)) };
}

export function launch(m, height = 30) {
  const v = m.cruise_speed;
  return { at: [0, 0, -height], q: fromAngles(0, m.alpha, 0), v: [v * Math.cos(m.alpha), 0, v * Math.sin(m.alpha)], w: [0, 0, 0],
    time: 0, state: "flying", alpha: m.alpha, slip: 0, speed: v, stalled: 0, load: 1, left: 0 };
}

// stick: { pitch, roll, yaw } from -1 to 1, throttle from 0 to 1. wind: air movement in the world, m/s.
export function forces(m, s, stick, wind) {
  const still = back(s.q, wind), u = s.v[0] - still[0], v = s.v[1] - still[1], w = s.v[2] - still[2];
  const V = Math.max(Math.hypot(u, v, w), 0.5), alpha = Math.atan2(w, u), slip = Math.asin(clamp(v / V, -1, 1));
  const push = 0.5 * m.density * V * V * m.area, half = m.span / (2 * V), chord = m.chord / (2 * V), [p, q, r] = s.w;

  // Lift follows a straight line up to the stall, then falls to what a flat plate makes (ESTIMATE).
  const top = (m.CL_max - m.CL_0) / m.CL_alpha, bottom = (-0.75 * m.CL_max - m.CL_0) / m.CL_alpha;
  const over = Math.max(alpha - top, bottom - alpha), gone = 1 / (1 + Math.exp(-clamp(over * 45 - 1.5, -30, 30)));
  const line = m.CL_0 + m.CL_alpha * clamp(alpha, -0.7, 0.7) + m.CL_q * q * chord + m.CL_elevator * stick.pitch;
  const plate = Math.sin(2 * alpha);
  const lift = line * (1 - gone) + plate * gone;
  const drag = (m.CD_0 + m.CD_lift * line * line + 0.6 * slip * slip) * (1 - gone) + (m.CD_0 + 2 * Math.sin(alpha) ** 2) * gone;
  const side = m.CY_beta * slip + m.CY_r * r * half;
  const grip = 1 - 0.8 * gone; // a stalled wing hardly resists or obeys rolling (ESTIMATE)

  const up = m.Cm_0 + m.Cm_alpha * clamp(alpha, -0.5, 0.5) + m.Cm_q * q * chord + m.Cm_elevator * stick.pitch * (1 - 0.4 * gone) - 0.35 * gone * Math.sin(alpha - (alpha > 0 ? top : bottom));
  const over_ = grip * (m.Cl_aileron * stick.roll + m.Cl_p * p * half) + m.Cl_beta * slip + m.Cl_r * r * half + 0.012 * gone * s.left;
  const round = m.Cn_beta * slip + m.Cn_p * p * half + m.Cn_r * r * half + m.Cn_rudder * stick.yaw;

  // A propeller pushes less the faster it flies (ESTIMATE). It gives the stated thrust at cruise.
  const thrust = m.thrust * stick.throttle * clamp(1.6 - 0.6 * V / m.cruise_speed, 0, 1.6);
  const [ca, sa] = [Math.cos(alpha), Math.sin(alpha)];
  return {
    force: [push * (lift * sa - drag * ca) + thrust, push * side, push * (-lift * ca - drag * sa)],
    moment: [push * m.span * over_, push * m.chord * up, push * m.span * round],
    alpha, slip, speed: V, stalled: gone, load: push * (lift * ca + drag * sa) / (m.mass * m.gravity),
  };
}

function step(m, s, stick, wind) {
  const f = forces(m, s, stick, wind), g = back(s.q, [0, 0, m.gravity]), [p, q, r] = s.w, [u, v, w] = s.v, [ix, iy, iz] = m.inertia;
  const [fx, fy, fz] = f.force, [l, n, o] = f.moment;
  s.w = [p + STEP * (l + (iy - iz) * q * r) / ix, q + STEP * (n + (iz - ix) * p * r) / iy, r + STEP * (o + (ix - iy) * p * q) / iz];
  s.v = [u + STEP * (fx / m.mass + g[0] + r * v - q * w), v + STEP * (fy / m.mass + g[1] + p * w - r * u), w + STEP * (fz / m.mass + g[2] + q * u - p * v)];
  const [a, b, c, d] = s.q, [x, y, z] = s.w.map((e) => e * STEP / 2);
  const t = [a - b * x - c * y - d * z, b + a * x + c * z - d * y, c + a * y - b * z + d * x, d + a * z + b * y - c * x], size = Math.hypot(...t);
  s.q = t.map((e) => e / size);
  const move = turn(s.q, s.v);
  s.at = s.at.map((e, i) => e + STEP * move[i]);
  Object.assign(s, { alpha: f.alpha, slip: f.slip, speed: f.speed, stalled: f.stalled, load: f.load, time: s.time + STEP });
  return move;
}

// Fly for a while. Ends early on touching the ground.
export function fly(m, s, stick, wind, seconds) {
  for (let n = Math.max(1, Math.round(seconds / STEP)); n > 0 && s.state === "flying"; n--) {
    if (s.stalled < 0.2) s.left = s.w[0] < 0 ? -1 : 1; // which wing drops first
    const move = step(m, s, stick, wind);
    if (!finite([...s.at, ...s.v, ...s.w])) { s.state = "crashed"; s.why = "The motion ran away."; break; }
    const { roll, pitch } = angles(s.q), low = Math.abs(Math.sin(roll)) * m.span / 2;
    if (-s.at[2] <= Math.max(0.12, low)) {
      const sink = move[2];
      const why = sink > 2.5 ? `Hit the ground at ${sink.toFixed(1)} m/s downwards.` : Math.abs(roll) > 0.45 ? "A wing tip caught the ground."
        : pitch < -0.25 ? "Landed nose first." : "";
      s.state = why ? "crashed" : "landed"; s.why = why; s.sink = sink;
    }
  }
  return s;
}

// Help with banking: the arrow keys ask for a bank angle and this holds it. It never touches pitch,
// so a design that will not keep its nose steady still feels that way.
export function levelWings(m, s, want) {
  const { roll } = angles(s.q);
  return clamp((want * 0.8 - roll) * 1.6 - s.w[0] * 0.12, -1, 1);
}

// Hoops to fly through, spaced so every design has about the same time between them.
export function course(m) {
  const gap = clamp(m.cruise_speed * 6, 50, 220), size = clamp(m.span * 4.2, 6, 18), out = [];
  let [x, y, way] = [0, 0, 0];
  for (const [bend, height] of [[0, 30], [0.25, 32], [0.45, 36], [0.3, 38], [-0.35, 34], [-0.55, 30], [-0.5, 28], [0.2, 26]]) {
    way += bend; x += gap * Math.cos(way); y += gap * Math.sin(way);
    out.push({ at: [x, y, -height], way, size });
  }
  return out;
}
// Between two places, did the aircraft go through this hoop (1), fly past outside it (-1), or neither (0)?
export function passed(hoop, from, to) {
  const n = [Math.cos(hoop.way), Math.sin(hoop.way), 0], side = (p) => (p[0] - hoop.at[0]) * n[0] + (p[1] - hoop.at[1]) * n[1];
  const a = side(from), b = side(to);
  if (a >= 0 || b < 0) return 0;
  const f = a / (a - b), hit = from.map((v, i) => v + f * (to[i] - v));
  return Math.hypot(...hit.map((v, i) => v - hoop.at[i])) < hoop.size ? 1 : -1;
}
