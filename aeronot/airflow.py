"""The airflow pictures: streamlines over the aircraft, and a slice through the wing.

For looking at, not for judging: nothing here decides a label.
Streamlines: the same vortex lattice as the labels. Slice: a source-and-vortex panel method (Hess and Smith),
with the wing section turned until it lifts as much as that part of the wing does in the lattice.
Neither knows about friction, so there is no wake and no flow breaking away.
"""
import math

import aerosandbox as asb
import numpy as np

from . import physics

STATIONS = {"near the body": 0.12, "halfway out": 0.5, "near the tip": 0.88}
WIDE, TALL = 121, 61               # points in the slice picture
VIEW = (-0.7, 1.9, -0.65, 0.65)    # its edges, in chords from the wing's front edge
PANELS = 60                        # per side of the section


class Section:
    """Air without friction around one airfoil, on a chord of 1."""

    def __init__(self, coordinates):
        self.nodes = coordinates[::-1]  # from the back edge, forward underneath, back over the top
        self.start, step = self.nodes[:-1], np.diff(self.nodes, axis=0)
        self.length = np.hypot(*step.T)
        self.along = step / self.length[:, None]
        self.out = np.stack([-self.along[:, 1], self.along[:, 0]], 1)
        self.middle = self.start + step / 2 + 1e-9 * self.out
        source, vortex = self._influence(self.middle)
        n = len(self.length)
        self.normal = np.einsum("ijk,ik->ij", source, self.out), np.einsum("ijk,ik->i", vortex, self.out)
        self.tangent = np.einsum("ijk,ik->ij", source, self.along), np.einsum("ijk,ik->i", vortex, self.along)
        # No flow through any panel, and the same speed leaving above and below the back edge.
        self.matrix = np.zeros((n + 1, n + 1))
        self.matrix[:n, :n], self.matrix[:n, n] = self.normal
        self.matrix[n, :n] = self.tangent[0][0] + self.tangent[0][-1]
        self.matrix[n, n] = self.tangent[1][0] + self.tangent[1][-1]

    def _influence(self, points):
        """Velocity at each point from each panel at unit strength: sources, then vortices."""
        gap = points[:, None] - self.start[None]
        x, z = np.einsum("ijk,jk->ij", gap, self.along), np.einsum("ijk,jk->ij", gap, self.out)
        near, far = x ** 2 + z ** 2, (x - self.length) ** 2 + z ** 2
        u = np.log(np.maximum(near, 1e-18) / np.maximum(far, 1e-18)) / (4 * np.pi)
        w = (np.arctan2(z, x - self.length) - np.arctan2(z, x)) / (2 * np.pi)
        turn = lambda a, b: a[..., None] * self.along + b[..., None] * self.out
        return turn(u, w), turn(w, -u)

    def solve(self, alpha_deg):
        self.stream = np.array([math.cos(math.radians(alpha_deg)), math.sin(math.radians(alpha_deg))])
        right = np.append(-self.out @ self.stream, -(self.along[0] + self.along[-1]) @ self.stream)
        answer = np.linalg.solve(self.matrix, right)
        self.sources, self.vortex = answer[:-1], answer[-1]
        self.cl = 2 * self.vortex * self.length.sum()
        return self

    def solve_for_lift(self, cl):
        """Turn the section until it makes this lift. Lift follows a sine curve exactly, so two tries give it."""
        a, b = self.solve(0).cl, self.solve(90).cl  # cl = a cos + b sin
        size, shift = math.hypot(a, b), math.atan2(a, b)
        self.alpha = math.degrees(math.asin(max(-1.0, min(1.0, cl / size))) - shift)
        return self.solve(self.alpha)

    def velocity(self, points):
        source, vortex = self._influence(points)
        return self.stream + np.einsum("ijk,j->ik", source, self.sources) + self.vortex * vortex.sum(1)

    def surface_speed(self):
        """Signed speed along the surface, at the middle of each panel."""
        return self.along @ self.stream + self.tangent[0] @ self.sources + self.vortex * self.tangent[1]


def section(name):
    c = physics.airfoil(name).repanel(n_points_per_side=PANELS).coordinates.astype(float)
    return Section(c)


def inside(points, outline):
    """Which points lie within the closed outline (counts edge crossings)."""
    a, b = outline, np.roll(outline, -1, axis=0)
    x, y = points[:, :1], points[:, 1:]
    crosses = (a[:, 1] > y) != (b[:, 1] > y)
    rise = np.where(b[:, 1] == a[:, 1], 1e-30, b[:, 1] - a[:, 1])
    return (crosses & (x < (b[:, 0] - a[:, 0]) * (y - a[:, 1]) / rise + a[:, 0])).sum(1) % 2 == 1


def slice_picture(d, n, parts, where):
    """Speed and pressure on a grid around the wing, in the air's own axes (air comes from the left)."""
    push, places = parts["wing_right"]
    spans = [abs(p[1]) / (d["wing.span_m"] / 2) for p in places]
    edges = (1 - np.cos(np.linspace(0, np.pi, physics.CHORDWISE + 1))) / 2
    lift = np.array(push) @ np.diff(edges)
    s = section(d["wing.airfoil"]).solve_for_lift(float(np.interp(STATIONS[where], spans, lift)))
    v, rho = d["cruise_speed_ms"], n["air_density_kg_m3"]
    a = math.radians(s.alpha)
    to_air = np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])  # section axes -> air axes
    shape = s.nodes @ to_air.T
    gx, gy = np.meshgrid(np.linspace(*VIEW[:2], WIDE), np.linspace(VIEW[3], VIEW[2], TALL))
    grid = np.stack([gx.ravel(), gy.ravel()], 1)
    points = grid @ to_air
    # Grid points in the wing, or touching it, take the value just off the nearest bit of surface.
    gap = ((points[:, None] - s.middle[None]) ** 2).sum(-1)
    nearest = gap.argmin(1)
    close = inside(points, s.nodes) | (gap.min(1) < 0.004 ** 2)
    points = np.where(close[:, None], s.middle[nearest] + 0.004 * s.out[nearest], points)
    speed = np.hypot(*s.velocity(points).T)
    lines, here = [], np.stack([np.full(17, VIEW[0]), np.linspace(-0.6, 0.6, 17)], 1) @ to_air
    step = 0.02
    for _ in range(131):
        lines.append(here @ to_air.T)
        half = s.velocity(here)
        half = s.velocity(here + step / 2 * half / np.hypot(*half.T)[:, None])
        here = here + step * half / np.hypot(*half.T)[:, None]
    surface = np.abs(s.surface_speed())
    return {"where": where, "view": list(VIEW), "wide": WIDE, "tall": TALL, "angle_deg": s.alpha, "lift": s.cl,
            "outline": np.round(shape, 5).tolist(), "lines": np.round(np.moveaxis(np.array(lines), 0, 1), 4).tolist(),
            "speed": np.round(speed * v, 4).tolist(), "pressure": np.round(0.5 * rho * v ** 2 * (1 - speed ** 2), 3).tolist(),
            "cruise_speed": v, "fastest": float(surface.max() * v), "cp_scale": 0.5 * rho * v ** 2}


def streamlines(d, n):
    """Lines the air follows past the wing and tail: [[x, y, z, speed in m/s], ...] for each."""
    lattice = asb.VortexLatticeMethod(
        airplane=physics.build(d, n["tail_trim_deg"], True),
        op_point=asb.OperatingPoint(velocity=d["cruise_speed_ms"], alpha=n["alpha_cruise_deg"]),
        spanwise_resolution=physics.SPANWISE, chordwise_resolution=physics.CHORDWISE)
    lattice.run()
    half, chord = d["wing.span_m"] / 2, n["mean_chord_m"]
    rise = math.tan(math.radians(d["wing.dihedral_deg"]))
    sweep = math.tan(math.radians(d["wing.sweep_deg"]))
    ahead, end = 1.0 * chord, d["tail.x_m"] + d["tail.chord_m"] + 1.2 * chord
    tilt = math.tan(math.radians(n["alpha_cruise_deg"]))
    seeds = [[abs(y) * half * sweep - ahead, y * half, abs(y) * half * rise + h * chord - ahead * tilt]
             for y in np.linspace(-1.02, 1.02, 18) for h in (-0.09, 0.12)]
    steps = 90
    paths = np.moveaxis(lattice.calculate_streamlines(np.array(seeds), n_steps=steps, length=ahead + end), 1, 2)
    speed = np.linalg.norm(lattice.get_velocity_at_points(paths.reshape(-1, 3)), axis=1).reshape(len(seeds), steps, 1)
    return np.round(np.concatenate([paths, speed], 2), 4).tolist()


def pictures(d, n, where="halfway out"):
    """Everything the page draws, or None where it would mislead (see physics.loads)."""
    if physics.loads(d, n) is None:
        return None
    parts = physics._run(d, n["alpha_cruise_deg"], n["tail_trim_deg"])[1]
    return {"stations": list(STATIONS), "slice": slice_picture(d, n, parts, where), "lines": streamlines(d, n),
            "cruise_speed": d["cruise_speed_ms"]}
