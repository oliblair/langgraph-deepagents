"""Deterministic layout operations.

The LLM decides *what* goes on which wall and in what order; these functions work
out coordinates and reject anything physically impossible (out of the room, overlapping,
blocking a door, tall/wall units across a window).
"""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, Field

from . import catalogue
from .models import (
    DEFAULT_DEPTH,
    DEFAULT_HEIGHT,
    Facing,
    KitchenDesign,
    PlacedItem,
    Room,
    UnitKind,
    Wall,
    layer_for,
)


class LayoutError(ValueError):
    pass


class UnitSpec(BaseModel):
    """One unit in a wall run, listed in order from the start of the wall."""

    kind: UnitKind | Literal["gap"] = Field(
        description="Unit type. Use 'gap' to leave empty wall space (e.g. beside a door or above a tall unit)."
    )
    width: int | None = Field(
        None, description="Width along the wall in mm. Optional when the unit houses an appliance SKU."
    )
    appliances: list[str] = Field(
        default_factory=list,
        description="Catalogue SKUs housed in or mounted on this unit (sink, hob, oven...)",
    )
    label: str | None = None


FACING_FOR_WALL: dict[Wall, Facing] = {"N": "S", "S": "N", "W": "E", "E": "W"}
STANDARD_WIDTHS = (150, 300, 400, 450, 500, 600, 800, 900, 1000, 1200)


def _default_width(spec: UnitSpec) -> int:
    if spec.width:
        return spec.width
    skus = [catalogue.get_appliance(s) for s in spec.appliances]
    widths = [a["width"] for a in skus if a and a["width"]]
    if not widths:
        raise LayoutError(f"Unit '{spec.kind}' needs a width (or an appliance SKU to take the width from).")
    w = max(widths)
    # Integrated appliances go into standard carcass widths.
    return next((s for s in STANDARD_WIDTHS if s >= w), int(math.ceil(w / 10) * 10))


def _label(spec: UnitSpec, width: int) -> str:
    if spec.label:
        return spec.label
    names = [
        catalogue.get_appliance(s)["category"].replace("_", " ")
        for s in spec.appliances
        if catalogue.get_appliance(s)
    ]
    base = spec.kind.replace("_", " ")
    return f"{base} {width}" + (f" ({', '.join(names)})" if names else "")


def wall_rect(room: Room, wall: Wall, offset: int, width: int, depth: int) -> tuple[int, int, int, int]:
    """Footprint (x, y, w, d) of a unit of `width` x `depth` against `wall` at `offset`."""
    if wall == "N":
        return offset, 0, width, depth
    if wall == "S":
        return offset, room.depth - depth, width, depth
    if wall == "W":
        return 0, offset, depth, width
    return room.width - depth, offset, depth, width


def span_on_wall(item: PlacedItem, wall: Wall) -> tuple[int, int]:
    """Extent of the item projected onto the given wall's axis."""
    if wall in ("N", "S"):
        return item.x, item.x + item.w
    return item.y, item.y + item.d


def layers_conflict(a: str, b: str) -> bool:
    if a == "tall" or b == "tall":
        return True
    return a == b


def rects_overlap(a: PlacedItem, b: PlacedItem) -> bool:
    return a.x < b.x + b.w and b.x < a.x + a.w and a.y < b.y + b.d and b.y < a.y + a.d


def _check_new_items(design: KitchenDesign, new: list[PlacedItem], existing: list[PlacedItem]) -> list[str]:
    room = design.room
    assert room is not None
    problems: list[str] = []
    for it in new:
        if it.x < 0 or it.y < 0 or it.x + it.w > room.width or it.y + it.d > room.depth:
            problems.append(f"{it.id} ({it.label}) extends outside the room.")
        for other in existing:
            if layers_conflict(it.layer, other.layer) and rects_overlap(it, other):
                problems.append(f"{it.id} ({it.label}) overlaps existing {other.id} ({other.label}).")
        if it.wall:
            lo, hi = span_on_wall(it, it.wall)
            for op in room.openings:
                if op.wall != it.wall:
                    continue
                if lo < op.offset + op.width and op.offset < hi:
                    if op.type in ("door", "opening"):
                        problems.append(
                            f"{it.id} ({it.label}) blocks {op.type} {op.id} (spans {op.offset}-{op.offset + op.width}mm "
                            f"on wall {op.wall}). Use a 'gap' unit to skip it."
                        )
                    elif op.type == "window" and it.layer in ("wall", "tall"):
                        problems.append(
                            f"{it.id} ({it.label}) is a {it.layer} unit across window {op.id} "
                            f"({op.offset}-{op.offset + op.width}mm on wall {op.wall})."
                        )
    return problems


def place_run(
    design: KitchenDesign,
    wall: Wall,
    level: Literal["base", "wall"],
    units: list[UnitSpec],
    start_offset: int = 0,
) -> KitchenDesign:
    """Replace everything on `wall` at `level` with `units`, packed from `start_offset`."""
    room = design.room
    if room is None:
        raise LayoutError("Set the room dimensions before placing units.")
    replaced_layers = {"base", "tall"} if level == "base" else {"wall"}
    keep = [i for i in design.items if not (i.wall == wall and i.layer in replaced_layers)]

    prefix = f"{wall}{'b' if level == 'base' else 'w'}"
    offset = start_offset
    new: list[PlacedItem] = []
    for spec in units:
        for sku in spec.appliances:
            if not catalogue.get_appliance(sku):
                raise LayoutError(f"Unknown appliance SKU '{sku}'. Use search_appliances to find valid SKUs.")
        width = _default_width(spec) if spec.kind != "gap" else (spec.width or 0)
        if spec.kind == "gap":
            offset += width
            continue
        lay = layer_for(spec.kind)
        if level == "wall" and lay != "wall":
            raise LayoutError(f"'{spec.kind}' is not a wall-level unit; place it in the base-level run.")
        if level == "base" and lay == "wall":
            raise LayoutError(f"'{spec.kind}' is a wall-level unit; place it in a level='wall' run.")
        depth = DEFAULT_DEPTH[spec.kind]
        if spec.kind == "appliance":
            depth = max([depth] + [catalogue.get_appliance(s)["depth"] for s in spec.appliances])
        x, y, w, d = wall_rect(room, wall, offset, width, depth)
        new.append(
            PlacedItem(
                id=f"{prefix}{len(new) + 1}",
                kind=spec.kind,
                label=_label(spec, width),
                layer=lay,
                x=x,
                y=y,
                w=w,
                d=d,
                height=DEFAULT_HEIGHT[spec.kind],
                facing=FACING_FOR_WALL[wall],
                wall=wall,
                run_id=f"{wall}-{level}",
                appliances=list(spec.appliances),
            )
        )
        offset += width
    if offset > room.wall_length(wall):
        raise LayoutError(
            f"Run on wall {wall} needs {offset}mm but the wall is only {room.wall_length(wall)}mm long."
        )
    problems = _check_new_items(design, new, keep)
    if problems:
        raise LayoutError("Cannot place run:\n- " + "\n- ".join(problems))
    return design.model_copy(update={"items": keep + new, "qc": None, "quote": None})


def place_island(
    design: KitchenDesign,
    x: int,
    y: int,
    length: int,
    depth: int = 900,
    orientation: Literal["EW", "NS"] = "EW",
    working_side_faces: Facing = "N",
    appliances: list[str] | None = None,
) -> KitchenDesign:
    """Place (or replace) the island. x/y is its top-left corner; depth includes any seating overhang."""
    if design.room is None:
        raise LayoutError("Set the room dimensions before placing an island.")
    for sku in appliances or []:
        if not catalogue.get_appliance(sku):
            raise LayoutError(f"Unknown appliance SKU '{sku}'.")
    w, d = (length, depth) if orientation == "EW" else (depth, length)
    island = PlacedItem(
        id="I1",
        kind="island",
        label=f"Island {length}x{depth}",
        layer="base",
        x=x,
        y=y,
        w=w,
        d=d,
        height=DEFAULT_HEIGHT["island"],
        facing=working_side_faces,
        wall=None,
        run_id="island",
        appliances=list(appliances or []),
    )
    keep = [i for i in design.items if i.kind != "island"]
    problems = _check_new_items(design, [island], keep)
    if problems:
        raise LayoutError("Cannot place island:\n- " + "\n- ".join(problems))
    return design.model_copy(update={"items": keep + [island], "qc": None, "quote": None})


def remove_items(design: KitchenDesign, ids: list[str]) -> KitchenDesign:
    missing = set(ids) - {i.id for i in design.items}
    if missing:
        raise LayoutError(f"No such items: {', '.join(sorted(missing))}")
    return design.model_copy(
        update={"items": [i for i in design.items if i.id not in ids], "qc": None, "quote": None}
    )


def describe(design: KitchenDesign) -> str:
    """Compact text rendering of the design for the LLM."""
    lines: list[str] = [f"Design v{design.version}"]
    r = design.room
    if r is None:
        return "No room defined yet."
    lines.append(f"Room: {r.width}mm (E-W) x {r.depth}mm (N-S), ceiling {r.height}mm.")
    for op in r.openings:
        extra = f", sill {op.sill_height}mm" if op.type == "window" else ""
        lines.append(f"  {op.type} {op.id}: wall {op.wall}, {op.offset}-{op.offset + op.width}mm{extra}")
    s = r.services
    if s.water:
        lines.append(f"  water: wall {s.water.wall} @ {s.water.offset}mm")
    if s.gas:
        lines.append(f"  gas: wall {s.gas.wall} @ {s.gas.offset}mm")
    if s.extraction_wall:
        lines.append(f"  external wall for ducting: {s.extraction_wall}")
    if design.brief:
        b = design.brief
        lines.append(
            f"Brief: {b.layout_type}, style '{b.style}', budget £{b.budget_gbp or '?'}, cooks {b.cooks}; "
            f"must-haves: {', '.join(b.must_haves) or '-'}"
        )
    if design.appliances:
        lines.append("Selected appliances: " + ", ".join(f"{a.sku} ({a.role})" for a in design.appliances))
    if design.items:
        lines.append("Items (id: label [layer] wall span / footprint):")
        for it in sorted(design.items, key=lambda i: (i.run_id or "", i.id)):
            where = (
                f"wall {it.wall} {span_on_wall(it, it.wall)[0]}-{span_on_wall(it, it.wall)[1]}mm"
                if it.wall
                else f"x={it.x} y={it.y} {it.w}x{it.d}"
            )
            skus = f" skus={it.appliances}" if it.appliances else ""
            lines.append(f"  {it.id}: {it.label} [{it.layer}] {where}{skus}")
    else:
        lines.append("No items placed yet.")
    if design.qc:
        lines.append(
            f"QC score {design.qc.score}: {len(design.qc.blockers)} blockers, {len(design.qc.issues)} issues"
        )
    if design.quote:
        lines.append(f"Quote ({design.quote.tier}): £{design.quote.total:,.0f} inc VAT")
    return "\n".join(lines)
