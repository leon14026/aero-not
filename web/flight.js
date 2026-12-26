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

// Wheels, runway and lift-off speed. ESTIMATES: a design file has no wheels, so every design gets two under the
// balance point and one at the nose, tall enough to clear the propeller, and sits nose-up enough to lift itself off.
export function gear(m) {
  const g = m.shape, tilt = clamp((m.CL_max / 1.55 - m.CL_0) / m.CL_alpha, 0, 0.14), prop = clamp(m.span * 0.075, 0.05, 0.9);
  const tall = Math.max(g.body_depth_m * 1.15, g.body_depth_m * 0.45 + prop * 1.15) + 0.03 * m.span, ends = Math.max(g["tail.x_m"] + g["tail.chord_m"], g["fin.x_m"] + g["fin.chord_m"]) - g["cg_x_m"];
  const leg = (x, y) => [x, y, (tall + x * Math.sin(tilt)) / Math.cos(tilt)];
  const rear = -0.12 * m.chord - tall * Math.tan(tilt); // far enough back not to tip onto its tail
  const front = Math.max(0.6 * (g.length_m - ends), 0.5 * m.chord), lift = 1.2 * m.stall_speed;
  const pull = Math.max(m.thrust * 1.3 / m.mass - 1, 0.5), roll = lift * lift / (2 * pull);
  // Two main wheels, the nose wheel, and a skid under the tail.
  return { tilt, tall, lift, legs: [leg(rear, 0.13 * m.span), leg(rear, -0.13 * m.span), leg(front, 0), [-ends, 0, 0.02 * m.span]],
    ends, length: clamp(roll * 4, 200, 600), width: clamp(m.span * 7, 10, 40) };
}
// Standing on the runway, ready to go. It starts at x = 0 and runs north.
export function park(m) {
  const g = gear(m);
  return { ...launch(m), at: [4 + g.ends, 0, -g.tall], q: fromAngles(0, g.tilt, 0), v: [0, 0, 0], speed: 0, alpha: 0, gear: g, ground: true, flown: false };
}

export function launch(m, height = 30) {
  const v = m.cruise_speed;
  return { at: [0, 0, -height], q: fromAngles(0, m.alpha, 0), v: [v * Math.cos(m.alpha), 0, v * Math.sin(m.alpha)], w: [0, 0, 0],
    time: 0, state: "flying", alpha: m.alpha, slip: 0, speed: v, stalled: 0, load: 1, left: 0, gear: gear(m), ground: false, flown: true };
}

const stallAngles = (m) => [(m.CL_max - m.CL_0) / m.CL_alpha, (-0.75 * m.CL_max - m.CL_0) / m.CL_alpha];
// stick: { pitch, roll, yaw } from -1 to 1, throttle from 0 to 1. wind: air movement in the world, m/s.
const along = (line, x) => { const i = line.findIndex((p) => p[0] > x); if (i < 1) return line[i ? line.length - 1 : 0][1]; const [a, b] = [line[i - 1], line[i]]; return a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]); };
export function forces(m, s, stick, wind) {
  const still = back(s.q, wind), u = s.v[0] - still[0], v = s.v[1] - still[1], w = s.v[2] - still[2];
  const V = Math.max(Math.hypot(u, v, w), 0.5), alpha = Math.atan2(w, u), slip = Math.asin(clamp(v / V, -1, 1));
  const push = 0.5 * m.density * V * V * m.area, half = m.span / (2 * V), chord = m.chord / (2 * V), [p, q, r] = s.w;

  // Lift follows a straight line up to the stall, then falls to what a flat plate makes (ESTIMATE).
  const [top, bottom] = stallAngles(m);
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
  // With a motor in the design file, the engine gives full thrust at each speed instead.
  const thrust = stick.throttle * (m.thrust_curve ? along(m.thrust_curve, V) : m.thrust * clamp(1.6 - 0.6 * V / m.cruise_speed, 0, 1.6));
  const [ca, sa] = [Math.cos(alpha), Math.sin(alpha)];
  return {
    force: [push * (lift * sa - drag * ca) + thrust, push * side, push * (-lift * ca - drag * sa)],
    moment: [push * m.span * over_, push * m.chord * up, push * m.span * round],
    alpha, slip, speed: V, stalled: gone, load: push * (lift * ca + drag * sa) / (m.mass * m.gravity),
  };
}

// The push of the ground on the wheels: springs, side grip, and brakes when the throttle is closed (ESTIMATE).
function wheels(m, s, stick) {
  const force = [0, 0, 0], moment = [0, 0, 0], weight = m.mass * m.gravity;
  let touching = false;
  s.gear.legs.forEach((leg, i) => {
    const down = turn(s.q, leg), deep = s.at[2] + down[2];
    if (deep <= 0) return;
    touching = true;
    const stiff = [0.5, 0.5, 0.3, 0.3][i] * weight / (0.006 * m.span), damp = 0.9 * Math.sqrt(stiff * m.mass / 2);
    const [p, q, r] = s.w, move = turn(s.q, [s.v[0] + q * leg[2] - r * leg[1], s.v[1] + r * leg[0] - p * leg[2], s.v[2] + p * leg[1] - q * leg[0]]);
    const load = clamp(stiff * deep + damp * move[2], 0, 12 * weight), { yaw } = angles(s.q);
    const way = yaw + (i === 2 ? (stick.steer || 0) * 0.5 / (1 + s.speed / 4) : 0), [c, n] = [Math.cos(way), Math.sin(way)];
    const along = move[0] * c + move[1] * n, across = -move[0] * n + move[1] * c, brake = stick.throttle < 0.03 && i < 2 ? 0.35 : 0.03;
    const a = -load * brake * clamp(along / 0.3, -1, 1), b = -load * 0.7 * clamp(across / 0.4, -1, 1);
    const push = back(s.q, [a * c - b * n, a * n + b * c, -load]);
    push.forEach((v, k) => { force[k] += v; });
    moment[0] += leg[1] * push[2] - leg[2] * push[1]; moment[1] += leg[2] * push[0] - leg[0] * push[2]; moment[2] += leg[0] * push[1] - leg[1] * push[0];
  });
  return { force, moment, touching };
}

function step(m, s, stick, wind) {
  const f = forces(m, s, stick, wind), g = back(s.q, [0, 0, m.gravity]), [p, q, r] = s.w, [u, v, w] = s.v, [ix, iy, iz] = m.inertia;
  if (-s.at[2] < s.gear.tall * 3) {
    const k = wheels(m, s, stick);
    k.force.forEach((e, i) => { f.force[i] += e; f.moment[i] += k.moment[i]; });
    s.ground = k.touching;
  } else s.ground = false;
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
    if (-s.at[2] > s.gear.tall + 1.5) s.flown = true;
    const sink = move[2], g = m.shape, half = m.span / 2, rise = half * Math.tan(g["wing.dihedral_deg"] * Math.PI / 180);
    const depth = (p) => s.at[2] + turn(s.q, p)[2]; // above 0 means under the ground
    if (s.ground && !s.down) { s.down = true; s.sink = sink; } else if (!s.ground) s.down = false;
    const why = s.ground && sink > 2.5 ? `Hit the ground at ${sink.toFixed(1)} m/s downwards.`
      : depth([0, half, -rise]) > 0 || depth([0, -half, -rise]) > 0 ? "A wing tip caught the ground."
      : depth([g.length_m - s.gear.ends, 0, g.body_depth_m * 0.45]) > 0 ? "The nose hit the ground."
      : depth([0, 0, 0]) > 0 ? "It came down on its back."
      : !s.flown && s.at[0] > s.gear.length * 2 ? "It ran two runway lengths and never left the ground." : "";
    if (why) { s.state = "crashed"; s.why = why; }
    else if (s.flown && s.ground && Math.hypot(...s.v) < 1) { s.state = "landed"; s.why = ""; s.home = s.at[0] > -5 && s.at[0] < s.gear.length && Math.abs(s.at[1]) < s.gear.width / 2; }
  }
  return s;
}

// Where the air meets the aircraft, for the game's steadiness gauge. up: 0 at the cruise angle, 1 where the wing stalls
// (-1 is the upside-down stall). side: 1 at 15 degrees of slip, positive when the air comes from the right.
export function airflow(m, s) {
  const [top, bottom] = stallAngles(m), off = s.alpha - m.alpha;
  return { up: off / Math.max(off > 0 ? top - m.alpha : m.alpha - bottom, 0.02), side: s.slip / (15 * Math.PI / 180) };
}
// The gauge's word for the last two seconds of that dot. It describes this moment of flight, never the design's label.
export function steadiness(trail, stalled) {
  const now = trail[trail.length - 1];
  if (!now) return "Steady";
  if (stalled > 0.5) return "Stalled";
  if (now.up > 0.8) return "Near stall";
  if (Math.abs(now.side) > 0.8) return "Sliding";
  const swing = (k) => Math.max(...trail.map((p) => p[k])) - Math.min(...trail.map((p) => p[k]));
  return Math.max(swing("up"), swing("side")) > 0.45 ? "Swinging" : "Steady";
}
// The wind as the pilot meets it: how fast, and how much of it blows forwards and to the right, seen from the nose.
export function windSeen(s, wind) {
  const { yaw } = angles(s.q), [c, n] = [Math.cos(yaw), Math.sin(yaw)], ahead = wind[0] * c + wind[1] * n, right = wind[1] * c - wind[0] * n;
  const speed = Math.hypot(ahead, right);
  const from = speed < 0.3 ? "Calm" : Math.abs(ahead) >= Math.abs(right) ? (ahead < 0 ? "Headwind" : "Tailwind") : right > 0 ? "From left" : "From right";
  return { ahead, right, speed, from };
}

// Help with banking: the arrow keys ask for a bank angle and this holds it. It never touches pitch,
// so a design that will not keep its nose steady still feels that way.
export function levelWings(m, s, want) {
  const { roll } = angles(s.q), room = clamp((-s.at[2] - s.gear.tall) / (3 * m.span), 0.05, 0.65); // less bank near the ground, to keep the tips clear
  return clamp((want * room - roll) * 1.6 - s.w[0] * 0.12, -1, 1);
}

// One circuit: climb out, turn right, come back alongside, turn right again and line up with the runway.
export function course(m) {
  const { length } = gear(m), gap = clamp(m.cruise_speed * 6, 50, 220), size = clamp(m.span * 4.2, 6, 18), wide = gap * 1.3;
  const top = clamp(gap * 0.3, 20, 45), start = length * 0.6 + gap, low = Math.max(size + 4, gap * 0.15);
  const spots = [[0, 0, 0], [start, 0, top * 0.75], [start + gap * 0.75, wide * 0.5, top], [start, wide, top * 1.1], [start - gap * 1.1, wide * 1.12, top * 1.25],
    [start - gap * 2.2, wide, top], [-gap * 2.1, wide, top * 0.9], [-gap * 2.85, wide * 0.5, top * 0.85], [-gap * 1.3, 0, low], [0, 0, 0]];
  // Each hoop faces along the path from the one before to the one after. The last faces the runway.
  return spots.slice(1, -1).map(([x, y, h], i) => {
    const a = spots[i], b = spots[i + 2];
    return { at: [x, y, -h], way: i === 7 ? 0 : Math.atan2(b[1] - a[1], b[0] - a[0]), size };
  });
}
// Between two places, did the aircraft go through this hoop (1), fly past outside it (-1), or neither (0)?
export function passed(hoop, from, to) {
  const n = [Math.cos(hoop.way), Math.sin(hoop.way), 0], side = (p) => (p[0] - hoop.at[0]) * n[0] + (p[1] - hoop.at[1]) * n[1];
  const a = side(from), b = side(to);
  if (a >= 0 || b < 0) return 0;
  const f = a / (a - b), hit = from.map((v, i) => v + f * (to[i] - v));
  return Math.hypot(...hit.map((v, i) => v - hoop.at[i])) < hoop.size ? 1 : -1;
}
