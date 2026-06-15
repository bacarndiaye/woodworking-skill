<!-- {{...}} tokens are replaced automatically by setup-github.sh -->
<h1 align="center">🪚 Woodworking Skill for Claude</h1>

<p align="center">
  <strong>From a description to a complete build package — dimensioned plans, cut list,
  cutting diagram, and an <em>interactive 3D model</em>.</strong>
</p>

<p align="center">
  <a href="https://bacarndiaye.github.io/woodworking-skill/"><img alt="Live demo" src="https://img.shields.io/badge/3D%20demo-live-1d4ed8?style=for-the-badge"></a>
  <a href="dist/woodworking.skill"><img alt="Download the skill" src="https://img.shields.io/badge/Download-woodworking.skill-c8924a?style=for-the-badge"></a>
  <img alt="MIT License" src="https://img.shields.io/badge/License-MIT-2a2f3a?style=for-the-badge">
</p>

<p align="center">
  <img src="docs/assets/hero-3d.png" alt="3D render of a bookcase designed by the skill" width="44%">
  <img src="docs/assets/exploded.png" alt="Exploded view of the assembly" width="44%">
</p>

---

## What this skill does

This skill turns a simple furniture description (or photos, sketches, and dimensions) into a
**complete, shop-ready build package**, together with a **3D model you can manipulate** in the
browser. It's built for a woodworker or serious DIYer who has to buy the material, cut accurately,
and assemble without surprises.

For every project, it produces, in order:

1. Needs analysis (with 2–3 compared technical options)
2. Overall dimensions
3. Concept sketch
4. Dimensioned drawing of each part
5. Front, side, and top views
6. Cut list (bill of materials)
7. Optimized cutting diagram
8. Hardware list
9. Tool list
10. Build and assembly steps
11. Quality checks
12. Cost estimate
13. Safety precautions
14. **Interactive 3D model** ⭐

### Three rules baked in

- **Everything in millimeters.** No ambiguous units.
- **No invented dimensions.** Any assumed value is listed in a "Dimensions to verify before cutting"
  box.
- **Available space ≠ part dimension.** Functional clearances, thicknesses, and joinery are always
  subtracted.

---

## The interactive 3D model

This is the skill's signature. Every project generates a standalone 3D page where you can **rotate,
zoom, recenter**, trigger an **exploded view**, **show/hide dimensions**, and **click any part** to
read its exact dimensions (W × H × D) and material.

👉 **[Open the live 3D demo](https://bacarndiaye.github.io/woodworking-skill/)** (the bookcase above, manipulable in real time).

Under the hood, each piece is described by a single small array of parts; the rest of the code is
generic, so the model adapts to any piece: cabinet, wardrobe, desk, table, shelf…

---

## Technical plans

The orthographic views are dimensioned in millimeters, with a dual dimension chain (envelope in blue,
details in green):

<p align="center">
  <img src="docs/assets/plans-2d.png" alt="Dimensioned plans: front, side, and top views" width="92%">
</p>

---

## Install

1. Download **[`dist/woodworking.skill`](dist/woodworking.skill)**.
2. In Claude, open the **Capabilities / Skills** settings and import the `.skill` file.
3. The skill triggers whenever you mention custom furniture, a cabinet, a shelf, a cutting diagram, a
   cut list, etc. You can also attach it to a Project.

> Prefer the editable version? Everything is in [`skill/`](skill/): `SKILL.md` (the workflow) and
> `references/` (the technical sheets).

---

## Usage

Provide the project brief — at minimum the **6 critical fields** (available width, height, depth,
material, thickness, load to support):

```
Project type          :
Use                   :
Location              :
Available width       :            mm
Available height      :            mm
Available depth       :            mm
Desired material      :
Panel thickness       :            mm
Color / finish        :
Number of doors       :
Number of drawers     :
Number of shelves     :
Load to support       :            kg
Budget                :            (currency)
Tools available       :
Specific constraints  :
Photos / sketches     :
```

Claude returns the full package and the 3D model. If a critical dimension is missing, it asks for it
rather than inventing it.

---

## Repository layout

```
.
├── skill/                     # Editable skill source
│   ├── SKILL.md               #   Workflow and rules
│   └── references/            #   Technical sheets (3D, plans, materials, calculations)
├── dist/
│   └── woodworking.skill      # Packaged skill, ready to install
├── docs/                      # Showcase site (GitHub Pages)
│   ├── index.html             #   Landing page
│   ├── demo.html              #   Interactive 3D demo
│   └── assets/                #   Images
└── README.md
```

The technical sheets cover: the complete 3D-model template, dimensioning conventions and the 2D /
cutting-diagram templates, real panel thicknesses and formats with hardware sizing, and the
calculations (functional clearances, **shelf deflection**, wood movement, squareness).

---

## License

[MIT](LICENSE) — free to use, modify, and share. The example renders show a bookcase generated by the
skill.
