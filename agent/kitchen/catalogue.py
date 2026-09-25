"""Mock product catalogue and price book loaders."""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).parent / "data"

APPLIANCE_CATEGORIES = (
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
)
TIER_ORDER = {"value": 0, "mid": 1, "premium": 2}


@cache
def appliances() -> dict[str, dict[str, Any]]:
    data = json.loads((DATA_DIR / "appliances.json").read_text())
    return {a["sku"]: a for a in data["appliances"]}


@cache
def prices() -> dict[str, Any]:
    return json.loads((DATA_DIR / "prices.json").read_text())


def get_appliance(sku: str) -> dict[str, Any] | None:
    return appliances().get(sku)


def category_of(sku: str) -> str | None:
    a = get_appliance(sku)
    return a["category"] if a else None


def search_appliances(
    category: str | None = None,
    tier: str | None = None,
    fuel: str | None = None,
    max_width: int | None = None,
    max_price: int | None = None,
    query: str | None = None,
) -> list[dict[str, Any]]:
    results = []
    for a in appliances().values():
        if category and a["category"] != category:
            continue
        if tier and a["tier"] != tier:
            continue
        if fuel and a.get("fuel") not in (fuel, "dual"):
            continue
        if max_width and a["width"] > max_width:
            continue
        if max_price and a["price_gbp"] > max_price:
            continue
        if query:
            hay = " ".join([a["name"], a["brand"], *a["features"]]).lower()
            if not all(word in hay for word in query.lower().split()):
                continue
        results.append(a)
    return sorted(results, key=lambda a: (a["category"], TIER_ORDER[a["tier"]], a["price_gbp"]))
