"""Weight and balance: add up a parts list, and work out where the balance point may sit."""
import re

MAX_PARTS = 60
# Moving one of these changes the aerodynamics too, so it is a new design and not a balance fix.
SHAPE = re.compile(r"\b(wings?|tail|stabili[sz]er|fin|rudder|elevator|body|fuselage)\b", re.I)


def add_up(parts):
    """(kg, balance point, pitch inertia about it). Each part is an even bar along the body: m (x - cg)^2 + m L^2 / 12."""
    kg = sum(p["mass_kg"] for p in parts)
    cg = sum(p["mass_kg"] * p["x_m"] for p in parts) / kg
    return kg, cg, sum(p["mass_kg"] * ((p["x_m"] - cg) ** 2 + p["length_m"] ** 2 / 12) for p in parts)


def window(n, least, most):
    """Balance points where the whole likely range of the stability check passes, front to back. None if there are none."""
    sm = n["static_margin_pct"]
    low, high = least + sm - n["static_margin_low_pct"], most - (n["static_margin_high_pct"] - sm)
    if low >= high:
        return None
    return [n["neutral_point_x_m"] - pct / n["static_margin_per_m"] for pct in (high, low)]


def study(d, n, lim):
    """For the report and the page. It decides no label: the stability check does."""
    room = window(n, lim["static_margin_min_pct"], lim["static_margin_max_pct"])
    cg, parts = d["cg_x_m"], d.get("parts")
    side = None if room is None else "ahead" if cg < room[0] else "behind" if cg > room[1] else "inside"
    out = {"cg_x_m": cg, "window_x_m": room, "side": side, "parts": None}
    if not parts:
        return out
    end = max(d["tail.x_m"] + d["tail.chord_m"], (d["fin.x_m"] or 0) + (d["fin.chord_m"] or 0))
    nose = end - d["length_m"] if d["length_m"] else None
    kg, rows = d["mass_kg"], []
    inertia = add_up(parts)[2]
    # Just inside the nearest edge, so that rounding does not put it back outside.
    want = 0.0 if side in ("inside", None) else (room[0] - cg if side == "ahead" else room[1] - cg) * 1.02
    for p in parts:
        move = want * kg / p["mass_kg"]
        half = p["length_m"] / 2
        shape = bool(SHAPE.search(p["name"]))
        fits = want and not shape and (nose is None or p["x_m"] + move - half >= nose) and p["x_m"] + move + half <= end
        rows.append({**p, "share_pct": 100 * p["mass_kg"] / kg, "cg_shift_per_cm": p["mass_kg"] / kg / 100,
                     "spread_pct": 100 * p["mass_kg"] * ((p["x_m"] - cg) ** 2 + p["length_m"] ** 2 / 12) / inertia if inertia else 0.0,
                     "move_m": move if fits else None, "shape": shape})
    out.update({"parts": rows, "mass_kg": kg, "pitch_inertia_kg_m2": d["pitch_inertia_kg_m2"], "nose_x_m": nose, "end_x_m": end,
                "guessed": [p["name"] for p in parts if p["guess"]]})
    return out
