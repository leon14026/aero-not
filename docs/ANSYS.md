# Benchmark against Ansys Fluent

A second opinion on Aeronaut's numbers, for the wing and tail of one design. You run four cases; a script does the comparing.

**Not tested yet.** These steps were written from Ansys's documentation and have not been run in Ansys. The mesh sizes are starting points. Please correct this page when something differs.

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
| Wing: skin and tip | `wall-wing` |
| Tail: skin and tip | `wall-tail` |
| The two thin strips along the back edges | `wall-edges` |

## 3. Mesh (Fluent, Watertight Geometry)

Import the Discovery file in millimetres. Under Describe Geometry, choose fluid regions only, with no voids.

| Setting | Coarse | Fine |
|---|---|---|
| Face size on `wall-wing` and `wall-tail` | 12 mm | 8 mm |
| Face size on `wall-edges` | 3 mm | 1.5 mm |
| Smallest / largest size | 1.5 / 1000 mm | 1 / 700 mm |
| Boundary layers | 10 | 14 |
| First layer height | 0.02 mm | 0.02 mm |
| Layer growth | 1.3 | 1.3 |

Fill the rest with poly-hexcore. The student version stops at 1 million cells or nodes, and this kind of mesh has more nodes than cells, so watch both. If you go over, raise the face size on the skins first.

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

Add three force reports over `wall-wing`, `wall-tail` and `wall-edges` together, in newtons:

1. Lift, along the lift direction.
2. Drag, along the drag direction.
3. Moment about the point (0.09, 0, 0) m, around the axis (0, 1, 0). Positive is nose up.

Run until all three reports stay flat for 200 iterations. Then check y+ on the wing: it should be about 1.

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
