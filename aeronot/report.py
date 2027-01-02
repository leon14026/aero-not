"""Plain-text (markdown) reports."""
import math

from . import balance


def _n(x, digits=3):
    return "n/a" if x is None else f"{x:.{digits}g}" if abs(x) < 1000 else f"{x:,.0f}"


def _limit(c):
    a, b = next((x["from"], x["to"]) for x in c["scale"] if x["label"] == "PASS")
    if a is not None and b is not None:
        return f"{_n(a)} to {_n(b)}"
    return f"at least {_n(a)}" if a is not None else f"at most {_n(b)}"


def _balance(b):
    """The weight and balance section, as lines."""
    room = b["window_x_m"]
    out = ["## Weight and balance", ""]
    out.append("- No balance point passes the stability check for certain." if room is None else
               f"- The stability check passes for certain with the balance point from {_n(room[0])} to {_n(room[1])} m behind the wing "
               f"root's front edge. It is at {_n(b['cg_x_m'])} m" + (", inside that." if b["side"] == "inside" else ", ahead of that." if b["side"] == "ahead" else ", behind that."))
    if not b["parts"]:
        return out + [""]
    out += [f"- The parts add up to {_n(b['mass_kg'], 4)} kg, with a pitch inertia of {_n(b['pitch_inertia_kg_m2'])} kg m2", "",
            "| Part | Weight (g) | Middle at (m) | Share of weight | Share of pitch inertia | Moving it 10 mm moves the balance by |"
            + (" To fix the balance |" if b["side"] in ("ahead", "behind") else ""),
            "|---|---|---|---|---|---|" + ("---|" if b["side"] in ("ahead", "behind") else "")]
    for p in sorted(b["parts"], key=lambda p: -p["mass_kg"]):
        fix = ""
        if b["side"] in ("ahead", "behind"):
            fix = " part of the shape |" if p["shape"] else " cannot do it alone |" if p["move_m"] is None else f" move {abs(p['move_m']) * 1000:.0f} mm {'back' if p['move_m'] > 0 else 'forward'} |"
        out.append(f"| {p['name'].replace('|', '/')}{' (guess)' if p['guess'] else ''} | {_n(p['mass_kg'] * 1000)} | {_n(p['x_m'])} | {p['share_pct']:.0f}% "
                   f"| {p['spread_pct']:.0f}% | {_n(p['cg_shift_per_cm'] * 1000, 2)} mm |" + fix)
    return out + [""]


def _next(a):
    """What to do next, as lines."""
    out = []
    for title, rows in (("To make the answer firmer:", a["fill"] or ([a["own"]] if a["own"] else [])), ("To move it away from its limits, try one and check again:", a["change"])):
        if rows:
            out += [title, "", *(f"- {x}" for x in rows), ""]
    return ["## What to do next", "", *out] if out else []


def render(r):
    n = r["numbers"]
    out = [f"# {r['name']}: {r['words']}", "", r["meaning"], ""]
    for x in r["outside_model"]:
        out.append(f"- Outside what the model covers: {x}")
    if r["outside_model"]:
        out.append("")
    out += ["| Check | Best guess | Likely range | To pass | Label |", "|---|---|---|---|---|"]
    for c in r["checks"]:
        out.append(f"| {c['title']}{' (' + c['unit'] + ')' if c['unit'] else ''} | {_n(c['best'])} | {_n(c['low'])} to {_n(c['high'])} "
                   f"| {_limit(c)} | {c['words']} |")
    out += [f"\nNote: {c['note']}" for c in r["checks"] if c["note"]]
    if r["guess"]:
        out.append(f"\n{r['guess']['text']} {r['guess']['exact']}".rstrip())
    out += ["", *_next(r["next"])][:-1]
    drag = "" if r["drag_known"] else " (wing and tail only, no fuselage)"
    out += ["", "## Key numbers", "",
            f"- Stall speed: {_n(n['stall_speed_ms'])} m/s, likely {_n(n['stall_speed_ms'] * (n['cl_max'] / n['cl_max_high']) ** 0.5)} to {_n(n['stall_speed_ms'] * (n['cl_max'] / n['cl_max_low']) ** 0.5)}",
            f"- Angle of attack in cruise: {_n(n['alpha_cruise_deg'])} deg",
            f"- Drag in cruise: {_n(n['drag_n'])}{'' if n['drag_n'] is None else ' N'}{drag}",
            f"- Lift-to-drag ratio: {_n(n['lift_to_drag'])}{drag}",
            f"- Neutral point: {_n(n['neutral_point_x_m'])} m behind the wing root's front edge "
            "(the balance point must stay ahead of it)",
            *_losses(n), *_sideways(r["sideways"]),
            f"- Wing area: {_n(n['wing_area_m2'])} m2, aspect ratio {_n(n['aspect_ratio'])}, "
            f"Reynolds number {_n(n['reynolds_cruise'])}", ""]
    if r["motion"] and r["motion"]["settle_s"] is not None:
        out[-1:] = [f"- After a bump, the nose settles in about {_n(r['motion']['settle_s'], 2)} s", ""]
    out += _balance(r["balance"])
    if r["assumed"]:
        rest = [k for k in r["assumed"] if not (r["guess"] and k in balance.ALLOWED_FOR)]
        end = "" if not rest else " The label is only as good as these." if len(rest) == len(r["assumed"]) else " The ranges allow only for the weights and the balance point. The label is only as good as the rest."
        out += [f"**Guessed inputs:** {', '.join(r['assumed'])}.{end}", ""]
    if r["defaults"]:
        out += [f"Defaults used: {', '.join(r['defaults'])}.", ""]
    out += ["Not checked: " + "; ".join(r["not_checked"]) + ".", "",
            "The ranges for airfoil lift and drag come from wind tunnel tests (the UIUC Low-Speed Airfoil Test program, docs/VALIDATION.md), and those for pitch and sideways stability from whole aircraft (docs/WHOLE_AIRCRAFT.md); the rest are engineering estimates. Early design use only, not a flight clearance.",
            "", f"Fingerprint {r['fingerprint']} | " + ", ".join(f"{k} {v}" for k, v in r["versions"].items())]
    return "\n".join(out)


def _losses(n):
    known = [f"{_n(n[k])} from the {what}" for k, what in (("body_loss_pct", "body"), ("prop_loss_pct", "propeller")) if n[k] is not None]
    return [f"- Pitch stability lost, already taken off (% of chord): {', '.join(known)}"] if known else []


def _sideways(s):
    if not s:
        return []
    weave = f", weaving about once every {_n(2 * math.pi / s['weave_speed'][1], 2)} s" if s["weave_speed"][1] else ", no weaving"
    return [f"- Sideways: a roll stops in about {_n(3 * s['roll_time'][1], 2)} s once you let go{weave}"]


def render_stress(name, rows):
    keys = [c["key"] for c in rows[0][1]["checks"]]
    out = [f"# {name}: stress test", "", "| Scenario | Label | " + " | ".join(keys) + " |",
           "|" + "---|" * (len(keys) + 2)]
    for title, r in rows:
        cells = [f"{_n(c['best'])} {c['words']}" for c in r["checks"]]
        out.append(f"| {title} | {r['words']} | " + " | ".join(cells) + " |")
    return "\n".join(out)
