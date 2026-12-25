"""Read and check a design file. Nothing is ever filled in silently."""
import json
import math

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
    "fin.height_m": (0, 5),  # 0 means there is no fin
    "fin.chord_m": (0.02, 3),
    "fin.x_m": (0.05, 20),
    "requirements.max_stall_speed_ms": (1, 60),
    "requirements.speed_ratio_min": (1, 5),
    "requirements.static_margin_min_pct": (0, 50),
    "requirements.static_margin_max_pct": (1, 100),
    "requirements.gust_ms": (0, 20),
    "requirements.thrust_ratio_min": (1, 10),
}
TEXT = {"name", "notes", "wing.airfoil", "tail.airfoil"}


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
    known = set(REQUIRED) | set(REQUIRED_TEXT) | set(OPTIONAL) | set(NO_DEFAULT) | TEXT | {"assumed"}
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

    for k, (lo, hi, q) in REQUIRED.items():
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
    for k in TEXT:
        if flat.get(k) is not None and not isinstance(flat[k], str):
            problems.append(f"'{k}' must be text.")
    out["name"] = str(flat.get("name") or "unnamed design")
    out["wing.airfoil"] = str(flat.get("wing.airfoil") or "").strip().lower()
    out["tail.airfoil"] = str(flat.get("tail.airfoil") or "naca0012").strip().lower()
    if not flat.get("tail.airfoil"):
        defaults.append("tail.airfoil")
    assumed = flat.get("assumed") or []
    if not isinstance(assumed, list) or any(a not in known for a in assumed):
        problems.append("'assumed' must be a list of field names that were guessed, for example [\"cg_x_m\"].")
        assumed = []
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
