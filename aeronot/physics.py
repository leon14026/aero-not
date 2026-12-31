"""The aerodynamics. Every number in a report starts here, never in a chat.

Wing and tail lift, induced drag and stability: AeroSandbox vortex lattice method.
Airfoil friction drag and stall: NeuralFoil (a trained model that mimics XFoil).
"""
import math
from functools import lru_cache

import aerosandbox as asb
import numpy as np

from . import rules
from .spec import SpecError

G = 9.80665
SPANWISE, CHORDWISE = 8, 6         # vortex lattice panels per section
SLIP_DEG = 5.0                     # the sideways push: air arriving from 5 degrees to one side
ALPHAS = np.arange(-6.0, 20.01, 0.25)


def airfoil(name):
    af = asb.Airfoil(name)
    if af.coordinates is None or len(af.coordinates) < 10:
        raise SpecError([f"Airfoil '{name}' was not found. Use a NACA number such as naca2412, "
                         "or a name from the UIUC airfoil database."], [])
    return af


def fin_base(d):
    """Height of the fin's bottom edge. It stands on the tail, unless the tail is carried by the fin (T-tail or cross)."""
    height = d["tail.z_m"]
    return 0.0 if height > 0.5 * d["fin.height_m"] else height


def build(d, tail_trim=0.0, with_fin=False):
    half = d["wing.span_m"] / 2
    tip_x = half * math.tan(math.radians(d["wing.sweep_deg"]))
    tip_z = half * math.tan(math.radians(d["wing.dihedral_deg"]))
    wa, ta = airfoil(d["wing.airfoil"]), airfoil(d["tail.airfoil"])
    wing = asb.Wing(name="wing", symmetric=True, xsecs=[
        asb.WingXSec([0, 0, 0], chord=d["wing.root_chord_m"], twist=d["wing.incidence_deg"], airfoil=wa),
        asb.WingXSec([tip_x, half, tip_z], chord=d["wing.tip_chord_m"],
                     twist=d["wing.incidence_deg"] - d["wing.washout_deg"], airfoil=wa)])
    twist = d["tail.incidence_deg"] + tail_trim
    tail = asb.Wing(name="tail", symmetric=True, xsecs=[
        asb.WingXSec([d["tail.x_m"], y, d["tail.z_m"]], chord=d["tail.chord_m"], twist=twist, airfoil=ta)
        for y in (0, d["tail.span_m"] / 2)])
    wings = [wing, tail]
    if with_fin and d["fin.height_m"]:
        base = fin_base(d)
        wings.append(asb.Wing(name="fin", symmetric=False, xsecs=[
            asb.WingXSec([d["fin.x_m"], 0, z], chord=d["fin.chord_m"], airfoil=asb.Airfoil("naca0010"))
            for z in (base, base + d["fin.height_m"])]))
    return asb.Airplane(name="design", xyz_ref=[d["cg_x_m"], 0, 0], wings=wings,
                        s_ref=wing.area(), c_ref=wing.mean_aerodynamic_chord(), b_ref=d["wing.span_m"])


GEOMETRY = ("cg_x_m", "wing.span_m", "wing.root_chord_m", "wing.tip_chord_m", "wing.sweep_deg", "wing.dihedral_deg",
            "wing.incidence_deg", "wing.washout_deg", "wing.airfoil", "tail.span_m", "tail.chord_m", "tail.x_m",
            "tail.z_m", "tail.incidence_deg", "tail.airfoil", "fin.height_m", "fin.chord_m", "fin.x_m")


def lattice(d, alpha, trim, pitch_rate=0.0):
    """Lift, pitching moment and induced drag coefficients. They depend on shape and angle only,
    not on mass, speed or altitude, so repeated shapes are remembered."""
    return np.array(_run(d, alpha, trim, pitch_rate)[0][:3])


def _run(d, alpha, trim, pitch_rate=0.0, slip=0.0):
    # Flying straight, the fin carries no load. Leaving it out keeps the pitch results separate from it.
    shape = tuple(d[k] if slip or not k.startswith("fin.") else None for k in GEOMETRY)
    return _lattice(shape, float(alpha), float(trim), float(pitch_rate), float(slip))


@lru_cache(maxsize=128)
def _lattice(shape, alpha, trim, pitch_rate, slip):
    vlm = asb.VortexLatticeMethod(
        airplane=build(dict(zip(GEOMETRY, shape)), trim, with_fin=slip != 0),
        op_point=asb.OperatingPoint(velocity=10.0, alpha=alpha, beta=slip, q=pitch_rate),
        spanwise_resolution=SPANWISE, chordwise_resolution=CHORDWISE)
    r = vlm.run()
    return tuple(float(r[k]) for k in ("CL", "Cm", "CD", "Cn")), panel_loads(vlm)


def panel_loads(vlm):
    """How hard each panel pushes, as pressure difference / oncoming air pressure (positive: up, or to the
    right for the fin). One table per half surface: rows from root to tip, columns from front to back."""
    out = np.asarray(vlm.normal_directions)
    out = out * np.where(np.abs(out[:, 2]) > 1e-6, np.sign(out[:, 2]), np.sign(out[:, 1]))[:, None]  # always up, or right
    push = np.sum(vlm.forces_geometry * out, axis=1) / vlm.areas
    push = push / float(vlm.op_point.dynamic_pressure())
    halves = push.reshape(-1, SPANWISE, CHORDWISE)
    where = np.asarray(vlm.vortex_centers).reshape(-1, SPANWISE, CHORDWISE, 3)
    names = ("wing_right", "wing_left", "tail_right", "tail_left", "fin")
    return {name: (tuple(map(tuple, h.tolist())), tuple(w[:, 0].tolist())) for name, h, w in zip(names, halves, where)}


def strips(d, alpha, trim):
    """(place along the half span from 0 to 1, lift coefficient) for each strip of the right wing."""
    push, _ = _run(d, alpha, trim)[1]["wing_right"]
    edges = (1 - np.cos(np.linspace(0, np.pi, CHORDWISE + 1))) / 2
    side = (1 - np.cos(np.linspace(0, np.pi, SPANWISE + 1))) / 2
    return (side[1:] + side[:-1]) / 2, np.asarray(push) @ np.diff(edges)


def strip_lift(d):
    """(place, lift coefficient at zero total lift, how much it gains per unit of total lift) for each strip of the wing, with the
    tail keeping the nose level. The solver is linear, so three runs give every other one."""
    base, up, tail = (lattice(d, a, t) for a, t in ((0, 0), (4, 0), (0, 4)))
    at = np.linalg.inv([(up - base)[:2] / 4, (tail - base)[:2] / 4]).T  # (angle, tail) for a unit of (lift, moment)
    where, zero = strips(d, 0, 0)
    turn = np.array([strips(d, 4, 0)[1] - zero, strips(d, 0, 4)[1] - zero]) / 4
    return where, zero - (at @ base[:2]) @ turn, at[:, 0] @ turn


def first_stall(start, gain, limit):
    """Total lift coefficient at which the first strip of a wing reaches its airfoil's limit: the critical section method (NACA
    TN 1270, NACA Report 572). The wing as a whole gives out at about that point."""
    rising = gain > 1e-6
    return float(np.min((limit - start)[rising] / gain[rising])) if rising.any() else 0.0


def short_period(z_alpha, m_alpha, m_q, m_alpha_dot):
    """(stiffness, damping) of the quick nose-up, nose-down motion, from the usual two-equation model:
    x'' + damping x' + stiffness x = 0. All inputs are per second or per second squared, normally negative."""
    return m_q * z_alpha - m_alpha, -(m_q + m_alpha_dot + z_alpha)


def motion(d, n):
    """How the nose moves after a bump. None if neither length nor pitch inertia is given."""
    if d["length_m"] is None and d["pitch_inertia_kg_m2"] is None:
        return None
    s, c, v, m = n["wing_area_m2"], n["mean_chord_m"], d["cruise_speed_ms"], d["mass_kg"]
    q = 0.5 * n["air_density_kg_m3"] * v ** 2
    cl_alpha = math.degrees(n["lift_slope_per_deg"])
    cm_q = (lattice(d, 0, 0, 1.0)[1] - lattice(d, 0, 0)[1]) / (c / (2 * 10.0))
    # The tail feels the wing's downwash a moment late, which adds damping (standard textbook estimate).
    ar_tail = d["tail.span_m"] / d["tail.chord_m"]
    tail_slope = 2 * math.pi * ar_tail / (2 + math.sqrt(ar_tail ** 2 + 4))
    arm = d["tail.x_m"] + d["tail.chord_m"] / 4 - d["cg_x_m"]
    downwash = min(2 * cl_alpha / (math.pi * n["aspect_ratio"]), 0.8)
    cm_alpha_dot = -2 * tail_slope * d["tail.span_m"] * d["tail.chord_m"] / s * (arm / c) ** 2 * downwash

    def solve(margin_pct, spread, damping):
        if d["pitch_inertia_kg_m2"] is not None:
            inertia = d["pitch_inertia_kg_m2"] * spread
        else:
            inertia = m * (rules.GYRATION[1] * spread ** 0.5 * d["length_m"] / 2) ** 2
        rate = q * s * c / inertia
        return short_period(-q * s * cl_alpha / (m * v), -rate * cl_alpha * margin_pct / 100,
                            rate * cm_q * damping * c / (2 * v), rate * cm_alpha_dot * damping * c / (2 * v))

    low, best, high = rules.GYRATION
    known = rules.INERTIA_PARTS if d.get("inertia_from_parts") else rules.INERTIA_KNOWN
    spreads = known if d["pitch_inertia_kg_m2"] is not None else ((low / best) ** 2, 1.0, (high / best) ** 2)
    sm = n["static_margin_pct"]
    corners = [solve(margin, spread, damping) for margin in (n["static_margin_low_pct"], sm, n["static_margin_high_pct"])
               for spread in spreads for damping in (rules.PITCH_DAMPING[0], 1.0, rules.PITCH_DAMPING[1])]
    stiffness, drag = solve(sm, 1.0, 1.0)

    def speed(k):  # negative means the nose runs away instead of coming back
        return math.copysign(math.sqrt(abs(k)), k)

    ratios = [b / (2 * math.sqrt(k)) for k, b in corners if k > 0]
    stable = stiffness > 0
    slowest = drag / 2 - math.sqrt(max(drag ** 2 / 4 - stiffness, 0.0))
    settle = 3 / slowest if stable and slowest > 0 else float("nan")
    return {"speed": (min(speed(k) for k, _ in corners), speed(stiffness), max(speed(k) for k, _ in corners)),
            "damping": (min(ratios), drag / (2 * math.sqrt(stiffness)), max(ratios)) if stable
            else (float("nan"),) * 3,
            "settle_s": settle, "curve": curve(stiffness, drag, settle)}


def curve(stiffness, drag, settle, points=61):
    """[time, nose angle] after a bump that lifts the nose by 1, best guess."""
    end = min(max(1.3 * settle, 0.5), 6.0) if settle == settle else 1.0
    half, inside = drag / 2, drag ** 2 / 4 - stiffness
    out = []
    for i in range(points):
        t = end * i / (points - 1)
        if inside < 0:
            w = math.sqrt(-inside)
            y = math.exp(-half * t) * (math.cos(w * t) + half / w * math.sin(w * t))
        else:
            w = max(math.sqrt(inside), 1e-6)
            y = ((w + half) * math.exp((w - half) * t) + (w - half) * math.exp(-(w + half) * t)) / (2 * w)
        if abs(y) > 3:
            break
        out.append([t, y])
    return out


def straighten(d, n):
    """Yaw stiffness as % of the textbook target (low, best, high). None if the fin was not described."""
    if d["fin.height_m"] is None:
        return None
    fin = _run(d, 0, 0, slip=SLIP_DEG)[0][3] / SLIP_DEG
    body = [math.radians(1.3 * fill * d["length_m"] * d["body_depth_m"] ** 2 / (n["wing_area_m2"] * d["wing.span_m"]))
            for fill in rules.BODY_FILL]
    weak, middle, strong = sorted(fin * f for f in rules.FIN_LIFT)
    return tuple(x / rules.YAW_TARGET_PER_DEG * 100 for x in (weak - body[2], middle - body[1], strong - body[0]))


def loads(d, n):
    """Where the air pushes on each surface, for the coloured picture. None where the picture would mislead:
    no steady flight, or a wing already past its stall."""
    alpha, trim = n["alpha_cruise_deg"], n["tail_trim_deg"]
    if abs(alpha) >= 25 or abs(trim) >= 25 or n["cl_cruise"] >= n["cl_max"]:
        return None
    edges = (1 - np.cos(np.linspace(0, np.pi, CHORDWISE + 1))) / 2

    def picture(slip):
        out = {}
        for name, (push, where) in _run(d, alpha, trim, slip=slip)[1].items():
            size = d["fin.height_m"] if name == "fin" else d[name.split("_")[0] + ".span_m"] / 2
            out[name] = {"span": [abs(p[2 if name == "fin" else 1]) / size for p in where], "push": push}
        return out

    return {"chord": ((edges[1:] + edges[:-1]) / 2).tolist(), "slip_deg": SLIP_DEG, "cruise": picture(0.0),
            "sideways": picture(SLIP_DEG) if d["fin.height_m"] is not None else None}


def polar(name, re, alphas=ALPHAS):
    r = airfoil(name).get_aero_from_neuralfoil(alpha=alphas, Re=float(re), mach=0.0, model_size="xlarge",
                                              include_360_deg_effects=False)
    return np.ravel(r["CL"]), np.ravel(r["CD"])


def clmax_2d(name, re):
    return float(np.max(polar(name, re, ALPHAS[ALPHAS >= 4])[0]))


@lru_cache(maxsize=1024)
def _clmax_step(name, step):
    return clmax_2d(name, 1.05 ** step)


def clmax_near(name, re):
    """clmax_2d read between fixed Reynolds numbers 5% apart, which are remembered: much quicker when a design is run many times."""
    at = math.log(re) / math.log(1.05)
    step = math.floor(at)
    return _clmax_step(name, step) + (_clmax_step(name, step + 1) - _clmax_step(name, step)) * (at - step)


def profile_cd(name, re, cl):
    """Friction drag of an airfoil at a given lift, below its stall."""
    cls, cds = polar(name, re)
    top, bottom = int(np.argmax(cls)), int(np.argmin(cls[:25]))
    cl = min(max(cl, cls[bottom]), cls[top])
    return float(np.interp(cl, cls[bottom:top + 1], cds[bottom:top + 1]))


def stability_losses(d, s, c, lift_slope):
    """Static margin lost to the body and the propeller, in % of chord: NACA Report 711, equation 1 with its propeller term.
    body and prop are None where the design does not give enough to work them out, and a wider range is used."""
    out = {"body": None, "prop": None, "help": 0.0, "per_m": 0.0}
    per_volume = 100 / (s * c * lift_slope)
    nose = None
    if d["length_m"] is not None:
        nose = max(d["tail.x_m"] + d["tail.chord_m"], (d["fin.x_m"] or 0) + (d["fin.chord_m"] or 0)) - d["length_m"]
    width = d["body_width_m"] or d["body_depth_m"]
    if nose is not None and width:
        place = 100 * (d["wing.root_chord_m"] / 4 - nose) / d["length_m"]
        out["body"] = float(np.interp(place, *rules.BODY_FACTOR)) * width ** 2 * d["length_m"] * per_volume
    size, spot = d["power.prop_diameter_in"], d["power.prop_x_m"]
    if spot is None:
        spot = nose
    if size is not None and spot is not None:
        pull = rules.PROP_FACTOR * (d["power.motors"] or 1) * (size * 0.0254) ** 2 * per_volume
        # Behind the balance point it helps. The report did not test that and one drone in flight showed it (docs/WHOLE_AIRCRAFT.md),
        # so it only raises the top of the range: the best guess and the low end give no credit for it.
        out["help"] = max(pull * (spot - d["cg_x_m"]), 0.0)
        out["prop"], out["per_m"] = max(pull * (d["cg_x_m"] - spot), 0.0), pull if spot < d["cg_x_m"] else 0.0
    if out["body"] is None:
        least, best, most = rules.LOSS_UNKNOWN_PTS
        known = out["prop"] or 0.0
        return out | {"least": least - out["help"], "best": max(best, known), "most": max(most, known - rules.SM_LOW_PTS)}
    prop = (out["prop"],) * 3 if out["prop"] is not None else rules.PROP_UNKNOWN_PTS
    most = out["body"] + prop[2] - rules.SM_LOW_PTS
    if out["prop"] is None:  # not knowing it should not add up to more than anything measured
        most = min(most, max(rules.LOSS_UNKNOWN_PTS[2], out["body"] - rules.SM_LOW_PTS))
    return out | {"least": max(out["body"] + prop[0] - rules.SM_HIGH_PTS, 0.0) - out["help"], "best": out["body"] + prop[1], "most": most}


def analyse(d):
    """Best-guess numbers for one design in level flight."""
    atmo = asb.Atmosphere(altitude=d["altitude_m"])
    rho, nu = float(atmo.density()), float(atmo.kinematic_viscosity())
    v, weight = d["cruise_speed_ms"], d["mass_kg"] * G
    plane = build(d)
    s, c = float(plane.s_ref), float(plane.c_ref)
    ar = d["wing.span_m"] ** 2 / s
    q = 0.5 * rho * v ** 2
    cl_need = weight / (q * s)

    # Find the angle of attack and tail angle that give level, balanced flight.
    base, up, tail = (lattice(d, a, t) for a, t in ((0, 0), (4, 0), (0, 4)))
    da, dt = (up - base) / 4, (tail - base) / 4
    alpha, trim = np.linalg.solve([[da[0], dt[0]], [da[1], dt[1]]], [cl_need - base[0], -base[1]])
    usable = abs(alpha) < 25 and abs(trim) < 25
    cd_induced = lattice(d, alpha, trim)[2] if usable else float("nan")
    solver_sm = -da[1] / da[0] * 100
    losses = stability_losses(d, s, c, math.degrees(da[0]))
    sm, sm_low, sm_high = (solver_sm - losses[k] for k in ("best", "most", "least"))

    # Stall speed. It depends on Reynolds number, which depends on speed, so iterate.
    # Each pass cuts the error by about ten, so four is plenty.
    v_stall = v
    where, start, gain = strip_lift(d)
    chords = np.linspace(d["wing.tip_chord_m"], d["wing.root_chord_m"], 3 if d["wing.tip_chord_m"] < d["wing.root_chord_m"] else 1)
    camber = 100 * float(airfoil(d["wing.airfoil"]).max_camber())
    for _ in range(4):
        limit = np.interp(1 - where, np.linspace(0, 1, len(chords)), [clmax_near(d["wing.airfoil"], v_stall * x / nu) for x in chords])
        low, best, high = rules.max_lift(d["wing.airfoil"], camber, v_stall * c / nu)
        clmax = first_stall(start, gain, limit * best * math.cos(math.radians(d["wing.sweep_deg"])))
        # Never outside what any wing does: a design whose tail has to push very hard would give nonsense here.
        clmax = min(max(clmax, 0.3 * float(np.mean(limit))), 1.2 * float(np.mean(limit)))
        v_stall = math.sqrt(2 * weight / (rho * s * clmax))

    # A real gust builds up and the aircraft rises with it. Standard relief factor, FAR 23.341.
    mu = 2 * (weight / s) / (rho * G * c * math.degrees(da[0]))
    gust_factor = 0.88 * mu / (5.3 + mu)

    s_tail = d["tail.span_m"] * d["tail.chord_m"]
    cd_wing = profile_cd(d["wing.airfoil"], v * c / nu, cl_need)
    cd_tail = profile_cd(d["tail.airfoil"], v * d["tail.chord_m"] / nu, 0.0) * s_tail / s
    cd_extra = (d["extra_drag_area_m2"] or 0.0) / s
    cd = cd_induced + cd_wing + cd_tail + cd_extra
    return {
        "wing_area_m2": s, "mean_chord_m": c, "aspect_ratio": ar,
        "wing_loading_n_m2": weight / s, "air_density_kg_m3": rho,
        "reynolds_cruise": v * c / nu, "reynolds_stall": v_stall * c / nu,
        "mach": v / float(atmo.speed_of_sound()),
        "cl_cruise": cl_need, "cl_max": clmax, "cl_max_low": clmax * low / best, "cl_max_high": clmax * high / best,
        "lift_factor": best, "camber_pct": camber, "lift_slope_per_deg": da[0],
        "gust_factor": gust_factor,
        "alpha_cruise_deg": float(alpha), "tail_trim_deg": float(trim),
        "static_margin_pct": float(sm), "static_margin_low_pct": float(sm_low), "static_margin_high_pct": float(sm_high),
        "static_margin_solver_pct": float(solver_sm), "body_loss_pct": losses["body"], "prop_loss_pct": losses["prop"],
        # Moving the balance point back also moves it away from the propeller, which costs a little more.
        "static_margin_per_m": 100 / c + losses["per_m"], "neutral_point_x_m": d["cg_x_m"] + float(sm) / (100 / c + losses["per_m"]),
        "stall_speed_ms": v_stall, "drag_n": cd * q * s, "lift_to_drag": cl_need / cd,
        "drag_induced_n": cd_induced * q * s, "drag_friction_n": (cd_wing + cd_tail) * q * s, "drag_body_n": cd_extra * q * s,
    }
