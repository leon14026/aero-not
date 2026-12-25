// A scripted pilot for the tests: it presses the same keys as a player, a quarter of a second late, and flies the whole
// circuit from take-off to landing. Usage: circuit(flight.js module, model, wind, seed).
export function circuit(f, m, wind, seed) {
  const { angles, clamp } = f, wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a)), dt = 1 / 60;
  let number = seed * 7919 + 13;
  const random = () => (number = (number * 16807) % 2147483647) / 2147483647;
  const s = f.park(m), hoops = f.course(m), stick = { pitch: 0, roll: 0, yaw: 0, throttle: 0, steer: 0 }, seen = [];
  const from = Math.PI + (random() - 0.5) * 1.2, blow = { calm: 0, breeze: 0.12, gusty: 0.22 }[wind] * m.cruise_speed;
  const steady = [blow * Math.cos(from), blow * Math.sin(from), 0], rough = { calm: 0, breeze: 0.04, gusty: 0.13 }[wind] * m.cruise_speed;
  const ease = (now, want, rate) => now + clamp(want - now, -rate * dt, rate * dt);
  let next = 0, hits = 0, gust = [0, 0, 0], up = 0, right = 0, power = 0;
  for (let i = 0; s.state === "flying" && s.time < 170; i++) {
    seen.push({ at: [...s.at], ...angles(s.q), rate: s.w[1], speed: s.speed, ground: s.ground, flown: s.flown });
    if (seen.length > 16) seen.shift();
    if (i % 4 === 0) {
      const p = seen[0], clear = -p.at[2] - s.gear.tall, cruise = m.cruise_speed;
      let nose, turn, dead = 0.12;
      if (!p.flown) { // full power, keep straight, nose up at lift-off speed
        nose = p.speed > s.gear.lift ? 0.2 : s.gear.tilt; power = 1; turn = -Math.atan2(p.at[1], 30) - p.yaw; dead = 0.05;
      } else if (next < hoops.length) { // point at the next hoop
        const [x, y, z] = hoops[next].at, dx = x - p.at[0], dy = y - p.at[1];
        turn = wrap(Math.atan2(dy, dx) - p.yaw); nose = m.alpha + clamp((p.at[2] - z) / Math.max(Math.hypot(dx, dy), 15) * 1.6, -0.25, 0.28);
        power = p.speed < cruise * 0.95 ? 1 : p.speed > cruise * 1.2 ? -1 : 0;
      } else { // glide to a spot 30 m along the runway, then level off
        const away = 30 - p.at[0], line = clamp(away * 0.075, 0.2, 40), slow = cruise * 0.8;
        turn = wrap(Math.atan2(-p.at[1], Math.max(away * 0.6, 30)) - p.yaw); dead = 0.06;
        nose = m.alpha + 0.04 + (clear < 1.2 ? 0.06 : clamp((line + p.at[2]) * 0.05 - 0.05, -0.2, 0.12));
        power = (clear < 1.2 && away < 40) || p.ground ? -1 : p.speed < slow ? 1 : p.speed > slow * 1.12 ? -1 : 0;
      }
      if (p.flown) nose += 0.14 * Math.abs(p.roll);
      const soon = p.pitch + p.rate * 0.35;
      up = p.ground && p.flown ? 0 : soon < nose - 0.05 ? 1 : soon > nose + 0.05 ? -1 : 0;
      right = turn > dead ? 1 : turn < -dead ? -1 : 0;
    }
    stick.pitch = ease(stick.pitch, up * 0.3, up ? 1 : 3.2); // as in web/game.js
    stick.throttle = clamp(stick.throttle + power * 0.6 * dt, 0, 1);
    stick.steer = right; stick.roll = f.levelWings(m, s, s.ground ? 0 : right);
    const keep = Math.exp(-dt / 0.9), before = [...s.at], near = clamp(-s.at[2] / 8, 0.25, 1);
    gust = gust.map((v, k) => v * keep + (random() + random() + random() - 1.5) * 2 * rough * (k === 2 ? 0.7 : 1) * Math.sqrt(1 - keep * keep));
    f.fly(m, s, stick, steady.map((v, k) => (v + gust[k]) * near), dt);
    const how = next < hoops.length ? f.passed(hoops[next], before, s.at) : 0;
    if (how) { next++; if (how > 0) hits++; }
  }
  return { hits, time: s.time, state: s.state, home: !!s.home, why: s.why || "" };
}
