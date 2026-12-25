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

A design can set its own Pass limits in its `requirements` block. If it sets a highest stall speed, going over it is Dynamic.

**Static margin** is how far the balance point sits ahead of the neutral point, the place where the aircraft stops correcting itself.

## What the literature says

- **Grades, not pass or fail.** The US military standard MIL-F-8785C sorts flying qualities into three levels: clearly good enough, good enough with more pilot effort, and controllable but only with excessive effort. Our Pass, middle labels and Catastrophic follow that idea. They are **not** those official levels, which need motion data we do not calculate.
- **Two directions of trouble.** Research on pitch response describes aircraft as either "sluggish" or "sensitive" to the controls. That is why we have both Sluggish and Dynamic, not one middle grade.
- **Below 0.** MIT's aircraft design notes describe a negative static margin as very difficult or impossible to control.
- **5 and 30.** The same notes recommend 5 to 15, and call about 40 undesirable because large tail changes are needed as speed changes. Our upper line of 30 sits between, because docile trainers and small drones are often built with margins of 15 to 25.
- **1.3 times stall speed.** This is the approach-speed margin long used in US airliner rules (14 CFR Part 25).

## What is our own judgement

The upper static margin line of 30, the 3 m/s gust, the 8 and 15 degree tail limits, the 1.5 thrust ratio, and the label names. Small aircraft have no agreed standard, and early flight tests suggest that full-size limits do not carry over directly to them.

## Sources

- MIL-F-8785C, *Flying Qualities of Piloted Airplanes*. Summary of the levels: [MathWorks](https://www.mathworks.com/help/aeroblks/flying-quality-analysis-for-6dof-de-havilland-beaver-airframe.html)
- MIT OpenCourseWare 16.01 Unified Engineering, [Lab 8 notes](https://ocw.mit.edu/courses/16-01-unified-engineering-i-ii-iii-iv-fall-2005-spring-2006/ffbff8a4985ee6ea819afb90c40834e3_spl8.pdf)
- *Pitch Dynamics of Unmanned Aerial Vehicles*, [Utah State University](https://digitalcommons.usu.edu/cgi/viewcontent.cgi?article=1089&context=mae_facpub), which reports early flight tests by Foster and Bowman
- *Gull dynamic pitch stability*, [UC Davis](https://escholarship.org/content/qt94p5h32t/qt94p5h32t.pdf?v=lg), on "sluggish" and "sensitive" response
- FAA, [1-g stall speed rule](https://www.federalregister.gov/documents/2002/11/26/02-29667/1-g-stall-speed-as-the-basis-for-compliance-with-part-25-of-the-federal-aviation-regulations), 2002
