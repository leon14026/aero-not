// The same four tests for any design, flown with nobody reacting to them, so two designs can be compared fairly.
// The motion is flight.js and the numbers come from the engine. The tests are OURS and decide no label.
import { angles, fly, launch, levelWings, park } from "./flight.js";

const DT = 1 / 60, DEG = 180 / Math.PI, CALM = [0, 0, 0], KEY = 0.3; // KEY: a held nose key, as in game.js

function fly_(m, seconds, stick, read, wind = () => CALM) {
  const s = launch(m, 1000), line = [];
  for (let i = 0; i <= seconds / DT + 0.5; i++) {
    const t = i * DT;
    if (i % 3 === 0) line.push([t, read(s)]);
    fly(m, s, stick(t, s), wind(t), DT);
  }
  return line;
}
const most = (line, from, to = Infinity) => Math.max(...line.filter(([t]) => t >= from - 1e-9 && t <= to + 1e-9).map((p) => p[1]));
const at = (line, t) => line.reduce((a, b) => (Math.abs(b[0] - t) < Math.abs(a[0] - t) ? b : a))[1];

export function trials(m) {
  const hands = { pitch: 0, roll: 0, yaw: 0, throttle: m.throttle };
  const start = angles(launch(m).q).pitch;
  const pull = fly_(m, 4, (t) => ({ ...hands, pitch: t < 1 ? Math.min(KEY, t) : 0 }), (s) => (angles(s.q).pitch - start) * DEG);
  const gust = fly_(m, 4, (t, s) => ({ ...hands, roll: levelWings(m, s, 0) }), (s) => s.slip * DEG, (t) => (t < 0.5 ? [0, 4, 0] : CALM));
  const bank = fly_(m, 3, (t) => ({ ...hands, roll: t < 0.5 ? 0.5 : 0 }), (s) => angles(s.q).roll * DEG);

  const s = park(m), run = [[0, 0]], from = s.at[0];
  let off = null;
  while (s.state === "flying" && s.time < 40 && off === null) {
    fly(m, s, { ...hands, throttle: 1, roll: levelWings(m, s, 0), pitch: s.speed > s.gear.lift ? KEY : 0 }, CALM, DT);
    run.push([s.at[0] - from, s.speed]);
    if (-s.at[2] > s.gear.tall + 0.3) off = s.at[0] - from;
  }
  const size = (line) => line.map(([t, v]) => [t, Math.abs(v)]);
  return {
    lines: { pull, gust, bank, run },
    numbers: {
      stall: m.stall_speed, pull: at(pull, 1), after: Math.max(0, most(pull, 1) - at(pull, 1)),
      swing: most(size(gust), 0.7), bank: at(bank, 0.5), run: off,
    },
  };
}
// How far apart two numbers are, as a share of the bigger one: 0 is the same, 1 is something against nothing.
export const apart = (a, b) => (a === null || b === null ? (a === b ? 0 : 1) : Math.abs(a - b) / Math.max(Math.abs(a), Math.abs(b), 1e-9));
