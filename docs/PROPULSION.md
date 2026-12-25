# How accurate is the motor and propeller model?

## Propeller

The formula in `aeronot/power.py` was fitted to nine APC Thin Electric propellers, 8 to 11 inch with a pitch of 0.5 to 0.91 of the diameter, then tried on five propellers from other makers that it never saw. Source: J.B. Brandt, R.W. Deters, G.K. Ananda, O.D. Dantsker and M.S. Selig, UIUC Propeller Database, volume 1, University of Illinois, https://m-selig.ae.illinois.edu/props/propDB.html, read 25 December 2026. The measurements are not copied here; only our comparison is.

Real value divided by the formula. Thrust is at the same speed and turns. Efficiency is while doing the same job (the same thrust at the same speed).

| Propeller | Fitted? | Thrust, middle | Thrust, range | Efficiency, middle | Efficiency, range |
|---|---|---|---|---|---|
| APC 8x6 | yes | 1.09 | 0.98 to 1.15 | 0.96 | 0.91 to 0.97 |
| APC 9x4.5 | yes | 1.01 | 0.92 to 1.05 | 0.94 | 0.90 to 0.98 |
| APC 9x6 | yes | 1.03 | 0.92 to 1.05 | 0.98 | 0.93 to 1.03 |
| APC 10x5 | yes | 1.10 | 1.08 to 1.13 | 1.03 | 0.97 to 1.07 |
| APC 10x7 | yes | 1.00 | 0.96 to 1.02 | 1.04 | 1.00 to 1.05 |
| APC 11x5.5 | yes | 0.94 | 0.83 to 0.99 | 0.94 | 0.93 to 0.98 |
| APC 11x7 | yes | 0.95 | 0.85 to 0.99 | 1.00 | 0.93 to 1.07 |
| APC 11x8 | yes | 0.99 | 0.94 to 1.00 | 1.08 | 1.07 to 1.08 |
| APC 11x10 | yes | 0.97 | 0.93 to 1.20 | 1.03 | 0.97 to 1.13 |
| Graupner CAM Slim 10x6 | no | 1.66 | 1.40 to 4.93 | 1.04 | 1.00 to 1.07 |
| Master Airscrew Electric 10x7 | no | 1.22 | 1.15 to 1.24 | 1.02 | 0.99 to 1.04 |
| Master Airscrew Electric 9x6 | no | 1.02 | 0.99 to 1.22 | 0.80 | 0.80 to 0.81 |
| Master Airscrew G/F 10x6 | no | 1.02 | 0.91 to 1.04 | 0.97 | 0.96 to 0.98 |
| GWS Direct Drive 10x6 | no | 0.62 | 0.50 to 0.70 | 0.91 | 0.86 to 0.92 |

Printed size says little across makers: a Graupner CAM Slim 10x6 pulls about 1.7 times the formula and a GWS 10x6 about 0.6 times. Efficiency, which decides flight time, varies far less. So `rules.py` uses 0.83 to 1.2 for the thrust of an APC and 0.6 to 1.65 for others, and 0.90 to 1.13 and 0.80 to 1.07 for efficiency.

Left out: thrust below a coefficient of 0.02, where a small miss is a large share, and efficiency at an advance ratio below 0.3 (slow flight at high turns), where one APC was 22% worse than the formula.

## The whole chain

T-Motor publishes test stand results for its AT2814 KV900 motor (https://uav-en.tmotor.com/2019/Motors_0226/214.html, read 25 December 2026). Nothing in the model was tuned to it. Standing still at full throttle, at the voltage they measured:

| Propeller | Thrust, model / measured | Current, model / measured |
|---|---|---|
| APC 10x5.5 | 0.95 | 0.99 |
| APC 11x5.5 | 1.03 | 1.11 |
| APC 12x6 | 1.00 | 1.16 |
| APC 13x6.5 | 1.02 | 1.19 |

At part throttle the power the motor needs is 0.90 to 0.97 of what the battery gave, and the rest is the speed controller. `rules.py` uses 0.80 to 0.97 with a best guess of 0.90, because the tests stop at 40% throttle and aircraft cruise lower.

Not checked: a motor from another maker, and any of this in flight.
