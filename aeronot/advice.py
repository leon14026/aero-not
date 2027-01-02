"""What to do next, for someone working without a chat: what to fill in, and which way to change the design.

It decides no label and claims no result. A test runs every change named here on every example, and checks that the number moves the right way.
"""
from .rules import CANT, PASS

NAMES = {"speed_ratio": "cruise speed vs stall speed", "stall_speed": "stall speed", "gust": "lift left in a gust", "stability": "pitch stability",
         "trim": "level flight", "thrust": "thrust", "nose_speed": "how fast the nose corrects itself", "nose_damping": "how well the bobbing dies out",
         "straighten": "straightening after a sideways push", "weave": "weaving from side to side", "spiral": "how fast a small bank grows"}
FIN = "a larger fin"


def _join(words):
    return " and ".join(words) if len(words) < 3 else ", ".join(words[:-1]) + " and " + words[-1]


def missing(d, n):
    """Details that were not given and would narrow a check that already runs, as {what to fill in: the checks it helps}."""
    out = {}
    if n["body_loss_pct"] is None:
        body = [text for key, text in (("length_m", "the length"), ("body_depth_m", "the body depth"), ("body_width_m", "the body width")) if d[key] is None]
        out[_join(body)] = ["stability", "nose_speed", "nose_damping"]
    if d["power.prop_diameter_in"] is None:
        out["the motor, propeller and battery, if it has them"] = ["stability", "nose_speed", "nose_damping"]
    if d["pitch_inertia_kg_m2"] is None:
        out["the parts list, with weights and places"] = ["nose_speed", "nose_damping"]
    if d["wing.position"] is None:
        out["where the wing sits on the body: high, middle or low"] = ["spiral"]
    if d["extra_drag_area_m2"] is None:
        out["the body's drag area, because the thrust check cannot pass without it"] = ["thrust"]
    return out


def changes(c, d, shaky):
    """Which way to change the design for one check that does not pass for certain."""
    key, (low, high) = c["key"], next((z["from"], z["to"]) for z in c["scale"] if z["label"] == PASS)
    if key in ("speed_ratio", "gust"):
        return "less weight, more wing area or a faster cruise"
    if key == "stall_speed":
        return "less weight or more wing area"
    if key == "stability":
        below, above = c["low"] is None or c["low"] < low, c["high"] is None or c["high"] > high
        if below and above:
            return None  # wider than the pass zone, so moving it cannot settle it
        return "balance point further forward, or a larger tail" if below else "balance point further back, or a smaller tail"
    if key == "trim":
        return None if c["best"] is None else f"turn the tail's mounting angle from {d['tail.incidence_deg']:.3g} to about {d['tail.incidence_deg'] + c['best']:.2g} degrees"
    if key == "thrust":
        return "more thrust or less body drag"
    if key == "nose_speed":
        return "balance point further forward, a larger tail, or heavy parts closer to the balance point"
    if key == "nose_damping":
        return None if {"stability", "nose_speed"} & shaky else "balance point further back"  # those two need it further forward
    if key in ("straighten", "weave"):
        return FIN
    # A larger fin makes a bank grow faster, so the two pull against each other.
    return "more dihedral" + ("" if {"straighten", "weave"} & shaky else ", or a smaller fin")


def study(d, n, checks, guess, trusted):
    """fill: what to fill in or weigh. change: which way to go for each check that does not pass for certain. own: said when nothing is left to fill in."""
    if not trusted:  # the reasons are listed above the checks, and nothing else matters until they are fixed
        return {"fill": [], "change": [], "own": ""}
    shaky = {c["key"] for c in checks if (c["verdict"], c["certain"]) != (PASS, True)}
    unsure = {c["key"] for c in checks if c["low"] is not None and c["low"] < c["high"]} & shaky
    fill = []
    if guess and shaky:
        marked = [p for p in d.get("parts") or [] if p["guess"]]
        if marked:
            first = max(marked, key=lambda p: p["mass_kg"] * abs(p["x_m"] - d["cg_x_m"]))
            fill.append(f"Weigh this part first: {first['name']}. Of the guessed ones, it moves the balance point most." if len(marked) > 1 else f"Weigh this part: {first['name']}. Its weight is a guess.")
        else:
            fill += [text for key, text in (("mass_kg", "Weigh the whole aircraft. Its mass is a guess."), ("cg_x_m", "Measure the balance point. It is a guess.")) if key in d["assumed"]]
    for what, keys in missing(d, n).items():
        helps = [NAMES[k] for k in keys if k in unsure]
        if helps:
            fill.append(f"Fill in {what}." + ("" if keys == ["thrust"] else f" It makes the check on {helps[0]} more accurate." if keys == ["spiral"]
                                              else f" It narrows the range for {_join(helps)}."))
    narrows, ran = bool(fill), {c["key"] for c in checks}
    if "nose_speed" not in ran:
        fill.append("Fill in the length, nose to tail. It turns on the checks of how the nose moves after a bump.")
    if "straighten" not in ran:
        fill.append("Fill in the fin, the body depth and the length. They turn on the sideways checks. Until then, nothing here says it is safe sideways.")
    if "thrust" not in ran:
        fill.append("Fill in the motor, propeller and battery, and the body's drag area. They turn on the thrust check.")
    # Said once, not twice, when the motor helps both.
    if len([x for x in fill if "motor, propeller" in x]) == 2:
        fill = [x + " With the body's drag area, it also turns on the thrust check." if "if it has them" in x else x for x in fill if "They turn on the thrust" not in x]
    ways = {}
    for c in checks:
        way = changes(c, d, shaky) if c["key"] in shaky else None
        if way:
            ways.setdefault(way, []).append(NAMES[c["key"]])
    own = "" if narrows or not any(not c["certain"] or c["verdict"] == CANT for c in checks) else (
        "Nothing else you can fill in would narrow the ranges much. The rest is the model's own error, so only a change to the design or a test of the real aircraft settles it.")
    return {"fill": fill, "change": [f"{_join(k)[0].upper()}{_join(k)[1:]}: {way}." for way, k in ways.items()], "own": own}
