"""Bill of materials and quote calculation from the mock price book."""

from __future__ import annotations

from collections import Counter

from . import catalogue
from .models import KitchenDesign, PlacedItem, Quote, QuoteLine
from .qc import _is_counter

TIER_NAMES = ("good", "better", "best")


class PricingError(ValueError):
    pass


def _worktop_mm2(items: list[PlacedItem], depth: int) -> tuple[float, float]:
    """(area m², run length m) of worktop over counter-height units, including the island."""
    area = 0.0
    length = 0.0
    for it in items:
        if it.kind == "island":
            area += it.w * it.d
            length += max(it.w, it.d)
        elif it.layer == "base" and (_is_counter(it) or it.kind in ("sink_base", "hob_base")):
            area += it.run_width * depth
            length += it.run_width
    return area / 1e6, length / 1000


def build_quote(
    design: KitchenDesign,
    door_range: str | None = None,
    worktop: str | None = None,
    include_removal: bool = True,
    tier: str | None = None,
) -> Quote:
    pb = catalogue.prices()
    if tier:
        if tier not in pb["tiers"]:
            raise PricingError(f"Unknown tier '{tier}'. Use one of {', '.join(TIER_NAMES)}.")
        door_range = door_range or pb["tiers"][tier]["door_range"]
        worktop = worktop or pb["tiers"][tier]["worktop"]
    brief = design.brief
    door_range = door_range or (brief.door_range if brief else None) or pb["tiers"]["better"]["door_range"]
    worktop = worktop or (brief.worktop if brief else None) or pb["tiers"]["better"]["worktop"]
    if door_range not in pb["door_ranges"]:
        raise PricingError(f"Unknown door range '{door_range}'. Options: {', '.join(pb['door_ranges'])}.")
    if worktop not in pb["worktops"]:
        raise PricingError(f"Unknown worktop '{worktop}'. Options: {', '.join(pb['worktops'])}.")
    if not design.items:
        raise PricingError("Nothing has been placed yet; there is nothing to price.")

    mult = pb["door_ranges"][door_range]["multiplier"]
    lines: list[QuoteLine] = []

    # Cabinets, grouped by kind and width.
    groups: Counter[tuple[str, int]] = Counter()
    for it in design.items:
        if it.kind == "extractor":
            continue
        groups[(it.kind, max(it.w, it.d) if it.kind == "island" else it.run_width)] += 1
    for (kind, width), qty in sorted(groups.items()):
        u = pb["units"][kind]
        unit_price = round((u["fixed"] + u["per_mm"] * width) * mult, 2)
        lines.append(
            QuoteLine(
                category="cabinets",
                description=f"{u['label']} {width}mm ({door_range})",
                qty=qty,
                unit_price=unit_price,
                total=round(unit_price * qty, 2),
            )
        )

    # Worktops.
    area, run_m = _worktop_mm2(design.items, pb["worktop_depth"])
    rate = pb["worktops"][worktop]["per_m2"]
    if area:
        lines.append(
            QuoteLine(
                category="worktops",
                description=f"{worktop} worktop ({area:.2f} m²)",
                qty=round(area, 2),
                unit_price=rate,
                total=round(area * rate, 2),
            )
        )

    # Appliances: whatever is placed, plus selected items with no plan footprint (taps, etc.).
    placed = Counter(s for it in design.items for s in it.appliances)
    selected = Counter(a.sku for a in design.appliances)
    skus = placed | selected
    appliance_count = 0
    for sku, qty in sorted(skus.items()):
        a = catalogue.get_appliance(sku)
        if not a:
            continue
        appliance_count += qty
        lines.append(
            QuoteLine(
                category="appliances",
                description=f"{a['brand']} {a['name']}",
                qty=qty,
                unit_price=a["price_gbp"],
                total=a["price_gbp"] * qty,
                sku=sku,
            )
        )

    # Labour.
    lab = pb["labour"]
    n_units = sum(qty for (kind, _), qty in groups.items() if kind != "filler")
    requires = {r for sku in skus for r in (catalogue.get_appliance(sku) or {}).get("requires", [])}
    labour = [
        (f"Fitting {n_units} units", n_units, lab["fit_per_unit"]),
        (f"Worktop templating & fitting ({run_m:.1f} m)", round(run_m, 1), lab["worktop_fit_per_m"]),
        (f"Appliance installation ({appliance_count})", appliance_count, lab["appliance_install_each"]),
        ("Electrics (first & second fix)", 1, lab["electrics_first_fix"]),
    ]
    if "water" in requires:
        labour.append(("Plumbing", 1, lab["plumbing"]))
    if "gas" in requires:
        labour.append(("Gas connection (Gas Safe engineer)", 1, lab["gas_connection"]))
    if "vent" in requires:
        labour.append(("Extraction ducting", 1, lab["ducting"]))
    if include_removal:
        labour.append(("Strip-out & disposal of existing kitchen", 1, lab["removal_and_disposal"]))
    for desc, qty, price in labour:
        if qty:
            lines.append(
                QuoteLine(
                    category="labour",
                    description=desc,
                    qty=qty,
                    unit_price=price,
                    total=round(qty * price, 2),
                )
            )

    pre_pm = sum(line.total for line in lines)
    pm = round(pre_pm * lab["project_management_rate"], 2)
    lines.append(
        QuoteLine(category="extras", description="Design & project management", unit_price=pm, total=pm)
    )

    subtotal = round(sum(line.total for line in lines), 2)
    vat = round(subtotal * pb["vat_rate"], 2)
    tier_name = (
        tier or {"value": "good", "mid": "better", "premium": "best"}[pb["door_ranges"][door_range]["tier"]]
    )
    notes = []
    if brief and brief.budget_gbp:
        diff = brief.budget_gbp - (subtotal + vat)
        notes.append(
            f"£{abs(diff):,.0f} {'under' if diff >= 0 else 'over'} the £{brief.budget_gbp:,} budget."
        )
    return Quote(
        tier=tier_name,
        door_range=door_range,
        worktop=worktop,
        lines=lines,
        subtotal=subtotal,
        vat=vat,
        total=round(subtotal + vat, 2),
        notes=notes,
    )


def compare_tiers(design: KitchenDesign) -> dict[str, float]:
    return {t: build_quote(design, tier=t).total for t in TIER_NAMES}
