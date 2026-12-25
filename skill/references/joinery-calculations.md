# Joinery, functional clearances, and calculations

Reference for joint selection, dimension subtraction, hardware clearances, shelf deflection, wood
movement, and squareness. All units in millimeters (mm).

## Choosing the joint by use

| Joint | Best use | Tools | Strength |
|-------|----------|-------|----------|
| Screws (surface / T-joint) | Hidden carcasses, utility furniture | Driver, drill + countersink | Medium; poor in chipboard edge (pre-drill) |
| Dowels (Ø8 × 30–40) | Clean carcasses, invisible fasteners | Drill + jig or doweler | Good; requires accurate alignment |
| Biscuits (#0, #10, #20) | Panel glue-ups, carcass alignment | Biscuit joiner | Good alignment; fast |
| Floating tenons (Domino) | Frames, aprons, heavy carcasses | Domino joiner | Very high; fast and repeatable |
| Cam connectors (Minifix) | Knock-down / flat-pack carcasses | Drill + 32 mm jig | Medium; demountable |
| Pocket holes | Face frames, utility carcasses | Pocket-hole jig + clamp | Medium; fast, hidden inside |
| Mortise & tenon | Tables, chairs, frame doors | Router / mortiser / saw | Very high; traditional, durable |
| Dovetails | Solid-wood drawers, visible corners | Hand saws or router jig | Excellent; mechanical resistance to pull |
| Groove / dado / rabbet | Backs, drawer bottoms, dividers | Router / table saw | High; registers and squares the box |

Key principles:
- **Never rely on screws alone in chipboard/MDF end-grain** for load-bearing joints; pair with
  dowels, biscuits, confirmat screws, or cam connectors.
- A **grooved back** locks squareness best; a **surface-mounted back** (screwed/stapled at the rear)
  is simpler for basic tools but requires checking diagonals before fastening.
- Always **dry-fit** before applying glue.

## Functional clearances — subtracting dimensions

Start from the **exterior envelope** and subtract thicknesses, clearances, and thick edge banding to
obtain exact cut dimensions.

### Carcass (example: 18 mm panels)
- **Inside width** = `outside width − 2 × side thickness` (e.g. `800 − 36 = 764 mm`).
- **Wrap logic** — pick one and keep it consistent:
  - *Sides full height* (standard cabinet): top/bottom sit between sides (`length = inside width`).
  - *Top/bottom full width* (load on vertical sides): sides sit between top and bottom
    (`height = outside height − 2 × thickness`).
- **Back panel**:
  - *Surface-mounted rear* (`t_back = 8 mm`): width = `outside width`, height = `outside height`;
    subtract `t_back` from side/top/bottom depth if total depth must stay exact.
  - *Grooved back* (`t_back = 6–8 mm`, groove depth `g = 8 mm`, inset `10–12 mm` from rear):
    `back_w = inside_w + 2 × g − 2` (1 mm fitting clearance each side),
    `back_h = inside_h + 2 × g − 2`.
- **Adjustable shelves**:
  - Width = `inside width − 2 mm` (1 mm clearance each side for easy insertion).
  - Depth = `usable inside depth − 10 mm` back clearance so shelves clear the back panel.
- **Thick edge banding (≥ 1.5 mm, e.g. 2 mm ABS or solid lipping)**:
  - Banding on `L1`/`L2` (long edges) adds to **Width** → `cut_W = finished_W − n_long × edge_t`.
  - Banding on `l1`/`l2` (short edges) adds to **Length** → `cut_L = finished_L − n_short × edge_t`.
  - Thin melamine/PVC edging (`0.4–0.8 mm`) needs no cut deduction for standard work.

### Doors (Ø35 cup concealed hinges)
- **Standard perimeter reveal (gap)**: **2 to 3 mm** between adjacent fronts and at top/bottom.
- **Full-overlay (0 mm crank hinge)**: front covers the full side edge (~15–17 mm overlay on 18 mm).
  - Single door on width `W`: `door_w = W − 4 mm` (2 mm left/right reveal).
  - Pair of doors on width `W`: `each_door_w = (W − 2 − 2 − 3) / 2 = (W − 7) / 2` (2 mm outer,
    3 mm center gap).
- **Half-overlay (8–9.5 mm crank hinge)**: two doors share a single center divider (`t_div = 18 mm`).
  - Each door overlaps ~7–8 mm onto the shared divider, leaving a 2–3 mm center reveal.
- **Inset (15–18 mm crank hinge)**: front sits flush inside the carcass opening.
  - Single door: `door_w = inside_w − 4 mm`, `door_h = inside_h − 4 mm`.
  - Pair of doors: `each_door_w = (inside_w − 7) / 2`.
- **32 mm system standard**: hinge mounting-plate screw line and shelf-pin front row sit at **37 mm**
  from the front carcass edge; hole pitch = **32 mm**.

### Drawers

#### A. Side-mount ball-bearing slides (full extension)
- Standard clearance: **12.7–13 mm per side** (`26 mm` total — confirm on the manufacturer spec sheet).
- **Drawer box outside width** = `inside_carcass_w − 26 mm`.
- **Drawer box depth** = `slide_length` (typically `50 mm` steps: 250–600 mm); ensure
  `usable_inside_depth ≥ slide_length + 10 mm`.
- **Box height** = `clear_opening_h − 25 to 35 mm` (vertical clearance top & bottom).

#### B. Undermount concealed slides (e.g. Blum Tandem / Movento)
- Maximum drawer side thickness: **16 mm** (not 18 mm — check spec!).
- Typical Blum Tandem rule: **drawer box inside width** = `inside_carcass_w − 42 mm` (or box outside
  width = `inside_carcass_w − 10 mm` with 16 mm sides). **Always verify the exact slide datasheet.**
- **Bottom recess**: groove the drawer bottom **12–13 mm** up from the bottom edge of the drawer
  sides to house the slide mechanism, and notch the drawer back for the rear hook.

#### C. Drawer bottom & applied fronts
- **Grooved drawer bottom** (6–8 mm plywood/MDF, 6 mm groove depth):
  `bottom_w = box_inside_w + 10 mm`, `bottom_d = box_inside_d + 10 mm` (2 mm total fit clearance).
- **Applied front**: build a 4-sided drawer box and attach the decorative front with adjustment
  screws from inside. For stacked drawer fronts (N drawers over height `H`, `3 mm` horizontal gaps,
  `2 mm` top/bottom): `each_front_h = (H − 4 − 3 × (N − 1)) / N`.

## Shelf deflection (prevent visible sag)

Target: **deflection `f ≤ min(span / 360, 3.0 mm)`** under uniformly distributed load on two supports.

```
f = (5 × q × L⁴) / (384 × E × I)
I = (b × h³) / 12
q = (load_kg × 9.81) / L    [N/mm]
```

Prefer running `python3 scripts/woodwork_engine.py deflection --span L --depth b --thickness h --load kg --material mat`
rather than computing `L⁴` by hand.

| Material | Conservative E (N/mm²) | Practical max span (18 mm, ~15 kg books) |
|----------|-----------------------:|-----------------------------------------:|
| Melamine / particleboard | 2 750 | 600 – 680 mm |
| MDF | 3 750 | 650 – 750 mm |
| Plywood (birch/poplar) | 8 000 | 800 – 880 mm |
| Softwood (pine/spruce) | 10 000 | 850 – 950 mm |
| Hardwoods (oak, ash, beech) | 12 000 – 14 000 | 950 – 1 100 mm |

Remediation when `f > limit` (remember stiffness scales with `h³`):
- Add a **front stiffener strip** (25–40 mm tall solid wood or matching strip glued/screwed under the
  front edge — multiplies stiffness dramatically).
- Add a vertical divider to halve the span (halving `L` cuts sag by **16×**).
- Step up panel thickness (`18 → 22 mm` cuts sag by **45%**; `18 → 25 mm` cuts sag by **63%**).
- For dense loads (hardcover books, archives, vinyl ~35–45 kg/m), reduce spans by ~30%.

## Wood movement

Solid wood expands/contracts primarily **across the grain (width)** with seasonal humidity; length
movement is negligible.
- Never screw a wide solid tabletop rigidly to aprons: use **figure-8 fasteners, Z-clips, or
  slotted cleats** (see `references/solid-wood-furniture.md`).
- In frame-and-panel doors, float the center panel unglued in its groove with 2–3 mm expansion room
  (or rubber spaceballs).
- Engineered panels (melamine, MDF, plywood) are dimensionally stable but swell irreversibly if wet:
  seal all edges and use moisture-resistant (MR/hydrofuge) grades in kitchens/bathrooms.
- Finish **both faces** equally to prevent cupping; acclimatize stock 48–72 h in the room.

## Squareness and stability

- **Diagonals**: measure both carcass diagonals during dry-fit and glue-up; difference must be
  **≤ 2 mm**. Pull square with a diagonal clamp before fastening the back.
- **Anti-tipping**: any unit taller than `~1 000 mm` or with `height / depth > 2.5` must be anchored
  to wall studs or masonry.
- **Uneven floors**: use adjustable leveling feet behind a recessed toe kick (`50–60 mm` setback,
  `80–100 mm` height) rather than scribing the carcass bottom directly to the floor unless built-in.
