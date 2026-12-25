"""How the aircraft moves sideways when nobody steers. Three motions, from the usual four-equation model:

  roll     how fast a roll stops once the push stops
  weaving  the tail swings from side to side while the wings rock (Dutch roll)
  spiral   a small bank slowly grows into a spiral, or levels itself

The solver gives the answers to slip, roll and yaw. rules.py says how far real aircraft strayed from it.
"""
import itertools
import math
from functools import lru_cache

import aerosandbox as asb
import numpy as np

from . import physics, rules

SPEED = 10.0  # the answers do not depend on it


@lru_cache(maxsize=64)
def _answers(shape, alpha, trim):
    d = dict(zip(physics.GEOMETRY, shape))
    plane, half = physics.build(d, trim, True), d["wing.span_m"] / 2

    def run(**motion):
        r = asb.VortexLatticeMethod(airplane=plane, op_point=asb.OperatingPoint(velocity=SPEED, alpha=alpha, **motion),
                                    spanwise_resolution=physics.SPANWISE, chordwise_resolution=physics.CHORDWISE).run()
        return [float(r[k]) for k in ("CY", "Cl", "Cn")]

    slip, small = 2.0, 0.2  # degrees, rad/s. Straight flight gives zero for all three, so one run each is enough
    size = small * half / SPEED
    return (tuple(x / math.radians(slip) for x in run(beta=slip)), tuple(x / size for x in run(p=small)), tuple(x / size for x in run(r=small)))


def answers(d, n):
    """Side force, roll and yaw coefficients for each unit of slip (radians), roll rate and yaw rate."""
    alpha, trim = min(max(n["alpha_cruise_deg"], -8.0), 12.0), min(max(n["tail_trim_deg"], -15.0), 15.0)
    slip, roll, yaw = _answers(tuple(d[k] for k in physics.GEOMETRY), float(alpha), float(trim))
    return {"CY_beta": slip[0], "Cl_beta": slip[1], "Cn_beta": slip[2], "CY_p": roll[0], "Cl_p": roll[1], "Cn_p": roll[2],
            "CY_r": yaw[0], "Cl_r": yaw[1], "Cn_r": yaw[2]}


def equations(k, mass, speed, density, area, span, roll_inertia, yaw_inertia):
    """d/dt of [slip, roll rate, yaw rate, bank]. k holds coefficients, single numbers or arrays of the same length."""
    push = 0.5 * density * speed ** 2 * area
    half = span / (2 * speed)
    y, l, n = push / (mass * speed), push * span / roll_inertia, push * span / yaw_inertia
    size = np.broadcast(y, l, n, *k.values()).shape
    a = np.zeros(size + (4, 4))
    a[..., 0, 0], a[..., 0, 1] = y * k["CY_beta"], y * k["CY_p"] * half
    a[..., 0, 2], a[..., 0, 3] = y * k["CY_r"] * half - 1, physics.G / speed
    a[..., 1, 0], a[..., 1, 1], a[..., 1, 2] = l * k["Cl_beta"], l * k["Cl_p"] * half, l * k["Cl_r"] * half
    a[..., 2, 0], a[..., 2, 1], a[..., 2, 2] = n * k["Cn_beta"], n * k["Cn_p"] * half, n * k["Cn_r"] * half
    a[..., 3, 1] = 1.0
    return a


def read(a):
    """(weaving speed rad/s, weaving damping, spiral growth per second, roll time s) of one set of equations."""
    roots = np.linalg.eigvals(a)
    swings = sorted((r for r in roots if r.imag > 1e-6), key=abs)
    speed, damping, rest = float("nan"), 1.0, list(roots)
    if swings:  # the fastest swing is the weaving. No swing at all counts as fully damped
        weave = swings[-1]
        speed, damping = abs(weave), -weave.real / abs(weave)
        rest = [r for r in roots if abs(abs(r.imag) - weave.imag) > 1e-6 or abs(r.real - weave.real) > 1e-6]
    slowest, fastest = max(r.real for r in rest), min(r.real for r in rest)
    return float(speed), float(damping), float(slowest), -1 / float(fastest) if fastest < 0 else float("inf")


def body_dihedral(aspect_ratio, height, across, span):
    """Extra roll from slip, per radian, from a body whose middle is this far below the wing (DATCOM). Negative acts like dihedral."""
    return -1.2 * math.sqrt(aspect_ratio) * height / span * 2 * across / span


def wing_heights(d, n, k):
    """(low, best, high) of what the wing's height on the body adds to roll from slip, roll from yaw and yaw from roll.
    One cause, so the three change together. Without wing.position it covers a high, a middle and a low wing."""
    span, depth = d["wing.span_m"], d["body_depth_m"]
    across = 2 * math.sqrt(depth * (d["body_width_m"] or depth) / math.pi)  # a round body of the same area
    body = body_dihedral(n["aspect_ratio"], depth / 2, across, span)

    def shift(height, share):
        drop = height * rules.BALANCE_DROP * depth / 2 / span  # the balance point is below a high wing, so the fin stands taller above it
        return k["CY_beta"] * drop + height * share * body, k["CY_r"] * drop, 2 * k["Cn_beta"] * drop

    little, usual, most = rules.WING_HEIGHT_EFFECT
    if d["wing.position"] is None:
        return shift(1, most), shift(0, usual), shift(-1, most)
    height = rules.WING_HEIGHTS[d["wing.position"]]
    if height == 0:
        return tuple(shift(x, usual) for x in (rules.WING_NEAR_MIDDLE, 0, -rules.WING_NEAR_MIDDLE))
    return tuple(shift(height, x) for x in (little, usual, most))


def study(d, n, straighten):
    """Ranges for each motion. straighten is physics.straighten's answer; None without a fin's size,
    or when the fin cannot hold the aircraft straight."""
    if straighten is None or straighten[1] <= 0:  # the nose never comes back, so there is nothing to swing or settle
        return None
    k = answers(d, n)
    span, mass = d["wing.span_m"], d["mass_kg"]
    turn = [math.degrees(x / 100 * rules.YAW_TARGET_PER_DEG) for x in straighten]
    if d["pitch_inertia_kg_m2"] is not None:
        known = rules.INERTIA_PARTS if d.get("inertia_from_parts") else rules.INERTIA_KNOWN
        pitch = [d["pitch_inertia_kg_m2"] * x for x in known]
    else:
        pitch = [mass * (x * d["length_m"] / 2) ** 2 for x in rules.GYRATION]
    roll = [mass * (x * span) ** 2 for x in rules.ROLL_GYRATION]
    # Best guess first, then each uncertain thing on its own at its low and high end.
    unsure = (turn, wing_heights(d, n, k), rules.ROLL_FROM_SLIP, rules.ROLL_FROM_YAW, rules.YAW_DAMPING, rules.YAW_FROM_ROLL, roll, pitch)
    best = [x[1] for x in unsure]
    alone = [best[:i] + [x[end]] + best[i + 1:] for i, x in enumerate(unsure) for end in (0, 2)]
    cases = [best, *alone, *itertools.product(*((x[0], x[2]) for x in unsure))]  # then all of them together, every combination
    t, place, slip, turning, damp, cross, ix, iy = (np.array(x) for x in zip(*cases))
    a = equations({**{key: np.full(len(t), k[key]) for key in ("CY_beta", "CY_p", "CY_r", "Cl_p")}, "Cl_beta": k["Cl_beta"] + place[:, 0] + slip, "Cn_beta": t,
                   "Cl_r": k["Cl_r"] + place[:, 1] + turning, "Cn_r": k["Cn_r"] * damp, "Cn_p": k["Cn_p"] + place[:, 2] + cross},
                  mass, d["cruise_speed_ms"], n["air_density_kg_m3"], n["wing_area_m2"], span, ix, ix + iy)
    speed, damping, growth, settle = np.array([read(x) for x in a]).T

    def band(x):
        """The errors have nothing to do with each other, so they are combined as the root of the sum of squares."""
        change = np.nan_to_num((x[1:1 + len(alone)] - x[0]).reshape(-1, 2))
        down, up = np.minimum(change.min(axis=1), 0), np.maximum(change.max(axis=1), 0)
        return float(x[0] - math.hypot(*down)), float(x[0]), float(x[0] + math.hypot(*up))

    def widest(x):
        found = x[np.isfinite(x)]  # some combinations do not swing at all
        return (float(found.min()), float(x[0]), float(found.max())) if len(found) else (float("nan"),) * 3

    # Two real drones settle faster than the combined range allows, so the top end of the damping, which decides no label,
    # is the widest one. The weaving and roll speeds are only for information, so they get the widest range too.
    low = max(band(damping)[0], -1.0)
    return {"weave_speed": widest(speed), "weave": (low, float(damping[0]), min(widest(damping)[2], 1.0)),
            "spiral": tuple(100 * x for x in band(growth)), "roll_time": widest(settle)}
