# 2D plans, dimensioning, cut list, and guillotine cutting diagrams

Covers deliverables 5–8: part drawings, orthographic SVG views, cut list (Markdown + CSV), and
guillotine cutting diagrams. All dimensions in millimeters (mm).

## Preferred path: generate from `project.json`

Whenever shell execution is available, run:

```bash
python3 scripts/woodwork_engine.py build project.json --out ./build --strict
```

This generates `plans-2d.svg`, `cutting-diagrams.svg`, `summary.md`, and `cutlist.csv` directly
from the validated 3D geometry — guaranteeing zero overlap and exact agreement with the 3D viewer.
Use the manual rules and SVG templates below only when no shell is available or when annotating
extra machining details (grooves, hinge borings, tenons).

## Dimensioning & cut-list conventions

- **Unit**: mm everywhere; state `"Dimensions in mm"` in the title block.
- **Length = grain direction**: by cabinetmaking convention, **Length (L)** is ALWAYS parallel to
  the wood grain or melamine decor — even when `Length < Width`. Never swap L and W on grained stock.
- **Edge banding notation**: label the 4 edges of each rectangular part as:
  - `L1`, `L2` = the two edges parallel to Length (long edges),
  - `l1`, `l2` = the two edges parallel to Width (short edges).
  - Example: `L1` (front edge of a shelf), `L1+L2+l1+l2` or `all` (door front).
  - If banding thickness is **≥ 1.5 mm** (e.g. 2 mm ABS), list BOTH **Finished** and **Raw Cut**
    dimensions (deducting `edge_t` per banded edge).
- **Dual dimension chain**:
  - **Outer chain (blue `#1d4ed8`)**: overall envelope (`W`, `H`, `D`).
  - **Inner chain (green `#0a7d4d`)**: decisive functional dimensions (clear bay heights/widths,
    shelf spacing, toe-kick height, overhang). Avoid redundant over-constrained chains.
- **Door swing convention (ISO / DIN)**: on the front view, draw a dashed triangle across each
  hinged door with the **apex pointing toward the handle side** and the base along the hinge side.
- **References**: assign a unique short ref (`A, B, C…`) reused identically across 2D views, cut
  list, cutting diagrams, and the 3D model.

## Cut list — table & CSV format

Group identical parts onto a single row with `Qty`:

| Ref | Description | Qty | Length (mm) | Width (mm) | Thick. (mm) | Material | Edge banding | Notes |
|-----|-------------|----:|------------:|-----------:|------------:|----------|--------------|-------|
| A | Side (left / right) | 2 | 1800 | 292 | 18 | Melamine | L1 | 32 mm pin rows at 37 mm from front |
| B | Top / bottom | 2 | 764 | 292 | 18 | Melamine | L1 | Captured between sides (dowels) |
| C | Fixed shelf | 1 | 764 | 290 | 18 | Melamine | L1 | Mid-height brace |
| D | Adjustable shelf | 4 | 762 | 280 | 18 | Melamine | L1 | 2 mm width + 10 mm back clearance |
| F | Back panel | 1 | 1800 | 800 | 8 | Plywood | — | Surface-mounted at rear |

**CSV export** (directly importable into *CutList Optimizer* and *OpenCutList*):

```csv
Length,Width,Qty,Material,Label,Enabled,Grain
1800,292,2,melamine_18mm,A - Left side / Right side,true,true
764,292,2,melamine_18mm,B - Bottom / Top,true,true
764,290,1,melamine_18mm,C - Fixed shelf,true,true
762,280,4,melamine_18mm,D - Adjustable shelf,true,true
1800,800,1,plywood_8mm,F - Back panel,true,false
```

## Guillotine cutting optimization rules

Real panel saws and track saws make **straight edge-to-edge (guillotine) cuts** — never arbitrary
interlocking "Tetris" layouts.

1. **Group by material + thickness** (one sheet format per group from `materials-hardware.md`).
2. **Perimeter trim cut**: deduct **10–15 mm** on all 4 factory edges (`usable = (L − 2×trim) × (W − 2×trim)`)
   to square the sheet and remove chipped edges.
3. **Blade kerf**: deduct **3–4 mm** between every adjacent part (state the assumed kerf).
4. **Grain / decor lock**: when decor or veneer is directional, keep every part's `Length` parallel
   to the sheet's `Length` — **never rotate 90°**, even if it increases waste.
5. **Report**: sheet count per material, **waste ratio (%)** against full sheet area, and **reusable
   offcuts** (`≥ 150 × 150 mm`).

## Manual SVG templates (no-shell fallback)

### Orthographic front view (note `orient="auto-start-reverse"` so both arrowheads point outward)

```html
<svg xmlns="http://www.w3.org/2000/svg" viewBox="-140 -120 1120 2060" width="100%" style="max-width:520px;background:#fff;font-family:system-ui,sans-serif">
  <defs>
    <marker id="ar-blue" markerWidth="9" markerHeight="9" refX="7" refY="4.5" orient="auto-start-reverse">
      <path d="M0,1 L8,4.5 L0,8 Z" fill="#1d4ed8"/>
    </marker>
    <marker id="ar-green" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto-start-reverse">
      <path d="M0,1 L7,4 L0,7 Z" fill="#0a7d4d"/>
    </marker>
  </defs>
  <!-- Envelope & parts (800 x 1800 carcass, 18 mm panels) -->
  <g stroke="#1f2937" stroke-width="2.5" fill="#e8dfd0">
    <rect x="0"   y="0"    width="18"  height="1800"/> <!-- A: left side -->
    <rect x="782" y="0"    width="18"  height="1800"/> <!-- A: right side -->
    <rect x="18"  y="0"    width="764" height="18"/>   <!-- B: top -->
    <rect x="18"  y="1782" width="764" height="18"/>   <!-- B: bottom -->
    <rect x="18"  y="891"  width="764" height="18"/>   <!-- C: fixed shelf -->
    <rect x="19"  y="297"  width="762" height="18"/>   <!-- D: adjustable shelves -->
    <rect x="19"  y="592"  width="762" height="18"/>
    <rect x="19"  y="1187" width="762" height="18"/>
    <rect x="19"  y="1482" width="762" height="18"/>
  </g>
  <!-- Outer chain (overall envelope) -->
  <g stroke="#1d4ed8" stroke-width="2" fill="#1d4ed8" font-size="34" font-weight="700">
    <line x1="0" y1="1875" x2="800" y2="1875" marker-start="url(#ar-blue)" marker-end="url(#ar-blue)"/>
    <text x="400" y="1925" text-anchor="middle">800</text>
    <line x1="-75" y1="0" x2="-75" y2="1800" marker-start="url(#ar-blue)" marker-end="url(#ar-blue)"/>
    <text x="-95" y="900" text-anchor="middle" transform="rotate(-90 -95 900)">1800</text>
  </g>
  <!-- Inner chain (clear vertical openings) -->
  <g stroke="#0a7d4d" stroke-width="1.6" fill="#0a7d4d" font-size="26" font-weight="600">
    <line x1="855" y1="909" x2="855" y2="1782" marker-start="url(#ar-green)" marker-end="url(#ar-green)"/>
    <text x="892" y="1345" text-anchor="middle" transform="rotate(-90 892 1345)">873</text>
  </g>
  <text x="400" y="-55" text-anchor="middle" font-size="38" font-weight="800" fill="#111">FRONT VIEW — scale 1:10 — dimensions in mm</text>
</svg>
```

Duplicate and adapt for **Side view** (`depth × height`, showing back panel thickness, shelf setback,
and overhang) and **Top view** (`width × depth`, showing side thicknesses and back mounting).

### Cutting diagram SVG (guillotine, grain locked along X, 10 mm trim, 4 mm kerf)

```html
<svg xmlns="http://www.w3.org/2000/svg" viewBox="-60 -110 2920 2230" width="100%" style="max-width:680px;background:#fff;font-family:system-ui,sans-serif">
  <rect x="0" y="0" width="2800" height="2070" fill="#f3efe6" stroke="#111" stroke-width="5"/>
  <rect x="10" y="10" width="2780" height="2050" fill="#fbf9f4" stroke="#9ca3af" stroke-width="2" stroke-dasharray="16,12"/>
  <!-- Grain runs horizontally (along 2800 mm Length); kerf = 4 mm -->
  <g font-size="50" font-weight="700" text-anchor="middle" fill="#111">
    <rect x="10"   y="10"  width="1800" height="292" fill="#e5dcc7" stroke="#1d4ed8" stroke-width="3.5"/><text x="910"  y="170">A (1800×292)</text>
    <rect x="10"   y="306" width="1800" height="292" fill="#e5dcc7" stroke="#1d4ed8" stroke-width="3.5"/><text x="910"  y="466">A (1800×292)</text>
    <rect x="1814" y="10"  width="764"  height="292" fill="#d8e2dc" stroke="#1d4ed8" stroke-width="3.5"/><text x="2196" y="170">B (764×292)</text>
    <rect x="1814" y="306" width="764"  height="292" fill="#d8e2dc" stroke="#1d4ed8" stroke-width="3.5"/><text x="2196" y="466">B (764×292)</text>
    <!-- Continue placing C and D×4 in the remaining strip with 4 mm kerf -->
  </g>
  <text x="1400" y="-35" text-anchor="middle" font-size="56" font-weight="800" fill="#111">Sheet 1 — Melamine 18 mm — 2800×2070 — trim 10 mm · kerf 4 mm · grain →</text>
</svg>
```
