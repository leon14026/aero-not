"""Every limit and error band the referee uses, in one place.

Each check gives a range (low, best guess, high), not one number:
  whole range meets the limit  -> PASS
  whole range breaks the limit -> FAIL
  the limit is inside the range -> CAN'T SAY

Bands marked MEASURED come from wind tunnel tests (docs/VALIDATION.md). Bands marked
ASSUMED are engineering judgement. Replacing those is in docs/BACKLOG.md.
"""

# --- Limits. A design's "requirements" block can override those in DEFAULTS. ---
DEFAULTS = {
    "speed_ratio_min": 1.3,        # cruise speed / stall speed
    "static_margin_min_pct": 5.0,  # % of mean chord; below this it is twitchy
    "static_margin_max_pct": 30.0, # above this it is nose-heavy and sluggish
    "gust_ms": 3.0,                # upward gust that must not stall the wing
    "thrust_ratio_min": 1.5,       # available thrust / cruise drag
}
TRIM_LIMIT_DEG = 8.0               # tail angle change needed for level flight

# --- Error bands: real value divided by model value ---
# MEASURED: eight airfoils for lift, nine for drag. The model gets much worse at low Reynolds number.
RE_LOW, RE_HIGH = 1.25e5, 1.5e5    # below the first use BELOW, above the second use ABOVE, blend between
AIRFOIL_LIFT = {"below": (0.75, 1.06), "above": (0.90, 1.06)}
AIRFOIL_DRAG = {"below": (0.90, 1.45), "above": (0.95, 1.25)}
WING_CLMAX_FACTOR = 0.9            # a finite wing stalls before its airfoil does (textbook)
WING_LIFT = (0.94, 1.05)           # ASSUMED: how far a real wing strays from that factor
INDUCED_DRAG = (0.95, 1.10)        # ASSUMED
BODY_DRAG = (0.80, 1.30)           # ASSUMED: the user's own drag area is rarely exact
SM_LOW_PTS, SM_HIGH_PTS = -8.0, 3.0  # ASSUMED. Fuselage and propeller usually reduce stability
TRIM_BAND_DEG = 2.0                # ASSUMED


def blend(band, reynolds):
    """The (low, high) band at a Reynolds number."""
    t = min(max((reynolds - RE_LOW) / (RE_HIGH - RE_LOW), 0.0), 1.0)
    return tuple(a + (b - a) * t for a, b in zip(band["below"], band["above"]))


def max_lift_band(reynolds):
    low, high = blend(AIRFOIL_LIFT, reynolds)
    return low * WING_LIFT[0], high * WING_LIFT[1]


# --- Where the physics is trusted. Outside this, no check may say PASS or FAIL. ---
RE_MIN, RE_MAX = 8.0e4, 6.0e6      # wing Reynolds number at stall speed / at cruise
MACH_MAX = 0.3
ASPECT_RATIO_MIN = 4.0
SWEEP_MAX_DEG = 25.0
