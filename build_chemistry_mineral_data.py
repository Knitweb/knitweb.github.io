#!/usr/bin/env python3
"""Build the public KnitWeb chemistry and mineral enrichment index."""

from __future__ import annotations

import argparse
import json
import re
import urllib.request
from datetime import date
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from pathlib import Path
from urllib.parse import quote_plus


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "data" / "chemistry_minerals.json"
PUBCHEM_PERIODIC_TABLE_URL = "https://pubchem.ncbi.nlm.nih.gov/rest/pug/periodictable/JSON"
COMPOSITION_BASIS = "ideal_formula_mass_percent_from_formula"


NOBLE_GAS_SHELLS = {
    "He": {1: 2},
    "Ne": {1: 2, 2: 8},
    "Ar": {1: 2, 2: 8, 3: 8},
    "Kr": {1: 2, 2: 8, 3: 18, 4: 8},
    "Xe": {1: 2, 2: 8, 3: 18, 4: 18, 5: 8},
    "Rn": {1: 2, 2: 8, 3: 18, 4: 32, 5: 18, 6: 8},
    "Og": {1: 2, 2: 8, 3: 18, 4: 32, 5: 32, 6: 18, 7: 8},
}


ISOTOPE_VARIANTS = {
    "H": [
        {"isotope": "H-1", "mass_number": 1, "abundance_percent": 99.985, "stability": "stable"},
        {"isotope": "H-2", "mass_number": 2, "abundance_percent": 0.015, "stability": "stable", "alias": "D"},
        {"isotope": "H-3", "mass_number": 3, "abundance_percent": None, "stability": "radioactive", "half_life": "12.32 y"},
    ],
    "C": [
        {"isotope": "C-12", "mass_number": 12, "abundance_percent": 98.93, "stability": "stable"},
        {"isotope": "C-13", "mass_number": 13, "abundance_percent": 1.07, "stability": "stable"},
        {"isotope": "C-14", "mass_number": 14, "abundance_percent": None, "stability": "radioactive", "half_life": "5730 y"},
    ],
    "O": [
        {"isotope": "O-16", "mass_number": 16, "abundance_percent": 99.757, "stability": "stable"},
        {"isotope": "O-17", "mass_number": 17, "abundance_percent": 0.038, "stability": "stable"},
        {"isotope": "O-18", "mass_number": 18, "abundance_percent": 0.205, "stability": "stable"},
    ],
    "Li": [
        {"isotope": "Li-6", "mass_number": 6, "abundance_percent": 7.59, "stability": "stable"},
        {"isotope": "Li-7", "mass_number": 7, "abundance_percent": 92.41, "stability": "stable"},
    ],
    "Mg": [
        {"isotope": "Mg-24", "mass_number": 24, "abundance_percent": 78.99, "stability": "stable"},
        {"isotope": "Mg-25", "mass_number": 25, "abundance_percent": 10.00, "stability": "stable"},
        {"isotope": "Mg-26", "mass_number": 26, "abundance_percent": 11.01, "stability": "stable"},
    ],
    "Al": [
        {"isotope": "Al-27", "mass_number": 27, "abundance_percent": 100.0, "stability": "stable"},
    ],
    "Si": [
        {"isotope": "Si-28", "mass_number": 28, "abundance_percent": 92.223, "stability": "stable"},
        {"isotope": "Si-29", "mass_number": 29, "abundance_percent": 4.685, "stability": "stable"},
        {"isotope": "Si-30", "mass_number": 30, "abundance_percent": 3.092, "stability": "stable"},
        {"isotope": "Si-31", "mass_number": 31, "abundance_percent": None, "stability": "radioactive", "half_life": "157.36 min"},
    ],
    "S": [
        {"isotope": "S-32", "mass_number": 32, "abundance_percent": 94.99, "stability": "stable"},
        {"isotope": "S-33", "mass_number": 33, "abundance_percent": 0.75, "stability": "stable"},
        {"isotope": "S-34", "mass_number": 34, "abundance_percent": 4.25, "stability": "stable"},
        {"isotope": "S-36", "mass_number": 36, "abundance_percent": 0.01, "stability": "stable"},
    ],
    "Cl": [
        {"isotope": "Cl-35", "mass_number": 35, "abundance_percent": 75.76, "stability": "stable"},
        {"isotope": "Cl-37", "mass_number": 37, "abundance_percent": 24.24, "stability": "stable"},
    ],
    "K": [
        {"isotope": "K-39", "mass_number": 39, "abundance_percent": 93.2581, "stability": "stable"},
        {"isotope": "K-40", "mass_number": 40, "abundance_percent": 0.0117, "stability": "radioactive"},
        {"isotope": "K-41", "mass_number": 41, "abundance_percent": 6.7302, "stability": "stable"},
    ],
    "Ca": [
        {"isotope": "Ca-40", "mass_number": 40, "abundance_percent": 96.941, "stability": "stable"},
        {"isotope": "Ca-42", "mass_number": 42, "abundance_percent": 0.647, "stability": "stable"},
        {"isotope": "Ca-43", "mass_number": 43, "abundance_percent": 0.135, "stability": "stable"},
        {"isotope": "Ca-44", "mass_number": 44, "abundance_percent": 2.086, "stability": "stable"},
        {"isotope": "Ca-46", "mass_number": 46, "abundance_percent": 0.004, "stability": "stable"},
        {"isotope": "Ca-48", "mass_number": 48, "abundance_percent": 0.187, "stability": "stable"},
    ],
    "Ti": [
        {"isotope": "Ti-46", "mass_number": 46, "abundance_percent": 8.25, "stability": "stable"},
        {"isotope": "Ti-47", "mass_number": 47, "abundance_percent": 7.44, "stability": "stable"},
        {"isotope": "Ti-48", "mass_number": 48, "abundance_percent": 73.72, "stability": "stable"},
        {"isotope": "Ti-49", "mass_number": 49, "abundance_percent": 5.41, "stability": "stable"},
        {"isotope": "Ti-50", "mass_number": 50, "abundance_percent": 5.18, "stability": "stable"},
    ],
    "V": [
        {"isotope": "V-50", "mass_number": 50, "abundance_percent": 0.25, "stability": "radioactive"},
        {"isotope": "V-51", "mass_number": 51, "abundance_percent": 99.75, "stability": "stable"},
    ],
    "Fe": [
        {"isotope": "Fe-54", "mass_number": 54, "abundance_percent": 5.845, "stability": "stable"},
        {"isotope": "Fe-56", "mass_number": 56, "abundance_percent": 91.754, "stability": "stable"},
        {"isotope": "Fe-57", "mass_number": 57, "abundance_percent": 2.119, "stability": "stable"},
        {"isotope": "Fe-58", "mass_number": 58, "abundance_percent": 0.282, "stability": "stable"},
    ],
    "Ni": [
        {"isotope": "Ni-58", "mass_number": 58, "abundance_percent": 68.0769, "stability": "stable"},
        {"isotope": "Ni-60", "mass_number": 60, "abundance_percent": 26.2231, "stability": "stable"},
        {"isotope": "Ni-61", "mass_number": 61, "abundance_percent": 1.1399, "stability": "stable"},
        {"isotope": "Ni-62", "mass_number": 62, "abundance_percent": 3.6346, "stability": "stable"},
        {"isotope": "Ni-64", "mass_number": 64, "abundance_percent": 0.9255, "stability": "stable"},
    ],
    "Cu": [
        {"isotope": "Cu-63", "mass_number": 63, "abundance_percent": 69.15, "stability": "stable"},
        {"isotope": "Cu-65", "mass_number": 65, "abundance_percent": 30.85, "stability": "stable"},
    ],
    "Zn": [
        {"isotope": "Zn-64", "mass_number": 64, "abundance_percent": 49.17, "stability": "stable"},
        {"isotope": "Zn-66", "mass_number": 66, "abundance_percent": 27.73, "stability": "stable"},
        {"isotope": "Zn-67", "mass_number": 67, "abundance_percent": 4.04, "stability": "stable"},
        {"isotope": "Zn-68", "mass_number": 68, "abundance_percent": 18.45, "stability": "stable"},
        {"isotope": "Zn-70", "mass_number": 70, "abundance_percent": 0.61, "stability": "stable"},
    ],
    "Pb": [
        {"isotope": "Pb-204", "mass_number": 204, "abundance_percent": 1.4, "stability": "stable"},
        {"isotope": "Pb-206", "mass_number": 206, "abundance_percent": 24.1, "stability": "stable"},
        {"isotope": "Pb-207", "mass_number": 207, "abundance_percent": 22.1, "stability": "stable"},
        {"isotope": "Pb-208", "mass_number": 208, "abundance_percent": 52.4, "stability": "stable"},
    ],
    "U": [
        {"isotope": "U-234", "mass_number": 234, "abundance_percent": 0.0055, "stability": "radioactive"},
        {"isotope": "U-235", "mass_number": 235, "abundance_percent": 0.7200, "stability": "radioactive"},
        {"isotope": "U-238", "mass_number": 238, "abundance_percent": 99.2745, "stability": "radioactive"},
    ],
}


EDGE_IMPORTANCE_LEVELS = ("high", "medium", "low")
"""The only three importance values any edge in this dataset may carry.

Importance is assigned per edge type with an explicit, documented rule (see the
functions below) rather than from usage data: this is a public static-site
build, there is no logged-in user activity yet to rank edges by popularity, so
importance has to come from domain chemistry, not clicks or upvotes.
"""

# contains-element edge importance: graded purely by how much of the mineral's
# ideal mass the element actually makes up. These thresholds are an explicit,
# simple rule (not hidden in the weight number): a "major constituent" edge is
# chemically meaningful for ore/slag assay purposes, a "trace" edge is mostly
# interference/impurity context.
CONTAINS_ELEMENT_HIGH_BPS_THRESHOLD = 2000  # >=20.00% ideal mass -> high
CONTAINS_ELEMENT_LOW_BPS_THRESHOLD = 200  # <2.00% ideal mass -> low; between -> medium


def contains_element_importance(mass_percent_bps: int) -> str:
    if mass_percent_bps >= CONTAINS_ELEMENT_HIGH_BPS_THRESHOLD:
        return "high"
    if mass_percent_bps < CONTAINS_ELEMENT_LOW_BPS_THRESHOLD:
        return "low"
    return "medium"


# ---------------------------------------------------------------------------
# Element-to-element edges.
#
# Deliberately EXCLUDED: atomic-number adjacency (Z, Z+1), period adjacency,
# and group adjacency. All three are true but chemically arbitrary orderings
# of the periodic table -- they do not correspond to any real substitution,
# separation, or reaction relevance, and adding them would bury the two edge
# types below (which do matter for ore/slag/leaching chemistry) in noise.
# This was flagged explicitly by the domain owner and is a deliberate
# omission, not an oversight.
# ---------------------------------------------------------------------------

# Shannon (1976) effective ionic radii, picometers, for the specific ion +
# coordination-number + spin-state combination named. Values were looked up
# against R.D. Shannon, "Revised effective ionic radii and systematic studies
# of interatomic distances in halides and chalcogenides", Acta Crystallographica
# A32 (1976) 751-767, and cross-checked against the public mirror tables at
# https://www.knowledgedoor.com/2/elements_handbook/shannon-prewitt_effective_ionic_radius.html
# (parts 1-4, covering all ions below) on 2026-12-19. These are NOT derived
# from atomic_radius_pm elsewhere in this dataset, which is a bare-atom
# quantity and not comparable to an ion's radius in a crystal lattice.
#
# Coordination/spin assumptions (stated explicitly, not hidden):
#   - All entries are 6-coordinate (octahedral, "VI"), the common site
#     geometry for the cation sites this dataset cares about (spinel,
#     olivine/pyroxene M-sites, garnet octahedral site), EXCEPT Si4+, which
#     is listed at its normal 4-coordinate ("IV", tetrahedral) silicate site
#     radius. Si4+ is kept at IV deliberately: comparing it to VI-coordinate
#     cations would be comparing different physical quantities, so the
#     substitution check below requires matching coordination number as well
#     as matching charge, and Si4+ will correctly never match anything in
#     this table as a result -- which is itself the chemistry point the
#     domain owner made (Si behaves differently; it does not freely swap with
#     Fe/Cr/V/Al the way those three swap with each other).
#   - Transition-metal ions with a high-spin/low-spin choice use the
#     commonly tabulated spin state for oxide/silicate minerals: high spin
#     for Fe2+/Fe3+/Mn2+/Mn3+/Co2+ (typical in silicates/oxides at ambient
#     conditions), low spin for Co3+/Ni3+ (the commonly tabulated oxide value).
#
# Deliberately EXCLUDED from this table (so the edge set stays auditable and
# does not grow into exactly the kind of noise the owner objected to):
#   - Cu+: Cu(I) only rarely occupies a simple 6-coordinate cation site in the
#     oxide/silicate/sulfide minerals this dataset models (it is usually
#     2-coordinate, linear), so a naive 6-coordinate radius match for it would
#     be a technically-passes-the-formula-but-not-really-real edge.
#   - Pb2+/Pb4+: lone-pair stereochemistry distorts Pb's coordination
#     environment enough that a plain 6-coordinate radius comparison is
#     marginal; left out rather than asserted with false precision.
#   - Lanthanides/actinides already in this dataset's minerals (Ce, La, Nd,
#     Th, U): left out of THIS table to keep the curated reference list small
#     and centered on the steel-slag/hydrometallurgy metals the owner's work
#     is about (Fe, Cr, V, Al, Si, Mg, Ti, Mn, Ni, Co, Cu, Zn, Ca, Na, K, Li,
#     Zr, Sn). Not a claim that lanthanide/actinide substitution chemistry is
#     unreal -- just out of scope for this pass.
SHANNON_IONIC_RADIUS_PM = {
    ("Li", 1): {"radius_pm": 76.0, "coordination": "VI"},
    ("Na", 1): {"radius_pm": 102.0, "coordination": "VI"},
    ("K", 1): {"radius_pm": 138.0, "coordination": "VI"},
    ("Mg", 2): {"radius_pm": 72.0, "coordination": "VI"},
    ("Ca", 2): {"radius_pm": 100.0, "coordination": "VI"},
    ("Fe", 2): {"radius_pm": 78.0, "coordination": "VI", "spin": "high"},
    ("Mn", 2): {"radius_pm": 83.0, "coordination": "VI", "spin": "high"},
    ("Co", 2): {"radius_pm": 74.5, "coordination": "VI", "spin": "high"},
    ("Ni", 2): {"radius_pm": 69.0, "coordination": "VI"},
    ("Cu", 2): {"radius_pm": 73.0, "coordination": "VI"},
    ("Zn", 2): {"radius_pm": 74.0, "coordination": "VI"},
    ("Al", 3): {"radius_pm": 53.5, "coordination": "VI"},
    ("Cr", 3): {"radius_pm": 61.5, "coordination": "VI"},
    ("V", 3): {"radius_pm": 64.0, "coordination": "VI"},
    ("Fe", 3): {"radius_pm": 64.5, "coordination": "VI", "spin": "high"},
    ("Mn", 3): {"radius_pm": 64.5, "coordination": "VI", "spin": "high"},
    ("Ti", 3): {"radius_pm": 67.0, "coordination": "VI"},
    ("Co", 3): {"radius_pm": 54.5, "coordination": "VI", "spin": "low"},
    ("Ni", 3): {"radius_pm": 56.0, "coordination": "VI", "spin": "low"},
    ("Si", 4): {"radius_pm": 26.0, "coordination": "IV"},
    ("Ti", 4): {"radius_pm": 60.5, "coordination": "VI"},
    ("Mn", 4): {"radius_pm": 53.0, "coordination": "VI"},
    ("Zr", 4): {"radius_pm": 72.0, "coordination": "VI"},
    ("Sn", 4): {"radius_pm": 69.0, "coordination": "VI"},
}

# Isomorphous-substitution threshold: two same-charge, same-coordination ions
# are considered to substitute for each other in a mineral lattice when their
# Shannon radii differ by at most this percentage. The percentage is taken
# relative to the SMALLER of the two radii (a common way geologists state
# Goldschmidt/Ringwood-style substitution rules, e.g. "radii differing by more
# than ~15% rarely substitute extensively"), not relative to the average of
# the two -- that choice matters: a few pairs here (e.g. Al3+/Cr3+ at 14.95%)
# sit close enough to the line that a different convention would flip them.
# This is a simplification: real isomorphism also depends on coordination
# number (handled here) and on site geometry/bond angle tolerance, which this
# dataset does not model.
ISOMORPHOUS_SUBSTITUTION_RADIUS_THRESHOLD_PCT = 15.0


def _relative_radius_difference_pct(radius_a: float, radius_b: float) -> float:
    return abs(radius_a - radius_b) / min(radius_a, radius_b) * 100


# Standard reduction potentials E°, volts, 25 C, vs. SHE, for the specific
# half-reaction text given. Source: "Introductory Chemistry" (1st Canadian
# Edition), Jessie A. Key & David W. Ball, BCcampus, Appendix E: Standard
# Reduction Potentials by Value (table compiled from the UC Davis ChemWiki;
# primary references Bard/Parsons/Jordan 1985, Milazzo/Caroli/Sharma 1978,
# Swift/Butler 1972), as mirrored at
# https://chem.libretexts.org/Ancillary_Materials/Reference/Reference_Tables/Electrochemistry_Tables/P2%3A_Standard_Reduction_Potentials_by_Value
# and https://courses.lumenlearning.com/suny-introductory-chemistry/?p=968 ,
# checked 2026-12-19. Other editions/tables give slightly different numbers
# for some of these couples (e.g. Cr2O7^2-/Cr3+ is reported as 1.36 V here but
# as low as 1.232 V in a CRC 84th-edition-derived table elsewhere) -- this is
# a known source-to-source spread in the literature, not a typo; one single
# consistent table is cited here so every number below is comparable to every
# other number below.
STANDARD_REDUCTION_POTENTIAL_V = {
    "Fe3+/Fe2+": {
        "volts": 0.771,
        "half_reaction": "Fe3+ + e- -> Fe2+",
    },
    "Cr2O7^2-/Cr3+": {
        "volts": 1.36,
        "half_reaction": "Cr2O7^2- + 14H+ + 6e- -> 2Cr3+ + 7H2O",
    },
    "Cu2+/Cu+": {
        "volts": 0.159,
        "half_reaction": "Cu2+ + e- -> Cu+",
    },
    "VO2^+/VO^2+": {
        "volts": 1.000,
        "half_reaction": "VO2^+ + 2H+ + e- -> VO^2+ + H2O (V(V)/V(IV); the VRFB positive-electrolyte couple)",
    },
    "UO2^2+/U4+": {
        "volts": 0.327,
        "half_reaction": "UO2^2+ + 4H+ + 2e- -> U4+ + 2H2O",
    },
}

# redox-couple edges: ONLY between element pairs that already appear together
# in at least one mineral in THIS dataset's own seed list (checked against the
# mineral element_symbols below, not assumed) -- e.g. Fe and V never co-occur
# in any mineral here (vanadinite/carnotite carry V with Pb/U/K, never Fe), so
# no Fe-V or Cr-V redox-couple edge is added even though those couples are
# chemically real in general ore chemistry; adding them would be "a
# relationship between facts not actually represented in the graph".
REDOX_COUPLE_SEED = [
    {
        "elements": ("Fe", "Cr"),
        "couple_a": "Fe3+/Fe2+",
        "couple_b": "Cr2O7^2-/Cr3+",
        "note": "Separation basis for Fe/Cr in steel-slag and chromite leach "
        "liquors: Fe3+/Fe2+ and Cr(VI)/Cr(III) sit far enough apart in "
        "potential to selectively oxidise/reduce one without the other.",
    },
    {
        "elements": ("Cu", "Fe"),
        "couple_a": "Cu2+/Cu+",
        "couple_b": "Fe3+/Fe2+",
        "note": "Basis of ferric leaching of chalcopyrite (CuFeS2): Fe3+ is a "
        "strong enough oxidant relative to the Cu2+/Cu+ couple to drive "
        "copper dissolution.",
    },
    {
        "elements": ("U", "V"),
        "couple_a": "UO2^2+/U4+",
        "couple_b": "VO2^+/VO^2+",
        "note": "Carnotite (K2(UO2)2(VO4)2.3H2O) ore processing separates U "
        "and V by exploiting that U(VI)/U(IV) and V(V)/V(IV) respond "
        "differently to the same redox/pH adjustment.",
    },
]


def mineral_cooccurrence_pairs(minerals: list[dict]) -> set[tuple[str, str]]:
    pairs: set[tuple[str, str]] = set()
    for mineral in minerals:
        symbols = sorted(set(mineral["element_symbols"]))
        for i, a in enumerate(symbols):
            for b in symbols[i + 1 :]:
                pairs.add((a, b))
    return pairs


def build_isomorphous_substitution_edges(
    elements: list[dict], cooccurrence: set[tuple[str, str]]
) -> list[dict]:
    # Only ever consider a (symbol, charge) combination that is a real
    # common_ion already recorded for that element -- never invent a charge.
    common_ion_charges = {
        element["symbol"]: {ion["charge"] for ion in element["common_ions"]}
        for element in elements
    }
    ion_records = [
        (symbol, charge, data)
        for (symbol, charge), data in SHANNON_IONIC_RADIUS_PM.items()
        if charge in common_ion_charges.get(symbol, set())
    ]

    matches: dict[tuple[str, str], list[dict]] = {}
    for i, (symbol_a, charge_a, data_a) in enumerate(ion_records):
        for symbol_b, charge_b, data_b in ion_records[i + 1 :]:
            if symbol_a == symbol_b:
                continue
            if charge_a != charge_b or data_a["coordination"] != data_b["coordination"]:
                continue
            pct = _relative_radius_difference_pct(data_a["radius_pm"], data_b["radius_pm"])
            if pct > ISOMORPHOUS_SUBSTITUTION_RADIUS_THRESHOLD_PCT:
                continue
            pair = tuple(sorted((symbol_a, symbol_b)))
            ordered = (
                (symbol_a, charge_a, data_a, symbol_b, charge_b, data_b)
                if symbol_a == pair[0]
                else (symbol_b, charge_b, data_b, symbol_a, charge_a, data_a)
            )
            ion_a_sym, ion_a_charge, ion_a_data, ion_b_sym, ion_b_charge, ion_b_data = ordered
            matches.setdefault(pair, []).append(
                {
                    "ion_a": ion_label(ion_a_sym, ion_a_charge),
                    "ion_a_radius_pm": ion_a_data["radius_pm"],
                    "ion_b": ion_label(ion_b_sym, ion_b_charge),
                    "ion_b_radius_pm": ion_b_data["radius_pm"],
                    "coordination": ion_a_data["coordination"],
                    "relative_radius_difference_percent": round(pct, 2),
                }
            )

    edges = []
    for (symbol_a, symbol_b), ion_pairs in sorted(matches.items()):
        high = (symbol_a, symbol_b) in cooccurrence
        edges.append(
            {
                "source": f"element:{symbol_a}",
                "target": f"element:{symbol_b}",
                "rel": "isomorphous-substitution",
                "ion_pairs": ion_pairs,
                "radius_threshold_percent": ISOMORPHOUS_SUBSTITUTION_RADIUS_THRESHOLD_PCT,
                "basis": "shannon_1976_effective_ionic_radii",
                "importance": "high" if high else "medium",
                "importance_rule": (
                    "high: both elements co-occur in a mineral in this dataset"
                    if high
                    else "medium: chemically real ion-radius match, but not "
                    "grounded in any mineral in this dataset"
                ),
            }
        )
    return edges


def build_redox_couple_edges(cooccurrence: set[tuple[str, str]]) -> list[dict]:
    edges = []
    for seed in REDOX_COUPLE_SEED:
        symbol_a, symbol_b = seed["elements"]
        pair = tuple(sorted((symbol_a, symbol_b)))
        couple_a = STANDARD_REDUCTION_POTENTIAL_V[seed["couple_a"]]
        couple_b = STANDARD_REDUCTION_POTENTIAL_V[seed["couple_b"]]
        high = pair in cooccurrence
        if not high:
            raise AssertionError(
                f"redox-couple edge {pair} does not co-occur in any seed mineral; "
                "see REDOX_COUPLE_SEED comment -- this edge type is restricted to "
                "pairs actually represented in this dataset's minerals."
            )
        edges.append(
            {
                "source": f"element:{pair[0]}",
                "target": f"element:{pair[1]}",
                "rel": "redox-couple",
                "couple_a": {"label": seed["couple_a"], **couple_a},
                "couple_b": {"label": seed["couple_b"], **couple_b},
                "potential_difference_v": round(abs(couple_a["volts"] - couple_b["volts"]), 3),
                "basis": "standard_reduction_potentials_25c_vs_she",
                "note": seed["note"],
                "importance": "high",
                "importance_rule": "high: both elements co-occur in a mineral in this dataset",
            }
        )
    return edges


MINERAL_SEED = [
    {
        "id": "quartz",
        "name": "Quartz",
        "formula": "SiO2",
        "formula_atoms": {"Si": 1, "O": 2},
        "mineral_class": "silicate",
        "target_elements": ["Si", "O"],
        "enrichment_note": "High-silica feedstock candidate when low impurity quartz is required.",
    },
    {
        "id": "hematite",
        "name": "Hematite",
        "formula": "Fe2O3",
        "formula_atoms": {"Fe": 2, "O": 3},
        "mineral_class": "oxide",
        "target_elements": ["Fe"],
        "enrichment_note": "Major iron ore mineral with high ideal iron mass percentage.",
    },
    {
        "id": "magnetite",
        "name": "Magnetite",
        "formula": "Fe3O4",
        "formula_atoms": {"Fe": 3, "O": 4},
        "mineral_class": "oxide",
        "target_elements": ["Fe"],
        "enrichment_note": "Dense magnetic iron oxide useful for separations based on magnetic response.",
    },
    {
        "id": "goethite",
        "name": "Goethite",
        "formula": "FeO(OH)",
        "formula_atoms": {"Fe": 1, "O": 2, "H": 1},
        "mineral_class": "oxide-hydroxide",
        "target_elements": ["Fe"],
        "enrichment_note": "Hydrated iron phase; water/hydroxyl content lowers ideal iron percentage.",
    },
    {
        "id": "ilmenite",
        "name": "Ilmenite",
        "formula": "FeTiO3",
        "formula_atoms": {"Fe": 1, "Ti": 1, "O": 3},
        "mineral_class": "oxide",
        "target_elements": ["Ti", "Fe"],
        "enrichment_note": "Titanium-bearing oxide commonly evaluated as a Ti feed mineral.",
    },
    {
        "id": "rutile",
        "name": "Rutile",
        "formula": "TiO2",
        "formula_atoms": {"Ti": 1, "O": 2},
        "mineral_class": "oxide",
        "target_elements": ["Ti"],
        "enrichment_note": "High titanium dioxide mineral and benchmark Ti enrichment candidate.",
    },
    {
        "id": "anatase",
        "name": "Anatase",
        "formula": "TiO2",
        "formula_atoms": {"Ti": 1, "O": 2},
        "mineral_class": "oxide",
        "target_elements": ["Ti"],
        "enrichment_note": "TiO2 polymorph with the same ideal mass composition as rutile.",
    },
    {
        "id": "gibbsite",
        "name": "Gibbsite",
        "formula": "Al(OH)3",
        "formula_atoms": {"Al": 1, "O": 3, "H": 3},
        "mineral_class": "hydroxide",
        "target_elements": ["Al"],
        "enrichment_note": "Aluminum hydroxide phase in bauxite-style enrichment workflows.",
    },
    {
        "id": "corundum",
        "name": "Corundum",
        "formula": "Al2O3",
        "formula_atoms": {"Al": 2, "O": 3},
        "mineral_class": "oxide",
        "target_elements": ["Al"],
        "enrichment_note": "Alumina mineral with high ideal aluminum percentage.",
    },
    {
        "id": "calcite",
        "name": "Calcite",
        "formula": "CaCO3",
        "formula_atoms": {"Ca": 1, "C": 1, "O": 3},
        "mineral_class": "carbonate",
        "target_elements": ["Ca", "C"],
        "enrichment_note": "Calcium carbonate reference mineral for carbonate-rich material streams.",
    },
    {
        "id": "dolomite",
        "name": "Dolomite",
        "formula": "CaMg(CO3)2",
        "formula_atoms": {"Ca": 1, "Mg": 1, "C": 2, "O": 6},
        "mineral_class": "carbonate",
        "target_elements": ["Ca", "Mg"],
        "enrichment_note": "Calcium-magnesium carbonate useful when Mg/Ca balance matters.",
    },
    {
        "id": "gypsum",
        "name": "Gypsum",
        "formula": "CaSO4.2H2O",
        "formula_atoms": {"Ca": 1, "S": 1, "O": 6, "H": 4},
        "mineral_class": "sulfate",
        "target_elements": ["Ca", "S"],
        "enrichment_note": "Hydrated sulfate; water strongly affects mass-balance interpretation.",
    },
    {
        "id": "halite",
        "name": "Halite",
        "formula": "NaCl",
        "formula_atoms": {"Na": 1, "Cl": 1},
        "mineral_class": "halide",
        "target_elements": ["Na", "Cl"],
        "enrichment_note": "Sodium chloride reference for brines and evaporite separations.",
    },
    {
        "id": "sylvite",
        "name": "Sylvite",
        "formula": "KCl",
        "formula_atoms": {"K": 1, "Cl": 1},
        "mineral_class": "halide",
        "target_elements": ["K", "Cl"],
        "enrichment_note": "Potassium chloride mineral for potash-oriented streams.",
    },
    {
        "id": "fluorite",
        "name": "Fluorite",
        "formula": "CaF2",
        "formula_atoms": {"Ca": 1, "F": 2},
        "mineral_class": "halide",
        "target_elements": ["F", "Ca"],
        "enrichment_note": "Calcium fluoride source mineral with strong halide signature.",
    },
    {
        "id": "apatite",
        "name": "Fluorapatite",
        "formula": "Ca5(PO4)3F",
        "formula_atoms": {"Ca": 5, "P": 3, "O": 12, "F": 1},
        "mineral_class": "phosphate",
        "target_elements": ["P", "Ca", "F"],
        "enrichment_note": "Phosphate mineral family seed for phosphorus and calcium ranking.",
    },
    {
        "id": "spodumene",
        "name": "Spodumene",
        "formula": "LiAlSi2O6",
        "formula_atoms": {"Li": 1, "Al": 1, "Si": 2, "O": 6},
        "mineral_class": "silicate",
        "target_elements": ["Li", "Al", "Si"],
        "enrichment_note": "Lithium aluminosilicate candidate for Li-bearing hard-rock workflows.",
    },
    {
        "id": "enstatite",
        "name": "Enstatite",
        "formula": "MgSiO3",
        "formula_atoms": {"Mg": 1, "Si": 1, "O": 3},
        "mineral_class": "silicate",
        "target_elements": ["Mg", "Si"],
        "enrichment_note": "Magnesium silicate reference for Mg/Si phase tracking.",
    },
    {
        "id": "albite",
        "name": "Albite",
        "formula": "NaAlSi3O8",
        "formula_atoms": {"Na": 1, "Al": 1, "Si": 3, "O": 8},
        "mineral_class": "feldspar",
        "target_elements": ["Na", "Al", "Si"],
        "enrichment_note": "Sodium feldspar seed for aluminosilicate classification.",
    },
    {
        "id": "anorthite",
        "name": "Anorthite",
        "formula": "CaAl2Si2O8",
        "formula_atoms": {"Ca": 1, "Al": 2, "Si": 2, "O": 8},
        "mineral_class": "feldspar",
        "target_elements": ["Ca", "Al", "Si"],
        "enrichment_note": "Calcium feldspar reference in plagioclase-rich material.",
    },
    {
        "id": "orthoclase",
        "name": "Orthoclase",
        "formula": "KAlSi3O8",
        "formula_atoms": {"K": 1, "Al": 1, "Si": 3, "O": 8},
        "mineral_class": "feldspar",
        "target_elements": ["K", "Al", "Si"],
        "enrichment_note": "Potassium feldspar seed for K-bearing silicate ranking.",
    },
    {
        "id": "kaolinite",
        "name": "Kaolinite",
        "formula": "Al2Si2O5(OH)4",
        "formula_atoms": {"Al": 2, "Si": 2, "O": 9, "H": 4},
        "mineral_class": "phyllosilicate",
        "target_elements": ["Al", "Si"],
        "enrichment_note": "Clay mineral seed for hydrated aluminosilicate enrichment.",
    },
    {
        "id": "muscovite",
        "name": "Muscovite",
        "formula": "KAl2(AlSi3O10)(OH)2",
        "formula_atoms": {"K": 1, "Al": 3, "Si": 3, "O": 12, "H": 2},
        "mineral_class": "mica",
        "target_elements": ["K", "Al", "Si"],
        "enrichment_note": "Mica seed linking potassium and aluminosilicate signatures.",
    },
    {
        "id": "biotite",
        "name": "Biotite",
        "formula": "K(Mg,Fe)3AlSi3O10(OH)2",
        "formula_atoms": {"K": 1, "Mg": 1.5, "Fe": 1.5, "Al": 1, "Si": 3, "O": 12, "H": 2},
        "mineral_class": "mica",
        "target_elements": ["K", "Mg", "Fe", "Al", "Si"],
        "enrichment_note": "Approximate Mg/Fe mica seed; exact composition varies across the solid solution.",
    },
    {
        "id": "chalcopyrite",
        "name": "Chalcopyrite",
        "formula": "CuFeS2",
        "formula_atoms": {"Cu": 1, "Fe": 1, "S": 2},
        "mineral_class": "sulfide",
        "target_elements": ["Cu", "Fe", "S"],
        "enrichment_note": "Copper iron sulfide candidate for Cu-bearing enrichment.",
    },
    {
        "id": "pyrite",
        "name": "Pyrite",
        "formula": "FeS2",
        "formula_atoms": {"Fe": 1, "S": 2},
        "mineral_class": "sulfide",
        "target_elements": ["Fe", "S"],
        "enrichment_note": "Iron sulfide reference; useful as a sulfide gangue/interference marker.",
    },
    {
        "id": "galena",
        "name": "Galena",
        "formula": "PbS",
        "formula_atoms": {"Pb": 1, "S": 1},
        "mineral_class": "sulfide",
        "target_elements": ["Pb", "S"],
        "enrichment_note": "Lead sulfide seed with very high ideal lead mass percentage.",
    },
    {
        "id": "sphalerite",
        "name": "Sphalerite",
        "formula": "ZnS",
        "formula_atoms": {"Zn": 1, "S": 1},
        "mineral_class": "sulfide",
        "target_elements": ["Zn", "S"],
        "enrichment_note": "Zinc sulfide mineral for Zn-bearing material streams.",
    },
    {
        "id": "pentlandite",
        "name": "Pentlandite",
        "formula": "(Fe,Ni)9S8",
        "formula_atoms": {"Fe": 4.5, "Ni": 4.5, "S": 8},
        "mineral_class": "sulfide",
        "target_elements": ["Ni", "Fe", "S"],
        "enrichment_note": "Approximate Fe-Ni sulfide seed for nickel enrichment ranking.",
    },
    {
        "id": "cobaltite",
        "name": "Cobaltite",
        "formula": "CoAsS",
        "formula_atoms": {"Co": 1, "As": 1, "S": 1},
        "mineral_class": "sulfide",
        "target_elements": ["Co", "As", "S"],
        "enrichment_note": "Cobalt arsenic sulfide seed for Co-bearing mineral search.",
    },
    {
        "id": "monazite",
        "name": "Monazite",
        "formula": "(Ce,La,Nd,Th)PO4",
        "formula_atoms": {"Ce": 0.4, "La": 0.25, "Nd": 0.25, "Th": 0.1, "P": 1, "O": 4},
        "mineral_class": "phosphate",
        "target_elements": ["Ce", "La", "Nd", "Th", "P"],
        "enrichment_note": "Approximate rare-earth phosphate seed; actual REE mix is deposit dependent.",
    },
    {
        "id": "bastnasite",
        "name": "Bastnasite",
        "formula": "(Ce,La)CO3F",
        "formula_atoms": {"Ce": 0.6, "La": 0.4, "C": 1, "O": 3, "F": 1},
        "mineral_class": "carbonate-fluoride",
        "target_elements": ["Ce", "La", "F"],
        "enrichment_note": "Approximate light rare-earth carbonate-fluoride seed.",
    },
    {
        "id": "zircon",
        "name": "Zircon",
        "formula": "ZrSiO4",
        "formula_atoms": {"Zr": 1, "Si": 1, "O": 4},
        "mineral_class": "silicate",
        "target_elements": ["Zr", "Si"],
        "enrichment_note": "Zirconium silicate seed with silicon and zirconium isotope relevance.",
    },
    {
        "id": "uraninite",
        "name": "Uraninite",
        "formula": "UO2",
        "formula_atoms": {"U": 1, "O": 2},
        "mineral_class": "oxide",
        "target_elements": ["U"],
        "enrichment_note": "High uranium oxide seed. Handle only as a data reference, not an operational guide.",
    },
    {
        "id": "cassiterite",
        "name": "Cassiterite",
        "formula": "SnO2",
        "formula_atoms": {"Sn": 1, "O": 2},
        "mineral_class": "oxide",
        "target_elements": ["Sn"],
        "enrichment_note": "Tin oxide seed with high ideal tin mass percentage.",
    },
    {
        "id": "chromite",
        "name": "Chromite",
        "formula": "FeCr2O4",
        "formula_atoms": {"Fe": 1, "Cr": 2, "O": 4},
        "mineral_class": "oxide",
        "target_elements": ["Cr", "Fe"],
        "enrichment_note": "Chromium-bearing spinel seed for Cr enrichment ranking.",
    },
    {
        "id": "vanadinite",
        "name": "Vanadinite",
        "formula": "Pb5(VO4)3Cl",
        "formula_atoms": {"Pb": 5, "V": 3, "O": 12, "Cl": 1},
        "mineral_class": "vanadate",
        "target_elements": ["V", "Pb", "Cl"],
        "enrichment_note": "Lead chlorovanadate seed connecting vanadium and lead-rich signatures.",
    },
    {
        "id": "carnotite",
        "name": "Carnotite",
        "formula": "K2(UO2)2(VO4)2.3H2O",
        "formula_atoms": {"K": 2, "U": 2, "V": 2, "O": 17, "H": 6},
        "mineral_class": "vanadate",
        "target_elements": ["U", "V", "K"],
        "enrichment_note": "Hydrated potassium uranium vanadate seed linking U and V enrichment profiles.",
    },
]


def load_periodic_table(source: Path | None) -> dict:
    if source:
        return json.loads(source.read_text(encoding="utf-8"))

    request = urllib.request.Request(
        PUBCHEM_PERIODIC_TABLE_URL,
        headers={"User-Agent": "knitweb-chemistry-index-builder/1.0"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def first_decimal(value: object) -> Decimal | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() in {"unknown", "n/a", "none"}:
        return None
    match = re.search(r"-?\d+(?:\.\d+)?", text)
    if not match:
        return None
    try:
        return Decimal(match.group(0))
    except InvalidOperation:
        return None


def json_number(value: object) -> int | float | None | str:
    number = first_decimal(value)
    if number is None:
        return None if value in (None, "", "Unknown") else str(value)
    if number == number.to_integral_value():
        return int(number)
    return float(number)


def decimal_atom_count(value: object) -> Decimal:
    number = Decimal(str(value))
    if number <= 0:
        raise ValueError(f"atom count must be positive, got {value!r}")
    return number


def json_atom_count(value: Decimal) -> int | float:
    if value == value.to_integral_value():
        return int(value)
    return float(value)


def parse_oxidation_states(value: object) -> tuple[list[str], list[int]]:
    if value is None:
        return [], []
    states: list[str] = []
    charges: list[int] = []
    for raw in str(value).replace("−", "-").split(","):
        part = raw.strip()
        if not part or part.lower() in {"unknown", "none"}:
            continue
        match = re.fullmatch(r"[+-]?\d+", part)
        if not match:
            states.append(part)
            continue
        charge = int(part)
        states.append(f"{charge:+d}" if charge else "0")
        if charge:
            charges.append(charge)
    return states, charges


def ion_label(symbol: str, charge: int) -> str:
    sign = "+" if charge > 0 else "-"
    magnitude = abs(charge)
    suffix = sign if magnitude == 1 else f"{magnitude}{sign}"
    return f"{symbol}{suffix}"


def parse_electron_shells(configuration: object, atomic_number: int) -> list[dict]:
    text = str(configuration or "").replace("(predicted)", "").strip()
    shells: dict[int, int] = {}
    noble_match = re.search(r"\[([A-Z][a-z]?)\]", text)
    if noble_match:
        noble_shells = NOBLE_GAS_SHELLS.get(noble_match.group(1), {})
        shells.update(noble_shells)
        text = text.replace(noble_match.group(0), "", 1)

    for shell, _subshell, count in re.findall(r"(\d+)([spdfg])(\d+)", text):
        shell_number = int(shell)
        shells[shell_number] = shells.get(shell_number, 0) + int(count)

    total = sum(shells.values())
    if total != atomic_number:
        raise ValueError(f"electron shell total {total} does not match Z={atomic_number}: {configuration!r}")

    return [{"shell": shell, "electrons": shells[shell]} for shell in sorted(shells)]


def build_elements(raw_table: dict) -> tuple[list[dict], dict[str, Decimal]]:
    table = raw_table["Table"]
    columns = table["Columns"]["Column"]
    elements: list[dict] = []
    masses: dict[str, Decimal] = {}

    for row in table["Row"]:
        values = dict(zip(columns, row["Cell"], strict=True))
        symbol = values["Symbol"]
        atomic_number = int(values["AtomicNumber"])
        oxidation_states, charges = parse_oxidation_states(values.get("OxidationStates"))
        electron_shells = parse_electron_shells(values.get("ElectronConfiguration"), atomic_number)
        outer_shell = electron_shells[-1]
        # PubChem's periodictable JSON column was observed as "AtomicMass" when this script
        # was first written and is "AtomicWeight" as of this change (2026-12-19); accept
        # either so a fresh --source-json fetch keeps working regardless of which name the
        # live API returns. Unrelated to the chemistry edges added in this change.
        atomic_mass_value = values.get("AtomicMass", values.get("AtomicWeight"))
        mass = first_decimal(atomic_mass_value)
        if mass is not None:
            masses[symbol] = mass

        elements.append(
            {
                "id": f"element:{symbol}",
                "atomic_number": atomic_number,
                "symbol": symbol,
                "name": values["Name"],
                "atomic_mass": atomic_mass_value,
                "cpk_hex_color": values.get("CPKHexColor") or None,
                "electron_configuration": values.get("ElectronConfiguration") or None,
                "neutral_electron_count": atomic_number,
                "electron_shells": electron_shells,
                "outer_shell_number": outer_shell["shell"],
                "outer_shell_electron_count": outer_shell["electrons"],
                "electron_shell_basis": "parsed_from_pubchem_electron_configuration",
                "electronegativity_pauling": json_number(values.get("Electronegativity")),
                "atomic_radius_pm": json_number(values.get("AtomicRadius")),
                "ionization_energy_ev": json_number(values.get("IonizationEnergy")),
                "electron_affinity_ev": json_number(values.get("ElectronAffinity")),
                "oxidation_states": oxidation_states,
                "common_ions": [{"label": ion_label(symbol, charge), "charge": charge} for charge in charges],
                "standard_state": values.get("StandardState") or None,
                "melting_point_k": json_number(values.get("MeltingPoint")),
                "boiling_point_k": json_number(values.get("BoilingPoint")),
                "density_g_cm3": json_number(values.get("Density")),
                "group_block": values.get("GroupBlock") or None,
                "year_discovered": values.get("YearDiscovered") or None,
                "isotope_variants": ISOTOPE_VARIANTS.get(symbol, []),
                "photon_interactions": [
                    "x-ray fluorescence screening",
                    "absorption/emission spectroscopy",
                    "photoelectric edge lookup in lab-grade cross-section tables",
                ],
                "photo_search_urls": [
                    f"https://pubchem.ncbi.nlm.nih.gov/element/{atomic_number}",
                    f"https://commons.wikimedia.org/w/index.php?search={quote_plus(values['Name'] + ' element')}",
                ],
                "source_urls": [
                    PUBCHEM_PERIODIC_TABLE_URL,
                    f"https://pubchem.ncbi.nlm.nih.gov/element/{atomic_number}",
                ],
            }
        )

    return elements, masses


def compute_composition(atoms: dict[str, object], masses: dict[str, Decimal]) -> tuple[dict[str, int | float], list[dict]]:
    counts = {symbol: decimal_atom_count(count) for symbol, count in atoms.items()}
    missing = sorted(symbol for symbol in counts if symbol not in masses)
    if missing:
        raise KeyError(f"missing atomic masses for {', '.join(missing)}")

    total = sum(counts[symbol] * masses[symbol] for symbol in counts)
    rows = []
    for symbol, count in sorted(counts.items()):
        mass = count * masses[symbol]
        bps = int((mass / total * Decimal("10000")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        rows.append(
            {
                "symbol": symbol,
                "atom_count": json_atom_count(count),
                "mass_percent_bps": bps,
            }
        )

    delta = 10000 - sum(row["mass_percent_bps"] for row in rows)
    if delta:
        largest = max(rows, key=lambda row: row["mass_percent_bps"])
        largest["mass_percent_bps"] += delta

    rows.sort(key=lambda row: (-row["mass_percent_bps"], row["symbol"]))
    formula_atoms = {symbol: json_atom_count(count) for symbol, count in counts.items()}
    return formula_atoms, rows


def build_minerals(masses: dict[str, Decimal]) -> tuple[list[dict], list[dict], list[dict]]:
    minerals: list[dict] = []
    edges: list[dict] = []
    candidates_by_symbol: dict[str, list[dict]] = {}

    for seed in MINERAL_SEED:
        formula_atoms, composition = compute_composition(seed["formula_atoms"], masses)
        element_symbols = sorted(formula_atoms)
        mineral = {
            **seed,
            "id": f"mineral:{seed['id']}",
            "formula_atoms": formula_atoms,
            "element_symbols": element_symbols,
            "composition_basis": COMPOSITION_BASIS,
            "ideal_formula_mass_percent": composition,
            "photon_interactions": [
                "reflectance and color inspection",
                "Raman/FTIR phase fingerprinting",
                "x-ray fluorescence or diffraction follow-up",
            ],
            "photo_search_urls": [
                f"https://commons.wikimedia.org/w/index.php?search={quote_plus(seed['name'] + ' mineral')}",
                f"https://www.mindat.org/search.php?search={quote_plus(seed['name'])}",
            ],
            "source_urls": [
                f"https://www.mindat.org/search.php?search={quote_plus(seed['name'])}",
            ],
        }
        minerals.append(mineral)

        for row in composition:
            symbol = row["symbol"]
            edge = {
                "source": mineral["id"],
                "target": f"element:{symbol}",
                "rel": "contains-element",
                "weight_bps": row["mass_percent_bps"],
                "basis": COMPOSITION_BASIS,
                "importance": contains_element_importance(row["mass_percent_bps"]),
                "importance_rule": (
                    f">= {CONTAINS_ELEMENT_HIGH_BPS_THRESHOLD / 100:.0f}% ideal mass -> high; "
                    f"< {CONTAINS_ELEMENT_LOW_BPS_THRESHOLD / 100:.0f}% -> low; else medium"
                ),
            }
            edges.append(edge)
            candidates_by_symbol.setdefault(symbol, []).append(
                {
                    "mineral_id": mineral["id"],
                    "mineral_name": mineral["name"],
                    "formula": mineral["formula"],
                    "mass_percent_bps": row["mass_percent_bps"],
                    "composition_basis": COMPOSITION_BASIS,
                }
            )

    profiles = []
    for symbol, candidates in sorted(candidates_by_symbol.items()):
        ranked = sorted(candidates, key=lambda row: (-row["mass_percent_bps"], row["mineral_name"]))
        profiles.append(
            {
                "symbol": symbol,
                "element_id": f"element:{symbol}",
                "candidate_count": len(ranked),
                "top_candidates": ranked[:12],
            }
        )

    return minerals, edges, profiles


def build_dataset(source: Path | None) -> dict:
    raw_table = load_periodic_table(source)
    elements, masses = build_elements(raw_table)
    minerals, edges, profiles = build_minerals(masses)
    element_symbols = {element["symbol"] for element in elements}

    for mineral in minerals:
        unknown = sorted(set(mineral["element_symbols"]) - element_symbols)
        if unknown:
            raise AssertionError(f"{mineral['id']} references unknown elements: {unknown}")

    cooccurrence = mineral_cooccurrence_pairs(minerals)
    isomorphous_edges = build_isomorphous_substitution_edges(elements, cooccurrence)
    redox_edges = build_redox_couple_edges(cooccurrence)
    for edge in isomorphous_edges + redox_edges:
        for key in ("source", "target"):
            symbol = edge[key].removeprefix("element:")
            if symbol not in element_symbols:
                raise AssertionError(f"edge {edge['rel']} references unknown element: {symbol}")
    edges = edges + isomorphous_edges + redox_edges

    return {
        "meta": {
            "schema": "knitweb.chemistry-mineral-index.v1",
            "title": "KnitWeb Chemistry + Mineral Enrichment Index",
            "updated_at": date.today().isoformat(),
            "coverage": "pubchem_all_118_elements_curated_mineral_seed_not_exhaustive",
            "weave_kind": "public_p2p_seed_graph",
            "composition_basis": COMPOSITION_BASIS,
            "composition_note": "Percentages are ideal formula mass percentages; real samples and ore bodies vary by deposit and assay.",
            "edge_types": {
                "contains-element": "mineral -> element, weighted by ideal mass-percent; "
                "importance: see contains_element_importance() in the build script.",
                "isomorphous-substitution": "element <-> element (symbols sorted), both carry a "
                "common ion of matching charge and coordination number whose Shannon (1976) "
                "radii differ by at most "
                f"{ISOMORPHOUS_SUBSTITUTION_RADIUS_THRESHOLD_PCT:.0f}% (relative to the smaller "
                "radius) -- the real reason Fe/Cr/V/Al/Mg/Mn/Ni/Co/Cu/Zn mix into the same "
                "mineral lattices and are hard to separate by physical means alone.",
                "redox-couple": "element <-> element (symbols sorted), both already co-occurring "
                "in a mineral in this dataset, carrying the standard reduction potentials (E°) "
                "of their relevant aqueous couples -- the real basis for separating them by "
                "selective oxidation/reduction in a leachate.",
                "importance_levels": list(EDGE_IMPORTANCE_LEVELS),
                "deliberately_excluded": "atomic-number adjacency (Z, Z+1), period adjacency, "
                "group adjacency: true but chemically arbitrary orderings that would only add "
                "noise on top of the two edge types above.",
            },
            "routes": {
                "github_pages": "https://knitweb.github.io/chemistry-minerals.html",
                "intelfield": "/intel/data/chemistry_minerals.json",
                "display_mirror": "https://5mart.ml/intel/chemistry-minerals.html",
            },
            "sources": [
                {"name": "PubChem periodic table JSON", "url": PUBCHEM_PERIODIC_TABLE_URL},
                {
                    "name": "NIST atomic weights and isotopic compositions",
                    "url": "https://physics.nist.gov/cgi-bin/Compositions/stand_alone.pl",
                },
                {"name": "CIAAW isotopic abundances", "url": "https://www.ciaaw.org/isotopic-abundances.htm"},
                {"name": "Mindat mineral search", "url": "https://www.mindat.org/"},
                {"name": "Wikimedia Commons media search", "url": "https://commons.wikimedia.org/"},
                {
                    "name": "Shannon (1976) effective ionic radii, Acta Cryst. A32, 751-767 "
                    "(mirrored at knowledgedoor.com)",
                    "url": "https://www.knowledgedoor.com/2/elements_handbook/shannon-prewitt_effective_ionic_radius.html",
                },
                {
                    "name": "Standard reduction potentials by value (BCcampus Introductory "
                    "Chemistry, Appendix E)",
                    "url": "https://chem.libretexts.org/Ancillary_Materials/Reference/Reference_Tables/Electrochemistry_Tables/P2%3A_Standard_Reduction_Potentials_by_Value",
                },
            ],
        },
        "elements": elements,
        "minerals": minerals,
        "edges": edges,
        "enrichment_profiles": profiles,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-json", type=Path, help="Use a local PubChem periodictable JSON snapshot.")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()

    dataset = build_dataset(args.source_json)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(dataset, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    edge_counts: dict[str, int] = {}
    for edge in dataset["edges"]:
        edge_counts[edge["rel"]] = edge_counts.get(edge["rel"], 0) + 1
    edge_summary = ", ".join(f"{count} {rel}" for rel, count in sorted(edge_counts.items()))
    print(
        f"Wrote {args.output} with {len(dataset['elements'])} elements, "
        f"{len(dataset['minerals'])} minerals, and {len(dataset['edges'])} edges ({edge_summary})."
    )


if __name__ == "__main__":
    main()
