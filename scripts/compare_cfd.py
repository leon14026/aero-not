"""Compare a flow simulation (Ansys Fluent or any other) with Aeronaut, for the same wing and tail.

Usage: python scripts/compare_cfd.py examples/trainer.json --blank results.csv   make an empty results sheet
       python scripts/compare_cfd.py examples/trainer.json results.csv           compare

The sheet holds what the simulation reports for HALF the aircraft. This script doubles it.
Guide: docs/ANSYS.md
"""
import csv
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import aerosandbox as asb
import numpy as np

from aeronot import physics, rules, spec

ANGLES = (-2.0, 1.0, 4.0)
AGREES_PTS = 5.0  # OURS: % of chord. Wing and tail only, so the referee's correction for a body and propeller is left out
COLUMNS = ("mesh", "alpha_deg", "cells", "lift_n", "drag_n", "nose_up_moment_nm")


def conditions(d):
    a = asb.Atmosphere(altitude=d["altitude_m"])
    return float(a.density()), float(a.dynamic_viscosity())


def friction(name, re, cl, turbulent):
    r = physics.airfoil(name).get_aero_from_neuralfoil(
        alpha=physics.ALPHAS, Re=float(re), mach=0.0, model_size="xlarge", include_360_deg_effects=False,
        **({"xtr_upper": 0.0, "xtr_lower": 0.0} if turbulent else {}))
    cls, cds = np.ravel(r["CL"]), np.ravel(r["CD"])
    top = int(np.argmax(cls))
    return float(np.interp(cl, cls[:top + 1], cds[:top + 1]))


def aeronaut(d, alpha):
    """Lift, nose-up moment and drag coefficients of the wing and tail alone, tail at its mounting angle."""
    cl, cm, induced = physics.lattice(d, alpha, 0.0)
    plane = physics.build(d)
    s, c = float(plane.s_ref), float(plane.c_ref)
    rho, mu = conditions(d)
    re = rho * d["cruise_speed_ms"] / mu
    tail = d["tail.span_m"] * d["tail.chord_m"] / s
    drag = [induced + friction(d["wing.airfoil"], re * c, cl, t) + tail * friction(d["tail.airfoil"], re * d["tail.chord_m"], 0, t)
            for t in (False, True)]
    return cl, cm, drag[0], drag[1]


def read(path):
    rows = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        for line, row in enumerate(csv.DictReader(f), 2):
            if not any((row.get(k) or "").strip() for k in COLUMNS[2:]):
                continue
            try:
                rows.append({"mesh": (row["mesh"] or "").strip(), **{k: float(row[k]) for k in COLUMNS[1:]}})
            except (KeyError, TypeError, ValueError):
                sys.exit(f"{path}, line {line}: every column needs a number ({', '.join(COLUMNS[1:])}).")
            if not math.isfinite(sum(rows[-1][k] for k in COLUMNS[1:])):
                sys.exit(f"{path}, line {line}: every column needs a real number.")
    return rows


def slope(x, y):
    return float(np.polyfit(x, y, 1)[0])


def compare(d, rows):
    plane = physics.build(d)
    s, c = float(plane.s_ref), float(plane.c_ref)
    rho, _ = conditions(d)
    push = 0.5 * rho * d["cruise_speed_ms"] ** 2 * s
    for r in rows:
        r["cl"], r["cd"] = 2 * r["lift_n"] / push, 2 * r["drag_n"] / push
        r["cm"] = 2 * r["nose_up_moment_nm"] / (push * c)
        r["ours"] = aeronaut(d, r["alpha_deg"])
    fine = [r for r in rows if r["mesh"] == "fine"]
    out = [f"# {d['name']}: simulation compared with Aeronaut", "",
           "Wing and tail only, whole aircraft, tail at its mounting angle.", "",
           "| Mesh | Angle | Lift: simulation / Aeronaut | Moment: simulation / Aeronaut | Drag: simulation / Aeronaut smooth / turbulent |",
           "|---|---|---|---|---|"]
    for r in rows:
        cl, cm, smooth, rough = r["ours"]
        out.append(f"| {r['mesh']}, {r['cells']:,.0f} cells | {r['alpha_deg']:g} deg | {r['cl']:.3f} / {cl:.3f} "
                   f"| {r['cm']:+.3f} / {cm:+.3f} | {r['cd']:.4f} / {smooth:.4f} / {rough:.4f} |")
    out.append("")
    angles = {r["alpha_deg"] for r in fine}
    if len(angles) < 2:
        out.append("Static margin needs fine-mesh results at two or more angles.")
    else:
        a = [r["alpha_deg"] for r in fine]
        theirs = -100 * slope([r["cl"] for r in fine], [r["cm"] for r in fine])
        ours = -100 * slope([r["ours"][0] for r in fine], [r["ours"][1] for r in fine])
        lift = slope(a, [r["cl"] for r in fine]) / slope(a, [r["ours"][0] for r in fine])
        low, high = ours - AGREES_PTS, ours + AGREES_PTS
        out += [f"**Static margin:** simulation {theirs:.1f}% of chord, Aeronaut {ours:.1f}%. "
                f"Agreement would be {low:.1f} to {high:.1f}, so the simulation is "
                f"{'inside' if low <= theirs <= high else 'OUTSIDE'} it.",
                f"**Lift gained per degree:** simulation / Aeronaut = {lift:.2f}."]
    for r in fine:
        for q in rows:
            if q["mesh"] == "coarse" and q["alpha_deg"] == r["alpha_deg"]:
                change = {k: abs(r[k] - q[k]) / max(abs(r[k]), 1e-9) * 100 for k in ("cl", "cd")}
                settled = change["cl"] < 2 and change["cd"] < 5
                out.append(f"**Mesh check at {r['alpha_deg']:g} deg:** coarse to fine changed lift by {change['cl']:.1f}% and drag by "
                           f"{change['cd']:.1f}%. " + ("Settled enough to compare." if settled else
                           "Not settled: the mesh is still changing the answer, so don't draw conclusions yet."))
    if not any(q["mesh"] == "coarse" for q in rows):
        out.append("**Mesh check:** missing. Without a coarse run, nobody can tell how much of the difference is the mesh.")
    return "\n".join(out)


def main(args):
    if len(args) == 3 and args[1] == "--blank":
        with open(args[2], "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(COLUMNS)
            w.writerow(("coarse", ANGLES[1], "", "", "", ""))
            w.writerows(("fine", a, "", "", "", "") for a in ANGLES)
        print(f"Wrote {args[2]}")
    elif len(args) == 2:
        d, rows = spec.load(args[0]), read(args[1])
        if not rows:
            sys.exit(f"{args[1]} has no results in it yet.")
        print(compare(d, rows))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
