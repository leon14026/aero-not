"""Plain-text (markdown) reports."""


def _n(x, digits=3):
    return "n/a" if x is None else f"{x:.{digits}g}" if abs(x) < 1000 else f"{x:,.0f}"


def _limit(c):
    a, b = next((x["from"], x["to"]) for x in c["scale"] if x["label"] == "PASS")
    if a is not None and b is not None:
        return f"{_n(a)} to {_n(b)}"
    return f"at least {_n(a)}" if a is not None else f"at most {_n(b)}"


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
    drag = "" if r["drag_known"] else " (wing and tail only, no fuselage)"
    out += ["", "## Key numbers", "",
            f"- Stall speed: {_n(n['stall_speed_ms'])} m/s",
            f"- Angle of attack in cruise: {_n(n['alpha_cruise_deg'])} deg",
            f"- Drag in cruise: {_n(n['drag_n'])}{'' if n['drag_n'] is None else ' N'}{drag}",
            f"- Lift-to-drag ratio: {_n(n['lift_to_drag'])}{drag}",
            f"- Neutral point: {_n(n['neutral_point_x_m'])} m behind the wing root's front edge "
            "(the balance point must stay ahead of it)",
            f"- Wing area: {_n(n['wing_area_m2'])} m2, aspect ratio {_n(n['aspect_ratio'])}, "
            f"Reynolds number {_n(n['reynolds_cruise'])}", ""]
    if r["motion"] and r["motion"]["settle_s"] is not None:
        out[-1:] = [f"- After a bump, the nose settles in about {_n(r['motion']['settle_s'], 2)} s", ""]
    if r["assumed"]:
        out += [f"**Guessed inputs:** {', '.join(r['assumed'])}. The label is only as good as these.", ""]
    if r["defaults"]:
        out += [f"Defaults used: {', '.join(r['defaults'])}.", ""]
    out += ["Not checked: " + "; ".join(r["not_checked"]) + ".", "",
            "The ranges for airfoil lift and drag come from wind tunnel tests (docs/VALIDATION.md); the rest are engineering estimates. Early design use only, not a flight clearance.",
            "", f"Fingerprint {r['fingerprint']} | " + ", ".join(f"{k} {v}" for k, v in r["versions"].items())]
    return "\n".join(out)


def render_stress(name, rows):
    keys = [c["key"] for c in rows[0][1]["checks"]]
    out = [f"# {name}: stress test", "", "| Scenario | Label | " + " | ".join(keys) + " |",
           "|" + "---|" * (len(keys) + 2)]
    for title, r in rows:
        cells = [f"{_n(c['best'])} {c['words']}" for c in r["checks"]]
        out.append(f"| {title} | {r['words']} | " + " | ".join(cells) + " |")
    return "\n".join(out)
