# How accurate is the airfoil model?

Real wind tunnel results compared with the model, at the speeds and sizes small aircraft fly. Made by `scripts/measure_ranges.py`.

Source: UIUC Low-Speed Airfoil Tests, volumes 1 to 6 (M. S. Selig and colleagues, University of Illinois), https://m-selig.ae.illinois.edu/pd.html. The measurements were produced under the UIUC Low-Speed Airfoil Test program and are not copied here; only our comparison is.

**Which tests are used.** For lift: every airfoil in those volumes that Aeronaut also knows, tested bare, at Re 79,000 or more, in runs that went far enough to stall. Where the tested shape was published (volumes 1 to 3) it was compared with ours, and one airfoil (GM15) was left out because they differ. For drag: nine airfoils, chosen before any error was worked out.

## Measured ranges

Measured value divided by model value:

| | Low | Middle | High | Based on |
|---|---|---|---|---|
| Maximum lift, camber up to 6% of the chord | 0.84 | 0.94 | 1.04 | 347 runs, 74 airfoils |
| Maximum lift, more camber, Re below 125,000 | 0.67 | 0.75 | 0.91 | 10 runs, 4 airfoils |
| Maximum lift, more camber, Re above 125,000 | 0.77 | 0.98 | 1.02 | 21 runs, 4 airfoils |
| Friction drag, Re below 125,000 | 0.96 | 1.20 | 1.43 | 47 points, 9 airfoils |
| Friction drag, Re above 125,000 | 0.98 | 1.10 | 1.21 | 131 points, 9 airfoils |

The first row is the middle 95% of runs, the next two the worst and best run, and drag the middle 90% of points at lift levels typical of cruise. `aeronot/rules.py` rounds these.

**Does it hold for an airfoil that was not used?** We left each airfoil out in turn and set the range from the others: 94% of its runs fell inside.

An airfoil in the table below uses its own result, 6% either way or its own spread if that is wider. When UIUC tested the same airfoil again, with another model or in another year, 54 of 57 results were within that. Between Re 125,000 and 150,000 Aeronaut blends from one column to the other. Past the fastest test it goes back to the general range.

## What this does not cover

- **Rough or badly built wings.** These are smooth, accurate wing sections. In the same volumes, 80 runs with a rough strip near the front edge had 3% less lift than the bare wing in the middle case, and 20% less in the worst one. Film coverings, balsa sheet and open bays made little difference.
- Whole wings. Those are in [WHOLE_AIRCRAFT.md](WHOLE_AIRCRAFT.md).
- High-lift airfoils are only four, and drag only nine. An unusual airfoil can fall outside the range.

## Each airfoil

**How to read it:** +10% means the real airfoil had 10% more than the model said. For lift, a minus sign is the dangerous direction. For drag, a plus sign is.

| Airfoil | Max lift, below Re 125,000 | Max lift, above | Fastest lift test, Re | Friction drag, below | Friction drag, above |
|---|---|---|---|---|---|
| a18 | -12% | -12% | 303,000 | - | - |
| ag12 | -6% | -3% | 150,000 | - | - |
| ag16 | -2% | -2% | 300,000 | - | - |
| ag24 | -9% | -8% | 300,000 | - | - |
| ag40d-02r | -5% | -5% | 300,000 | - | - |
| avistar | -19% | -13% | 504,000 | - | - |
| be50 | -16% | -16% | 304,000 | - | - |
| bw3 | -7% | -6% | 399,000 | - | - |
| clarky | -7% | -5% | 402,000 | +20% | +8% |
| cr001sm | -8% | -8% | 301,000 | - | - |
| dh4009sm | -8% | -5% | 302,000 | - | - |
| du8608418 | +3% | +4% | 302,000 | - | - |
| e231 | -6% | -2% | 403,000 | - | - |
| e374 | -8% | -4% | 305,000 | - | - |
| e387 | -7% | -5% | 500,000 | +36% | +14% |
| e423 | -33% | +1% | 300,000 | - | - |
| e472 | - | -6% | 505,000 | - | - |
| esa40 | -1% | -6% | 403,000 | - | - |
| falcon | -4% | -2% | 403,000 | - | - |
| fx63137 | -4% | -1% | 500,000 | - | - |
| geminism | -1% | -5% | 306,000 | - | - |
| goe417a | -5% | -4% | 300,000 | - | - |
| j5012 | -6% | - | 100,000 | - | - |
| k3311 | -8% | -8% | 305,000 | - | - |
| lrn1007 | +0% | +6% | 300,000 | - | - |
| m665 | -2% | -2% | 302,000 | - | - |
| m685 | -9% | -9% | 302,000 | - | - |
| ma409sm | -11% | -10% | 304,000 | - | - |
| mb253515sm | -7% | - | 101,000 | - | - |
| mh32 | -2% | -3% | 301,000 | - | - |
| mh45 | -7% | -5% | 305,000 | - | - |
| naca0009 | -6% | - | 101,000 | - | - |
| naca2414 | -13% | -12% | 302,000 | - | - |
| naca2415 | -12% | -7% | 302,000 | - | - |
| naca6409 | -7% | -6% | 202,000 | -1% | +12% |
| naca64a010 | +1% | +6% | 305,000 | - | - |
| pt40 | -13% | -15% | 402,000 | - | - |
| r140 | +3% | +3% | 306,000 | - | - |
| rg14 | +0% | +1% | 302,000 | - | - |
| rg15 | -5% | -7% | 305,000 | +10% | +9% |
| s1210 | -10% | -5% | 252,000 | - | - |
| s1223 | -26% | -2% | 302,000 | +21% | +9% |
| s1223rtl | -31% | -14% | 300,000 | - | - |
| s4083 | -5% | -6% | 301,000 | - | - |
| s5010 | -11% | -8% | 302,000 | - | - |
| s6062 | +2% | +3% | 304,000 | - | - |
| s6063 | -4% | -7% | 302,000 | - | - |
| s7012 | -6% | -5% | 305,000 | - | - |
| s7055 | -7% | -7% | 304,000 | - | - |
| s7075 | -10% | -12% | 302,000 | - | - |
| s8025 | -4% | -7% | 302,000 | - | - |
| s8036 | -10% | -1% | 505,000 | - | - |
| s8037 | -7% | +0% | 302,000 | - | - |
| s8052 | -6% | -4% | 504,000 | - | - |
| s8064 | -9% | -7% | 400,000 | - | - |
| s9000 | -11% | -7% | 500,000 | - | - |
| sa7035 | -9% | -8% | 300,000 | - | - |
| sa7036 | -6% | -5% | 300,000 | - | - |
| sa7038 | -7% | -4% | 300,000 | - | - |
| sd2030 | -7% | -6% | 350,000 | - | - |
| sd6060 | -7% | -8% | 305,000 | - | - |
| sd7003 | -6% | -13% | 305,000 | - | - |
| sd7032 | -8% | -6% | 304,000 | - | - |
| sd7037 | -6% | -5% | 304,000 | +8% | +8% |
| sd7062 | -5% | +4% | 401,000 | +25% | +9% |
| sd7080 | -15% | -16% | 200,000 | - | - |
| sd8000 | -4% | -6% | 304,000 | - | - |
| sd8020 | -4% | -12% | 306,000 | +11% | +16% |
| sg6040 | -8% | -2% | 400,000 | - | - |
| sg6041 | -5% | -1% | 500,000 | - | - |
| sg6042 | -8% | -3% | 499,000 | - | - |
| sg6043 | -9% | -2% | 499,000 | - | - |
| trainer60 | -9% | -14% | 507,000 | - | - |
| ultimate | -7% | -9% | 404,000 | - | - |
| usnps4 | -17% | -2% | 402,000 | +22% | +14% |
| w1011 | -18% | -11% | 400,000 | - | - |
| w1015 | -15% | -4% | 400,000 | - | - |
| waspsm | -7% | -9% | 304,000 | - | - |
