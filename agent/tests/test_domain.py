import pytest

from kitchen.fixtures import l_shape_island
from kitchen.layout import LayoutError, UnitSpec, place_island, place_run, remove_items
from kitchen.models import KitchenDesign, Opening, Room
from kitchen.pricing import PricingError, build_quote, compare_tiers
from kitchen.qc import run_qc

U = UnitSpec


def empty_room(**kw) -> KitchenDesign:
    return KitchenDesign(room=Room(width=3000, depth=2400, **kw))


def rules(design: KitchenDesign) -> dict[str, str]:
    return {i.rule: i.severity for i in run_qc(design).issues}


# --- layout -----------------------------------------------------------------


def test_place_run_packs_along_each_wall():
    d = empty_room()
    d = place_run(d, "N", "base", [U(kind="base", width=600), U(kind="drawer", width=400)], start_offset=100)
    d = place_run(d, "E", "base", [U(kind="gap", width=600), U(kind="base", width=500)])
    by_id = {i.id: i for i in d.items}
    assert (by_id["Nb1"].x, by_id["Nb1"].y, by_id["Nb1"].w, by_id["Nb1"].d) == (100, 0, 600, 600)
    assert by_id["Nb2"].x == 700 and by_id["Nb2"].facing == "S"
    assert (by_id["Eb1"].x, by_id["Eb1"].y, by_id["Eb1"].w, by_id["Eb1"].d) == (2400, 600, 600, 500)
    assert by_id["Eb1"].facing == "W"


def test_place_run_replaces_same_wall_and_level_only():
    d = place_run(empty_room(), "N", "base", [U(kind="base", width=600)])
    d = place_run(d, "N", "wall", [U(kind="wall", width=600)])
    d = place_run(d, "N", "base", [U(kind="drawer", width=800)])
    assert sorted(i.id for i in d.items) == ["Nb1", "Nw1"]
    assert next(i for i in d.items if i.id == "Nb1").kind == "drawer"


def test_appliance_width_comes_from_catalogue():
    d = place_run(empty_room(), "N", "base", [U(kind="appliance", appliances=["DW-KV-INT45"])])
    assert d.items[0].w == 450


@pytest.mark.parametrize(
    "units, match",
    [
        ([U(kind="base", width=2000), U(kind="base", width=1200)], "only 3000mm"),
        ([U(kind="base")], "needs a width"),
        ([U(kind="appliance", appliances=["NOPE"])], "Unknown appliance"),
        ([U(kind="wall", width=600)], "wall-level unit"),
    ],
)
def test_place_run_rejects_bad_runs(units, match):
    with pytest.raises(LayoutError, match=match):
        place_run(empty_room(), "N", "base", units)


def test_place_run_rejects_door_and_window_conflicts():
    d = empty_room(
        openings=[
            Opening(id="door1", type="door", wall="N", offset=0, width=800),
            Opening(id="win1", type="window", wall="S", offset=1000, width=1000, sill_height=1000),
        ]
    )
    with pytest.raises(LayoutError, match="blocks door door1"):
        place_run(d, "N", "base", [U(kind="base", width=600)])
    place_run(d, "N", "base", [U(kind="gap", width=800), U(kind="base", width=600)])
    # Base units may sit under a window, wall units may not.
    place_run(d, "S", "base", [U(kind="base", width=3000)])
    with pytest.raises(LayoutError, match="across window"):
        place_run(d, "S", "wall", [U(kind="wall", width=1200)])


def test_corner_overlap_between_perpendicular_runs_is_rejected():
    d = place_run(empty_room(), "N", "base", [U(kind="corner_base", width=1000)])
    with pytest.raises(LayoutError, match="overlaps existing Nb1"):
        place_run(d, "W", "base", [U(kind="base", width=600)])
    place_run(d, "W", "base", [U(kind="gap", width=600), U(kind="base", width=600)])


def test_island_must_fit_and_not_overlap():
    d = place_run(empty_room(), "N", "base", [U(kind="base", width=1200)])
    with pytest.raises(LayoutError, match="outside the room"):
        place_island(d, x=2500, y=1000, length=1200)
    with pytest.raises(LayoutError, match="overlaps"):
        place_island(d, x=0, y=300, length=1200)
    d = place_island(d, x=900, y=1500, length=1200)
    d = place_island(d, x=800, y=1500, length=1200)  # replaces rather than adds
    assert [i.id for i in d.items if i.kind == "island"] == ["I1"]
    assert remove_items(d, ["I1"]).items == [i for i in d.items if i.id != "I1"]


# --- QC ---------------------------------------------------------------------


def test_reference_design_passes_qc():
    report = run_qc(l_shape_island())
    assert report.blockers == []
    assert report.score >= 90
    assert 4000 <= report.work_triangle_mm <= 7900


def test_missing_essentials():
    d = place_run(empty_room(), "N", "base", [U(kind="base", width=600)])
    r = rules(d)
    assert (
        r["missing_sink"] == "blocker" and r["missing_hob"] == "blocker" and r["missing_fridge"] == "warning"
    )


def test_hob_under_window_and_no_extractor():
    d = empty_room(
        openings=[Opening(id="w", type="window", wall="N", offset=600, width=1000, sill_height=1000)]
    )
    d = place_run(
        d,
        "N",
        "base",
        [
            U(kind="base", width=600),
            U(kind="hob_base", width=600, appliances=["HB-KV-IND60"]),
            U(kind="base", width=600),
        ],
    )
    r = rules(d)
    assert r["hob_under_window"] == "warning"
    assert r["no_extractor"] == "warning"


def test_hob_landing_space_next_to_tall_unit():
    d = place_run(
        empty_room(),
        "N",
        "base",
        [
            U(kind="tall", width=600),
            U(kind="hob_base", width=600, appliances=["HB-KV-IND60"]),
            U(kind="base", width=600),
        ],
    )
    assert rules(d)["hob_landing"] == "warning"


def test_dishwasher_far_from_sink_and_fridge_next_to_hob():
    d = place_run(
        KitchenDesign(room=Room(width=4000, depth=3000)),
        "N",
        "base",
        [
            U(kind="sink_base", width=600, appliances=["SK-KV-SS10"]),
            U(kind="base", width=1000),
            U(kind="appliance", appliances=["DW-KV-INT60"]),
            U(kind="hob_base", width=600, appliances=["HB-KV-IND60"]),
            U(kind="appliance", width=600, appliances=["FF-KV-FS60"]),
        ],
    )
    r = rules(d)
    assert r["dishwasher_sink"] == "warning"
    assert r["fridge_heat"] == "warning"


def test_narrow_galley_aisle_is_a_blocker():
    d = KitchenDesign(room=Room(width=3000, depth=2000))
    d = place_run(d, "N", "base", [U(kind="base", width=1000)])
    d = place_run(d, "S", "base", [U(kind="base", width=1000)])
    assert rules(d)["aisle"] == "blocker"  # 2000 - 600 - 600 = 800mm


def test_gas_hob_without_supply():
    d = place_run(empty_room(), "N", "base", [U(kind="hob_base", width=600, appliances=["HB-KV-GAS60"])])
    assert rules(d)["gas_supply"] == "warning"


# --- pricing ----------------------------------------------------------------


def test_quote_adds_up():
    d = l_shape_island()
    q = build_quote(d, tier="better")
    assert q.subtotal == pytest.approx(sum(line.total for line in q.lines), abs=0.05)
    assert q.total == pytest.approx(q.subtotal * 1.2, abs=0.05)
    assert {line.category for line in q.lines} == {"cabinets", "worktops", "appliances", "labour", "extras"}
    # Placed and selected-but-unplaced appliances (the tap) are both priced.
    skus = {line.sku for line in q.lines if line.sku}
    assert {"SK-NH-SS15", "TP-NH-PULL", "FF-NH-INT7030"} <= skus


def test_tiers_are_ordered():
    tiers = compare_tiers(l_shape_island())
    assert tiers["good"] < tiers["better"] < tiers["best"]


def test_pricing_validates_options():
    with pytest.raises(PricingError, match="door range"):
        build_quote(l_shape_island(), door_range="Nope")
    with pytest.raises(PricingError, match="nothing to price"):
        build_quote(empty_room())


def test_design_version_is_monotonic_across_merges():
    from kitchen.state import merge_design

    parent = merge_design(None, {"room": {"width": 1}})
    sub = merge_design(None, parent)  # sub-agent receives the parent's design
    sub = merge_design(sub, {"items": []})
    sub = merge_design(sub, {"items": [1]})
    merged = merge_design(parent, sub)  # sub-agent result merged back
    assert parent["version"] < sub["version"] < merged["version"]
    assert merged["items"] == [1] and merged["room"] == {"width": 1}
