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

## Sprint 3: measured error ranges (0.3, this version)

- [x] Low-speed airfoil tunnel data: nine airfoils, Reynolds number 100,000 to 460,000
- [x] Ranges for airfoil lift and drag that depend on Reynolds number
- [x] Extra scrollbar on wide screens removed

## Found by trying real aircraft (December 2026)

- [x] A balance point typed in the wrong units is refused with a clear message, instead of a meaningless answer
- [x] A published research aircraft added as a test
- [x] Behaviour labels instead of pass or fail (0.4, `docs/LABELS.md`). A design that is too stable is now Sluggish, never Catastrophic

## Next: the ranges still marked ASSUMED

- [ ] Whole-wing tunnel data (maximum lift and induced drag)
- [ ] Whole-aircraft data (stability and trim)
- [ ] Rough or home-built wing surfaces

## Later

- [ ] How it moves, not just whether it is stable: pitch frequency and damping, which would allow real MIL-F-8785C levels (needs weight distribution)
- [ ] OpenVSP (NASA) as a second opinion: disagreement becomes Can't say
- [ ] Sideways stability and vertical tail
- [ ] Propeller and battery: flight time
- [ ] Design search: find a better wing for a mission
