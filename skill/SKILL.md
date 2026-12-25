---
name: woodworking
description: >
  Custom woodworking and cabinetmaking design: dimensioned 2D SVG plans, cut lists, guillotine
  cutting diagrams, shelf deflection checks, hardware sizing, and an interactive 3D HTML model.
  Use when designing custom furniture (cabinet, bookcase, wardrobe, shelving, desk, table, built-in,
  workbench / meuble sur mesure, menuiserie, caisson, bibliothèque, placard, établi), computing wood
  joinery or shelf sag, optimizing sheet cutting (fiche de débit, plan de découpe), or building a 3D
  furniture model.
---

# Woodworking — design, plans, and interactive 3D model

Turn a furniture description, sketch, or photo into a verified, shop-ready build package and an
interactive 3D viewer. Respond in the user's language.

## Non-negotiable rules

1. **Millimeters everywhere (mm).** Every output dimension is in mm (no cm, no inches). If the user
   provides imperial input, convert explicitly to mm and confirm the converted values.
2. **Never invent a critical dimension.** Without the 6 🔴 fields below, ask first. If the user
   explicitly asks for a draft, flag every assumed value in **"Dimensions to verify before cutting"**.
3. **Available space ≠ part dimension.** Subtract panel thicknesses, functional clearances, edge
   banding (≥ 1.5 mm), and joinery from the exterior envelope (see
   `references/joinery-calculations.md`).
4. **Single source of truth (SSOT).** Every deliverable (2D views, cut list, cutting diagram,
   shopping list, 3D viewer) derives from the same `project.json` validated by
   `scripts/woodwork_engine.py` whenever a shell is available. Zero manual arithmetic drift.

## Adaptive modes

Match the deliverable scope to the request:

- **Full build package (default)** — run **Phase 1 (Design Lock)**, confirm the chosen option with
  the user, then generate **Phase 2 (Shop Package)**. If the user already supplied every 🔴 field
  and asks for everything at once, execute both phases without stalling.
- **Express / focused task** — if the user asks only for a **cutting diagram**, **deflection check**,
  **cut list**, **hardware sizing**, or **3D model**, deliver only that branch plus any critical
  safety/fit warnings (skip unrelated sections).

## Step 0 — Project brief

Gather the brief before designing. Fields marked 🔴 are mandatory before cutting.

```
Project type          :
Use                   :
Location              :
🔴 Available width    :            mm
🔴 Available height   :            mm
🔴 Available depth    :            mm
🔴 Desired material   :
🔴 Panel thickness    :            mm
Color / finish        :
Doors / drawers / shelves :
🔴 Load to support    :            kg (per shelf / per drawer)
Budget                :            (currency)
Tools available       :
Constraints           :   (toe kick, pipes, outlets, out-of-square walls, uneven floor…)
Photos / sketches     :
```

When photos or sketches are attached, note obstacles (outlets, baseboards, pipes, radiators),
plumb/squareness cues, and style. Confirm any dimension read from a photo before treating it as exact.

## Phase 1 — Design lock (steps 1–3)

1. **Needs analysis & options** — restate use, constraints, and priorities. When meaningful trade-offs
   exist (plinth vs. wall-hung, overlay vs. inset fronts, side-mount vs. undermount slides, sheet
   vs. solid wood), compare **2–3 options** with pros/cons and recommend one.
2. **Overall dimensions & structural logic** — state the exterior envelope and subtraction logic
   (e.g., which parts wrap which, back-panel mounting, drawer/door clearances). Check ergonomic
   standards (`references/solid-wood-furniture.md` for tables/desks/seating) and shelf sag
   (`references/joinery-calculations.md`).
3. **Concept layout** — concise schematic (or quick 3D preview) showing bays, dividers, doors, and
   drawers. **Pause for user confirmation** if an option or assumed dimension needs approval.

## Phase 2 — Verified shop package (steps 4–14)

### Build & verify with the deterministic engine

When a shell is available, author `project.json` (right-handed coordinates: origin at
**back–bottom–left**, `+X` width right, `+Y` height up, `+Z` depth toward **front**) and run:

```bash
python3 scripts/woodwork_engine.py build project.json --out ./build --strict
```

Inspect `report.json` and `summary.md`:
- `validation.ok` **must be `true`** (0 3D collisions, exact envelope match, every part fits its
  trimmed sheet). Fix `project.json` and re-run until green.
- Every `shelf_checks` item should be `OK` (deflection ≤ `min(L/360, 3.0 mm)`). If `WARN` or `FAIL`,
  adjust thickness, add a stiffener/divider, or flag the design trade-off explicitly.

The engine outputs `summary.md`, `cutlist.csv` (CutList Optimizer / OpenCutList format),
`plans-2d.svg`, `cutting-diagrams.svg`, and `model-3d.html`. If no shell is available, follow the
manual templates in `references/plans-2d.md` and `references/viewer-3d.md`.

### Required deliverables (in order)

4. **Dimensions to verify before cutting** — boxed checklist of every critical field measurement
   (wall width at 3 heights, plumb, out-of-square diagonals, actual sheet thickness, chosen slide
   clearance, plus any assumed brief values).
5. **Dimensioned part drawings & machining** — finished size (`Length × Width × Thickness` in mm,
   where `Length` = grain direction), raw cut size if edge banding ≥ 1.5 mm, and machining (grooves,
   rabbets, Ø35 hinge cups, 32 mm pin rows at 37 mm from front).
6. **Orthographic 2D views (front, side, top)** — crisp SVG (`plans-2d.svg`), dual dimension chain
   (outer envelope in blue, inner clearances in green), door swing triangles, scale & `"mm"` note.
   See `references/plans-2d.md`.
7. **Cut list (bill of materials)** — grouped identical parts (`Ref · Description · Qty · Length ·
   Width · Thick. · Material · Edge banding [L1/L2/l1/l2] · Notes`), plus `cutlist.csv`.
8. **Optimized guillotine cutting diagram** — grouped by material + thickness, accounting for
   **10–15 mm board trim cut**, **3–4 mm kerf**, and **grain/decor lock**. Report exact sheet count,
   waste %, and reusable offcuts (≥ 150 mm) with `cutting-diagrams.svg`.
9. **Hardware & consolidated shopping list** — exact references and quantities (hinge crank & count,
   slide type/length, shelf pins, screws/dowels/biscuits, handles, wall anchors) + shopping take-off
   (sheets by format, edge banding linear meters with **+15% margin**, glue, finish). See
   `references/materials-hardware.md`.
10. **Tool list** — tailored to the user's declared tools (cutting, joining, drilling, measuring,
    finishing), with practical workarounds for any missing tool.
11. **Build & assembly sequence** — numbered shop order: acclimatize → trim & break down → machine →
    edge band → pre-drill → **dry-fit** → glue/clamp (check diagonals) → hardware → on-site fixing.
12. **Quality checks & tolerances** — diagonal difference ≤ 2 mm, flatness, front reveals (2–3 mm),
    smooth hardware action, tip-restraint wall fixing.
13. **Cost estimate & safety precautions** — budget computed from **whole sheets** + hardware +
    finish + consumables (indicative, supplier-confirmed), followed by project-specific PPE and
    machine safety rules (MDF dust extraction, push sticks, ventilation).
14. **Interactive 3D model ⭐** — standalone HTML viewer (`model-3d.html`) with orbit/pan/zoom,
    Iso/Front/Side/Top views, exploded slider, X-Ray transparency, hide/show part, dimensions toggle,
    and grouped legend. Save or present it using the active environment's file mechanism.

## Pre-delivery completion check

Before sending Phase 2, verify every item:
- All dimensions in mm; zero unflagged assumptions.
- Inside widths/heights + thicknesses = exterior envelope; drawer slides ≤ usable carcass depth.
- Zero 3D part collisions; 3D viewer envelope matches 2D plans and cut list.
- Shelf deflection verified against `L/360` and `3 mm` limit.
- Grain direction, edge banding deduction (if ≥ 1.5 mm), trim cut, and kerf respected in cutting diagram.

## Reference files (load only when the branch applies)

- `references/joinery-calculations.md` — joints, clearances (carcass, full/half/inset doors,
  side-mount & undermount drawers, 32 mm system), deflection formula, wood movement, squareness.
- `references/materials-hardware.md` — sheet thicknesses/formats, trim cuts, solid-wood species,
  edge banding, hardware sizing, finishes.
- `references/plans-2d.md` — 2D SVG conventions, door swings, grain/edge notation, guillotine rules,
  CSV export, manual SVG templates.
- `references/viewer-3d.md` — right-handed 3D coordinate frame, engine usage, manual HTML template.
- `references/solid-wood-furniture.md` — load for **tables, desks, workbenches, beds, benches, or
  solid-wood frames**: ergonomics, leg/apron sizing, bracing, tabletop attachment, movement math.
- `scripts/woodwork_engine.py` — deterministic validator, deflection calculator, guillotine packer,
  and SVG/CSV/3D HTML generator (`--help` for CLI subcommands).
