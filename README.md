# Aeronaut

**Aero, or not?** A design referee for small fixed-wing aircraft, such as student competition planes and drones.

Describe an aircraft and get a label for how it would fly:

| | |
|---|---|
| **Pass** | Steady, with margin to spare |
| **Sluggish** | Flies, but slow to respond or short of power |
| **Dynamic** | Flies, but lively and close to its limits |
| **Catastrophic** | Cannot hold steady flight as designed |
| **Can't say** | The model cannot rule out a serious problem |

Claude or the web page does the talking. Fixed, tested code does every calculation, so the same design gets the same label. [What the labels mean, and where they come from](docs/LABELS.md).

Aerodynamic models give a confident number even where they are wrong. So every check here has an error range, and a design whose range crosses a line is called "possibly" sluggish or dynamic instead of a clean Pass.

## Use it in the browser

Live page: https://leon14026.github.io/aero-not/. Fill in the form, or load an example. The solver runs on your own device, with no account, no install and no graphics card. The first visit downloads about 48 MB, and your browser keeps it until the solver itself changes.

No AI is involved: the page does the whole check by itself, and **What to do next** under the label says what to fill in and which way to change the design.

**Save** gives you a design file that a Claude chat can read, and **Open** reads one back.

**Paste design** brings in an aircraft you planned in a chat. Copy the prompt into that chat, then paste its answer on the page. The chat only fills in the form.

## Fly it

**Fly it** on the web page puts you behind your own design: keyboard or touch, wind if you want it, a take-off, eight hoops round a circuit, and a landing. A steadiness gauge shows how close the wing is to stalling and whether the aircraft settles after a bump, and a wind reader shows where the wind comes from. The examples include the same trainer with one thing wrong at a time, so you can feel what Sluggish, Dynamic and Catastrophic mean.

How it answers angle, slip, roll and turn comes from the same solver as the labels. Control strength, sideways weight spread, thrust at different speeds, the wheels and everything after a stall are estimates, and the game lists them. It decides no label, and flying well in it does not show that the real aircraft would.

## Analyze

**Analyze** takes one design through every speed: drag and what causes it, power, the best glide and longest-flight speeds, where the wing stalls first, and the airfoil's own curves. Move the speed slider and everything follows. On the command line: `python -m aeronot analyze designs/<name>.json`.

Fill in the motor, propeller and battery and it adds flight time, distance and top speed. How accurate that is: [docs/PROPULSION.md](docs/PROPULSION.md).

## Parts list

List the parts with their weights and places, and Aeronaut works out the mass, balance point and pitch inertia, shows how much each part matters, and says how far to move one if the balance is off. Mark a weight as a guess and the ranges get wider to allow for it. See `examples/parts_list.json`.

## Compare two designs

**Compare** gives two designs the same pull, side gust, roll and take-off, and draws both answers together with every check. Press it, change your design, and press it again to see before and after. The tests use the game's motion, so they carry the same estimates and decide no label.

## Use it with Claude

1. Fork or copy this repository.
2. Open it in a Claude chat that can run code and reach your copy on GitHub.
3. Say something like: *"Check a plane with a 1.8 m wingspan, 1.6 kg, cruising at 16 m/s."*

Claude reads `CLAUDE.md`, asks for what is missing and runs the check. No API key is needed.

## Use it without Claude

```
pip install -r requirements.txt
python -m aeronot check examples/trainer.json
python -m aeronot stress examples/trainer.json
```

`check` judges one design. `stress` repeats it for a fixed set of bad days: heavier, slower, balance point moved, thinner air. Tested on Python 3.13. No graphics card needed.

## Publish your own copy

1. Fork the repository and keep it public.
2. In **Settings > Pages**, set **Source** to **GitHub Actions**.
3. In the **Actions** tab, allow workflows, then run **Publish to GitHub Pages**.

To build it on your own computer:

```
python scripts/build_site.py
python -m http.server -d dist 8000
```

## Take a design further

- **Model it in 3D, then check it:** design an aircraft with Claude's 3D Builds, then ask Claude to check it with this repository. `scripts/from_model.py` measures the wing, tail and fin, recognises the airfoil, adds up the weights, and runs the check. The wing and tail need straight edges, and the parts need the names `wing`, `tail`, `fin` and `body`.
- **Check it, then model it:** `python scripts/export_cad.py examples/trainer.json out` writes a STEP file of the wing, tail and fin for any CAD program.
- **Second opinion:** [docs/ANSYS.md](docs/ANSYS.md) is a step-by-step benchmark against Ansys Fluent.

The STEP and Ansys files need `pip install -r requirements-cad.txt`.

## What it checks

| Check | Question |
|---|---|
| Speed ratio | Is cruise speed safely above stall speed? |
| Gust | Does a 3 m/s upward gust stall the wing? |
| Stability | Is the balance point in the right place? |
| Trim | Can the tail hold the aircraft level? |
| Thrust (optional) | Is there enough thrust for cruise? |
| Motion (optional, needs the length) | After a bump, does the nose come back quickly, and does it settle or keep bobbing? |
| Sideways (optional, needs the fin) | After a sideways push, does the fin swing the nose back? |

**The load picture** on the web page colours the aircraft by how hard the air pushes on each patch, in cruise or in a sideways push.

**The airflow pictures** show the paths of the air over the aircraft, and speed or pressure contours in a slice through the wing. They leave out friction, so they show no wake or stall.

**Not checked:** structure, rolling and weaving, propeller wash, fuselage lift, control surface size, take-off, battery life. This is an early design aid, not a flight clearance.

## How far to trust it

Airfoil model against NASA's NACA 0012 tunnel data (Ladson, NASA TM 4074, 1988), at a Reynolds number of 6 million:

| Angle of attack | Average lift error | Average drag error |
|---|---|---|
| Up to 10 deg | 5% | 2% |
| 10 to 15.5 deg | 6% | 5% |
| 15.5 to 17.5 deg | 6% | 16% |
| Above 17.5 deg (stalled) | 62% | 89% |

Small aircraft fly at far lower Reynolds numbers, where errors are larger. So the model was also compared with the University of Illinois low-speed tunnel tests:

| | Typical | Range |
|---|---|---|
| Real maximum lift, compared with the model (74 airfoils) | 6% lower | 16% lower to 4% higher |
| The same, for 4 airfoils with a lot of camber, Reynolds number below 125,000 | 25% lower | 33% to 9% lower |
| Real friction drag (9 airfoils), Reynolds number below 125,000 | 20% higher | 4% lower to 43% higher |
| Real friction drag (9 airfoils), above 125,000 | 10% higher | 2% lower to 21% higher |

The referee's ranges for airfoil lift and drag cover these results, and an airfoil that was in the tests uses its own. Details are in [docs/VALIDATION.md](docs/VALIDATION.md). The ranges for pitch stability, yaw stiffness and maximum lift are checked against whole aircraft and wings in [docs/WHOLE_AIRCRAFT.md](docs/WHOLE_AIRCRAFT.md). Trim, induced drag and fuselage drag are still engineering estimates.

## Built on

[AeroSandbox](https://github.com/peterdsharpe/AeroSandbox) and [NeuralFoil](https://github.com/peterdsharpe/NeuralFoil) by Peter Sharpe. The web page also uses [Pyodide](https://pyodide.org), [CasADi](https://web.casadi.org), [SciPy](https://scipy.org) and the [Barlow](https://github.com/jpt/barlow) typeface. The tunnel data comes from [NASA's Turbulence Modeling Resource](https://tmbwg.github.io/turbmodels/naca0012_val.html). The propeller formula was fitted to measurements in the [UIUC Propeller Database](https://m-selig.ae.illinois.edu/props/propDB.html). The error ranges use measurements produced under the [UIUC Low-Speed Airfoil Test program](https://m-selig.ae.illinois.edu/uiuc_lsat.html).

## Licence

The code in this repository is under the [MIT licence](LICENSE): use it, change it and share it, and keep the copyright notice. The packages and typeface listed above keep their own licences. The web page serves all of their texts on its Licences page, which the build puts together from the packages. [CasADi](https://web.casadi.org) is under the LGPL.
