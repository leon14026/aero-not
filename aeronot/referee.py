"""Turn numbers into labels: Pass, Sluggish, Dynamic, Catastrophic or Can't say."""
import hashlib
import json
import math
from importlib.metadata import version

from . import __version__, balance, physics, power, rules, sideways

from .rules import CANT, CATASTROPHIC, DYNAMIC, PASS, SLUGGISH

NOT_CHECKED = [
    "structural strength and flutter",
    "behaviour after the stall", "propeller wash and fuselage lift",
    "control surface size", "take-off, landing gear and battery life",
]


MEANING = {
    PASS: "Flies steadily, with margin to spare.",
    SLUGGISH: "Flies, but responds slowly or has little power or tail control in reserve.",
    DYNAMIC: "Flies, but it is lively and close to its limits. It needs an attentive pilot.",
    CATASTROPHIC: "Cannot hold steady flight as designed.",
    CANT: "The model cannot rule out a serious problem.",
}

POSSIBLY = {
    SLUGGISH: "Probably flies steadily, but it may respond slowly or have little in reserve.",
    DYNAMIC: "Probably flies steadily, but it may be lively and close to its limits.",
}


def judge(low, high, scale):
    """(label, certain) for a range on a scale of (from, to, label)."""
    if not (math.isfinite(low) and math.isfinite(high)):
        return CANT, True
    touched = {label for a, b, label in scale if low < b and high >= a}
    if len(touched) == 1:
        return touched.pop(), True
    if CATASTROPHIC in touched or len(touched - {PASS}) > 1:
        return CANT, True
    return (touched - {PASS}).pop(), False


def words(verdict, certain):
    text = verdict.capitalize()
    return text if certain else f"Possibly {text.lower()}"


def overall(checks):
    """The most serious label wins. A firm label beats a possible one."""
    for want in ((CATASTROPHIC, True), (CANT, True), (DYNAMIC, True), (SLUGGISH, True),
                 (DYNAMIC, False), (SLUGGISH, False)):
        if any((c["verdict"], c["certain"]) == want for c in checks):
            return want
    return PASS, True


def envelope(d, n):
    """Reasons the physics should not be trusted for this design."""
    out = []
    if n["reynolds_stall"] < rules.RE_MIN:
        out.append(f"The wing is too small or slow for the airfoil model (Reynolds number "
                   f"{n['reynolds_stall']:,.0f} at stall; needs {rules.RE_MIN:,.0f}).")
    if n["reynolds_cruise"] > rules.RE_MAX:
        out.append("The wing is larger or faster than anything the model was checked against.")
    if n["mach"] > rules.MACH_MAX:
        out.append("Too fast: air compression effects are not modelled.")
    if n["aspect_ratio"] < rules.ASPECT_RATIO_MIN:
        out.append(f"The wing is too stubby (aspect ratio {n['aspect_ratio']:.1f}; needs {rules.ASPECT_RATIO_MIN:.0f}).")
    if abs(d["wing.sweep_deg"]) > rules.SWEEP_MAX_DEG:
        out.append("The wing is swept too far for the stall estimate.")
    return out


def stability_note(n):
    """Which details would narrow the pitch stability range."""
    missing = [text for key, text in (("body_loss_pct", "the length and the body's depth and width"),
                                      ("prop_loss_pct", "the propeller (motor block)")) if n[key] is None]
    return f"The pitch stability range is wider because these are missing: {' and '.join(missing)}." if missing else ""


def check(d):
    n = physics.analyse(d)
    lim = {k: d.get("requirements." + k) if d.get("requirements." + k) is not None else v
           for k, v in rules.DEFAULTS.items()}
    scale = rules.scales(lim, d["requirements.max_stall_speed_ms"], d["wing.span_m"])
    checks = []

    def add(key, title, unit, low, best, high, note=""):
        verdict, certain = judge(low, high, scale[key])
        checks.append({"key": key, "title": title, "unit": unit, "low": low, "best": best, "high": high,
                       "scale": [{"from": a if math.isfinite(a) else None, "to": b if math.isfinite(b) else None,
                                  "label": label} for a, b, label in scale[key] if a < b],
                       "verdict": verdict, "certain": certain, "note": note})

    v, vs = d["cruise_speed_ms"], n["stall_speed_ms"]
    lift_low, lift_high = rules.max_lift_band(n["reynolds_stall"])
    vs_low, vs_high = vs / math.sqrt(lift_high), vs / math.sqrt(lift_low)
    add("speed_ratio", "Cruise speed vs stall speed", "x", v / vs_high, v / vs, v / vs_low)
    if d["requirements.max_stall_speed_ms"] is not None:
        add("stall_speed", "Stall speed", "m/s", vs_low, vs, vs_high)
    cl_gust = n["cl_cruise"] + n["lift_slope_per_deg"] * math.degrees(
        math.atan(n["gust_factor"] * lim["gust_ms"] / v))
    g = n["cl_max"] / cl_gust
    add("gust", f"Lift left in a {lim['gust_ms']:g} m/s upward gust", "x",
        g * lift_low, g, g * lift_high)
    sm = n["static_margin_pct"]
    add("stability", "Pitch stability (static margin)", "% chord", n["static_margin_low_pct"], sm, n["static_margin_high_pct"],
        note=stability_note(n))
    t = n["tail_trim_deg"]
    add("trim", "Tail angle change to fly level", "deg", t - rules.TRIM_BAND_DEG, t, t + rules.TRIM_BAND_DEG,
        note="" if n["drag_n"] == n["drag_n"] else  # NaN: no steady flight to work out drag for
        "No realistic tail angle keeps this design level at this speed, so its drag was not worked out.")
    motor = d["power.motor_kv"] is not None
    if motor or d["thrust_n"] is not None:
        push = power.available(d, v, n["air_density_kg_m3"]) if motor else (d["thrust_n"],) * 3
        ratio = push[1] / n["drag_n"]
        known = d["extra_drag_area_m2"] is not None
        friction = rules.blend(rules.AIRFOIL_DRAG, n["reynolds_cruise"])
        drag_low, drag_high = (n["drag_induced_n"] * rules.INDUCED_DRAG[i] + n["drag_friction_n"] * friction[i]
                               + n["drag_body_n"] * rules.BODY_DRAG[i] for i in (0, 1))
        add("thrust", "Thrust vs cruise drag", "x", push[0] / drag_high if known else 0.0, ratio,
            push[2] / drag_low,
            note=(f"Full throttle gives about {push[1]:.3g} N at this speed, likely {push[0]:.3g} to {push[2]:.3g}." if motor else "")
            + ("" if known else (" " if motor else "") + "Fuselage drag was not given, so this check cannot pass."))

    move = physics.motion(d, n)
    if move:
        add("nose_speed", "How fast the nose corrects itself", "rad/s", *move["speed"])
        add("nose_damping", "How well the bobbing dies out (damping)", "", *move["damping"],
            note="" if move["speed"][1] > 0 else "The nose does not come back by itself, so there is no bobbing to measure.")

    yaw = physics.straighten(d, n)
    if yaw:
        note = "" if d["fin.height_m"] else "There is no fin, so nothing turns the nose back."
        add("straighten", "How strongly it straightens after a sideways push", "% of target", *yaw, note=note)
    side = sideways.study(d, n, yaw)
    if side:
        add("weave", "How well weaving from side to side dies out (damping)", "", *side["weave"])
        add("spiral", "How fast a small bank grows by itself", "% per second", *side["spiral"],
            note=" ".join(([] if side["spiral"][0] >= 0 else ["Below zero, the wings level themselves."])
                          + ([] if d["wing.position"] else ["Say whether the wing sits high, in the middle or low on the body to make this more accurate."])))

    reasons = envelope(d, n)
    if reasons:
        for c in checks:
            c["verdict"], c["certain"] = CANT, True
    for c in checks:
        c["words"] = words(c["verdict"], c["certain"])
    verdict, certain = overall(checks)
    result = {"name": d["name"], "verdict": verdict, "certain": certain, "words": words(verdict, certain),
              "meaning": MEANING[verdict] if certain else POSSIBLY[verdict], "checks": checks, "outside_model": reasons, "numbers": n,
              "balance": balance.study(d, n, lim), "assumed": d["assumed"], "defaults": d["defaults"],
              "drag_known": d["extra_drag_area_m2"] is not None, "not_checked": ([] if yaw else ["whether it straightens, weaves or spirals after a sideways push (give the fin's size, the body's depth and the length to check it)"])
              + ([] if move else ["how the nose moves after a bump (give the aircraft's length to check it)"]) + NOT_CHECKED,
              # A plane that is not stable drifts off afterwards, so a neat settling curve would mislead.
              "sideways": side,
              "motion": {"settle_s": move["settle_s"], "curve": move["curve"]} if move and sm > 0 else None,
              "versions": {"aeronot": __version__, **{p: version(p) for p in ("aerosandbox", "neuralfoil", "numpy")}}}
    result = rounded(result)
    result["fingerprint"] = hashlib.sha256(
        json.dumps([d, result], sort_keys=True).encode()).hexdigest()[:12]
    return result


def rounded(x):
    """Four significant figures, which hides almost all of the last-digit differences between computers."""
    if isinstance(x, dict):
        return {k: rounded(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [rounded(v) for v in x]
    if isinstance(x, float) or type(x).__module__ == "numpy":
        x = float(x)
        return float(f"{x:.4g}") if math.isfinite(x) else None
    return x


def scenarios(d):
    """The same fixed set of bad days for every design."""
    c = float(physics.build(d).c_ref)
    alt = min(d["altitude_m"] + 1500, 5000)
    return [
        ("As designed", {}),
        ("20% heavier", {"mass_kg": d["mass_kg"] * 1.2}),
        ("Balance point 5% chord further back", {"cg_x_m": d["cg_x_m"] + 0.05 * c}),
        ("Balance point 5% chord further forward", {"cg_x_m": d["cg_x_m"] - 0.05 * c}),
        ("15% slower", {"cruise_speed_ms": d["cruise_speed_ms"] * 0.85}),
        ("1,500 m higher (thinner air)", {"altitude_m": alt}),
        ("20% heavier and 15% slower", {"mass_kg": d["mass_kg"] * 1.2, "cruise_speed_ms": d["cruise_speed_ms"] * 0.85}),
    ]


def stress(d):
    return [(title, check({**d, **change})) for title, change in scenarios(d)]
