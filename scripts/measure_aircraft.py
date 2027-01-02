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

import aerosandbox as asb  # noqa: E402
import numpy as np  # noqa: E402

from aeronot import physics, rules, sideways, spec  # noqa: E402


def load(a):
    """The design as the engine sees it. Full-size aircraft are heavier than the referee accepts, so the weight goes in last."""
    kg = a["design"]["mass_kg"]
    return spec.parse({**a["design"], "name": a["name"], "mass_kg": min(kg, 20)}) | {"mass_kg": kg, "power.prop_diameter_in": a["propeller"]["diameter_in"],
                                                                                   "power.prop_x_m": a["propeller"].get("x_m")}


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


def bare_wing(r, span=15 * 0.3048):
    """Highest lift coefficient of one bare wing: (measured, solver alone, our low, best, high).
    The same method as physics.analyse, with no tail and an airfoil that may get thinner from root to tip."""
    taper = r.get("taper", 1)
    root = 2 * span / r["aspect_ratio"] / (1 + 1 / taper)
    d = spec.parse({"mass_kg": 100, "cruise_speed_ms": 60, "cg_x_m": root / 4, "tail": {"span_m": 1, "chord_m": 0.3, "x_m": 4},
                    "wing": {"span_m": span, "root_chord_m": root, "tip_chord_m": root / taper, "airfoil": r["root"], "washout_deg": r.get("washout_deg", 0)}})
    where, zero = physics.strips(d, 0, 0)
    rise = (physics.strips(d, 4, 0)[1] - zero) / 4
    chord = root * (1 - (1 - 1 / taper) * where)
    area = chord * np.diff((1 - np.cos(np.linspace(0, np.pi, len(where) + 1))) / 2)
    whole = [float((x * area).sum() / area.sum()) for x in (zero, rise)]
    ends = [physics.clmax_2d(r[k], r["reynolds"] * c * r["aspect_ratio"] / span) for k, c in (("root", root), ("tip", root / taper))]
    limit = ends[0] + (ends[1] - ends[0]) * where
    low, best, high = rules.max_lift(r["root"], 100 * float(physics.airfoil(r["root"]).max_camber()), r["reynolds"])
    top = [physics.first_stall(zero - rise * whole[0] / whole[1], rise / whole[1], limit * x) for x in (1.0, best)]
    return r["cl_max"], top[0], top[1] * low / best, top[1], top[1] * high / best


def small_wings(data, rows="rows"):
    """The same for the model-size wings of docs/abtahi1985.json: [(row, result)]"""
    of = data["collapsed"]["rows"] if rows == "collapsed" else data["rows"]
    return [(r, bare_wing(r | {"root": data["airfoil"], "tip": data["airfoil"]}, r["aspect_ratio"] * data["chord_m"])) for r in of]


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
    body = 1.3 * rules.BODY_FILL[1] * d["length_m"] * d["body_depth_m"] ** 2 / (n["wing_area_m2"] * d["wing.span_m"])
    add("yaw_stiffness_per_rad", (best + body) / rules.FIN_LIFT[1] - body, low, best, high)
    lift = n["cl_max"] * area
    add("cl_max", lift / n["lift_factor"], n["cl_max_low"] * area, lift, n["cl_max_high"] * area)
    return out


NAMES = {"static_margin_pct": ("Pitch stability (static margin, % of chord)", 1), "yaw_stiffness_per_rad": ("Yaw stiffness, per radian", 3),
         "cl_max": ("Highest lift coefficient", 2), "lift_slope_per_rad": ("Lift gained with angle, per radian", 2)}


# Aspect ratio, small plates low and high (per degree, Ananda 2015, figure 18c), full-size tails (per radian, NACA Report 711, figure 7)
SURFACES = ((2, 0.052, 0.055, None), (3, 0.061, 0.065, 2.77), (4, 0.066, 0.070, 3.55), (5, 0.072, 0.076, 4.0))


def swing(a, aircraft):
    """The sideways motions of one published aircraft: {what: (published low, high, our low, best, our high)}"""
    d = load(next(x for x in aircraft if x["name"] == a["shape"]))
    d = {k: v * a["scale"] if k.endswith("_m") and k != "altitude_m" and v is not None else v for k, v in d.items()} | a["design"]
    n = physics.analyse(d)
    ours = sideways.study(d, n, physics.straighten(d, n))
    return {k: (*a["published"][k], *ours[k]) for k in a["published"]}


SWINGS = {"weave": ("Weaving: damping", 2), "weave_speed": ("Weaving: speed, rad/s", 1), "spiral": ("Growth of a small bank, % per second", 1),
          "roll_time": ("Roll: time constant, s", 3)}


def surface_slope(ar):
    """The solver's lift per degree for a rectangular surface."""
    wing = asb.Wing(symmetric=True, xsecs=[asb.WingXSec([0, y, 0], chord=1, airfoil=asb.Airfoil("naca0006")) for y in (0, ar / 2)])
    lift = [asb.VortexLatticeMethod(asb.Airplane(wings=[wing]), asb.OperatingPoint(velocity=10, alpha=a), spanwise_resolution=physics.SPANWISE,
                                    chordwise_resolution=physics.CHORDWISE).run()["CL"] for a in (0, 4)]
    return float(lift[1] - lift[0]) / 4


def tunnel(height):
    """Extra dihedral effect per degree of slip for NACA TN 2504's straight-wing model: aspect ratio 4, 36 in span, 6 in body."""
    return -math.radians(sideways.body_dihedral(4, height * 6, 6, 36))


def report(aircraft, naca, sides, wings, small):
    flights = [(r["aircraft"], flown(r)) for r in naca["rows"]]
    miss = [f[5] - f[0] for _, f in flights]
    found = {a["name"]: compare(a) for a in aircraft}
    span = lambda a, b, k: f"{a:.{k}f}" if f"{a:.{k}f}" == f"{b:.{k}f}" else f"{a:.{k}f} to {b:.{k}f}"
    out = ["# Checked against whole aircraft", "",
           "Written by `scripts/measure_aircraft.py` from `aircraft.json`. The airfoil tests are in [VALIDATION.md](VALIDATION.md).", "",
           "Pitch stability is checked against thirteen aircraft, the highest lift against two aircraft and eleven bare wings, and the rest against two or three. Only the Ultra Stick, the half-scale Pioneer and four of the bare wings are the size Aeronaut is for. "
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
        if key == "cl_max":
            rows = [(r, bare_wing(r)) for r in wings["rows"]]
            out += ["### Seven bare wings in a NACA tunnel", "",
                    "Large, smooth wings that get thinner towards the tip, at Reynolds numbers of 3 to 4 million. Best guess and range are Aeronaut's.", "",
                    "| Aspect ratio | Root chord / tip chord | Airfoil, root to tip | Measured | Solver alone | Best guess | Range | Measured / best guess |",
                    "|---|---|---|---|---|---|---|---|"]
            out += [f"| {r['aspect_ratio']:.0f} | {r['taper']} | {r['root'][4:]} to {r['tip'][4:]} | {m:.2f} | {solver:.2f} | {best:.2f} | {span(low, high, 2)} | {m / best:.2f} |"
                    for r, (m, solver, low, best, high) in rows]
            thin, thick = ([m / best for r, (m, _, _, best, _) in rows if (int(r["root"][-2:]) > 20) == fat] for fat in (False, True))
            out += ["", f"The best guess is {100 * statistics.mean(thin) - 100:+.0f}% out on average for roots up to 20% thick, and {100 * statistics.mean(thick) - 100:+.0f}% for thicker ones, "
                    "where the airfoil model gives too much lift. Few small aircraft have a wing that thick. These wings and the two aircraft set the range, so they show that it fits, not that it is proven.", ""]
            rows, lost = small_wings(small), small_wings(small, "collapsed")
            ratio = [m / best for _, (m, _, _, best, _) in rows]
            out += ["### Four model-size wings", "",
                    "Plain rectangular wings with a 127 mm chord and the FX 63-137 airfoil, tested at Virginia Tech in 1985. They were **not** used to set any range, so this is an independent check. "
                    "The measured figures are read off printed graphs, to about 0.02.", "",
                    "| Aspect ratio | Reynolds number | Measured | Solver alone | Best guess | Range | Measured / best guess |", "|---|---|---|---|---|---|---|"]
            out += [f"| {r['aspect_ratio']} | {r['reynolds']:,} | {m:.2f} | {solver:.2f} | {best:.2f} | {span(low, high, 2)} | {m / best:.2f} |"
                    for r, (m, solver, low, best, high) in sorted(rows, key=lambda x: (x[0]["aspect_ratio"], x[0]["reynolds"]))]
            inside = sum(low <= m <= high for _, (m, _, low, _, high) in rows)
            out += ["", f"{inside} of {len(rows)} results are inside the range. The real wings had {100 * min(ratio) - 100:.0f} to {100 * max(ratio) - 100:.0f}% more lift than the best guess, so it errs on the careful side here. "
                    "It is one airfoil, so the best guess stays where it is. The thesis also has a summary graph, drawn about 7% higher than its own points. We used the points.", "",
                    f"**Where it fails.** At Reynolds numbers of {lost[0][0]['reynolds']:,} and {lost[1][0]['reynolds']:,}, the wing of aspect ratio {lost[0][0]['aspect_ratio']} only reached {lost[0][1][0]:.2f}. "
                    f"Aeronaut's range starts at {lost[0][1][2]:.2f}. At 95,000 the same wing reached 1.55. The air stops following the wing's upper surface all at once. The tunnel's air was very still, which makes this more likely: "
                    "at the University of Illinois the same airfoil kept its lift at 80,000 and 90,000. So the range is unchanged, and a design that stalls below 100,000 gets a warning instead.", ""]
        if key == "yaw_stiffness_per_rad":
            out += ["### Small surfaces in wind tunnels", "",
                    "Lift gained per degree by a plain rectangular surface the shape of a tail or fin.", "",
                    "| Aspect ratio | Solver | Small plates, Reynolds number 60,000 to 160,000 | Measured / solver | Full-size tails (NACA) | Measured / solver |",
                    "|---|---|---|---|---|---|"]
            for ar, low, high, tail in SURFACES:
                ours = surface_slope(ar)
                full = f"{math.radians(tail):.4f} | {math.radians(tail) / ours:.2f}" if tail else "not given | "
                out.append(f"| {ar} | {ours:.4f} | {low:.3f} to {high:.3f} | {low / ours:.2f} to {high / ours:.2f} | {full} |")
            out += ["", "A finer grid does not change the solver's figure, so the difference is real air and not our set-up. We expected the opposite: that small, slow "
                    "tails lose lift. They do not. The horizontal tail is left as the solver has it, because the two sources disagree about it.", ""]
    out += ["## The aircraft", ""]
    out += [f"- **{a['name']}:** {a['what']}. {a['caution']}" for a in aircraft]
    out += ["", "## Sideways motions", "", "| Motion | Aircraft | Published | Aeronaut's best guess | Aeronaut's range |", "|---|---|---|---|---|"]
    swings = {a["name"]: swing(a, aircraft) for a in sides}
    for key, (title, k) in SWINGS.items():
        for name, rows in swings.items():
            m0, m1, low, best, high = rows[key]
            out.append(f"| {title} | {name} | {span(m0, m1, k)} | {best:.{k}f} | {span(low, high, k)} |")
    out += ["", *[f"- **{a['name']}:** {a['what']}." for a in sides], "",
            "The Cessna's weaving is close. Both drones settle two to three times better than our best guess, because their yaw damping is much higher than the "
            "solver says. So Aeronaut errs on the careful side here. The Ultra Stick 25e is modelled as a smaller Ultra Stick 120, so its row is rough. How the weight is "
            "spread sideways is always estimated, never asked for.", "",
            "An older small-drone study (Foster, Brigham Young University, 2004) could not predict spirals well either. Ours come out near zero, as published, "
            "but the range is wide.", "",
            "**Why the weaving range is still wide.** We looked for more small drones, and found that the measurements themselves disagree. Two teams identified the same "
            "type of drone in flight, the Skywalker X8, and got a yaw damping of -0.050 and -0.107, with weaving damping of 0.22 and 0.48. It is a flying wing without a tail, so it cannot "
            "check our solver, but it shows that two flight tests can differ by a factor of two. The baseline model for the Ultra Stick 25e, built from wind tunnel tests of its sister drones, also had "
            "2.4 times the yaw damping found in flight. So the range stays as it is.", "",
            "All three aircraft have high wings. Without that, the best guesses for the spiral were 0.8, -1.4 and -1.6.", "",
            "### Where the wing sits on the body", "",
            "| Test | Effective dihedral, measured | Formula |", "|---|---|---|",
            *[f"| NACA tunnel model, {name} wing | about {seen:+d} degrees | {tunnel(height) / 0.0002:+.1f} to {tunnel(height) / 0.00016:+.1f} |"
              for name, height, seen in (("high", 1 / 3, 5), ("low", -1 / 3, -4))], "",
            "The formula also says that twice the body means four times the effect. NACA Report 1224 found about 2 degrees growing to 8 when the body doubled. "
            "On whole aircraft it does less well: right for the Cessna, about five times too strong for the low-wing Navion, and lost in the solver's own error on the slim "
            "Ultra Sticks. So the range goes down to none of it. In flight, the Ultra Stick 25e rolled about three times harder with yaw than we say, "
            "which our range does not cover."]
    out += ["", "## Why the Ultra Stick is less stable than we say", "",
            "We do not know yet. Three explanations were looked at, and none holds up well:", "",
            "- **Small tails losing lift at low speed.** They do not: see the table of small surfaces above.",
            "- **The wing's lift acting further forward at low speed.** The solver puts it at 25% of chord. Five airfoils measured at the University of Illinois "
            "(Clark Y, SD7037, E387, SD7062 and CG Ultimate, Reynolds numbers 200,000 to 500,000) put it at 22.7 to 25.5% over the whole flying range, 24.4 on average. "
            "The thick symmetric one does drop to about 20 to 22% within a degree or two of zero lift. That fits the shape of NASA's curve, which is shallow there, "
            "but not how low it is overall.", "",
            "- **The mount under the body in the tunnel.** Probably not. The smaller Ultra Stick 25e was measured in flight, with no mount. Its published motions "
            "(equation 25 and table 1 of the Dorobantu paper) give a static margin of about 15% of chord, our own conversion. That is in line with the 12.5 to 16 "
            "measured on the 120, if both balance at the same place. The paper does not give its balance point, so this is a hint and not a check.", "",
            "Still untested: the wide square body slowing the air at the tail, and the assumed balance point. So the low end of the "
            "pitch stability range stays where it was.", "",
            "## Tail angle for level flight", "",
            "On the Navion, with the tail set 5 degrees nose down, the measured nose-up push matches ours at the same lift to within what 2 degrees "
            "of tail angle would do. That is the range the trim check uses. It is one aircraft, so the range is still marked ASSUMED.", "",
            "## Sources", "",
            "- Navion: J. Shivers, M. Fink and G. Ware, *Full-Scale Wind-Tunnel Investigation of the Static Longitudinal and Lateral Characteristics of a "
            "Light Single-Engine Low-Wing Airplane*, [NASA TN D-5857](https://ntrs.nasa.gov/citations/19700022370), 1970. Figures 2, 5, 23 and 25.",
            "- Body and propeller formulas, and nine aircraft in flight: R. Gilruth and M. White, *Analysis and Prediction of Longitudinal Stability of Airplanes*, "
            "[NACA Report 711](https://ntrs.nasa.gov/citations/19930091789), 1941. Equation 1, table I, figures 3, 7, 8 and 12.",
            "- Seven bare wings: R. Neely, T. Bollech, G. Westrick and R. Graham, *Experimental and Calculated Characteristics of Several NACA 44-Series Wings With "
            "Aspect Ratios of 8, 10, and 12 and Taper Ratios of 2.5 and 3.5*, [NACA TN 1270](https://ntrs.nasa.gov/citations/19930081871), 1947. Tables I and II, smooth front edge.",
            "- Four model-size wings: A. Abtahi, *Aspect Ratio Effects on Wings at Low Reynolds Numbers*, [Virginia Tech](http://hdl.handle.net/10919/52330), 1985. "
            "Figures 4.2, 4.6b and 4.12 to 4.16.",
            "- Ultra Stick 120, lift and pitch: G. Hoe, D. B. Owens and C. Denham, *Forced Oscillation Wind Tunnel Testing for FASER Flight Research Aircraft*, "
            "[NASA](https://ntrs.nasa.gov/citations/20120014506), 2012. Figures 6 and 7.",
            "- Ultra Stick 120, the rest: NASA Langley tunnel tests of the University of Minnesota's FASER aircraft. Geometry and values as collected by the "
            "[da3Dalus](https://github.com/szymansk/da3dalus) project (Apache-2.0).",
            "- Half-scale Pioneer: P. Koch, *Flight Testing of a Half-Scale Remotely Piloted Vehicle*, Naval Postgraduate School, 1992, "
            "[AD-A248568](https://archive.org/details/DTIC_ADA248568), for the neutral point; and [*Initial flight test of half-scale unmanned air vehicle*]"
            "(https://calhoun.nps.edu/server/api/core/bitstreams/10501964-bda0-427d-99c7-5566054c09f4/content), table 1, for the shape.",
            "- Skywalker X8, twice: [Løw-Hansen and colleagues, 2025](https://elib.dlr.de/212985/1/s13272-025-00816-3.pdf), tables 8 and 10; "
            "[*UAV icing*, The Aeronautical Journal, 2026](https://doi.org/10.1017/aer.2026.10234), the aircraft without ice.",
            "- Small plates: G. Ananda, P. Sukumar and M. Selig, [*Measured aerodynamic characteristics of wings at low Reynolds numbers*]"
            "(https://m-selig.web.engr.illinois.edu/pubs/AnandaSukumarSelig-2015-AeroSciTech-LowReWings.pdf), 2015. Read off figure 18.",
            "- Airfoil moments: M. Selig and colleagues, [UIUC Low-Speed Airfoil Tests, volume 3](https://m-selig.ae.illinois.edu/uiuc_lsat.html). The data files have their own "
            "licence and are not stored here.",
            "- Wing height: [NACA TN 2504](https://apps.dtic.mil/sti/tr/pdf/ADA380548.pdf), 1951, and [NACA Report 1224](https://ntrs.nasa.gov/api/citations/19930091107/downloads/19930091107.pdf), 1955. "
            "Formula from the USAF DATCOM, as given by Roskam.",
            "- Sideways motions: NASA/CR-2020-220564, [*Defining Handling Qualities of Unmanned Aerial Systems*](https://ntrs.nasa.gov/citations/20200002019), appendix E; "
            "A. Dorobantu and colleagues, *System Identification for Small, Low-Cost, Fixed-Wing Unmanned Aircraft*, equation 26 and table 5.",
            "- Cessna 172: [published stability values](https://de3mirror.flightgear.org/fgdata/fgdata_2020_3/Aircraft-uiuc/models/cessna172/linear.html)", ""]
    return "\n".join(out)


NOTES = {
    "static_margin_pct": "The solver sees a wing and a tail, with no body and no propeller. Both make the nose less stable, and NACA Report 711 has a formula for each. "
                         "Aeronaut takes them off, then allows 7.5 points less and 3.5 more. The low end is set by the Ultra Stick, which is "
                         "less stable than the formulas say, and by the Navion in a climb. The high end is set by the Cessna. A propeller behind the balance point "
                         "raises the high end, because the Pioneer drone, which has one, is more stable in flight than the range allowed without it. If the body or propeller is not given, "
                         "the range is wider.",
    "yaw_stiffness_per_rad": "All three fins pull harder than the solver says, by 1.08 to 1.28 times. Small surfaces in wind tunnels do the same (next table), so the "
                             "best guess is now 1.15 times the solver, with a range of 0.88 to 1.3.",
    "cl_max": "Aeronaut raises the lift until the first strip of the wing reaches what its airfoil can hold, and calls that the stall. \"Solver alone\" is that figure with the "
              "airfoil model as it is. The best guess then takes off 6% for the airfoil (or what wind tunnel tests of that airfoil found, see [VALIDATION.md](VALIDATION.md)) and 5% for the whole wing. "
              "Before version 0.22 the best guess was 90% of the airfoil's own maximum, which was too high for every wing on this page. "
              "The Navion's own airfoils are not in our library, so its row is the weaker one.",
    "lift_slope_per_rad": "No range is used for this one. The body and gaps cost the full-size aircraft about a tenth, which matters little to the checks that use it.",
}


if __name__ == "__main__":
    aircraft = json.loads((ROOT / "docs/aircraft.json").read_text(encoding="utf-8"))
    naca = json.loads((ROOT / "docs/naca711.json").read_text(encoding="utf-8"))
    sides = json.loads((ROOT / "docs/sideways.json").read_text(encoding="utf-8"))
    wings = json.loads((ROOT / "docs/naca1270.json").read_text(encoding="utf-8"))
    small = json.loads((ROOT / "docs/abtahi1985.json").read_text(encoding="utf-8"))
    text = report(aircraft, naca, sides, wings, small)
    (ROOT / "docs/WHOLE_AIRCRAFT.md").write_text(text, encoding="utf-8")
    print(text)
