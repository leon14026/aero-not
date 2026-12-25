"""Turn a design file into STEP files that CAD and flow-simulation programs can open.

Usage: pip install -r requirements-cad.txt
       python scripts/export_cad.py examples/trainer.json out/

Writes <name>-aircraft.step (wing, tail and fin as solids, for CAD or 3D Builds) and
<name>-air.step (half the aircraft cut out of a block of air, for Ansys Fluent).
Millimetres. x points back, y to the right wing tip, z up, from the front edge of the wing root.
"""
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import cadquery as cq
import numpy as np

from aeronot import physics, spec

EDGE_MM = 1.0  # back edges are opened up to this thickness: a knife edge would use up the cell limit
AHEAD, BEHIND, AROUND = 10.0, 15.0, 10.0  # size of the air block, in metres


def section(name, chord, twist_deg, x, y, z, upright=False):
    """A closed airfoil wire in millimetres, turned nose-up about its front edge."""
    points = physics.airfoil(name).repanel(n_points_per_side=60).coordinates * chord * 1000
    top = int(np.argmin(points[:, 0]))
    gap = points[0, 1] - points[-1, 1]
    if gap < EDGE_MM:  # open the back edge gradually, half up and half down
        side = np.where(np.arange(len(points)) <= top, 0.5, -0.5)
        points[:, 1] += side * (EDGE_MM - gap) * points[:, 0] / (chord * 1000)
    a = math.radians(twist_deg)
    u, v = points[:, 0], points[:, 1]
    along, up = u * math.cos(a) + v * math.sin(a), -u * math.sin(a) + v * math.cos(a)
    place = (lambda p, q: cq.Vector(x * 1000 + p, q, z * 1000)) if upright else \
            (lambda p, q: cq.Vector(x * 1000 + p, y * 1000, z * 1000 + q))
    ring = [place(p, q) for p, q in zip(along, up)]
    curve = cq.Edge.makeSpline(ring)
    return cq.Wire.assembleEdges([curve, cq.Edge.makeLine(ring[-1], ring[0])])


def halves(d):
    """The right half of the wing and of the tail, as solids."""
    half = d["wing.span_m"] / 2
    tip = (half * math.tan(math.radians(d["wing.sweep_deg"])), half, half * math.tan(math.radians(d["wing.dihedral_deg"])))
    wing = cq.Solid.makeLoft([
        section(d["wing.airfoil"], d["wing.root_chord_m"], d["wing.incidence_deg"], 0, 0, 0),
        section(d["wing.airfoil"], d["wing.tip_chord_m"], d["wing.incidence_deg"] - d["wing.washout_deg"], *tip)], True)
    tail = cq.Solid.makeLoft([section(d["tail.airfoil"], d["tail.chord_m"], d["tail.incidence_deg"], d["tail.x_m"], y, d["tail.z_m"])
                              for y in (0, d["tail.span_m"] / 2)], True)
    return wing, tail


def aircraft(d):
    parts = cq.Assembly(name="aircraft")
    for name, right in zip(("wing", "tail"), halves(d)):
        whole = right.fuse(right.mirror("XZ")).clean()
        parts.add(cq.Workplane(obj=whole), name=name)
    if d["fin.height_m"]:
        base = physics.fin_base(d)
        fin = cq.Solid.makeLoft([section("naca0010", d["fin.chord_m"], 0, d["fin.x_m"], 0, z, upright=True)
                                 for z in (base, base + d["fin.height_m"])], True)
        parts.add(cq.Workplane(obj=fin), name="fin")
    return parts


def air(d):
    """Half a block of air with the right half of the wing and tail cut out. The flat side at y = 0 is the mirror."""
    end = d["tail.x_m"] + d["tail.chord_m"]
    block = cq.Workplane("XY").box((AHEAD + BEHIND + end) * 1000, AROUND * 1000, 2 * AROUND * 1000, centered=(False, False, True)) \
        .translate((-AHEAD * 1000, 0, 0))
    for solid in halves(d):
        block = block.cut(cq.Workplane(obj=solid))
    return block


def main(path, folder):
    d, folder = spec.load(path), pathlib.Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    name = pathlib.Path(path).stem
    aircraft(d).export(str(folder / f"{name}-aircraft.step"))
    cq.exporters.export(air(d), str(folder / f"{name}-air.step"))
    print(f"Wrote {name}-aircraft.step and {name}-air.step to {folder}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
