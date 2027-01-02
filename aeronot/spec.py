"""Read and check a design file. Nothing is ever filled in silently."""
import json
import math

from . import balance, power

NUM = (int, float)
# path: (min, max, question to ask the user if it is missing)
REQUIRED = {
    "mass_kg": (0.05, 150, "What is the all-up mass in kg, including battery and payload?"),
    "cruise_speed_ms": (3, 100, "What is the cruise speed in m/s?"),
    "cg_x_m": (-5, 10, "How far behind the wing root's front edge is the centre of gravity, in metres?"),
    "wing.span_m": (0.2, 20, "What is the wingspan, tip to tip, in metres?"),
    "wing.root_chord_m": (0.03, 5, "What is the wing chord (front to back) at the root, in metres?"),
    "wing.tip_chord_m": (0.02, 5, "What is the wing chord at the tip, in metres?"),
    "tail.span_m": (0.05, 10, "What is the horizontal tail span in metres?"),
    "tail.chord_m": (0.02, 3, "What is the horizontal tail chord in metres?"),
    "tail.x_m": (0.05, 20, "How far behind the wing root's front edge is the tail's front edge, in metres?"),
}
REQUIRED_TEXT = {"wing.airfoil": "Which airfoil does the wing use (for example naca2412 or clarky)?"}
OPTIONAL = {  # path: (min, max, default). These defaults are listed in every report.
    "altitude_m": (-400, 5000, 0.0),
    "wing.sweep_deg": (-45, 60, 0.0),
    "wing.dihedral_deg": (-10, 20, 0.0),
    "wing.incidence_deg": (-5, 10, 0.0),
    "wing.washout_deg": (-5, 10, 0.0),
    "tail.z_m": (-3, 3, 0.0),
    "tail.incidence_deg": (-15, 15, 0.0),
}
NO_DEFAULT = {  # optional; the related check changes or is skipped when absent
    "thrust_n": (0.01, 5000),
    "extra_drag_area_m2": (0, 5),
    "length_m": (0.1, 20),
    "pitch_inertia_kg_m2": (1e-5, 500),
    "body_depth_m": (0.005, 4),
    "body_width_m": (0.005, 4),
    "fin.height_m": (0, 5),  # 0 means there is no fin
    "fin.chord_m": (0.02, 3),
    "fin.x_m": (0.05, 20),
    "power.prop_diameter_in": (2, 40),
    "power.prop_pitch_in": (1, 40),
    "power.motor_kv": (50, 6000),
    "power.motor_resistance_ohm": (0.001, 5),
    "power.motor_no_load_a": (0, 20),
    "power.motor_max_a": (1, 400),
    "power.battery_cells": (1, 14),
    "power.battery_mah": (50, 60000),
    "power.motors": (1, 8),
    "power.prop_x_m": (-10, 20),
    "requirements.max_stall_speed_ms": (1, 60),
    "requirements.speed_ratio_min": (1, 5),
    "requirements.static_margin_min_pct": (0, 50),
    "requirements.static_margin_max_pct": (1, 100),
    "requirements.gust_ms": (0, 20),
    "requirements.thrust_ratio_min": (1, 10),
}
POWER = {  # give one of these and the rest are needed too
    "power.prop_diameter_in": "What is the propeller's diameter, in inches? It is the first number printed on it (10 in 10x6).",
    "power.prop_pitch_in": "What is the propeller's pitch, in inches? It is the second number printed on it (6 in 10x6).",
    "power.motor_kv": "What is the motor's Kv (turns per minute per volt)?",
    "power.motor_resistance_ohm": "What is the motor's internal resistance, in ohms? Its data sheet gives it, often in milliohms: 82 milliohm is 0.082.",
    "power.motor_no_load_a": "What is the motor's no-load (idle) current, in amps? Its data sheet gives it.",
    "power.battery_cells": "How many cells does the battery have in series (4 for a 4S)?",
    "power.battery_mah": "What is the battery's capacity, in mAh?",
}
TEXT = {"name", "notes", "power.prop_make", "wing.airfoil", "wing.position", "tail.airfoil"}
POSITIONS = ("high", "middle", "low")


FROM_PARTS = ("mass_kg", "cg_x_m")  # worked out from the parts list when there is one


class SpecError(Exception):
    """problems: things that are wrong. questions: things to ask the user."""
    def __init__(self, problems, questions):
        self.problems, self.questions = problems, questions
        super().__init__("; ".join(problems + questions))


def _flatten(d, prefix=""):
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out.update(_flatten(v, prefix + k + "."))
        else:
            out[prefix + k] = v
    return out


def read_parts(raw, problems, questions):
    """The parts list, checked. A part is a name, a mass, and where its middle is."""
    if not isinstance(raw, list) or len(raw) > balance.MAX_PARTS or any(not isinstance(p, dict) for p in raw):
        problems.append(f"'parts' must be a list of up to {balance.MAX_PARTS} parts, each with a name, mass_kg and x_m.")
        return []
    out = []
    for i, p in enumerate(raw, 1):
        name = p["name"].strip()[:60] if isinstance(p.get("name"), str) and p["name"].strip() else f"Part {i}"
        for k in p:
            if k not in ("name", "mass_kg", "x_m", "length_m", "guess"):
                problems.append(f"Part '{name}' has an unknown field '{k}'.")
        row = {"name": name, "length_m": 0.0, "guess": p.get("guess") is True}
        for k, lo, hi, ask in (("mass_kg", 0.0001, 150, f"What does '{name}' weigh, in kg?"),
                               ("x_m", -20, 20, f"How far behind the wing root's front edge is the middle of '{name}', in metres? Negative is ahead of it."),
                               ("length_m", 0, 20, None)):
            v = p.get(k)
            if v is None:
                if ask:
                    questions.append(f"parts: {ask}")
            elif isinstance(v, bool) or not isinstance(v, NUM) or not math.isfinite(v):
                problems.append(f"Part '{name}': '{k}' must be a number.")
            elif not lo <= v <= hi:
                problems.append(f"Part '{name}': '{k}' is {v}, outside the accepted range {lo} to {hi}. Check the units.")
            else:
                row[k] = float(v)
        out.append(row)
    return out


def load(path):
    with open(path, encoding="utf-8") as f:
        try:
            raw = json.load(f)
        except json.JSONDecodeError as e:
            raise SpecError([f"The design file is not valid JSON: line {e.lineno}, {e.msg}."], [])
    return parse(raw)


def parse(raw):
    """Return a flat, complete design dict, or raise SpecError listing every problem."""
    if not isinstance(raw, dict):
        raise SpecError(["The design file must be a JSON object."], [])
    flat = _flatten(raw)
    problems, questions, out, defaults = [], [], {}, []
    known = set(REQUIRED) | set(REQUIRED_TEXT) | set(OPTIONAL) | set(NO_DEFAULT) | TEXT | {"assumed", "parts"}
    for k in flat:
        if k not in known:
            problems.append(f"Unknown field '{k}'. Check the spelling against docs/SPEC.md.")

    def number(k, lo, hi):
        v = flat[k]
        if isinstance(v, bool) or not isinstance(v, NUM) or not math.isfinite(v):
            problems.append(f"'{k}' must be a number.")
        elif not lo <= v <= hi:
            problems.append(f"'{k}' is {v}, outside the accepted range {lo} to {hi}. Check the units.")
        else:
            out[k] = float(v)

    listed = flat.get("parts") not in (None, [])
    if listed:
        parts = read_parts(flat["parts"], problems, questions)
        for k in FROM_PARTS:
            if flat.get(k) is not None:
                problems.append(f"The parts list already sets '{k}'. Remove one of the two, so they cannot disagree.")
    for k, (lo, hi, q) in REQUIRED.items():
        if listed and k in FROM_PARTS:
            continue
        if flat.get(k) is None:
            questions.append(f"{k}: {q}")
        else:
            number(k, lo, hi)
    for k, q in REQUIRED_TEXT.items():
        if not flat.get(k):
            questions.append(f"{k}: {q}")
    for k, (lo, hi, default) in OPTIONAL.items():
        if flat.get(k) is None:
            out[k] = default
            defaults.append(k)
        else:
            number(k, lo, hi)
    for k, (lo, hi) in NO_DEFAULT.items():
        if flat.get(k) is None:
            out[k] = None
        else:
            number(k, lo, hi)
    if any(flat.get(k) is not None for k in ("fin.height_m", "fin.chord_m", "fin.x_m")):
        if flat.get("fin.height_m") is None:
            questions.append("fin.height_m: How tall is the vertical tail (fin and rudder), in metres? Use 0 if there is none.")
        elif flat.get("fin.chord_m") is None and flat["fin.height_m"] != 0:
            questions.append("fin.chord_m: What is the average chord (front to back) of the fin and rudder together, in metres?")
        # The body works against the fin about as strongly as the fin works, so guessing it would settle nothing.
        if flat.get("body_depth_m") is None:
            questions.append("body_depth_m: How deep is the body at its tallest part, without wing or fin, in metres? It works against the fin.")
        if flat.get("length_m") is None:
            questions.append("length_m: How long is the whole aircraft, nose to tail, in metres?")
        if flat.get("fin.x_m") is None and out.get("fin.height_m"):
            out["fin.x_m"] = out.get("tail.x_m")
            defaults.append("fin.x_m")
    if any(k.startswith("power.") and flat.get(k) is not None for k in flat):
        questions += [f"{k}: {q}" for k, q in POWER.items() if flat.get(k) is None]
        if flat.get("thrust_n") is not None:
            problems.append("The motor, propeller and battery already set the thrust. Remove 'thrust_n' or the 'power' block, so they cannot disagree.")
        if flat.get("power.motors") is None:
            out["power.motors"] = 1.0
            defaults.append("power.motors")
        make = str(flat.get("power.prop_make") or "other").strip().lower()
        if make not in ("apc", "other"):
            problems.append("'power.prop_make' must be apc or other.")
        out["power.prop_make"] = make
        if flat.get("power.prop_make") is None:
            defaults.append("power.prop_make")
        for k in ("power.motors", "power.battery_cells"):
            if out.get(k) and out[k] % 1:
                problems.append(f"'{k}' must be a whole number.")
        if not problems and not questions:
            problems += power.limits(out)[0]
    for k in TEXT:
        if flat.get(k) is not None and not isinstance(flat[k], str):
            problems.append(f"'{k}' must be text.")
    place = str(flat.get("wing.position") or "").strip().lower()
    if place and place not in POSITIONS:
        problems.append("'wing.position' must be high, middle or low: where the wing sits on the body.")
    out["wing.position"] = place or None
    out["name"] = str(flat.get("name") or "unnamed design")
    out["wing.airfoil"] = "".join(str(flat.get("wing.airfoil") or "").split()).lower()  # "Clark Y" and "clarky" are one airfoil
    out["tail.airfoil"] = "".join(str(flat.get("tail.airfoil") or "naca0012").split()).lower()
    if not flat.get("tail.airfoil"):
        defaults.append("tail.airfoil")
    assumed = flat.get("assumed") or []
    if not isinstance(assumed, list) or any(not isinstance(a, str) for a in assumed):
        problems.append("'assumed' must be a list of field names that were guessed, for example [\"cg_x_m\"].")
        assumed = []
    for a in assumed:
        if a not in known:
            problems.append(f"Unknown field '{a}' in 'assumed', the list of fields that were guessed.")
    if listed and not problems and not questions:
        kg, out["cg_x_m"], inertia = balance.add_up(parts)
        out["mass_kg"], out["parts"] = kg, parts
        lo, hi, _ = REQUIRED["mass_kg"]
        if not lo <= kg <= hi:
            problems.append(f"The parts add up to {kg:g} kg, outside the accepted range {lo} to {hi}. Check the units.")
        if out["pitch_inertia_kg_m2"] is None and inertia > 0:
            out["pitch_inertia_kg_m2"], out["inertia_from_parts"] = inertia, True
        if any(p["guess"] for p in parts) and "parts" not in assumed:
            assumed = [*assumed, "parts"]
        elif "parts" in assumed and not any(p["guess"] for p in parts):  # the list as a whole is a guess
            for p in parts:
                p["guess"] = True
        end, start = max(out["tail.x_m"] + out["tail.chord_m"], (out["fin.x_m"] or 0) + (out["fin.chord_m"] or 0)), None
        if out["length_m"]:
            start = end - out["length_m"]
        slack = 0.05 * (out["length_m"] or end)
        for p in parts:
            if p["x_m"] > end + slack or (start is not None and p["x_m"] < start - slack):
                problems.append(f"Part '{p['name']}' sits at {p['x_m']:g} m, outside the aircraft"
                                + (f" ({start:.3g} to {end:.3g} m)" if start is not None else f" (the tail ends at {end:.3g} m)")
                                + ". Positions are in metres behind the wing root's front edge, and negative ahead of it.")
    if not problems and not questions:
        if out["wing.tip_chord_m"] > out["wing.root_chord_m"]:
            problems.append("The wing tip chord is larger than the root chord. v0.1 does not cover that.")
        if out["tail.x_m"] < out["wing.root_chord_m"]:
            problems.append("The tail starts ahead of the wing's back edge. v0.1 only covers a tail behind the wing.")
        low, high = (out["requirements.static_margin_" + k] for k in ("min_pct", "max_pct"))
        if (low if low is not None else 5) >= (high if high is not None else 30):
            problems.append("The least static margin must be smaller than the most static margin.")
        if out["fin.height_m"] and out["fin.x_m"] < out["wing.root_chord_m"]:
            problems.append("The fin starts ahead of the wing's back edge. Only a fin behind the wing is covered.")
        if out["length_m"] and out["body_depth_m"] and out["body_depth_m"] > out["length_m"] / 2:
            problems.append(f"'body_depth_m' is {out['body_depth_m']:g} m, more than half the aircraft's length. Check the units.")
        end = out["tail.x_m"] + out["tail.chord_m"]
        if not -end <= out["cg_x_m"] <= end:
            problems.append(f"'cg_x_m' is {out['cg_x_m']:g} m, which is outside the aircraft (the tail ends at "
                            f"{end:g} m). This field is in metres: check the units.")
        if out["length_m"] is not None and out["length_m"] < out["tail.x_m"]:
            problems.append(f"'length_m' is {out['length_m']:g} m, shorter than the distance from wing to tail "
                            f"({out['tail.x_m']:g} m). It is the whole aircraft, nose to tail.")
    if problems or questions:
        raise SpecError(problems, questions)
    out["assumed"], out["defaults"] = sorted(assumed), sorted(defaults)
    return out
