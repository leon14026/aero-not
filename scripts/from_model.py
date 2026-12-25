"""Measure a 3D model of an aircraft and write the design file Aeronaut needs, then check it.

Usage: python scripts/from_model.py model.json out/ --speed 16 [--thrust 10 --drag-area 0.008] [--name "My trainer"]
                                    [--airfoil clarky] [--real-weights]

model.json is what Claude's 3D Builds writes with --built (add --fine). The parts must be called wing, tail
and fin; two halves such as wing_left and wing_right are fine. Everything else counts as the body and
equipment. The model may face any way as long as z is up.

  --speed         cruise speed in m/s. A model cannot know this, so it is always asked for.
  --real-weights  the weights come from real or weighed parts. Without it they are listed as guesses.
  --airfoil       use this airfoil instead of the nearest match.
"""
import argparse
import base64
import json
import math
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import aerosandbox as asb
import numpy as np

from aeronot import referee, report, spec

SURFACES = ("wing", "tail", "fin")
GOOD_MATCH = 0.0010   # airfoil shape error, as a fraction of chord, that counts as the same airfoil
STRAIGHT = 0.03      # how far a wing outline may stray from a straight taper, as a fraction of chord


class ModelError(Exception):
    pass


# --- Reading ---

def read(path):
    """[(name, kg, triangles in metres as (n, 3 corners, xyz), weight was stated)]"""
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        parts = []
        for body in data["bodies"]:
            shape = data["shapes"][body["shape"]]
            points = np.frombuffer(base64.b64decode(shape["positions"]), "<f4").reshape(-1, 3).astype(float)
            index = np.frombuffer(base64.b64decode(shape["indices"]), "<u4").reshape(-1, 3)
            m = np.array(body["matrix"], float).reshape(4, 4)
            if np.abs(m[3, :3]).max() > 0:  # stored column by column
                m = m.T
            points = points @ m[:3, :3].T + m[:3, 3]
            name = body["id"].split("#")[-1].split("/")[-1].lower()
            parts.append((name, body["grams"] / 1000, points[index] / 1000, bool(body.get("statesMass"))))
        up = data.get("up", "z")
    except (KeyError, ValueError, TypeError, AttributeError) as e:
        raise ModelError(f"{path} is not a 3D Builds export (made with --built): {e}") from None
    if up != "z":
        raise ModelError("The model has y as its up direction. Export it with z up.")
    return parts


def group(parts, surface):
    found = [t for name, _, t, _ in parts if name == surface or name.startswith((surface + "_", surface + "["))]
    return np.concatenate(found) if found else None


def turn(parts):
    """Turn and move the model so x points back, y to the right wing tip, z up, from the wing root's front edge."""
    wing, tail = group(parts, "wing"), group(parts, "tail")
    for name, found in (("wing", wing), ("tail", tail)):
        if found is None:
            raise ModelError(f"No part called '{name}'. Parts found: {', '.join(p[0] for p in parts)}. Rename it in the model.")
    low, high = wing.min((0, 1)), wing.max((0, 1))
    if high[0] - low[0] > high[1] - low[1]:  # the wing runs along x, so the aircraft points along y
        back = np.array([0, math.copysign(1, (tail.mean((0, 1)) - wing.mean((0, 1)))[1]), 0.0])
    else:
        back = np.array([math.copysign(1, (tail.mean((0, 1)) - wing.mean((0, 1)))[0]), 0, 0.0])
    up = np.array([0, 0, 1.0])
    frame = np.stack([back, np.cross(up, back), up])
    parts = [(n, kg, t @ frame.T, s) for n, kg, t, s in parts]
    middle = group(parts, "wing")
    centre = (middle[..., 1].min() + middle[..., 1].max()) / 2
    parts = [(n, kg, t - [0, centre, 0], s) for n, kg, t, s in parts]
    front = outline(parts, "wing")["front"]
    return [(n, kg, t - [front[0], 0, front[1]], s) for n, kg, t, s in parts]


# --- Measuring ---

def cut(triangles, axis, at):
    """Where a flat cut crosses the surface: line pieces (n, 2 ends, 2) in x and the other direction."""
    side = triangles[..., axis] - at
    side = np.where(side == 0, 1e-12, side)
    alone = np.where((side > 0).sum(1) == 1, np.argmax(side, 1), np.argmin(side, 1))  # the corner on its own side
    hit = np.abs(np.sign(side).sum(1)) == 1
    t, d, k = triangles[hit], side[hit], alone[hit]
    row = np.arange(len(t))
    a, p = t[row, k], d[row, k]
    ends = [a + (t[row, (k + i) % 3] - a) * (p / (p - d[row, (k + i) % 3]))[:, None] for i in (1, 2)]
    return np.stack(ends, 1)[..., [0, 2 if axis == 1 else 1]]


def section(points):
    """Front edge, chord and nose-up angle of one cut."""
    points = points.reshape(-1, 2)
    x = points[:, 0]
    length = x.max() - x.min()
    back = points[x > x.max() - 0.004 * length]
    back = np.array([back[:, 0].max(), (back[:, 1].min() + back[:, 1].max()) / 2])
    front = points[np.argmax(((points - back) ** 2).sum(1))]
    run = back - front
    return front, float(np.hypot(*run)), math.degrees(math.atan2(-run[1], run[0]))


def outline(parts, surface, floor=0.0):
    """A straight-tapered surface fitted to cuts along the right half."""
    triangles, axis = group(parts, surface), 2 if surface == "fin" else 1
    end = triangles[..., axis].max()
    start = max(triangles[..., axis].min(), floor) if surface == "fin" else 0.0
    height = end - start
    where = np.linspace(0.25 if surface == "fin" else 0.08, 0.92, 12)
    cuts = [cut(triangles, axis, start + f * height) for f in where]
    if min(map(len, cuts)) < 8:
        raise ModelError(f"The {surface} could not be measured: a cut through it is empty. Is it one solid shape?")
    fronts, chords, angles = zip(*(section(c) for c in cuts))
    fronts = np.array(fronts)
    # Both edges are straight lines on a tapered wing. The twist between them is not an even change, so work it out from them.
    run, drop = np.array(chords) * np.cos(np.radians(angles)), np.array(chords) * np.sin(np.radians(angles))
    fit = {k: np.polyfit(where, v, 1) for k, v in (("x", fronts[:, 0]), ("z", fronts[:, 1]), ("run", run), ("drop", drop))}
    stray = max(np.abs(np.polyval(fit["run"], where) - run).max(), np.abs(np.polyval(fit["x"], where) - fronts[:, 0]).max())
    value = lambda k, f: float(np.polyval(fit[k], f))
    chord = lambda f: math.hypot(value("run", f), value("drop", f))
    angle = lambda f: math.degrees(math.atan2(value("drop", f), value("run", f)))
    return {"end": float(end), "height": float(height), "front": (value("x", 0), value("z", 0)), "tip_front": (value("x", 1), value("z", 1)),
            "root": chord(0), "tip": chord(1), "angle": angle(0), "tip_angle": angle(1),
            "stray": float(stray / np.mean(chords)), "cut": cuts[len(cuts) // 2]}


STATIONS = (1 - np.cos(np.linspace(0.08, 0.95, 40) * np.pi)) / 2


def without_blunt_edge(upper, lower, gap):
    """Close the back edge, so a thickened one still matches the airfoil it came from."""
    return np.array([upper - gap / 2 * STATIONS, lower + gap / 2 * STATIONS])


def thickness_lines(pieces):
    """Upper and lower surface height at fixed stations, on a chord of 1 with a closed back edge."""
    front, chord, angle = section(pieces)
    p, a = (pieces - front) / chord, math.radians(angle)
    x, y = p[..., 0] * math.cos(a) - p[..., 1] * math.sin(a), p[..., 0] * math.sin(a) + p[..., 1] * math.cos(a)

    def across(s):
        hit = (x[:, 0] - s) * (x[:, 1] - s) <= 0
        x0, x1, y0, y1 = x[hit, 0], x[hit, 1], y[hit, 0], y[hit, 1]
        f = np.where(x1 == x0, 0.5, (s - x0) / np.where(x1 == x0, 1, x1 - x0))
        heights = y0 + (y1 - y0) * f
        return heights.max(), heights.min()

    upper, lower = np.array([across(s) for s in STATIONS]).T
    end = np.abs(x - 1) < 0.006
    return without_blunt_edge(upper, lower, float(np.ptp(y[end])) if end.any() else 0.0)


def names():
    folder = pathlib.Path(asb.__file__).parent / "geometry/airfoil/airfoil_database"
    first = ["clarky"] + [f"naca{c}{p}{t:02d}" for c, p in ((0, 0), (2, 4), (4, 4), (1, 4), (2, 2), (4, 2), (2, 3), (4, 3), (6, 4)) for t in range(6, 22)]
    return first + sorted(p.stem for p in folder.glob("*.dat"))


def match(points):
    """[(shape error, airfoil name)], nearest first."""
    mine, scores = thickness_lines(points), []
    for name in dict.fromkeys(names()):
        try:
            c = asb.Airfoil(name).coordinates
            top = int(np.argmin(c[:, 0]))
            upper, lower = c[:top + 1][::-1], c[top:]
            if len(upper) < 5 or len(lower) < 5:
                continue
            # Measured from the front edge to the middle of the back edge, like the model.
            tilt = (upper[-1, 1] + lower[-1, 1]) / 2 - c[top, 1]
            lines = [np.interp(STATIONS, side[:, 0], side[:, 1]) - c[top, 1] - tilt * STATIONS for side in (upper, lower)]
            theirs = without_blunt_edge(*lines, upper[-1, 1] - lower[-1, 1])
        except Exception:  # a few database files are not usable outlines
            continue
        scores.append((float(np.sqrt(((mine - theirs) ** 2).mean())), name))
    nearest = min(s[0] for s in scores)
    # Several database entries can be the same shape: the well-known names come first in the list.
    same = next(s for s in scores if s[0] <= nearest + 0.0002)
    return [same] + sorted((s for s in scores if s != same), key=lambda s: s[0])


def weights(parts):
    """Total kg, balance point and pitch inertia about it, treating each part as one even material."""
    total, moment, second = 0.0, np.zeros(3), np.zeros((3, 3))
    for name, kg, t, _ in parts:
        a, b, c = t[:, 0], t[:, 1], t[:, 2]
        d = np.einsum("ij,ij->i", a, np.cross(b, c)) / 6
        if abs(d.sum()) < 1e-12:
            raise ModelError(f"Part '{name}' has no volume, so its weight cannot be placed.")
        e = a + b + c
        centre = (e / 4 * d[:, None]).sum(0) / d.sum()
        spread = sum(np.einsum("i,ij,ik->jk", d, v, v) for v in (a, b, c, e)) / 20 / d.sum()
        total, moment, second = total + kg, moment + kg * centre, second + kg * spread
    centre = moment / total
    about = second - total * np.outer(centre, centre)
    return total, centre, float(about[0, 0] + about[2, 2])


def part_list(parts, most=14):
    """The model's parts as a weight list. Left and right halves are joined, and the lightest parts are put together."""
    rows = {}
    whole = lambda name: re.sub(r"(\[\d+\]|[_ -](left|right|l|r))$", "", name, flags=re.I) or name
    for name in dict.fromkeys(whole(p[0]) for p in parts):
        some = [p for p in parts if whole(p[0]) == name and p[1] > 0]
        if some:
            kg, centre, inertia = weights(some)
            rows[name] = [kg, centre[0], inertia]
    ranked = sorted(rows.items(), key=lambda r: -r[1][0])
    keep, rest = (ranked, []) if len(ranked) <= most else (ranked[:most - 1], ranked[most - 1:])
    if rest:
        kg = sum(v[0] for _, v in rest)
        x = sum(v[0] * v[1] for _, v in rest) / kg
        keep = keep + [("small parts", [kg, x, sum(v[2] + v[0] * (v[1] - x) ** 2 for _, v in rest)])]
    # A bar of this length has the same pitch inertia as the part itself.
    return [{"name": n.replace("_", " ").capitalize(), "mass_kg": round(kg, 5), "x_m": round(float(x), 4) + 0.0,
             "length_m": round(math.sqrt(12 * max(i, 0) / kg), 4)} for n, (kg, x, i) in keep]


def design(parts, speed, name=None, thrust=None, airfoil=None, real=False, drag_area=None):
    """(design file as a dict, notes for the person)"""
    parts, notes, unsure = turn(parts), [], []
    wing, tail = outline(parts, "wing"), outline(parts, "tail")
    r = lambda v, n=4: round(float(v), n) + 0.0  # no "-0.0"

    def foil(which, surface, wanted=None):
        best = match(surface["cut"])
        error, found = best[0]
        if wanted:
            notes.append(f"{which} airfoil: {wanted}, as you asked. The nearest shape in the model is {found}.")
            return wanted
        if error > GOOD_MATCH:
            unsure.append(f"{which.lower()}.airfoil")
            notes.append(f"{which} airfoil: no close match. {found} is the nearest, but it is off by {error * 100:.1f}% of chord. "
                         f"Name the airfoil if you know it.")
        else:
            notes.append(f"{which} airfoil: {found} (shape matches within {error * 100:.2f}% of chord).")
        return found

    half = wing["end"]
    sweep = math.degrees(math.atan2(wing["tip_front"][0] - wing["front"][0], half))
    dihedral = math.degrees(math.atan2(wing["tip_front"][1] - wing["front"][1], half))
    inertia = weights(parts)[2]
    everything = np.concatenate([t for _, _, t, _ in parts])
    out = {"name": name or "3D model", "parts": part_list(parts), "cruise_speed_ms": speed,
           "length_m": r(everything[..., 0].max() - everything[..., 0].min(), 3), "pitch_inertia_kg_m2": r(inertia, 5),
           "wing": {"span_m": r(2 * half, 3), "root_chord_m": r(wing["root"]), "tip_chord_m": r(min(wing["tip"], wing["root"])),
                    "airfoil": foil("Wing", wing, airfoil), "incidence_deg": r(wing["angle"], 2),
                    "washout_deg": r(wing["angle"] - wing["tip_angle"], 2), "sweep_deg": r(sweep, 2), "dihedral_deg": r(dihedral, 2)},
           "tail": {"span_m": r(2 * tail["end"], 3), "chord_m": r((tail["root"] + tail["tip"]) / 2), "x_m": r(tail["front"][0]),
                    "z_m": r(tail["front"][1]), "incidence_deg": r(tail["angle"], 2), "airfoil": foil("Tail", tail)}}
    if thrust is not None:
        out["thrust_n"] = thrust
    if drag_area is not None:
        out["extra_drag_area_m2"] = drag_area
    body = group(parts, "body")
    if body is not None:
        out["body_depth_m"] = r(body[..., 2].max() - body[..., 2].min(), 3)
        out["body_width_m"] = r(body[..., 1].max() - body[..., 1].min(), 3)
        half_deep = (body[..., 2].max() - body[..., 2].min()) / 2
        height = -(body[..., 2].max() + body[..., 2].min()) / 2 / half_deep  # the wing root is at height 0
        out["wing"]["position"] = "high" if height > 0.5 else "low" if height < -0.5 else "middle"
        notes.append(f"The wing sits {out['wing']['position']} on the body. Correct wing.position if that looks wrong.")
    if group(parts, "fin") is None:
        notes.append("No part called 'fin', so the sideways check is off.")
    elif body is None:
        notes.append("No part called 'body', so its depth is unknown and the sideways check is off.")
    else:
        fin = outline(parts, "fin", floor=min(tail["front"][1], 0.0))  # what is below the tail is inside the body
        out["fin"] = {"height_m": r(fin["height"], 3), "chord_m": r((fin["root"] + fin["tip"]) / 2), "x_m": r((fin["front"][0] + fin["tip_front"][0]) / 2)}
    for which, s in (("wing", wing), ("tail", tail)):
        if s["stray"] > STRAIGHT:
            notes.append(f"The {which}'s outline is not a straight taper (off by {s['stray'] * 100:.0f}% of chord). Aeronaut only "
                         "knows straight tapers, so it checked the nearest one.")
    if abs(tail["tip"] - tail["root"]) > 0.05 * tail["root"]:
        notes.append("The tail is tapered. Aeronaut uses one tail chord, so it took the average.")
    if real:
        notes.append("Weights: marked as real. Balance point and inertia treat each part as one even material.")
    else:
        unsure += ["parts", "pitch_inertia_kg_m2"]
        notes.append("Weights: listed as guesses. Use --real-weights once they come from weighed or datasheet parts.")
    if unsure:
        out["assumed"] = unsure
    return out, notes


def main(args=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("model")
    p.add_argument("out")
    p.add_argument("--speed", type=float, required=True)
    p.add_argument("--thrust", type=float)
    p.add_argument("--drag-area", type=float, help="body drag area in m2, needed for the thrust check to pass")
    p.add_argument("--name")
    p.add_argument("--airfoil")
    p.add_argument("--real-weights", action="store_true")
    a = p.parse_args(args)
    try:
        d, notes = design(read(a.model), a.speed, a.name, a.thrust, a.airfoil, a.real_weights, a.drag_area)
        result = referee.check(spec.parse(d))
    except (ModelError, spec.SpecError) as e:
        sys.exit(f"Not checked: {e}")
    folder = pathlib.Path(a.out)
    folder.mkdir(parents=True, exist_ok=True)
    text = report.render(result) + "\n\n## Measured from the 3D model\n\n" + "\n".join(f"- {n}" for n in notes) + "\n"
    (folder / "design.json").write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
    (folder / "report.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
