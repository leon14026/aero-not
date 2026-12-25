"""Compare Aeronaut with published tests of whole aircraft, and write docs/WHOLE_AIRCRAFT.md.

    python scripts/measure_aircraft.py

The shapes and the measured values are in docs/aircraft.json.
"""
import json
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from aeronot import physics, rules, spec  # noqa: E402


def load(a):
    """The design as the engine sees it. Full-size aircraft are heavier than the referee accepts, so the weight goes in last."""
    kg = a["design"]["mass_kg"]
    return spec.parse({**a["design"], "name": a["name"], "mass_kg": min(kg, 20)}) | {"mass_kg": kg}


def compare(a):
    """{what: (measured low, measured high, solver alone, our low, our best, our high)}"""
    d = load(a)
    n = physics.analyse(d)
    area = n["wing_area_m2"] / a.get("reference_area_m2", n["wing_area_m2"])
    out = {}

    def add(key, solver, low, best, high):
        if key in a["measured"]:
            out[key] = (*a["measured"][key], solver, low, best, high)

    slope = math.degrees(n["lift_slope_per_deg"]) * area
    add("lift_slope_per_rad", slope, slope, slope, slope)
    sm = n["static_margin_pct"]
    add("static_margin_pct", sm - rules.SM_SHIFT_PTS, sm - rules.SM_BAND_PTS, sm, sm + rules.SM_BAND_PTS)
    # % of a target per degree -> per radian
    low, best, high = (math.degrees(x / 100 * rules.YAW_TARGET_PER_DEG) for x in physics.straighten(d, n))
    add("yaw_stiffness_per_rad", best, low, best, high)
    lift = n["cl_max"] * area
    weak, strong = rules.max_lift_band(n["reynolds_stall"])
    add("cl_max", lift, lift * weak, lift, lift * strong)
    return out


NAMES = {"static_margin_pct": ("Pitch stability (static margin, % of chord)", 1), "yaw_stiffness_per_rad": ("Yaw stiffness, per radian", 3),
         "cl_max": ("Highest lift coefficient", 2), "lift_slope_per_rad": ("Lift gained with angle, per radian", 2)}


def report(aircraft):
    found = {a["name"]: compare(a) for a in aircraft}
    span = lambda a, b, k: f"{a:.{k}f}" if f"{a:.{k}f}" == f"{b:.{k}f}" else f"{a:.{k}f} to {b:.{k}f}"
    out = ["# Checked against whole aircraft", "",
           "Written by `scripts/measure_aircraft.py` from `aircraft.json`. The airfoil tests are in [VALIDATION.md](VALIDATION.md).", "",
           "Three aircraft is a small sample. Two of them are full size, and only one is the size Aeronaut is for. So these ranges have "
           "evidence behind them now, but they are not proven.", ""]
    for key, (title, k) in NAMES.items():
        out += [f"## {title}", "", "| Aircraft | Measured | Solver alone | Aeronaut's best guess | Aeronaut's range |", "|---|---|---|---|---|"]
        for name, rows in found.items():
            if key in rows:
                m0, m1, solver, low, best, high = rows[key]
                out.append(f"| {name} | {span(m0, m1, k)} | {solver:.{k}f} | {best:.{k}f} | "
                           f"{'none used' if key == 'lift_slope_per_rad' else span(low, high, k)} |")
        out += ["", NOTES[key], ""]
    out += ["## The aircraft", ""]
    out += [f"- **{a['name']}:** {a['what']}. {a['caution']}" for a in aircraft]
    out += ["", "## Tail angle for level flight", "",
            "On the Navion, with the tail set 5 degrees nose down, the measured nose-up push matches ours at the same lift to within what 2 degrees "
            "of tail angle would do. That is the range the trim check uses. It is one aircraft, so the range is still marked ASSUMED.", "",
            "## Sources", "",
            "- Navion: J. Shivers, M. Fink and G. Ware, *Full-Scale Wind-Tunnel Investigation of the Static Longitudinal and Lateral Characteristics of a "
            "Light Single-Engine Low-Wing Airplane*, [NASA TN D-5857](https://ntrs.nasa.gov/citations/19700022370), 1970. Figures 2, 5, 23 and 25.",
            "- Ultra Stick 120: NASA Langley tunnel tests of the University of Minnesota's FASER aircraft. Geometry and values as collected by the "
            "[da3Dalus](https://github.com/szymansk/da3dalus) project (Apache-2.0).",
            "- Cessna 172: [published stability values](https://de3mirror.flightgear.org/fgdata/fgdata_2020_3/Aircraft-uiuc/models/cessna172/linear.html)", ""]
    return "\n".join(out)


NOTES = {
    "static_margin_pct": "The solver sees a wing and a tail, with no body and no propeller. All three real aircraft were less stable than that, by 4 to 14 "
                         "points. So Aeronaut's range now runs from no loss at all to 15 points, with the best guess halfway. Before this, it took nothing off and allowed 8 down and 3 up, "
                         "which left the Ultra Stick outside. The cost is that fewer designs pass for certain.",
    "yaw_stiffness_per_rad": "This comparison found a fault. The fin always stood at the height of the wing, even when the tail sat higher or lower. "
                             "A fin standing on its tail works harder, because the tail stops air slipping round its lower edge. With the fin moved onto the tail, "
                             "it still needs 1.08 to 1.28 times the solver's force to match. The range now goes up to 1.3. The best guess is left alone, so it leans cautious.",
    "cl_max": "Real wings gave less lift than the best guess, so the low end of the range moved down (0.94 to 0.90 of the usual 90% rule). "
              "The Navion's own airfoils are not in our library, so its row is the weaker one.",
    "lift_slope_per_rad": "No range is used for this one. The body and gaps cost the full-size aircraft about a tenth, which matters little to the checks that use it.",
}


if __name__ == "__main__":
    aircraft = json.loads((ROOT / "docs/aircraft.json").read_text(encoding="utf-8"))
    text = report(aircraft)
    (ROOT / "docs/WHOLE_AIRCRAFT.md").write_text(text, encoding="utf-8")
    print(text)
