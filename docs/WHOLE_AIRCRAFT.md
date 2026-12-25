# Checked against whole aircraft

Written by `scripts/measure_aircraft.py` from `aircraft.json`. The airfoil tests are in [VALIDATION.md](VALIDATION.md).

Pitch stability is checked against twelve aircraft, and the rest against two or three. Only the Ultra Stick is the size Aeronaut is for. So these ranges have evidence behind them, but for small aircraft they are not proven.

## Pitch stability (static margin, % of chord)

| Aircraft | Measured | Solver alone | Aeronaut's best guess | Aeronaut's range |
|---|---|---|---|---|
| Ultra Stick 120 | 12.5 to 16.0 | 19.8 | 19.5 | 12.0 to 19.8 |
| Navion | 14.0 to 20.0 | 28.1 | 19.8 | 12.3 to 23.3 |
| Navion, no propeller | 22.5 to 25.0 | 28.1 | 24.1 | 16.6 to 27.6 |
| Cessna 172 | 19.3 | 27.1 | 15.9 | 8.4 to 19.4 |

The solver sees a wing and a tail, with no body and no propeller. Both make the nose less stable, and NACA Report 711 has a formula for each. Aeronaut takes them off, then allows 7.5 points less and 3.5 more. The low end is set by the Ultra Stick, the only small aircraft here, which is less stable than the formulas say, and by the Navion in a climb. The high end is set by the Cessna. If the body or propeller is not given, the range is wider.

### Nine aircraft measured in flight

NACA Report 711 lists the dimensions of its aircraft and how stable each was in a glide, propeller idling. These are its single-engine ones.

| Aircraft in the report | Measured | Solver alone | Lost to the body | Lost to the propeller | Aeronaut's best guess | Out by |
|---|---|---|---|---|---|---|
| 7 | 0.0 | 11.4 | 3.3 | 7.0 | 1.0 | +1.0 |
| 8 | 1.4 | 12.1 | 4.2 | 7.9 | 0.1 | -1.3 |
| 9 | 7.1 | 17.2 | 2.4 | 6.8 | 8.0 | +0.9 |
| 10 | 11.0 | 17.2 | 2.8 | 5.6 | 8.9 | -2.1 |
| 11 | 2.2 | 12.1 | 3.1 | 6.1 | 2.9 | +0.7 |
| 12 | 12.0 | 18.9 | 2.4 | 4.5 | 12.1 | +0.0 |
| 13, balance forward | 8.8 | 19.4 | 4.2 | 4.2 | 11.0 | +2.2 |
| 13, balance middle | 7.5 | 16.4 | 4.1 | 4.3 | 8.0 | +0.5 |
| 13, balance back | 2.2 | 12.4 | 4.2 | 4.4 | 3.8 | +1.6 |
| 14 | 9.7 | 16.8 | 2.1 | 2.6 | 12.0 | +2.4 |
| 15 | 9.9 | 15.4 | 2.6 | 3.4 | 9.4 | -0.4 |

On average Aeronaut is out by +0.5 points, and never by more than 2.4. The report chose its propeller number (0.65) to fit these same aircraft, so this checks our solver more than the propeller formula. The Navion, with and without its propeller, is the independent check of that formula.

## Yaw stiffness, per radian

| Aircraft | Measured | Solver alone | Aeronaut's best guess | Aeronaut's range |
|---|---|---|---|---|
| Ultra Stick 120 | 0.053 | 0.047 | 0.047 | 0.032 to 0.065 |
| Navion | 0.103 to 0.115 | 0.081 | 0.081 | 0.035 to 0.133 |
| Cessna 172 | 0.065 | 0.058 | 0.058 | 0.019 to 0.101 |

This comparison found a fault. The fin always stood at the height of the wing, even when the tail sat higher or lower. A fin standing on its tail works harder, because the tail stops air slipping round its lower edge. With the fin moved onto the tail, it still needs 1.08 to 1.28 times the solver's force to match. The range now goes up to 1.3. The best guess is left alone, so it leans cautious.

## Highest lift coefficient

| Aircraft | Measured | Solver alone | Aeronaut's best guess | Aeronaut's range |
|---|---|---|---|---|
| Ultra Stick 120 | 0.94 to 1.10 | 1.15 | 1.15 | 0.93 to 1.28 |
| Navion | 1.37 | 1.65 | 1.65 | 1.34 to 1.84 |

Real wings gave less lift than the best guess, so the low end of the range moved down (0.94 to 0.90 of the usual 90% rule). The Navion's own airfoils are not in our library, so its row is the weaker one.

## Lift gained with angle, per radian

| Aircraft | Measured | Solver alone | Aeronaut's best guess | Aeronaut's range |
|---|---|---|---|---|
| Ultra Stick 120 | 4.00 to 4.50 | 4.40 | 4.40 | none used |
| Navion | 4.20 to 4.40 | 4.83 | 4.83 | none used |
| Cessna 172 | 4.60 | 5.01 | 5.01 | none used |

No range is used for this one. The body and gaps cost the full-size aircraft about a tenth, which matters little to the checks that use it.

## The aircraft

- **Ultra Stick 120:** 1.9 m research drone, NASA Langley 12-foot tunnel. Stability is read off NASA's own graph between 0 and 10 degrees, where it flies. Near zero lift it is lower, about 10. An earlier version of this page used 7.9, from a second-hand table that only covers angles near zero. The graph is taken to be about the published balance point, a quarter chord back. The airfoil is a stand-in. Several tests give different maximum lift, so the range is listed.
- **Navion:** full-size low-wing light aircraft, NASA Langley full-scale tunnel. Values and some positions were read off printed graphs and a drawing. Stability is about 19 at low power and 14 at high power, which is a climb. The wing's own airfoils (4415R to 6410R) are replaced by a 4412.
- **Navion, no propeller:** full-size low-wing light aircraft, NASA Langley full-scale tunnel. The same aircraft with its propeller taken off.
- **Cessna 172:** full-size high-wing light aircraft, published stability values. Published values, not a tunnel test we could read. The shape is rounded from public drawings, and the body width is approximate.

## Tail angle for level flight

On the Navion, with the tail set 5 degrees nose down, the measured nose-up push matches ours at the same lift to within what 2 degrees of tail angle would do. That is the range the trim check uses. It is one aircraft, so the range is still marked ASSUMED.

## Sources

- Navion: J. Shivers, M. Fink and G. Ware, *Full-Scale Wind-Tunnel Investigation of the Static Longitudinal and Lateral Characteristics of a Light Single-Engine Low-Wing Airplane*, [NASA TN D-5857](https://ntrs.nasa.gov/citations/19700022370), 1970. Figures 2, 5, 23 and 25.
- Body and propeller formulas, and nine aircraft in flight: R. Gilruth and M. White, *Analysis and Prediction of Longitudinal Stability of Airplanes*, [NACA Report 711](https://ntrs.nasa.gov/citations/19930091789), 1941. Equation 1, table I, figures 3, 7, 8 and 12.
- Ultra Stick 120, lift and pitch: G. Hoe, D. B. Owens and C. Denham, *Forced Oscillation Wind Tunnel Testing for FASER Flight Research Aircraft*, [NASA](https://ntrs.nasa.gov/citations/20120014506), 2012. Figures 6 and 7.
- Ultra Stick 120, the rest: NASA Langley tunnel tests of the University of Minnesota's FASER aircraft. Geometry and values as collected by the [da3Dalus](https://github.com/szymansk/da3dalus) project (Apache-2.0).
- Cessna 172: [published stability values](https://de3mirror.flightgear.org/fgdata/fgdata_2020_3/Aircraft-uiuc/models/cessna172/linear.html)
