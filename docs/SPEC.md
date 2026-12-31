# Design file

A JSON file in metres, kilograms, seconds, newtons and degrees. A dot means a nested block: `wing.span_m` is `span_m` inside `wing`. See `examples/trainer.json`.

Positions are measured backwards from the front edge of the wing root.

## Required

| Field | Accepted range | Question |
|---|---|---|
| `mass_kg` | 0.05 to 150 | What is the all-up mass in kg, including battery and payload? |
| `cruise_speed_ms` | 3 to 100 | What is the cruise speed in m/s? |
| `cg_x_m` | -5 to 10 | How far behind the wing root's front edge is the centre of gravity, in metres? |
| `wing.span_m` | 0.2 to 20 | What is the wingspan, tip to tip, in metres? |
| `wing.root_chord_m` | 0.03 to 5 | What is the wing chord (front to back) at the root, in metres? |
| `wing.tip_chord_m` | 0.02 to 5 | What is the wing chord at the tip, in metres? |
| `tail.span_m` | 0.05 to 10 | What is the horizontal tail span in metres? |
| `tail.chord_m` | 0.02 to 3 | What is the horizontal tail chord in metres? |
| `tail.x_m` | 0.05 to 20 | How far behind the wing root's front edge is the tail's front edge, in metres? |
| `wing.airfoil` | text | Which airfoil does the wing use (for example naca2412 or clarky)? |

### Or a parts list

`parts` replaces `mass_kg` and `cg_x_m`, and works out the pitch inertia too, unless `pitch_inertia_kg_m2` is given. Giving a total as well is an error, so the two cannot disagree. See `examples/parts_list.json`.

| In each part | |
|---|---|
| `name` | Text |
| `mass_kg` | Its weight in kg. Required |
| `x_m` | Its middle, behind the front edge of the wing root. Negative is ahead of it. Required |
| `length_m` | How far it stretches from nose to tail. Matters most for the body. Default 0 |
| `guess` | `true` if the weight is a guess. The ranges then allow for it being 25% lighter to 40% heavier. The place is taken as given |

## Optional, with a default

| Field | Accepted range | Default |
|---|---|---|
| `altitude_m` | -400 to 5000 | 0 |
| `wing.sweep_deg` | -45 to 60 | 0 |
| `wing.dihedral_deg` | -10 to 20 | 0 |
| `wing.incidence_deg` | -5 to 10 | 0 |
| `wing.washout_deg` | -5 to 10 | 0 |
| `tail.z_m` | -3 to 3 | 0 |
| `tail.incidence_deg` | -15 to 15 | 0 |
| `tail.airfoil` | text | naca0012 |

`wing.washout_deg` is how much the tip is twisted nose-down compared with the root.

## Optional, no default

| Field | What it does |
|---|---|
| `length_m` | Whole aircraft, nose to tail. Turns on the two checks of how the nose moves after a bump. |
| `fin.height_m`, `fin.chord_m` | Vertical tail: height, and average chord of fin and rudder together. Turns on the check for straightening after a sideways push, and then needs `body_depth_m` and `length_m` too. A height of 0 means there is no fin. |
| `fin.x_m` | Front edge of the wing root to front edge of the fin. Without it, the fin lines up with the tail. Its lower edge is at the height of the tail, or at the wing for a T-tail. |
| `body_depth_m` | Tallest part of the body, without wing or fin. Needed with a fin, because the body works against it. |
| `wing.position` | `high`, `middle` or `low`: where the wing sits on the body. Makes the check on how fast a small bank grows more accurate. |
| `body_width_m` | Widest part of the body. With the length, it sets how much pitch stability the body costs. Without it, the body is taken to be as wide as it is deep. |
| `pitch_inertia_kg_m2` | Measured or CAD pitch inertia. Without it, it is estimated from the length, with a wide range. |
| `thrust_n` | Available thrust at cruise speed. Turns on the thrust check. Not together with a `power` block. |
| `extra_drag_area_m2` | Drag area of everything except wing and tail (drag coefficient times area). Without it, the thrust check can fail but never pass. |
| `power.*` | The motor, propeller and battery. See below. Replaces `thrust_n`. |
| `requirements.max_stall_speed_ms` | Turns on a stall speed limit, such as a hand-launch speed. |
| `requirements.speed_ratio_min` | Replaces the standard limit of 1.3. |
| `requirements.static_margin_min_pct` | Replaces the standard limit of 5. |
| `requirements.static_margin_max_pct` | Replaces the standard limit of 30. |
| `requirements.gust_ms` | Replaces the standard limit of 3. |
| `requirements.thrust_ratio_min` | Replaces the standard limit of 1.5. |
| `assumed` | List of field names that were guessed. Shown in the report. A guessed `mass_kg` or `cg_x_m` also widens the ranges, and `parts` marks the whole list as guessed. The other fields do not widen anything. |
| `name`, `notes` | Text. |

## Motor, propeller and battery

The `power` block works out the thrust at any speed, so it turns on the thrust check and gives flight time, distance and top speed in `analyze`. If you give one of the first seven, all seven are needed.

| Field | |
|---|---|
| `power.prop_diameter_in`, `power.prop_pitch_in` | In inches, as printed: a 10x6 is 10 and 6. Covered: 7 to 14 inch, pitch 0.45 to 0.95 of the diameter, two blades |
| `power.motor_kv` | Turns per minute per volt |
| `power.motor_resistance_ohm` | Internal resistance. 82 milliohm is 0.082 |
| `power.motor_no_load_a` | No-load (idle) current |
| `power.battery_cells`, `power.battery_mah` | Cells in series, and capacity |
| `power.prop_make` | `apc` or `other` (default). APC propellers get narrower ranges |
| `power.motor_max_a` | The motor's current limit, to warn when full throttle goes over it |
| `power.motors` | How many motors, sharing one battery (default 1) |
| `power.prop_x_m` | Where the propeller is, behind the front edge of the wing root. Negative is ahead of it. Default: at the nose. Give it for wing-mounted or pusher propellers |
