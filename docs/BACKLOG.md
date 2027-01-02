# Backlog

Short sprints. Each one ends with something usable.

## Sprint 1: check a design from a chat (0.1, done)

- [x] Design file with clear questions for anything missing
- [x] Five checks with error ranges and three answers
- [x] Stress test with fixed scenarios
- [x] Instructions for Claude in `CLAUDE.md`
- [x] Tests against NASA tunnel data and a hand calculation

## Sprint 2: the web page (0.2, done)

- [x] Same engine in the browser through Pyodide, no graphics card needed
- [x] Form, verdict, and a 3D view of the aircraft
- [x] Open and save the same design file the chat uses
- [x] Share a design as a link
- [ ] Owner: try it on his own laptop and phone

## Sprint 3: measured error ranges (0.3, done)

- [x] Low-speed airfoil tunnel data: nine airfoils, Reynolds number 100,000 to 460,000
- [x] Ranges for airfoil lift and drag that depend on Reynolds number
- [x] Extra scrollbar on wide screens removed

## Found by trying real aircraft (December 2026)

- [x] A balance point typed in the wrong units is refused with a clear message, instead of a meaningless answer
- [x] A published research aircraft added as a test
- [x] Behaviour labels instead of pass or fail (0.4, `docs/LABELS.md`). A design that is too stable is now Sluggish, never Catastrophic

## Sprint 5: how the nose moves (0.5, done)

- [x] Speed and damping of the nose after a bump, with lines taken from pilots' comments on small drones
- [x] A plot of the nose settling
- [x] Checked against a flight-tested drone and a Cessna 172

## Sprint 6: sideways push and load picture (0.6, done)

- [x] Fin (vertical tail) in the design file and the drawing
- [x] Does it straighten after a sideways push? Checked against a Cessna 172
- [x] Contour colours on the aircraft: cruise load and sideways push

## Sprint 7: Ansys benchmark kit and CAD export

- [x] STEP export: the aircraft for CAD, and the air around half of it for flow simulation
- [x] Guide, blank results sheet and comparison script
- [x] Instructions for handing a design to a 3D modelling tool and bringing weights back
- [x] All four cases run in Fluent, and the guide corrected from them: faces, layer count, sizes by zone, swapping the mesh, saving the data
- [ ] Owner: check what the Ansys licence allows before any result is used here
- [ ] CI does not run the CAD tests, because the CAD package is large

## Sprint 8: from a 3D model to a label

- [x] `scripts/from_model.py`: measure a 3D Builds model, recognise the airfoil, add up the weights, run the check
- [x] Tested on models facing three ways, with sweep, twist, taper and split wings
- [ ] Read STEP and STL files from other CAD programs (they carry no weights)

## Sprint 9: airflow pictures (0.7, done)

- [x] Streamlines over the aircraft, coloured by speed
- [x] A slice through the wing with speed and pressure contours, checked against two exact answers

## Sprint 10: fly it (0.8, done)

- [x] A flying game on its own page, using the open design's own numbers
- [x] Keyboard, phone controls, wind, a hoop course and landing
- [x] Turning forces checked against a Cessna 172
- [x] Test flights with real key presses (0.8.1): gentler nose keys, bigger hoops, and a missed hoop says so and moves you on
- [ ] Owner: play it on a laptop and a phone, and say what feels wrong
- [ ] Sound, game controllers

## Sprint 12: runway and faulty examples (0.9, done)

- [x] Wheels, take-off, a circuit that comes back to the runway, landing and braking
- [x] Four more examples, each the trainer with one thing wrong: Sluggish, two kinds of Dynamic, and Catastrophic sideways
- [x] Labels in the Examples list, and a "What to expect" line in the game, each one measured by a test
- [ ] Wheel positions as design fields, if a real design needs them

## Sprint 13: download once (0.9.1, done)

- [x] The browser keeps its own copy of Python and the solver, so a refresh or a new version of the site does not download them again

## Sprint 14: compare (0.10, done)

- [x] Two designs side by side: the same pull, gust, roll and take-off, and every check
- [x] Before and after: the checker's Compare button keeps the first design and replaces the second

## Sprint 15: parts list (0.11, done)

- [x] Parts list instead of a typed-in mass and balance point, on the page, in design files and from 3D models
- [x] Where the balance point may sit, how much each part matters, and how far to move one to fix it
- [x] Guessed weights widen the ranges, not only get listed (sprint 24)

## Sprint 16: analyze (0.12, done)

- [x] Speed sweep: drag, power, best glide and longest flight, with ranges
- [x] Where the wing stalls first, and how close each part is at any speed
- [x] Airfoil curves at the design's own Reynolds numbers, with what tunnel tests found

## Sprint 17: motor, propeller, battery (0.13, done)

- [x] Thrust at any speed from the propeller, motor and battery, used by the thrust check and the game
- [x] Flight time, distance and top speed, with ranges
- [x] Checked against wind tunnel propellers and a motor maker's test stand (docs/PROPULSION.md)
- [ ] A list of common motors to pick from
- [ ] Propellers over 14 inch, and three blades
- [ ] Offline CFD to correct body drag and the join between wing and body

## Sprint 18: whole aircraft (0.14, done)

- [x] Compared with three measured aircraft: Ultra Stick 120, Navion and Cessna 172 (docs/WHOLE_AIRCRAFT.md)
- [x] Pitch stability now allows for the body and propeller. Many more designs get Can't say: 43% of 300 random ones, up from 11%
- [x] The fin stands on the tail instead of at the wing's height, which had cost it up to half its strength
- [x] Low end of maximum lift lowered to fit measured wings

## Sprint 19: body and propeller (0.15, done)

- [x] Pitch stability lost to the body and the propeller, from their sizes (NACA Report 711), instead of one figure for everything
- [x] Checked against nine aircraft measured in flight: out by 2.4 points at most
- [x] The range is 11 points wide when both are given, where it was 15. Can't say drops from 43% to 27% of 300 random designs, and to 21% with a parts list
- [x] Body width and propeller position as optional fields, and the report says which details would narrow the range

## Sprint 20: small tails (0.16, done)

- [x] Tested whether small tails lose lift at low speed: they do not, so the pitch stability range stays as it was
- [x] Tested whether the wing's lift acts further forward at low speed: about half a point on average, too little to matter
- [x] Small surfaces and real fins both pull harder than the solver says, so the fin's best guess goes up 15% and its range is narrower

## Sprint 21: weaving and spirals (0.17, done)

- [x] Checks for weaving (Dutch roll) and for a bank that grows by itself, with lines from the US military standard. A fin that is too large is now flagged
- [x] Compared with a Cessna 172, NASA's Ultra Stick 120 and an Ultra Stick 25e in flight
- [x] An example with a big fin and a flat wing
- [x] Where the wing sits is one unknown with two effects, so they now change together. On 275 random designs with every check on, Pass goes from 36 without the two new checks to 26 with them. Before this correction it fell to 5
- [ ] Yaw damping of small drones, which is two to three times the solver's

## Sprint 22: where the wing sits (0.18, done)

- [x] `wing.position`: high, middle or low. Read from 3D models too
- [x] Its effect now grows with the size of the body, where it was one number taken from a Cessna
- [x] Checked against NACA wind tunnel models. The spiral best guess for the Cessna and both Ultra Sticks is now close to the published values
- [x] On 275 random designs with every check on, 13 pass if the position is not given (26 before this sprint), 25 with a high wing, 15 middle and 7 low. The best guess is better, but the range is not narrower: covering how roll follows yaw on the Cessna made it wider
- [ ] The flying game does not use it yet

## Sprint 23: small drones (0.19, done)

- [x] A second small drone for pitch stability: the half-scale Pioneer, 2.5 m, measured in flight. Thirteen aircraft now, two of them small
- [x] A propeller behind the balance point now raises the top of the pitch stability range. The Pioneer did not fit without it
- [x] Yaw damping: looked for a better number and did not find one. Two flight tests of the same type of drone differ by a factor of two, so the range stays
- [ ] A third small drone with a tail and full dimensions. Candidates we could not read: 1/3-scale Yak-54 (University of Kansas), SIG Rascal 110 (Air Force Institute of Technology), full-size Pioneer (tail position missing)

## Sprint 24: guessed weights (0.20, done)

- [x] A guessed part weight, total mass or balance point widens every range, using what estimates were found to be off by
- [x] The report says what the guesses do to the total and the balance point, what the label would be if they were right, and which part to weigh first
- [ ] More aircraft weighed part by part against their estimates. So far there is one
- [ ] A guessed place, and other guessed sizes, should widen the ranges too
- [ ] The Analyze page's ranges take a guessed weight as exact, and say so
- [ ] With guesses a check runs up to five times the solver, so the page takes about twice as long. Moving the balance point could reuse the solver's answers

## Sprint 25: from a chat to a label, and without one (0.21, done)

- [x] **Paste design**: a prompt to copy into the chat where an aircraft was planned, and a box for its answer. The page finds the design in the text
- [x] Fields the solver does not know can be left out with one button. Before, they stopped the check with no way to remove them on the page
- [x] **What to do next**, worked out by the engine: what to fill in or weigh, and which way to change the design. A test runs every change it names
- [x] The label with the guesses taken as right stands next to the label itself
- [x] The page fits a phone's width. The list of examples used to push it wider
- [ ] Try the prompt in real chats, and improve what they get wrong

## The game on a phone

- [x] Held sideways, the Fly button is on the screen and the header gets out of the way while flying
- [x] A stick that jumps to the right thumb, a wide throttle, pause and start again
- [x] A slow phone gets a less sharp picture instead of a slower one
- [x] The page test flies a take-off with two thumbs at once
- [x] Owner tried it on a real phone: it feels good

## Gauges in the game

- [x] Steadiness gauge: a dot for where the air meets the wing, with the last two seconds behind it. It reads the motion of the game and decides no label
- [x] Wind reader: where the wind comes from, seen from the nose, and how fast. A windsock stands by the runway
- [x] Both fit a phone, upright and sideways, clear of the thumbs

## Licence texts on the site

- [x] A Licences page with the text for everything the site serves: Pyodide, Python, CasADi (LGPL), the Python packages and the typeface
- [x] The build stops if a package has no licence text, or if one is not on the page

## Sprint 26: the stall (0.22, done)

- [x] 78 airfoils from all six volumes of the UIUC tests compared with the model, up from 8. The old low end above Re 125,000 (10% down) was too narrow: Avistar, BE50 and PT-40 are 13 to 16% down
- [x] An airfoil that was in the tests uses its own result. The very cambered ones no longer widen the range for the others
- [x] The lift of the whole wing comes from its own shape, strip by strip, with the tail's push included. The old rule, 90% of the airfoil's lift for every wing, was too hopeful for all nine wings we have a measurement for
- [x] Seven bare wings from NACA TN 1270 added as evidence
- [x] The label of every example is the same as before. On the same 510 random designs, the gust check now gives a certain answer for 173 instead of 111. Nearly all of the difference is designs that are now Dynamic for certain, because the best guess is lower. Designs that pass everything for certain stay about the same (18, before 19)

## Sprint 27: model-size wings (0.22.1, this version)

- [x] 21 results from four small wings (Virginia Tech, 1985) compared with the stall range. All are inside it, and none were used to set it
- [x] A warning for designs that stall below a Reynolds number of 100,000, where one of those wings lost a third of its lift at once. No label changes

## Next: make the ranges narrower again, with evidence

Which range costs the most now? Of the same 510 random designs, 173 pass every check but thrust on the best guess, and 18 pass for certain. Halving the pitch ranges makes that 29, the sideways ones 29, the stall ones 25, and all of them 75. Random designs often sit near a line, so this ranks the ranges. It is not a pass rate.

- [ ] Stall: model-size wings with more airfoils. The four we have all use the same one
- [ ] Stall below a Reynolds number of 100,000: which airfoils lose their lift at once, and how still does the air have to be
- [ ] Why the Ultra Stick 120 is less stable than the formulas say: slowed air behind the body, or the assumed balance point
- [ ] More measured aircraft, above all small ones with slim bodies
- [ ] Trim (one aircraft so far) and induced drag
- [ ] Rough or home-built wing surfaces: a field for it. A rough strip near the front edge cost 3% of the lift in the middle case and 20% in the worst (80 UIUC runs)

## Later

- [ ] Friction in the slice picture: wake and where the flow breaks away
- [ ] OpenVSP (NASA) as a second opinion: disagreement becomes Can't say
- [ ] Colour the wing by how close each part is to stalling
- [ ] Design search: find a better wing for a mission
