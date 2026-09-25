"""Typed kitchen design model.

All dimensions are millimetres. Plan coordinates: origin at the top-left interior
corner of the room, x grows east (right), y grows south (down) -- i.e. SVG space.
Walls are named by compass side: N (y=0), E (x=width), S (y=depth), W (x=0).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Wall = Literal["N", "E", "S", "W"]
Facing = Literal["N", "E", "S", "W"]
Layer = Literal["base", "wall", "tall"]
Severity = Literal["blocker", "warning", "info"]

UnitKind = Literal[
    "base",  # standard base cupboard
    "drawer",  # base drawer pack
    "sink_base",  # base unit housing a sink
    "corner_base",  # blind/magic corner base
    "hob_base",  # base unit under a hob (drawers or a built-under oven)
    "appliance",  # free-standing or integrated appliance occupying its own slot (dishwasher, range cooker...)
    "tall",  # tall larder/storage
    "tall_housing",  # tall housing for integrated fridge / tower ovens
    "wall",  # wall cupboard
    "extractor",  # wall-level extractor hood
    "filler",  # filler/end panel
    "island",  # free-standing island block
]

WALL_LEVEL_KINDS = {"wall", "extractor"}
TALL_KINDS = {"tall", "tall_housing"}

# Default depths per unit kind (mm).
DEFAULT_DEPTH: dict[str, int] = {
    "base": 600,
    "drawer": 600,
    "sink_base": 600,
    "corner_base": 600,
    "hob_base": 600,
    "appliance": 600,
    "tall": 600,
    "tall_housing": 600,
    "wall": 350,
    "extractor": 500,
    "filler": 600,
    "island": 900,
}

DEFAULT_HEIGHT: dict[str, int] = {
    "base": 900,
    "drawer": 900,
    "sink_base": 900,
    "corner_base": 900,
    "hob_base": 900,
    "appliance": 900,
    "tall": 2150,
    "tall_housing": 2150,
    "wall": 720,
    "extractor": 600,
    "filler": 900,
    "island": 900,
}


def layer_for(kind: str) -> Layer:
    if kind in WALL_LEVEL_KINDS:
        return "wall"
    if kind in TALL_KINDS:
        return "tall"
    return "base"


class Opening(BaseModel):
    id: str
    type: Literal["door", "window", "opening"]
    wall: Wall
    offset: int = Field(
        description="Distance (mm) along the wall from its start (N/S: from x=0, E/W: from y=0)"
    )
    width: int
    height: int = 2040
    sill_height: int = Field(0, description="Height of the bottom of the opening above the floor (windows)")
    swing: Literal["in", "out", "none"] = "in"


class ServicePoint(BaseModel):
    wall: Wall
    offset: int


class Services(BaseModel):
    water: ServicePoint | None = None
    gas: ServicePoint | None = None
    extraction_wall: Wall | None = Field(None, description="External wall that ducting can exit through")


class Room(BaseModel):
    width: int = Field(description="Interior east-west dimension (mm)")
    depth: int = Field(description="Interior north-south dimension (mm)")
    height: int = 2400
    openings: list[Opening] = Field(default_factory=list)
    services: Services = Field(default_factory=Services)

    def wall_length(self, wall: Wall) -> int:
        return self.width if wall in ("N", "S") else self.depth


class Zone(BaseModel):
    name: Literal["prep", "cook", "clean", "store", "social", "utility"]
    location: str = Field(
        description="Where this zone should live, e.g. 'north wall, left of window' or 'island'"
    )
    notes: str = ""


class Brief(BaseModel):
    household: str = ""
    cooks: int = 1
    cooking_style: str = ""
    style: str = ""
    palette: list[str] = Field(default_factory=list)
    layout_type: Literal[
        "single_wall", "galley", "l_shape", "u_shape", "island", "l_shape_island", "peninsula"
    ] = "l_shape"
    budget_gbp: int | None = None
    door_range: str | None = None
    worktop: str | None = None
    must_haves: list[str] = Field(default_factory=list)
    nice_to_haves: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    zones: list[Zone] = Field(default_factory=list)
    budget_split: dict[str, int] = Field(
        default_factory=dict,
        description="Planned £ per category: cabinets, worktops, appliances, labour, contingency",
    )


class PlacedItem(BaseModel):
    id: str
    kind: UnitKind
    label: str
    layer: Layer
    x: int
    y: int
    w: int = Field(description="Footprint extent along x (mm)")
    d: int = Field(description="Footprint extent along y (mm)")
    height: int
    facing: Facing = Field(description="Direction the front of the unit faces")
    wall: Wall | None = None
    run_id: str | None = None
    appliances: list[str] = Field(
        default_factory=list, description="Catalogue SKUs housed in / mounted on this item"
    )

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.d / 2

    @property
    def run_width(self) -> int:
        """Width of the unit along its run (its nominal width)."""
        return self.w if self.facing in ("N", "S") else self.d


class SelectedAppliance(BaseModel):
    sku: str
    role: str = Field(description="What it's for, e.g. 'main hob', 'second oven'")
    reason: str = ""


class QCIssue(BaseModel):
    rule: str
    severity: Severity
    message: str
    item_ids: list[str] = Field(default_factory=list)
    suggestion: str = ""


class QCReport(BaseModel):
    score: int
    issues: list[QCIssue] = Field(default_factory=list)
    work_triangle: list[tuple[float, float]] | None = None
    work_triangle_mm: float | None = None

    @property
    def blockers(self) -> list[QCIssue]:
        return [i for i in self.issues if i.severity == "blocker"]


class QuoteLine(BaseModel):
    category: Literal["cabinets", "worktops", "appliances", "labour", "extras"]
    description: str
    qty: float = 1
    unit_price: float
    total: float
    sku: str | None = None


class Quote(BaseModel):
    tier: str
    door_range: str
    worktop: str
    lines: list[QuoteLine]
    subtotal: float
    vat: float
    total: float
    notes: list[str] = Field(default_factory=list)


class KitchenDesign(BaseModel):
    room: Room | None = None
    brief: Brief | None = None
    items: list[PlacedItem] = Field(default_factory=list)
    appliances: list[SelectedAppliance] = Field(default_factory=list)
    qc: QCReport | None = None
    quote: Quote | None = None
    version: int = 0
