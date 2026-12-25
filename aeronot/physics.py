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
ALPHAS = np.arange(-6.0, 20.01, 0.25)


def airfoil(name):
    af = asb.Airfoil(name)
    if af.coordinates is None or len(af.coordinates) < 10:
        raise SpecError([f"Airfoil '{name}' was not found. Use a NACA number such as naca2412, "
                         "or a name from the UIUC airfoil database."], [])
    return af


def build(d, tail_trim=0.0):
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
    return asb.Airplane(name="design", xyz_ref=[d["cg_x_m"], 0, 0], wings=[wing, tail],
                        s_ref=wing.area(), c_ref=wing.mean_aerodynamic_chord(), b_ref=d["wing.span_m"])


GEOMETRY = ("cg_x_m", "wing.span_m", "wing.root_chord_m", "wing.tip_chord_m", "wing.sweep_deg", "wing.dihedral_deg",
            "wing.incidence_deg", "wing.washout_deg", "wing.airfoil", "tail.span_m", "tail.chord_m", "tail.x_m",
            "tail.z_m", "tail.incidence_deg", "tail.airfoil")


def lattice(d, alpha, trim):
    """Lift, pitching moment and induced drag coefficients. They depend on shape and angle only,
    not on mass, speed or altitude, so repeated shapes are remembered."""
    return np.array(_lattice(tuple(d[k] for k in GEOMETRY), float(alpha), float(trim)))


@lru_cache(maxsize=128)
def _lattice(shape, alpha, trim):
    r = asb.VortexLatticeMethod(
        airplane=build(dict(zip(GEOMETRY, shape)), trim), op_point=asb.OperatingPoint(velocity=10.0, alpha=alpha),
        spanwise_resolution=SPANWISE, chordwise_resolution=CHORDWISE).run()
    return float(r["CL"]), float(r["Cm"]), float(r["CD"])


def polar(name, re, alphas=ALPHAS):
    r = airfoil(name).get_aero_from_neuralfoil(alpha=alphas, Re=float(re), mach=0.0, model_size="xlarge",
                                              include_360_deg_effects=False)
    return np.ravel(r["CL"]), np.ravel(r["CD"])


def clmax_2d(name, re):
    return float(np.max(polar(name, re, ALPHAS[ALPHAS >= 4])[0]))


def profile_cd(name, re, cl):
    """Friction drag of an airfoil at a given lift, below its stall."""
    cls, cds = polar(name, re)
    top, bottom = int(np.argmax(cls)), int(np.argmin(cls[:25]))
    cl = min(max(cl, cls[bottom]), cls[top])
    return float(np.interp(cl, cls[bottom:top + 1], cds[bottom:top + 1]))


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
    sm = -da[1] / da[0] * 100

    # Stall speed. It depends on Reynolds number, which depends on speed, so iterate.
    # Each pass cuts the error by about ten, so four is plenty.
    v_stall = v
    for _ in range(4):
        clmax = rules.WING_CLMAX_FACTOR * clmax_2d(d["wing.airfoil"], v_stall * c / nu) \
            * math.cos(math.radians(d["wing.sweep_deg"]))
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
        "cl_cruise": cl_need, "cl_max": clmax, "lift_slope_per_deg": da[0],
        "gust_factor": gust_factor,
        "alpha_cruise_deg": float(alpha), "tail_trim_deg": float(trim),
        "static_margin_pct": float(sm), "neutral_point_x_m": d["cg_x_m"] + float(sm) / 100 * c,
        "stall_speed_ms": v_stall, "drag_n": cd * q * s, "lift_to_drag": cl_need / cd,
        "drag_induced_n": cd_induced * q * s, "drag_friction_n": (cd_wing + cd_tail) * q * s, "drag_body_n": cd_extra * q * s,
    }
