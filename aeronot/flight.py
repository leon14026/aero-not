"""The numbers the flying game needs: how the aircraft answers each motion and each control.

For playing, not for judging: nothing here decides a label.
From the solver: every answer to angle, slip, roll, pitch and yaw. From the checks: weight, stall, drag, inertia.
ESTIMATES, listed in the result and shown in the game: control sizes, roll and yaw inertia, thrust with speed,
and everything after the stall.
"""
import math

import aerosandbox as asb
import numpy as np

from . import physics, power, rules

ELEVATOR_DEG = 9.0      # full stick, as the same push as turning the whole tail this far
ROLL_FULL = 0.09        # wing tip speed / flight speed at full aileron: a lively trainer
RUDDER_SHARE = 0.45     # a full rudder turns the nose as hard as this share of a 15 degree slip on the fin
ROLL_GYRATION = 0.13    # radius of gyration / span, about the roll axis


# What a failed check should feel like in the game. Each was measured in the game itself (tests/test_aeronot.py).
FEEL = {
    ("stability", "SLUGGISH"): "The nose is reluctant: the same pull lifts it less, and it drops back at once.",
    ("stability", "DYNAMIC"): "The nose answers fast and drifts. Use short taps.",
    ("stability", "CATASTROPHIC"): "Once the nose moves it keeps going. You have to catch it every time.",
    ("nose_speed", "DYNAMIC"): "The nose is slow to start and slow to stop: let go early, because it keeps swinging.",
    ("straighten", "DYNAMIC"): "The tail wags: after a gust or a turn it swings sideways well past straight before it settles.",
    ("straighten", "CATASTROPHIC"): "Nothing holds it straight. One turn or gust can swing it sideways for good.",
}


def feel(result):
    return " ".join(FEEL[k] for c in result["checks"] if c["certain"] and (k := (c["key"], c["verdict"])) in FEEL)


def derivatives(d, alpha, trim):
    """Change of each coefficient with each motion. Angles in radians, rates in the usual size-free form."""
    v, small = 10.0, 0.2

    def run(**motion):
        r = asb.VortexLatticeMethod(
            airplane=physics.build(d, trim, True), op_point=asb.OperatingPoint(velocity=v, alpha=alpha, **motion),
            spanwise_resolution=physics.SPANWISE, chordwise_resolution=physics.CHORDWISE).run()
        return np.array([float(r[k]) for k in ("CY", "Cl", "Cm", "Cn", "CL")])

    base, half, chord = run(), d["wing.span_m"] / 2, float(physics.build(d).c_ref) / 2
    slip = (run(beta=2.0) - base) / math.radians(2)
    roll, pitch, yaw = ((run(**{k: small}) - base) / (small * size / v) for k, size in (("p", half), ("q", chord), ("r", half)))
    return {"CY_beta": slip[0], "Cl_beta": slip[1], "Cn_beta": slip[3], "Cl_p": roll[1], "Cn_p": roll[3],
            "CL_q": pitch[4], "Cm_q": pitch[2], "CY_r": yaw[0], "Cl_r": yaw[1], "Cn_r": yaw[3]}


def model(d, n):
    guesses = ["how strong the controls are", "how the weight is spread sideways", "thrust at different speeds",
               "how it behaves after the stall", "the wheels"]
    s, c, b = n["wing_area_m2"], n["mean_chord_m"], d["wing.span_m"]
    base, up, tail = (physics.lattice(d, a, t) for a, t in ((0, 0), (4, 0), (0, 4)))
    per_angle, per_tail = (up - base) / 4, (tail - base) / 4  # per degree: lift, pitching moment
    trim = max(-15.0, min(15.0, n["tail_trim_deg"]))
    alpha = max(-8.0, min(12.0, (n["cl_cruise"] - base[0] - per_tail[0] * trim) / per_angle[0]))
    flown = dict(d)
    if not d["fin.height_m"]:
        # A plane nobody can steer is no game, so give it an ordinary fin and say so.
        arm = max(d["tail.x_m"] - d["cg_x_m"], 0.1)
        area = 0.035 * s * b / arm
        flown.update({"fin.height_m": math.sqrt(1.4 * area), "fin.chord_m": math.sqrt(area / 1.4), "fin.x_m": d["tail.x_m"]})
        guesses.insert(0, "a fin, because this design has none" if d["fin.height_m"] == 0 else "the fin, because none was given")
    k = {name: float(v) for name, v in derivatives(flown, alpha, trim).items()}
    fin = k["Cn_beta"] = k["Cn_beta"] * rules.FIN_LIFT[1]  # real fins pull harder than the solver says
    if d["length_m"] and d["body_depth_m"]:  # the body works against the fin
        k["Cn_beta"] -= 1.3 * rules.BODY_FILL[1] * d["length_m"] * d["body_depth_m"] ** 2 / (s * b)
    length = d["length_m"] or d["tail.x_m"] + d["tail.chord_m"] + d["wing.root_chord_m"]
    if d["pitch_inertia_kg_m2"] is not None:
        pitch = d["pitch_inertia_kg_m2"]
    else:
        pitch = d["mass_kg"] * (rules.GYRATION[1] * length / 2) ** 2
        guesses.append("how the weight is spread along the body")
    roll = d["mass_kg"] * (ROLL_GYRATION * b) ** 2

    q = 0.5 * n["air_density_kg_m3"] * d["cruise_speed_ms"] ** 2 * s
    lift = n["cl_cruise"]
    induced = physics.lattice(d, alpha, trim)[2]
    body = 0.0
    if d["extra_drag_area_m2"] is None:
        body = 0.015
        guesses.append("the drag of the body")
    total = (n["drag_n"] / q if n["drag_n"] == n["drag_n"] else induced + 0.03) + body
    per_lift = induced / max(lift ** 2, 0.02)
    thrust, curve = d["thrust_n"], None
    if d["power.motor_kv"] is not None:
        drive, rho = power.Drive(d, n["air_density_kg_m3"]), n["air_density_kg_m3"]
        speeds = np.linspace(0, 2.5 * d["cruise_speed_ms"], 26)
        curve = [[float(a), float(b)] for a, b in zip(speeds, drive.full(speeds)[0] * drive.motors)]
        thrust = max(power.available(d, d["cruise_speed_ms"], rho)[1], 0.01)
        guesses.remove("thrust at different speeds")
        guesses += power.limits(d)[1]
    if thrust is None:
        thrust = 3 * total * q
        guesses.append("the motor, sized at three times cruise drag")
    looser = (n["static_margin_solver_pct"] - n["static_margin_pct"]) / 100 * math.degrees(per_angle[0])
    return {
        "name": d["name"], "mass": d["mass_kg"], "gravity": physics.G, "density": n["air_density_kg_m3"],
        "area": s, "chord": c, "span": b, "inertia": [roll, pitch, roll + pitch],
        "cruise_speed": d["cruise_speed_ms"], "stall_speed": n["stall_speed_ms"],
        "alpha": math.radians(alpha), "trim": trim, "thrust": thrust, "thrust_curve": curve, "throttle": min(1.0, total * q / thrust),
        "CL_0": base[0] + per_tail[0] * trim, "CL_alpha": math.degrees(per_angle[0]), "CL_max": n["cl_max"],
        # The body and propeller make it less stable than the solver says. The change is made about the cruise angle, so it stays level.
        "Cm_0": base[1] + per_tail[1] * trim - looser * math.radians(alpha), "Cm_alpha": math.degrees(per_angle[1]) + looser,
        "CD_0": max(total - per_lift * lift ** 2, 0.008), "CD_lift": per_lift,
        # Full stick each way: nose up, roll right, nose right.
        "CL_elevator": -ELEVATOR_DEG * per_tail[0], "Cm_elevator": -ELEVATOR_DEG * per_tail[1],
        "Cl_aileron": -k["Cl_p"] * ROLL_FULL, "Cn_rudder": RUDDER_SHARE * math.radians(15) * max(fin, 0.02),
        **k, "guesses": guesses,
        "shape": {**{key: d[key] for key in ("wing.span_m", "wing.root_chord_m", "wing.tip_chord_m", "wing.sweep_deg",
                                             "wing.dihedral_deg", "tail.span_m", "tail.chord_m", "tail.x_m", "tail.z_m", "cg_x_m")},
                  **{key: flown[key] for key in ("fin.height_m", "fin.chord_m", "fin.x_m")},
                  "fin.z_m": physics.fin_base(flown), "length_m": length, "body_depth_m": d["body_depth_m"] or 0.1 * length},
    }
