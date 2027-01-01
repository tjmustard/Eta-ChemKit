"""OPR.0.4.0.6: ``diff_topology``, ``TopologyDiffResult`` and ``TIERS`` (mission release-0.4.0, R4, R10, R15, R16)."""

from __future__ import annotations

import pickle
import time
import tracemalloc

import _geometry_builders as gb
import _validator_fixtures as fx
import pytest
from pydantic import ValidationError

import eta_chemkit.validators.topology_diff as td
from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.core.permutations import IndexPermutation
from eta_chemkit.validators import TIERS, TopologyDiffResult, diff_topology
from eta_chemkit.validators import __all__ as validators_all
from eta_chemkit.validators._isomorphism import Budget, Graph


def _raises(code, *args, **kwargs):
    with pytest.raises(ChemKitError) as info:
        diff_topology(*args, **kwargs)
    assert info.value.payload.error_code == code
    return info.value


def _codes(result):
    return [p.error_code for p in result.issues]


def _cyclopentane_with_swapped_h():
    fixture = gb.FIXTURES["cyclopentane"]()
    asset = fixture.asset

    def h_of(carbon):
        return min(
            (b if a == carbon else a)
            for a, b in fixture.bonds
            if carbon in (a, b) and asset.symbols[b if a == carbon else a] == "H"
        )

    a, b = h_of(fixture.ring_atoms[0]), h_of(fixture.ring_atoms[1])
    return asset, fx.swap_atoms(asset, a, b), (a, b)


def _relabel_checks(before, after, result, bonds="infer"):
    """R9/R16: the map carries before's edges onto after's, and at equal order only terminals move."""
    assert result.tier == "EQUIVALENT_RELABELED"
    pi = dict(result.permutation_map)
    e1, e2 = (
        td._edges(before, bonds, "cordero_scaled", None),
        td._edges(after, bonds, "cordero_scaled", None),
    )
    mapped = {tuple(sorted((pi[i], pi[j]))): o for (i, j), o in e1.items()}
    assert mapped == e2
    assert [after.symbols[pi[i]] for i in range(len(pi))] == list(before.symbols)
    assert result.moved_atoms == tuple(sorted(i for i, j in pi.items() if i != j))
    assert isinstance(result.permutation, IndexPermutation)
    assert result.permutation == IndexPermutation.from_mapping(pi)
    if tuple(before.atomic_numbers) == tuple(after.atomic_numbers):
        degree = {}
        for i, j in e1:
            degree[i] = degree.get(i, 0) + 1
            degree[j] = degree.get(j, 0) + 1
        for v in result.moved_atoms:
            assert before.symbols[v] == "H" or degree.get(v, 0) == 1
    assert sum(p.error_code == "ATOMS_RELABELED" for p in result.issues) == 1
    assert result.stereo_unjudged == ()


# ---- US8: identical by index --------------------------------------------------------------------


def test_unchanged_structure_and_a_pure_methyl_rotation_are_identical_indexed():
    ethane = fx.ethane_geometry()
    for after in (ethane, fx.ethane_methyl_rotation()):
        r = diff_topology(ethane, after)
        assert (r.tier, r.severity) == ("IDENTICAL_INDEXED", "INFO")
        assert r.permutation_map is None and r.permutation is None
        assert r.moved_atoms == () and r.moiety_note is None and r.issues == ()
        assert r.broken_bonds == r.formed_bonds == r.changed_orders == ()
        assert r.offending_atom_indices == () and r.stereo_unjudged == ()
        assert r.graph_compared is True and r.bond_source == "cordero_scaled"
    assert fx.ethane_methyl_rotation().coords != ethane.coords  # it is a real rotation


def test_identical_under_asset_bonds_needs_equal_orders_by_float_equality():
    a = fx.benzene()
    assert diff_topology(a, a, bonds="asset").tier == "IDENTICAL_INDEXED"
    assert diff_topology(a, a, bonds="asset").bond_source == "asset"


# ---- US9: equivalent relabellings ---------------------------------------------------------------


def test_cyclopentane_h_swap_is_equivalent_relabeled_with_a_moiety_note():
    before, after, (a, b) = _cyclopentane_with_swapped_h()
    r = diff_topology(before, after)
    assert (r.severity, r.moved_atoms) == ("WARNING", (a, b))
    assert dict(r.permutation_map)[a] == b and dict(r.permutation_map)[b] == a
    assert r.moiety_note == f"H {a} (on C 0) <-> H {b} (on C 1): equivalent sites"
    assert _codes(r) == ["ATOMS_RELABELED"]
    assert (
        r.issues[0].offending_atom_indices == (a, b)
        and r.issues[0].severity == "WARNING"
    )
    assert r.offending_atom_indices == ()  # the relabelled atoms are not offending
    _relabel_checks(before, after, r)


def test_ethane_methyl_exchange_is_equivalent_relabeled():
    before, after = fx.ethane_geometry(), fx.ethane_methyl_exchange()
    r = diff_topology(before, after)
    assert r.severity == "WARNING" and r.moved_atoms == (2, 5)
    assert r.moiety_note == "H 2 (on C 0) <-> H 5 (on C 1): equivalent sites"
    _relabel_checks(before, after, r)


def test_two_swaps_give_two_clauses_in_ascending_order_and_a_cycle_gets_an_arrow_chain():
    asset = gb.FIXTURES["cyclopentane"]().asset
    fixture = gb.FIXTURES["cyclopentane"]()

    def h_of(carbon):
        return min(
            (b if a == carbon else a)
            for a, b in fixture.bonds
            if carbon in (a, b) and asset.symbols[b if a == carbon else a] == "H"
        )

    a0, a1, a2, a3 = (h_of(c) for c in fixture.ring_atoms[:4])
    after = fx.swap_atoms(fx.swap_atoms(asset, a2, a3), a0, a1)
    r = diff_topology(asset, after)
    assert r.moiety_note == (
        f"H {a0} (on C 0) <-> H {a1} (on C 1): equivalent sites; "
        f"H {a2} (on C 2) <-> H {a3} (on C 3): equivalent sites"
    )
    _relabel_checks(asset, after, r)
    # three H of one cyclopropane trade carbons in a cycle
    bonds = [(0, 1, 1.0), (1, 2, 1.0), (0, 2, 1.0)]
    c_h = [(0, 3), (0, 4), (1, 5), (1, 6), (2, 7), (2, 8)]
    sym = ["C"] * 3 + ["H"] * 6
    zs = [6] * 3 + [1] * 6
    before = fx.bonded_asset(sym, zs, bonds + [(c, h, 1.0) for c, h in c_h])
    moved = {3: 1, 5: 2, 7: 0}  # H 3 to C 1, H 5 to C 2, H 7 to C 0
    edges = [(moved.get(h, c), h, 1.0) for c, h in c_h]
    after = fx.bonded_asset(sym, zs, bonds + edges)
    r = diff_topology(before, after, bonds="asset")
    assert r.moiety_note == (
        "H 3 (on C 0) -> H 7 (on C 2) -> H 5 (on C 1) -> H 3 (on C 0): equivalent sites"
    )
    _relabel_checks(before, after, r, "asset")


def test_a_water_box_h_swap_is_matched_fragment_by_fragment():
    box = fx.water_box(3)
    # water 0 is atoms 0-2 and water 1 atoms 3-5: H 1 and H 4 trade oxygens
    bonds = [(b.i, b.j, b.order) for b in box.bonds]
    swapped = [
        (0, 4, 1.0)
        if (i, j) == (0, 1)
        else (3, 1, 1.0)
        if (i, j) == (3, 4)
        else (i, j, o)
        for i, j, o in bonds
    ]
    after = fx.bonded_asset(list(box.symbols), list(box.atomic_numbers), swapped)
    r = diff_topology(box, after, bonds="asset")
    assert r.moved_atoms == (1, 4)
    _relabel_checks(box, after, r, "asset")


def test_engine_reorders_are_equivalent_relabeled_with_heavy_atoms_moved():
    glycine = fx.to_asset(fx.glycine())
    cyclopentane = gb.FIXTURES["cyclopentane"]().asset
    for asset in (glycine, cyclopentane):
        after = fx.relabel(asset, 1)
        assert tuple(after.atomic_numbers) != tuple(asset.atomic_numbers)
        r = diff_topology(asset, after)
        _relabel_checks(asset, after, r)
        n = len(asset.symbols)
        assert (
            r.moiety_note
            == f"atom order changed: {len(r.moved_atoms)} of {n} atoms moved"
        )
        heavy = [i for i in r.moved_atoms if asset.symbols[i] != "H"]
        assert heavy  # heavy atoms may move here (R4)
    for asset in (fx.neopentane(), fx.alkane(20), fx.decalin()):
        after = fx.relabel(asset, 2)
        assert tuple(after.atomic_numbers) != tuple(asset.atomic_numbers)
        _relabel_checks(
            asset, after, diff_topology(asset, after, bonds="asset"), "asset"
        )


def test_relabelled_result_keeps_its_tier_for_every_relabelling():
    base = fx.decalin()
    for k in range(4):
        r = diff_topology(base, fx.relabel(base, k), bonds="asset")
        assert r.tier in ("IDENTICAL_INDEXED", "EQUIVALENT_RELABELED")
        if r.tier == "EQUIVALENT_RELABELED":
            _relabel_checks(base, fx.relabel(base, k), r, "asset")


# ---- US10: real changes -------------------------------------------------------------------------


def test_glycine_proton_transfer_is_chemically_changed_with_the_bond_pairs():
    r = diff_topology(
        fx.to_asset(fx.glycine()), fx.to_asset(fx.glycine(zwitterion=True))
    )
    assert (r.tier, r.severity, r.permutation_map) == (
        "CHEMICALLY_CHANGED",
        "ERROR",
        None,
    )
    assert r.broken_bonds == ((4, 9),) and r.formed_bonds == ((0, 9),)
    assert r.changed_orders == () and r.moved_atoms == () and r.moiety_note is None
    assert r.offending_atom_indices == (0, 4, 9)
    assert _codes(r) == ["BOND_BROKEN", "BOND_FORMED"]
    assert [p.offending_atom_indices for p in r.issues] == [(4, 9), (0, 9)]
    assert all(p.severity == "ERROR" for p in r.issues)
    assert r.graph_compared is True and r.stereo_unjudged == ()


def test_semibullvalene_like_cope_is_chemically_changed_with_index_level_bonds():
    before, after = fx.cope_before(), fx.cope_after()
    assert tuple(before.atomic_numbers) == tuple(after.atomic_numbers)
    r = diff_topology(before, after, bonds="asset")
    assert (r.tier, r.permutation_map) == ("CHEMICALLY_CHANGED", None)
    assert r.broken_bonds == ((1, 7),) and r.formed_bonds == ((3, 5),)
    assert r.changed_orders == (
        (1, 2, 1.0, 2.0),
        (2, 3, 2.0, 1.0),
        (5, 6, 2.0, 1.0),
        (6, 7, 1.0, 2.0),
    )
    assert _codes(r) == ["BOND_BROKEN", "BOND_FORMED", "BOND_ORDER_CHANGED"]
    assert r.offending_atom_indices == (1, 2, 3, 5, 6, 7)
    # the graphs are isomorphic through a heavy-atom automorphism: the engine finds one unpinned
    from eta_chemkit.validators._isomorphism import find_isomorphism

    g = lambda a: Graph.from_parts(
        a.atomic_numbers, [(b.i, b.j, b.order) for b in a.bonds]
    )
    assert find_isomorphism(g(before), g(after)) is not None


def test_a_lost_fragment_adds_fragment_count_changed():
    r = diff_topology(fx.methanol(), fx.methanol_stretched())
    assert r.tier == "CHEMICALLY_CHANGED" and r.broken_bonds == ((0, 1),)
    assert _codes(r) == ["BOND_BROKEN", "FRAGMENT_COUNT_CHANGED"]
    assert r.issues[1].severity == "ERROR" and r.formed_bonds == ()


def test_composition_returns_at_once_without_comparing_graphs():
    glycine = fx.to_asset(fx.glycine())
    fewer = ChemicalAsset.model_validate(
        {
            "symbols": list(glycine.symbols[:-1]),
            "atomic_numbers": list(glycine.atomic_numbers[:-1]),
            "coords": [tuple(c) for c in glycine.coords[:-1]],
        }
    )
    r = diff_topology(glycine, fewer)
    assert (r.tier, r.severity) == ("CHEMICALLY_CHANGED", "ERROR")
    assert _codes(r) == ["COMPOSITION_CHANGED"] and r.graph_compared is False
    assert (
        r.broken_bonds
        == r.formed_bonds
        == r.changed_orders
        == r.offending_atom_indices
        == ()
    )
    assert r.moved_atoms == () and r.permutation_map is None
    # the same count with another element multiset is a composition change too
    other = fx.bonded_asset(["N", "H", "H"], [7, 1, 1], [(0, 1, 1.0), (0, 2, 1.0)])
    assert _codes(diff_topology(fx.water(), other, bonds="asset")) == [
        "COMPOSITION_CHANGED"
    ]
    # with a charge change too it carries both codes and still returns at once
    charged = fx.with_state(fewer, 1, 2)
    r2 = diff_topology(glycine, charged)
    assert (
        _codes(r2) == ["CHARGE_STATE_CHANGED", "COMPOSITION_CHANGED"]
        and not r2.graph_compared
    )


def test_charge_and_multiplicity_changes_are_their_own_code():
    water = fx.to_asset(fx.h2o())
    cation = fx.with_state(water, 1, 2)
    r = diff_topology(water, cation)
    assert (r.tier, _codes(r), r.graph_compared) == (
        "CHEMICALLY_CHANGED",
        ["CHARGE_STATE_CHANGED"],
        True,
    )
    assert r.broken_bonds == r.formed_bonds == () and r.permutation_map is None
    # a multiplicity-only change on an identical graph: that code is the only issue
    triplet = fx.with_state(water, 0, 3)
    r = diff_topology(water, triplet)
    assert (r.tier, r.severity, _codes(r)) == (
        "CHEMICALLY_CHANGED",
        "ERROR",
        ["CHARGE_STATE_CHANGED"],
    )
    assert r.offending_atom_indices == ()
    # a relabelling with a state change stays reported, and the tier is forced
    ethane = fx.ethane_geometry()
    r = diff_topology(ethane, fx.with_state(fx.ethane_methyl_exchange(), 1, 2))
    assert r.tier == "CHEMICALLY_CHANGED" and r.permutation_map is None
    assert _codes(r) == [
        "ATOMS_RELABELED",
        "CHARGE_STATE_CHANGED",
    ] and r.moved_atoms == (2, 5)


def test_decalin_vs_bicyclopentyl_at_equal_order_and_reordered():
    r = diff_topology(fx.decalin(), fx.bicyclopentyl(), bonds="asset")
    assert (r.tier, r.permutation_map) == ("CHEMICALLY_CHANGED", None)
    assert (
        r.broken_bonds
        and r.formed_bonds
        and _codes(r) == ["BOND_BROKEN", "BOND_FORMED"]
    )
    reordered = fx.bicyclopentyl_reordered(1)
    assert tuple(reordered.atomic_numbers) != tuple(fx.decalin().atomic_numbers)
    r = diff_topology(fx.decalin(), reordered, bonds="asset")
    assert (r.tier, _codes(r)) == ("CHEMICALLY_CHANGED", ["TOPOLOGY_CHANGED"])
    assert (
        r.broken_bonds
        == r.formed_bonds
        == r.changed_orders
        == r.offending_atom_indices
        == ()
    )
    assert "no isomorphism" in r.issues[0].message and "asset" in r.issues[0].message


def test_an_asset_order_change_is_in_changed_orders():
    before = fx.bonded_asset(
        ["C", "C", "H", "H", "H", "H"],
        [6, 6, 1, 1, 1, 1],
        [(0, 1, 1.0), (0, 2, 1.0), (0, 3, 1.0), (1, 4, 1.0), (1, 5, 1.0)],
    )
    after = fx.bonded_asset(
        ["C", "C", "H", "H", "H", "H"],
        [6, 6, 1, 1, 1, 1],
        [(0, 1, 2.0), (0, 2, 1.0), (0, 3, 1.0), (1, 4, 1.0), (1, 5, 1.0)],
    )
    r = diff_topology(before, after, bonds="asset")
    assert r.tier == "CHEMICALLY_CHANGED" and r.changed_orders == ((0, 1, 1.0, 2.0),)
    assert _codes(r) == ["BOND_ORDER_CHANGED"] and r.offending_atom_indices == (0, 1)
    assert r.broken_bonds == r.formed_bonds == ()
    # under inferred bonds every order is 1.0 and nothing is reported as an order change
    assert (
        diff_topology(
            fx.ethane_geometry(), fx.ethane_geometry(), bonds="infer"
        ).changed_orders
        == ()
    )


def test_a_homonuclear_reorder_is_chemically_changed_by_r4():
    """C60 is all carbon: a reorder keeps the element sequence, so R4 pins every degree-3 atom."""
    c60 = fx.c60()
    after = fx.relabel(c60, 1)
    assert tuple(after.atomic_numbers) == tuple(c60.atomic_numbers)
    r = diff_topology(c60, after, bonds="asset")
    assert (
        r.tier == "CHEMICALLY_CHANGED" and r.broken_bonds and r.permutation_map is None
    )


def test_fragment_matching_reports_unmatched_fragments_and_pins_across_fragments():
    before = fx.assembled([fx.water(), fx.methane()])
    methanol = fx.bonded_asset(
        ["C", "O", "H", "H", "H", "H"],
        [6, 8, 1, 1, 1, 1],
        [(0, 1, 1.0), (0, 2, 1.0), (0, 3, 1.0), (0, 4, 1.0), (1, 5, 1.0)],
    )
    after = fx.assembled([methanol, fx.h2()])
    assert tuple(sorted(before.atomic_numbers)) == tuple(sorted(after.atomic_numbers))
    r = diff_topology(before, after, bonds="asset")
    assert r.tier == "CHEMICALLY_CHANGED" and "TOPOLOGY_CHANGED" in _codes(r)
    assert "FRAGMENT_COUNT_CHANGED" not in _codes(r)
    # _match: a pinned fragment can only map onto the fragment that holds its pinned atoms
    budget = Budget(1000)
    g1 = Graph.from_parts([8, 8, 8], [(0, 1, 1.0)])
    g2 = Graph.from_parts([8, 8, 8], [(1, 2, 1.0)])
    assert (
        td._match(g1, g2, frozenset({0, 1}), budget) is None
    )  # 0 and 1 land in different fragments
    g3 = Graph.from_parts([8, 8, 8, 8], [(0, 1, 1.0), (2, 3, 1.0)])
    g4 = Graph.from_parts([8, 8, 8, 8], [(0, 2, 1.0), (1, 3, 1.0)])
    assert (
        td._match(g3, g4, frozenset({0, 1}), budget) is None
    )  # both pins in one after fragment, or split
    assert td._match(g3, g3, frozenset({0, 1}), budget) == {0: 0, 1: 1, 2: 2, 3: 3}


# ---- US11: determinism and the budget -----------------------------------------------------------


def test_repeated_calls_are_equal_map_included_and_reorder_of_after_is_stable():
    before, after, _ = _cyclopentane_with_swapped_h()
    assert diff_topology(before, after) == diff_topology(before, after)
    for asset in (fx.neopentane(), fx.to_asset(fx.glycine())):
        after = fx.relabel(asset, 1)
        a = diff_topology(asset, after, bonds="asset" if asset.bonds else "infer")
        b = diff_topology(asset, after, bonds="asset" if asset.bonds else "infer")
        assert a == b and dict(a.permutation_map) == dict(b.permutation_map)


def test_a_search_over_budget_raises_and_never_returns_a_tier():
    for asset in (fx.decalin(), fx.neopentane()):
        after = fx.relabel(asset, 1)
        assert tuple(after.atomic_numbers) != tuple(asset.atomic_numbers)
        err = _raises(
            ErrorCode.TOPOLOGY_SEARCH_LIMIT.value,
            asset,
            after,
            bonds="asset",
            search_budget=1,
        )
        assert err.payload.measured_value == 1.0
        assert diff_topology(asset, after, bonds="asset").tier == "EQUIVALENT_RELABELED"


# ---- the stereo hook (slice 07 fills it) --------------------------------------------------------


def test_stereo_hook_is_empty_here_and_called_once_on_the_tier_pi(monkeypatch):
    assert td._stereo_findings(None, None, None, {}, Budget(1)) == ((), ())
    calls = []

    def hook(before, after, g_after, pi, budget):
        calls.append((dict(pi), budget, g_after.n))
        return (), ()

    monkeypatch.setattr(td, "_stereo_findings", hook)
    before, after = fx.ethane_geometry(), fx.ethane_methyl_exchange()
    r = diff_topology(before, after)
    assert (
        len(calls) == 1 and calls[0][0] == dict(r.permutation_map) and calls[0][2] == 8
    )
    assert isinstance(calls[0][1], Budget)
    diff_topology(before, before)
    assert len(calls) == 2 and calls[1][0] == {v: v for v in range(8)}  # the identity
    diff_topology(
        fx.to_asset(fx.glycine()), fx.to_asset(fx.glycine(True))
    )  # no pi: no call
    assert len(calls) == 2


def test_a_hook_finding_turns_the_result_into_stereo_inverted(monkeypatch):
    monkeypatch.setattr(td, "_stereo_findings", lambda *a: ((0,), (3, 2)))
    before, after = fx.ethane_geometry(), fx.ethane_methyl_exchange()
    r = diff_topology(before, after)
    assert (r.tier, r.severity, r.permutation_map) == (
        "CHEMICALLY_CHANGED",
        "ERROR",
        None,
    )
    assert _codes(r) == ["ATOMS_RELABELED", "STEREO_INVERTED"]
    assert r.issues[1].offending_atom_indices == (0,) and r.offending_atom_indices == (
        0,
    )
    assert r.stereo_unjudged == (2, 3)
    # and with nothing to invert, judged-or-not centres alone leave the tier alone
    monkeypatch.setattr(td, "_stereo_findings", lambda *a: ((), (4,)))
    r = diff_topology(before, before)
    assert r.tier == "IDENTICAL_INDEXED" and r.stereo_unjudged == (4,)


# ---- arguments (US14, R8) -----------------------------------------------------------------------


def test_argument_faults_raise_invalid_validation_input():
    a, b = fx.ethane_geometry(), fx.ethane_methyl_exchange()
    bad = ErrorCode.INVALID_VALIDATION_INPUT.value
    for kwargs in (
        {"bonds": "both"}, {"bonds": None}, {"rule": "nope"}, {"rule": 3}, {"scale": 0},
        {"scale": -1.0}, {"scale": float("nan")}, {"scale": True}, {"scale": "1.2"},
        {"rule": "rdkit_connectivity", "scale": 1.2},
        {"search_budget": 0}, {"search_budget": -5}, {"search_budget": True},
        {"search_budget": 2.0}, {"search_budget": "9"}, {"search_budget": None},
    ):  # fmt: skip
        _raises(bad, a, b, **kwargs)
    for before, after in (
        (dict(fx.h2o()), a),
        (a, dict(fx.h2o())),
        (None, a),
        (a, "x"),
        (a.symbols, b),
    ):
        _raises(bad, before, after)
    # R8, for either side: a multi-atom asset with no bonds under bonds="asset"
    nobonds = fx.to_asset(fx.h2o())
    assert _raises(bad, nobonds, fx.water(), bonds="asset").payload.message.startswith(
        "before"
    )
    assert _raises(bad, fx.water(), nobonds, bonds="asset").payload.message.startswith(
        "after"
    )
    assert (
        "use bonds='infer'"
        in _raises(bad, nobonds, nobonds, bonds="asset").payload.message
    )
    one = fx.bonded_asset(["H"], [1], [])
    assert (
        diff_topology(one, one, bonds="asset").tier == "IDENTICAL_INDEXED"
    )  # one atom is valid
    assert (
        diff_topology(nobonds, nobonds).tier == "IDENTICAL_INDEXED"
    )  # inference needs no bonds


def test_an_inference_failure_raises_its_own_error_and_never_falls_back():
    fermium = ChemicalAsset.model_validate(
        {
            "symbols": ["Fm", "H"],
            "atomic_numbers": [100, 1],
            "coords": [(0.0, 0.0, 0.0), (2.0, 0.0, 0.0)],
        }
    )
    err = _raises(ErrorCode.MISSING_ELEMENT_DATA.value, fermium, fermium)
    assert err.payload.error_code != ErrorCode.INVALID_VALIDATION_INPUT.value


def test_bond_rule_and_scale_are_passed_through_and_the_source_is_named():
    a, b = fx.ethane_geometry(), fx.ethane_methyl_exchange()
    assert (
        diff_topology(a, b, rule="cordero_scaled", scale=1.2).bond_source
        == "cordero_scaled"
    )
    assert diff_topology(a, b, rule="pyykko_scaled").bond_source == "pyykko_scaled"
    assert (
        diff_topology(a, b, bonds="asset" if a.bonds else "infer").bond_source
        == "cordero_scaled"
    )


# ---- the result model ---------------------------------------------------------------------------


def test_tiers_and_exports():
    assert TIERS == ("IDENTICAL_INDEXED", "EQUIVALENT_RELABELED", "CHEMICALLY_CHANGED")
    for name in ("diff_topology", "TopologyDiffResult", "TIERS"):
        assert name in validators_all
    assert td.__all__ == ["TIERS", "TopologyDiffResult", "diff_topology"]


def test_results_are_immutable_and_pickle():
    r = diff_topology(fx.ethane_geometry(), fx.ethane_methyl_exchange())
    with pytest.raises(ValidationError):
        r.tier = "IDENTICAL_INDEXED"
    with pytest.raises(TypeError):
        r.permutation_map[0] = 1
    assert pickle.loads(pickle.dumps(r)) == r
    assert hash(r.permutation_map) == hash(
        pickle.loads(pickle.dumps(r)).permutation_map
    )
    assert TopologyDiffResult.model_validate(r.model_dump()) == r
    assert r.permutation is not r.permutation or r.permutation == r.permutation


def test_result_invariants_reject_inconsistent_values():
    r = diff_topology(fx.ethane_geometry(), fx.ethane_methyl_exchange())
    changed = diff_topology(fx.to_asset(fx.glycine()), fx.to_asset(fx.glycine(True)))
    composition = diff_topology(
        fx.water(),
        fx.bonded_asset(["N", "H", "H"], [7, 1, 1], [(0, 1, 1.0)]),
        bonds="asset",
    )
    swapped = tuple(reversed(changed.issues))
    cases = [
        (r, {"tier": "SOMETHING"}),
        (r, {"severity": "ERROR"}),
        (r, {"permutation_map": None}),
        (changed, {"permutation_map": r.permutation_map}),
        (r, {"moved_atoms": (5, 2)}),
        (r, {"moved_atoms": (2,)}),
        (r, {"moiety_note": None}),
        (changed, {"moiety_note": "a note"}),
        (changed, {"broken_bonds": ((4, 9), (0, 9))}),
        (changed, {"broken_bonds": ((9, 4),)}),
        (changed, {"changed_orders": ((3, 2, 1.0, 2.0),)}),
        (changed, {"offending_atom_indices": (0, 4)}),
        (changed, {"issues": swapped}),
        (composition, {"graph_compared": True}),
        (changed, {"graph_compared": False}),
        (r, {"stereo_unjudged": (3, 1)}),
    ]
    for base, update in cases:
        with pytest.raises((ValidationError, ValueError)):
            base.model_copy(update=update)
    bad_map = {
        "permutation_map": {0: 1, 1: 1, 2: 5, 5: 2, 3: 3, 4: 4, 6: 6, 7: 7},
        "moved_atoms": (0, 2, 5),
    }
    with pytest.raises((ValidationError, ValueError)):
        r.model_copy(update=bad_map)


# ---- scale (informational timings) --------------------------------------------------------------


def test_a_thousand_atom_alkane_relabel_is_equivalent_and_its_time_and_peak_are_recorded():
    alkane = fx.alkane(333)
    after = fx.relabel(alkane, 1)
    assert len(alkane.symbols) == 1001 and tuple(after.atomic_numbers) != tuple(
        alkane.atomic_numbers
    )
    t0 = time.perf_counter()
    r = diff_topology(alkane, after, bonds="asset")
    wall = time.perf_counter() - t0
    tracemalloc.start()
    diff_topology(alkane, after, bonds="asset")
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    print(f"alkane-1001 diff: {wall:.3f} s, tracemalloc peak {peak / 1e6:.1f} MB")
    _relabel_checks(alkane, after, r, "asset")
    assert (
        wall < 30.0
    )  # the < 1 s target is informational (mission §8); this only guards a hang


def test_a_water_box_relabel_is_matched_fragment_by_fragment_within_the_lane():
    box = fx.water_box(1000)
    after = fx.relabel(box, 1)
    t0 = time.perf_counter()
    r = diff_topology(box, after, bonds="asset")
    wall = time.perf_counter() - t0
    print(f"water-1000 diff: {wall:.3f} s")
    _relabel_checks(box, after, r, "asset")
    assert wall < 30.0
    assert diff_topology(box, box, bonds="asset").tier == "IDENTICAL_INDEXED"
