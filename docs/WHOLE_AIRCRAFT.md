# Checked against whole aircraft

Written by `scripts/measure_aircraft.py` from `aircraft.json`. The airfoil tests are in [VALIDATION.md](VALIDATION.md).

Pitch stability is checked against thirteen aircraft, the highest lift against two aircraft and eleven bare wings, and the rest against two or three. Only the Ultra Stick, the half-scale Pioneer and four of the bare wings are the size Aeronaut is for. So these ranges have evidence behind them, but for small aircraft they are not proven.

## Pitch stability (static margin, % of chord)

| Aircraft | Measured | Solver alone | Aeronaut's best guess | Aeronaut's range |
|---|---|---|---|---|
| Ultra Stick 120 | 12.5 to 16.0 | 19.8 | 19.5 | 12.0 to 19.8 |
| Navion | 14.0 to 20.0 | 28.1 | 19.8 | 12.3 to 23.3 |
| Navion, no propeller | 22.5 to 25.0 | 28.1 | 24.1 | 16.6 to 27.6 |
| Cessna 172 | 19.3 | 27.1 | 15.9 | 8.4 to 19.4 |
| Half-scale Pioneer | 8.2 | 7.2 | 1.9 | -5.6 to 9.8 |

The solver sees a wing and a tail, with no body and no propeller. Both make the nose less stable, and NACA Report 711 has a formula for each. Aeronaut takes them off, then allows 7.5 points less and 3.5 more. The low end is set by the Ultra Stick, which is less stable than the formulas say, and by the Navion in a climb. The high end is set by the Cessna. A propeller behind the balance point raises the high end, because the Pioneer drone, which has one, is more stable in flight than the range allowed without it. If the body or propeller is not given, the range is wider.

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
| Ultra Stick 120 | 0.053 | 0.047 | 0.055 | 0.037 to 0.065 |
| Navion | 0.103 to 0.115 | 0.081 | 0.100 | 0.045 to 0.133 |
| Cessna 172 | 0.065 | 0.058 | 0.074 | 0.028 to 0.101 |

All three fins pull harder than the solver says, by 1.08 to 1.28 times. Small surfaces in wind tunnels do the same (next table), so the best guess is now 1.15 times the solver, with a range of 0.88 to 1.3.

### Small surfaces in wind tunnels

Lift gained per degree by a plain rectangular surface the shape of a tail or fin.

| Aspect ratio | Solver | Small plates, Reynolds number 60,000 to 160,000 | Measured / solver | Full-size tails (NACA) | Measured / solver |
|---|---|---|---|---|---|
| 2 | 0.0431 | 0.052 to 0.055 | 1.21 to 1.28 | not given |  |
| 3 | 0.0548 | 0.061 to 0.065 | 1.11 to 1.19 | 0.0483 | 0.88 |
| 4 | 0.0630 | 0.066 to 0.070 | 1.05 to 1.11 | 0.0620 | 0.98 |
| 5 | 0.0689 | 0.072 to 0.076 | 1.04 to 1.10 | 0.0698 | 1.01 |

A finer grid does not change the solver's figure, so the difference is real air and not our set-up. We expected the opposite: that small, slow tails lose lift. They do not. The horizontal tail is left as the solver has it, because the two sources disagree about it.

## Highest lift coefficient

| Aircraft | Measured | Solver alone | Aeronaut's best guess | Aeronaut's range |
|---|---|---|---|---|
| Ultra Stick 120 | 0.94 to 1.10 | 1.07 | 0.96 | 0.82 to 1.11 |
| Navion | 1.37 | 1.64 | 1.47 | 1.25 to 1.69 |

Aeronaut raises the lift until the first strip of the wing reaches what its airfoil can hold, and calls that the stall. "Solver alone" is that figure with the airfoil model as it is. The best guess then takes off 6% for the airfoil (or what wind tunnel tests of that airfoil found, see [VALIDATION.md](VALIDATION.md)) and 5% for the whole wing. Before version 0.22 the best guess was 90% of the airfoil's own maximum, which was too high for every wing on this page. The Navion's own airfoils are not in our library, so its row is the weaker one.

### Seven bare wings in a NACA tunnel

Large, smooth wings that get thinner towards the tip, at Reynolds numbers of 3 to 4 million. Best guess and range are Aeronaut's.

| Aspect ratio | Root chord / tip chord | Airfoil, root to tip | Measured | Solver alone | Best guess | Range | Measured / best guess |
|---|---|---|---|---|---|---|---|
| 8 | 2.5 | 4416 to 4412 | 1.54 | 1.74 | 1.55 | 1.32 to 1.79 | 0.99 |
| 10 | 2.5 | 4420 to 4412 | 1.43 | 1.69 | 1.51 | 1.29 to 1.74 | 0.95 |
| 12 | 2.5 | 4424 to 4412 | 1.27 | 1.64 | 1.46 | 1.25 to 1.69 | 0.87 |
| 8 | 2.5 | 4424 to 4412 | 1.37 | 1.69 | 1.50 | 1.29 to 1.74 | 0.91 |
| 8 | 3.5 | 4415 to 4412 | 1.54 | 1.70 | 1.52 | 1.30 to 1.75 | 1.01 |
| 10 | 3.5 | 4418 to 4412 | 1.45 | 1.70 | 1.52 | 1.30 to 1.75 | 0.95 |
| 12 | 3.5 | 4422 to 4412 | 1.33 | 1.69 | 1.51 | 1.29 to 1.74 | 0.88 |

The best guess is -2% out on average for roots up to 20% thick, and -11% for thicker ones, where the airfoil model gives too much lift. Few small aircraft have a wing that thick. These wings and the two aircraft set the range, so they show that it fits, not that it is proven.

### Four model-size wings

Plain rectangular wings with a 127 mm chord and the FX 63-137 airfoil, tested at Virginia Tech in 1985. They were **not** used to set any range, so this is an independent check. The measured figures are read off printed graphs, to about 0.02.

| Aspect ratio | Reynolds number | Measured | Solver alone | Best guess | Range | Measured / best guess |
|---|---|---|---|---|---|---|
| 4 | 80,000 | 1.38 | 1.48 | 1.35 | 1.19 to 1.51 | 1.02 |
| 4 | 100,000 | 1.42 | 1.48 | 1.35 | 1.19 to 1.51 | 1.05 |
| 4 | 150,000 | 1.46 | 1.45 | 1.36 | 1.20 to 1.51 | 1.08 |
| 4 | 200,000 | 1.44 | 1.44 | 1.36 | 1.20 to 1.51 | 1.06 |
| 4 | 250,000 | 1.44 | 1.45 | 1.36 | 1.20 to 1.52 | 1.06 |
| 4 | 300,000 | 1.43 | 1.46 | 1.37 | 1.21 to 1.53 | 1.04 |
| 6 | 100,000 | 1.48 | 1.52 | 1.38 | 1.22 to 1.55 | 1.07 |
| 6 | 150,000 | 1.51 | 1.48 | 1.39 | 1.23 to 1.55 | 1.09 |
| 6 | 200,000 | 1.49 | 1.48 | 1.39 | 1.23 to 1.55 | 1.07 |
| 6 | 250,000 | 1.50 | 1.49 | 1.40 | 1.23 to 1.56 | 1.07 |
| 6 | 300,000 | 1.50 | 1.50 | 1.41 | 1.24 to 1.57 | 1.07 |
| 8 | 100,000 | 1.45 | 1.55 | 1.41 | 1.25 to 1.57 | 1.03 |
| 8 | 150,000 | 1.53 | 1.51 | 1.42 | 1.25 to 1.58 | 1.08 |
| 8 | 200,000 | 1.53 | 1.51 | 1.42 | 1.25 to 1.58 | 1.08 |
| 8 | 250,000 | 1.50 | 1.52 | 1.42 | 1.26 to 1.59 | 1.05 |
| 8 | 300,000 | 1.47 | 1.53 | 1.43 | 1.27 to 1.60 | 1.03 |
| 10 | 95,000 | 1.55 | 1.57 | 1.43 | 1.26 to 1.60 | 1.08 |
| 10 | 100,000 | 1.47 | 1.57 | 1.43 | 1.26 to 1.60 | 1.03 |
| 10 | 150,000 | 1.54 | 1.53 | 1.44 | 1.27 to 1.60 | 1.07 |
| 10 | 200,000 | 1.53 | 1.53 | 1.44 | 1.27 to 1.60 | 1.07 |
| 10 | 250,000 | 1.51 | 1.54 | 1.44 | 1.27 to 1.61 | 1.05 |

21 of 21 results are inside the range. The real wings had 2 to 9% more lift than the best guess, so it errs on the careful side here. It is one airfoil, so the best guess stays where it is. The thesis also has a summary graph, drawn about 7% higher than its own points. We used the points.

**Where it fails.** At Reynolds numbers of 90,000 and 92,000, the wing of aspect ratio 10 only reached 1.01. Aeronaut's range starts at 1.26. At 95,000 the same wing reached 1.55. The air stops following the wing's upper surface all at once. The tunnel's air was very still, which makes this more likely: at the University of Illinois the same airfoil kept its lift at 80,000 and 90,000. So the range is unchanged, and a design that stalls below 100,000 gets a warning instead.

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
- **Half-scale Pioneer:** 2.5 m twin-boom drone with a rear propeller, neutral point measured in flight. The flight tests put the neutral point at 41.2% of chord, so the margin is 8.2 at a balance point of 33%. The report gives no error for it, and two calculations it quotes were higher (47, and 51 for the full-size aircraft). The shape comes from a poor scan. The tail's distance is not printed: we worked it out from the printed tail volumes, and the two tails agree. The height of the tail, the body's width and the airspeed are approximate, and its two fins are entered as one.

## Sideways motions

| Motion | Aircraft | Published | Aeronaut's best guess | Aeronaut's range |
|---|---|---|---|---|
| Weaving: damping | Cessna 172 | 0.20 | 0.15 | 0.11 to 0.90 |
| Weaving: damping | Ultra Stick 120 | 0.29 | 0.09 | 0.07 to 0.40 |
| Weaving: damping | Ultra Stick 25e | 0.33 to 0.36 | 0.11 | 0.08 to 0.48 |
| Weaving: speed, rad/s | Cessna 172 | 3.4 | 2.8 | 0.7 to 3.9 |
| Weaving: speed, rad/s | Ultra Stick 120 | 4.0 to 5.4 | 4.6 | 2.9 to 5.6 |
| Weaving: speed, rad/s | Ultra Stick 25e | 4.9 to 5.0 | 6.5 | 3.9 to 8.0 |
| Growth of a small bank, % per second | Cessna 172 | -1.1 | -1.0 | -8.3 to 1.1 |
| Growth of a small bank, % per second | Ultra Stick 120 | -3.0 | -2.7 | -14.3 to 0.4 |
| Growth of a small bank, % per second | Ultra Stick 25e | -3.1 to -2.0 | -3.3 | -16.9 to 0.5 |
| Roll: time constant, s | Cessna 172 | 0.080 to 0.081 | 0.137 | 0.081 to 0.253 |
| Roll: time constant, s | Ultra Stick 120 | 0.082 to 0.109 | 0.059 | 0.035 to 0.103 |
| Roll: time constant, s | Ultra Stick 25e | 0.079 to 0.080 | 0.045 | 0.026 to 0.078 |

- **Cessna 172:** full-size, published values.
- **Ultra Stick 120:** 1.9 m drone, NASA's simulation built on wind tunnel tests.
- **Ultra Stick 25e:** 1.27 m drone, measured in flight.

The Cessna's weaving is close. Both drones settle two to three times better than our best guess, because their yaw damping is much higher than the solver says. So Aeronaut errs on the careful side here. The Ultra Stick 25e is modelled as a smaller Ultra Stick 120, so its row is rough. How the weight is spread sideways is always estimated, never asked for.

An older small-drone study (Foster, Brigham Young University, 2004) could not predict spirals well either. Ours come out near zero, as published, but the range is wide.

**Why the weaving range is still wide.** We looked for more small drones, and found that the measurements themselves disagree. Two teams identified the same type of drone in flight, the Skywalker X8, and got a yaw damping of -0.050 and -0.107, with weaving damping of 0.22 and 0.48. It is a flying wing without a tail, so it cannot check our solver, but it shows that two flight tests can differ by a factor of two. The baseline model for the Ultra Stick 25e, built from wind tunnel tests of its sister drones, also had 2.4 times the yaw damping found in flight. So the range stays as it is.

All three aircraft have high wings. Without that, the best guesses for the spiral were 0.8, -1.4 and -1.6.

### Where the wing sits on the body

| Test | Effective dihedral, measured | Formula |
|---|---|---|
| NACA tunnel model, high wing | about +5 degrees | +3.9 to +4.8 |
| NACA tunnel model, low wing | about -4 degrees | -3.9 to -4.8 |

The formula also says that twice the body means four times the effect. NACA Report 1224 found about 2 degrees growing to 8 when the body doubled. On whole aircraft it does less well: right for the Cessna, about five times too strong for the low-wing Navion, and lost in the solver's own error on the slim Ultra Sticks. So the range goes down to none of it. In flight, the Ultra Stick 25e rolled about three times harder with yaw than we say, which our range does not cover.

## Why the Ultra Stick is less stable than we say

We do not know yet. Three explanations were looked at, and none holds up well:

- **Small tails losing lift at low speed.** They do not: see the table of small surfaces above.
- **The wing's lift acting further forward at low speed.** The solver puts it at 25% of chord. Five airfoils measured at the University of Illinois (Clark Y, SD7037, E387, SD7062 and CG Ultimate, Reynolds numbers 200,000 to 500,000) put it at 22.7 to 25.5% over the whole flying range, 24.4 on average. The thick symmetric one does drop to about 20 to 22% within a degree or two of zero lift. That fits the shape of NASA's curve, which is shallow there, but not how low it is overall.

- **The mount under the body in the tunnel.** Probably not. The smaller Ultra Stick 25e was measured in flight, with no mount. Its published motions (equation 25 and table 1 of the Dorobantu paper) give a static margin of about 15% of chord, our own conversion. That is in line with the 12.5 to 16 measured on the 120, if both balance at the same place. The paper does not give its balance point, so this is a hint and not a check.

Still untested: the wide square body slowing the air at the tail, and the assumed balance point. So the low end of the pitch stability range stays where it was.

## Tail angle for level flight

On the Navion, with the tail set 5 degrees nose down, the measured nose-up push matches ours at the same lift to within what 2 degrees of tail angle would do. That is the range the trim check uses. It is one aircraft, so the range is still marked ASSUMED.

## Sources

- Navion: J. Shivers, M. Fink and G. Ware, *Full-Scale Wind-Tunnel Investigation of the Static Longitudinal and Lateral Characteristics of a Light Single-Engine Low-Wing Airplane*, [NASA TN D-5857](https://ntrs.nasa.gov/citations/19700022370), 1970. Figures 2, 5, 23 and 25.
- Body and propeller formulas, and nine aircraft in flight: R. Gilruth and M. White, *Analysis and Prediction of Longitudinal Stability of Airplanes*, [NACA Report 711](https://ntrs.nasa.gov/citations/19930091789), 1941. Equation 1, table I, figures 3, 7, 8 and 12.
- Seven bare wings: R. Neely, T. Bollech, G. Westrick and R. Graham, *Experimental and Calculated Characteristics of Several NACA 44-Series Wings With Aspect Ratios of 8, 10, and 12 and Taper Ratios of 2.5 and 3.5*, [NACA TN 1270](https://ntrs.nasa.gov/citations/19930081871), 1947. Tables I and II, smooth front edge.
- Four model-size wings: A. Abtahi, *Aspect Ratio Effects on Wings at Low Reynolds Numbers*, [Virginia Tech](http://hdl.handle.net/10919/52330), 1985. Figures 4.2, 4.6b and 4.12 to 4.16.
- Ultra Stick 120, lift and pitch: G. Hoe, D. B. Owens and C. Denham, *Forced Oscillation Wind Tunnel Testing for FASER Flight Research Aircraft*, [NASA](https://ntrs.nasa.gov/citations/20120014506), 2012. Figures 6 and 7.
- Ultra Stick 120, the rest: NASA Langley tunnel tests of the University of Minnesota's FASER aircraft. Geometry and values as collected by the [da3Dalus](https://github.com/szymansk/da3dalus) project (Apache-2.0).
- Half-scale Pioneer: P. Koch, *Flight Testing of a Half-Scale Remotely Piloted Vehicle*, Naval Postgraduate School, 1992, [AD-A248568](https://archive.org/details/DTIC_ADA248568), for the neutral point; and [*Initial flight test of half-scale unmanned air vehicle*](https://calhoun.nps.edu/server/api/core/bitstreams/10501964-bda0-427d-99c7-5566054c09f4/content), table 1, for the shape.
- Skywalker X8, twice: [Løw-Hansen and colleagues, 2025](https://elib.dlr.de/212985/1/s13272-025-00816-3.pdf), tables 8 and 10; [*UAV icing*, The Aeronautical Journal, 2026](https://doi.org/10.1017/aer.2026.10234), the aircraft without ice.
- Small plates: G. Ananda, P. Sukumar and M. Selig, [*Measured aerodynamic characteristics of wings at low Reynolds numbers*](https://m-selig.web.engr.illinois.edu/pubs/AnandaSukumarSelig-2015-AeroSciTech-LowReWings.pdf), 2015. Read off figure 18.
- Airfoil moments: M. Selig and colleagues, [UIUC Low-Speed Airfoil Tests, volume 3](https://m-selig.ae.illinois.edu/uiuc_lsat.html). The data files have their own licence and are not stored here.
- Wing height: [NACA TN 2504](https://apps.dtic.mil/sti/tr/pdf/ADA380548.pdf), 1951, and [NACA Report 1224](https://ntrs.nasa.gov/api/citations/19930091107/downloads/19930091107.pdf), 1955. Formula from the USAF DATCOM, as given by Roskam.
- Sideways motions: NASA/CR-2020-220564, [*Defining Handling Qualities of Unmanned Aerial Systems*](https://ntrs.nasa.gov/citations/20200002019), appendix E; A. Dorobantu and colleagues, *System Identification for Small, Low-Cost, Fixed-Wing Unmanned Aircraft*, equation 26 and table 5.
- Cessna 172: [published stability values](https://de3mirror.flightgear.org/fgdata/fgdata_2020_3/Aircraft-uiuc/models/cessna172/linear.html)
