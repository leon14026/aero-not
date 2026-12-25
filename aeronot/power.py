"""Motor, propeller and battery: thrust at any speed, and the battery power a given thrust takes.

Propeller: a formula fitted to nine APC Thin Electric propellers (8 to 11 inch) in the UIUC wind tunnel, then tried on
five from other makers. See docs/PROPULSION.md. Motor: the usual three-number model (Kv, resistance, no-load current).
"""
import math

import numpy as np

from . import rules

INCH = 0.0254
CELL_VOLTS = 3.7                   # average over a flight. A full LiPo cell starts at 4.2
CELL_OHM_AH = 0.02                 # OURS: a cell's resistance x its capacity. A 3.3 Ah cell then has 6 milliohm
FITTED = {"diameter": (8, 11), "ratio": (0.5, 0.91)}
ALLOWED = {"diameter": (7, 14), "ratio": (0.45, 0.95)}  # a little further, and the page says so


def coefficients(advance, ratio):
    """Thrust and power coefficients of a two-blade propeller. advance = speed / (turns per second x diameter),
    ratio = pitch / diameter. Below its own stall, thrust falls in a line; above it, thrust levels off."""
    j = np.asarray(advance, float)
    line = (0.0645 + 0.2083 * ratio) * (0.2792 + 0.7739 * ratio - j)
    flat = 0.0443 + 0.1132 * ratio - 0.0975 * j
    ct = np.minimum(line, flat)
    push = np.maximum(ct, 0)
    drawn_in = (np.sqrt(j * j + 8 * push / math.pi) - j) / 2  # speed the propeller adds to the air (momentum theory)
    cp = 0.9023 * push * (j + drawn_in) + 0.0026 + 0.0128 * ratio + 0.1812 * np.maximum(ct - 0.06, 0)
    return ct, cp


class Drive:
    """One motor, propeller and share of the battery. All speeds can be arrays."""
    def __init__(self, d, rho):
        g = lambda k: d["power." + k]
        self.rho, self.size, self.ratio = rho, g("prop_diameter_in") * INCH, g("prop_pitch_in") / g("prop_diameter_in")
        self.motors = int(g("motors"))
        self.kv, self.ohm, self.idle = g("motor_kv"), g("motor_resistance_ohm"), g("motor_no_load_a")
        self.volts = g("battery_cells") * CELL_VOLTS
        self.hours = g("battery_mah") / 1000
        self.battery_ohm = g("battery_cells") * CELL_OHM_AH / self.hours * self.motors  # each motor feels the others' current too
        self.torque_per_amp = 60 / (2 * math.pi * self.kv)
        kind = "apc" if d["power.prop_make"] == "apc" else "other"
        self.thrust_band, self.power_band = rules.PROP_THRUST[kind], rules.PROP_EFFICIENCY[kind]

    def prop(self, v, turns, more=1.0):
        """(thrust, torque) at a speed and turns per second. more scales both, for a propeller that grips more or less."""
        ct, cp = coefficients(np.asarray(v) / (turns * self.size), self.ratio)
        return more * ct * self.rho * turns ** 2 * self.size ** 4, more * cp * self.rho * turns ** 2 * self.size ** 5 / (2 * math.pi)

    def full(self, v, more=1.0, volts=None, battery=True):
        """At full throttle: (thrust per motor, battery amps per motor, turns per second)."""
        v = np.atleast_1d(np.asarray(v, float))
        source = self.volts if volts is None else volts
        ohm = self.ohm + (self.battery_ohm if battery else 0)
        low, high = np.full_like(v, 1.0), np.full_like(v, source * self.kv / 60)
        for _ in range(45):  # find where the motor's torque equals the propeller's
            n = (low + high) / 2
            amps = (source - n * 60 / self.kv) / ohm
            spare = (amps - self.idle) * self.torque_per_amp > self.prop(v, n, more)[1]
            low, high = np.where(spare, n, low), np.where(spare, high, n)
        return self.prop(v, n, more)[0], (source - n * 60 / self.kv) / ohm, n

    def cruise(self, v, thrust, more=1.0, efficiency=1.0, controller=None):
        """Holding a thrust: (battery watts per motor, motor amps, share of throttle, turns per second)."""
        v, thrust = np.broadcast_arrays(np.asarray(v, float), np.asarray(thrust, float))
        low, high = np.full(v.shape, 1.0), np.full(v.shape, 1000.0)
        for _ in range(50):
            n = (low + high) / 2
            short = self.prop(v, n, more)[0] < thrust
            low, high = np.where(short, n, low), np.where(short, high, n)
        torque = self.prop(v, n, more)[1] / efficiency
        amps = torque / self.torque_per_amp + self.idle
        volts = n * 60 / self.kv + amps * self.ohm
        drawn = volts * amps / (rules.CONTROLLER[1] if controller is None else controller)
        # The battery loses some too: solve drawn = (V - I R) I for the current it gives.
        inside = self.volts ** 2 - 4 * drawn * self.battery_ohm
        given = np.where(inside > 0, (self.volts - np.sqrt(np.maximum(inside, 0))) / (2 * self.battery_ohm), np.nan)
        return self.volts * given, amps, volts / (self.volts - np.nan_to_num(given) * self.battery_ohm), n


def limits(d):
    """Reasons the propeller is outside what the formula covers, and a note if it is outside what was tested."""
    size, ratio = d["power.prop_diameter_in"], d["power.prop_pitch_in"] / d["power.prop_diameter_in"]
    problems, notes = [], []
    if not ALLOWED["diameter"][0] <= size <= ALLOWED["diameter"][1]:
        problems.append(f"A {size:g} inch propeller is outside what the propeller formula covers ({ALLOWED['diameter'][0]} to {ALLOWED['diameter'][1]} inch). "
                        "Give 'thrust_n' instead.")
    elif not FITTED["diameter"][0] <= size <= FITTED["diameter"][1]:
        notes.append(f"the propeller, because {size:g} inch is a little outside the sizes tested ({FITTED['diameter'][0]} to {FITTED['diameter'][1]})")
    if not ALLOWED["ratio"][0] <= ratio <= ALLOWED["ratio"][1]:
        problems.append(f"The propeller's pitch is {ratio:.2f} of its diameter, outside what the formula covers ({ALLOWED['ratio'][0]} to {ALLOWED['ratio'][1]}). "
                        "Check that diameter and pitch are not swapped, or give 'thrust_n' instead.")
    return problems, notes


def available(d, v, rho):
    """Total full-throttle thrust at a speed: (low, best, high)."""
    drive = Drive(d, rho)
    return tuple(max(float(drive.full(v, k)[0][0]) * drive.motors, 0.0) for k in drive.thrust_band)
