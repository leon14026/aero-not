"""Every label, limit and error band the referee uses, in one place.

Each check gives a range (low, best guess, high), not one number, and a scale cut
into labels. See docs/LABELS.md for what they mean and where they come from.

  range inside one label               -> that label
  range touches PASS and one other     -> "Possibly" that other label
  range touches CATASTROPHIC and more  -> CAN'T SAY, so a possible disaster is never hidden

Bands marked MEASURED come from wind tunnel and flight tests (docs/VALIDATION.md, docs/WHOLE_AIRCRAFT.md). Bands marked
ASSUMED are engineering judgement. Replacing those is in docs/BACKLOG.md.
"""
import math

from . import tunnel

PASS, SLUGGISH, DYNAMIC, CATASTROPHIC, CANT = "PASS", "SLUGGISH", "DYNAMIC", "CATASTROPHIC", "CAN'T SAY"
INF = float("inf")

# --- Where PASS begins and ends. A design's "requirements" block can override these. ---
DEFAULTS = {
    "speed_ratio_min": 1.3,        # cruise speed / stall speed. The FAA's classic approach margin
    "static_margin_min_pct": 5.0,  # % of mean chord. Bottom of the ideal range in MIT's design notes
    "static_margin_max_pct": 30.0, # OURS: between MIT's ideal (15) and "undesirable" (40)
    "gust_ms": 3.0,                # OURS: an upward gust that should not stall the wing
    "thrust_ratio_min": 1.5,       # OURS: available thrust / cruise drag
}
TRIM_PASS_DEG, TRIM_MAX_DEG = 8.0, 15.0  # OURS: tail angle change needed for level flight

# How fast the nose corrects itself, as frequency x sqrt(span / g), which is the same number for a model and
# its full-size twin (Froude scaling). Lines drawn from pilot comments on two small drones as their balance
# point was moved back (Foster, BYU, 2004): "good" down to 2.7 and 3.6, "degraded" at 2.1 and 3.1, "barely
# flyable" or worse from 1.5 and 2.6.
NOSE_SPEED_PASS, NOSE_SPEED_MIN = 3.3, 1.5
DAMPING_PASS = 0.3                 # every swinging motion should damp at least this well (NASA/CR-2020-220564)


# How strongly the aircraft straightens after a sideways push: yaw stiffness (Cn-beta) as a % of Raymer's
# target of 0.001 per degree for slow aircraft.
YAW_TARGET_PER_DEG = 0.001
# Sideways motions, from the US military standard MIL-F-8785C, light aircraft in cruise, level 1.
WEAVE_PASS = 0.08                  # damping ratio of the weaving (Dutch roll)
SPIRAL_DOUBLE_S = 20.0             # a small bank should take at least this long to double, for an aircraft of SPIRAL_SPAN_M
SPIRAL_SPAN_M = 11.0               # about a Cessna 172. Smaller aircraft live faster: time scales with the square root of span
YAW_PASS_PCT = 80.0                # OURS: about what was measured in flight on the Ultra Stick 25e drone (82)


def scales(lim, max_stall_speed=None, span=1.0):
    """The labels along each check's scale, as (from, to, label)."""
    froude = (9.80665 / span) ** 0.5
    spiral = 100 * 0.693147 / SPIRAL_DOUBLE_S * (SPIRAL_SPAN_M / span) ** 0.5  # % per second
    return {
        "speed_ratio": [(-INF, 1.0, CATASTROPHIC), (1.0, lim["speed_ratio_min"], DYNAMIC),
                        (lim["speed_ratio_min"], INF, PASS)],
        "stall_speed": [(-INF, max_stall_speed, PASS), (max_stall_speed, INF, DYNAMIC)] if max_stall_speed else [],
        "gust": [(-INF, 1.0, DYNAMIC), (1.0, INF, PASS)],
        "stability": [(-INF, 0.0, CATASTROPHIC), (0.0, lim["static_margin_min_pct"], DYNAMIC),
                      (lim["static_margin_min_pct"], lim["static_margin_max_pct"], PASS),
                      (lim["static_margin_max_pct"], INF, SLUGGISH)],
        "trim": [(-INF, -TRIM_MAX_DEG, CATASTROPHIC), (-TRIM_MAX_DEG, -TRIM_PASS_DEG, SLUGGISH),
                 (-TRIM_PASS_DEG, TRIM_PASS_DEG, PASS), (TRIM_PASS_DEG, TRIM_MAX_DEG, SLUGGISH),
                 (TRIM_MAX_DEG, INF, CATASTROPHIC)],
        "thrust": [(-INF, 1.0, CATASTROPHIC), (1.0, lim["thrust_ratio_min"], SLUGGISH),
                   (lim["thrust_ratio_min"], INF, PASS)],
        "nose_speed": [(-INF, NOSE_SPEED_MIN * froude, CATASTROPHIC),
                       (NOSE_SPEED_MIN * froude, NOSE_SPEED_PASS * froude, DYNAMIC),
                       (NOSE_SPEED_PASS * froude, INF, PASS)],
        "nose_damping": [(-INF, 0.0, CATASTROPHIC), (0.0, DAMPING_PASS, DYNAMIC), (DAMPING_PASS, INF, PASS)],
        "weave": [(-INF, 0.0, CATASTROPHIC), (0.0, WEAVE_PASS, DYNAMIC), (WEAVE_PASS, INF, PASS)],
        "spiral": [(-INF, spiral, PASS), (spiral, INF, DYNAMIC)],
        "straighten": [(-INF, 0.0, CATASTROPHIC), (0.0, YAW_PASS_PCT, DYNAMIC), (YAW_PASS_PCT, INF, PASS)],
    }


# --- Error bands: real value divided by model value ---
RE_LOW, RE_HIGH = 1.25e5, 1.5e5    # below the first use BELOW, above the second use ABOVE, blend between
# MEASURED: airfoil lift at the stall, in 74 airfoils (docs/VALIDATION.md). (low, best, high). The middle 95% of runs, rounded.
AIRFOIL_LIFT = (0.84, 0.94, 1.05)
# MEASURED on four airfoils only: with a lot of camber (the high-lift S1223 and E423, say) the model is far too hopeful when slow.
HIGH_CAMBER = {"below": (0.65, 0.76, 0.93), "above": (0.75, 0.93, 1.05)}
CAMBER_FROM, CAMBER_TO = 6.0, 8.0  # % of chord: ordinary up to the first, HIGH_CAMBER from the second, blend between
# MEASURED: the same airfoil tested again, with another model or in another year, came out within this in 54 of 57 comparisons.
AIRFOIL_REPEAT = 0.06
# MEASURED on nine whole wings (docs/WHOLE_AIRCRAFT.md): real / worked out strip by strip, after the airfoil's own correction.
WING_LIFT = (0.855, 0.95, 1.045)
# MEASURED on nine airfoils. The model gets much worse at low Reynolds number.
AIRFOIL_DRAG = {"below": (0.90, 1.45), "above": (0.95, 1.25)}
INDUCED_DRAG = (0.95, 1.10)        # ASSUMED
BODY_DRAG = (0.80, 1.30)           # ASSUMED: the user's own drag area is rarely exact
# Pitch stability lost to the body and the propeller, from NACA Report 711 (flight tests of 15 aircraft). MEASURED: see
# docs/WHOLE_AIRCRAFT.md. The solver sees neither.
BODY_FACTOR = ((10, 20, 30, 40, 50, 60), (0.07, 0.28, 0.59, 0.98, 1.63, 2.72))  # wing quarter chord, % of length from the nose: K
PROP_FACTOR = 0.65                 # stability with the propeller idling and at cruise power was "very nearly the same"
# Real minus ours, once both are taken off. Nine full-size aircraft in flight: -2.4 to +2.1. Low end: the Ultra Stick 120 (-7) and
# the Navion at climb power (-5.5). High end: the Cessna 172 (+3).
SM_LOW_PTS, SM_HIGH_PTS = -7.5, 3.5
PROP_UNKNOWN_PTS = (0.0, 4.0, 8.0)  # no propeller given. The nine aircraft lost 2.6 to 7.9, and a glider loses nothing
LOSS_UNKNOWN_PTS = (0.0, 7.5, 15.0)  # no body size given either: the whole spread that was measured, 1.4 to 14
TRIM_BAND_DEG = 2.0                # ASSUMED. One aircraft checked, within 2 (docs/WHOLE_AIRCRAFT.md)
# How spread out the weight is: pitch radius of gyration / half the length (low, best, high).
# From published values: Cessna 172 0.31, Ultra Stick 25e 0.40 to 0.52, Ultra Stick 120 0.56.
GYRATION = (0.30, 0.42, 0.56)
INERTIA_KNOWN = (0.9, 1.0, 1.1)     # ASSUMED: pitch inertia that was measured or came from CAD
INERTIA_PARTS = (0.8, 1.0, 1.25)   # ASSUMED: added up from a parts list, which leaves out height, glue and wiring
PITCH_DAMPING = (0.5, 1.1)         # flight tests of the Ultra Stick 25e found about half the predicted damping

# The body pushes the nose the wrong way in a sideslip (Raymer, equation 16.50: 1.3 x volume / (wing area x span)).
BODY_FILL = (0.30, 0.42, 0.60)     # ASSUMED: body volume / (length x depth squared)
# MEASURED (docs/WHOLE_AIRCRAFT.md): real / solver. Small plate wings gave 1.04 to 1.28, the fins of three aircraft 1.08 to 1.28,
# and full-size tails as low as 0.88 (NACA Report 711, figure 7).
FIN_LIFT = (0.88, 1.15, 1.30)


# Sideways motions: how far real aircraft are from the solver (docs/WHOLE_AIRCRAFT.md, "Sideways motions").
# Where the wing sits on the body. A high wing acts like more dihedral and a low wing like less. DATCOM's formula for it is
# 1.2 sqrt(aspect ratio) (height above the body's middle / span) (2 x body diameter / span), per radian.
# WING_HEIGHT_EFFECT is how much of it real aircraft show. NACA TN 2504's tunnel models 0.8 to 1.3 and Cessna 172 1.0, but the low-wing Navion about 0.2.
WING_HEIGHT_EFFECT = (0.0, 1.0, 1.25)
WING_HEIGHTS = {"high": 1.0, "middle": 0.0, "low": -1.0}  # in half body depths
WING_NEAR_MIDDLE = 0.25        # OURS: "middle" may be this far off
BALANCE_DROP = 0.5             # OURS: the balance point is half way from the wing to the middle of the body
# What is left over after that, added to the solver's: Cessna 172 -0.006 to 0.01, both Ultra Sticks 0.00 to 0.013 with no wing height effect.
ROLL_FROM_SLIP = (-0.01, 0.0, 0.015)
ROLL_FROM_YAW = (-0.01, 0.0, 0.02)  # Cessna 172 +0.017. The low end is OURS
YAW_DAMPING = (0.85, 1.0, 2.8)     # times the solver's. Cessna 172 1.05, Ultra Stick 25e in flight 2.8
YAW_FROM_ROLL = (0.0, 0.0, 0.09)   # added. Ultra Stick 25e in flight +0.09
ROLL_GYRATION = (0.10, 0.13, 0.17)  # roll radius of gyration / span. Cessna 172 0.10, Ultra Stick 120 0.14 to 0.17, 25e 0.17


def blend(band, reynolds):
    """The (low, high) band at a Reynolds number."""
    t = min(max((reynolds - RE_LOW) / (RE_HIGH - RE_LOW), 0.0), 1.0)
    return tuple(a + (b - a) * t for a, b in zip(band["below"], band["above"]))


def mix(a, b, t):
    """a at t = 0, b at t = 1."""
    t = min(max(t, 0.0), 1.0)
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def airfoil_lift(name, camber, reynolds):
    """(low, best, high) of the airfoil's real maximum lift / the model's. An airfoil with its own wind tunnel tests uses those."""
    usual = mix(AIRFOIL_LIFT, blend(HIGH_CAMBER, reynolds), (camber - CAMBER_FROM) / (CAMBER_TO - CAMBER_FROM))
    if name not in tunnel.LIFT:
        return usual
    below, above, fastest = tunnel.LIFT[name]
    own = [(min(low, best * (1 - AIRFOIL_REPEAT)), best, max(high, best * (1 + AIRFOIL_REPEAT))) if best else usual for low, best, high in (below, above)]
    # Past its fastest test, go back to the usual range by twice that Reynolds number.
    return mix(blend({"below": own[0], "above": own[1]}, reynolds), usual, math.log2(reynolds / fastest))


def max_lift(name, camber, reynolds):
    """(low, best, high) for a whole wing: real / solver. The airfoil's error and the wing's have nothing to do with each other,
    so the two ranges add up as the root of the sum of their squares."""
    foil = airfoil_lift(name, camber, reynolds)
    best = foil[1] * WING_LIFT[1]
    down, up = (math.hypot(foil[i] / foil[1] - 1, WING_LIFT[i] / WING_LIFT[1] - 1) for i in (0, 2))
    return best * (1 - down), best, best * (1 + up)


# --- Guessed weights: real / guess. docs/LABELS.md, "Guessed weights", has the evidence, which is thin. ---
# MEASURED, rounded outwards: a 56 kg drone's seven parts came out at 0.82 to 1.20 of their estimates, and one at 1.69. Half of 46
# spacecraft instruments ended between 0.99 and 1.27 of their early estimate, 1.14 on average, so the top end is further out.
GUESSED_PART = (0.75, 1.4)
GUESSED_MASS = (0.85, 1.2)         # a guessed total. Whole small aircraft came out at 0.92 to 1.10 of theirs. Rounded outwards: OURS
GUESSED_BALANCE = 0.05             # OURS: a guessed balance point may be this much of the mean chord off, as in the stress test


# --- Where the physics is trusted. Outside this, every check says CAN'T SAY. ---
RE_MIN, RE_MAX = 8.0e4, 6.0e6      # wing Reynolds number at stall speed / at cruise
# Below this at the stall, the check carries a warning. In very still air (0.02% turbulence) one wing held its lift at Re 95,000 and
# lost a third of it at 92,000 (Abtahi 1985, docs/WHOLE_AIRCRAFT.md). In an ordinary tunnel the same airfoil did not, so the range stays.
RE_FRAGILE = 1.0e5
MACH_MAX = 0.3
ASPECT_RATIO_MIN = 4.0
SWEEP_MAX_DEG = 25.0

# --- Propeller, motor and battery ---
# MEASURED (docs/PROPULSION.md): real / formula, for nine APC propellers it was fitted to and five from other makers.
PROP_THRUST = {"apc": (0.83, 1.0, 1.2), "other": (0.6, 1.0, 1.65)}       # at the same speed and turns
PROP_EFFICIENCY = {"apc": (0.90, 1.0, 1.13), "other": (0.80, 1.0, 1.07)}  # doing the same job
CONTROLLER = (0.80, 0.90, 0.97)    # speed controller efficiency
USABLE_CHARGE = 0.8                # OURS: the usual rule of landing with 20% left
