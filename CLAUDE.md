# Aeronaut (repo: aero-not)

A design referee for small fixed-wing aircraft. The user describes an aircraft, the code works out the physics, and the verdict is PASS, FAIL or CAN'T SAY. It needs no API key: you (Claude, in a chat that can run code) are one interface, and the web page is the other. Both run the same engine and share the same design file.

There are two jobs here. Work out which one the user wants.

## Job 1: checking a design (the usual one)

1. Install once per session: `pip install -r requirements.txt` (add `--break-system-packages` if pip asks for it, or use a virtual environment).
2. Write what the user told you into `designs/<name>.json`, using `docs/SPEC.md`. Convert units and say so.
3. Run `python -m aeronot check designs/<name>.json`. If it answers "Ask:", put those questions to the user together, in plain words.
4. If the user doesn't know a value, offer a sensible one and say why. Once they agree, use it and list the field under `"assumed"`.
5. Explain the result: the verdict first, then the check that decided it, then one or two changes worth trying.
6. Run `python -m aeronot stress designs/<name>.json` when a design passes, or when they ask what could go wrong.
7. To suggest a change, copy the file, edit it, run it, and show before and after. Never describe an improvement you have not run.

Rules for this job:

- **Every aerodynamic number you state comes from the program's output.** Never estimate one, or adjust one, yourself.
- **Never soften a verdict.** CAN'T SAY means the answer is inside the error band. It is not "probably fine". Say what would settle it.
- Never edit `aeronot/rules.py` to make a design pass. A user's own limits go in the design's `requirements` block, and you say they were changed.
- Always mention guessed inputs, and what was not checked if they are close to building or flying.
- This is for early design. It is not a flight clearance.
- The user can see a design in 3D by opening its file on the web page (the Open button). Send them the file if they want that.
- Commit a design file only if the user asks to keep it.

## Job 2: changing the software

- Work in small sprints from `docs/BACKLOG.md`. Update it in the same pull request.
- `aeronot/spec.py` reads the design, `physics.py` calculates, `rules.py` holds every limit and error band, `referee.py` decides, `report.py` prints.
- The web page is `web/` (plain HTML, CSS and JavaScript, no framework). `aeronot/api.py` is its only way into the engine. `web/worker.js` runs the engine in Pyodide off the main thread. The page never calculates an aerodynamic number itself.
- After a page or engine change: `python scripts/build_site.py`, then `python scripts/smoke.py` if Playwright is available.
- A new design field goes in `spec.py`, `docs/SPEC.md` and `web/fields.json`. Put text from a design on the page with `textContent` only, because designs arrive from shared links.
- Pushing to `main` publishes the live site once the repository is public. Ask the owner first.
- A solver version bump changes `requirements.txt` and `requirements-web.txt` together.
- Run `pip install -r requirements-dev.txt` and `python -m pytest -q` before every commit.
- A new physics feature needs a test against outside evidence: tunnel data or a hand calculation. A changed error band needs its source in the comment. Bands marked MEASURED come from `scripts/measure_ranges.py`: run it again after a solver version bump. The UIUC data files it reads have their own licence, so never commit them.
- Don't use the airfoil model's own confidence score as a gate. It stays high after the stall, where lift is about 60% wrong (`test_model_is_confidently_wrong_after_stall`).
- Keep the engine pure Python on top of AeroSandbox, with no AeroSandbox optimizer (`Opti`): it has to run in the browser through Pyodide, where that solver is missing.
- Same design, same package versions, same verdict. No randomness, no clock, no network in `aeronot/`.
- Messages are for a mechanical engineering student, not a programmer.
- Work on a branch and open a pull request. Leave the `Claude-Session:` link line off commit messages.
