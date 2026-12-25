"""Every limit and error band the referee uses, in one place.

Each check gives a range (low, best guess, high), not one number:
  whole range meets the limit  -> PASS
  whole range breaks the limit -> FAIL
  the limit is inside the range -> CAN'T SAY

Bands marked ASSUMED are engineering judgement, not measurements. Replacing
them with measured ones is the top item in docs/BACKLOG.md.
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

# --- Error bands ---
WING_CLMAX_FACTOR = 0.9            # a finite wing stalls before its airfoil does (textbook)
CLMAX_LOW, CLMAX_HIGH = 0.75, 1.05 # ASSUMED. Model read about 10% high against Ladson (1988)
DRAG_LOW, DRAG_HIGH = 0.90, 1.35   # ASSUMED. Small aircraft drag is hard to predict
SM_LOW_PTS, SM_HIGH_PTS = -8.0, 3.0  # ASSUMED. Fuselage and propeller usually reduce stability
TRIM_BAND_DEG = 2.0                # ASSUMED

# --- Where the physics is trusted. Outside this, no check may say PASS or FAIL. ---
RE_MIN, RE_MAX = 8.0e4, 6.0e6      # wing Reynolds number at stall speed / at cruise
MACH_MAX = 0.3
ASPECT_RATIO_MIN = 4.0
SWEEP_MAX_DEG = 25.0
