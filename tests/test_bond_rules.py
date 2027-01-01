"""Bond rules (OPR.0.3.1.3): ``cordero_scaled`` frozen by the v0.3.0 oracle, ``pyykko_scaled`` equal to
Eta-TSOpt's ``covalent_graph``, the rule registry and its errors (mission R4, R5, R7, R9; US1, US4,
US6, US7)."""

from __future__ import annotations

import ast
import math
import os
import pickle
import subprocess
import sys
import time
import tracemalloc
from pathlib import Path

import _bond_sets as sets
import numpy as np
import pytest
from _geometry_builders import FIXTURES
from oracles import tsopt_covalent_graph as tsopt
from oracles.chemkit_v030_infer_bonds import v030_infer_bonds

import eta_chemkit
from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.elements import covalent_radius
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.geom import BOND_RULES, BondRule, infer_bonds
from eta_chemkit.geom import mapping as _mapping

INPUT = ErrorCode.INVALID_GEOMETRY_INPUT
MISSING = ErrorCode.MISSING_ELEMENT_DATA
ROOT = Path(__file__).resolve().parent.parent

# Scales the v0.3.0 tests pass to ``infer_bonds`` (1.20 is the default), plus the unit value.
V030_SCALES = (1.20, 1.0, 0.5, 2.5, 12.0)


def _code(info) -> ErrorCode:
    return info.value.payload.error_code


def _builder_assets() -> list[tuple[str, ChemicalAsset]]:
    return [(name, build().asset) for name, build in sorted(FIXTURES.items())]


def _edges(bonds) -> frozenset[tuple[int, int]]:
    return frozenset((b.i, b.j) for b in bonds)


def _tsopt_edges(asset: ChemicalAsset) -> frozenset[tuple[int, int]]:
    return tsopt.covalent_graph(asset.symbols, asset.coords_array())


# ---- the sets are pinned ---------------------------------------------------------------------

# (atom count, x of the first atom, x of the last atom) of the first structure of each set.
PINS = {
    "seeded_boxes": (78, 2.4406815928279624, 1.149835602614969),
    "h_clusters": (3, 0.0, 1.493269115499103),
    "cordero_boundary": (2, 0.0, 1.8239999999999996),
    "pyykko_boundary": (2, 0.0, 1.95),
    "cap": (2, 0.0, 5.44),
}


def _first(name: str) -> ChemicalAsset:
    return {
        "seeded_boxes": lambda: sets.seeded_boxes()[0],
        "h_clusters": lambda: sets.h_clusters()[0],
        "cordero_boundary": lambda: sets.cordero_boundary_set()[0],
        "pyykko_boundary": lambda: sets.pyykko_boundary_set()[0],
        "cap": lambda: sets.cap_set()[0],
    }[name]()


@pytest.mark.parametrize("name", sorted(PINS))
def test_the_first_structure_of_each_set_is_pinned(name):
    asset = _first(name)
    xyz = asset.coords_array()
    got = (len(asset.symbols), float(xyz[0, 0]), float(xyz[-1, 0]))
    assert got == pytest.approx(PINS[name], abs=1e-12), (name, got)


def test_the_set_sizes_and_shapes():
    boxes = sets.seeded_boxes()
    assert len(boxes) == 200 and all(10 <= len(a.symbols) <= 120 for a in boxes)
    clusters = sets.h_clusters()
    assert len(clusters) == 200
    for k, asset in enumerate(clusters):
        hs = [i for i, s in enumerate(asset.symbols) if s == "H"]
        assert 2 <= len(hs) <= 6
        xyz = asset.coords_array()[hs]
        gaps = [
            float(np.linalg.norm(xyz[a] - xyz[b]))
            for a in range(len(hs))
            for b in range(a)
        ]
        if k % 5 == 0:
            assert asset.symbols[0] in sets.METALS and len(hs) == 2
            assert min(gaps) == pytest.approx(0.74)
        else:
            assert all(0.5 - 1e-9 <= g <= 1.3 + 1e-9 for g in gaps), (k, gaps)
    assert len(sets.cap_set()) == 4


def test_sets_are_deterministic():
    assert sets.seeded_boxes(3) == sets.seeded_boxes(3)
    assert sets.h_clusters(7) == sets.h_clusters(7)


def _bonded_fraction(asset: ChemicalAsset) -> float:
    n = len(asset.symbols)
    return len(infer_bonds(asset)) / (n * (n - 1) / 2)


def test_the_boxes_are_about_twenty_percent_bonded():
    fractions = [_bonded_fraction(a) for a in sets.seeded_boxes()]
    assert 0.1 < sum(fractions) / len(fractions) < 0.4


# ---- R4 / US1: cordero_scaled is v0.3.0, bit for bit ------------------------------------------


def _all_sets() -> list[tuple[str, ChemicalAsset]]:
    out = _builder_assets()
    out += [(f"box{k}", a) for k, a in enumerate(sets.seeded_boxes())]
    out += [(f"hcl{k}", a) for k, a in enumerate(sets.h_clusters())]
    out += [
        (f"cordero_boundary{k}", a) for k, a in enumerate(sets.cordero_boundary_set())
    ]
    out += [
        (f"pyykko_boundary{k}", a) for k, a in enumerate(sets.pyykko_boundary_set())
    ]
    out += [(f"cap{k}", a) for k, a in enumerate(sets.cap_set())]
    return out


def test_cordero_scaled_equals_the_v030_oracle_on_every_set_and_scale():
    checked = 0
    differing = 0
    for _name, asset in _all_sets():
        expected = v030_infer_bonds(asset)
        for got in (
            infer_bonds(asset),
            infer_bonds(asset, None),
            infer_bonds(asset, rule="cordero_scaled"),
            infer_bonds(asset, 1.20),
            infer_bonds(asset, 1.20, rule="cordero_scaled"),
        ):
            differing += got != expected
        for scale in V030_SCALES:
            expected_s = v030_infer_bonds(asset, scale)
            differing += infer_bonds(asset, scale) != expected_s
            differing += infer_bonds(asset, scale, rule="cordero_scaled") != expected_s
        checked += 1
    assert differing == 0
    assert (
        checked > 500
    )  # builders, 200 boxes, 200 H clusters, both boundary sets, the cap set


def test_the_cordero_boundary_pairs_bond_at_the_exact_limit_and_not_one_ulp_beyond():
    assets = sets.cordero_boundary_set()
    pairs = sets.builder_element_pairs()
    assert len(assets) == 3 * len(pairs) and len(pairs) > 10
    for n, (a, b) in enumerate(pairs):
        below, at, above = assets[3 * n : 3 * n + 3]
        limit = 1.20 * (covalent_radius(a) + covalent_radius(b))
        length = float(at.coords_array()[1, 0])
        assert (
            length * length <= limit * limit
        )  # the precondition the generator searched for
        assert not float(np.nextafter(length, math.inf)) ** 2 <= limit * limit
        assert _edges(infer_bonds(below)) == {(0, 1)}
        assert _edges(infer_bonds(at)) == {(0, 1)}
        assert _edges(infer_bonds(above)) == set()
        assert (
            float(below.coords_array()[1, 0])
            < length
            < float(above.coords_array()[1, 0])
        )


def test_the_default_call_is_the_cordero_rule_with_its_own_factor():
    asset = sets.seeded_boxes(1)[0]
    assert infer_bonds(asset) == infer_bonds(asset, None) == infer_bonds(asset, 1.2)
    assert BOND_RULES["cordero_scaled"].factor == 1.20
    assert infer_bonds(asset, 2.0) != infer_bonds(asset)


# ---- US4 / R9: pyykko_scaled equals Eta-TSOpt's covalent_graph ----------------------------------


def test_pyykko_scaled_equals_the_tsopt_oracle_on_every_set():
    count = 0
    for name, asset in _all_sets():
        got = infer_bonds(asset, rule="pyykko_scaled")
        assert _edges(got) == _tsopt_edges(asset), name
        assert got == infer_bonds(asset, 1.30, rule="pyykko_scaled")
        assert [(b.i, b.j) for b in got] == sorted((b.i, b.j) for b in got)
        assert all(b.i < b.j and b.order == 1.0 for b in got)
        count += 1
    assert count > 400


def test_pyykko_scale_overrides_the_factor(monkeypatch):
    asset = sets.seeded_boxes(1)[0]
    monkeypatch.setattr(tsopt, "COVALENT_FACTOR", 1.7)
    assert _edges(infer_bonds(asset, 1.7, rule="pyykko_scaled")) == _tsopt_edges(asset)
    assert infer_bonds(asset, 1.7, rule="pyykko_scaled") != infer_bonds(
        asset, rule="pyykko_scaled"
    )


def test_pyykko_blocks_equal_direct(monkeypatch):
    asset = sets.seeded_boxes()[5]
    monkeypatch.setattr(_mapping, "_BOND_BLOCK_ROWS", 7)
    assert _edges(infer_bonds(asset, rule="pyykko_scaled")) == _tsopt_edges(asset)
    assert _edges(infer_bonds(asset)) == _edges(v030_infer_bonds(asset))


def test_pyykko_distance_equals_numpy_norm_bit_for_bit_on_the_boundary_and_box_pairs():
    # R9: numpy's reduction order in ``np.linalg.norm(diff, axis=1)`` is what the blocked per-axis
    # form reproduces; a change in numpy fails here instead of moving graphs silently.
    for asset in [*sets.pyykko_boundary_set(), *sets.seeded_boxes(20), *sets.cap_set()]:
        xyz = asset.coords_array()
        n = len(xyz)
        i_idx, j_idx = np.triu_indices(n, k=1)
        norm = np.linalg.norm(xyz[i_idx] - xyz[j_idx], axis=1)
        sq = np.zeros((n, n))
        for axis in range(3):
            diff = xyz[:, axis, None] - xyz[None, :, axis]
            sq += diff * diff
        assert np.array_equal(np.sqrt(sq)[i_idx, j_idx], norm)


def test_the_pyykko_boundary_pairs_bond_at_the_limit_and_not_one_ulp_beyond():
    assets = sets.pyykko_boundary_set()
    pairs = sets.builder_element_pairs()
    assert len(assets) == 3 * len(pairs)
    for n, (a, b) in enumerate(pairs):
        below, at, above = assets[3 * n : 3 * n + 3]
        limit = 1.30 * (
            covalent_radius(a, source="pyykko2009")
            + covalent_radius(b, source="pyykko2009")
        )
        length = float(at.coords_array()[1, 0])
        norm_at = float(
            np.linalg.norm(at.coords_array()[0:1] - at.coords_array()[1:2], axis=1)[0]
        )
        assert (
            norm_at <= limit
        )  # the precondition: TSOpt's own norm is within the limit
        above_norm = float(
            np.linalg.norm(
                above.coords_array()[0:1] - above.coords_array()[1:2], axis=1
            )[0]
        )
        assert above_norm > limit and length < float(above.coords_array()[1, 0])
        for asset, bonded in ((below, True), (at, True), (above, False)):
            expected = {(0, 1)} if bonded else set()
            assert _edges(infer_bonds(asset, rule="pyykko_scaled")) == expected
            assert _tsopt_edges(asset) == expected


def test_the_cap_set_pair_bonds_under_both_scaled_rules():
    # No cap in the scaled rules (the cap belongs to rdkit_connectivity): Cs-Fr is bonded out to
    # 1.2 * (2.44 + 2.60) = 6.05 A (Cordero) and 1.3 * (2.32 + 2.23) = 5.92 A (Pyykko).
    for asset in sets.cap_set():
        assert _edges(infer_bonds(asset)) == {(0, 1)}
        assert _edges(infer_bonds(asset, rule="pyykko_scaled")) == {(0, 1)}


# ---- US6: structured errors ------------------------------------------------------------------


@pytest.mark.parametrize("rule", ["nope", "", "Cordero_scaled", "rdkit_connectivity "])
def test_an_unknown_rule_name_lists_the_registered_names(rule):
    with pytest.raises(ChemKitError) as info:
        infer_bonds(_water(), rule=rule)
    assert _code(info) == INPUT
    message = info.value.payload.message
    assert (
        "cordero_scaled" in message
        and "pyykko_scaled" in message
        and repr(rule) in message
    )
    assert "rdkit_connectivity" in message


@pytest.mark.parametrize(
    "rule", [None, 1, 1.5, b"cordero_scaled", ["cordero_scaled"], ("a",), True]
)
def test_a_rule_that_is_not_a_str_is_invalid_geometry_input(rule):
    with pytest.raises(ChemKitError) as info:
        infer_bonds(_water(), rule=rule)
    assert _code(info) == INPUT and "pyykko_scaled" in info.value.payload.message


@pytest.mark.parametrize("rule", ["cordero_scaled", "pyykko_scaled"])
@pytest.mark.parametrize(
    "bad", [True, False, 0, 0.0, -1.0, float("nan"), float("inf"), "1.2"]
)
def test_scale_faults_are_invalid_geometry_input_under_every_rule(rule, bad):
    with pytest.raises(ChemKitError) as info:
        infer_bonds(_water(), bad, rule=rule)
    assert _code(info) == INPUT


def test_a_scale_whose_squared_limit_overflows_is_an_input_error_under_cordero_only():
    # v0.3.0 squares the limit, so 1e308 overflows and the numeric guard reports it; the
    # pyykko form compares the distance with the limit itself, which does not overflow.
    with pytest.raises(ChemKitError) as info:
        infer_bonds(_water(), 1e308)
    assert _code(info) == INPUT
    assert len(infer_bonds(_water(), 1e308, rule="pyykko_scaled")) == 3


def test_validation_order_is_rule_then_asset_then_scale_then_elements():
    bk = ChemicalAsset.from_symbols(["Bk"], [(0, 0, 0)])
    with pytest.raises(ChemKitError) as info:
        infer_bonds("water", scale=-1, rule="nope")
    assert _code(info) == INPUT and "rule" in info.value.payload.message
    with pytest.raises(ChemKitError) as info:
        infer_bonds("water", scale=-1)
    assert _code(info) == INPUT and "asset" in info.value.payload.message
    with pytest.raises(ChemKitError) as info:
        infer_bonds(bk, scale=-1)
    assert _code(info) == INPUT and "scale" in info.value.payload.message


def test_an_element_without_a_radius_in_the_rules_source_names_every_atom_first():
    asset = ChemicalAsset.from_symbols(
        ["C", "Bk", "C", "Og", "H"],
        [(0, 0, 0), (1e9, 0, 0), (2, 0, 0), (3e9, 0, 0), (4, 0, 0)],
    )
    with pytest.raises(ChemKitError) as info:
        infer_bonds(asset)
    assert _code(info) == MISSING
    assert info.value.payload.offending_atom_indices == (1, 3)
    assert "[1, 3]" in info.value.payload.message
    # Pyykko holds Z 1-118, so the same asset is a valid input there.
    assert _edges(infer_bonds(asset, rule="pyykko_scaled")) == _tsopt_edges(asset)


def test_the_default_scale_none_is_valid_and_an_explicit_scale_still_overrides():
    water = _water()
    assert infer_bonds(water, None) == infer_bonds(water)
    assert infer_bonds(water, 0.1) == ()
    assert len(infer_bonds(water, 5.0, rule="pyykko_scaled")) == 3


# ---- US7: BondRule and BOND_RULES ------------------------------------------------------------

FIELDS = {
    "name", "radius_source", "metal_variant", "form", "factor", "min_distance", "max_distance",
    "hydrogen_pass", "precision", "citation",
}  # fmt: skip


def test_bond_rule_fields_and_the_registered_values():
    assert set(BondRule.model_fields) == FIELDS
    assert set(BOND_RULES) == {"cordero_scaled", "pyykko_scaled", "rdkit_connectivity"}
    cordero, pyykko = BOND_RULES["cordero_scaled"], BOND_RULES["pyykko_scaled"]
    assert (cordero.name, cordero.radius_source, cordero.factor) == (
        "cordero_scaled",
        "cordero2008",
        1.20,
    )
    assert (pyykko.name, pyykko.radius_source, pyykko.factor) == (
        "pyykko_scaled",
        "pyykko2009",
        1.30,
    )
    for rule in (cordero, pyykko):
        assert rule.metal_variant is None and rule.form == "scaled"
        assert rule.min_distance is None and rule.max_distance is None
        assert (rule.hydrogen_pass, rule.precision) == ("none", "float64")
        assert rule.citation
    assert "Cordero" in cordero.citation and "10.1039/b801115j" in cordero.citation
    assert (
        "Eta-TSOpt 56a8b81" in pyykko.citation
        and "10.1002/chem.200800987" in pyykko.citation
    )


def test_bond_rules_is_read_only():
    with pytest.raises(TypeError):
        BOND_RULES["x"] = BOND_RULES["cordero_scaled"]
    with pytest.raises(TypeError):
        del BOND_RULES["cordero_scaled"]
    with pytest.raises(Exception):  # noqa: B017 - a frozen model refuses assignment
        BOND_RULES["cordero_scaled"].factor = 2.0


def test_bond_rules_pickle_round_trip_and_hash():
    for name, rule in BOND_RULES.items():
        again = pickle.loads(pickle.dumps(rule))
        assert again == rule and hash(again) == hash(rule) and again is not rule, name
    assert pickle.loads(pickle.dumps(BOND_RULES)) == BOND_RULES
    assert BOND_RULES["cordero_scaled"] != BOND_RULES["pyykko_scaled"]
    assert len({BOND_RULES["cordero_scaled"], BOND_RULES["pyykko_scaled"]}) == 2


def test_a_bad_bond_rule_value_is_rejected():
    fields = BOND_RULES["cordero_scaled"].model_dump()
    with pytest.raises(Exception):  # noqa: B017 - pydantic's validation error
        BondRule(**{**fields, "form": "other"})
    with pytest.raises(Exception):  # noqa: B017
        BondRule(**{**fields, "hydrogen_pass": "yes"})


def test_the_top_level_exports_no_geom_name():
    assert not {"BondRule", "BOND_RULES", "infer_bonds"} & set(eta_chemkit.__all__)


# ---- US5 / R8: rdkit_connectivity, hand-derived literals (live agreement: tests/rdkit_check) -----


@pytest.mark.parametrize("name", sorted(sets.RDKIT_CASES))
def test_rdkit_connectivity_synthetic_cases(name):
    # The derivation of each literal is the comment above it in tests/_bond_sets.py.
    asset, expected = sets.rdkit_cases()[name]
    got = infer_bonds(asset, rule="rdkit_connectivity")
    assert _edges(got) == expected, name
    assert all(b.i < b.j and b.order == 1.0 for b in got)
    assert [(b.i, b.j) for b in got] == sorted((b.i, b.j) for b in got)
    assert got == infer_bonds(asset, rule="rdkit_connectivity")


def _pair(a: str, b: str, length: float):
    return (ChemicalAsset.from_symbols([a, b], [(0.0, 0.0, 0.0), (length, 0.0, 0.0)]),)


def test_rdkit_connectivity_rule_fields():
    rule = BOND_RULES["rdkit_connectivity"]
    assert (rule.name, rule.radius_source, rule.metal_variant) == (
        "rdkit_connectivity", "cordero2008", "l.s.",
    )  # fmt: skip
    assert (rule.form, rule.factor, rule.min_distance, rule.max_distance) == (
        "additive", 0.45, 0.40, 5.45,
    )  # fmt: skip
    assert (rule.hydrogen_pass, rule.precision) == (
        "rdkit_quick_remove",
        "float32_widened",
    )
    assert "Release_2026_09_2" in rule.citation and "BSD-3-Clause" in rule.citation
    assert (
        "DetermineConnectivity" in rule.citation and "ConnectTheDots" in rule.citation
    )
    assert (
        "V (Cordero 1.53, RDKit 1.52)" in rule.citation
        and "Ra (2.21, 2.20)" in rule.citation
    )


def test_rdkit_connectivity_lookup_is_low_spin_only_where_a_row_exists():
    # Mn, Fe, Co take l.s.; every other element its default row (not a silent fallback: the rule).
    # C-C at 1.95 is bonded (reach 1.97) and Mn-C at 2.4 (1.39 + 0.76 + 0.45 = 2.60; h.s. reach 2.82)
    # is bonded, at 2.7 it is beyond l.s. but inside h.s.
    assert _edges(infer_bonds(*_pair("C", "C", 1.95), rule="rdkit_connectivity")) == {
        (0, 1)
    }
    assert _edges(infer_bonds(*_pair("Mn", "C", 2.4), rule="rdkit_connectivity")) == {
        (0, 1)
    }
    assert (
        _edges(infer_bonds(*_pair("Mn", "C", 2.7), rule="rdkit_connectivity")) == set()
    )
    assert _edges(infer_bonds(*_pair("Mn", "C", 2.7), rule="cordero_scaled")) == {
        (0, 1)
    }


@pytest.mark.parametrize("scale", [1.2, 0.45, 1, 0.0, -1.0, float("nan"), "x", True])
def test_scale_with_rdkit_connectivity_is_invalid_geometry_input(scale):
    with pytest.raises(ChemKitError) as info:
        infer_bonds(_water(), scale, rule="rdkit_connectivity")
    assert _code(info) == INPUT and "scale" in info.value.payload.message


def test_scale_none_is_the_rules_own_extension():
    assert infer_bonds(_water(), None, rule="rdkit_connectivity") == infer_bonds(
        _water(), rule="rdkit_connectivity"
    )
    assert _edges(infer_bonds(_water(), rule="rdkit_connectivity")) == {(0, 1), (0, 2)}


def test_z_97_to_118_raise_missing_element_data_naming_every_atom_before_any_distance():
    asset = ChemicalAsset.from_symbols(
        ["C", "Bk", "C", "Og", "H", "Cf"],
        [(0, 0, 0), (1e300, 0, 0), (2, 0, 0), (-1e300, 1e300, 0), (4, 0, 0), (5, 0, 0)],
    )
    with pytest.raises(ChemKitError) as info:
        infer_bonds(asset, rule="rdkit_connectivity")
    assert _code(info) == MISSING
    assert info.value.payload.offending_atom_indices == (1, 3, 5)
    assert "[1, 3, 5]" in info.value.payload.message


def test_coordinates_beyond_the_hash_key_range_are_an_input_error_not_a_wrap():
    asset = ChemicalAsset.from_symbols(["C", "C"], [(0.0, 0.0, 0.0), (5.0e9, 0.0, 0.0)])
    with pytest.raises(ChemKitError) as info:
        infer_bonds(asset, rule="rdkit_connectivity")
    assert _code(info) == INPUT and "[1]" in info.value.payload.message
    assert infer_bonds(asset) == ()


def test_rdkit_connectivity_is_deterministic_and_leaves_the_asset_alone():
    for asset in [
        *sets.h_clusters(10),
        *sets.order_lattices(10),
        *sets.seeded_boxes(5),
    ]:
        before = asset.model_copy()
        got = infer_bonds(asset, rule="rdkit_connectivity")
        assert got == infer_bonds(asset, rule="rdkit_connectivity") and asset == before


def test_rdkit_boundary_set_preconditions_in_the_pair_test_itself():
    assets = sets.rdkit_boundary_set()
    assert len(assets) % 3 == 0 and len(assets) >= 3 * 27
    for k in range(0, len(assets), 3):
        below, at, above = assets[k : k + 3]
        assert [_edges(infer_bonds(a, rule="rdkit_connectivity")) for a in (below, at, above)] == [
            {(0, 1)}, {(0, 1)}, set(),
        ], k  # fmt: skip


def test_the_rdkit_sets_are_deterministic_and_sized():
    assert (
        sets.order_lattices(5) == sets.order_lattices(5)
        and len(sets.order_lattices()) == 60
    )
    assert sets.rdkit_boundary_set() == sets.rdkit_boundary_set()


# ---- R1 / R8: RDKit is never part of the package -----------------------------------------------


def test_no_module_under_src_imports_rdkit():
    offenders = []
    for path in sorted((ROOT / "src" / "eta_chemkit").rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            if any(n == "rdkit" or n.startswith("rdkit.") for n in names):
                offenders.append(str(path.relative_to(ROOT)))
    assert offenders == []


def test_importing_the_package_leaves_rdkit_out_of_sys_modules():
    code = (
        "import sys, eta_chemkit, eta_chemkit.geom;"
        "assert not any(m == 'rdkit' or m.startswith('rdkit.') for m in sys.modules)"
    )
    subprocess.run([sys.executable, "-I", "-c", code], check=True)


# ---- informational: the 1e4-atom run per rule --------------------------------------------------


@pytest.mark.skipif(
    not os.environ.get("ETA_CHEMKIT_BENCH"), reason="informational 1e4-atom run"
)
@pytest.mark.parametrize(
    "rule", ["cordero_scaled", "pyykko_scaled", "rdkit_connectivity"]
)
def test_ten_thousand_atoms_per_rule_informational(rule):
    rng = np.random.default_rng(20261230)
    n = 10_000
    z = rng.integers(1, 37, size=n)
    symbols = [eta_chemkit.core.elements.z_to_symbol(int(k)) for k in z]
    asset = ChemicalAsset.from_symbols(
        symbols, rng.uniform(-50, 50, size=(n, 3)).tolist()
    )
    tracemalloc.start()
    t0 = time.perf_counter()
    bonds = infer_bonds(asset, rule=rule)
    wall = time.perf_counter() - t0
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    print(
        f"BENCH rule={rule} n={n} bonds={len(bonds)} wall_s={wall:.2f} peak_mb={peak / 1e6:.1f}"
    )


def _water() -> ChemicalAsset:
    return ChemicalAsset.from_symbols(
        ["O", "H", "H"], [(0.0, 0.0, 0.0), (0.757, 0.586, 0.0), (-0.757, 0.586, 0.0)]
    )
