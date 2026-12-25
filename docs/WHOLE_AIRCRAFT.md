# Checked against whole aircraft

Written by `scripts/measure_aircraft.py` from `aircraft.json`. The airfoil tests are in [VALIDATION.md](VALIDATION.md).

Three aircraft is a small sample. Two of them are full size, and only one is the size Aeronaut is for. So these ranges have evidence behind them now, but they are not proven.

## Pitch stability (static margin, % of chord)

| Aircraft | Measured | Solver alone | Aeronaut's best guess | Aeronaut's range |
|---|---|---|---|---|
| Ultra Stick 120 | 7.9 | 19.8 | 12.3 | 4.8 to 19.8 |
| Navion | 14.0 to 24.0 | 28.1 | 20.6 | 13.1 to 28.1 |
| Cessna 172 | 19.3 | 27.1 | 19.6 | 12.1 to 27.1 |

The solver sees a wing and a tail, with no body and no propeller. All three real aircraft were less stable than that, by 4 to 14 points. So Aeronaut's range now runs from no loss at all to 15 points, with the best guess halfway. Before this, it took nothing off and allowed 8 down and 3 up, which left the Ultra Stick outside. The cost is that fewer designs pass for certain.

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
| Ultra Stick 120 | 0.94 to 1.01 | 1.15 | 1.15 | 0.93 to 1.28 |
| Navion | 1.37 | 1.65 | 1.65 | 1.34 to 1.84 |

Real wings gave less lift than the best guess, so the low end of the range moved down (0.94 to 0.90 of the usual 90% rule). The Navion's own airfoils are not in our library, so its row is the weaker one.

## Lift gained with angle, per radian

| Aircraft | Measured | Solver alone | Aeronaut's best guess | Aeronaut's range |
|---|---|---|---|---|
| Ultra Stick 120 | 4.00 to 4.42 | 4.40 | 4.40 | none used |
| Navion | 4.20 to 4.40 | 4.83 | 4.83 | none used |
| Cessna 172 | 4.60 | 5.01 | 5.01 | none used |

No range is used for this one. The body and gaps cost the full-size aircraft about a tenth, which matters little to the checks that use it.

## The aircraft

- **Ultra Stick 120:** 1.9 m research drone, NASA Langley 12-foot tunnel. The moment tables are taken to be about the quarter chord, as their only comment suggests. If that is wrong its stability is wrong too, but the Navion alone sets the size of the range. The airfoil is a stand-in. Two sources give different maximum lift, so both are listed.
- **Navion:** full-size low-wing light aircraft, NASA Langley full-scale tunnel. Values and some positions were read off printed graphs and a drawing. Stability is 24% with no propeller, 19% at low power and 14% at high power. The wing's own airfoils (4415R to 6410R) are replaced by a 4412.
- **Cessna 172:** full-size high-wing light aircraft, published stability values. Published values, not a tunnel test we could read. The shape is rounded from public drawings.

## Tail angle for level flight

On the Navion, with the tail set 5 degrees nose down, the measured nose-up push matches ours at the same lift to within what 2 degrees of tail angle would do. That is the range the trim check uses. It is one aircraft, so the range is still marked ASSUMED.

## Sources

- Navion: J. Shivers, M. Fink and G. Ware, *Full-Scale Wind-Tunnel Investigation of the Static Longitudinal and Lateral Characteristics of a Light Single-Engine Low-Wing Airplane*, [NASA TN D-5857](https://ntrs.nasa.gov/citations/19700022370), 1970. Figures 2, 5, 23 and 25.
- Ultra Stick 120: NASA Langley tunnel tests of the University of Minnesota's FASER aircraft. Geometry and values as collected by the [da3Dalus](https://github.com/szymansk/da3dalus) project (Apache-2.0).
- Cessna 172: [published stability values](https://de3mirror.flightgear.org/fgdata/fgdata_2020_3/Aircraft-uiuc/models/cessna172/linear.html)
