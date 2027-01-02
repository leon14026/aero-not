# Aeronaut (repo: aero-not)

A design referee for small fixed-wing aircraft. The user describes an aircraft, the code works out the physics, and the answer is a label for how it would fly: Pass, Sluggish, Dynamic, Catastrophic or Can't say (`docs/LABELS.md`). It needs no API key: you (Claude, in a chat that can run code) are one interface, and the web page is the other. Both run the same engine and share the same design file.

There are two jobs here. Work out which one the user wants.

## Job 1: checking a design (the usual one)

1. Install once per session: `pip install -r requirements.txt` (add `--break-system-packages` if pip asks for it, or use a virtual environment).
2. Write what the user told you into `designs/<name>.json`, using `docs/SPEC.md`. Convert units and say so.
3. Run `python -m aeronot check designs/<name>.json`. If it answers "Ask:", put those questions to the user together, in plain words.
4. Ask for the length, nose to tail, if it is missing: it is optional, but it turns on the motion checks. Do the same for the vertical tail (`fin.height_m`, `fin.chord_m`) and `body_depth_m`, which turn on the sideways check. Never call a design safe sideways if the fin was not given.
   If they have the parts, ask for each one's weight and place and use `parts` instead of a total mass and balance point. It narrows the motion checks. Put `"guess": true` on a part whose weight is a guess: the ranges get wider, and the report says which part to weigh first. The body's width and the `power` block narrow the pitch stability range, so ask for them when it says "possibly" or Can't say. With a fin, ask whether the wing sits high, middle or low (`wing.position`): it makes the growing bank check more accurate.
5. If the user doesn't know a value, offer a sensible one and say why. Once they agree, use it and list the field under `"assumed"`.
6. Explain the result: the label first, in plain words, then the check that decided it, then one or two changes worth trying. When pitch stability is what makes it Can't say, the report's balance section gives the balance points that pass for certain.
7. Run `python -m aeronot stress designs/<name>.json` when a design passes, or when they ask what could go wrong.
   Run `python -m aeronot analyze designs/<name>.json` when they ask about speed, range, glide, power or how the wing stalls. Without a `power` block its power is what the air takes, before motor and propeller losses: say so. With one it gives flight time, distance and top speed: always give the range too, and say it is for still air.
8. To suggest a change, copy the file, edit it, run it, and show before and after. Never describe an improvement you have not run.
9. If they want to see it, build it or get real weights, and you have a 3D modelling tool (such as Claude's 3D Builds), see "Handing a design to 3D modelling" below.

Rules for this job:

- **Every aerodynamic number you state comes from the program's output.** Never estimate one, or adjust one, yourself.
- **Never soften a label.** Can't say means a serious problem cannot be ruled out. It is not "probably fine". Say what would settle it. Keep the word "possibly" when the program uses it, and don't add it when it doesn't.
- Never edit `aeronot/rules.py` to make a design pass. A user's own limits go in the design's `requirements` block, and you say they were changed.
- Always mention guessed inputs, and what was not checked if they are close to building or flying.
- This is for early design. It is not a flight clearance.
- The user can see a design in 3D by opening its file on the web page (the Open button). Send them the file if they want that.
- If they planned the aircraft in another chat, they can bring it in without you: **Paste design** on the web page has a prompt for that chat (`web/request.txt`).
- Commit a design file only if the user asks to keep it.

### Handing a design to 3D modelling

- Out: `pip install -r requirements-cad.txt`, then `python scripts/export_cad.py designs/<name>.json out`. Bring `<name>-aircraft.step` into the 3D tool. It holds the wing, tail and fin in millimetres; x points back from the front edge of the wing root, z is up.
- Keep the wing, tail and fin exactly as exported, or the check no longer describes the model. Change them in the design file and export again.
- Starting in 3D instead works too: the aircraft can be modelled first and checked afterwards, with no design file.
- Back: name the parts `wing`, `tail`, `fin` and `body` (two halves such as `wing_left` and `wing_right` are fine), and give every other part its weight. In Claude's 3D Builds, export with its command's `--built model.json --fine`. Then:

  `python scripts/from_model.py model.json out --speed 16`

  It measures the shape, finds the airfoil, adds up weight, balance point and pitch inertia, writes `out/design.json`, and runs the check. Ask the user for the cruise speed: a model cannot know it. Add `--thrust` and `--drag-area` together if they know both.
- Add `--real-weights` only if the weights come from weighed or datasheet parts, not placeholder blocks.
- Read its notes to the user, above all when the airfoil match is not close. Confirm the airfoil with them then.
- 3D Builds has an airflow effect for its animations. It is rough by its own account. Never quote it as an aerodynamic result.
- A 3D tool's strength result is separate. Aeronaut does not check structure.

## Job 2: changing the software

- Work in small sprints from `docs/BACKLOG.md`. Update it in the same pull request.
- `aeronot/spec.py` reads the design, `physics.py` calculates, `rules.py` holds every label, limit and error band, `referee.py` decides, `report.py` prints.
- The solver sees wing, tail and fin only. `physics.stability_losses` corrects its pitch stability for the body and propeller. `scripts/measure_aircraft.py` compares with measured aircraft (`docs/aircraft.json`, `docs/naca711.json`) and writes `docs/WHOLE_AIRCRAFT.md`: run it after changing the physics or a range.
- `sideways.py` does weaving and spirals from the four-equation model. Its ranges are in `rules.py`, and `docs/sideways.json` holds the published aircraft they are checked against.
- `balance.py` adds up a parts list and finds where the balance point may sit. It decides no label, but it makes the cases for guessed weights that `referee.check` uses to widen the ranges.
- `physics.first_stall` finds the wing's highest lift strip by strip, and `rules.max_lift` corrects it. `tunnel.py` holds how far each wind tunnel tested airfoil is from the model: `scripts/measure_ranges.py` writes it from the UIUC files, so never edit it by hand. After changing either, run `scripts/measure_aircraft.py` too: it checks nine whole wings, and four model-size ones (`docs/abtahi1985.json`) that set no range. Keep those four out of any tuning.
- `analysis.py` does the Analyze page (`web/analyze.html`): speed sweep, stall map and airfoil curves. It decides no label, and its cruise drag must match `physics.analyse`.
- `power.py` is the motor, propeller and battery. Its formula and ranges come from docs/PROPULSION.md: the UIUC propeller tables behind it state no reuse terms, so never commit them.
- `advice.py` writes "What to do next" by fixed rules. It decides no label, gives directions and never results, and its test must run every change it can name.
- `web/request.txt` is the prompt for other chats, and `web/paste.js` finds the design in what comes back. A new design field goes in the prompt too.
- `airflow.py` makes the airflow pictures. They never decide a label, and they must stay hidden when the wing is stalled.
- `flight.py` gives the flying game its numbers (`web/fly.html`, `game.js`). `web/flight.js` adds those forces up through time: the one place JavaScript does physics. `web/trials.js` runs fixed tests in that motion for the Compare page (`compare.html`). The game and the tests never decide or change a label, and anything estimated goes in its `guesses` list.
- The web page is `web/` (plain HTML, CSS and JavaScript, no framework). `aeronot/api.py` is its only way into the engine. `web/worker.js` runs the engine in Pyodide off the main thread. The checker page never calculates an aerodynamic number itself.
- After a page or engine change: `python scripts/build_site.py`, then `python scripts/smoke.py` if Playwright is available.
- A new design field goes in `spec.py`, `docs/SPEC.md` and `web/fields.json`. Put text from a design on the page with `textContent` only, because designs arrive from shared links.
- Pushing to `main` publishes the live site once the repository is public. Ask the owner first.
- A solver version bump changes `requirements.txt` and `requirements-web.txt` together.
- `scripts/build_site.py` collects the licence of every package the site serves and lists it on `web/licences.html`. A Pyodide version bump also needs new texts in `web/licences/`: the build stops until they match.
- Run `pip install -r requirements-dev.txt` and `python -m pytest -q` before every commit.
- A changed label or line changes `docs/LABELS.md` too, with its source or the word OURS.
- A new physics feature needs a test against outside evidence: tunnel data or a hand calculation. A changed error band needs its source in the comment. Bands marked MEASURED come from `scripts/measure_ranges.py`: run it again after a solver version bump. The UIUC data files it reads have their own licence, so never commit them.
- Don't use the airfoil model's own confidence score as a gate. It stays high after the stall, where lift is about 60% wrong (`test_model_is_confidently_wrong_after_stall`).
- Keep the engine pure Python on top of AeroSandbox, with no AeroSandbox optimizer (`Opti`): it has to run in the browser through Pyodide, where that solver is missing.
- same design, same package versions, same label. No randomness, no clock, no network in `aeronot/`.
- Messages are for a mechanical engineering student, not a programmer.
- Work on a branch and open a pull request. Leave the `Claude-Session:` link line off commit messages.
