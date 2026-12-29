# Benchmark against Ansys Fluent

A second opinion on Aeronaut's numbers, for the wing and tail of one design. You run four cases; a script does the comparing.

**Tested.** All four cases were run in Discovery and Fluent 2026 R1, and this page was corrected from them. Please correct it again when something differs.

## Before you start

- **Ansys is another model, not the truth.** Small aircraft fly where air is smooth on part of the wing and turbulent on the rest, which this setup does not predict. Trust it most for lift and moment, less for drag, and least near the stall. Wind tunnel data ranks above both.
- **Check your licence before publishing results or using them to change Aeronaut.** The free student version is for student projects. [Purdue's guidance](https://service.purdue.edu/TDClient/32/Purdue/KB/PrintArticle?ID=1819) says published work needs a research licence, and [Ansys's licence terms](https://ansys.com/content/dam/legal/license-terms-january-2025.pdf) restrict using results to create a competing or similar product. Until that is clear, keep results out of this public repository. Files in `benchmarks/` are ignored by git for that reason.

## 1. Make the files

```
pip install -r requirements-cad.txt
python scripts/export_cad.py examples/trainer.json benchmarks
python scripts/compare_cfd.py examples/trainer.json --blank benchmarks/results.csv
```

`trainer-air.step` is a block of air with the right half of the wing and tail already cut out. The numbers below are for the trainer.

The back edges are 1 mm thick instead of sharp, to save cells. The body and fin are left out, because Aeronaut's lift and moment leave them out too.

## 2. Name the faces (Ansys Discovery)

Open `trainer-air.step`. Select each face, make a group (named selection) with this exact name, and save as a Discovery file. Fluent reads the boundary type from the name.

| Face | Name |
|---|---|
| Front of the block (x = -10 m) | `inlet-front` |
| Top and bottom | `inlet-topbottom` |
| Back | `outlet` |
| Flat side touching the wing root (y = 0) | `symmetry-mirror` |
| Far side (y = 10 m) | `symmetry-side` |
| Wing skin | `wall-wing` |
| Tail skin | `wall-tail` |

Leave four faces unnamed: the flat wing tip and tail tip, and the two thin strips along the back edges. They are very hard to select. Fluent gathers them into one extra wall with a long name starting `open-cascade-step-translator`, called "the extra wall" below.

Check that `inlet-topbottom` holds both the top and the bottom. It is easy to pick only one.

## 3. Mesh (Fluent, Watertight Geometry)

Import the Discovery file in millimetres. Under Describe Geometry, choose fluid regions only, with no voids.

| Setting | Coarse | Fine |
|---|---|---|
| Face size on `wall-wing` and `wall-tail` | 12 mm | 8 mm |
| Face size on the extra wall | 3 mm | 1.5 mm |
| Smallest / largest size | 1.5 / 1000 mm | 1 / 700 mm |
| Curvature normal angle | 18 deg | 12 deg |
| Largest poly-hexcore cell | 768 mm | 512 mm |
| Boundary layers (uniform) | 18 | 18 |
| First layer height | 0.02 mm | 0.02 mm |
| Layer growth | 1.3 | 1.3 |

Set the extra wall's size by **zone**. The label with the same name is the whole box.

The 18 layers are about 7 mm thick together, close to the estimated thickness of the slow air near the back of the wing. Ten would be under 1 mm.

Fill the rest with poly-hexcore. The coarse mesh came to 853,004 cells and 2.16 million nodes, the fine one to 1,655,233 cells and 3.9 million nodes. The free student version stops at 1 million of either, so both need a university licence or much larger faces.

For the fine mesh, check the console says the smallest size was adjusted to 1. If it stays at 1.5, the front edge of the wing is hardly refined and the mesh check means little.

Start Fluent with 4 solver processes. Meshing worked with 8, but switching to the solver gave a licence error, so save the mesh before switching.

## 4. Solve

- Pressure-based, steady. Turbulence: k-omega SST.
- Air: density 1.225 kg/m3, viscosity 1.789e-5 kg/(m s), both constant.
- `inlet-front` and `inlet-topbottom`: 16 m/s, set by magnitude and direction from the table. Turbulence intensity 0.1%, viscosity ratio 1.
- `outlet`: 0 Pa gauge.

Change the direction of the air, not the model, so one mesh does every angle:

| Angle | Air direction (x, y, z) | Drag direction | Lift direction |
|---|---|---|---|
| -2 deg | 0.99939, 0, -0.03490 | same as the air | 0.03490, 0, 0.99939 |
| 1 deg | 0.99985, 0, 0.01745 | same as the air | -0.01745, 0, 0.99985 |
| 4 deg | 0.99756, 0, 0.06976 | same as the air | -0.06976, 0, 0.99756 |

Add three reports over `wall-wing`, `wall-tail` and the extra wall together, in newtons and newton metres:

1. Lift, along the lift direction.
2. Drag, along the drag direction.
3. Moment about the point (0.09, 0, 0) m, around the axis (0, 1, 0). Positive is nose up.

In the residual settings, untick every Check Convergence box, or Fluent may stop early. Run until all three reports stay flat for 200 iterations. Then check two things: y+ on the wing should be about 1 or lower, and the air going in and out should match to well under 1%.

Save the case **and data** when it finishes. A case saved before the run holds no results.

You only set this up once:

- **Fine mesh:** save it, switch to the solver and save that as a case too. Then read the coarse case and use Domain > Replace Mesh. Pick the case file, which is already in metres. Check that all three reports still have their three walls, then initialize.
- **Next angle:** change both inlets, the lift direction and the drag direction. The moment stays the same. Don't initialize: carrying on from the last answer needs only about 200 more iterations.

## 5. Four runs

| Run | Mesh | Angle | Why |
|---|---|---|---|
| 1 | coarse | 1 deg | Compared with run 2, shows how much the mesh matters |
| 2 | fine | 1 deg | Main result |
| 3 | fine | -2 deg | With run 4, gives static margin |
| 4 | fine | 4 deg | |

Type what Fluent reports for the half model straight into `results.csv`. The script doubles it.

## 6. Compare

```
python scripts/compare_cfd.py examples/trainer.json benchmarks/results.csv
```

What it says, and what to do:

- **Mesh not settled:** refine before believing anything else.
- **Static margin within 5 points:** the solver agrees for this shape. The simulation has no body, so the script leaves out what the referee takes off for a body and propeller.
- **Static margin further out than that:** worth chasing. First check the moment point and axis.
- **Drag:** this setup treats the air as turbulent from the front edge, so compare it with the "turbulent" column. The "smooth" column is what Aeronaut's thrust check uses.
- **Pressure pictures:** compare the pattern with the Cruise load colours on the web page. Aeronaut shows the difference between the lower and upper surface, not the pressure on one side.

Write your own prediction down before you run. It makes a mismatch much more useful.
