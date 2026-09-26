"""Hand-built example designs used by tests and the demo."""

from __future__ import annotations

from .layout import UnitSpec, place_island, place_run
from .models import Brief, KitchenDesign, Opening, Room, SelectedAppliance, ServicePoint, Services


def l_shape_island() -> KitchenDesign:
    """4.2m x 3.8m room, window on the north wall, door on the south wall, L + island."""
    room = Room(
        width=4200,
        depth=3800,
        openings=[
            Opening(
                id="win1", type="window", wall="N", offset=1500, width=1200, height=1200, sill_height=1000
            ),
            Opening(id="door1", type="door", wall="S", offset=3200, width=838, swing="in"),
        ],
        services=Services(water=ServicePoint(wall="N", offset=2100), extraction_wall="W"),
    )
    d = KitchenDesign(
        room=room,
        brief=Brief(
            household="Couple, two kids",
            cooks=2,
            style="Modern Shaker",
            layout_type="l_shape_island",
            budget_gbp=28000,
            must_haves=["island seating", "induction"],
        ),
        appliances=[SelectedAppliance(sku="TP-NH-PULL", role="tap")],
    )
    U = UnitSpec
    d = place_run(
        d,
        "N",
        "base",
        [
            U(kind="corner_base", width=1000),
            U(kind="drawer", width=500),
            U(kind="sink_base", width=800, appliances=["SK-NH-SS15"]),
            U(kind="appliance", appliances=["DW-NH-INT60"]),
            U(kind="base", width=600),
            U(kind="tall", width=600),
        ],
    )
    d = place_run(
        d,
        "N",
        "wall",
        [
            U(kind="wall", width=1000),
            U(kind="wall", width=500),
            U(kind="gap", width=1400),
            U(kind="wall", width=600),
        ],
    )
    d = place_run(
        d,
        "W",
        "base",
        [
            U(kind="gap", width=600),  # corner occupied by the north run
            U(kind="drawer", width=600),
            U(kind="hob_base", width=800, appliances=["HB-NH-IND80", "OV-NH-DBLU60"]),
            U(kind="base", width=600),
            U(kind="tall_housing", width=600, appliances=["FF-NH-INT7030"]),
        ],
    )
    d = place_run(
        d,
        "W",
        "wall",
        [
            U(kind="gap", width=350),
            U(kind="wall", width=850),
            U(kind="extractor", width=800, appliances=["EX-NH-CH90"]),
            U(kind="wall", width=600),
        ],
    )
    d = place_island(d, x=1600, y=1800, length=1600, depth=1000, orientation="EW", working_side_faces="N")
    return d
