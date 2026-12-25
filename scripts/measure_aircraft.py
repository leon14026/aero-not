"""Compare Aeronaut with published tests of whole aircraft, and write docs/WHOLE_AIRCRAFT.md.

    python scripts/measure_aircraft.py

The shapes and the measured values are in docs/aircraft.json and docs/naca711.json.
"""
import json
import math
import pathlib
import statistics
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from aeronot import physics, rules, spec  # noqa: E402


def load(a):
    """The design as the engine sees it. Full-size aircraft are heavier than the referee accepts, so the weight goes in last."""
    kg = a["design"]["mass_kg"]
    return spec.parse({**a["design"], "name": a["name"], "mass_kg": min(kg, 20)}) | {"mass_kg": kg, "power.prop_diameter_in": a["propeller"]["diameter_in"]}


def flown(r):
    """One aircraft of NACA Report 711: (measured, solver alone, body, propeller, our low, best, high), all in % of chord.
    The report measured how far the elevator moves for each degree of attack. Its own charts turn that into static margin."""
    root = 2 * r["wing_area"] / r["wing_span"] / (1 + 1 / r["wing_taper"])
    tip, chord = root / r["wing_taper"], r["tail_area"] / r["tail_span"]
    cg = root / 4 - r["balance_ahead_of_quarter_chord"]
    tail, nose = cg + r["balance_to_hinge"] - (1 - r["elevator_share"]) * chord, cg - r["balance_to_prop"]
    k = 0.05  # shrunk to the size of a model, because the coefficients do not depend on size
    d = spec.parse({"mass_kg": 5, "cruise_speed_ms": 20, "cg_x_m": cg * k, "length_m": (tail + chord - nose) * k,
                    "body_depth_m": r["body_width"] * k, "body_width_m": r["body_width"] * k,
                    "wing": {"span_m": r["wing_span"] * k, "root_chord_m": root * k, "tip_chord_m": tip * k, "airfoil": "naca2412", "dihedral_deg": 3,
                             "sweep_deg": math.degrees(math.atan((root - tip) / 2 / r["wing_span"]))},
                    "tail": {"span_m": r["tail_span"] * k, "chord_m": chord * k, "x_m": tail * k,
                             "z_m": r["tail_height_share"] * r["wing_span"] / 2 * k}}) | {
        "power.prop_diameter_in": r["prop_diameter"] * k / 0.0254, "power.motors": 1.0}
    n = physics.analyse(d)
    elevator = np.interp(r["elevator_share"], (0.1, 0.2, 0.3, 0.4, 0.5, 0.6), (0.27, 0.41, 0.50, 0.58, 0.65, 0.72))  # figure 3
    tail_slope = np.interp(r["tail_aspect_ratio"], (3, 3.5, 4, 4.5, 5), (2.77, 3.2, 3.55, 3.8, 4.0))  # figure 7
    push = elevator * 0.9 * tail_slope * r["balance_to_hinge"] * r["tail_area"] / (r["wing_area"] * n["mean_chord_m"] / k)
    measured = 100 * r["flight_elevator_per_alpha"] * push / math.degrees(n["lift_slope_per_deg"])
    return tuple(float(x) for x in (measured, n["static_margin_solver_pct"], n["body_loss_pct"], n["prop_loss_pct"],
                                    n["static_margin_low_pct"], n["static_margin_pct"], n["static_margin_high_pct"]))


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
    add("static_margin_pct", n["static_margin_solver_pct"], n["static_margin_low_pct"], sm, n["static_margin_high_pct"])
    # % of a target per degree -> per radian
    low, best, high = (math.degrees(x / 100 * rules.YAW_TARGET_PER_DEG) for x in physics.straighten(d, n))
    add("yaw_stiffness_per_rad", best, low, best, high)
    lift = n["cl_max"] * area
    weak, strong = rules.max_lift_band(n["reynolds_stall"])
    add("cl_max", lift, lift * weak, lift, lift * strong)
    return out


NAMES = {"static_margin_pct": ("Pitch stability (static margin, % of chord)", 1), "yaw_stiffness_per_rad": ("Yaw stiffness, per radian", 3),
         "cl_max": ("Highest lift coefficient", 2), "lift_slope_per_rad": ("Lift gained with angle, per radian", 2)}


def report(aircraft, naca):
    flights = [(r["aircraft"], flown(r)) for r in naca["rows"]]
    miss = [f[5] - f[0] for _, f in flights]
    found = {a["name"]: compare(a) for a in aircraft}
    span = lambda a, b, k: f"{a:.{k}f}" if f"{a:.{k}f}" == f"{b:.{k}f}" else f"{a:.{k}f} to {b:.{k}f}"
    out = ["# Checked against whole aircraft", "",
           "Written by `scripts/measure_aircraft.py` from `aircraft.json`. The airfoil tests are in [VALIDATION.md](VALIDATION.md).", "",
           "Pitch stability is checked against twelve aircraft, and the rest against two or three. Only the Ultra Stick is the size Aeronaut is for. "
           "So these ranges have evidence behind them, but for small aircraft they are not proven.", ""]
    for key, (title, k) in NAMES.items():
        out += [f"## {title}", "", "| Aircraft | Measured | Solver alone | Aeronaut's best guess | Aeronaut's range |", "|---|---|---|---|---|"]
        for name, rows in found.items():
            if key in rows:
                m0, m1, solver, low, best, high = rows[key]
                out.append(f"| {name} | {span(m0, m1, k)} | {solver:.{k}f} | {best:.{k}f} | "
                           f"{'none used' if key == 'lift_slope_per_rad' else span(low, high, k)} |")
        out += ["", NOTES[key], ""]
        if key == "static_margin_pct":
            out += ["### Nine aircraft measured in flight", "",
                    "NACA Report 711 lists the dimensions of its aircraft and how stable each was in a glide, propeller idling. These are its single-engine ones.", "",
                    "| Aircraft in the report | Measured | Solver alone | Lost to the body | Lost to the propeller | Aeronaut's best guess | Out by |",
                    "|---|---|---|---|---|---|---|"]
            out += [f"| {name} | {f[0]:.1f} | {f[1]:.1f} | {f[2]:.1f} | {f[3]:.1f} | {f[5]:.1f} | {f[5] - f[0]:+.1f} |" for name, f in flights]
            out += ["", f"On average Aeronaut is out by {statistics.mean(miss):+.1f} points, and never by more than {max(map(abs, miss)):.1f}. The report chose its "
                    "propeller number (0.65) to fit these same aircraft, so this checks our solver more than the propeller formula. The Navion, with and without its "
                    "propeller, is the independent check of that formula.", ""]
    out += ["## The aircraft", ""]
    out += [f"- **{a['name']}:** {a['what']}. {a['caution']}" for a in aircraft]
    out += ["", "## Tail angle for level flight", "",
            "On the Navion, with the tail set 5 degrees nose down, the measured nose-up push matches ours at the same lift to within what 2 degrees "
            "of tail angle would do. That is the range the trim check uses. It is one aircraft, so the range is still marked ASSUMED.", "",
            "## Sources", "",
            "- Navion: J. Shivers, M. Fink and G. Ware, *Full-Scale Wind-Tunnel Investigation of the Static Longitudinal and Lateral Characteristics of a "
            "Light Single-Engine Low-Wing Airplane*, [NASA TN D-5857](https://ntrs.nasa.gov/citations/19700022370), 1970. Figures 2, 5, 23 and 25.",
            "- Body and propeller formulas, and nine aircraft in flight: R. Gilruth and M. White, *Analysis and Prediction of Longitudinal Stability of Airplanes*, "
            "[NACA Report 711](https://ntrs.nasa.gov/citations/19930091789), 1941. Equation 1, table I, figures 3, 7, 8 and 12.",
            "- Ultra Stick 120, lift and pitch: G. Hoe, D. B. Owens and C. Denham, *Forced Oscillation Wind Tunnel Testing for FASER Flight Research Aircraft*, "
            "[NASA](https://ntrs.nasa.gov/citations/20120014506), 2012. Figures 6 and 7.",
            "- Ultra Stick 120, the rest: NASA Langley tunnel tests of the University of Minnesota's FASER aircraft. Geometry and values as collected by the "
            "[da3Dalus](https://github.com/szymansk/da3dalus) project (Apache-2.0).",
            "- Cessna 172: [published stability values](https://de3mirror.flightgear.org/fgdata/fgdata_2020_3/Aircraft-uiuc/models/cessna172/linear.html)", ""]
    return "\n".join(out)


NOTES = {
    "static_margin_pct": "The solver sees a wing and a tail, with no body and no propeller. Both make the nose less stable, and NACA Report 711 has a formula for each. "
                         "Aeronaut takes them off, then allows 7.5 points less and 3.5 more. The low end is set by the Ultra Stick, the only small aircraft here, which is "
                         "less stable than the formulas say, and by the Navion in a climb. The high end is set by the Cessna. If the body or propeller is not given, "
                         "the range is wider.",
    "yaw_stiffness_per_rad": "This comparison found a fault. The fin always stood at the height of the wing, even when the tail sat higher or lower. "
                             "A fin standing on its tail works harder, because the tail stops air slipping round its lower edge. With the fin moved onto the tail, "
                             "it still needs 1.08 to 1.28 times the solver's force to match. The range now goes up to 1.3. The best guess is left alone, so it leans cautious.",
    "cl_max": "Real wings gave less lift than the best guess, so the low end of the range moved down (0.94 to 0.90 of the usual 90% rule). "
              "The Navion's own airfoils are not in our library, so its row is the weaker one.",
    "lift_slope_per_rad": "No range is used for this one. The body and gaps cost the full-size aircraft about a tenth, which matters little to the checks that use it.",
}


if __name__ == "__main__":
    aircraft = json.loads((ROOT / "docs/aircraft.json").read_text(encoding="utf-8"))
    naca = json.loads((ROOT / "docs/naca711.json").read_text(encoding="utf-8"))
    text = report(aircraft, naca)
    (ROOT / "docs/WHOLE_AIRCRAFT.md").write_text(text, encoding="utf-8")
    print(text)
