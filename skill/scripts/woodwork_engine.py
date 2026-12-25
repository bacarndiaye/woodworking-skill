#!/usr/bin/env python3
"""
Woodworking Skill — Deterministic Engineering & Deliverable Engine.

Single source of truth (project.json) ->
  1. Geometry validation (envelope consistency + 3D AABB collision check)
  2. Shelf deflection calculations (f = 5*q*L^4 / (384*E*I) vs L/360 and 3 mm)
  3. Guillotine 2D cutting optimizer (trim cut + kerf + grain direction + offcuts)
  4. Orthographic 2D plans SVG (front, side, top) projected from 3D parts
  5. Cutting diagram SVG per sheet
  6. Cut list Markdown, CutList Optimizer CSV, and consolidated sheet/edge summary
  7. Standalone interactive 3D HTML viewer (Three.js, zero external build step)

Zero third-party dependencies (Python 3.9+ stdlib only).
"""

from __future__ import annotations

import argparse
import csv
import html
import io
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


# Conservative elastic modulus E (N/mm^2 = MPa)
MODULUS_MPA: dict[str, float] = {
    "melamine": 2750.0,
    "particleboard": 2750.0,
    "chipboard": 2750.0,
    "mdf": 3750.0,
    "osb": 3500.0,
    "plywood": 8000.0,
    "pine": 10000.0,
    "softwood": 10000.0,
    "solidwood": 11000.0,
    "walnut": 11500.0,
    "oak": 12000.0,
    "ash": 13000.0,
    "beech": 14000.0,
}


@dataclass
class CutPart:
    index: int
    ref: str
    name: str
    x: float
    y: float
    z: float
    w: float
    h: float
    d: float
    mat: str
    board: str
    finished_l: float
    finished_w: float
    thickness: float
    cut_l: float
    cut_w: float
    grain_locked: bool
    edge_spec: str
    edge_length_mm: float
    edge_thickness: float
    role: str = ""
    hinge_side: str = ""
    col: str = ""
    notes: str = ""
    allow_overlap: bool = False


@dataclass
class Rect:
    x: float
    y: float
    w: float
    h: float


@dataclass
class PlacedPart:
    part: CutPart
    x: float
    y: float
    w: float
    h: float
    rotated: bool


@dataclass
class SheetLayout:
    board_key: str
    material: str
    thickness: float
    sheet_l: float
    sheet_w: float
    trim: float
    kerf: float
    grain: bool
    index: int
    placed: list[PlacedPart] = field(default_factory=list)
    free_rects: list[Rect] = field(default_factory=list)

    @property
    def total_area(self) -> float:
        return self.sheet_l * self.sheet_w

    @property
    def used_area(self) -> float:
        return sum(p.w * p.h for p in self.placed)

    @property
    def waste_pct(self) -> float:
        if self.total_area <= 0:
            return 0.0
        return max(0.0, (1.0 - self.used_area / self.total_area) * 100.0)

    def reusable_offcuts(self, min_side: float = 150.0) -> list[Rect]:
        return [
            r for r in self.free_rects
            if r.w >= min_side and r.h >= min_side
        ]


def _fmt_num(val: float) -> str:
    if abs(val - round(val)) < 1e-6:
        return str(int(round(val)))
    return f"{val:.1f}"


def parse_parts(project: dict[str, Any]) -> list[CutPart]:
    boards = project.get("boards", {})
    raw_parts = project.get("parts", [])
    result: list[CutPart] = []

    for idx, p in enumerate(raw_parts):
        w, h, d = float(p["w"]), float(p["h"]), float(p["d"])
        x, y, z = float(p["x"]), float(p["y"]), float(p["z"])
        board_key = p.get("board", "")
        board_info = boards.get(board_key, {})

        # Determine thickness and face axes
        axes = [("w", w), ("h", h), ("d", d)]
        if "thickness" in p:
            t_val = float(p["thickness"])
            # Match closest axis to thickness
            t_axis = min(axes, key=lambda kv: abs(kv[1] - t_val))[0]
        elif "thickness" in board_info:
            t_val = float(board_info["thickness"])
            t_axis = min(axes, key=lambda kv: abs(kv[1] - t_val))[0]
        else:
            t_axis, t_val = min(axes, key=lambda kv: kv[1])

        face_axes = [(k, v) for k, v in axes if k != t_axis]
        grain_axis = p.get("grain_axis")
        if grain_axis and any(k == grain_axis for k, _ in face_axes):
            fin_l = next(v for k, v in face_axes if k == grain_axis)
            fin_w = next(v for k, v in face_axes if k != grain_axis)
        else:
            vals = sorted([v for _, v in face_axes], reverse=True)
            fin_l, fin_w = vals[0], vals[1]

        eb = p.get("edge_banding") or {}
        if isinstance(eb, str):
            # Support shorthand like "L1", "L1+l1", "all", ""
            eb_dict = _parse_edge_shorthand(eb)
        else:
            eb_dict = eb

        l1_long = bool(eb_dict.get("L1", False))
        l2_long = bool(eb_dict.get("L2", False))
        s1_short = bool(eb_dict.get("l1", False))
        s2_short = bool(eb_dict.get("l2", False))
        eb_thick = float(eb_dict.get("thickness", 0.8))

        eb_tags = []
        if l1_long:
            eb_tags.append("L1")
        if l2_long:
            eb_tags.append("L2")
        if s1_short:
            eb_tags.append("l1")
        if s2_short:
            eb_tags.append("l2")
        edge_spec = "+".join(eb_tags) if eb_tags else "—"
        if eb_tags and eb_thick >= 1.5:
            edge_spec += f" ({_fmt_num(eb_thick)} mm)"

        edge_len = (
            (fin_l if l1_long else 0.0)
            + (fin_l if l2_long else 0.0)
            + (fin_w if s1_short else 0.0)
            + (fin_w if s2_short else 0.0)
        )

        # Deduct thick edge banding (>= 1.5 mm ABS/solid lipping) from raw cut size
        deduct_w = (int(l1_long) + int(l2_long)) * (eb_thick if eb_thick >= 1.5 else 0.0)
        deduct_l = (int(s1_short) + int(s2_short)) * (eb_thick if eb_thick >= 1.5 else 0.0)
        cut_l = round(fin_l - deduct_l, 2)
        cut_w = round(fin_w - deduct_w, 2)

        grain_locked = bool(p.get("grain_locked", board_info.get("grain", False)))

        result.append(
            CutPart(
                index=idx,
                ref=str(p["ref"]),
                name=str(p["name"]),
                x=x,
                y=y,
                z=z,
                w=w,
                h=h,
                d=d,
                mat=str(p.get("mat", "melamine")),
                board=board_key,
                finished_l=fin_l,
                finished_w=fin_w,
                thickness=t_val,
                cut_l=cut_l,
                cut_w=cut_w,
                grain_locked=grain_locked,
                edge_spec=edge_spec,
                edge_length_mm=edge_len,
                edge_thickness=eb_thick,
                role=str(p.get("role", "")),
                hinge_side=str(p.get("hinge_side", "")),
                col=str(p.get("col", "")),
                notes=str(p.get("notes", "")),
                allow_overlap=bool(p.get("allow_overlap", False)),
            )
        )
    return result


def _parse_edge_shorthand(spec: str) -> dict[str, Any]:
    s = spec.strip()
    if not s or s in ("-", "—", "none"):
        return {}
    low = s.lower()
    if low == "all":
        return {"L1": True, "L2": True, "l1": True, "l2": True, "thickness": 0.8}
    tokens = [t.strip() for t in s.replace(",", "+").split("+")]
    return {
        "L1": "L1" in tokens,
        "L2": "L2" in tokens,
        "l1": "l1" in tokens,
        "l2": "l2" in tokens,
        "thickness": 0.8,
    }


def validate_geometry(
    project: dict[str, Any], parts: list[CutPart], tol: float = 0.5
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []

    if not parts:
        return {"ok": False, "errors": ["No parts defined in project."], "warnings": [], "bounds": {}}

    for p in parts:
        if p.w <= 0 or p.h <= 0 or p.d <= 0:
            errors.append(f"Part {p.ref} ({p.name}) has non-positive dimension: {p.w}x{p.h}x{p.d}.")
        if p.cut_l <= 0 or p.cut_w <= 0:
            errors.append(f"Part {p.ref} ({p.name}) has non-positive raw cut dimension: {p.cut_l}x{p.cut_w}.")

    min_x = min(p.x for p in parts)
    min_y = min(p.y for p in parts)
    min_z = min(p.z for p in parts)
    max_x = max(p.x + p.w for p in parts)
    max_y = max(p.y + p.h for p in parts)
    max_z = max(p.z + p.d for p in parts)

    actual_w = round(max_x - min_x, 2)
    actual_h = round(max_y - min_y, 2)
    actual_d = round(max_z - min_z, 2)

    env = project.get("envelope")
    if env:
        ew, eh, ed = float(env["w"]), float(env["h"]), float(env["d"])
        if abs(actual_w - ew) > tol:
            errors.append(f"Envelope width mismatch: parts span {_fmt_num(actual_w)} mm vs declared {_fmt_num(ew)} mm.")
        if abs(actual_h - eh) > tol:
            errors.append(f"Envelope height mismatch: parts span {_fmt_num(actual_h)} mm vs declared {_fmt_num(eh)} mm.")
        if abs(actual_d - ed) > tol:
            errors.append(f"Envelope depth mismatch: parts span {_fmt_num(actual_d)} mm vs declared {_fmt_num(ed)} mm.")

    # 3D AABB collision check
    for i in range(len(parts)):
        a = parts[i]
        for j in range(i + 1, len(parts)):
            b = parts[j]
            if a.allow_overlap or b.allow_overlap:
                continue
            ox = min(a.x + a.w, b.x + b.w) - max(a.x, b.x)
            oy = min(a.y + a.h, b.y + b.h) - max(a.y, b.y)
            oz = min(a.z + a.d, b.z + b.d) - max(a.z, b.z)
            if ox > tol and oy > tol and oz > tol:
                errors.append(
                    f"3D collision between {a.ref} ({a.name}) and {b.ref} ({b.name}): "
                    f"overlap {_fmt_num(ox)} x {_fmt_num(oy)} x {_fmt_num(oz)} mm."
                )

    boards = project.get("boards", {})
    trim = float(project.get("trim", 10.0))
    for p in parts:
        if p.board and p.board not in boards:
            errors.append(f"Part {p.ref} ({p.name}) references unknown board '{p.board}'.")
        elif p.board:
            b = boards[p.board]
            usable_l = float(b["length"]) - 2 * trim
            usable_w = float(b["width"]) - 2 * trim
            fits_normal = p.cut_l <= usable_l and p.cut_w <= usable_w
            fits_rot = (not p.grain_locked) and (p.cut_w <= usable_l and p.cut_l <= usable_w)
            if not (fits_normal or fits_rot):
                errors.append(
                    f"Part {p.ref} ({p.name}, {_fmt_num(p.cut_l)}x{_fmt_num(p.cut_w)} mm) "
                    f"exceeds usable board '{p.board}' ({_fmt_num(usable_l)}x{_fmt_num(usable_w)} mm)."
                )

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "bounds": {
            "min_x": min_x,
            "min_y": min_y,
            "min_z": min_z,
            "max_x": max_x,
            "max_y": max_y,
            "max_z": max_z,
            "w": actual_w,
            "h": actual_h,
            "d": actual_d,
        },
    }


def compute_deflections(project: dict[str, Any]) -> list[dict[str, Any]]:
    checks = project.get("shelf_checks", [])
    results: list[dict[str, Any]] = []
    for c in checks:
        span = float(c["span"])
        depth = float(c["depth"])
        thick = float(c["thickness"])
        load_kg = float(c["load_kg"])
        mat = str(c.get("material", "melamine")).lower()
        e_mpa = float(c.get("E_mpa", MODULUS_MPA.get(mat, 2750.0)))

        # Uniformly distributed load on two simple supports:
        # f = 5 * q * L^4 / (384 * E * I), I = b * h^3 / 12
        load_n = load_kg * 9.81
        q = load_n / span
        moment_i = (depth * (thick ** 3)) / 12.0
        deflection_mm = (5.0 * q * (span ** 4)) / (384.0 * e_mpa * moment_i)

        limit_l360 = span / 360.0
        limit_mm = min(limit_l360, 3.0)
        if deflection_mm <= limit_mm:
            status = "OK"
            advice = "Within L/360 and 3 mm limits."
        elif deflection_mm <= limit_mm * 1.25:
            status = "WARN"
            advice = "Borderline — consider a front stiffener (25-40 mm apron) or thicker panel."
        else:
            status = "FAIL"
            advice = "Excessive sag — add a vertical divider, increase thickness, or add a front stiffener."

        results.append(
            {
                "ref": str(c.get("ref", "Shelf")),
                "span_mm": span,
                "depth_mm": depth,
                "thickness_mm": thick,
                "material": mat,
                "E_mpa": e_mpa,
                "load_kg": load_kg,
                "deflection_mm": round(deflection_mm, 2),
                "limit_mm": round(limit_mm, 2),
                "ratio": f"L/{int(round(span / deflection_mm))}" if deflection_mm > 0.01 else "L/∞",
                "status": status,
                "advice": advice,
            }
        )
    return results


def _guillotine_pack_once(
    parts: list[CutPart],
    board_key: str,
    board_info: dict[str, Any],
    trim: float,
    kerf: float,
    split_mode: str,
) -> list[SheetLayout]:
    sheet_l = float(board_info["length"])
    sheet_w = float(board_info["width"])
    grain = bool(board_info.get("grain", False))
    material = str(board_info.get("material", board_key))
    thickness = float(board_info.get("thickness", 18.0))
    usable_l = sheet_l - 2 * trim
    usable_w = sheet_w - 2 * trim

    def new_sheet(idx: int) -> SheetLayout:
        return SheetLayout(
            board_key=board_key,
            material=material,
            thickness=thickness,
            sheet_l=sheet_l,
            sheet_w=sheet_w,
            trim=trim,
            kerf=kerf,
            grain=grain,
            index=idx,
            free_rects=[Rect(trim, trim, usable_l, usable_w)],
        )

    sheets: list[SheetLayout] = []

    for part in parts:
        orientations: list[tuple[float, float, bool]] = [(part.cut_l, part.cut_w, False)]
        if not part.grain_locked and abs(part.cut_l - part.cut_w) > 1e-6:
            orientations.append((part.cut_w, part.cut_l, True))

        best_choice: tuple[float, int, int, float, float, bool] | None = None

        for s_idx, sheet in enumerate(sheets):
            for r_idx, rect in enumerate(sheet.free_rects):
                for pw, ph, rot in orientations:
                    if pw <= rect.w + 1e-6 and ph <= rect.h + 1e-6:
                        # Best Short Side Fit score (lower is better)
                        leftover_h = rect.w - pw
                        leftover_v = rect.h - ph
                        score = min(leftover_h, leftover_v) * 10000 + max(leftover_h, leftover_v)
                        if best_choice is None or score < best_choice[0]:
                            best_choice = (score, s_idx, r_idx, pw, ph, rot)

        if best_choice is None:
            sheet = new_sheet(len(sheets) + 1)
            sheets.append(sheet)
            # Place on new sheet (prefer non-rotated if it fits)
            chosen_orient = None
            for pw, ph, rot in orientations:
                if pw <= usable_l + 1e-6 and ph <= usable_w + 1e-6:
                    chosen_orient = (pw, ph, rot)
                    break
            if chosen_orient is None:
                raise ValueError(
                    f"Part {part.ref} ({part.cut_l}x{part.cut_w}) does not fit sheet {board_key}."
                )
            best_choice = (0.0, len(sheets) - 1, 0, chosen_orient[0], chosen_orient[1], chosen_orient[2])

        _, s_idx, r_idx, pw, ph, rot = best_choice
        sheet = sheets[s_idx]
        rect = sheet.free_rects.pop(r_idx)

        sheet.placed.append(PlacedPart(part=part, x=rect.x, y=rect.y, w=pw, h=ph, rotated=rot))

        # Guillotine split with kerf deducted along the cut line
        rem_w = rect.w - pw - kerf
        rem_h = rect.h - ph - kerf

        if split_mode == "shorter_leftover":
            split_horiz = (rect.w - pw) < (rect.h - ph)
        elif split_mode == "longer_leftover":
            split_horiz = (rect.w - pw) >= (rect.h - ph)
        elif split_mode == "min_area":
            split_horiz = (pw * max(0.0, rem_h)) > (max(0.0, rem_w) * ph)
        else:
            split_horiz = True

        if split_horiz:
            # Horizontal cut across full rect width below placed part
            if rem_w > 1.0:
                sheet.free_rects.append(Rect(rect.x + pw + kerf, rect.y, rem_w, ph))
            if rem_h > 1.0:
                sheet.free_rects.append(Rect(rect.x, rect.y + ph + kerf, rect.w, rem_h))
        else:
            # Vertical cut across full rect height to the right of placed part
            if rem_w > 1.0:
                sheet.free_rects.append(Rect(rect.x + pw + kerf, rect.y, rem_w, rect.h))
            if rem_h > 1.0:
                sheet.free_rects.append(Rect(rect.x, rect.y + ph + kerf, pw, rem_h))

    return sheets


def _verify_sheet_layout(sheets: list[SheetLayout]) -> None:
    """Assert zero overlap and strict boundary containment for every packed sheet."""
    for s in sheets:
        for i, a in enumerate(s.placed):
            if (
                a.x < s.trim - 0.1
                or a.y < s.trim - 0.1
                or a.x + a.w > s.sheet_l - s.trim + 0.1
                or a.y + a.h > s.sheet_w - s.trim + 0.1
            ):
                raise AssertionError(f"Part {a.part.ref} overflows sheet {s.board_key} #{s.index}")
            for j in range(i + 1, len(s.placed)):
                b = s.placed[j]
                ox = min(a.x + a.w, b.x + b.w) - max(a.x, b.x)
                oy = min(a.y + a.h, b.y + b.h) - max(a.y, b.y)
                if ox > 0.1 and oy > 0.1:
                    raise AssertionError(
                        f"Cutting overlap on sheet {s.board_key} #{s.index} between {a.part.ref} and {b.part.ref}"
                    )


def optimize_cuts(project: dict[str, Any], parts: list[CutPart]) -> dict[str, list[SheetLayout]]:
    boards = project.get("boards", {})
    trim = float(project.get("trim", 10.0))
    kerf = float(project.get("kerf", 4.0))

    grouped: dict[str, list[CutPart]] = {}
    for p in parts:
        if not p.board:
            continue
        grouped.setdefault(p.board, []).append(p)

    sort_orders = [
        lambda lst: sorted(lst, key=lambda p: (max(p.cut_l, p.cut_w), p.cut_l * p.cut_w), reverse=True),
        lambda lst: sorted(lst, key=lambda p: (p.cut_l * p.cut_w, max(p.cut_l, p.cut_w)), reverse=True),
        lambda lst: sorted(lst, key=lambda p: (p.cut_w, p.cut_l), reverse=True),
        lambda lst: sorted(lst, key=lambda p: (p.cut_l, p.cut_w), reverse=True),
    ]
    split_modes = ["shorter_leftover", "longer_leftover", "min_area"]

    result: dict[str, list[SheetLayout]] = {}
    for board_key, b_parts in grouped.items():
        board_info = boards[board_key]
        best_sheets: list[SheetLayout] | None = None
        best_rank: tuple[int, float] | None = None

        for sorter in sort_orders:
            ordered = sorter(b_parts)
            for mode in split_modes:
                cand = _guillotine_pack_once(ordered, board_key, board_info, trim, kerf, mode)
                _verify_sheet_layout(cand)
                # Prefer fewer sheets, then larger biggest offcut on last sheet (cleaner remainder)
                last_offcuts = cand[-1].reusable_offcuts(150.0)
                max_offcut_area = max((r.w * r.h for r in last_offcuts), default=0.0)
                rank = (len(cand), -max_offcut_area)
                if best_rank is None or rank < best_rank:
                    best_rank = rank
                    best_sheets = cand

        assert best_sheets is not None
        result[board_key] = best_sheets

    return result


def _merged_part_label(names: list[str]) -> str:
    unique = list(dict.fromkeys(names))
    if len(unique) == 1:
        return unique[0]
    # Collapse numbered series like "Shelf 1", "Shelf 2" -> "Shelf"
    stripped = [n.rstrip("0123456789# ").strip() for n in unique]
    if len(set(stripped)) == 1 and stripped[0]:
        return stripped[0]
    if len(unique) <= 3:
        return " / ".join(unique)
    return f"{unique[0]} (+{len(unique) - 1})"


def generate_cutlist_markdown(
    project: dict[str, Any],
    parts: list[CutPart],
    validation: dict[str, Any],
    deflections: list[dict[str, Any]],
    layouts: dict[str, list[SheetLayout]],
) -> str:
    # Aggregate identical cut parts by (ref, finished_l, finished_w, thickness, mat, edge_spec, notes)
    grouped: dict[tuple[Any, ...], dict[str, Any]] = {}
    for p in parts:
        key = (p.ref, p.finished_l, p.finished_w, p.thickness, p.mat, p.edge_spec, p.notes)
        if key not in grouped:
            grouped[key] = {"part": p, "names": [], "qty": 0}
        grouped[key]["names"].append(p.name)
        grouped[key]["qty"] += 1

    has_thick_edge = any(p.edge_thickness >= 1.5 and p.edge_length_mm > 0 for p in parts)

    out = io.StringIO()
    out.write(f"# Build Summary — {project.get('title', 'Custom Project')}\n\n")

    # Validation status
    b = validation.get("bounds", {})
    out.write("## Verification\n\n")
    out.write(
        f"- **Computed envelope**: {_fmt_num(b.get('w', 0))} W × {_fmt_num(b.get('h', 0))} H × {_fmt_num(b.get('d', 0))} D mm\n"
    )
    if validation["ok"]:
        out.write("- **Geometry & collisions**: PASS (0 collisions, envelope exact)\n")
    else:
        out.write("- **Geometry & collisions**: FAIL\n")
        for err in validation["errors"]:
            out.write(f"  - ❌ {err}\n")
    out.write("\n")

    # Cut list
    out.write("## Cut List (all dimensions in mm, Length = grain direction)\n\n")
    if has_thick_edge:
        out.write(
            "| Ref | Description | Qty | Finished L | Finished W | Cut L | Cut W | Thick. | Material | Edge banding | Notes |\n"
            "|-----|-------------|----:|-----------:|-----------:|------:|------:|-------:|----------|--------------|-------|\n"
        )
    else:
        out.write(
            "| Ref | Description | Qty | Length (mm) | Width (mm) | Thick. (mm) | Material | Edge banding | Notes |\n"
            "|-----|-------------|----:|------------:|-----------:|------------:|----------|--------------|-------|\n"
        )

    for item in grouped.values():
        p: CutPart = item["part"]
        qty: int = item["qty"]
        desc = _merged_part_label(item["names"])
        if has_thick_edge:
            out.write(
                f"| {p.ref} | {desc} | {qty} | {_fmt_num(p.finished_l)} | {_fmt_num(p.finished_w)} | "
                f"{_fmt_num(p.cut_l)} | {_fmt_num(p.cut_w)} | {_fmt_num(p.thickness)} | "
                f"{p.mat} | {p.edge_spec} | {p.notes or '—'} |\n"
            )
        else:
            out.write(
                f"| {p.ref} | {desc} | {qty} | {_fmt_num(p.finished_l)} | {_fmt_num(p.finished_w)} | "
                f"{_fmt_num(p.thickness)} | {p.mat} | {p.edge_spec} | {p.notes or '—'} |\n"
            )
    out.write("\n")

    # Sheet & edge banding summary
    out.write("## Sheet & Edge Banding Take-off\n\n")
    if layouts:
        out.write(
            "| Board | Format (mm) | Trim / Kerf | Sheets | Total Waste | Reusable Offcuts (≥150 mm) |\n"
            "|-------|-------------|-------------|-------:|------------:|----------------------------|\n"
        )
        for bk, sheets in layouts.items():
            s0 = sheets[0]
            total_area = sum(s.total_area for s in sheets)
            used_area = sum(s.used_area for s in sheets)
            waste = (1.0 - used_area / total_area) * 100.0 if total_area else 0.0
            offcuts = [
                f"{_fmt_num(r.w)}×{_fmt_num(r.h)}"
                for s in sheets
                for r in s.reusable_offcuts(150.0)
            ]
            offcut_str = ", ".join(offcuts[:5]) + (" …" if len(offcuts) > 5 else "") if offcuts else "—"
            out.write(
                f"| {s0.material} {_fmt_num(s0.thickness)} mm | {_fmt_num(s0.sheet_l)}×{_fmt_num(s0.sheet_w)} | "
                f"{_fmt_num(s0.trim)} / {_fmt_num(s0.kerf)} mm | {len(sheets)} | {waste:.1f}% | {offcut_str} |\n"
            )
        out.write("\n")

    total_edge_mm = sum(p.edge_length_mm for p in parts)
    if total_edge_mm > 0:
        net_m = total_edge_mm / 1000.0
        buy_m = math.ceil(net_m * 1.15 * 2) / 2.0  # round up to 0.5 m with 15% margin
        out.write(
            f"- **Edge banding**: {net_m:.2f} m net → buy **{buy_m:.1f} m** (includes +15% trim/lead-in margin).\n\n"
        )

    # Shelf deflection table
    if deflections:
        out.write("## Shelf Deflection Check (target ≤ min(L/360, 3.0 mm))\n\n")
        out.write(
            "| Ref | Span (mm) | Depth (mm) | Thick. (mm) | Material | Load (kg) | Deflection | Limit | Status | Advice |\n"
            "|-----|----------:|-----------:|------------:|----------|----------:|-----------:|------:|--------|--------|\n"
        )
        for d in deflections:
            out.write(
                f"| {d['ref']} | {_fmt_num(d['span_mm'])} | {_fmt_num(d['depth_mm'])} | "
                f"{_fmt_num(d['thickness_mm'])} | {d['material']} | {_fmt_num(d['load_kg'])} | "
                f"{d['deflection_mm']:.2f} mm ({d['ratio']}) | {d['limit_mm']:.2f} mm | **{d['status']}** | {d['advice']} |\n"
            )
        out.write("\n")

    return out.getvalue()


def generate_cutlist_csv(parts: list[CutPart]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Length", "Width", "Qty", "Material", "Label", "Enabled", "Grain"])
    grouped: dict[tuple[Any, ...], dict[str, Any]] = {}
    for p in parts:
        mat_label = f"{p.mat}_{_fmt_num(p.thickness)}mm"
        key = (p.ref, _fmt_num(p.cut_l), _fmt_num(p.cut_w), mat_label, "true" if p.grain_locked else "false")
        if key not in grouped:
            grouped[key] = {"names": [], "qty": 0}
        grouped[key]["names"].append(p.name)
        grouped[key]["qty"] += 1
    for (ref, cl, cw, mat, grain), data in grouped.items():
        label = f"{ref} - {_merged_part_label(data['names'])}"
        writer.writerow([cl, cw, data["qty"], mat, label, "true", grain])
    return buf.getvalue()


def generate_plans_2d_svg(project: dict[str, Any], parts: list[CutPart]) -> str:
    """Generate Front, Side (right profile), and Top orthographic views in one crisp SVG."""
    if not parts:
        return "<svg xmlns='http://www.w3.org/2000/svg'></svg>"

    min_x = min(p.x for p in parts)
    min_y = min(p.y for p in parts)
    min_z = min(p.z for p in parts)
    max_x = max(p.x + p.w for p in parts)
    max_y = max(p.y + p.h for p in parts)
    max_z = max(p.z + p.d for p in parts)
    W = max_x - min_x
    H = max_y - min_y
    D = max_z - min_z
    span = max(W, H, D, 500.0)
    margin = max(140.0, span * 0.14)
    gap = max(240.0, span * 0.22)

    # Layout: Front (left), Side (right of Front), Top (below Front)
    front_ox, front_oy = margin, margin + 80.0
    side_ox, side_oy = front_ox + W + gap, front_oy
    top_ox, top_oy = front_ox, front_oy + H + gap

    total_w = side_ox + D + margin
    total_h = top_oy + D + margin
    fs_title = max(28.0, span * 0.024)
    fs_dim = max(24.0, span * 0.020)
    fs_lbl = max(20.0, span * 0.016)
    sw = max(1.8, span * 0.0014)

    title = html.escape(str(project.get("title", "Orthographic Views")))
    lines: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_fmt_num(total_w)} {_fmt_num(total_h)}" '
        f'width="100%" style="max-width:960px;background:#ffffff;font-family:system-ui,-apple-system,sans-serif">',
        "  <defs>",
        '    <marker id="ar-blue" markerWidth="9" markerHeight="9" refX="7" refY="4.5" orient="auto-start-reverse">',
        '      <path d="M0,1 L8,4.5 L0,8 Z" fill="#1d4ed8"/>',
        "    </marker>",
        '    <marker id="ar-green" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto-start-reverse">',
        '      <path d="M0,1 L7,4 L0,7 Z" fill="#0a7d4d"/>',
        "    </marker>",
        "  </defs>",
        f'  <text x="{_fmt_num(total_w / 2)}" y="{_fmt_num(fs_title * 1.5)}" text-anchor="middle" '
        f'font-size="{_fmt_num(fs_title * 1.15)}" font-weight="800" fill="#111827">'
        f"{title} — Orthographic Views (dimensions in mm)</text>",
    ]

    def dim_h(x1: float, x2: float, y: float, label: str, color: str = "#1d4ed8", marker: str = "ar-blue") -> None:
        lines.append(
            f'  <line x1="{_fmt_num(x1)}" y1="{_fmt_num(y)}" x2="{_fmt_num(x2)}" y2="{_fmt_num(y)}" '
            f'stroke="{color}" stroke-width="{_fmt_num(sw)}" marker-start="url(#{marker})" marker-end="url(#{marker})"/>'
        )
        lines.append(
            f'  <text x="{_fmt_num((x1 + x2) / 2)}" y="{_fmt_num(y - fs_dim * 0.35)}" text-anchor="middle" '
            f'font-size="{_fmt_num(fs_dim)}" font-weight="700" fill="{color}">{label}</text>'
        )

    def dim_v(x: float, y1: float, y2: float, label: str, color: str = "#1d4ed8", marker: str = "ar-blue") -> None:
        lines.append(
            f'  <line x1="{_fmt_num(x)}" y1="{_fmt_num(y1)}" x2="{_fmt_num(x)}" y2="{_fmt_num(y2)}" '
            f'stroke="{color}" stroke-width="{_fmt_num(sw)}" marker-start="url(#{marker})" marker-end="url(#{marker})"/>'
        )
        mid_y = (y1 + y2) / 2
        lines.append(
            f'  <text x="{_fmt_num(x - fs_dim * 0.45)}" y="{_fmt_num(mid_y)}" text-anchor="middle" '
            f'font-size="{_fmt_num(fs_dim)}" font-weight="700" fill="{color}" '
            f'transform="rotate(-90 {_fmt_num(x - fs_dim * 0.45)} {_fmt_num(mid_y)})">{label}</text>'
        )

    # 1. FRONT VIEW (X right, Y up -> SVG y inverted; draw back-to-front so front parts are on top)
    lines.append(f'  <g id="front-view">')
    lines.append(
        f'    <text x="{_fmt_num(front_ox + W / 2)}" y="{_fmt_num(front_oy - fs_title * 0.8)}" '
        f'text-anchor="middle" font-size="{_fmt_num(fs_title)}" font-weight="700" fill="#1f2937">FRONT VIEW</text>'
    )
    for p in sorted(parts, key=lambda pt: pt.z):
        rx = front_ox + (p.x - min_x)
        ry = front_oy + (max_y - (p.y + p.h))
        fill = p.col if p.col else ("#f5efe4" if p.role == "back" else "#e8dfd0")
        lines.append(
            f'    <rect x="{_fmt_num(rx)}" y="{_fmt_num(ry)}" width="{_fmt_num(p.w)}" height="{_fmt_num(p.h)}" '
            f'fill="{fill}" stroke="#1f2937" stroke-width="{_fmt_num(sw)}"/>'
        )
        # ISO/DIN door swing dashed triangle (vertex points toward handle side)
        if p.role == "door" and p.hinge_side in ("left", "right"):
            if p.hinge_side == "left":
                pts = f"{_fmt_num(rx)},{_fmt_num(ry)} {_fmt_num(rx + p.w)},{_fmt_num(ry + p.h / 2)} {_fmt_num(rx)},{_fmt_num(ry + p.h)}"
            else:
                pts = f"{_fmt_num(rx + p.w)},{_fmt_num(ry)} {_fmt_num(rx)},{_fmt_num(ry + p.h / 2)} {_fmt_num(rx + p.w)},{_fmt_num(ry + p.h)}"
            lines.append(
                f'    <polyline points="{pts}" fill="none" stroke="#6b7280" stroke-width="{_fmt_num(sw * 0.8)}" stroke-dasharray="14,10"/>'
            )
        if p.w > fs_lbl * 2.2 and p.h > fs_lbl * 1.4 and p.role != "back":
            lines.append(
                f'    <text x="{_fmt_num(rx + p.w / 2)}" y="{_fmt_num(ry + p.h / 2 + fs_lbl * 0.35)}" '
                f'text-anchor="middle" font-size="{_fmt_num(fs_lbl)}" fill="#374151">{html.escape(p.ref)}</text>'
            )
    dim_h(front_ox, front_ox + W, front_oy + H + margin * 0.45, _fmt_num(W))
    dim_v(front_ox - margin * 0.45, front_oy, front_oy + H, _fmt_num(H))

    # Inner chain: clear vertical gaps between horizontal shelves/panels (deduplicated by Y level)
    raw_horizontals = sorted(
        [p for p in parts if p.h <= 40 and p.w >= W * 0.35 and p.role != "back"],
        key=lambda pt: pt.y,
    )
    horizontals: list[CutPart] = []
    for p in raw_horizontals:
        if not horizontals or abs(p.y - horizontals[-1].y) > 5.0:
            horizontals.append(p)
    if len(horizontals) >= 2:
        chain_x = front_ox + W + margin * 0.32
        for a, b in zip(horizontals, horizontals[1:]):
            clear_gap = b.y - (a.y + a.h)
            if clear_gap >= 60:
                y_top = front_oy + (max_y - b.y)
                y_bot = front_oy + (max_y - (a.y + a.h))
                dim_v(chain_x, y_top, y_bot, _fmt_num(clear_gap), color="#0a7d4d", marker="ar-green")
    lines.append("  </g>")

    # 2. SIDE VIEW (Z right: back=left, front=right; Y up)
    lines.append(f'  <g id="side-view">')
    lines.append(
        f'    <text x="{_fmt_num(side_ox + D / 2)}" y="{_fmt_num(side_oy - fs_title * 0.8)}" '
        f'text-anchor="middle" font-size="{_fmt_num(fs_title)}" font-weight="700" fill="#1f2937">SIDE VIEW (back → front)</text>'
    )
    for p in sorted(parts, key=lambda pt: pt.x):
        rx = side_ox + (p.z - min_z)
        ry = side_oy + (max_y - (p.y + p.h))
        fill = "#efe7d8" if p.role in ("side",) else "#e4dac7"
        lines.append(
            f'    <rect x="{_fmt_num(rx)}" y="{_fmt_num(ry)}" width="{_fmt_num(p.d)}" height="{_fmt_num(p.h)}" '
            f'fill="{fill}" fill-opacity="0.75" stroke="#1f2937" stroke-width="{_fmt_num(sw)}"/>'
        )
    dim_h(side_ox, side_ox + D, side_oy + H + margin * 0.45, _fmt_num(D))
    lines.append("  </g>")

    # 3. TOP VIEW (X right, Z down: back=top, front=bottom)
    lines.append(f'  <g id="top-view">')
    lines.append(
        f'    <text x="{_fmt_num(top_ox + W / 2)}" y="{_fmt_num(top_oy - fs_title * 0.8)}" '
        f'text-anchor="middle" font-size="{_fmt_num(fs_title)}" font-weight="700" fill="#1f2937">TOP VIEW (front at bottom)</text>'
    )
    for p in sorted(parts, key=lambda pt: pt.y):
        rx = top_ox + (p.x - min_x)
        ry = top_oy + (p.z - min_z)
        lines.append(
            f'    <rect x="{_fmt_num(rx)}" y="{_fmt_num(ry)}" width="{_fmt_num(p.w)}" height="{_fmt_num(p.d)}" '
            f'fill="#e8dfd0" fill-opacity="0.75" stroke="#1f2937" stroke-width="{_fmt_num(sw)}"/>'
        )
    dim_h(top_ox, top_ox + W, top_oy + D + margin * 0.45, _fmt_num(W))
    dim_v(top_ox - margin * 0.45, top_oy, top_oy + D, _fmt_num(D))
    lines.append("  </g>")

    lines.append("</svg>")
    return "\n".join(lines)


def generate_cutting_diagrams_svg(layouts: dict[str, list[SheetLayout]]) -> str:
    all_sheets = [s for sheets in layouts.values() for s in sheets]
    if not all_sheets:
        return "<svg xmlns='http://www.w3.org/2000/svg'></svg>"

    max_l = max(s.sheet_l for s in all_sheets)
    pad_x = 120.0
    pad_top = 150.0
    sheet_gap = 220.0

    y_cursor = pad_top
    sheet_offsets: list[tuple[SheetLayout, float]] = []
    for s in all_sheets:
        sheet_offsets.append((s, y_cursor))
        y_cursor += s.sheet_w + sheet_gap

    total_w = max_l + pad_x * 2
    total_h = y_cursor
    lines: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_fmt_num(total_w)} {_fmt_num(total_h)}" '
        f'width="100%" style="max-width:960px;background:#ffffff;font-family:system-ui,-apple-system,sans-serif">',
    ]

    palette = ["#e5dcc7", "#d8e2dc", "#e8d5c4", "#dce4f2", "#e9e2d0", "#d9e6d8"]
    ref_colors: dict[str, str] = {}

    for s, oy in sheet_offsets:
        ox = pad_x
        grain_label = "grain → (locked)" if s.grain else "no grain lock"
        header = (
            f"Sheet {s.index} — {s.material} {_fmt_num(s.thickness)} mm — "
            f"{_fmt_num(s.sheet_l)}×{_fmt_num(s.sheet_w)} mm — trim {_fmt_num(s.trim)} mm · "
            f"kerf {_fmt_num(s.kerf)} mm · {grain_label} · waste {s.waste_pct:.1f}%"
        )
        lines.append(
            f'  <text x="{_fmt_num(ox + s.sheet_l / 2)}" y="{_fmt_num(oy - 36)}" text-anchor="middle" '
            f'font-size="56" font-weight="800" fill="#111827">{html.escape(header)}</text>'
        )
        # Raw board
        lines.append(
            f'  <rect x="{_fmt_num(ox)}" y="{_fmt_num(oy)}" width="{_fmt_num(s.sheet_l)}" height="{_fmt_num(s.sheet_w)}" '
            f'fill="#f3efe6" stroke="#111827" stroke-width="5"/>'
        )
        # Trimmed usable zone
        lines.append(
            f'  <rect x="{_fmt_num(ox + s.trim)}" y="{_fmt_num(oy + s.trim)}" '
            f'width="{_fmt_num(s.sheet_l - 2 * s.trim)}" height="{_fmt_num(s.sheet_w - 2 * s.trim)}" '
            f'fill="#fbf9f4" stroke="#9ca3af" stroke-width="2" stroke-dasharray="16,12"/>'
        )
        # Reusable offcuts
        for r in s.reusable_offcuts(150.0):
            lines.append(
                f'  <rect x="{_fmt_num(ox + r.x)}" y="{_fmt_num(oy + r.y)}" width="{_fmt_num(r.w)}" height="{_fmt_num(r.h)}" '
                f'fill="#ecfdf5" stroke="#10b981" stroke-width="2" stroke-dasharray="12,10"/>'
            )
            if r.w >= 260 and r.h >= 160:
                lines.append(
                    f'  <text x="{_fmt_num(ox + r.x + r.w / 2)}" y="{_fmt_num(oy + r.y + r.h / 2 + 16)}" '
                    f'text-anchor="middle" font-size="38" fill="#047857">Offcut {_fmt_num(r.w)}×{_fmt_num(r.h)}</text>'
                )

        # Placed parts
        for pp in s.placed:
            if pp.part.ref not in ref_colors:
                ref_colors[pp.part.ref] = palette[len(ref_colors) % len(palette)]
            fill = ref_colors[pp.part.ref]
            px, py = ox + pp.x, oy + pp.y
            lines.append(
                f'  <rect x="{_fmt_num(px)}" y="{_fmt_num(py)}" width="{_fmt_num(pp.w)}" height="{_fmt_num(pp.h)}" '
                f'fill="{fill}" stroke="#1d4ed8" stroke-width="3.5"/>'
            )
            fs = max(26, min(54, int(min(pp.w, pp.h) * 0.22)))
            rot_tag = " ↻" if pp.rotated else ""
            lbl1 = f"{html.escape(pp.part.ref)}{rot_tag}"
            lbl2 = f"{_fmt_num(pp.w)}×{_fmt_num(pp.h)}"
            cx, cy = px + pp.w / 2, py + pp.h / 2
            lines.append(
                f'  <text x="{_fmt_num(cx)}" y="{_fmt_num(cy - fs * 0.15)}" text-anchor="middle" '
                f'font-size="{fs}" font-weight="800" fill="#111827">{lbl1}</text>'
            )
            if min(pp.w, pp.h) >= 130:
                lines.append(
                    f'  <text x="{_fmt_num(cx)}" y="{_fmt_num(cy + fs * 0.95)}" text-anchor="middle" '
                    f'font-size="{int(fs * 0.72)}" fill="#1e3a8a">{lbl2}</text>'
                )

    lines.append("</svg>")
    return "\n".join(lines)


VIEWER_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>3D Model — __TITLE_ESC__</title>
<style>
  *{margin:0;padding:0;box-sizing:border-box}
  html,body{width:100%;height:100%;overflow:hidden;background:#0f1422;
    font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#e8ecf4}
  #app{position:fixed;inset:0}
  canvas{display:block;touch-action:none}
  .panel{position:absolute;background:rgba(18,24,40,.92);backdrop-filter:blur(8px);
    border:1px solid rgba(255,255,255,.1);border-radius:14px;padding:13px 15px;z-index:10}
  #ctrl{top:14px;left:14px;width:252px}
  #ctrl h1{font-size:15px;font-weight:700;margin-bottom:2px}
  #ctrl .sub{font-size:11px;opacity:.65;margin-bottom:10px;font-variant-numeric:tabular-nums}
  .row{display:flex;gap:6px;margin-bottom:7px}
  button{flex:1;cursor:pointer;border:1px solid rgba(255,255,255,.12);
    background:rgba(255,255,255,.06);color:#e8ecf4;border-radius:8px;
    padding:7px 6px;font-size:11.5px;font-weight:600;transition:.15s}
  button:hover{background:rgba(255,255,255,.15)}
  button.on{background:#3b82f6;border-color:#3b82f6;color:#fff}
  button:disabled{opacity:.38;cursor:default}
  .slabel{display:flex;justify-content:space-between;font-size:11px;opacity:.75;margin:6px 0 3px}
  input[type=range]{width:100%;accent-color:#3b82f6}
  #info{bottom:14px;left:14px;width:252px;font-size:12px;line-height:1.45}
  #info .pick{opacity:.62}
  #info b{color:#7dd3fc}
  #info .dim{font-variant-numeric:tabular-nums;font-weight:700;color:#fff;font-size:13px}
  #info .meta{font-size:11px;opacity:.75;margin-top:3px}
  #info .act{display:flex;gap:6px;margin-top:8px}
  #legend{top:14px;right:14px;width:236px;max-height:74vh;overflow:auto;font-size:11.5px}
  #legend h2{font-size:12px;margin-bottom:8px;opacity:.85;display:flex;justify-content:space-between;align-items:center}
  #legend .it{display:flex;align-items:center;gap:8px;padding:5px 6px;border-radius:7px;cursor:pointer}
  #legend .it:hover{background:rgba(255,255,255,.08)}
  #legend .it.active{background:rgba(59,130,246,.28);outline:1px solid rgba(96,165,250,.5)}
  #legend .it.dimmed{opacity:.4;text-decoration:line-through}
  #legend .sw{width:13px;height:13px;border-radius:3px;flex:none;border:1px solid rgba(0,0,0,.35)}
  #legend .nm{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  #legend .q{opacity:.65;font-variant-numeric:tabular-nums;font-size:10.5px}
  #legToggle{display:none;position:absolute;top:14px;right:14px;z-index:12;width:auto;padding:8px 12px}
  .hint{position:absolute;bottom:14px;left:50%;transform:translateX(-50%);
    font-size:11px;opacity:.48;text-align:center;pointer-events:none;white-space:nowrap}
  #err{display:none;position:fixed;inset:0;place-items:center;padding:24px;text-align:center;z-index:20}
  @media(max-width:720px){
    #ctrl,#info{width:205px}
    #legend{display:none;top:54px;max-height:60vh}
    #legend.open{display:block}
    #legToggle{display:block}
    .hint{display:none}
  }
</style>
</head>
<body>
<div id="app"></div>
<div id="err"><div class="panel" style="max-width:420px"><b>3D viewer unavailable</b><br><br>Three.js could not load (offline or CDN blocked) or WebGL is disabled in this browser.</div></div>

<div class="panel" id="ctrl">
  <h1 id="title">__TITLE_ESC__</h1>
  <div class="sub" id="overall">— mm W × — mm H × — mm D</div>
  <div class="row">
    <button id="vIso" class="on">Iso</button>
    <button id="vFront">Front</button>
    <button id="vSide">Side</button>
    <button id="vTop">Top</button>
  </div>
  <div class="row">
    <button id="dims" class="on">Dimensions</button>
    <button id="xray">X-Ray</button>
    <button id="showAll" disabled>Show all</button>
  </div>
  <div class="slabel"><span>Exploded view</span><span id="expVal">0%</span></div>
  <input type="range" id="explode" min="0" max="100" value="0">
</div>

<div class="panel" id="info"><span class="pick">Click a part to inspect dimensions, edge banding, and notes.</span></div>
<button id="legToggle">Parts</button>
<div class="panel" id="legend"><h2><span>Parts (grouped)</span><span id="partCount" style="opacity:.6"></span></h2><div id="leglist"></div></div>
<div class="hint">Drag to rotate · Right-drag / Shift+drag to pan · Scroll / pinch to zoom · Click a part</div>

<script src="https://cdn.jsdelivr.net/npm/three@0.147.0/build/three.min.js"></script>
<script>
(function boot(){
  if (typeof THREE !== 'undefined') { initViewer(); return; }
  const fb = document.createElement('script');
  fb.src = 'https://cdnjs.cloudflare.com/ajax/libs/three.js/0.147.0/three.min.js';
  fb.onload = () => typeof THREE !== 'undefined' ? initViewer() : showErr();
  fb.onerror = showErr;
  document.head.appendChild(fb);
})();
function showErr(){ document.getElementById('err').style.display = 'grid'; }

function initViewer(){
/* ================= 1. FURNITURE DATA =================
   Right-handed frame (origin = back-bottom-left):
     +X = width (right), +Y = height (up), +Z = depth (toward FRONT viewer)
   ==================================================== */
const TITLE = __TITLE_JSON__;
const PARTS = __PARTS_JSON__;

/* ================= 2. MATERIAL PALETTE ================= */
const MAT = {
  melamine:0xe9e2d4, mdf:0xc9a36a, plywood:0xe3c089, osb:0xd8b779,
  solidwood:0xcaa472, oak:0xc8a36b, beech:0xe2c79b, ash:0xdcc9a8,
  pine:0xe6cf9e, walnut:0x6b4a32, particleboard:0xd6cbb8
};
const colorOf = p => p.col ? new THREE.Color(p.col) : new THREE.Color(MAT[p.mat] ?? 0xcccccc);

/* ================= 3. SCENE ================= */
const app = document.getElementById('app');
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x0f1422);
const camera = new THREE.PerspectiveCamera(40, innerWidth/innerHeight, 1, 100000);
let renderer;
try {
  renderer = new THREE.WebGLRenderer({antialias:true});
} catch (e) {
  document.getElementById('err').style.display = 'grid';
  throw e;
}
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
app.appendChild(renderer.domElement);

scene.add(new THREE.HemisphereLight(0xffffff, 0x33384a, 0.9));
const key = new THREE.DirectionalLight(0xffffff, 0.8); key.position.set(1.1, 1.7, 1.3); scene.add(key);
const fill = new THREE.DirectionalLight(0xffffff, 0.35); fill.position.set(-1.1, 0.5, -0.9); scene.add(fill);
scene.add(new THREE.AmbientLight(0xffffff, 0.18));

let minX=1e9, minY=1e9, minZ=1e9, maxX=-1e9, maxY=-1e9, maxZ=-1e9;
PARTS.forEach(p=>{
  minX=Math.min(minX,p.x); minY=Math.min(minY,p.y); minZ=Math.min(minZ,p.z);
  maxX=Math.max(maxX,p.x+p.w); maxY=Math.max(maxY,p.y+p.h); maxZ=Math.max(maxZ,p.z+p.d);
});
const center = new THREE.Vector3((minX+maxX)/2, (minY+maxY)/2, (minZ+maxZ)/2);
const span = Math.max(maxX-minX, maxY-minY, maxZ-minZ, 200);

/* ================= 4. BUILD PARTS ================= */
const meshes = [];
PARTS.forEach((p, idx)=>{
  const g = new THREE.BoxGeometry(p.w, p.h, p.d);
  const col = colorOf(p);
  const m = new THREE.MeshStandardMaterial({color:col, roughness:0.72, metalness:0.0, transparent:false, opacity:1});
  const mesh = new THREE.Mesh(g, m);
  const base = new THREE.Vector3(p.x + p.w/2, p.y + p.h/2, p.z + p.d/2);
  mesh.position.copy(base);
  const edgeMat = new THREE.LineBasicMaterial({color:0x1e2433, transparent:true, opacity:0.55});
  const edges = new THREE.LineSegments(new THREE.EdgesGeometry(g), edgeMat);
  mesh.add(edges);
  mesh.userData = {p, idx, base, baseColor:col.clone(), edgeMat};
  scene.add(mesh);
  meshes.push(mesh);
});

const grid = new THREE.GridHelper(Math.max(span*3, 1500), 24, 0x2a3146, 0x1b2030);
grid.position.set(center.x, minY - 0.5, center.z);
scene.add(grid);

/* ================= 5. DIMENSIONS (front-facing at +Z) ================= */
function textSprite(txt, worldW){
  const pad=10, fs=40; const c=document.createElement('canvas'); const x=c.getContext('2d');
  x.font=`bold ${fs}px sans-serif`; const tw=x.measureText(txt).width;
  c.width=tw+pad*2; c.height=fs+pad*2;
  x.font=`bold ${fs}px sans-serif`;
  x.fillStyle='rgba(15,20,34,.92)';
  const r=12; x.beginPath();
  x.moveTo(r,0);x.arcTo(c.width,0,c.width,c.height,r);x.arcTo(c.width,c.height,0,c.height,r);
  x.arcTo(0,c.height,0,0,r);x.arcTo(0,0,c.width,0,r);x.closePath();x.fill();
  x.fillStyle='#bfe3ff';x.textAlign='center';x.textBaseline='middle';
  x.fillText(txt,c.width/2,c.height/2);
  const tex=new THREE.CanvasTexture(c); tex.minFilter=THREE.LinearFilter;
  const s=new THREE.Sprite(new THREE.SpriteMaterial({map:tex,depthTest:false,transparent:true}));
  s.scale.set(worldW, worldW*c.height/c.width, 1); s.renderOrder=999; return s;
}
const dimGroup = new THREE.Group(); scene.add(dimGroup);
function dimLine(a, b, label){
  const mat=new THREE.LineBasicMaterial({color:0x5b9cff, depthTest:false, transparent:true});
  const ln=new THREE.Line(new THREE.BufferGeometry().setFromPoints([a,b]), mat);
  ln.renderOrder=998; dimGroup.add(ln);
  const dir=new THREE.Vector3().subVectors(b,a).normalize();
  const up=Math.abs(dir.y)>0.9 ? new THREE.Vector3(1,0,0) : new THREE.Vector3(0,1,0);
  const t=new THREE.Vector3().crossVectors(dir,up).normalize().multiplyScalar(span*0.02);
  [a,b].forEach(pt=>{
    const tl=new THREE.Line(new THREE.BufferGeometry().setFromPoints([pt.clone().add(t), pt.clone().sub(t)]), mat);
    tl.renderOrder=998; dimGroup.add(tl);
  });
  const mid=new THREE.Vector3().addVectors(a,b).multiplyScalar(0.5);
  const sp=textSprite(label+" mm", span*0.16);
  sp.position.copy(mid).add(t.clone().normalize().multiplyScalar(span*0.05));
  dimGroup.add(sp);
}
const off = span * 0.10;
// Width (X) at bottom front (+Z)
dimLine(new THREE.Vector3(minX, minY-off, maxZ+off), new THREE.Vector3(maxX, minY-off, maxZ+off), (maxX-minX).toFixed(0));
// Height (Y) at left front (+Z)
dimLine(new THREE.Vector3(minX-off, minY, maxZ+off), new THREE.Vector3(minX-off, maxY, maxZ+off), (maxY-minY).toFixed(0));
// Depth (Z) at bottom left
dimLine(new THREE.Vector3(minX-off, minY-off, minZ), new THREE.Vector3(minX-off, minY-off, maxZ), (maxZ-minZ).toFixed(0));

/* ================= 6. ORBIT + PAN + PINCH CONTROLS ================= */
let theta=0.55, phi=1.18, radius=span*1.9;
const target = center.clone();
function updateCam(){
  camera.position.set(
    target.x + radius*Math.sin(phi)*Math.sin(theta),
    target.y + radius*Math.cos(phi),
    target.z + radius*Math.sin(phi)*Math.cos(theta)
  );
  camera.lookAt(target);
}
updateCam();

const cv = renderer.domElement;
cv.addEventListener('contextmenu', e => e.preventDefault());
const pointers = new Map();
let dragMode = null, px = 0, py = 0, moved = false, pinchDist = 0;

cv.addEventListener('pointerdown', e=>{
  pointers.set(e.pointerId, {x:e.clientX, y:e.clientY});
  cv.setPointerCapture(e.pointerId);
  if (pointers.size === 1) {
    dragMode = (e.button === 2 || e.shiftKey) ? 'pan' : 'orbit';
    px = e.clientX; py = e.clientY; moved = false;
  } else if (pointers.size === 2) {
    dragMode = 'pinch';
    const [a, b] = [...pointers.values()];
    pinchDist = Math.hypot(a.x - b.x, a.y - b.y);
    moved = true;
  }
});
cv.addEventListener('pointermove', e=>{
  if (!pointers.has(e.pointerId)) return;
  pointers.set(e.pointerId, {x:e.clientX, y:e.clientY});
  if (dragMode === 'pinch' && pointers.size === 2) {
    const [a, b] = [...pointers.values()];
    const d = Math.hypot(a.x - b.x, a.y - b.y);
    if (pinchDist > 0 && d > 0) {
      radius = Math.max(span*0.35, Math.min(span*6, radius * (pinchDist / d)));
      updateCam();
    }
    pinchDist = d;
    return;
  }
  if (!dragMode || pointers.size !== 1) return;
  const dx = e.clientX - px, dy = e.clientY - py;
  px = e.clientX; py = e.clientY;
  if (Math.abs(dx) + Math.abs(dy) > 3) moved = true;
  if (dragMode === 'orbit') {
    theta -= dx * 0.008;
    phi = Math.max(0.08, Math.min(Math.PI - 0.08, phi - dy * 0.008));
  } else if (dragMode === 'pan') {
    const scale = radius * 0.0014;
    const right = new THREE.Vector3().crossVectors(
      new THREE.Vector3().subVectors(target, camera.position).normalize(),
      new THREE.Vector3(0, 1, 0)
    ).normalize();
    const up = new THREE.Vector3().crossVectors(
      right,
      new THREE.Vector3().subVectors(target, camera.position).normalize()
    ).normalize();
    target.addScaledVector(right, -dx * scale).addScaledVector(up, dy * scale);
  }
  updateCam();
});
function endPointer(e){
  const wasSingle = pointers.size === 1 && dragMode === 'orbit';
  pointers.delete(e.pointerId);
  if (pointers.size === 0) {
    if (wasSingle && !moved) pick(e);
    dragMode = null; pinchDist = 0;
  }
}
cv.addEventListener('pointerup', endPointer);
cv.addEventListener('pointercancel', endPointer);
cv.addEventListener('wheel', e=>{
  e.preventDefault();
  radius = Math.max(span*0.35, Math.min(span*6, radius * (1 + Math.sign(e.deltaY)*0.12)));
  updateCam();
}, {passive:false});

/* ================= 7. SELECTION, HIDE & X-RAY ================= */
const ray = new THREE.Raycaster(), m2 = new THREE.Vector2();
let selected = null;
let xrayOn = false;
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

function applyMaterialState(mesh){
  const isSel = mesh === selected;
  mesh.material.emissive.setHex(isSel ? 0x1e40af : 0x000000);
  mesh.material.transparent = xrayOn && !isSel;
  mesh.material.opacity = (xrayOn && !isSel) ? 0.22 : 1.0;
  mesh.material.depthWrite = !(xrayOn && !isSel);
  mesh.userData.edgeMat.color.setHex(isSel ? 0x60a5fa : 0x1e2433);
  mesh.userData.edgeMat.opacity = isSel ? 1.0 : (xrayOn ? 0.35 : 0.55);
}
function refreshShowAllBtn(){
  const hiddenCount = meshes.filter(m => !m.visible).length;
  const btn = document.getElementById('showAll');
  btn.disabled = hiddenCount === 0;
  btn.textContent = hiddenCount ? `Show (${hiddenCount})` : 'Show all';
  updateLegendState();
}
function selectMesh(mesh){
  const prev = selected;
  selected = mesh;
  if (prev) applyMaterialState(prev);
  if (mesh) {
    applyMaterialState(mesh);
    const p = mesh.userData.p;
    const cutDim = (p.cut_l && p.cut_w && p.t)
      ? `${p.cut_l} × ${p.cut_w} × ${p.t} mm (L × W × T)`
      : `${p.w} × ${p.h} × ${p.d} mm (W × H × D)`;
    const eb = p.edge_banding && p.edge_banding !== '—' ? ` · Edge: ${esc(p.edge_banding)}` : '';
    const note = p.notes ? `<div class="meta">${esc(p.notes)}</div>` : '';
    document.getElementById('info').innerHTML =
      `<b>${esc(p.ref)} — ${esc(p.name)}</b><br>`+
      `<span class="dim">${esc(cutDim)}</span>`+
      `<div class="meta">Material: ${esc(p.mat)}${eb}</div>${note}`+
      `<div class="act"><button id="hideSel">Hide part</button><button id="clearSel">Deselect</button></div>`;
    document.getElementById('hideSel').onclick = () => {
      mesh.visible = false;
      selectMesh(null);
      refreshShowAllBtn();
    };
    document.getElementById('clearSel').onclick = () => selectMesh(null);
  } else {
    document.getElementById('info').innerHTML =
      '<span class="pick">Click a part to inspect dimensions, edge banding, and notes.</span>';
  }
  updateLegendState();
}
function pick(e){
  const r = cv.getBoundingClientRect();
  m2.x = ((e.clientX - r.left)/r.width)*2 - 1;
  m2.y = -((e.clientY - r.top)/r.height)*2 + 1;
  ray.setFromCamera(m2, camera);
  const visibleMeshes = meshes.filter(m => m.visible);
  const hit = ray.intersectObjects(visibleMeshes, false);
  selectMesh(hit.length ? hit[0].object : null);
}

/* ================= 8. UI & GROUPED LEGEND ================= */
document.getElementById('title').textContent = TITLE;
document.getElementById('overall').textContent =
  `${(maxX-minX).toFixed(0)} mm W × ${(maxY-minY).toFixed(0)} mm H × ${(maxZ-minZ).toFixed(0)} mm D`;
document.getElementById('partCount').textContent = `${PARTS.length} pcs`;

const viewBtns = ['vIso','vFront','vSide','vTop'];
function setView(id, t, p){
  theta = t; phi = p; radius = span*1.9; target.copy(center); updateCam();
  viewBtns.forEach(b => document.getElementById(b).classList.toggle('on', b === id));
}
document.getElementById('vIso').onclick   = () => setView('vIso', 0.55, 1.18);
document.getElementById('vFront').onclick = () => setView('vFront', 0, Math.PI/2);
document.getElementById('vSide').onclick  = () => setView('vSide', Math.PI/2, Math.PI/2);
document.getElementById('vTop').onclick   = () => setView('vTop', 0, 0.08);

const dbtn = document.getElementById('dims');
dbtn.onclick = () => { dimGroup.visible = !dimGroup.visible; dbtn.classList.toggle('on', dimGroup.visible); };

const xbtn = document.getElementById('xray');
xbtn.onclick = () => {
  xrayOn = !xrayOn;
  xbtn.classList.toggle('on', xrayOn);
  meshes.forEach(applyMaterialState);
};

document.getElementById('showAll').onclick = () => {
  meshes.forEach(m => { m.visible = true; });
  refreshShowAllBtn();
};

document.getElementById('explode').oninput = e => {
  const val = Number(e.target.value);
  document.getElementById('expVal').textContent = `${val}%`;
  const k = val / 100 * 0.9;
  meshes.forEach(mh => {
    const b = mh.userData.base;
    mh.position.set(b.x + (b.x-center.x)*k, b.y + (b.y-center.y)*k, b.z + (b.z-center.z)*k);
  });
};

// Group legend rows by Ref
const groups = new Map();
PARTS.forEach((p, i) => {
  if (!groups.has(p.ref)) groups.set(p.ref, {p, indices: []});
  groups.get(p.ref).indices.push(i);
});
const leg = document.getElementById('leglist');
const legRows = [];
groups.forEach(({p, indices}, ref) => {
  const it = document.createElement('div');
  it.className = 'it';
  const dimLabel = (p.cut_l && p.cut_w) ? `${p.cut_l}×${p.cut_w}` : `${p.w}×${p.h}`;
  const qtyBadge = indices.length > 1 ? ` ×${indices.length}` : '';
  it.innerHTML = `<span class="sw" style="background:#${colorOf(p).getHexString()}"></span>`+
    `<span class="nm">${esc(ref)} ${esc(p.name)}${qtyBadge}</span><span class="q">${esc(dimLabel)}</span>`;
  let cycle = 0;
  it.onclick = () => {
    const mh = meshes[indices[cycle % indices.length]];
    cycle++;
    mh.visible = true;
    selectMesh(mh);
    refreshShowAllBtn();
  };
  leg.appendChild(it);
  legRows.push({el: it, indices});
});
function updateLegendState(){
  legRows.forEach(({el, indices}) => {
    const anySel = selected && indices.includes(selected.userData.idx);
    const allHidden = indices.every(i => !meshes[i].visible);
    el.classList.toggle('active', Boolean(anySel));
    el.classList.toggle('dimmed', allHidden);
  });
}

document.getElementById('legToggle').onclick = () => {
  document.getElementById('legend').classList.toggle('open');
};

/* ================= 9. LOOP ================= */
addEventListener('resize', () => {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
});
(function loop(){ requestAnimationFrame(loop); renderer.render(scene, camera); })();
}
</script>
</body>
</html>
"""


def generate_viewer_html(project: dict[str, Any], parts: list[CutPart]) -> str:
    title = str(project.get("title", "Custom Furniture"))
    viewer_parts = []
    for p in parts:
        item: dict[str, Any] = {
            "ref": p.ref,
            "name": p.name,
            "x": p.x,
            "y": p.y,
            "z": p.z,
            "w": p.w,
            "h": p.h,
            "d": p.d,
            "cut_l": p.finished_l,
            "cut_w": p.finished_w,
            "t": p.thickness,
            "mat": p.mat,
            "edge_banding": p.edge_spec,
            "notes": p.notes,
        }
        if p.col:
            item["col"] = p.col
        viewer_parts.append(item)

    return (
        VIEWER_HTML_TEMPLATE
        .replace("__TITLE_ESC__", html.escape(title))
        .replace("__TITLE_JSON__", json.dumps(title, ensure_ascii=False))
        .replace("__PARTS_JSON__", json.dumps(viewer_parts, ensure_ascii=False, indent=2))
    )


def run_build(project: dict[str, Any], out_dir: Path | None) -> dict[str, Any]:
    parts = parse_parts(project)
    validation = validate_geometry(project, parts)
    deflections = compute_deflections(project)
    layouts = optimize_cuts(project, parts) if validation["ok"] else {}

    summary_md = generate_cutlist_markdown(project, parts, validation, deflections, layouts)
    report: dict[str, Any] = {
        "validation": validation,
        "deflections": deflections,
        "sheets": {
            bk: {
                "count": len(sheets),
                "waste_pct": round(
                    (1.0 - sum(s.used_area for s in sheets) / sum(s.total_area for s in sheets)) * 100.0, 2
                ),
            }
            for bk, sheets in layouts.items()
        },
        "edge_banding_net_m": round(sum(p.edge_length_mm for p in parts) / 1000.0, 2),
    }

    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "summary.md").write_text(summary_md, encoding="utf-8")
        (out_dir / "cutlist.csv").write_text(generate_cutlist_csv(parts), encoding="utf-8")
        (out_dir / "plans-2d.svg").write_text(generate_plans_2d_svg(project, parts), encoding="utf-8")
        if layouts:
            (out_dir / "cutting-diagrams.svg").write_text(
                generate_cutting_diagrams_svg(layouts), encoding="utf-8"
            )
        (out_dir / "model-3d.html").write_text(generate_viewer_html(project, parts), encoding="utf-8")
        (out_dir / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Woodworking deterministic engine (validate, pack, render).")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_build = sub.add_parser("build", help="Validate project JSON and generate all deliverables.")
    p_build.add_argument("project_json", type=Path, help="Path to project.json")
    p_build.add_argument("--out", "-o", type=Path, required=True, help="Output directory")
    p_build.add_argument("--strict", action="store_true", help="Exit non-zero if validation fails")

    p_val = sub.add_parser("validate", help="Validate geometry, collisions, and deflection only.")
    p_val.add_argument("project_json", type=Path, help="Path to project.json")

    p_def = sub.add_parser("deflection", help="Quick single-shelf deflection calculation.")
    p_def.add_argument("--span", type=float, required=True, help="Clear span in mm")
    p_def.add_argument("--depth", type=float, required=True, help="Shelf depth in mm")
    p_def.add_argument("--thickness", type=float, required=True, help="Shelf thickness in mm")
    p_def.add_argument("--load", type=float, required=True, help="Uniform load in kg")
    p_def.add_argument("--material", type=str, default="melamine", help="Material key (melamine, mdf, plywood, oak, ...)")

    args = parser.parse_args(argv)

    if args.cmd == "deflection":
        res = compute_deflections(
            {
                "shelf_checks": [
                    {
                        "ref": "Shelf",
                        "span": args.span,
                        "depth": args.depth,
                        "thickness": args.thickness,
                        "load_kg": args.load,
                        "material": args.material,
                    }
                ]
            }
        )[0]
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["status"] != "FAIL" else 1

    project = json.loads(args.project_json.read_text(encoding="utf-8"))
    if args.cmd == "validate":
        report = run_build(project, out_dir=None)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report["validation"]["ok"] else 1

    if args.cmd == "build":
        report = run_build(project, out_dir=args.out)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        if args.strict and not report["validation"]["ok"]:
            return 1
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
