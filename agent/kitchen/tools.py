"""LangChain tools that read and mutate the shared kitchen design.

Each mutating tool validates via the deterministic domain modules and returns a
`Command` that updates only the design fields it changed (see `state.merge_design`).
Errors are returned to the model as plain text so it can correct itself.
"""

from __future__ import annotations

import json
from typing import Literal

from langchain.tools import ToolRuntime, tool
from langchain_core.messages import ToolMessage
from langgraph.types import Command, interrupt
from pydantic import ValidationError

from . import catalogue, layout, pricing
from .layout import LayoutError, UnitSpec
from .models import Brief, Facing, KitchenDesign, Opening, Room, SelectedAppliance, Services, Wall
from .pricing import PricingError
from .qc import run_qc as _run_qc


def _load(runtime: ToolRuntime) -> KitchenDesign:
    return KitchenDesign.model_validate(runtime.state.get("design") or {})


def _commit(runtime: ToolRuntime, design: KitchenDesign, fields: set[str], message: str) -> Command:
    update = design.model_dump(mode="json", include=fields)
    return Command(
        update={
            "design": update,
            "messages": [ToolMessage(message, tool_call_id=runtime.tool_call_id)],
        }
    )


# --- shared -----------------------------------------------------------------


@tool
def get_design(runtime: ToolRuntime) -> str:
    """Get a text summary of the current kitchen design: room, brief, appliances, placed items, QC and quote."""
    return layout.describe(_load(runtime))


# --- orchestrator -------------------------------------------------------------


@tool
def set_room(
    width: int,
    depth: int,
    runtime: ToolRuntime,
    height: int = 2400,
    openings: list[Opening] | None = None,
    services: Services | None = None,
) -> Command | str:
    """Define the room shell (all mm). width = east-west interior size, depth = north-south.

    Walls are N (top), E (right), S (bottom), W (left) on the plan. Opening/service offsets are measured
    along the wall from its start: from the west end for N/S walls, from the north end for E/W walls.
    Replacing the room clears any placed items.
    """
    try:
        room = Room(
            width=width, depth=depth, height=height, openings=openings or [], services=services or Services()
        )
    except ValidationError as e:
        return f"Error: {e}"
    for op in room.openings:
        if op.offset < 0 or op.offset + op.width > room.wall_length(op.wall):
            return (
                f"Error: opening {op.id} does not fit on wall {op.wall} ({room.wall_length(op.wall)}mm long)."
            )
    design = _load(runtime).model_copy(update={"room": room, "items": [], "qc": None, "quote": None})
    return _commit(runtime, design, {"room", "items", "qc", "quote"}, f"Room set.\n{layout.describe(design)}")


@tool
def present_for_approval(title: str, summary: str, options: list[str]) -> str:
    """Pause and ask the user to approve something (e.g. the finished design and quote).

    The UI shows an approval card with the options. Returns the user's choice and any comment.
    """
    answer = interrupt({"type": "approval", "title": title, "summary": summary, "options": options})
    if isinstance(answer, dict):
        choice = answer.get("choice", "")
        comment = answer.get("comment", "")
        return f"User chose: {choice}" + (f"\nComment: {comment}" if comment else "")
    return f"User responded: {answer}"


# --- design planner -------------------------------------------------------------


@tool
def update_brief(brief: Brief, runtime: ToolRuntime) -> Command | str:
    """Create or update the design brief. Only the fields you provide are changed."""
    design = _load(runtime)
    current = design.brief or Brief()
    merged = Brief.model_validate({**current.model_dump(), **brief.model_dump(exclude_unset=True)})
    design = design.model_copy(update={"brief": merged})
    return _commit(
        runtime,
        design,
        {"brief"},
        "Brief updated:\n" + merged.model_dump_json(indent=1, exclude_defaults=True),
    )


@tool
def list_finishes() -> str:
    """List the available door ranges and worktop materials with their price tier."""
    pb = catalogue.prices()
    doors = [f"- {k} ({v['tier']}): {v['description']}" for k, v in pb["door_ranges"].items()]
    tops = [f"- {k} ({v['tier']}, £{v['per_m2']}/m²): {v['description']}" for k, v in pb["worktops"].items()]
    return "Door ranges:\n" + "\n".join(doors) + "\nWorktops:\n" + "\n".join(tops)


# --- appliance expert -------------------------------------------------------------


@tool
def search_appliances(
    category: Literal[
        "hob",
        "oven",
        "microwave",
        "range_cooker",
        "extractor",
        "fridge_freezer",
        "dishwasher",
        "sink",
        "tap",
        "wine_cooler",
        "washing_machine",
    ]
    | None = None,
    tier: Literal["value", "mid", "premium"] | None = None,
    fuel: Literal["gas", "electric"] | None = None,
    max_width: int | None = None,
    max_price: int | None = None,
    query: str | None = None,
) -> str:
    """Search the appliance catalogue. Returns one line per match: sku | name | tier | WxDxH mm | £ | notes."""
    results = catalogue.search_appliances(category, tier, fuel, max_width, max_price, query)
    if not results:
        return "No matches. Try relaxing the filters."
    return "\n".join(
        f"{a['sku']} | {a['brand']} {a['name']} | {a['tier']} | {a['width']}x{a['depth']}x{a['height']} | "
        f"£{a['price_gbp']} | {a['installation']}; needs {', '.join(a['requires']) or '-'}; {', '.join(a['features'])}"
        for a in results
    )


@tool
def get_appliance(sku: str) -> str:
    """Get full catalogue details for one appliance SKU."""
    a = catalogue.get_appliance(sku)
    return json.dumps(a, indent=1) if a else f"Error: unknown SKU '{sku}'."


@tool
def select_appliances(selections: list[SelectedAppliance], runtime: ToolRuntime) -> Command | str:
    """Set the kitchen's appliance schedule (replaces the previous selection). Include sink and tap too."""
    unknown = [s.sku for s in selections if not catalogue.get_appliance(s.sku)]
    if unknown:
        return f"Error: unknown SKUs {unknown}. Use search_appliances."
    design = _load(runtime).model_copy(update={"appliances": selections, "quote": None})
    total = sum(catalogue.get_appliance(s.sku)["price_gbp"] for s in selections)
    return _commit(
        runtime, design, {"appliances", "quote"}, f"{len(selections)} appliances selected, £{total:,} total."
    )


# --- layout designer -------------------------------------------------------------


@tool
def place_run(
    wall: Wall,
    level: Literal["base", "wall"],
    units: list[UnitSpec],
    runtime: ToolRuntime,
    start_offset: int = 0,
) -> Command | str:
    """Lay out one wall at one level, replacing whatever was there at that level.

    Units are listed in order from the start of the wall (west end for N/S, north end for E/W) and packed
    edge to edge from `start_offset`. Use kind='gap' to skip space (doors, corners already filled by the
    perpendicular run, space above tall units). level='base' takes base, drawer, sink_base, corner_base,
    hob_base, appliance, tall, tall_housing, filler; level='wall' takes wall and extractor units.
    Put appliance SKUs on the unit that houses them, e.g. {kind:'hob_base', width:800,
    appliances:[hob_sku, built_under_oven_sku]}, {kind:'sink_base', width:800, appliances:[sink_sku]},
    {kind:'appliance', appliances:[dishwasher_sku]}, {kind:'tall_housing', width:600, appliances:[fridge_sku]}.
    """
    design = _load(runtime)
    try:
        design = layout.place_run(design, wall, level, units, start_offset)
    except LayoutError as e:
        return f"Error: {e}"
    placed = [i for i in design.items if i.wall == wall and (i.layer == "wall") == (level == "wall")]
    summary = ", ".join(f"{i.id} {i.label}" for i in placed)
    return _commit(runtime, design, {"items", "qc", "quote"}, f"Placed on wall {wall} ({level}): {summary}")


@tool
def place_island(
    x: int,
    y: int,
    length: int,
    runtime: ToolRuntime,
    depth: int = 900,
    orientation: Literal["EW", "NS"] = "EW",
    working_side_faces: Facing = "N",
    appliances: list[str] | None = None,
) -> Command | str:
    """Place or replace the island. (x, y) is its top-left corner in mm; depth includes any seating overhang.

    Leave at least 1000mm (1200mm for two cooks) between the island and facing runs or walls.
    `appliances` are SKUs set into the island (e.g. a hob or prep sink).
    """
    design = _load(runtime)
    try:
        design = layout.place_island(design, x, y, length, depth, orientation, working_side_faces, appliances)
    except LayoutError as e:
        return f"Error: {e}"
    return _commit(
        runtime, design, {"items", "qc", "quote"}, f"Island placed at x={x}, y={y}, {length}x{depth}."
    )


@tool
def remove_items(ids: list[str], runtime: ToolRuntime) -> Command | str:
    """Remove placed items by id."""
    try:
        design = layout.remove_items(_load(runtime), ids)
    except LayoutError as e:
        return f"Error: {e}"
    return _commit(runtime, design, {"items", "qc", "quote"}, f"Removed {', '.join(ids)}.")


# --- QC ----------------------------------------------------------------------------


@tool
def run_qc(runtime: ToolRuntime) -> Command:
    """Run the deterministic design checks (clearances, work triangle, landing space, doors/windows,
    extraction, services, budget) and save the report to the design."""
    design = _load(runtime)
    report = _run_qc(design)
    design = design.model_copy(update={"qc": report})
    lines = [f"QC score {report.score}/100"]
    if report.work_triangle_mm:
        lines.append(f"Work triangle: {report.work_triangle_mm:.0f}mm")
    for i in report.issues:
        ids = f" [{', '.join(i.item_ids)}]" if i.item_ids else ""
        hint = f" -> {i.suggestion}" if i.suggestion else ""
        lines.append(f"- {i.severity.upper()} {i.rule}{ids}: {i.message}{hint}")
    if not report.issues:
        lines.append("No issues found.")
    return _commit(runtime, design, {"qc"}, "\n".join(lines))


# --- pricing -----------------------------------------------------------------------


@tool
def price_quote(
    runtime: ToolRuntime,
    tier: Literal["good", "better", "best"] | None = None,
    door_range: str | None = None,
    worktop: str | None = None,
    include_removal: bool = True,
) -> Command | str:
    """Price the current design and save it as the quote. Choose a tier preset, or a specific door range and
    worktop (see list_finishes). Defaults to the brief's finishes, else the 'better' tier."""
    design = _load(runtime)
    try:
        quote = pricing.build_quote(design, door_range, worktop, include_removal, tier)
    except PricingError as e:
        return f"Error: {e}"
    design = design.model_copy(update={"quote": quote})
    by_cat: dict[str, float] = {}
    for line in quote.lines:
        by_cat[line.category] = by_cat.get(line.category, 0) + line.total
    breakdown = ", ".join(f"{k} £{v:,.0f}" for k, v in by_cat.items())
    msg = (
        f"Quote saved ({quote.tier}: {quote.door_range} doors, {quote.worktop} worktops). {breakdown}. "
        f"Subtotal £{quote.subtotal:,.0f} + VAT £{quote.vat:,.0f} = £{quote.total:,.0f}. {' '.join(quote.notes)}"
    )
    return _commit(runtime, design, {"quote"}, msg)


@tool
def compare_tiers(runtime: ToolRuntime) -> str:
    """Price the current layout under the good / better / best finish presets without saving anything."""
    design = _load(runtime)
    try:
        totals = pricing.compare_tiers(design)
    except PricingError as e:
        return f"Error: {e}"
    tiers = catalogue.prices()["tiers"]
    return "\n".join(
        f"{t}: £{v:,.0f} inc VAT ({tiers[t]['door_range']} + {tiers[t]['worktop']})"
        for t, v in totals.items()
    )
