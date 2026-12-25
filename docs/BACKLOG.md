# Backlog

Short sprints. Each one ends with something usable.

## Sprint 1: check a design from a chat (0.1, done)

- [x] Design file with clear questions for anything missing
- [x] Five checks with error ranges and three verdicts
- [x] Stress test with fixed scenarios
- [x] Instructions for Claude in `CLAUDE.md`
- [x] Tests against NASA tunnel data and a hand calculation

## Sprint 2: the web page (0.2, this version)

- [x] Same engine in the browser through Pyodide, no graphics card needed
- [x] Form, verdict, and a 3D view of the aircraft
- [x] Open and save the same design file the chat uses
- [x] Share a design as a link
- [ ] Owner: try it on his own laptop and phone

## Sprint 3: measured error ranges

- [ ] Low-speed airfoil tunnel data (Reynolds number 100,000 to 500,000)
- [ ] Whole-wing and whole-aircraft tunnel data
- [ ] Replace every range marked ASSUMED in `aeronot/rules.py`

## Later

- [ ] OpenVSP (NASA) as a second opinion: disagreement becomes CAN'T SAY
- [ ] Sideways stability and vertical tail
- [ ] Propeller and battery: flight time
- [ ] Design search: find a better wing for a mission
