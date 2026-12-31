"""The Analyze page: one design at every speed it can fly. It decides no label.

- Speed sweep: drag, power and glide in level flight, with the same ranges as the thrust check.
- Stall map: how much of its lift limit each part of the wing uses. The part that reaches 100% first is where the
  stall starts (the "critical section" method, NACA Report 572 and most aerodynamics textbooks).
- Airfoil curves at this design's own Reynolds numbers.
"""
import math

import numpy as np

from . import physics, power, rules

SPEEDS, SHOWN = 241, 61            # worked out / sent to the page
RE_STEPS = 7                       # the airfoil model is run at this many Reynolds numbers, and read in between

# Tunnel result compared with the airfoil model: (max lift, friction drag), each below and above Re 125,000, in %.
# Copied from docs/VALIDATION.md, made by scripts/measure_ranges.py.
TUNNEL = {
    "clarky": ((-7, -5), (20, 8)), "sd7037": ((-5, -4), (8, 8)), "e387": ((-7, -4), (36, 14)),
    "naca6409": ((-7, -6), (-1, 12)), "sd7062": ((-5, 4), (25, 9)), "s1223": ((-24, -3), (21, 8)),
    "rg15": ((-5, -7), (10, 9)), "usnps4": ((-17, -2), (22, 14)), "sd8020": ((None, None), (11, 16)),
}
TUNNEL_SPLIT = 1.25e5


class Foil:
    """An airfoil at a few Reynolds numbers, read in between on a log scale."""
    def __init__(self, name, low, high):
        self.logs = np.linspace(math.log(low), math.log(max(high, low * 1.05)), RE_STEPS)
        self.parts = []
        for x in self.logs:
            cl, cd = physics.polar(name, math.exp(x))
            top, bottom = int(np.argmax(cl)), int(np.argmin(cl[:25]))
            self.parts.append((cl[bottom:top + 1], cd[bottom:top + 1]))
        self.tops = np.array([p[0][-1] for p in self.parts])

    def top(self, re):
        return np.interp(np.log(re), self.logs, self.tops)

    def drag(self, re, cl):
        cl, re = np.broadcast_arrays(np.asarray(cl, float), np.asarray(re, float))
        table = np.array([np.interp(cl, *p) for p in self.parts])  # np.interp holds the end values, like physics.profile_cd
        at = np.clip((np.log(re) - self.logs[0]) / (self.logs[1] - self.logs[0]), 0, RE_STEPS - 1)
        i = np.minimum(at.astype(int), RE_STEPS - 2)
        j, f = np.arange(len(cl)), at - i
        return table[i, j] * (1 - f) + table[i + 1, j] * f


def strips(d, alpha, trim):
    """(place along the half span from 0 to 1, lift coefficient) for each strip of the right wing."""
    push, _ = physics._run(d, alpha, trim)[1]["wing_right"]
    edges = (1 - np.cos(np.linspace(0, np.pi, physics.CHORDWISE + 1))) / 2
    side = (1 - np.cos(np.linspace(0, np.pi, physics.SPANWISE + 1))) / 2
    return (side[1:] + side[:-1]) / 2, np.asarray(push) @ np.diff(edges)


def balanced(d, cl):
    """Angle of attack and tail change for level, balanced flight at each lift coefficient."""
    base, up, tail = (physics.lattice(d, a, t) for a, t in ((0, 0), (4, 0), (0, 4)))
    da, dt = (up - base) / 4, (tail - base) / 4
    cl = np.asarray(cl, float)
    return np.linalg.solve([[da[0], dt[0]], [da[1], dt[1]]], np.array([cl - base[0], np.full_like(cl, -base[1])]))


def stall_map(d, clmax_at, cl):
    """Share of its own lift limit that each strip uses, for every lift coefficient in cl."""
    where, base = strips(d, 0, 0)
    up, tail = strips(d, 4, 0)[1], strips(d, 0, 4)[1]
    alpha, trim = balanced(d, cl)
    local = base + np.outer(alpha, (up - base) / 4) + np.outer(trim, (tail - base) / 4)
    return where, local / clmax_at


def place(y):
    return "near the body" if y < 0.35 else "about halfway out" if y < 0.65 else "towards the tips"


def study(d, n):
    """Everything the page draws. The caller checks first that the design is inside what the model covers."""
    rho, s, c = n["air_density_kg_m3"], n["wing_area_m2"], n["mean_chord_m"]
    weight, cruise, stall = d["mass_kg"] * physics.G, d["cruise_speed_ms"], n["stall_speed_ms"]
    nu = cruise * c / n["reynolds_cruise"]
    sound = cruise / n["mach"]
    lift_low, lift_high = rules.max_lift_band(n["reynolds_stall"])
    stalls = [stall / math.sqrt(lift_high), stall, stall / math.sqrt(lift_low)]
    aim = max(1.6 * cruise, 2.5 * stall)
    if d["power.motor_kv"] is not None:  # go far enough to find the top speed
        extra = (n["drag_friction_n"] + n["drag_body_n"]) / cruise ** 2
        reach = np.linspace(aim, 100, 80)
        aim = max(aim, 1.2 * float(reach[np.argmax(power.Drive(d, rho).full(reach)[0] * d["power.motors"] < extra * reach ** 2)]))
    fastest = min(aim, rules.MACH_MAX * sound, rules.RE_MAX * nu / c)
    v = np.linspace(stall, max(fastest, 1.2 * stall), SPEEDS)
    every = (SPEEDS - 1) // (SHOWN - 1)
    v[every * round((cruise - v[0]) / (v[-1] - v[0]) * (SHOWN - 1))] = cruise  # so the page can show the cruise speed itself
    q = 0.5 * rho * v ** 2
    cl = weight / (q * s)

    # Making lift: the solver's induced drag is a quadratic in lift, so three points give all of it.
    three = np.array([cl[0], (cl[0] + cl[-1]) / 2, cl[-1]])
    angles = balanced(d, three)
    induced = np.polyval(np.polyfit(three, [physics.lattice(d, a, t)[2] for a, t in angles.T], 2), cl) * q * s
    chords = np.array([d["wing.tip_chord_m"], d["wing.root_chord_m"], c])
    foil = Foil(d["wing.airfoil"], stall * chords.min() / nu, v[-1] * chords.max() / nu)
    tail_c = d["tail.chord_m"]
    tail = Foil(d["tail.airfoil"], stall * tail_c / nu, v[-1] * tail_c / nu)
    re = v * c / nu
    friction = (foil.drag(re, cl) + tail.drag(v * tail_c / nu, np.zeros_like(v)) * d["tail.span_m"] * tail_c / s) * q * s
    body = q * (d["extra_drag_area_m2"] or 0.0)
    bands = np.array([rules.blend(rules.AIRFOIL_DRAG, x) for x in re])
    drag = [induced * rules.INDUCED_DRAG[0] + friction * bands[:, 0] + body * rules.BODY_DRAG[0], induced + friction + body,
            induced * rules.INDUCED_DRAG[1] + friction * bands[:, 1] + body * rules.BODY_DRAG[1]]

    def best(curves):
        """Speed at the lowest point of the best guess, and how far that moves across the range."""
        at = [float(v[int(np.argmin(x))]) for x in curves]
        return at[1], [min(at), max(at)], int(np.argmin(curves[1]))

    glide_at, glide_range, g = best(drag)
    air = [x * v for x in drag]
    long_at, long_range, p = best(air)

    slow = min(max(rules.DEFAULTS["speed_ratio_min"] * stall, v[0]), v[-1])  # the referee's own margin above the stall
    s_power = [float(np.interp(slow, v, x)) for x in air]
    where, _ = strips(d, 0, 0)
    local_chord = d["wing.root_chord_m"] + (d["wing.tip_chord_m"] - d["wing.root_chord_m"]) * where
    tops = foil.top(np.outer(v, local_chord) / nu)
    _, used = stall_map(d, tops, cl)
    # Where it starts: raise the lift, at the stall speed's own Reynolds numbers, until the first strip reaches its limit.
    more = np.linspace(0.3, 1.3, 201) * n["cl_max"]
    climb = stall_map(d, tops[0], more)[1]
    first = int(np.argmax(climb.max(axis=1) >= 1)) if (climb.max(axis=1) >= 1).any() else len(more) - 1
    start = int(np.argmax(climb[first]))
    outer = float(np.interp(0.75, where, climb[first]))

    keep = np.arange(0, SPEEDS, every)
    row = lambda x: np.asarray(x)[keep].tolist()
    return {
        "name": d["name"], "weight_guessed": bool({"parts", "mass_kg"} & set(d["assumed"])), "cruise_speed": cruise, "stall_speed": stalls, "drag_known": d["extra_drag_area_m2"] is not None,
        "speed": row(v), "lift": row(cl), "angle": row(balanced(d, cl)[0]),
        "drag": [row(x) for x in drag], "parts": {"lift": row(induced), "friction": row(friction), "body": row(body)},
        "power": [row(x) for x in air],
        "motor": drive_train(d, v, drag, rho, slow, keep) if d["power.motor_kv"] is not None else None,
        "glide": {"speed": glide_at, "range": glide_range, "ratio": [weight / drag[i][g] for i in (2, 1, 0)], "drag": float(drag[1][g])},
        "longest": {"speed": long_at, "range": long_range, "power": [float(x[p]) for x in air], "sink": float(air[1][p] / weight)},
        "slow": {"speed": slow, "power": s_power, "too_close": long_at < slow},
        "cruise_power": [float(np.interp(cruise, v, x)) for x in air],
        "map": {"span": where.tolist(), "used": used[keep].tolist(), "start": float(where[start]), "words": place(where[start]),
                "outer_left_pct": 100 * (1 - outer), "first": climb[first].tolist(),
                "wing": [d["wing.span_m"], d["wing.root_chord_m"], d["wing.tip_chord_m"], d["wing.sweep_deg"]]},
        "airfoils": [curves(d["wing.airfoil"], stall * c / nu, "At the stall"), curves(d["wing.airfoil"], cruise * c / nu, "In cruise")],
        "airfoil": d["wing.airfoil"], "tunnel": tunnel(d["wing.airfoil"], stall * c / nu, cruise * c / nu),
    }


def drive_train(d, v, drag, rho, slow, keep):
    """Flight time, distance and top speed with this motor, propeller and battery. Each has a (low, best, high) range:
    low is more drag, a worse propeller and a worse speed controller all at once."""
    drive = power.Drive(d, rho)
    m, cruise = drive.motors, d["cruise_speed_ms"]
    full = [np.maximum(drive.full(v, k)[0], 0) * m for k in drive.thrust_band]
    cases = [drive.cruise(v, drag[2 - i] / m, efficiency=drive.power_band[i], controller=rules.CONTROLLER[i]) for i in range(3)]
    watts, amps, throttle = cases[1][0] * m, cases[1][1], cases[1][2]
    charge = 60 * rules.USABLE_CHARGE * drive.hours * drive.volts  # watt-minutes
    minutes = [np.where(full[i] >= drag[2 - i], charge / (c[0] * m), np.nan) for i, c in enumerate(cases)]
    far = [x * 60 * v / 1000 for x in minutes]

    def peak(sets):
        ok = np.where((v >= slow) & np.isfinite(sets[1]), sets[1], -1)
        i = int(np.argmax(ok))
        return {"speed": float(v[i]), "value": [float(x[i]) for x in sets]} if ok[i] > 0 else None

    def fastest(i):
        ok = np.nonzero(full[i] >= drag[2 - i])[0]
        return float(v[ok[-1]]) if len(ok) else None

    at = int(np.argmin(abs(v - cruise)))
    still, still_amps, turns = (float(x[0]) for x in drive.full(0.0))
    limit = d["power.motor_max_a"]
    row = lambda x: np.asarray(x)[keep].tolist()
    return {"full": [row(x) for x in full], "watts": row(np.where(full[1] >= drag[1], watts, np.nan)), "minutes": [row(x) for x in minutes], "km": [row(x) for x in far],
            "longest": peak(minutes), "farthest": peak(far), "top_speed": [fastest(i) for i in range(3)], "end": float(v[-1]),
            "cruise": {"watts": float(watts[at]), "amps": float(amps[at]), "throttle_pct": float(100 * throttle[at]), "minutes": [float(x[at]) for x in minutes],
                       "km": [float(x[at]) for x in far]},
            "still": {"thrust": still * m, "per_weight": still * m / (d["mass_kg"] * physics.G), "amps": still_amps, "rpm": turns * 60, "limit": limit,
                      "too_much": limit is not None and still_amps > limit},
            "make": d["power.prop_make"], "notes": power.limits(d)[1]}


def curves(name, re, title):
    """Lift and drag of the airfoil up to its stall. Past that the model is wrong, so the curve stops."""
    cl, cd = physics.polar(name, re)
    top, bottom = int(np.argmax(cl)), int(np.argmin(cl[:25]))
    low, high = rules.blend(rules.AIRFOIL_LIFT, re)
    pick = slice(bottom, top + 1)
    return {"title": title, "reynolds": float(re), "angle": physics.ALPHAS[pick].tolist(), "lift": cl[pick].tolist(), "drag": cd[pick].tolist(),
            "top": [float(cl[top] * low), float(cl[top]), float(cl[top] * high)], "top_angle": float(physics.ALPHAS[top])}


def tunnel(name, stall_re, cruise_re):
    """What wind tunnel tests of this airfoil found, compared with the model. None if it is not one of the nine."""
    found = TUNNEL.get(name)
    if not found:
        return None
    lift, drag = found
    return {"lift_pct": lift[stall_re >= TUNNEL_SPLIT], "drag_pct": drag[cruise_re >= TUNNEL_SPLIT]}


def render(a):
    """Plain text for the command line."""
    f = lambda x, k=3: f"{x:.{k}g}"
    bare = "" if a["drag_known"] else " (wing and tail only: body drag was not given, so the real aircraft does worse)"
    g, e, m = a["glide"], a["longest"], a["map"]
    out = [f"# {a['name']}: analysis", "",
           f"- Stall speed: {f(a['stall_speed'][1])} m/s, likely {f(a['stall_speed'][0])} to {f(a['stall_speed'][2])}",
           f"- Farthest glide: at {f(g['speed'])} m/s (likely {f(g['range'][0])} to {f(g['range'][1])}), {f(g['ratio'][1])} m forward per metre down, "
           f"likely {f(g['ratio'][0])} to {f(g['ratio'][2])}{bare}"
           + (f". Close to the stall: keep above {f(a['slow']['speed'])} m/s" if g["speed"] < a["slow"]["speed"] else ""),
           f"- Longest time in the air: at {f(e['speed'])} m/s (likely {f(e['range'][0])} to {f(e['range'][1])}), where the air takes {f(e['power'][1])} W, "
           f"likely {f(e['power'][0])} to {f(e['power'][2])}{bare}. Motor and propeller losses come on top."
           + (f" That is too close to the stall to hold safely: at {f(a['slow']['speed'])} m/s, 1.3 times the stall speed, it takes {f(a['slow']['power'][1])} W." if a["slow"]["too_close"] else ""),
           f"- The stall starts {m['words']}, {m['start'] * 100:.0f}% of the way to the tip. At that moment the wing at 75% has {m['outer_left_pct']:.0f}% of its lift limit left.",
           "", "| Speed (m/s) | Drag (N) | Power (W) | Glide ratio | Most loaded part of the wing |", "|---|---|---|---|---|"]
    for i in range(0, len(a["speed"]), 6):
        used = max(a["map"]["used"][i])
        out.append(f"| {f(a['speed'][i])} | {f(a['drag'][1][i])} | {f(a['power'][1][i])} | {f(g['ratio'][1] * g['drag'] / a['drag'][1][i])} | {used * 100:.0f}% of its limit |")
    t = a["motor"]
    if t:
        r = lambda x, unit="": f"{f(x[1])}{unit}, likely " + " to ".join("cannot fly level" if y is None else f(y) for y in (x[0], x[2]))
        c, s = t["cruise"], t["still"]
        out += ["", "## With this motor, propeller and battery", "", f"- In cruise: {f(c['throttle_pct'])}% throttle, {f(c['amps'])} A, {f(c['watts'])} W from the battery"]
        if c["minutes"][1]:
            out.append(f"- Flight time in cruise: {r(c['minutes'], ' minutes')}. Distance: {r(c['km'], ' km')}")
        for k, title, unit in (("longest", "Longest flight", " minutes"), ("farthest", "Farthest flight", " km")):
            if t[k]:
                out.append(f"- {title}: at {f(t[k]['speed'])} m/s, {r(t[k]['value'], unit)}")
        out.append(f"- Top speed in level flight: {'none, it cannot hold level flight' if t['top_speed'][1] is None else r(t['top_speed'], ' m/s')}")
        out.append(f"- Standing still at full throttle: {f(s['thrust'])} N ({f(s['per_weight'])} times its weight), {f(s['amps'])} A"
                   + (f". That is over the motor's limit of {f(s['limit'])} A: use a smaller propeller or fewer cells" if s["too_much"] else ""))
        out.append("- Still air, landing with 20% of the charge left. The camera, radio and servos are not counted.")
    if a["weight_guessed"]:
        out += ["", "The weight is partly a guess, and the ranges here do not allow for that."]
    out += ["", "This decides no label. Run `check` for that."]
    return "\n".join(out)
