"""Tests for the chemistry/mineral edge hierarchy: isomorphous-substitution and
redox-couple edges on top of the existing contains-element edges, plus the
importance tiering that applies to all three edge types.

These tests check the *shape and grounding* of the data (every edge points at
real elements, every importance value is one of the three allowed levels, the
literature values used to decide edges are named constants a reviewer can look
up against the source) rather than re-deriving the chemistry from scratch.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import build_chemistry_mineral_data as build  # noqa: E402


def load_dataset() -> dict:
    return json.loads((ROOT / "data" / "chemistry_minerals.json").read_text(encoding="utf-8"))


FORBIDDEN_TRIVIAL_EDGE_RELS = {
    "atomic-number-adjacent",
    "atomic-number-adjacency",
    "period-adjacent",
    "period-adjacency",
    "group-adjacent",
    "group-adjacency",
    "next-element",
    "previous-element",
}


def test_only_the_three_documented_edge_types_exist() -> None:
    data = load_dataset()
    rels = {edge["rel"] for edge in data["edges"]}
    assert rels == {"contains-element", "isomorphous-substitution", "redox-couple"}
    assert rels.isdisjoint(FORBIDDEN_TRIVIAL_EDGE_RELS)


def test_build_functions_do_not_use_atomic_number_adjacency() -> None:
    # The two new edge builders must decide edges from ion radii / redox
    # potentials, never from atomic number ordering (Z, Z+1), period, or
    # group -- that trivial-but-arbitrary edge type was deliberately excluded.
    import inspect

    for fn in (build.build_isomorphous_substitution_edges, build.build_redox_couple_edges):
        source = inspect.getsource(fn)
        assert "atomic_number" not in source
        assert "group_block" not in source


def test_every_edge_has_a_valid_importance_value() -> None:
    data = load_dataset()
    for edge in data["edges"]:
        assert edge["importance"] in build.EDGE_IMPORTANCE_LEVELS, edge


def test_isomorphous_and_redox_edges_reference_real_elements() -> None:
    data = load_dataset()
    element_symbols = {element["symbol"] for element in data["elements"]}
    for edge in data["edges"]:
        if edge["rel"] not in ("isomorphous-substitution", "redox-couple"):
            continue
        source_symbol = edge["source"].removeprefix("element:")
        target_symbol = edge["target"].removeprefix("element:")
        assert source_symbol in element_symbols, edge
        assert target_symbol in element_symbols, edge
        # edges are undirected element<->element pairs; source/target are
        # kept in sorted order for determinism, not to imply direction.
        assert source_symbol < target_symbol, edge


def test_contains_element_edges_still_reference_real_minerals_and_elements() -> None:
    data = load_dataset()
    element_symbols = {element["symbol"] for element in data["elements"]}
    mineral_ids = {mineral["id"] for mineral in data["minerals"]}
    for edge in data["edges"]:
        if edge["rel"] != "contains-element":
            continue
        assert edge["source"] in mineral_ids, edge
        assert edge["target"].removeprefix("element:") in element_symbols, edge


def test_contains_element_importance_rule_is_a_simple_threshold() -> None:
    assert build.contains_element_importance(build.CONTAINS_ELEMENT_HIGH_BPS_THRESHOLD) == "high"
    assert build.contains_element_importance(build.CONTAINS_ELEMENT_HIGH_BPS_THRESHOLD - 1) == "medium"
    assert build.contains_element_importance(build.CONTAINS_ELEMENT_LOW_BPS_THRESHOLD - 1) == "low"
    assert build.contains_element_importance(build.CONTAINS_ELEMENT_LOW_BPS_THRESHOLD) == "medium"


def test_redox_couple_edges_are_all_high_and_grounded_in_a_seed_mineral() -> None:
    data = load_dataset()
    cooccurrence = build.mineral_cooccurrence_pairs(data["minerals"])
    redox_edges = [edge for edge in data["edges"] if edge["rel"] == "redox-couple"]
    assert redox_edges, "expected at least one redox-couple edge"
    for edge in redox_edges:
        pair = (edge["source"].removeprefix("element:"), edge["target"].removeprefix("element:"))
        assert pair in cooccurrence, (
            f"redox-couple edge {pair} has no co-occurring seed mineral; redox-couple "
            "edges are restricted to element pairs actually represented together in "
            "this dataset's own minerals"
        )
        assert edge["importance"] == "high"


def test_isomorphous_edge_importance_matches_cooccurrence_rule() -> None:
    data = load_dataset()
    cooccurrence = build.mineral_cooccurrence_pairs(data["minerals"])
    for edge in data["edges"]:
        if edge["rel"] != "isomorphous-substitution":
            continue
        pair = (edge["source"].removeprefix("element:"), edge["target"].removeprefix("element:"))
        expected = "high" if pair in cooccurrence else "medium"
        assert edge["importance"] == expected, edge


def test_shannon_radius_table_entries_are_real_common_ions_of_their_element() -> None:
    data = load_dataset()
    common_ion_charges = {
        element["symbol"]: {ion["charge"] for ion in element["common_ions"]}
        for element in data["elements"]
    }
    for (symbol, charge) in build.SHANNON_IONIC_RADIUS_PM:
        assert symbol in common_ion_charges, (symbol, charge)
        assert charge in common_ion_charges[symbol], (
            f"{symbol}{charge:+d} is in SHANNON_IONIC_RADIUS_PM but is not one of "
            f"{symbol}'s common_ions charges in the dataset: {common_ion_charges[symbol]}"
        )


def test_isomorphous_substitution_threshold_and_pct_helper() -> None:
    assert build.ISOMORPHOUS_SUBSTITUTION_RADIUS_THRESHOLD_PCT == 15.0
    # relative to the smaller radius, per the documented convention
    assert round(build._relative_radius_difference_pct(100.0, 115.0), 2) == 15.0
    assert round(build._relative_radius_difference_pct(115.0, 100.0), 2) == 15.0


def test_named_literature_constants_for_the_fe_cr_v_example_pairs() -> None:
    # These are the exact values the owner asked to be able to sanity-check
    # against the cited sources (Shannon 1976 for radii; BCcampus Appendix E /
    # UC Davis ChemWiki table for standard reduction potentials), hardcoded as
    # named constants rather than inline magic numbers.
    assert build.SHANNON_IONIC_RADIUS_PM[("Fe", 3)]["radius_pm"] == 64.5
    assert build.SHANNON_IONIC_RADIUS_PM[("Cr", 3)]["radius_pm"] == 61.5
    assert build.SHANNON_IONIC_RADIUS_PM[("V", 3)]["radius_pm"] == 64.0
    assert build.SHANNON_IONIC_RADIUS_PM[("Al", 3)]["radius_pm"] == 53.5

    assert build.STANDARD_REDUCTION_POTENTIAL_V["Fe3+/Fe2+"]["volts"] == 0.771
    assert build.STANDARD_REDUCTION_POTENTIAL_V["Cr2O7^2-/Cr3+"]["volts"] == 1.36
    assert build.STANDARD_REDUCTION_POTENTIAL_V["VO2+/VO2+_V5_V4"]["volts"] == 1.000


def test_redox_couple_seed_only_references_known_couples() -> None:
    for seed in build.REDOX_COUPLE_SEED:
        assert seed["couple_a"] in build.STANDARD_REDUCTION_POTENTIAL_V
        assert seed["couple_b"] in build.STANDARD_REDUCTION_POTENTIAL_V


def test_mineral_cooccurrence_pairs_helper() -> None:
    minerals = [
        {"element_symbols": ["Fe", "Cr", "O"]},
        {"element_symbols": ["Na", "Cl"]},
    ]
    pairs = build.mineral_cooccurrence_pairs(minerals)
    assert ("Cr", "Fe") in pairs
    assert ("Cr", "O") in pairs
    assert ("Cl", "Na") in pairs
    assert ("Cr", "Na") not in pairs
