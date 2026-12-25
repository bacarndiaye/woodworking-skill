<h1 align="center">Woodworking Skill</h1>

<p align="center">
  <strong>From a description or sketch to a verified, shop-ready build package — dimensioned 2D SVG plans,
  cut list, guillotine cutting diagram, deflection checks, and an <em>interactive 3D model</em>.</strong>
</p>

<p align="center">
  <a href="https://bacarndiaye.github.io/woodworking-skill/"><img alt="Live 3D demo" src="https://img.shields.io/badge/3D%20demo-live-1d4ed8?style=for-the-badge"></a>
  <a href="dist/woodworking.skill"><img alt="Download the skill" src="https://img.shields.io/badge/Download-woodworking.skill-c8924a?style=for-the-badge"></a>
  <img alt="License MIT" src="https://img.shields.io/badge/License-MIT-2a2f3a?style=for-the-badge">
</p>

<p align="center">
  <img src="docs/assets/hero-3d.png" alt="3D render of a bookcase designed by the skill" width="44%">
  <img src="docs/assets/exploded.png" alt="Exploded view of the assembly" width="44%">
</p>

---

## What this skill does

Turns a furniture description (or photos, sketches, and room dimensions) into a **verified build
package** and an **interactive 3D HTML viewer** — usable on Claude Desktop, Claude Code, Codex,
Cursor, and any `SKILL.md`-compatible agent.

### Two-phase workflow (plus express mode)

- **Phase 1 — Design lock**: gathers the 6 critical fields, compares 2–3 technical options, sets
  overall dimensions and subtraction logic, and checks ergonomics/sag before drafting shop drawings.
- **Phase 2 — Verified shop package**: builds a single `project.json` source of truth, validates it
  with the bundled Python engine (`skill/scripts/woodwork_engine.py`, zero dependencies), and
  delivers:
  - Dimensions to verify before cutting
  - Dimensioned part drawings & machining (Ø35 hinge cups, 32 mm system at 37 mm setback, grooves)
  - Orthographic 2D SVG views (front, side, top) with dual dimension chains & ISO/DIN door swings
  - Grouped cut list (Markdown + `cutlist.csv` for *CutList Optimizer* / *OpenCutList*)
  - Optimized **guillotine** cutting diagram SVG (10–15 mm trim cut, 3–4 mm kerf, grain lock, waste %, reusable offcuts)
  - Hardware sizing & consolidated shopping list (sheets, edge banding with +15% margin, fasteners)
  - Tailored tool list, build sequence, quality tolerances, cost estimate, and PPE/safety rules
  - **Interactive 3D HTML model** ⭐

### Built-in deterministic engine

LLMs make silent arithmetic errors on $L^4$ deflection formulas, 2D sheet nesting, and 3D part
collisions. `skill/scripts/woodwork_engine.py` eliminates that drift:

- **3D AABB collision & envelope checks** — catches overlapping panels before a single board is cut.
- **Exact shelf deflection calculator** ($f = \frac{5 q L^4}{384 E I}$ vs `min(L/360, 3 mm)`).
- **Real guillotine 2D bin-packing** — straight edge-to-edge cuts, perimeter trim, kerf, grain lock,
  and thick edge-banding (`≥ 1.5 mm` ABS) raw cut deduction.
- **Single source of truth** — generates `plans-2d.svg`, `cutting-diagrams.svg`, `summary.md`,
  `cutlist.csv`, and `model-3d.html` from the exact same `project.json`.

---

## Interactive 3D model

Every project generates a standalone HTML viewer (no build step, dual-CDN Three.js with graceful
offline fallback):

- **Orbit, pan, scroll & mobile pinch-to-zoom**
- **Preset views**: Iso, Front, Side, Top
- **Exploded view slider** (0–100%)
- **X-Ray transparency & Hide/Show part** (inspect drawers/shelves behind doors)
- **Click any part** → inspect finished `L × W × T`, material, edge banding, and machining notes
- **Grouped legend** (by part reference, cycling through instances on click)

👉 **[Open the live 3D demo](https://bacarndiaye.github.io/woodworking-skill/)**

---

## Technical plans

Orthographic views are dimensioned in millimeters with a dual dimension chain (overall envelope in
blue, functional clearances in green):

<p align="center">
  <img src="docs/assets/plans-2d.png" alt="Dimensioned plans: front, side, and top views" width="92%">
</p>

---

## Install

### Claude Desktop / Claude.ai
1. Download **[`dist/woodworking.skill`](dist/woodworking.skill)**.
2. Open **Settings → Capabilities / Skills** and import the `.skill` archive.

### Claude Code / Codex / Cursor / Antigravity (`SKILL.md`)
Copy `skill/` into your skills directory:

```bash
git clone https://github.com/bacarndiaye/woodworking-skill.git
cp -r woodworking-skill/skill ~/.agents/skills/woodworking
# or for Claude Code:
cp -r woodworking-skill/skill ~/.claude/skills/woodworking
```

---

## Running the engine standalone

```bash
# Validate geometry, collisions, and shelf deflection
python3 skill/scripts/woodwork_engine.py validate examples/bookcase.json

# Generate all deliverables (plans-2d.svg, cutting-diagrams.svg, cutlist.csv, summary.md, model-3d.html)
python3 skill/scripts/woodwork_engine.py build examples/bookcase.json --out ./build --strict

# Quick shelf deflection check
python3 skill/scripts/woodwork_engine.py deflection --span 800 --depth 300 --thickness 18 --load 20 --material plywood
```

---

## Repository layout

```
.
├── skill/
│   ├── SKILL.md                             # Workflow, modes, and verification rules
│   ├── scripts/
│   │   └── woodwork_engine.py               # Deterministic validator, packer & SVG/3D generator
│   └── references/
│       ├── joinery-calculations.md          # Joints, clearances, drawers, hinges, deflection
│       ├── materials-hardware.md            # Sheets, trim, edge banding, hardware, shopping list
│       ├── plans-2d.md                      # 2D SVG conventions, grain/edge notation, CSV
│       ├── viewer-3d.md                     # Right-handed 3D frame & fallback HTML template
│       └── solid-wood-furniture.md          # Tables, desks, workbenches, ergonomics, movement
├── examples/
│   ├── bookcase.json                        # Melamine & plywood bookcase (demo source)
│   └── solid-oak-desk.json                  # Solid-wood desk with aprons & movement clips
├── tests/
│   └── test_woodwork_engine.py              # Unit tests (collisions, deflection, packing, outputs)
├── scripts/
│   └── package.sh                           # Tests, regenerates demo, builds .skill archive
├── dist/woodworking.skill                   # Packaged skill ready to import
├── docs/                                    # GitHub Pages showcase & live 3D demo
└── .github/workflows/ci.yml                 # Automated verification & packaging check
```

## Contributing / Rebuilding the package

```bash
./scripts/package.sh
```

Runs the test suite, regenerates `docs/demo.html` from `examples/bookcase.json`, and produces a
deterministic `dist/woodworking.skill` archive synced to `docs/woodworking.skill`.

## License

[MIT](LICENSE)
