"""Deterministic design QC rule engine (NKBA-style guidance, adapted to UK practice)."""

from __future__ import annotations

import math
from collections.abc import Iterable

from . import catalogue
from .layout import layers_conflict, rects_overlap, span_on_wall
from .models import KitchenDesign, PlacedItem, QCIssue, QCReport, Room, ServicePoint

# Guideline thresholds (mm).
TRIANGLE_LEG_MIN, TRIANGLE_LEG_MAX = 1200, 2700
TRIANGLE_TOTAL_MIN, TRIANGLE_TOTAL_MAX = 4000, 7900
AISLE_BLOCKER, AISLE_ONE_COOK, AISLE_TWO_COOKS = 900, 1000, 1200
HOB_LANDING_MIN = 300
SINK_LANDING_MAJOR, SINK_LANDING_MINOR = 600, 400
DISHWASHER_TO_SINK_MAX = 900

COUNTER_KINDS = {"base", "drawer", "corner_base"}
UNDER_COUNTER_CATEGORIES = {"dishwasher", "wine_cooler", "washing_machine"}


def _has(item: PlacedItem, *categories: str) -> bool:
    return any(catalogue.category_of(s) in categories for s in item.appliances)


def _find(items: Iterable[PlacedItem], *categories: str) -> list[PlacedItem]:
    return [i for i in items if _has(i, *categories)]


def _front_point(item: PlacedItem) -> tuple[float, float]:
    """Centre of the working front edge (island: its centre)."""
    if item.kind == "island" or item.wall is None:
        return item.cx, item.cy
    return {
        "S": (item.cx, item.y + item.d),
        "N": (item.cx, item.y),
        "E": (item.x + item.w, item.cy),
        "W": (item.x, item.cy),
    }[item.facing]


def _rect_distance(a: PlacedItem, b: PlacedItem) -> float:
    dx = max(b.x - (a.x + a.w), a.x - (b.x + b.w), 0)
    dy = max(b.y - (a.y + a.d), a.y - (b.y + b.d), 0)
    return math.hypot(dx, dy)


def _service_xy(room: Room, sp: ServicePoint) -> tuple[float, float]:
    return {
        "N": (sp.offset, 0),
        "S": (sp.offset, room.depth),
        "W": (0, sp.offset),
        "E": (room.width, sp.offset),
    }[sp.wall]


def _is_counter(item: PlacedItem) -> bool:
    if item.kind in COUNTER_KINDS:
        return True
    return (
        item.kind == "appliance"
        and bool(item.appliances)
        and all(catalogue.category_of(s) in UNDER_COUNTER_CATEGORIES for s in item.appliances)
    )


def _landing(item: PlacedItem, items: list[PlacedItem]) -> tuple[int, int]:
    """Contiguous worktop (mm) either side of `item` within its wall run."""
    if item.wall is None:
        return 0, 0
    run = sorted(
        (i for i in items if i.run_id == item.run_id and i.layer in ("base", "tall")),
        key=lambda i: span_on_wall(i, item.wall)[0],
    )
    idx = run.index(item)

    def walk(seq: list[PlacedItem], edge: int, forward: bool) -> int:
        total = 0
        for other in seq:
            lo, hi = span_on_wall(other, item.wall)
            if (forward and lo != edge) or (not forward and hi != edge) or not _is_counter(other):
                break
            total += hi - lo
            edge = hi if forward else lo
        return total

    lo, hi = span_on_wall(item, item.wall)
    before = walk(list(reversed(run[:idx])), lo, forward=False)
    after = walk(run[idx + 1 :], hi, forward=True)
    return before, after


def run_qc(design: KitchenDesign) -> QCReport:
    issues: list[QCIssue] = []
    room = design.room
    if room is None:
        return QCReport(
            score=0, issues=[QCIssue(rule="room", severity="blocker", message="No room defined.")]
        )
    items = design.items
    base_items = [i for i in items if i.layer in ("base", "tall")]

    def add(rule: str, severity: str, message: str, ids: Iterable[str] = (), suggestion: str = "") -> None:
        issues.append(
            QCIssue(rule=rule, severity=severity, message=message, item_ids=list(ids), suggestion=suggestion)
        )

    # --- Bounds & overlaps -------------------------------------------------
    for it in items:
        if it.x < 0 or it.y < 0 or it.x + it.w > room.width or it.y + it.d > room.depth:
            add("bounds", "blocker", f"{it.label} extends outside the room.", [it.id], "Move or shorten it.")
    for i, a in enumerate(items):
        for b in items[i + 1 :]:
            if layers_conflict(a.layer, b.layer) and rects_overlap(a, b):
                add(
                    "overlap",
                    "blocker",
                    f"{a.label} overlaps {b.label}.",
                    [a.id, b.id],
                    "Re-plan one of the runs.",
                )

    # --- Doors & windows ---------------------------------------------------
    for op in room.openings:
        on_wall = [i for i in items if i.wall == op.wall]
        for it in on_wall:
            lo, hi = span_on_wall(it, op.wall)
            if not (lo < op.offset + op.width and op.offset < hi):
                continue
            if op.type in ("door", "opening"):
                add(
                    "door_blocked",
                    "blocker",
                    f"{it.label} blocks {op.type} {op.id}.",
                    [it.id],
                    "Leave a gap for it.",
                )
            elif op.type == "window":
                if it.layer in ("wall", "tall"):
                    add("window_blocked", "blocker", f"{it.label} runs across window {op.id}.", [it.id])
                elif _has(it, "hob", "range_cooker"):
                    add(
                        "hob_under_window",
                        "warning",
                        f"The hob ({it.label}) is under window {op.id}: blinds/curtains are a fire risk and "
                        "extraction is hard.",
                        [it.id],
                        "Move the hob to a solid wall or the island; sinks work well under windows.",
                    )
                elif op.sill_height and op.sill_height < 950:
                    add(
                        "low_sill",
                        "warning",
                        f"Window {op.id} sill ({op.sill_height}mm) is below worktop height over {it.label}.",
                        [it.id],
                    )
        if op.type == "door" and op.swing == "in":
            # Swing zone: square of the door's width in front of the opening.
            sw = op.width
            zone = PlacedItem(
                id="_swing",
                kind="filler",
                label="door swing",
                layer="base",
                facing="N",
                height=0,
                **dict(zip(("x", "y", "w", "d"), _swing_rect(room, op.wall, op.offset, sw))),
            )
            for it in base_items:
                if rects_overlap(zone, it):
                    add(
                        "door_swing",
                        "warning",
                        f"Door {op.id} swings into {it.label}.",
                        [it.id],
                        "Keep the door swing clear, or re-hang the door to open outwards.",
                    )

    # --- Essentials ----------------------------------------------------------
    sinks = _find(items, "sink")
    hobs = _find(items, "hob", "range_cooker")
    fridges = _find(items, "fridge_freezer")
    if items:
        if not sinks:
            add(
                "missing_sink",
                "blocker",
                "No sink has been placed.",
                suggestion="Add a sink_base with a sink SKU.",
            )
        if not hobs:
            add("missing_hob", "blocker", "No hob or range cooker has been placed.")
        if not fridges:
            add("missing_fridge", "warning", "No fridge freezer has been placed.")
        if not _find(items, "dishwasher"):
            add("missing_dishwasher", "info", "No dishwasher in the layout.")

    # --- Extraction ----------------------------------------------------------
    extractor_skus = {s for i in items for s in i.appliances if catalogue.category_of(s) == "extractor"}
    extractor_skus |= {a.sku for a in design.appliances if catalogue.category_of(a.sku) == "extractor"}
    for hob in hobs:
        venting = any(
            "integrated extraction" in catalogue.get_appliance(s)["features"] for s in hob.appliances
        )
        if venting:
            continue
        if hob.wall:
            hlo, hhi = span_on_wall(hob, hob.wall)
            above = [
                i
                for i in items
                if i.wall == hob.wall
                and i.kind == "extractor"
                and span_on_wall(i, hob.wall)[0] < hhi
                and hlo < span_on_wall(i, hob.wall)[1]
            ]
            if not above:
                add(
                    "no_extractor",
                    "warning",
                    f"No extractor above {hob.label}.",
                    [hob.id],
                    "Add an 'extractor' unit in the wall-level run above the hob.",
                )
        elif not any(
            catalogue.get_appliance(s)["installation"] in ("island", "ceiling") for s in extractor_skus
        ):
            add(
                "no_extractor",
                "warning",
                "Island hob has no island/ceiling extractor or venting hob.",
                [hob.id],
            )

    # --- Work triangle -------------------------------------------------------
    triangle = None
    triangle_len = None
    if sinks and hobs and fridges:
        pts = [_front_point(sinks[0]), _front_point(hobs[0]), _front_point(fridges[0])]
        names = ["sink", "hob", "fridge"]
        legs = [math.dist(pts[i], pts[(i + 1) % 3]) for i in range(3)]
        triangle, triangle_len = pts, sum(legs)
        for i, leg in enumerate(legs):
            pair = f"{names[i]} to {names[(i + 1) % 3]}"
            if leg < TRIANGLE_LEG_MIN:
                add(
                    "triangle_leg",
                    "warning",
                    f"Work triangle leg {pair} is only {leg:.0f}mm (min {TRIANGLE_LEG_MIN}).",
                    suggestion="Spread the work centres out a little.",
                )
            elif leg > TRIANGLE_LEG_MAX:
                add(
                    "triangle_leg",
                    "warning",
                    f"Work triangle leg {pair} is {leg:.0f}mm (max {TRIANGLE_LEG_MAX}).",
                    suggestion="Bring these work centres closer together.",
                )
        if triangle_len > TRIANGLE_TOTAL_MAX:
            add(
                "triangle_total",
                "warning",
                f"Work triangle totals {triangle_len:.0f}mm (max {TRIANGLE_TOTAL_MAX}).",
            )
        elif triangle_len < TRIANGLE_TOTAL_MIN:
            add("triangle_total", "info", f"Work triangle totals {triangle_len:.0f}mm; it may feel cramped.")

    # --- Aisles ----------------------------------------------------------------
    cooks = design.brief.cooks if design.brief else 1
    want = AISLE_TWO_COOKS if cooks >= 2 else AISLE_ONE_COOK
    gaps: dict[tuple[str, str], tuple[float, list[str]]] = {}
    for i, a in enumerate(base_items):
        for b in base_items[i + 1 :]:
            if a.run_id == b.run_id:
                continue
            if a.wall and b.wall and ({a.wall, b.wall} not in ({"N", "S"}, {"E", "W"})):
                continue  # perpendicular runs meet in a corner; that's not a walkway
            x_overlap = a.x < b.x + b.w and b.x < a.x + a.w
            y_overlap = a.y < b.y + b.d and b.y < a.y + a.d
            if x_overlap and not y_overlap:
                gap = max(b.y - (a.y + a.d), a.y - (b.y + b.d))
            elif y_overlap and not x_overlap:
                gap = max(b.x - (a.x + a.w), a.x - (b.x + b.w))
            else:
                continue
            if gap <= 0:
                continue
            key = tuple(sorted((a.run_id or a.id, b.run_id or b.id)))
            if key not in gaps or gap < gaps[key][0]:
                gaps[key] = (gap, [a.id, b.id])
    for (ra, rb), (gap, ids) in gaps.items():
        if gap < AISLE_BLOCKER:
            add(
                "aisle",
                "blocker",
                f"Only {gap:.0f}mm between {ra} and {rb} (min {AISLE_BLOCKER}mm walkway).",
                ids,
                "Shrink or move the island, or use shallower units.",
            )
        elif gap < want:
            add(
                "aisle",
                "warning",
                f"{gap:.0f}mm between {ra} and {rb}; {want}mm recommended for {cooks} cook(s).",
                ids,
            )

    for isl in (i for i in base_items if i.kind == "island"):
        for side, gap in (
            ("north", isl.y),
            ("south", room.depth - isl.y - isl.d),
            ("west", isl.x),
            ("east", room.width - isl.x - isl.w),
        ):
            if gap < AISLE_BLOCKER:
                add(
                    "island_clearance",
                    "blocker",
                    f"Island is only {gap}mm from the {side} wall (min {AISLE_BLOCKER}mm).",
                    [isl.id],
                )
            elif gap < AISLE_ONE_COOK:
                add(
                    "island_clearance",
                    "warning",
                    f"Island is {gap}mm from the {side} wall; {AISLE_ONE_COOK}mm+ is more comfortable.",
                    [isl.id],
                )

    # --- Landing space ---------------------------------------------------------
    for hob in hobs:
        if hob.wall is None:
            spare = (max(hob.w, hob.d) - max(catalogue.get_appliance(s)["width"] for s in hob.appliances)) / 2
            if spare < HOB_LANDING_MIN:
                add("hob_landing", "warning", f"Island hob has only {spare:.0f}mm either side.", [hob.id])
            continue
        left, right = _landing(hob, items)
        if min(left, right) < HOB_LANDING_MIN:
            add(
                "hob_landing",
                "warning",
                f"{hob.label} has {left}mm / {right}mm of worktop either side (min {HOB_LANDING_MIN}mm each).",
                [hob.id],
                "Add a base or drawer unit beside the hob; avoid putting it next to a tall unit or wall.",
            )
    for sink in sinks:
        if sink.wall is None:
            continue
        left, right = _landing(sink, items)
        if max(left, right) < SINK_LANDING_MAJOR or min(left, right) < SINK_LANDING_MINOR:
            add(
                "sink_landing",
                "warning",
                f"{sink.label} has {left}mm / {right}mm of worktop either side "
                f"(want {SINK_LANDING_MAJOR}mm one side, {SINK_LANDING_MINOR}mm the other).",
                [sink.id],
            )

    # --- Adjacencies -------------------------------------------------------------
    for dw in _find(items, "dishwasher"):
        if sinks and min(_rect_distance(dw, s) for s in sinks) > DISHWASHER_TO_SINK_MAX:
            add(
                "dishwasher_sink",
                "warning",
                f"Dishwasher {dw.id} is more than {DISHWASHER_TO_SINK_MAX}mm from the sink.",
                [dw.id],
                "Put the dishwasher directly next to the sink unit.",
            )
        for other in items:
            if (
                other.wall
                and dw.wall
                and other.wall != dw.wall
                and other.layer != "wall"
                and _rect_distance(dw, other) == 0
            ):
                add(
                    "corner_clash",
                    "warning",
                    f"Dishwasher {dw.id} sits in the corner against {other.label}; its door will clash.",
                    [dw.id, other.id],
                    "Move it at least one unit away from the corner.",
                )
    for fr in fridges:
        for hot in hobs + _find(items, "oven"):
            if fr.id != hot.id and _rect_distance(fr, hot) == 0:
                add(
                    "fridge_heat",
                    "warning",
                    f"Fridge ({fr.label}) is directly next to {hot.label}.",
                    [fr.id, hot.id],
                    "Separate them with at least a narrow unit or filler.",
                )

    # --- Services ----------------------------------------------------------------
    svc = room.services
    if svc.water and sinks:
        d = math.dist(_front_point(sinks[0]), _service_xy(room, svc.water))
        if d > 3000:
            add(
                "water_run",
                "info",
                f"Sink is ~{d / 1000:.1f}m from the water/waste point; expect extra plumbing cost.",
                [sinks[0].id],
            )
    gas_hobs = [
        h
        for h in hobs
        if any(catalogue.get_appliance(s).get("fuel") in ("gas", "dual") for s in h.appliances)
    ]
    if gas_hobs and not svc.gas:
        add(
            "gas_supply",
            "warning",
            "A gas appliance is specified but the room has no gas supply recorded.",
            [h.id for h in gas_hobs],
            "Switch to induction or budget for a new gas run.",
        )

    # --- Budget -------------------------------------------------------------------
    if design.quote and design.brief and design.brief.budget_gbp:
        over = design.quote.total - design.brief.budget_gbp
        if over > 0:
            add(
                "budget",
                "warning",
                f"Quote is £{over:,.0f} over the £{design.brief.budget_gbp:,} budget.",
                suggestion="Ask the pricing expert for savings swaps.",
            )

    penalty = {"blocker": 25, "warning": 7, "info": 2}
    score = max(0, 100 - sum(penalty[i.severity] for i in issues))
    return QCReport(score=score, issues=issues, work_triangle=triangle, work_triangle_mm=triangle_len)


def _swing_rect(room: Room, wall: str, offset: int, width: int) -> tuple[int, int, int, int]:
    if wall == "N":
        return offset, 0, width, width
    if wall == "S":
        return offset, room.depth - width, width, width
    if wall == "W":
        return 0, offset, width, width
    return room.width - width, offset, width, width
