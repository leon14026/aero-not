import copy
import json
import math
import pathlib
import re
import shutil
import subprocess
import sys

import numpy as np
import pytest

from aeronot import advice, balance, airflow, analysis, api, flight, physics, power, referee, report, rules, sideways, spec, tunnel
from aeronot.rules import CANT, CATASTROPHIC, DYNAMIC, PASS, SLUGGISH

ROOT = pathlib.Path(__file__).parent.parent
TRAINER = json.loads((ROOT / "examples/trainer.json").read_text())

RESEARCH_DRONE = {"mass_kg": 0.85, "cruise_speed_ms": 8.5, "cg_x_m": 0.10,
    "wing": {"span_m": 1.26, "root_chord_m": 0.25, "tip_chord_m": 0.25, "airfoil": "naca2412",
             "incidence_deg": 6.1, "dihedral_deg": 10},
    "tail": {"span_m": 0.44, "chord_m": 0.175, "x_m": 0.70, "incidence_deg": 4.9}}  # arXiv 2511.18764


def design(**changes):
    d = copy.deepcopy(TRAINER)
    for k, v in changes.items():
        part, _, field = k.partition("__")
        if field:
            d[part][field] = v
        else:
            d[k] = v
    return spec.parse(d)


def verdicts(r):
    return {c["key"]: c["verdict"] for c in r["checks"]}


# --- The physics against outside evidence ---

def ladson():
    rows = [line.split() for line in (ROOT / "tests/data/ladson_1988_naca0012.dat").read_text().splitlines()
            if line.strip() and line.strip()[0] in "-.0123456789"]
    return np.array(rows, float)


def model_vs_tunnel(lo, hi):
    t = ladson()
    t = t[(t[:, 0] > lo) & (t[:, 0] < hi) & (abs(t[:, 1]) > 0.15)]
    r = physics.airfoil("naca0012").get_aero_from_neuralfoil(
        alpha=t[:, 0], Re=6e6, mach=0.0, xtr_upper=0.05, xtr_lower=0.05, model_size="xlarge",
        include_360_deg_effects=False)
    err = [np.mean(abs(np.ravel(r[k]) / t[:, i] - 1)) for k, i in (("CL", 1), ("CD", 2))]
    return err[0], err[1], float(np.min(r["analysis_confidence"]))


def test_airfoil_matches_nasa_tunnel_before_stall():
    cl, cd, _ = model_vs_tunnel(-5, 10.5)
    assert cl < 0.07 and cd < 0.04


def test_model_is_confidently_wrong_after_stall():
    """Why the referee has its own limits and ignores the model's confidence score."""
    cl, _, confidence = model_vs_tunnel(17.5, 20)
    assert cl > 0.4 and confidence > 0.8


def solver_neutral_point(n):
    """Wing and tail alone, without the referee's correction for the body and propeller."""
    cg = n["neutral_point_x_m"] - n["static_margin_pct"] / n["static_margin_per_m"]
    return cg + n["static_margin_solver_pct"] / 100 * n["mean_chord_m"]


def test_neutral_point_matches_textbook_formula():
    d = design()
    n = physics.analyse(d)
    def slope(ar):
        return 2 * math.pi * ar / (2 + math.sqrt(ar ** 2 + 4))
    ar, s, c = n["aspect_ratio"], n["wing_area_m2"], n["mean_chord_m"]
    aw, at = slope(ar), slope(d["tail.span_m"] / d["tail.chord_m"])
    st = d["tail.span_m"] * d["tail.chord_m"]
    arm = d["tail.x_m"] + d["tail.chord_m"] / 4 - c / 4
    tail = at * (1 - 2 * aw / (math.pi * ar)) * st / s
    hand = c / 4 + tail * arm / (aw + tail)
    assert abs(hand - solver_neutral_point(n)) < 0.05 * c


def test_neutral_point_matches_a_published_aircraft():
    """A research UAV that flew. Its authors give 0.132 m and 0.127 m (arXiv 2511.18764, Eq. S29 and Table S6).
    They used another vortex lattice code (AVL), so this checks our set-up, not the method itself."""
    d = spec.parse(RESEARCH_DRONE)
    n = physics.analyse(d)
    assert abs(solver_neutral_point(n) - 0.13) < 0.01
    assert abs(n["alpha_cruise_deg"]) < 1 and abs(n["tail_trim_deg"]) < 1.5  # designed to cruise level


def test_solution_really_is_level_and_balanced():
    d = design()
    n = physics.analyse(d)
    cl, cm, _ = physics.lattice(d, n["alpha_cruise_deg"], n["tail_trim_deg"])
    assert abs(cl / n["cl_cruise"] - 1) < 0.03 and abs(cm) < 0.01


# --- How the nose moves ---

def test_motion_formula_matches_a_flight_test():
    """Ultra Stick 25e drone, identified in flight by the University of Minnesota: 16.33 rad/s, damping 0.83."""
    stiffness, damping = physics.short_period(z_alpha=-10.65, m_alpha=-5.39 * 16.74, m_q=-16.55, m_alpha_dot=0)
    speed = math.sqrt(stiffness)
    assert abs(speed - 16.33) < 0.05 and abs(damping / 2 / speed - 0.83) < 0.01


def test_motion_of_a_cessna_172_from_its_shape_alone():
    """Published (NASA/CR-2020-220564): 6.03 rad/s, damping 0.685. Shape rounded from public drawings.
    It is far heavier than the referee accepts, so this goes straight to the physics."""
    d = spec.parse(TRAINER) | {
        "mass_kg": 1150.7, "pitch_inertia_kg_m2": 1824.9, "length_m": 8.2, "cruise_speed_ms": 66.8, "altitude_m": 1524,
        "cg_x_m": 0.41, "wing.span_m": 10.97, "wing.root_chord_m": 1.63, "wing.tip_chord_m": 1.32,
        "wing.dihedral_deg": 1.7, "wing.incidence_deg": 1.5, "wing.washout_deg": 3, "wing.airfoil": "naca2412",
        "tail.span_m": 3.45, "tail.chord_m": 0.97, "tail.x_m": 4.95, "tail.z_m": -0.6, "tail.incidence_deg": -3,
        "body_depth_m": 1.3, "body_width_m": 1.07, "power.prop_diameter_in": 76, "power.motors": 1}
    move = physics.motion(d, physics.analyse(d))
    assert move["speed"][0] < 6.03 < move["speed"][2] and abs(move["speed"][1] / 6.03 - 1) < 0.15
    assert move["damping"][0] < 0.685 < move["damping"][2] and abs(move["damping"][1] / 0.685 - 1) < 0.25


@pytest.mark.parametrize("span,speed,comment", [  # Foster (BYU, 2004): balance point moved back, pilot's comment
    (1.21, 12.4, "good"), (1.21, 10.2, "good"), (1.21, 8.7, "degraded"),
    (0.60, 16.6, "good"), (0.60, 14.0, "good"), (0.60, 8.3, "degraded"), (0.60, 4.6, "almost unflyable")])
def test_nose_speed_lines_agree_with_pilots(span, speed, comment):
    label, _ = referee.judge(speed, speed, rules.scales(rules.DEFAULTS, None, span)["nose_speed"])
    assert label == {"good": PASS, "degraded": DYNAMIC, "almost unflyable": CATASTROPHIC}[comment]


def test_pitch_damping_matches_the_textbook_tail_formula():
    d = design()
    n = physics.analyse(d)
    c, s = n["mean_chord_m"], n["wing_area_m2"]
    ar = d["tail.span_m"] / d["tail.chord_m"]
    arm = d["tail.x_m"] + d["tail.chord_m"] / 4 - d["cg_x_m"]
    hand = -2 * 2 * math.pi * ar / (2 + math.sqrt(ar ** 2 + 4)) * d["tail.span_m"] * d["tail.chord_m"] / s * (arm / c) ** 2
    solver = (physics.lattice(d, 0, 0, 1.0)[1] - physics.lattice(d, 0, 0)[1]) / (c / 20)
    assert abs(solver / hand - 1) < 0.1


def test_settling_curve_follows_the_equation():
    for stiffness, drag in ((100, 4), (100, 60)):
        points = np.array(physics.curve(stiffness, drag, 1.0, points=2001))
        t, y = points[:, 0], points[:, 1]
        v = np.gradient(y, t)
        left = np.gradient(v, t) + drag * v + stiffness * y
        assert abs(y[0] - 1) < 1e-9 and np.max(abs(left[5:-5])) < 0.02 * stiffness


def test_motion_is_optional_and_says_when_it_is_missing():
    r = referee.check(design(length_m=None, fin={}))
    assert r["motion"] is None and "nose_speed" not in verdicts(r) and "length" in r["not_checked"][0]


def test_unstable_design_gets_no_settling_curve():
    assert referee.check(design(cg_x_m=0.18))["motion"] is None


def test_length_shorter_than_the_tail_distance_is_refused():
    with pytest.raises(spec.SpecError):
        design(length_m=0.5)


# --- The error ranges ---

MEASURED = json.loads((ROOT / "docs/validation.json").read_text())["measured_over_model"]


def test_ranges_match_what_was_measured():
    for used, found in ((rules.HIGH_CAMBER, MEASURED["max_lift_high_camber"]), (rules.AIRFOIL_DRAG, MEASURED["friction_drag"])):
        for side in ("below", "above"):
            assert used[side][0] <= found[side]["low"] and used[side][-1] >= found[side]["high"]
    found = MEASURED["max_lift"]
    assert rules.AIRFOIL_LIFT == pytest.approx([found[k] for k in ("low", "middle", "high")], abs=0.015)
    assert found["airfoils"] > 70 and found["left_out_pct"] >= 93  # holds for airfoils that were not used to set it


def test_lift_range_covers_nasa_stall_too():
    """An airfoil test that was not used to set the range."""
    t = ladson()
    measured = t[t[:, 0] < 17.5][:, 1].max()
    low, _, high = rules.airfoil_lift("naca0012", 0.0, 6e6)
    assert low <= measured / physics.clmax_2d("naca0012", 6e6) <= high


def test_a_tested_airfoil_uses_its_own_result():
    clark, unknown = (rules.airfoil_lift(name, 3.4, 2e5) for name in ("clarky", "not tested"))
    assert clark[1] == pytest.approx(tunnel.LIFT["clarky"][1][1]) and unknown == rules.AIRFOIL_LIFT
    assert clark[2] - clark[0] < 0.6 * (unknown[2] - unknown[0])
    for name, (below, above, fastest) in tunnel.LIFT.items():  # its own runs are always inside its range
        for (low, _, high), re_number in ((below, 9e4), (above, 1.5e5)):
            if low and re_number <= fastest:
                ours = rules.airfoil_lift(name, 3, re_number)
                assert ours[0] <= low <= high <= ours[2]
    assert rules.airfoil_lift("clarky", 3.4, 4e6) == pytest.approx(rules.AIRFOIL_LIFT)  # far faster than it was tested


def test_an_airfoil_is_found_however_it_is_written():
    a, b = (referee.check(design(wing__airfoil=name)) for name in ("naca2414", " NACA 2414"))
    assert a["numbers"] == b["numbers"] and a["numbers"]["lift_factor"] < 0.85  # its own test, not the general range


def test_very_cambered_airfoils_get_a_wide_range_when_slow():
    slow, fast = (rules.airfoil_lift("not tested", 9.0, x) for x in (9e4, 3e5))
    assert slow[0] < 0.7 and slow[1] < 0.8 < 0.9 < fast[1]
    for camber in np.arange(0, 12, 0.1):  # no jumps, either with camber or with speed
        a, b = rules.max_lift("not tested", camber, 1e5), rules.max_lift("not tested", camber + 0.1, 1e5)
        assert max(abs(x - y) for x, y in zip(a, b)) < 0.02
    for name in ("s1223", "clarky", "not tested"):
        rows = [rules.max_lift(name, 8.7, x) for x in range(80_000, 900_000, 2_000)]
        assert max(abs(x - y) for a, b in zip(rows, rows[1:]) for x, y in zip(a, b)) < 0.03


WINGS = json.loads((ROOT / "docs/naca1270.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("wing", WINGS["rows"], ids=lambda w: f"{w['root']}-{w['aspect_ratio']:.0f}-{w['taper']}")
def test_the_highest_lift_of_a_whole_wing_matches_naca_tests(wing):
    measured, solver, low, best, high = measure_aircraft.bare_wing(wing)
    assert low <= measured <= high and best == pytest.approx(measured, rel=0.16)
    assert measured < solver  # so the best guess has to be below what the solver says


SMALL_WINGS = json.loads((ROOT / "docs/abtahi1985.json").read_text(encoding="utf-8"))


def test_model_size_wings_that_were_not_used_to_set_the_range_fall_inside_it():
    rows = measure_aircraft.small_wings(SMALL_WINGS)
    assert len(rows) == 21 and {r["aspect_ratio"] for r, _ in rows} == {4, 6, 8, 10}
    for _, (measured, _, low, best, high) in rows:
        assert low <= measured <= high and best == pytest.approx(measured, rel=0.1)
    of = lambda ar: next(x for r, x in rows if r["aspect_ratio"] == ar and r["reynolds"] == 200_000)
    assert of(10)[3] / of(4)[3] == pytest.approx(of(10)[0] / of(4)[0], abs=0.02)  # a long wing holds more lift, by the right amount


def test_a_very_small_slow_wing_gets_a_warning():
    """Below Re 95,000 one real wing lost a third of its lift at once. The range misses that, so the check has to say it."""
    for _, (measured, _, low, _, _) in measure_aircraft.small_wings(SMALL_WINGS, "collapsed"):
        assert measured < low
    note = lambda d: next(c["note"] for c in referee.check(d)["checks"] if c["key"] == "speed_ratio")
    small = design(mass_kg=0.9, wing__span_m=1.3, wing__root_chord_m=0.17, wing__tip_chord_m=0.17, cruise_speed_ms=15)
    assert rules.RE_MIN < physics.analyse(small)["reynolds_stall"] < rules.RE_FRAGILE
    assert "lost a third of its lift" in note(small) and note(design()) == ""


def test_the_first_strip_to_stall_matches_the_lifting_line():
    """Prandtl's theory for an untwisted wing: the wing gives out when its hardest working place does."""
    d = spec.parse(TRAINER) | {"wing.root_chord_m": 0.24, "wing.tip_chord_m": 0.24, "wing.dihedral_deg": 0.0}
    where, zero = physics.strips(d, 0, 0)
    rise = physics.strips(d, 5, 0)[1] - zero
    area = np.diff((1 - np.cos(np.linspace(0, np.pi, len(where) + 1))) / 2)
    ours = physics.first_stall(np.zeros_like(rise), rise / (rise * area).sum() * area.sum(), np.ones_like(rise))
    assert ours == pytest.approx(1 / lifting_line(1.8 / 0.24, 1.0, 2 * math.pi)[1].max(), rel=0.05)  # as close as the spread itself (above)


def test_a_tail_that_pushes_down_costs_lift():
    """Balance point further forward: the tail pushes down harder, the wing has to carry that too, and the stall comes sooner."""
    front, back = (physics.analyse(design(cg_x_m=x)) for x in (0.05, 0.10))
    assert front["cl_max"] < back["cl_max"] and front["stall_speed_ms"] > back["stall_speed_ms"]


def test_drag_parts_add_up():
    n = physics.analyse(design())
    assert abs(n["drag_induced_n"] + n["drag_friction_n"] + n["drag_body_n"] - n["drag_n"]) < 1e-9


# --- The verdict rules ---

SCALES = rules.scales(rules.DEFAULTS, 8.0, 1.0)


@pytest.mark.parametrize("key,low,high,want,certain", [
    ("stability", 6, 20, PASS, True), ("stability", 31, 45, SLUGGISH, True), ("stability", 1, 4, DYNAMIC, True),
    ("stability", -9, -1, CATASTROPHIC, True), ("stability", 25, 35, SLUGGISH, False), ("stability", 2, 12, DYNAMIC, False),
    ("stability", -1, 4, CANT, True), ("stability", -1, 9, CANT, True), ("stability", 2, 33, CANT, True),
    ("speed_ratio", 1.3, 2, PASS, True), ("speed_ratio", 1.1, 1.2, DYNAMIC, True), ("speed_ratio", 0.8, 0.9, CATASTROPHIC, True),
    ("speed_ratio", 0.9, 1.1, CANT, True), ("gust", 0.5, 0.9, DYNAMIC, True), ("trim", -9, -8.5, SLUGGISH, True),
    ("trim", 16, 20, CATASTROPHIC, True), ("trim", -20, -16, CATASTROPHIC, True), ("thrust", 1.1, 1.4, SLUGGISH, True),
    ("thrust", 0.0, 5, CANT, True), ("stall_speed", 6, 7, PASS, True), ("stall_speed", 9, 10, DYNAMIC, True),
    ("gust", float("nan"), 1, CANT, True)])
def test_judge(key, low, high, want, certain):
    assert referee.judge(low, high, SCALES[key]) == (want, certain)


def test_scales_have_no_gaps():
    for scale in SCALES.values():
        assert scale[0][0] == -rules.INF and scale[-1][1] == rules.INF
        assert all(a[1] == b[0] for a, b in zip(scale, scale[1:]))


def test_most_serious_label_wins():
    def top(*pairs):
        return referee.overall([{"verdict": v, "certain": c} for v, c in pairs])
    assert top((PASS, True), (CANT, True), (CATASTROPHIC, True)) == (CATASTROPHIC, True)
    assert top((DYNAMIC, True), (CANT, True)) == (CANT, True)
    assert top((DYNAMIC, False), (SLUGGISH, True)) == (SLUGGISH, True)
    assert top((PASS, True), (DYNAMIC, False)) == (DYNAMIC, False)


def test_too_stable_is_sluggish_never_catastrophic():
    d = design(tail__span_m=1.1, tail__chord_m=0.22)
    assert verdicts(referee.check(d))["stability"] == SLUGGISH


def test_a_real_drone_that_flew_is_not_called_catastrophic():
    """It was designed to a margin of about 10 by a solver with no body. Real aircraft lost up to 14 points, so we can't say."""
    r = referee.check(spec.parse(RESEARCH_DRONE))
    assert r["verdict"] == verdicts(r)["stability"] == CANT and CATASTROPHIC not in verdicts(r).values()


def test_good_trainer_passes():
    r = referee.check(design())
    assert r["verdict"] == PASS, verdicts(r)


def test_tail_heavy_is_catastrophic():
    assert verdicts(referee.check(design(cg_x_m=0.18)))["stability"] == CATASTROPHIC


def test_overloaded_is_catastrophic():
    r = referee.check(design(mass_kg=16))
    assert verdicts(r)["speed_ratio"] == CATASTROPHIC and r["verdict"] == CATASTROPHIC


def test_unknown_fuselage_drag_can_never_pass_thrust():
    r = referee.check(design(extra_drag_area_m2=None, thrust_n=1000))
    assert verdicts(r)["thrust"] == CANT


def test_outside_the_model_every_check_says_so():
    r = referee.check(design(wing__span_m=0.6, cg_x_m=0.18))
    assert r["outside_model"] and set(verdicts(r).values()) == {CANT}


sys.path.insert(0, str(ROOT / "scripts"))
import compare_cfd  # noqa: E402
import measure_aircraft  # noqa: E402

# --- Whole aircraft that were measured (docs/WHOLE_AIRCRAFT.md) ---

AIRCRAFT = json.loads((ROOT / "docs/aircraft.json").read_text(encoding="utf-8"))
NACA = json.loads((ROOT / "docs/naca711.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("aircraft", AIRCRAFT, ids=lambda a: a["name"])
def test_ranges_cover_measured_aircraft(aircraft):
    rows = measure_aircraft.compare(aircraft)
    assert "static_margin_pct" in rows
    for key, (least, most, _, low, _, high) in rows.items():
        if key == "lift_slope_per_rad":
            assert low == pytest.approx((least + most) / 2, rel=0.15)
        else:
            assert low <= least and most <= high, key


SIDEWAYS = json.loads((ROOT / "docs/sideways.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("aircraft", SIDEWAYS, ids=lambda a: a["name"])
def test_sideways_ranges_cover_published_aircraft(aircraft):
    for key, (least, most, low, _, high) in measure_aircraft.swing(aircraft, AIRCRAFT).items():
        slack = 1.02 if key == "roll_time" else 1.0  # reported, never judged, and the published times have two figures
        assert low <= most * slack and least <= high * slack, key


def test_sideways_equations_give_back_the_motions_of_a_drone_in_flight():
    """Ultra Stick 25e, identified in flight (Dorobantu, equation 26). Its paper: weaving 4.96 rad/s, damping 0.33, roll 12.5 rad/s, slow spiral."""
    a = np.array([[-0.64, 0.46 / 19, -18.21 / 19, 9.8 / 19], [-2.02 * 19, -12.47, 4.05, 0], [1.30 * 19, 0.86, -3.09, 0], [0, 1, 0, 0]])
    speed, damping, growth, roll = sideways.read(a)
    assert speed == pytest.approx(4.96, rel=0.02) and damping == pytest.approx(0.33, abs=0.04)
    assert 1 / roll == pytest.approx(12.53, rel=0.02) and -0.04 < growth < 0


def test_sideways_equations_match_hand_formulas():
    """With slip and bank held still, rolling must die out at push x span x Cl_p x span / (2 V) / inertia."""
    k = {name: 0.0 for name in ("CY_beta", "CY_p", "CY_r", "Cl_beta", "Cl_r", "Cn_beta", "Cn_p", "Cn_r")} | {"Cl_p": -0.5}
    a = sideways.equations(k, 1.6, 16, 1.225, 0.43, 1.8, 0.08, 0.14)
    push = 0.5 * 1.225 * 16 ** 2 * 0.43
    assert a[1, 1] == pytest.approx(-0.5 * push * 1.8 * 1.8 / 32 / 0.08) and a[0, 3] == pytest.approx(9.80665 / 16) and a[0, 2] == -1


def test_a_big_fin_spirals_and_dihedral_cures_it():
    def growth(**changes):
        return next(c for c in referee.check(design(**changes))["checks"] if c["key"] == "spiral")
    big = {"fin__height_m": 0.45, "fin__chord_m": 0.32}
    flat, bent = growth(**big, wing__dihedral_deg=0), growth(**big, wing__dihedral_deg=6)
    assert flat["words"] == "Possibly dynamic" and bent["words"] == "Pass" and bent["best"] < growth()["best"] < flat["best"]
    # The limit is the military one for a Cessna, twice as large for an aircraft a quarter of the span.
    limit = lambda span: rules.scales(rules.DEFAULTS, None, span)["spiral"][0][1]
    assert limit(11) == pytest.approx(100 * math.log(2) / 20, rel=1e-4) and limit(2.75) == pytest.approx(2 * limit(11))


def test_wing_height_formula_matches_nacas_tunnel_models():
    """TN 2504: about +5 degrees of effective dihedral with a high wing and -4 with a low one. One degree is 0.00016 to 0.0002 per degree of slip.
    Report 1224: a body twice as wide has about four times the effect (2 degrees, then 8)."""
    degrees = [measure_aircraft.tunnel(1 / 3) / per for per in (0.0002, 0.00016)]
    assert 3.5 < degrees[0] < 5 and 4 < degrees[1] < 5.5 and measure_aircraft.tunnel(-1 / 3) == -measure_aircraft.tunnel(1 / 3)
    assert sideways.body_dihedral(2.31, 3, 9, 36.5) == pytest.approx(4 * sideways.body_dihedral(2.31, 1.5, 4.5, 36.5))


def test_the_spiral_best_guess_is_close_once_the_wing_position_is_known():
    for a in SIDEWAYS:
        least, most, _, best, _ = measure_aircraft.swing(a, AIRCRAFT)["spiral"]
        assert least - 0.5 <= best <= most + 0.5, a["name"]


def test_sideways_ranges_cover_the_published_spirals_without_the_wing_position():
    unknown = [a | {"design": a["design"] | {"wing": {k: v for k, v in a["design"]["wing"].items() if k != "position"}}} for a in AIRCRAFT]
    for a in SIDEWAYS:
        least, most, low, _, high = measure_aircraft.swing(a, unknown)["spiral"]
        assert low <= least and most <= high, a["name"]


def test_wing_position_moves_the_sideways_motions_and_nothing_else():
    results = {p: referee.check(design(wing__position=p)) for p in (None, "high", "Middle", "low")}
    spiral = {p: next(c for c in r["checks"] if c["key"] == "spiral") for p, r in results.items()}
    assert spiral["high"]["best"] < spiral["Middle"]["best"] < spiral["low"]["best"] and spiral["Middle"]["best"] == spiral[None]["best"]
    assert all(spiral[None]["high"] > spiral[p]["high"] for p in ("high", "Middle"))
    assert [any("where the wing sits" in x for x in advice.missing(design(wing__position=p), results[p]["numbers"])) for p in (None, "high")] == [True, False]
    rest = [[c for c in r["checks"] if c["key"] not in ("weave", "spiral")] for r in results.values()]
    assert all(x == rest[0] for x in rest)
    with pytest.raises(spec.SpecError, match="high, middle or low"):
        design(wing__position="top")


def test_much_dihedral_with_a_small_fin_weaves():
    damping = lambda dihedral: sideways.study(d := design(wing__dihedral_deg=dihedral, fin__height_m=0.17, fin__chord_m=0.13), physics.analyse(d),
                                              physics.straighten(d, physics.analyse(d)))["weave"][1]
    assert damping(12) < damping(3)


def test_sideways_motions_are_left_out_when_the_fin_cannot_hold_it():
    keys = lambda d: {c["key"] for c in referee.check(d)["checks"]}
    assert {"weave", "spiral"} <= keys(design()) and not {"weave", "spiral"} & (keys(design(fin={"height_m": 0})) | keys(design(fin={})))


def test_pitch_stability_matches_nine_aircraft_in_flight():
    """NACA Report 711. The solver alone is 5 to 12 points too stable for every one of them."""
    rows = [measure_aircraft.flown(r) for r in NACA["rows"]]
    assert all(low <= measured <= high for measured, _, _, _, low, _, high in rows)
    assert all(solver - measured > 5 for measured, solver, *_ in rows)
    miss = [best - measured for measured, _, _, _, _, best, _ in rows]
    assert abs(np.mean(miss)) < 1 and max(map(abs, miss)) < 3


def test_small_surfaces_lift_as_much_as_measured():
    """Small plate wings (Ananda, 2015) and full-size tails (NACA Report 711) both fall inside the range used for the fin."""
    weak, middle, strong = rules.FIN_LIFT
    for ar, low, high, tail in measure_aircraft.SURFACES:
        ours = measure_aircraft.surface_slope(ar)
        assert weak * ours <= low * 1.001 and high <= strong * ours * 1.001
        assert tail is None or weak * ours <= math.radians(tail) * 1.005


def test_best_guess_for_the_fin_is_close_on_all_three_aircraft():
    for a in AIRCRAFT:
        rows = measure_aircraft.compare(a)
        if "yaw_stiffness_per_rad" in rows:
            least, most, _, _, best, _ = rows["yaw_stiffness_per_rad"]
            assert best == pytest.approx((least + most) / 2, rel=0.15), a["name"]


def test_stability_losses_match_a_hand_calculation():
    d = design(power={"prop_diameter_in": 10, "prop_pitch_in": 5.5, "motor_kv": 900, "motor_resistance_ohm": 0.082, "motor_no_load_a": 1.2,
                      "battery_cells": 4, "battery_mah": 3300}, thrust_n=None, body_width_m=0.1)
    n = physics.analyse(d)
    nose = 1.06 - 1.3
    size = n["wing_area_m2"] * n["mean_chord_m"] * math.degrees(n["lift_slope_per_deg"]) / 100
    share = (0.065 - nose) / 1.3 * 100  # the quarter chord is 23% of the way back
    assert n["body_loss_pct"] == pytest.approx((0.28 + (share - 20) / 10 * 0.31) * 0.1 ** 2 * 1.3 / size, rel=1e-6)
    assert n["prop_loss_pct"] == pytest.approx(0.65 * 0.254 ** 2 * (0.09 - nose) / size, rel=1e-6)
    assert n["static_margin_pct"] == pytest.approx(n["static_margin_solver_pct"] - n["body_loss_pct"] - n["prop_loss_pct"])
    pusher = physics.analyse(d | {"power.prop_x_m": 0.4})
    assert pusher["prop_loss_pct"] == 0
    # A rear propeller raises only the top of the range, by the same formula with the distance the other way round.
    middle = physics.analyse(d | {"power.prop_x_m": 0.09})  # at the balance point: no loss and no help
    assert pusher["static_margin_high_pct"] - middle["static_margin_high_pct"] == pytest.approx(0.65 * 0.254 ** 2 * (0.4 - 0.09) / size, rel=1e-6)
    assert all(pusher[k] == pytest.approx(middle[k]) for k in ("static_margin_pct", "static_margin_low_pct"))


def test_the_pioneer_drone_needs_its_rear_propeller_to_fit_the_range():
    """Its neutral point was measured in flight. Without the propeller's help the range stops short of it."""
    a = next(x for x in AIRCRAFT if x["name"] == "Half-scale Pioneer")
    seen = a["measured"]["static_margin_pct"][0]
    assert physics.analyse(measure_aircraft.load(a))["static_margin_high_pct"] > seen
    assert physics.analyse(measure_aircraft.load(a | {"propeller": {"diameter_in": 0}}))["static_margin_high_pct"] < seen


def test_knowing_the_body_and_propeller_narrows_the_range():
    width = lambda d: (lambda n: n["static_margin_high_pct"] - n["static_margin_low_pct"])(physics.analyse(d))
    full = spec.parse(example("parts_list"))
    no_prop = full | {k: None for k in full if k.startswith("power.")}
    nothing = no_prop | {"body_depth_m": None, "fin.height_m": None}
    assert width(full) == pytest.approx(11) and width(full) < width(no_prop) <= width(nothing) + 0.1
    asks = lambda d: " ".join(advice.missing(d, physics.analyse(d)))
    full["wing.position"] = no_prop["wing.position"] = "high"
    assert asks(full) == "" and "propeller" in asks(no_prop) and "body depth" not in asks(no_prop) and "body depth" in asks(nothing)


def test_neutral_point_is_where_the_margin_runs_out():
    d = spec.parse(example("parts_list"))
    n = physics.analyse(d)
    moved = physics.analyse(d | {"cg_x_m": n["neutral_point_x_m"]})
    assert abs(moved["static_margin_pct"]) < 0.05
    room = balance.window(n, 5, 30)
    assert physics.analyse(d | {"cg_x_m": room[1]})["static_margin_low_pct"] == pytest.approx(5, abs=0.1)
    assert physics.analyse(d | {"cg_x_m": room[0]})["static_margin_high_pct"] == pytest.approx(30, abs=0.1)


def test_the_whole_aircraft_page_is_up_to_date():
    assert (ROOT / "docs/WHOLE_AIRCRAFT.md").read_text(encoding="utf-8") == measure_aircraft.report(AIRCRAFT, NACA, SIDEWAYS, WINGS, SMALL_WINGS)


def test_the_fin_stands_on_the_tail_unless_the_tail_is_on_the_fin():
    base = lambda z: physics.fin_base(design(tail__z_m=z))  # the fin is 0.25 m tall
    assert base(0) == 0 and base(-0.1) == -0.1 and base(0.1) == 0.1 and base(0.25) == 0
    # Moving fin and tail together must hardly matter. It used to cost the fin almost half its strength.
    assert yaw(design(tail__z_m=-0.1))[1] == pytest.approx(yaw(design())[1], rel=0.1)
    fin = physics.build(design(tail__z_m=-0.1), 0, True).wings[2]
    assert [float(x.xyz_le[2]) for x in fin.xsecs] == pytest.approx([-0.1, 0.15])


def test_the_game_flies_with_the_corrected_stability_and_still_starts_level():
    d = design()
    n = physics.analyse(d)
    m = flight.model(d, n)
    assert -m["Cm_alpha"] / m["CL_alpha"] * 100 == pytest.approx(n["static_margin_pct"], abs=0.1)
    assert abs(m["Cm_0"] + m["Cm_alpha"] * m["alpha"]) < 0.01


# --- Straightening after a sideways push ---

def yaw(d):
    return physics.straighten(d, physics.analyse(d))


def test_cessna_172_straightens_as_published():
    """Published yaw stiffness 0.065 per radian (113% of target). Fin and rudder 18.67 sq ft, aspect ratio 1.41
    and tail volume 0.0411 are published; the body depth is
    approximate. Tip chord is set to match the published wing area. Mass does not matter here."""
    d = spec.parse({"mass_kg": 148, "cruise_speed_ms": 60, "cg_x_m": 0.4, "length_m": 8.28, "body_depth_m": 1.3,
                    "wing": {"span_m": 10.92, "root_chord_m": 1.63, "tip_chord_m": 1.33, "airfoil": "naca2412",
                             "dihedral_deg": 1.73, "incidence_deg": 1.5},
                    "tail": {"span_m": 3.45, "chord_m": 0.97, "x_m": 4.95, "z_m": -0.6, "incidence_deg": -3},
                    "fin": {"height_m": 1.564, "chord_m": 1.109, "x_m": 4.3}})
    low, best, high = yaw(d)
    published = math.radians(0.065) / rules.YAW_TARGET_PER_DEG * 100
    assert low < published < high and best == pytest.approx(published, rel=0.2)


def test_no_fin_is_catastrophic_and_matches_a_hand_calculation():
    d = design(fin={"height_m": 0})
    body = 1.3 * 0.42 * 1.3 * 0.13 ** 2 / (0.432 * 1.8)  # per radian: 1.3 x volume / (wing area x span)
    wing_and_tail = physics._run(d, 0, 0, slip=5.0)[0][3] / 5  # small, but not zero
    assert abs(wing_and_tail) < 0.0001
    assert yaw(d)[1] == pytest.approx((rules.FIN_LIFT[1] * wing_and_tail - math.radians(body)) / 0.001 * 100, abs=1)
    r = referee.check(d)
    assert verdicts(r)["straighten"] == CATASTROPHIC == r["verdict"]


def test_a_small_fin_is_not_a_pass_and_a_bigger_one_helps():
    small, big = design(fin__height_m=0.15), design(fin__height_m=0.3)
    assert yaw(small)[1] < yaw(big)[1]
    check = next(c for c in referee.check(small)["checks"] if c["key"] == "straighten")
    assert check["words"] == "Possibly dynamic"


def test_the_fin_leaves_every_other_check_alone():
    with_fin, without = (referee.check(design(fin=f))["checks"] for f in (TRAINER["fin"], {}))
    assert [c for c in with_fin if c["key"] not in ("straighten", "weave", "spiral")] == without


def test_missing_fin_is_said_and_half_a_fin_is_asked_about():
    assert "sideways push" in referee.check(design(fin={}))["not_checked"][0]
    with pytest.raises(spec.SpecError) as e:
        design(fin={"height_m": 0.2})
    assert e.value.questions[0].startswith("fin.chord_m")
    with pytest.raises(spec.SpecError) as e:
        design(body_depth_m=None, length_m=None)
    assert [q.split(":")[0] for q in e.value.questions] == ["body_depth_m", "length_m"]


# --- The load picture ---

def test_loads_add_up_to_the_lift():
    d = design()
    n = physics.analyse(d)
    parts = physics._run(d, n["alpha_cruise_deg"], n["tail_trim_deg"])[1]
    vlm_edges = (1 - np.cos(np.linspace(0, np.pi, physics.CHORDWISE + 1))) / 2
    lift = 0
    for name, (push, where) in parts.items():
        part = name.split("_")[0]
        half = d[part + ".span_m"] / 2
        root, tip = (d["wing.root_chord_m"], d["wing.tip_chord_m"]) if part == "wing" else (d["tail.chord_m"],) * 2
        y = np.abs([p[1] for p in where]) / half
        edges = np.concatenate([[0], (y[1:] + y[:-1]) / 2, [1]])
        lift += np.sum(np.array(push) @ np.diff(vlm_edges) * (root + (tip - root) * y) * np.diff(edges) * half)
    assert lift / n["wing_area_m2"] == pytest.approx(n["cl_cruise"], rel=0.05)


def test_air_from_the_right_pushes_the_fin_left_and_turns_the_nose_into_it():
    numbers, parts = physics._run(design(), 0, 0, slip=5.0)
    assert np.mean(parts["fin"][0]) < 0 < numbers[3]


def test_no_load_picture_when_it_would_mislead():
    stalled = json.dumps({**TRAINER, "mass_kg": 16})
    assert json.loads(api.handle("check", stalled))["loads"] is None
    good = json.loads(api.handle("check", json.dumps(TRAINER)))["loads"]
    assert set(good["sideways"]) == set(good["cruise"]) | {"fin"}


# --- The airflow pictures ---

def test_air_around_a_cylinder_is_exact():
    t = np.linspace(0, 2 * np.pi, 161)
    s = airflow.Section(np.stack([0.5 + 0.5 * np.cos(t), 0.5 * np.sin(t)], 1)).solve(0)
    exact = 2 * np.abs(np.sin(np.arctan2(s.middle[:, 1], s.middle[:, 0] - 0.5)))
    assert np.abs(s.surface_speed()) == pytest.approx(exact, abs=1e-9) and abs(s.cl) < 1e-9


def test_air_around_a_joukowski_airfoil_closes_in_on_theory():
    """This family has an exact answer: lift = 8 pi R sin(angle) / chord. Its back edge is infinitely thin, the
    hardest case for panels, so what matters is that the error keeps shrinking as panels are added."""
    e, errors = 0.1, []
    for points in (241, 481):
        circle = -e + (1 + e) * np.exp(1j * np.linspace(0, 2 * np.pi, points))
        z = circle + 1 / circle
        size = z.real.max() - z.real.min()
        s = airflow.Section(np.stack([(z.real - z.real.min()) / size, z.imag / size], 1)).solve(4)
        errors.append(abs(s.cl / (8 * np.pi * (1 + e) * math.sin(math.radians(4)) / size) - 1))
    assert errors[0] < 0.03 and errors[1] < 0.7 * errors[0]


def test_no_air_passes_through_the_wing_and_the_pressure_gives_the_lift():
    s = airflow.section("clarky").solve_for_lift(0.5)
    assert s.cl == pytest.approx(0.5, abs=1e-9)
    assert np.abs(np.einsum("ij,ij->i", s.velocity(s.middle), s.out)).max() < 1e-9
    push = -(1 - s.surface_speed() ** 2)[:, None] * s.out * s.length[:, None]
    up = np.array([-s.stream[1], s.stream[0]])
    assert push.sum(0) @ up == pytest.approx(0.5, rel=0.03)


def test_airflow_pictures_reach_the_page_and_are_hidden_when_they_would_mislead():
    ask = lambda d, where: json.loads(api.handle("air", json.dumps({"design": d, "where": where})))["air"]
    pictures = [ask(TRAINER, w)["slice"] for w in airflow.STATIONS]
    assert len({p["lift"] for p in pictures}) == 3
    for p in pictures:
        assert len(p["speed"]) == len(p["pressure"]) == p["wide"] * p["tall"] and None not in p["speed"]
        assert max(p["speed"]) <= p["fastest"] * 1.05 and max(p["pressure"]) <= p["cp_scale"] * 1.001
    assert ask({**TRAINER, "mass_kg": 16}, "near the tip") is None


# --- Design files ---

def test_missing_inputs_become_questions():
    d = copy.deepcopy(TRAINER)
    del d["mass_kg"], d["wing"]["airfoil"]
    with pytest.raises(spec.SpecError) as e:
        spec.parse(d)
    assert [q.split(":")[0] for q in e.value.questions] == ["mass_kg", "wing.airfoil"]


@pytest.mark.parametrize("change", [{"mass_kg": 1600}, {"mass_kg": "1.6"}, {"mass_kg": True},
                                    {"masss": 1}, {"assumed": ["cg"]}, {"requirements": {"static_margin_min_pct": 40}}, {"wing__tip_chord_m": 0.5}])
def test_bad_inputs_are_refused(change):
    with pytest.raises(spec.SpecError):
        design(**change)


def test_unknown_airfoil_is_refused():
    with pytest.raises(spec.SpecError):
        referee.check(design(wing__airfoil="notanairfoil"))


def test_guesses_and_defaults_are_reported():
    text = report.render(referee.check(design(assumed=["cg_x_m"])))
    assert "Guessed inputs:** cg_x_m" in text and "altitude_m" in text


@pytest.mark.parametrize("cg", [9, 3.5, -2])
def test_balance_point_outside_the_aircraft_is_a_units_question(cg):
    with pytest.raises(spec.SpecError) as e:
        design(cg_x_m=cg)
    assert e.value.problems[0].startswith("'cg_x_m'") and "metres" in e.value.problems[0]


def test_impossible_balance_is_explained():
    r = referee.check(design(cg_x_m=-1.0, cruise_speed_ms=10))
    trim = next(c for c in r["checks"] if c["key"] == "trim")
    assert trim["verdict"] == CATASTROPHIC and trim["note"] and r["numbers"]["drag_n"] is None
    assert "n/a N" not in report.render(r)


# --- Repeatability and the command line ---

def run(*args):
    return subprocess.run([sys.executable, "-m", "aeronot", *args], cwd=ROOT, capture_output=True, text=True)


def test_two_separate_runs_are_identical():
    a, b = (run("check", "examples/trainer.json", "--json") for _ in range(2))
    assert a.returncode == 0 and a.stdout == b.stdout


@pytest.mark.parametrize("path", sorted(p.name for p in (ROOT / "examples").glob("*.json")))
def test_examples_run(path):
    r = run("stress", f"examples/{path}")
    assert r.returncode == 0 and "As designed" in r.stdout, r.stderr


def test_missing_file_is_a_clear_message():
    r = run("check", "nope.json")
    assert r.returncode == 2 and "No design file" in r.stdout


# --- CAD export and the simulation comparison ---



def half_model(d, alphas, moment_shift=0.0, mesh="fine"):
    plane = physics.build(d)
    rho, _ = compare_cfd.conditions(d)
    push = 0.5 * rho * d["cruise_speed_ms"] ** 2 * float(plane.s_ref)
    out = []
    for a in alphas:
        cl, cm, _, cd = compare_cfd.aeronaut(d, a)
        out.append({"mesh": mesh, "alpha_deg": a, "cells": 9e5, "lift_n": cl * push / 2, "drag_n": cd * push / 2,
                    "nose_up_moment_nm": (cm - moment_shift * cl) * push * float(plane.c_ref) / 2})
    return out


def test_a_simulation_that_agrees_is_reported_as_agreeing():
    d = design()
    text = compare_cfd.compare(d, half_model(d, (-2.0, 1.0, 4.0)) + half_model(d, (1.0,), mesh="coarse"))
    theirs, ours = (float(x) for x in re.search(r"simulation (.+?)% of chord, Aeronaut (.+?)%", text).groups())
    assert theirs == ours == pytest.approx(physics.analyse(d)["static_margin_solver_pct"], abs=0.5)  # wider range of angles
    assert "is inside it" in text
    assert "simulation / Aeronaut = 1.00" in text and "Settled enough" in text


def test_a_simulation_that_disagrees_is_not_hidden():
    d = design()
    text = compare_cfd.compare(d, half_model(d, (-2.0, 1.0, 4.0), moment_shift=0.10))  # 10% of chord more stable
    assert "OUTSIDE" in text and "**Mesh check:** missing" in text


def test_forced_turbulence_adds_drag():
    for a in compare_cfd.ANGLES:
        _, _, smooth, turbulent = compare_cfd.aeronaut(design(), a)
        assert 0 < smooth < turbulent < 2 * smooth


def test_blank_sheet_round_trip(tmp_path):
    sheet = tmp_path / "results.csv"
    compare_cfd.main(["x", "--blank", str(sheet)])
    assert compare_cfd.read(sheet) == []
    sheet.write_text(sheet.read_text().replace("coarse,1.0,,,,", "coarse,1.0,500000,13.4,,"))
    with pytest.raises(SystemExit) as e:
        compare_cfd.read(sheet)
    assert "line 2" in str(e.value)


def test_exported_solids_match_the_solver_shape(tmp_path):
    cq = pytest.importorskip("cadquery")
    import export_cad
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    export_cad.main(ROOT / "examples/trainer.json", tmp_path)
    plane = physics.build(design(), with_fin=True)
    solids = cq.importers.importStep(str(tmp_path / "trainer-aircraft.step")).solids().vals()
    assert len(solids) == 3
    for solid, wing in zip(solids, plane.wings):
        g = GProp_GProps()
        BRepGProp.VolumeProperties_s(solid.wrapped, g, 1e-5)  # cadquery's own Volume() is 20% low on these
        assert solid.isValid() and g.Mass() / 1e9 == pytest.approx(wing.volume(), rel=0.03)
    box = solids[0].BoundingBox()
    assert (box.ymin, box.ymax, box.xmax) == pytest.approx((-900, 900, 260), abs=1)
    air = cq.importers.importStep(str(tmp_path / "trainer-air.step")).solids().vals()
    assert len(air) == 1 and air[0].isValid() and len(air[0].Faces()) == 12


# --- Reading a 3D model ---

import base64  # noqa: E402
import from_model  # noqa: E402


def loft(airfoil, root, tip, upright=False, mirror=False):
    """A closed solid between two airfoil sections, each (x, y, z, chord, twist), as triangles in mm."""
    c = physics.airfoil(airfoil).coordinates
    rings = []
    for x, y, z, chord, twist in (root, tip):
        a = math.radians(twist)
        u, v = c[:, 0] * chord, c[:, 1] * chord
        along, up = u * math.cos(a) + v * math.sin(a), -u * math.sin(a) + v * math.cos(a)
        flat = np.zeros(len(c))
        rings.append(np.stack([x + along, up, z + flat] if upright else [x + along, y + flat, z + up], 1) * 1000)
    (p, q), n = rings, len(c)
    k = (np.arange(n) + 1) % n
    t = [np.stack([p, q, q[k]], 1), np.stack([p, q[k], p[k]], 1),
         np.stack([np.repeat(p.mean(0)[None], n, 0), p, p[k]], 1), np.stack([np.repeat(q.mean(0)[None], n, 0), q[k], q], 1)]
    t = np.concatenate(t)
    return (t * [1, -1, 1])[:, ::-1] if mirror else t


def box(low, high):
    corners = np.array([[(low, high)[(i >> a) & 1][a] for a in range(3)] for i in range(8)], float)
    faces = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    return np.array([corners[[f[0], f[i], f[i + 1]]] for f in faces for i in (1, 2)])


def model_file(path, parts, matrix=np.eye(4)):
    b64 = lambda a, t: base64.b64encode(a.astype(t).tobytes()).decode()
    data = {"up": "z", "bodies": [], "shapes": {}}
    for name, grams, t in parts:
        data["bodies"].append({"id": f"main.asm#{name}", "shape": name, "grams": grams, "matrix": matrix.ravel().tolist()})
        data["shapes"][name] = {"positions": b64(t.reshape(-1, 3), "<f4"), "indices": b64(np.arange(len(t) * 3), "<u4")}
    path.write_text(json.dumps(data))
    return path


def swept_model():
    tip = (0.9 * math.tan(math.radians(10)), 0.9, 0.9 * math.tan(math.radians(4)), 0.15, 0.5)
    halves = [("wing_right", 200, loft("sd7037", (0, 0, 0, 0.25, 2.5), tip)),
              ("wing_left", 200, loft("sd7037", (0, 0, 0, 0.25, 2.5), tip, mirror=True))]
    tail = np.concatenate([loft("naca0010", (0.8, 0, 0.05, 0.14, -1.5), (0.8, 0.28, 0.05, 0.14, -1.5), mirror=m) for m in (False, True)])
    fin = loft("naca0010", (0.78, 0, 0, 0.2, 0), (0.82, 0, 0.22, 0.12, 0), upright=True)
    return halves + [("tail", 50, tail), ("fin", 20, fin), ("body", 630, box((-250, -40, -110), (950, 40, 0)))]


FACING = {"back along x": np.eye(3), "nose towards -y": np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]]),
          "nose towards +x": np.diag([-1, -1, 1])}


@pytest.mark.parametrize("facing", FACING)
def test_a_model_is_measured_whichever_way_it_faces(tmp_path, facing):
    m = np.eye(4)
    m[:3, :3], m[:3, 3] = FACING[facing], (400, -300, 120)
    d, notes = from_model.design(from_model.read(model_file(tmp_path / "m.json", swept_model(), m)), 15)
    assert d["wing"]["airfoil"] == "sd7037" and d["tail"]["airfoil"] in ("naca0010", "n0010")
    want = {"span_m": 1.8, "root_chord_m": 0.25, "tip_chord_m": 0.15, "incidence_deg": 2.5, "washout_deg": 2, "sweep_deg": 10, "dihedral_deg": 4}
    assert d["wing"]["position"] == "high"  # the body hangs below it
    for k, v in want.items():
        assert d["wing"][k] == pytest.approx(v, abs=0.15 if k.endswith("deg") else 0.003), k
    assert d["tail"]["x_m"] == pytest.approx(0.8, abs=0.002) and d["tail"]["z_m"] == pytest.approx(0.05, abs=0.002)
    assert d["fin"]["height_m"] == pytest.approx(0.22, abs=0.002) and d["fin"]["chord_m"] == pytest.approx(0.16, abs=0.003)
    flat = spec.parse(d)
    assert flat["mass_kg"] == pytest.approx(1.1) and d["body_depth_m"] == pytest.approx(0.11, abs=0.001)
    kg, centre, inertia = from_model.weights(from_model.turn(from_model.read(model_file(tmp_path / "again.json", swept_model(), m))))
    assert flat["cg_x_m"] == pytest.approx(centre[0], abs=2e-4) and flat["pitch_inertia_kg_m2"] == pytest.approx(inertia, abs=1e-4)
    assert "parts" in d["assumed"] and "wing.airfoil" not in d["assumed"]
    referee.check(spec.parse(d))


def test_weights_match_a_hand_calculation():
    parts = [("a", 2.0, box((0, 0, 0), (1, 0.2, 0.4)), True), ("b", 1.0, box((2, 0, 0), (2.2, 0.2, 0.4)), True)]
    kg, centre, inertia = from_model.weights(parts)
    x = (2 * 0.5 + 1 * 2.1) / 3
    own = 2 / 12 * (1 + 0.16) + 1 / 12 * (0.04 + 0.16)
    assert kg == 3 and centre[0] == pytest.approx(x)
    assert inertia == pytest.approx(own + 2 * (x - 0.5) ** 2 + (2.1 - x) ** 2)


def test_an_unknown_airfoil_is_marked_as_a_guess(tmp_path):
    odd = [(n, g, t * [1, 1, 1.6] if n.startswith("wing") else t) for n, g, t in swept_model()]
    d, notes = from_model.design(from_model.read(model_file(tmp_path / "m.json", odd)), 15)
    assert "wing.airfoil" in d["assumed"] and "no close match" in notes[0]


def test_a_model_without_the_right_part_names_says_what_to_rename(tmp_path):
    parts = [("main_plane" if n.startswith("wing") else n, g, t) for n, g, t in swept_model()]
    with pytest.raises(SystemExit) as e:
        from_model.main([str(model_file(tmp_path / "m.json", parts)), str(tmp_path / "o"), "--speed", "15"])
    assert "No part called 'wing'" in str(e.value) and "main_plane" in str(e.value)
    with pytest.raises(SystemExit) as e:
        from_model.main([str(ROOT / "examples/trainer.json"), str(tmp_path / "o"), "--speed", "15"])
    assert "not a 3D Builds export" in str(e.value)


# --- The web page ---

def test_page_and_command_line_agree():
    text = (ROOT / "examples/trainer.json").read_text()
    page = json.loads(api.handle("check", text))
    assert page["ok"] and page["result"] == json.loads(run("check", "examples/trainer.json", "--json").stdout)


@pytest.mark.parametrize("text", ["{", "[]", "{}", '{"mass_kg": 1e999}', '{"wing": 3}'])
def test_page_gets_an_explanation_for_bad_input(text):
    answer = json.loads(api.handle("check", text))
    assert not answer["ok"] and answer["problems"] + answer["questions"]


def test_form_has_every_field_with_the_right_default():
    fields = {f["key"]: f for g in json.loads((ROOT / "web/fields.json").read_text()) for f in g["fields"]}
    assert set(fields) == set(spec.REQUIRED) | set(spec.REQUIRED_TEXT) | set(spec.OPTIONAL) | set(spec.NO_DEFAULT) | {"tail.airfoil", "wing.position", "power.prop_make"}
    assert fields["wing.position"]["options"] == list(spec.POSITIONS)
    for k, (_, _, default) in spec.OPTIONAL.items():
        assert fields[k]["default"] == default
    for k, default in rules.DEFAULTS.items():
        assert fields["requirements." + k]["default"] == default


def test_page_uses_the_pinned_solver_versions():
    pins = set((ROOT / "requirements.txt").read_text().split())
    for line in (ROOT / "requirements-web.txt").read_text().splitlines():
        if line.startswith(("aerosandbox", "neuralfoil")):
            assert line.split()[0] in pins


# --- The flying game ---

CESSNA = {"mass_kg": 148, "cruise_speed_ms": 21.7, "cg_x_m": 0.4, "length_m": 8.28, "body_depth_m": 1.3,
          "wing": {"span_m": 10.92, "root_chord_m": 1.63, "tip_chord_m": 1.33, "airfoil": "naca2412",
                   "dihedral_deg": 1.73, "incidence_deg": 1.5},
          "tail": {"span_m": 3.45, "chord_m": 0.97, "x_m": 4.95, "z_m": -0.6, "incidence_deg": -3},
          "fin": {"height_m": 1.564, "chord_m": 1.109, "x_m": 4.3}}


def test_turning_forces_of_a_cessna_172_are_close_to_published():
    """Published values: FlightGear's UIUC Cessna 172 model. Roll from slip is left out: the published -0.089 includes
    the high wing sitting on the body, which this solver does not see (it gives about half).
    Light and slow here, so that it flies at the published lift coefficient, 0.31."""
    m = flight.model(d := spec.parse(CESSNA), physics.analyse(d))
    assert m["CL_0"] + m["CL_alpha"] * m["alpha"] == pytest.approx(0.31, abs=0.02)
    for name, published, within in (("Cl_p", -0.47, 0.15), ("Cl_r", 0.096, 0.3), ("Cn_r", -0.099, 0.15), ("Cn_beta", 0.065, 0.2),
                                    ("CY_beta", -0.31, 0.15), ("Cm_q", -12.4, 0.3)):
        assert m[name] == pytest.approx(published, rel=within), name


def game(raw, script):
    """Run a few lines of JavaScript with the game's own motion code and this design's numbers (m)."""
    if not shutil.which("node"):
        pytest.skip("Node.js is not installed")
    answer = json.loads(api.handle("fly", json.dumps(raw)))
    assert answer["ok"], answer
    code = (f"import * as f from {json.dumps((ROOT / 'web/flight.js').as_uri())};\nconst m = {json.dumps(answer['model'])}, still = [0, 0, 0];\n"
            f"const hold = {{ pitch: 0, roll: 0, yaw: 0, throttle: m.throttle }};\n{script}")
    out = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, check=True, timeout=60)
    return json.loads(out.stdout)


def example(name):
    return json.loads((ROOT / "examples" / f"{name}.json").read_text())


HANDS_OFF = """const s = f.launch(m, 300); s.w[1] = 0.3; let worst = 0;
for (let i = 0; i < 600 && s.state === "flying"; i++) { f.fly(m, s, hold, still, 1 / 60); worst = Math.max(worst, Math.abs(f.angles(s.q).pitch)); }
console.log(JSON.stringify({ worst, speed: s.speed, height: -s.at[2] }));"""


@pytest.mark.parametrize("name", ["trainer", "two_kilo_drone"])
def test_a_good_design_flies_itself_after_a_bump(name):
    end = game(example(name), HANDS_OFF)
    assert end["worst"] < 0.35 and abs(end["height"] - 300) < 30
    assert end["speed"] == pytest.approx(example(name)["cruise_speed_ms"], rel=0.2)


def test_a_tail_heavy_design_runs_away():
    assert game(example("tail_heavy"), HANDS_OFF)["worst"] > 0.8


def test_the_nose_moves_as_the_checker_says():
    """Nudge the nose angle and the pitch rate in the game's own forces, and work out the swing from the change.
    The game leaves out the late downwash on the tail, so its nose settles a little less firmly than the checker's best guess."""
    raw = TRAINER | {"length_m": 1.2}
    d = spec.parse(raw)
    move = physics.motion(d, physics.analyse(d))
    lift, twist, damp = game(raw, """const at = (angle, rate) => { const s = f.launch(m), V = m.cruise_speed, a = m.alpha + angle; s.v = [V * Math.cos(a), 0, V * Math.sin(a)]; s.w[1] = rate;
  const g = f.forces(m, s, hold, still); return [-g.force[2] / (m.mass * V), g.moment[1] / m.inertia[1]]; };
const [z, y] = at(0, 0), [z1, y1] = at(0.001, 0), [, y2] = at(0, 0.001); console.log(JSON.stringify([(z1 - z) * 1000, (y1 - y) * 1000, (y2 - y) * 1000]));""")
    speed = math.sqrt(-twist - lift * damp)
    assert speed == pytest.approx(move["speed"][1], rel=0.1)
    assert 0.65 < (lift - damp) / (2 * speed) / move["damping"][1] <= 1.02


def circuits(name, wind, flights=6):
    pilot = json.dumps((ROOT / "tests/pilot.mjs").as_uri())
    return game(example(name), f"""const {{ circuit }} = await import({pilot});
console.log(JSON.stringify(Array.from({{ length: {flights} }}, (_, i) => circuit(f, m, "{wind}", i + 1))));""")


@pytest.mark.parametrize("name", ["trainer", "two_kilo_drone", "nose_heavy"])
def test_good_and_sluggish_designs_take_off_fly_the_circuit_and_land(name):
    calm = circuits(name, "calm", 1)[0]
    assert calm["home"] and calm["hits"] >= 7, calm
    windy = circuits(name, "breeze")
    assert sum(r["state"] == "landed" for r in windy) >= 5, windy


@pytest.mark.parametrize("name", ["tail_heavy", "tiny_fin"])
def test_catastrophic_designs_do_not_get_home(name):
    assert not any(r["state"] == "landed" for r in circuits(name, "breeze"))


def test_it_stands_still_on_its_wheels_and_leaves_the_ground_only_with_enough_lift():
    script = """const s = f.park(m); f.fly(m, s, { ...hold, throttle: 0 }, still, 3); const rest = [s.at[0] - 4 - s.gear.ends, s.at[2] + s.gear.tall];
let off = 0; for (let i = 0; i < 1200 && s.state === "flying" && !off; i++) { f.fly(m, s, { ...hold, throttle: 1, pitch: s.speed > s.gear.lift ? 0.3 : 0 }, still, 1 / 60); if (-s.at[2] > s.gear.tall + 0.3) off = s.speed; }
console.log(JSON.stringify({ rest, off, stall: m.stall_speed, why: s.why || "" }));"""
    good = game(TRAINER, script)
    assert max(map(abs, good["rest"])) < 0.03 and good["off"] > good["stall"]
    weak = game(TRAINER | {"thrust_n": 0.4}, script.replace("i < 1200", "i < 30000"))
    assert weak["off"] == 0


def test_the_game_says_what_it_made_up():
    for fin, words in ((None, "the fin, because none was given"), ({"height_m": 0}, "a fin, because this design has none")):
        raw = {k: v for k, v in TRAINER.items() if k != "fin"} | ({"fin": fin} if fin else {})
        model = json.loads(api.handle("fly", json.dumps(raw)))["model"]
        assert model["guesses"][0] == words and model["shape"]["fin.height_m"] > 0


def test_the_game_refuses_a_design_the_solver_cannot_cover():
    answer = json.loads(api.handle("fly", json.dumps(TRAINER | {"mass_kg": 0.05})))
    assert not answer["ok"] and "outside what the model covers" in answer["problems"][0]


def test_a_design_far_too_heavy_falls_in_the_game_too():
    raw = TRAINER | {"mass_kg": 40}
    assert referee.check(spec.parse(raw))["verdict"] == CATASTROPHIC
    assert game(raw, HANDS_OFF)["height"] < 150


def test_flying_past_a_hoop_counts_as_a_miss():
    script = """const o = { at: [100, 0, -30], way: 0, size: 6 }, go = (y, a, b) => f.passed(o, [a, y, -30], [b, y, -30]);
console.log(JSON.stringify([go(0, 99, 101), go(5.9, 99, 101), go(6.1, 99, 101), go(0, 90, 95), go(0, 101, 99)]));"""
    assert game(TRAINER, script) == [1, 1, -1, 0, 0]


def test_the_steadiness_gauge_settles_on_a_good_design_and_not_on_a_bad_one():
    script = """const s = f.launch(m, 300), dots = [], words = []; // half a second of gust from the left and below
for (let i = 0; i < 480 && s.state === "flying"; i++) { f.fly(m, s, { ...hold, roll: f.levelWings(m, s, 0) }, i < 30 ? [0, 4, -2] : still, 1 / 60); dots.push(f.airflow(m, s)); words.push(f.steadiness(dots.slice(-120), s.stalled)); }
const top = (m.CL_max - m.CL_0) / m.CL_alpha; console.log(JSON.stringify({ words, stall: f.airflow(m, { alpha: top, slip: 0 }).up, cruise: f.airflow(m, { alpha: m.alpha, slip: 0 }).up }));"""
    good = game(TRAINER, script)
    assert good["stall"] == pytest.approx(1) and good["cruise"] == 0
    assert "Swinging" in good["words"] and good["words"][-1] == "Steady"
    for name in ("tail_heavy", "tiny_fin"):
        assert "Steady" not in game(example(name), script)["words"][-60:], name


def test_the_wind_reader_knows_where_the_wind_comes_from():
    """By hand: flying east, a wind blowing north comes from the right, and one blowing east from behind."""
    script = """const look = (yaw, wind) => f.windSeen({ q: f.fromAngles(0.3, 0.1, yaw) }, wind), east = Math.PI / 2;
console.log(JSON.stringify([look(0, [-3, 0, 0]), look(east, [3, 0, 0]), look(east, [0, 3, 0]), look(east, [0, -3, 0]), look(0, [0, 3, 0]), look(0, [0, 0.1, 2])]));"""
    seen = game(TRAINER, script)
    assert [w["from"] for w in seen] == ["Headwind", "From right", "Tailwind", "Headwind", "From left", "Calm"]
    assert seen[0]["speed"] == pytest.approx(3)


EXAMPLE_LABELS = {"trainer": PASS, "parts_list": PASS, "two_kilo_drone": DYNAMIC, "nose_heavy": SLUGGISH, "small_fin": DYNAMIC, "heavy_ends": DYNAMIC,
                  "tail_heavy": CATASTROPHIC, "tiny_fin": CATASTROPHIC, "big_fin": DYNAMIC}


def test_every_example_has_the_label_it_is_there_to_show():
    assert set(EXAMPLE_LABELS) == {p.stem for p in (ROOT / "examples").glob("*.json")}
    for name, label in EXAMPLE_LABELS.items():
        r = referee.check(spec.parse(example(name)))
        assert r["verdict"] == label and r["certain"] == (name not in ("two_kilo_drone", "big_fin")), name


def test_each_fault_feels_the_way_the_game_says():
    """The "What to expect" lines, measured: one second of nose-up key, then a half-second gust from the side."""
    script = """const key = { ...hold }, s = f.launch(m, 300), nose = () => f.angles(s.q).pitch * 57.3, base = nose();
for (let i = 0; i < 60; i++) { key.pitch = Math.min(0.3, key.pitch + 1 / 60); f.fly(m, s, key, still, 1 / 60); }
const pull = nose() - base; let after = 0; key.pitch = 0; for (let i = 0; i < 120; i++) { f.fly(m, s, key, still, 1 / 60); after = Math.max(after, nose() - base - pull); }
const g = f.launch(m, 300); let swing = 0; for (let i = 0; i < 240; i++) { f.fly(m, g, { ...hold, roll: f.levelWings(m, g, 0) }, i < 30 ? [0, 4, 0] : still, 1 / 60); if (i > 40) swing = Math.max(swing, Math.abs(g.slip) * 57.3); }
console.log(JSON.stringify({ pull, after, swing }));"""
    good = game(TRAINER, script)
    assert game(example("nose_heavy"), script)["pull"] < 0.8 * good["pull"]
    assert game(example("heavy_ends"), script)["after"] > good["after"] + 4
    assert game(example("small_fin"), script)["swing"] > 2 * good["swing"]
    assert game(example("tiny_fin"), script)["swing"] > 40
    assert game(example("tail_heavy"), script)["after"] > 15
    for name in ("nose_heavy", "heavy_ends", "small_fin", "tiny_fin", "tail_heavy"):
        assert json.loads(api.handle("fly", json.dumps(example(name))))["feel"], name
    assert not json.loads(api.handle("fly", json.dumps(TRAINER)))["feel"]


def test_the_game_spirals_the_same_way():
    """The game adds up the full motion by its own code. A 10 degree bank, hands off, for 6 seconds."""
    script = """const s = f.launch(m, 600); s.q = f.fromAngles(10 / 57.3, m.alpha, 0); for (let i = 0; i < 360; i++) f.fly(m, s, hold, still, 1 / 60);
console.log(JSON.stringify(Math.abs(f.angles(s.q).roll) * 57.3));"""
    bent = json.loads(json.dumps(example("trainer")))
    bent["wing"]["dihedral_deg"] = 8
    assert game(bent, script) < 10 < game(example("big_fin"), script)
    assert game(example("trainer"), script) < game(example("big_fin"), script)


def compared(*names):
    """The fixed tests of the Compare page, for each example."""
    trials = json.dumps((ROOT / "web/trials.js").as_uri())
    return [game(example(n), f"const {{ trials }} = await import({trials}); console.log(JSON.stringify(trials(m).numbers));") for n in names]


def test_the_comparison_shows_what_was_changed_and_nothing_else():
    good, fin, nose = compared("trainer", "small_fin", "nose_heavy")
    assert fin["swing"] > 2 * good["swing"]
    for same in ("pull", "run", "stall"):
        assert fin[same] == pytest.approx(good[same], rel=0.02), same
    assert nose["pull"] < 0.8 * good["pull"] and nose["bank"] == pytest.approx(good["bank"], rel=0.05)
    assert compared("trainer")[0] == good  # the same design gives the same numbers


def test_the_comparison_copes_with_designs_that_run_away():
    wild, spin = compared("tail_heavy", "tiny_fin")
    assert wild["after"] > 20 and spin["swing"] > 40


# --- Parts list ---

def listed(*parts, **more):
    raw = {k: v for k, v in TRAINER.items() if k not in ("mass_kg", "cg_x_m")} | more
    return raw | {"parts": [dict(zip(("name", "mass_kg", "x_m", "length_m"), p)) for p in parts]}


def test_parts_add_up_like_a_hand_calculation():
    d = spec.parse(listed(("Front", 1.0, -0.1, 0.0), ("Body", 0.6, 0.3, 1.2)))
    cg = (-0.1 + 0.18) / 1.6
    assert d["mass_kg"] == pytest.approx(1.6) and d["cg_x_m"] == pytest.approx(cg)
    assert d["pitch_inertia_kg_m2"] == pytest.approx((cg + 0.1) ** 2 + 0.6 * (0.3 - cg) ** 2 + 0.6 * 1.2 ** 2 / 12)


def test_a_parts_list_and_the_same_totals_agree():
    raw = example("parts_list")
    d = spec.parse(raw)
    typed = {k: v for k, v in raw.items() if k != "parts"} | {k: d[k] for k in ("mass_kg", "cg_x_m", "pitch_inertia_kg_m2")}
    a, b = referee.check(d), referee.check(spec.parse(typed))
    assert a["verdict"] == b["verdict"] and a["numbers"] == b["numbers"]


def test_a_parts_list_narrows_the_motion_check():
    raw = example("parts_list")
    d = spec.parse(raw)
    vague = {k: v for k, v in raw.items() if k != "parts"} | {k: d[k] for k in ("mass_kg", "cg_x_m")}
    width = lambda r: next(c["high"] - c["low"] for c in r["checks"] if c["key"] == "nose_speed")
    assert width(referee.check(d)) < 0.75 * width(referee.check(spec.parse(vague)))


def test_moving_the_part_as_told_fixes_the_balance():
    raw = example("parts_list")
    battery = next(p for p in raw["parts"] if p["name"] == "Battery")
    battery["x_m"] = 0.1
    b = referee.check(spec.parse(raw))["balance"]
    assert b["side"] == "behind"
    move = next(p["move_m"] for p in b["parts"] if p["name"] == "Battery")
    assert move < 0
    battery["x_m"] += move
    after = referee.check(spec.parse(raw))
    assert after["balance"]["side"] == "inside"
    assert next(c for c in after["checks"] if c["key"] == "stability")["words"] == "Pass"
    assert next(p for p in b["parts"] if p["name"] == "Receiver")["move_m"] is None  # far too light to do it
    assert next(p for p in b["parts"] if p["name"] == "Wing")["shape"]  # moving the wing is a new design


def test_parts_mistakes_are_explained():
    for raw, said in ((listed(("Battery", 0.4, 60.0)), "outside the accepted range"), (listed(("Battery", 0.4, 6.0)), "outside the aircraft"),
                      (listed(("All", 1.6, 0.09), mass_kg=1.6), "already sets 'mass_kg'"), (listed(("Battery", "heavy", 0.0)), "must be a number"),
                      (TRAINER | {"parts": "none"}, "must be a list")):
        with pytest.raises(spec.SpecError) as e:
            spec.parse(raw)
        assert any(said in p for p in e.value.problems), (said, e.value.problems)
    with pytest.raises(spec.SpecError) as e:
        spec.parse(listed(("Battery", None, 0.0)))
    assert "What does 'Battery' weigh" in e.value.questions[0]
    guessed = listed(("All", 1.6, 0.09, 1.0))
    guessed["parts"][0]["guess"] = True
    assert spec.parse(guessed)["assumed"] == ["parts"]
    assert spec.parse(TRAINER | {"parts": []})["mass_kg"] == TRAINER["mass_kg"]


# --- Guessed weights ---

def guessing(*names):
    raw = example("parts_list")
    for p in raw["parts"]:
        if p["name"] in names or not names:
            p["guess"] = True
    return raw


def test_guessed_weights_cover_an_aircraft_that_was_weighed_after_it_was_estimated():
    """E. Senelt's 56 kg drone (METU, 2010, table 3): kg estimated, kg weighed."""
    drone = {"Fuselage": (16.57, 14.14), "Left wing": (11.20, 10.86), "Right wing": (11.20, 10.97), "Engine": (11.40, 9.31),
             "Tail": (3.16, 2.93), "Tail boom": (1.20, 2.03), "Landing gear": (4.97, 5.96)}
    low, high = rules.GUESSED_PART
    missed = [name for name, (said, real) in drone.items() if not low <= real / said <= high]
    assert missed == ["Tail boom"]  # docs/LABELS.md says so
    parts = [{"name": k, "mass_kg": said, "x_m": 0.0, "length_m": 0.0, "guess": True} for k, (said, _) in drone.items()]
    kg = sum(p["mass_kg"] for p in parts)
    totals = [c["mass_kg"] for c in balance.guesses({"parts": parts, "mass_kg": kg, "cg_x_m": 0.0, "assumed": []}, 0.5)]
    assert min(totals) < sum(real for _, real in drone.values()) < max(totals)
    assert max(totals) / kg - 1 < 0.5 * (high - 1)  # separate errors partly cancel, as they did for the drone
    for real, said in ((2.75, 2.5), (2.3, 2.5), (4.05, 4.08), (7.2, 6.9), (56.20, 59.70)):  # whole small aircraft
        assert rules.GUESSED_MASS[0] < real / said < rules.GUESSED_MASS[1]


def test_guesses_combine_like_a_hand_calculation():
    raw = listed(("Front", 1.0, -0.2), ("Middle", 0.5, 0.1), ("Back", 0.2, 0.7))
    raw["parts"][0]["guess"] = raw["parts"][2]["guess"] = True
    d = spec.parse(raw)
    cases = balance.guesses(d, 0.25)
    assert max(c["mass_kg"] for c in cases) == pytest.approx(1.7 + math.hypot(0.4 * 1.0, 0.4 * 0.2))
    assert min(c["mass_kg"] for c in cases) == pytest.approx(1.7 - math.hypot(0.25 * 1.0, 0.25 * 0.2))
    # Balance furthest forward: front heavier, back lighter, shared out so that the two together are as likely as one alone.
    cg = (-0.2 + 0.05 + 0.14) / 1.7
    a, b = 0.4 * 1.0 * (cg + 0.2), 0.25 * 0.2 * (0.7 - cg)
    front, back = 1.0 + 0.4 * a / math.hypot(a, b), 0.2 - 0.05 * b / math.hypot(a, b)
    assert min(c["cg_x_m"] for c in cases) == pytest.approx((-0.2 * front + 0.05 + 0.7 * back) / (front + 0.5 + back))


def test_guessed_weights_widen_the_ranges_and_never_narrow_them():
    sure = referee.check(spec.parse(example("parts_list")))
    for names in (["Receiver"], ["Battery"], []):
        r = referee.check(spec.parse(guessing(*names)))
        for a, b in zip(sure["checks"], r["checks"]):
            assert b["low"] <= a["low"] and b["high"] >= a["high"] and a["best"] == b["best"], (names, a["key"])
        assert r["guess"]["if_exact"] == sure["words"] == "Pass"
        assert r["balance"]["side"] == ("inside" if names == ["Receiver"] else None)
    assert sure["guess"] is None and r["words"] == "Can't say"  # every weight guessed: too little is known
    assert r["next"]["fill"][0].startswith("Weigh this part first: Battery.") and "the label would be Pass" in r["guess"]["exact"]


def test_the_range_reaches_the_same_design_with_a_heavier_part():
    """The point of it: if the battery really is 40% heavier, the label for the guess already covered that."""
    r = referee.check(spec.parse(guessing("Battery")))
    for factor in rules.GUESSED_PART:
        real = example("parts_list")
        next(p for p in real["parts"] if p["name"] == "Battery")["mass_kg"] *= factor
        for a, b in zip(referee.check(spec.parse(real))["checks"], r["checks"]):
            assert b["low"] <= a["low"] + 1e-3 * abs(a["low"]) and b["high"] >= a["high"] - 1e-3 * abs(a["high"]), (factor, a["key"])


def test_a_guessed_total_or_balance_point_counts_too():
    sure, mass, place = (referee.check(design(assumed=a)) for a in ([], ["mass_kg"], ["cg_x_m"]))
    width = lambda r, key: next(c["high"] - c["low"] for c in r["checks"] if c["key"] == key)
    assert width(mass, "speed_ratio") > 1.3 * width(sure, "speed_ratio") and width(mass, "stability") == pytest.approx(width(sure, "stability"))
    assert width(place, "stability") == pytest.approx(width(sure, "stability") + 10, abs=0.1)  # 5% of the chord each way
    assert referee.check(design(assumed=["wing.airfoil"]))["guess"] is None
    text = report.render(place)
    assert place["guess"]["text"] in text and place["guess"]["exact"] in text and "The label is only as good" not in text


def test_a_whole_list_can_be_marked_as_guessed():
    d = spec.parse(example("parts_list") | {"assumed": ["parts"]})
    assert all(p["guess"] for p in d["parts"])
    assert referee.check(d)["checks"] == referee.check(spec.parse(guessing()))["checks"]


def test_a_stress_test_keeps_its_change_when_weights_are_guessed():
    d = spec.parse(guessing("Battery"))
    rows = dict(referee.stress(d))
    at = lambda title: rows[title]["guess"]["mass_kg"]
    assert at("20% heavier") == pytest.approx([1.2 * x for x in at("As designed")], rel=1e-3)


def test_analyze_says_when_the_weight_is_a_guess():
    d = spec.parse(guessing("Battery"))
    a = analysis.study(d, physics.analyse(d))
    assert a["weight_guessed"] and "the ranges here do not allow for that" in analysis.render(a)


# --- What to do next ---

def shift(d, words):
    """The change a piece of advice names, made to a design. One entry for every way the advice names."""
    chord = d["wing.root_chord_m"]
    known = {"less weight": {"mass_kg": 0.9 * d["mass_kg"]}, "more wing area": {k: 1.1 * d[k] for k in ("wing.root_chord_m", "wing.tip_chord_m")},
             "a faster cruise": {"cruise_speed_ms": 1.1 * d["cruise_speed_ms"]}, "balance point further forward": {"cg_x_m": d["cg_x_m"] - 0.05 * chord},
             "balance point further back": {"cg_x_m": d["cg_x_m"] + 0.05 * chord}, "a larger tail": {"tail.span_m": 1.15 * d["tail.span_m"]},
             "a smaller tail": {"tail.span_m": 0.85 * d["tail.span_m"]}, "more dihedral": {"wing.dihedral_deg": d["wing.dihedral_deg"] + 2},
             "a larger fin": {"fin.height_m": 1.2 * (d["fin.height_m"] or 0)}, "a smaller fin": {"fin.height_m": 0.8 * (d["fin.height_m"] or 0)},
             "heavy parts closer to the balance point": {"pitch_inertia_kg_m2": 0.7 * (d["pitch_inertia_kg_m2"] or 0)},
             "more thrust": {"thrust_n": 1.2 * (d["thrust_n"] or 0)}, "less body drag": {"extra_drag_area_m2": 0.8 * (d["extra_drag_area_m2"] or 0)}}
    return known[words]


@pytest.mark.parametrize("name", ["trainer", "parts_list", "heavy_ends", "two_kilo_drone", "big_fin"])
def test_every_change_the_advice_names_moves_the_number_the_right_way(name):
    d = spec.parse(example(name))
    if d["pitch_inertia_kg_m2"] is None:
        d["pitch_inertia_kg_m2"] = d["mass_kg"] * (rules.GYRATION[1] * d["length_m"] / 2) ** 2  # what the estimate uses
    before = {c["key"]: c["best"] for c in referee.measure(d)["checks"]}
    scale, seen = rules.scales(rules.DEFAULTS, None, d["wing.span_m"]), {}
    for key, best in before.items():
        zones = [{"from": a if math.isfinite(a) else None, "to": b if math.isfinite(b) else None, "label": label} for a, b, label in scale[key]]
        zone = next(z for z in zones if z["label"] == PASS)
        for low, high, way in ((-1e6, zone["from"], 1), (zone["to"], 1e6, -1)):  # failing below the pass zone, and above it
            text = None if low is None or high is None or key == "trim" else advice.changes({"key": key, "low": low, "best": best, "high": high, "scale": zones}, d, set())
            for words in re.split(r", or | or |, ", text) if text else []:
                change = shift(d, words)
                if "power.prop_diameter_in" in d and d["power.prop_diameter_in"] and "thrust_n" in change:
                    continue  # the motor sets the thrust
                if str(change) not in seen:
                    seen[str(change)] = {c["key"]: c["best"] for c in referee.measure(d | change)["checks"]}
                assert way * (seen[str(change)][key] - best) > 0, (key, words)
    assert len(seen) >= 9


def test_the_tail_angle_it_names_flies_level():
    d = design(tail__incidence_deg=12)
    r = referee.check(d)
    text = next(x for x in r["next"]["change"] if x.startswith("Level flight"))
    angle = float(re.search(r"to about (-?[\d.]+) degrees", text)[1])
    trim = next(c for c in referee.check(d | {"tail.incidence_deg": angle})["checks"] if c["key"] == "trim")
    assert abs(trim["best"]) < 0.5 and trim["verdict"] == PASS


def test_what_it_asks_for_narrows_the_range():
    full = spec.parse(example("parts_list"))
    width = lambda d, key: next(c["high"] - c["low"] for c in referee.measure(d)["checks"] if c["key"] == key)
    motor = {k: None for k in full if k.startswith("power.")}
    for gone, asked in ((motor, "motor"), ({"body_depth_m": None, "body_width_m": None, "fin.height_m": None, "fin.chord_m": None}, "body depth"),
                        ({"pitch_inertia_kg_m2": None}, "parts list")):
        less = full | gone
        found = {what: keys for what, keys in advice.missing(less, physics.analyse(less)).items() if asked in what}
        assert found, asked
        for keys in found.values():
            assert all(width(less, k) > width(full, k) for k in keys), (asked, keys)


def test_the_advice_is_short_when_there_is_nothing_to_say():
    sure = referee.check(spec.parse(example("parts_list")))
    assert sure["words"] == "Pass" and sure["next"] == {"fill": [], "change": [], "own": ""} and "What to do next" not in report.render(sure)
    outside = referee.check(design(cruise_speed_ms=99, mass_kg=1.0, altitude_m=0, wing__sweep_deg=40))
    assert outside["outside_model"] and outside["next"]["fill"] == []
    bare = design()
    bare.update({"length_m": None, "fin.height_m": None, "fin.chord_m": None, "thrust_n": None})
    text = " ".join(referee.check(bare)["next"]["fill"])
    assert all(x in text for x in ("the length", "the fin", "thrust check", "nothing here says it is safe sideways"))


def test_it_says_when_only_the_model_is_left():
    heavy = spec.parse(example("parts_list")) | {"cg_x_m": 0.12}
    r = referee.check(heavy)
    assert r["verdict"] != PASS and r["next"]["fill"] == [] and "model's own error" in r["next"]["own"] and r["next"]["change"]


# --- Bringing in a design from a chat ---

def test_the_prompt_for_a_chat_names_only_real_fields_and_every_needed_one():
    text = (ROOT / "web/request.txt").read_text()
    shape = json.loads(text[text.index("{\n"):text.index("\n}\n") + 2].replace("NUMBER", "1"))
    known = set(spec.REQUIRED) | set(spec.REQUIRED_TEXT) | set(spec.OPTIONAL) | set(spec.NO_DEFAULT) | spec.TEXT | {"assumed", "parts"}
    asked = set(spec._flatten(shape))
    assert asked <= known and set(shape["parts"][0]) == {"name", "mass_kg", "x_m", "length_m", "guess"}
    named = {k for k in known if k in asked or f'"{k}"' in text}
    # Left out on purpose: the user's own limits, notes, and two values a chat would only be guessing at.
    assert {k for k in known - named if not k.startswith("requirements.")} == {"notes", "pitch_inertia_kg_m2", "power.motor_max_a"}
    page = {f["key"] for g in json.loads((ROOT / "web/fields.json").read_text()) for f in g["fields"]}
    assert asked - page <= {"name", "parts", "assumed"}  # everything a chat fills in can be seen and changed


def test_the_page_finds_a_design_in_a_chats_answer():
    if not shutil.which("node"):
        pytest.skip("Node.js is not installed")
    plain = json.dumps(example("parts_list"), indent=2)
    answers = {"plain": plain, "in a message": f"Here {{it}} is, a \"trainer\":\n```json\n{plain}\n```\nI guessed {{two}} weights.", "curly quotes": plain.replace('"', "\u201d"),
               "comma and note": plain[:-2] + ", // the end\n}", "cut short": plain[:300], "no design": "It looks {} good.",
               "another block": '{"steps": ["build", "fly"]}', "the prompt itself": (ROOT / "web/request.txt").read_text()}
    code = (f"import {{ findDesign }} from {json.dumps((ROOT / 'web/paste.js').as_uri())};\nconst all = {json.dumps(answers)};\n"
            "console.log(JSON.stringify(Object.fromEntries(Object.entries(all).map(([k, t]) => [k, findDesign(t, (x) => x)]))));")
    out = json.loads(subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, check=True, timeout=60).stdout)
    for name in ("plain", "in a message", "curly quotes", "comma and note"):
        assert out[name] == example("parts_list"), name
    assert [k for k, v in out.items() if v is None] == ["cut short", "no design", "another block", "the prompt itself"]


def test_unknown_fields_are_named_one_by_one():
    """The page takes the names out of these sentences for its button that leaves them out."""
    raw = example("parts_list") | {"colour": "red", "assumed": ["wing.airfoil", "battery"]}
    raw["parts"][0]["material"] = "foam"
    problems = json.loads(api.handle("check", json.dumps(raw)))["problems"]
    assert len(problems) == 3
    assert any(re.match(r"Unknown field 'colour'\.", p) for p in problems) and any(p.startswith("Unknown field 'battery' in 'assumed'") for p in problems)
    assert any(re.fullmatch(r"Part '.*' has an unknown field 'material'\.", p) for p in problems)


# --- Analyze ---

def studied(**change):
    d = spec.parse(TRAINER) | change
    return analysis.study(d, physics.analyse(d)), d


def lifting_line(aspect, taper, slope, terms=40):
    """Prandtl's lifting line for an untwisted wing: local lift coefficient / its mean, at 40 places on the half span."""
    t = (np.arange(terms) + 0.5) * math.pi / 2 / terms
    n = 2 * np.arange(terms) + 1
    chord = (1 - (1 - taper) * np.cos(t)) * 2 / (aspect * (1 + taper))  # with a span of 1
    mu = chord * slope / 4
    a = np.linalg.solve(np.sin(np.outer(t, n)) * (n * mu[:, None] + np.sin(t)[:, None]), mu * np.sin(t))
    local = 4 * (np.sin(np.outer(t, n)) @ a) / chord
    return np.cos(t)[::-1], (local / (math.pi * aspect * a[0]))[::-1]


@pytest.mark.parametrize("taper", [1.0, 0.4])
def test_lift_spreads_along_the_wing_like_the_lifting_line(taper):
    root = 2 * 0.24 / (1 + taper)
    d = spec.parse(TRAINER) | {"wing.root_chord_m": root, "wing.tip_chord_m": root * taper, "wing.dihedral_deg": 0.0}
    where, low = physics.strips(d, 0, 0)
    ours = physics.strips(d, 5, 0)[1] - low  # the change with angle, so the airfoil's camber drops out
    chord = root * (1 - (1 - taper) * where)
    area = chord * np.diff((1 - np.cos(np.linspace(0, np.pi, len(where) + 1))) / 2)
    mean = (ours * area).sum() / area.sum()
    theory = np.interp(where, *lifting_line(1.8 / 0.24, taper, 2 * math.pi))
    inboard = where < 0.8  # nearer the tip the two methods part: a single lifting line gives more lift there
    assert ours[inboard] / mean == pytest.approx(theory[inboard], rel=0.05)


def test_the_stall_starts_where_textbooks_say():
    straight = studied(**{"wing.root_chord_m": 0.24, "wing.tip_chord_m": 0.24})[0]["map"]
    pointed = {"wing.root_chord_m": 0.36, "wing.tip_chord_m": 0.12}
    tapered, twisted = studied(**pointed)[0]["map"], studied(**pointed, **{"wing.washout_deg": 4.0})[0]["map"]
    assert straight["start"] < 0.3 < 0.5 < tapered["start"]
    assert twisted["start"] < tapered["start"] and twisted["outer_left_pct"] > tapered["outer_left_pct"] + 3
    assert straight["outer_left_pct"] > 15


def test_the_analysis_agrees_with_the_checker_at_cruise():
    for name in ("trainer", "two_kilo_drone", "parts_list"):
        d = spec.parse(example(name))
        n = physics.analyse(d)
        a = analysis.study(d, n)
        i = a["speed"].index(d["cruise_speed_ms"])
        assert a["drag"][1][i] == pytest.approx(n["drag_n"], rel=0.015)
        check = next((c for c in referee.check(d)["checks"] if c["key"] == "thrust"), None)
        if check and check["low"]:
            push = power.available(d, d["cruise_speed_ms"], n["air_density_kg_m3"]) if d["power.motor_kv"] else (d["thrust_n"],) * 3
            assert [push[0] / a["drag"][2][i], push[2] / a["drag"][0][i]] == pytest.approx([check["low"], check["high"]], rel=0.03)


def test_drag_parts_follow_the_hand_calculation():
    """Body drag is dynamic pressure x drag area. Drag from lift is CL^2 / (pi x aspect ratio x e), where e is a little under 1."""
    a, d = studied()
    n = physics.analyse(d)
    for i in (5, 20, 40, 60):
        q = 0.5 * n["air_density_kg_m3"] * a["speed"][i] ** 2
        assert a["parts"]["body"][i] == pytest.approx(q * d["extra_drag_area_m2"])
        assert a["lift"][i] == pytest.approx(d["mass_kg"] * physics.G / q / n["wing_area_m2"])
        assert a["power"][1][i] == pytest.approx(a["drag"][1][i] * a["speed"][i])
    i = 10  # slow, where drag from lift is the biggest part
    e = a["lift"][i] ** 2 / (math.pi * n["aspect_ratio"]) / (a["parts"]["lift"][i] / (0.5 * n["air_density_kg_m3"] * a["speed"][i] ** 2 * n["wing_area_m2"]))
    assert 0.85 < e < 1.02
    assert a["glide"]["drag"] <= min(a["drag"][1]) * 1.0001
    assert a["glide"]["ratio"][1] == pytest.approx(d["mass_kg"] * physics.G / a["glide"]["drag"])
    assert a["glide"]["ratio"][0] < a["glide"]["ratio"][1] < a["glide"]["ratio"][2]
    assert a["longest"]["speed"] < a["glide"]["speed"]  # least power is always slower than least drag


def test_the_tunnel_table_matches_the_validation_page():
    rows = [[c.strip() for c in r.split("|")[1:7]] for r in (ROOT / "docs/VALIDATION.md").read_text().split("## Each airfoil")[1].splitlines() if r.startswith("| ")][1:]
    read = lambda c: None if c == "-" else int(c.rstrip("%"))
    as_pct = lambda x: x and round(100 * (x - 1))
    assert {r[0]: (read(r[1]), read(r[2])) for r in rows if r[3] != "-"} == {n: (as_pct(b[1]), as_pct(a[1])) for n, (b, a, _) in tunnel.LIFT.items()}
    assert {r[0]: (read(r[4]), read(r[5])) for r in rows if r[4] != "-"} == tunnel.DRAG
    assert analysis.tunnel("clarky", 2e5, 1e5) == {"lift_pct": as_pct(tunnel.LIFT["clarky"][1][1]), "drag_pct": tunnel.DRAG["clarky"][0]}
    assert analysis.tunnel("s7055", 2e5, 1e5)["drag_pct"] is None and analysis.tunnel("naca4412", 2e5, 2e5) is None


def test_the_stall_map_reaches_its_limit_at_the_stall_speed():
    for changes in ({}, {"wing.root_chord_m": 0.36, "wing.tip_chord_m": 0.12}):
        assert max(studied(**changes)[0]["map"]["used"][0]) == pytest.approx(1.0, abs=0.01)


def test_analyze_on_the_page_and_the_command_line():
    page = json.loads(api.handle("analyze", json.dumps(TRAINER)))
    assert page["ok"] and page["analysis"] == json.loads(run("analyze", "examples/trainer.json", "--json").stdout)
    assert "Farthest glide" in run("analyze", "examples/trainer.json").stdout
    stalled = json.loads(api.handle("analyze", json.dumps(TRAINER | {"mass_kg": 40})))
    assert not stalled["ok"] and "past its stall" in stalled["problems"][0]


# --- Motor, propeller and battery ---

MOTOR = {"prop_diameter_in": 10, "prop_pitch_in": 5.5, "prop_make": "apc", "motor_kv": 900, "motor_resistance_ohm": 0.082,
         "motor_no_load_a": 1.2, "battery_cells": 4, "battery_mah": 3300}


def powered(**change):
    return {k: v for k, v in TRAINER.items() if k != "thrust_n"} | {"power": MOTOR | change}


@pytest.mark.parametrize("size, pitch, volts, amps, grams", [
    (10, 5.5, 14.79, 29.81, 1976), (11, 5.5, 14.72, 34.23, 2216), (12, 6, 11.05, 27.02, 1720), (13, 6.5, 10.96, 32.64, 1953)])
def test_full_throttle_matches_the_motor_makers_test_stand(size, pitch, volts, amps, grams):
    """T-Motor AT2814 KV900 with APC propellers, 100% throttle. The model was not tuned to these."""
    drive = power.Drive(spec.parse(powered(prop_diameter_in=size, prop_pitch_in=pitch)), 1.2)
    thrust, current, _ = (float(x[0]) for x in drive.full(0.0, volts=volts, battery=False))
    assert thrust / physics.G * 1000 == pytest.approx(grams, rel=0.07)
    assert 0.95 < current / amps < 1.25  # errs towards more current


def test_the_propeller_formula_behaves():
    j = np.linspace(0, 0.6, 61)
    ct, cp = power.coefficients(j, 0.6)
    assert (np.diff(ct) < 0).all() and (cp > 0).all()
    efficiency = j * ct / cp
    assert 0.6 < efficiency.max() < 0.75  # wind tunnel values for a 10x6 are 0.63 to 0.72
    ideal = 2 / (1 + np.sqrt(1 + 8 * ct[1:] / (math.pi * j[1:] ** 2)))  # no propeller can beat momentum theory
    assert (efficiency[1:] < ideal).all()


def test_holding_thrust_adds_up():
    drive = power.Drive(spec.parse(powered()), 1.225)
    watts, amps, throttle, turns = (float(x) for x in drive.cruise(15.0, 3.0))
    thrust, torque = drive.prop(15.0, turns)
    assert thrust == pytest.approx(3.0, rel=1e-6)
    shaft = float(torque) * 2 * math.pi * turns
    volts = turns * 60 / 900 + amps * 0.082
    assert volts * amps == pytest.approx(shaft + amps ** 2 * 0.082 + 1.2 * turns * 60 / 900, rel=1e-6)  # shaft + heat + idle
    assert 3.0 * 15 < shaft < volts * amps < watts and 0 < throttle < 1


def test_flight_time_is_charge_over_power():
    d = spec.parse(powered())
    t = analysis.study(d, physics.analyse(d))["motor"]
    c = t["cruise"]
    assert c["minutes"][1] == pytest.approx(60 * 0.8 * 3.3 * 14.8 / c["watts"])
    assert c["km"][1] == pytest.approx(c["minutes"][1] * 60 * d["cruise_speed_ms"] / 1000)
    assert c["minutes"][0] < c["minutes"][1] < c["minutes"][2] and t["top_speed"][0] < t["top_speed"][1] < t["top_speed"][2]
    assert t["longest"]["value"][1] >= c["minutes"][1] and t["farthest"]["value"][1] >= c["km"][1]
    n = physics.analyse(d)
    assert t["longest"]["speed"] >= 1.3 * n["stall_speed_ms"] - 0.2  # never recommends flying close to the stall
    bigger = spec.parse(powered(battery_mah=6600))
    assert analysis.study(bigger, n)["motor"]["cruise"]["minutes"][1] == pytest.approx(2 * c["minutes"][1], rel=0.03)


def test_the_thrust_check_uses_the_motor():
    thrust = lambda raw: next(c for c in referee.check(spec.parse(raw))["checks"] if c["key"] == "thrust")
    apc, other = thrust(powered()), thrust(powered(prop_make="other"))
    assert apc["words"] == "Pass" and apc["best"] == other["best"]
    assert other["high"] - other["low"] > 1.5 * (apc["high"] - apc["low"])
    assert thrust(powered(battery_cells=1))["verdict"] != PASS


def test_motor_mistakes_are_explained():
    for raw, said in ((powered() | {"thrust_n": 10}, "already set the thrust"), (powered(prop_diameter_in=20, prop_pitch_in=10), "outside what the propeller formula covers"),
                      (powered(prop_diameter_in=7, prop_pitch_in=10), "swapped"), (powered(prop_make="graupner"), "apc or other"), (powered(battery_cells=3.5), "whole number")):
        with pytest.raises(spec.SpecError) as e:
            spec.parse(raw)
        assert any(said in p for p in e.value.problems), (said, e.value.problems)
    with pytest.raises(spec.SpecError) as e:
        spec.parse({**TRAINER, "thrust_n": None, "power": {"motor_kv": 900}})
    assert len(e.value.questions) == 6
    hot = spec.parse(powered(motor_max_a=20))
    assert analysis.study(hot, physics.analyse(hot))["motor"]["still"]["too_much"]


def test_the_game_flies_with_the_motor():
    model = json.loads(api.handle("fly", json.dumps(powered())))["model"]
    assert "thrust at different speeds" not in model["guesses"] and model["thrust_curve"][0][1] > model["thrust"]
    assert game(powered(), HANDS_OFF)["worst"] < 0.35


import build_site  # noqa: E402


def test_the_site_links_each_package_to_its_own_licence():
    """CasADi's package lists other people's licences first, and once the page's LGPL link opened one of those."""
    own, others = build_site.licence_paths([
        "casadi/__init__.py", "casadi/include/licenses/FMI-Standard-2.0.2/LICENSE.txt", "numpy/dragon4_LICENSE.txt",
        "scipy/COPYING_QHULL.txt", "numpy/license.py", "casadi-3.7.2.dist-info/licenses/LICENSE.txt"])
    assert own == "casadi-3.7.2.dist-info/licenses/LICENSE.txt"
    assert others == ["casadi/include/licenses/FMI-Standard-2.0.2/LICENSE.txt", "numpy/dragon4_LICENSE.txt", "scipy/COPYING_QHULL.txt"]
    assert build_site.licence_paths(["thing/licences/part/LICENSE"])[0] is None  # a part's licence is not the package's


def test_the_licence_texts_match_the_pyodide_version():
    texts, page = ROOT / "web" / "licences", (ROOT / "web" / "licences.html").read_text()
    linked = {name.replace("%PYODIDE%", build_site.PYODIDE) for name in re.findall(r'href="licences/([^"]+)"', page)}
    from_build = {"Aeronaut.txt", "casadi-LICENSE.txt"}
    assert {re.sub(r"Python-[\d.]+\.txt", "Python-%PYTHON%.txt", p.name) for p in texts.iterdir()} == linked - from_build
