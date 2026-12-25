import copy
import json
import math
import pathlib
import subprocess
import sys

import numpy as np
import pytest

from aeronot import api, physics, referee, report, rules, spec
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
    assert abs(hand - n["neutral_point_x_m"]) < 0.05 * c


def test_neutral_point_matches_a_published_aircraft():
    """A research UAV that flew. Its authors give 0.132 m and 0.127 m (arXiv 2511.18764, Eq. S29 and Table S6).
    They used another vortex lattice code (AVL), so this checks our set-up, not the method itself."""
    d = spec.parse(RESEARCH_DRONE)
    n = physics.analyse(d)
    assert abs(n["neutral_point_x_m"] - 0.13) < 0.01
    assert abs(n["alpha_cruise_deg"]) < 1 and abs(n["tail_trim_deg"]) < 1.5  # designed to cruise level


def test_solution_really_is_level_and_balanced():
    d = design()
    n = physics.analyse(d)
    cl, cm, _ = physics.lattice(d, n["alpha_cruise_deg"], n["tail_trim_deg"])
    assert abs(cl / n["cl_cruise"] - 1) < 0.03 and abs(cm) < 0.01


# --- The error ranges ---

@pytest.mark.parametrize("measured,used", [("max_lift", rules.AIRFOIL_LIFT), ("friction_drag", rules.AIRFOIL_DRAG)])
def test_ranges_cover_what_was_measured(measured, used):
    found = json.loads((ROOT / "docs/validation.json").read_text())["measured_over_model"][measured]
    for side in ("below", "above"):
        low, high = used[side]
        assert low <= found[side]["low"] and high >= found[side]["high"]


def test_lift_range_covers_nasa_stall_too():
    """An airfoil test that was not used to set the range."""
    t = ladson()
    measured = t[t[:, 0] < 17.5][:, 1].max()
    low, high = rules.AIRFOIL_LIFT["above"]
    assert low <= measured / physics.clmax_2d("naca0012", 6e6) <= high


def test_ranges_widen_smoothly_for_small_slow_wings():
    widths = [high - low for low, high in (rules.max_lift_band(re) for re in range(80_000, 300_000, 5_000))]
    assert widths == sorted(widths, reverse=True) and widths[0] > 1.5 * widths[-1]
    assert max(a - b for a, b in zip(widths, widths[1:])) < 0.05


def test_drag_parts_add_up():
    n = physics.analyse(design())
    assert abs(n["drag_induced_n"] + n["drag_friction_n"] + n["drag_body_n"] - n["drag_n"]) < 1e-9


# --- The verdict rules ---

SCALES = rules.scales(rules.DEFAULTS, 8.0)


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
    d = spec.parse(RESEARCH_DRONE)
    assert referee.check(d)["words"] == "Possibly dynamic"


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
    assert set(fields) == set(spec.REQUIRED) | set(spec.REQUIRED_TEXT) | set(spec.OPTIONAL) | set(spec.NO_DEFAULT) | {"tail.airfoil"}
    for k, (_, _, default) in spec.OPTIONAL.items():
        assert fields[k]["default"] == default
    for k, default in rules.DEFAULTS.items():
        assert fields["requirements." + k]["default"] == default


def test_page_uses_the_pinned_solver_versions():
    pins = set((ROOT / "requirements.txt").read_text().split())
    for line in (ROOT / "requirements-web.txt").read_text().splitlines():
        if line.startswith(("aerosandbox", "neuralfoil")):
            assert line.split()[0] in pins
