# How accurate is the airfoil model?

Real wind tunnel results compared with the model, at the speeds and sizes small aircraft fly. Made by `scripts/measure_ranges.py`.

Source: UIUC Low-Speed Airfoil Tests, volumes 1 and 3 (M. S. Selig and colleagues, University of Illinois), https://m-selig.ae.illinois.edu/pd.html. The measurements were produced under the UIUC Low-Speed Airfoil Test program and are not copied here; only our comparison is.

**How to read it:** +10% means the real airfoil had 10% more than the model said. For lift, a minus sign is the dangerous direction. For drag, a plus sign is.

| Airfoil | Max lift, below Re 125,000 | Max lift, above | Friction drag, below | Friction drag, above |
|---|---|---|---|---|
| clarky | -7% | -5% | +20% | +8% |
| sd7037 | -5% | -4% | +8% | +8% |
| e387 | -7% | -4% | +36% | +14% |
| naca6409 | -7% | -6% | -1% | +12% |
| sd7062 | -5% | +4% | +25% | +9% |
| s1223 | -24% | -3% | +21% | +8% |
| rg15 | -5% | -7% | +10% | +9% |
| usnps4 | -17% | -2% | +22% | +14% |
| sd8020 | - | - | +11% | +16% |

## Measured ranges

Measured value divided by model value:

| | Low | Middle | High | Based on |
|---|---|---|---|---|
| Maximum lift, Re below 125,000 | 0.76 | 0.93 | 0.95 | 9 runs |
| Maximum lift, Re above 125,000 | 0.91 | 0.97 | 1.05 | 24 runs |
| Friction drag, Re below 125,000 | 0.96 | 1.20 | 1.43 | 47 points |
| Friction drag, Re above 125,000 | 0.98 | 1.10 | 1.20 | 129 points |

Maximum lift uses the worst and best run. Friction drag uses the middle 90% of points, at lift levels typical of cruise. `aeronot/rules.py` rounds these outwards a little, and blends from one row to the other between Re 125,000 and 150,000.

## What this does not cover

- These are smooth, accurate wing sections. A rough or badly built wing will do worse.
- They are airfoils, not whole wings or aircraft. The extra ranges for a finite wing, stability, trim and fuselage drag are still marked ASSUMED in `aeronot/rules.py`.
- Eight airfoils for lift and nine for drag is a small sample. An unusual airfoil can fall outside it.
