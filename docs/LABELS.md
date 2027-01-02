# What the labels mean, and where they come from

"Pass or fail" hides the useful part: *how* would it fly? So the referee uses labels that describe behaviour.

| Label | Meaning |
|---|---|
| **Pass** | Flies steadily, with margin to spare |
| **Sluggish** | Flies, but responds slowly or has little power or tail control in reserve |
| **Dynamic** | Flies, but it is lively and close to its limits. It needs an attentive pilot |
| **Catastrophic** | Cannot hold steady flight as designed |
| **Can't say** | The model cannot rule out a serious problem, or the design is outside what it covers |

**Possibly sluggish** or **possibly dynamic** means the best guess may pass, but the likely range crosses the line.

The design gets its most serious label: Catastrophic, then Can't say, Dynamic, Sluggish, the "possibly" labels, and Pass.

## Where the lines are

| Check | Catastrophic | Dynamic | Pass | Sluggish |
|---|---|---|---|---|
| Pitch stability (static margin, % of chord) | below 0 | 0 to 5 | 5 to 30 | above 30 |
| Cruise speed / stall speed | below 1 | 1 to 1.3 | above 1.3 | |
| Lift left in a 3 m/s gust | | below 1 | above 1 | |
| Tail angle change for level flight | beyond 15 deg | | within 8 deg | 8 to 15 deg |
| Thrust / cruise drag | below 1 | | above 1.5 | 1 to 1.5 |
| How fast the nose corrects itself (scaled, see below) | below 1.5 | 1.5 to 3.3 | above 3.3 | |
| How well the bobbing dies out (damping ratio) | below 0 | 0 to 0.3 | above 0.3 | |
| Straightening after a sideways push (% of textbook target) | below 0 | 0 to 80 | above 80 | |
| Weaving from side to side (damping ratio) | below 0 | 0 to 0.08 | above 0.08 | |
| Growth of a small bank, 1.8 m span (% per second, see below) | | above 8.6 | below 8.6 | |

A design can set its own Pass limits in its `requirements` block. If it sets a highest stall speed, going over it is Dynamic.

**Static margin** is how far the balance point sits ahead of the neutral point, the place where the aircraft stops correcting itself. The solver works it out from the wing and tail, and the referee then takes off what the body and the propeller cost, using the formulas of NACA Report 711. The range is 7.5 points down and 3.5 up from there. It covers the twelve aircraft we compared, nine of them measured in flight ([WHOLE_AIRCRAFT.md](WHOLE_AIRCRAFT.md)). So with everything filled in, a best guess of 12.5 to 26.5 passes for certain. Without the propeller or the body's size the range is wider, and the report says which one is missing.

The propeller is taken to be at the nose unless you say where it is. A propeller behind the balance point helps. The report did not test that, but a 2.5 m drone with one, the half-scale Pioneer, was more stable in flight than our range allowed. So it raises the top of the range, using the same formula, and the best guess and the low end give no credit for it. That is one aircraft, so it is weak evidence.

## What the literature says

- **Grades, not pass or fail.** The US military standard MIL-F-8785C sorts flying qualities into three levels: clearly good enough, good enough with more pilot effort, and controllable but only with excessive effort. Our Pass, middle labels and Catastrophic follow that idea. They are **not** those official levels.
- **Two directions of trouble.** Research on pitch response describes aircraft as either "sluggish" or "sensitive" to the controls. That is why we have both Sluggish and Dynamic, not one middle grade.
- **Below 0.** MIT's aircraft design notes describe a negative static margin as very difficult or impossible to control.
- **5 and 30.** The same notes recommend 5 to 15, and call about 40 undesirable because large tail changes are needed as speed changes. Our upper line of 30 sits between, because docile trainers and small drones are often built with margins of 15 to 25.
- **1.3 times stall speed.** This is the approach-speed margin long used in US airliner rules (14 CFR Part 25).

## The stall speed

Two checks rest on the stall: cruise speed / stall speed, and lift left in a gust.

- **How it is worked out.** Along the wing, some places work harder than others. Aeronaut raises the lift until the first strip reaches what its airfoil can hold at that strip's own size and speed, and calls that the stall. This is the critical section method, which NACA used for the wings below. The push of the tail is included, so a nose-heavy aircraft stalls sooner.
- **The best guess is below the model.** In wind tunnels, real airfoils reach about 6% less lift than the airfoil model says, and whole wings about 5% less again. Both are taken off.
- **The range.** An airfoil may be 11% lower or 12% higher than that, and a whole wing 10% either way. The two have nothing to do with each other, so they are combined as the root of the sum of their squares: 15% each way, or about 7% in stall speed.
- **Your airfoil may have its own range.** 78 airfoils were in the University of Illinois tests. They use their own result, give or take 6% (or their own spread, if it is wider), which narrows the total to about 12%.
- **Very cambered airfoils** (more than 6% of the chord, such as the S1223) can lose a third of the lift the model promises when they fly slowly. Below a Reynolds number of about 125,000 they get a lower best guess and a wider range.
- **How well it matches.** The range covers all seven bare wings of NACA TN 1270 and both aircraft we have a measurement for, which were used to set it. It also covers 21 results from four model-size wings that were not used ([WHOLE_AIRCRAFT.md](WHOLE_AIRCRAFT.md)). Those wings had 2 to 9% more lift than our best guess. The airfoil tests are in [VALIDATION.md](VALIDATION.md).
- **Very small, slow wings.** In very still air, one wing suddenly lost a third of its lift below a Reynolds number of 95,000. The range does not cover that, so a design that stalls below 100,000 gets a warning. The label does not change, because the same airfoil kept its lift in an ordinary tunnel (OURS).
- **Not covered:** a rough or badly built wing. A rough strip near the front edge cost 3% of the lift in the middle case, and 20% in the worst one.

## How the nose moves after a bump

The last two checks need the aircraft's length. They follow the quick nose-up, nose-down motion that engineers call the short period.

- **Speed.** Small aircraft naturally move faster than big ones, so the frequency (rad/s) is multiplied by the square root of span / gravity. That gives the same number for a model and its full-size twin.
- **Where the lines come from.** T. Foster (Brigham Young University, 2004) moved the balance point of small drones back, step by step, and recorded the pilot's comments:

| Drone | Scaled speed and comment |
|---|---|
| Zagi-400, 1.21 m | 4.4 good, 3.6 good, 3.1 noticeably degraded, 2.6 almost unflyable |
| Procerus prototype, 0.60 m | 4.1 good, 3.5 good, 2.7 good, 2.1 slightly degraded, 1.5 barely flyable, 1.1 almost unflyable |

- Our Pass line of 3.3 keeps every "degraded" point out of Pass, at the cost of one "good" point. Our Catastrophic line of 1.5 comes from the Procerus. **The Zagi was almost unflyable at 2.6, which we would only call Dynamic.** Both drones are flying wings, and two is a small sample.
- **A slow correction is Dynamic, not Sluggish.** When the nose is slow to come back, the pilot has to do the work. A very stable, nose-heavy design is the sluggish one: the same thesis notes that a large static margin can feel nose-heavy and less responsive.
- **Damping** says whether the nose settles or keeps bobbing. A NASA study of drone handling (CR-2020-220564) asks for at least 0.3.

How well it matches real aircraft:

| Aircraft | Published | Ours |
|---|---|---|
| Ultra Stick 25e drone, using its flight-measured derivatives | 16.3 rad/s, damping 0.83 | 16.3 rad/s, damping 0.83 |
| Cessna 172, from its shape and propeller | 6.0 rad/s, damping 0.69 | 6.2 rad/s (range 4.3 to 7.1), damping 0.83 |

The first row checks the formula. The second checks the whole calculation, on one aircraft.

## Straightening after a sideways push

The fin is taken to stand on the tail. If the tail is higher than half the fin's height, it is taken to sit on the fin (a T-tail or cross tail), and the fin starts at the wing's height. Real fins pull harder than the solver says, so its force is multiplied by 1.15, with a range of 0.88 to 1.3. That comes from three measured aircraft and small wings in wind tunnels ([WHOLE_AIRCRAFT.md](WHOLE_AIRCRAFT.md)).

This check needs the fin's height and chord, the body's depth and the length. The body matters about as much as the fin, so its size is asked for, never guessed. When air arrives from one side, the fin should swing the nose back into it, like a weather vane. The body pushes the other way. Engineers call the result yaw stiffness, or Cn-beta.

- **The target.** Raymer's design textbook suggests about 0.001 per degree for slow aircraft. The label uses the percentage of that target.
- **Our Pass line of 80%.** The Ultra Stick 25e, a research drone that flies well, was measured in flight at about 82% (converted by us from the published value, ignoring small cross terms). So 100% would be too strict for small aircraft.
- **Below 0** the body wins, and the nose swings further away.
- **Weak spots.** The body's effect is a rule of thumb. The pass line rests on one textbook and one drone. A fin that is too large shows up in the spiral check below.

| Aircraft | Published | Ours |
|---|---|---|
| Cessna 172, from its shape (body depth approximate) | 113% of target | about 129% (range 49 to 177) |

## Weaving and spirals

These two checks need the same things as the last one, and are left out if the fin cannot hold the aircraft straight.

- **Weaving** (engineers call it Dutch roll): after a push, the tail swings from side to side while the wings rock. A small fin with a lot of dihedral makes it worse. The line of 0.08 is the US military standard MIL-F-8785C for light aircraft in cruise, its best grade.
- **Spiral:** fly with a slight bank and touch nothing. Does the bank grow, or do the wings level themselves? A very large fin or a flat wing makes it grow. The same standard wants a bank to take at least 20 seconds to double. Small aircraft live faster, so that time is multiplied by the square root of span / 11 m (about a Cessna 172). Growing faster than that is Dynamic and never Catastrophic (OURS), because it is slow and easy to correct, and many good aircraft do it a little.
- **Rolling** is reported, not judged. NASA found that light aircraft and drones stop rolling more than ten times faster than the standard asks.
- **The range.** Real aircraft differ from the solver in how slip and yaw roll the aircraft, yaw damping, yaw from roll, fin strength, and how the weight is spread. These have nothing to do with each other, so they are combined as the root of the sum of their squares, not all at their worst together (OURS). The top end of the damping, which decides no label, is the widest one.
- **Where the wing sits.** A high wing acts like more dihedral and a low wing like less, and more so with a big body. The standard formula for this (DATCOM) agrees with NACA's tunnel models and the Cessna, but a low-wing Navion showed only about a fifth of it, so the range runs from none of the effect to 1.25 times it. If `wing.position` is not given, the range covers a high, a middle and a low wing.
- **How well it matches** is in [WHOLE_AIRCRAFT.md](WHOLE_AIRCRAFT.md). The Cessna is close. Two drones settle better than our best guess, so this errs on the careful side.
- **For a drone nobody watches,** a growing bank matters more than for a pilot: an autopilot has to be able to correct it.

## The load picture

The colours show how hard the air pushes on each patch, as pressure difference divided by the pressure of the oncoming air. They come from the same solver as the labels. The page only blends between panel centres to draw smooth lines. Body and propeller are not included, and there is no picture when the wing is stalled, because the solver does not model that. The first strip along the front edge always peaks.

## The airflow pictures

They are for looking at. No label uses them.

- **Airflow over the aircraft:** the paths air follows past the wing and tail, from the same solver as the labels.
- **Air around the wing:** a slice through the wing, with speed or pressure contours. A second method (Hess and Smith panels) works this out, with the wing section turned until it lifts as much as that part of the wing does in the main solver. It matches the exact answer for a cylinder, and comes within about 2% of the exact lift of a Joukowski airfoil, a hard case with an infinitely thin back edge.
- **What they leave out:** friction. So there is no wake, no turbulence, no flow breaking away, and no body or propeller. A full flow simulation such as Ansys Fluent or SolidWorks Flow Simulation shows those, and takes minutes to hours instead of a second.

## Thrust from a motor

With a `power` block, the thrust check uses the full-throttle thrust at cruise speed, and its range includes how far real propellers strayed from the formula. The lines between labels are the same as for a thrust you type in.

## Weight and balance

With a parts list, mass and balance point are plain sums, and pitch inertia treats each part as an even bar. Height, glue and wiring are left out, so the real pitch inertia is taken as 0.8 to 1.25 times the sum (OURS). Without a list, the range for pitch inertia comes from published aircraft and is much wider.

The balance points where the stability check "passes for certain" are those where its whole likely range is inside Pass. This section decides no label.

## Guessed weights

Mark a part's weight as a guess and every range gets wider, so the label can change. The referee checks the design again with the guessed weights off, and each range covers all the cases:

| What is guessed | How far off it may be | Where that comes from |
|---|---|---|
| A part's weight | 25% lighter to 40% heavier | Measured, but thinly. See below |
| The total mass | 15% lighter to 20% heavier | Measured on four small aircraft, then rounded outwards (OURS) |
| The balance point | 5% of the mean chord, either way | OURS, the same as in the stress test |

- **Parts.** One student-built 56 kg drone was weighed part by part after its weights had been estimated. The fuselage, both wings, the engine, the tail and the landing gear came out at 0.82 to 1.20 times their estimates. The tail boom came out at 1.69, which our range would miss. Of 46 spacecraft instruments, half ended between 0.99 and 1.27 times their estimate at the design review, and the average was 1.14. Weights tend to grow, so the range reaches further up than down.
- **Totals.** That drone's empty weight came out at 0.94 of its estimate. A student competition aircraft came out at 1.10, and its second version at 0.92. A third team's take-off weights were within 4%. A fourth team's [first estimate](https://dbf.engineering.cornell.edu/reports/report_21-22.pdf) of the take-off weight was within 3%, but its empty weight grew from 2.75 to 3.77 kg (1.37). So an early guess of the empty weight can be much further off than this range.
- **Guesses partly cancel.** Errors in separate guesses have nothing to do with each other, so they are combined as the root of the sum of their squares. The drone shows it: single parts were off by 2 to 69%, the total by 6%.
- **Which cases.** The heaviest and lightest total, and the balance point furthest forward and furthest back. Each is a real set of weights, so a heavier battery in the nose also moves the balance forward.
- **On top of the other ranges.** The error in a guess is added to the model's own error in full (OURS, on the careful side).
- **Not covered:** a part whose place is a guess, any other guessed field, and the Analyze page, whose ranges take the weight as exact.

These estimates were made by people with a method. A guess from memory may be worse, so weigh the heavy parts and the ones far from the balance point first.

## What to do next

It decides no label. It follows fixed rules (`aeronot/advice.py`):

- **What to fill in.** Only details that turn on a check, or that help one that does not pass for certain. If weights are guessed, it names the part that moves the balance point most.
- **Which way to change the design.** One line for each check that does not pass for certain. It gives a direction and not a result, because a change that helps one check can hurt another. A test makes every change it can name on five of the examples, and checks that the number moves the right way.
- **When nothing is left to fill in,** it says so: the rest of the range is the model's own error.

## Analyze

It decides no label. Drag uses the same parts and ranges as the thrust check. The stall map uses the same method and the same limits as the stall speed above, so one strip reaches 100% at that speed. Its lift spread is within 5% of Prandtl's lifting line out to 80% of the half span. Nearer the tip it gives less lift than that theory, so read the outer wing's margin as a rough figure. It leaves out the body, the propeller's wash and sweep's sideways flow. "Too close to the stall" means under 1.3 times the stall speed, the referee's own line.

## The flying game

It decides no label. The solver gives the lift, stability and damping, and the page only adds the forces up through time. Against published Cessna 172 values, its roll damping, yaw damping and side force are within 15%, yaw stiffness within 20%, and pitch damping and roll from turning within 30%. Roll from a sideways slip comes out about half, because the solver does not see a high wing sitting on the body. The game leaves out the late arrival of the wing's downwash at the tail, so the nose settles a little less firmly than in the checker. Control strength, sideways weight spread, thrust with speed, the wheels, and flight after the stall are OURS.

## What is our own judgement

The 80% line for straightening. The upper static margin line of 30, the 3 m/s gust, the 8 and 15 degree tail limits, the 1.5 thrust ratio, the exact nose-speed lines, and the label names. How far a guessed total or balance point may be off. Small aircraft have no agreed standard, and early flight tests suggest that full-size limits do not carry over directly to them.

## Sources

- Stall: R. Neely, T. Bollech, G. Westrick and R. Graham, [NACA TN 1270](https://ntrs.nasa.gov/citations/19930081871), 1947, and the [UIUC Low-Speed Airfoil Tests](https://m-selig.ae.illinois.edu/pd.html), volumes 1 to 6. Model-size wings: A. Abtahi, [Virginia Tech dissertation](http://hdl.handle.net/10919/52330), 1985
- MIL-F-8785C, *Flying Qualities of Piloted Airplanes*. Summary of the levels: [MathWorks](https://www.mathworks.com/help/aeroblks/flying-quality-analysis-for-6dof-de-havilland-beaver-airframe.html)
- MIT OpenCourseWare 16.01 Unified Engineering, [Lab 8 notes](https://ocw.mit.edu/courses/16-01-unified-engineering-i-ii-iii-iv-fall-2005-spring-2006/ffbff8a4985ee6ea819afb90c40834e3_spl8.pdf)
- *Pitch Dynamics of Unmanned Aerial Vehicles*, [Utah State University](https://digitalcommons.usu.edu/cgi/viewcontent.cgi?article=1089&context=mae_facpub), which reports early flight tests by Foster and Bowman
- *Gull dynamic pitch stability*, [UC Davis](https://escholarship.org/content/qt94p5h32t/qt94p5h32t.pdf?v=lg), on "sluggish" and "sensitive" response
- FAA, [1-g stall speed rule](https://www.federalregister.gov/documents/2002/11/26/02-29667/1-g-stall-speed-as-the-basis-for-compliance-with-part-25-of-the-federal-aviation-regulations), 2002
- T. M. Foster, *Dynamic Stability and Handling Qualities of Small Unmanned Aerial Vehicles*, [BYU, 2004](https://scholarsarchive.byu.edu/etd/219)
- *Defining Handling Qualities of Unmanned Aerial Systems*, [NASA/CR-2020-220564](https://ntrs.nasa.gov/api/citations/20200002019/downloads/20200002019.pdf): damping, scaling, and Cessna 172 and Ultra Stick values
- D. Raymer, *Aircraft Design: A Conceptual Approach*: yaw target (tabulated in [IIT Madras notes](https://archive.nptel.ac.in/content/storage2/courses/101106035/lec48.pdf)) and body effect, equation 16.50
- Cessna 172 [fin sizes](http://www.temporal.com.au/c172.pdf) and [stability values](https://de3mirror.flightgear.org/fgdata/fgdata_2020_3/Aircraft-uiuc/models/cessna172/linear.html)
- R. Gilruth and M. White, *Analysis and Prediction of Longitudinal Stability of Airplanes*, [NACA Report 711](https://ntrs.nasa.gov/citations/19930091789), 1941: what the body and propeller cost
- MIL-F-8785C: weaving and spiral lines ([text of the standard](http://www2.coe.pku.edu.cn/tpic/2011971042474.pdf)), and [NASA/CR-2020-220564](https://ntrs.nasa.gov/citations/20200002019), appendix E, on using them for small drones
- NASA TN D-5857, the Navion in a full-scale tunnel, and the Ultra Stick 120: see [WHOLE_AIRCRAFT.md](WHOLE_AIRCRAFT.md)
- A. Dorobantu and colleagues, *System Identification for Small, Low-Cost, Fixed-Wing Unmanned Aircraft*, University of Minnesota: Ultra Stick 25e flight data
- Guessed weights: E. Şenelt, *Design and Manufacturing of a Tactical Unmanned Air Vehicle*, [METU, 2010](https://etd.lib.metu.edu.tr/upload/12612661/index.pdf), table 3. ATA-12 team, [Design/Build/Fly report](https://web.itu.edu.tr/yakute/ATA-12%20Final%20Design%20Report.pdf), Istanbul Technical University, section 8.2.1. Technion team, table 26 in the [2011 Design/Build/Fly winning reports](https://aiaa.org/wp-content/uploads/2024/12/2011-dbf-top-reports069ecc4e846a47169dff81b751eeec40.pdf). Elliott, [*Probabilistic Mass Growth Uncertainties*](https://www.iceaaonline.com/wp-content/uploads/2017/09/R1-3_Presentation_ProbabilisticMassGrowthUncertainties_Elliott.pdf), on NASA instruments
