"""v0.3.0 slice 03 tests: ``geom/_graph.py`` (graph, blocks, ranking, cut selection, scan sides).

The module is private; slice 04 exports ``select_ring_cut_bond``. These tests call it directly.
The fixtures carry no bonds, so every test that wants a graph passes ``bonds=fixture.bonds``
(the expected ``infer_bonds`` graph, checked in slice 02).
"""

from __future__ import annotations

import ast
import inspect
import re
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pytest
from _geometry_builders import FIXTURES, Fixture, chain, ring_polygon

from eta_chemkit import geom
from eta_chemkit.core.asset import Bond, ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.geom import _graph as g

pytestmark = pytest.mark.filterwarnings("error")

NO_CUT = ErrorCode.NO_CUTTABLE_BOND


@contextmanager
def raises(code: ErrorCode):
    """``pytest.raises(ChemKitError)`` that also checks the registered code; yields the excinfo."""
    with pytest.raises(ChemKitError) as info:
        yield info
    assert info.value.payload.error_code == code, info.value


def graph_only(symbols: str, bonds, protected=()) -> tuple[ChemicalAsset, g.BondGraph]:
    """An asset whose coordinates mean nothing (atoms on a line) plus its graph from ``bonds``."""
    asset = ChemicalAsset.from_symbols(
        list(symbols.split()),
        [(float(k), 0.0, 0.0) for k in range(len(symbols.split()))],
    )
    return asset, g.build_graph(asset, bonds=bonds, protected_bonds=protected)


def fixture_graph(fx: Fixture, protected=()) -> g.BondGraph:
    return g.build_graph(fx.asset, bonds=fx.bonds, protected_bonds=protected)


def first_four(fx: Fixture) -> tuple[int, ...]:
    return fx.ring_atoms[:4]


def ring_bonds(fx: Fixture) -> list[tuple[int, int]]:
    ring = set(fx.ring_atoms)
    return sorted(e for e in fx.bonds if e[0] in ring and e[1] in ring)


RING_FIXTURES = [name for name, build in FIXTURES.items() if build().ring_atoms]


# ---- normalisation and build_graph ------------------------------------------------------------


def test_normalise_pairs_sorts_collapses_and_ignores_order():
    out = g.normalise_pairs(
        [(5, 2), Bond(i=2, j=5, order=2.0), [1, 0], np.array([4, 3])], 6, name="x"
    )
    assert out == ((0, 1), (2, 5), (3, 4))
    assert g.normalise_pairs(frozenset({(1, 2)}), 3, name="x") == ((1, 2),)
    assert g.normalise_pairs((), 3, name="x") == ()
    assert g.normalise_pairs([(np.int64(0), np.int32(2))], 3, name="x") == ((0, 2),)


@pytest.mark.parametrize(
    "bad",
    [
        (3, 3),
        (1,),
        (True, 2),
        (0, 1, 2),
        "ab",
        (0.0, 1),
        (None, 1),
        {"i": 0, "j": 1},
        7,
        (np.bool_(True), 2),
    ],
)
def test_normalise_pairs_malformed_item(bad):
    with raises(ErrorCode.INVALID_BOND):
        g.normalise_pairs([bad], 5, name="bonds")


@pytest.mark.parametrize("bad", ["01", b"01", 5, {(0, 1): 1}, None])
def test_normalise_pairs_container_must_be_a_collection_of_pairs(bad):
    with raises(ErrorCode.INVALID_BOND):
        g.normalise_pairs(bad, 5, name="bonds")


def test_normalise_pairs_index_range():
    with raises(ErrorCode.INVALID_ATOM_INDEX) as info:
        g.normalise_pairs([(0, 99)], 5, name="bonds")
    assert info.value.payload.offending_atom_indices == (99,)
    with raises(ErrorCode.INVALID_ATOM_INDEX):
        g.normalise_pairs([(-1, 2)], 5, name="bonds")


def test_build_graph_sources_and_merging():
    _asset, graph = graph_only(
        "C C C C", [(2, 1), Bond(i=0, j=1), (1, 2)], protected=[(2, 3)]
    )
    assert graph.edges == {(0, 1), (1, 2), (2, 3)}
    assert graph.protected == {(2, 3)}
    assert graph.supplied is True and graph.isolated == ()
    assert graph.n == 4 and graph.atomic_numbers == (6, 6, 6, 6)
    # a protected pair that is already covalent is one edge, and protected
    _, both = graph_only("C C C", [(0, 1), (1, 2)], protected=[(2, 1)])
    assert both.edges == {(0, 1), (1, 2)} and both.protected == {(1, 2)}


def test_build_graph_reports_isolated_atoms_only_when_supplied():
    _, graph = graph_only("C C C H", [(0, 1), (1, 2)])
    assert graph.isolated == (3,)
    # an inferred graph's isolated atom (a counter-ion) is physical: nothing is reported
    far = ChemicalAsset.from_symbols(
        ["C", "C", "Na"], [(0, 0, 0), (1.5, 0, 0), (50, 0, 0)]
    )
    inferred = g.build_graph(far)
    assert (
        inferred.supplied is False
        and inferred.edges == {(0, 1)}
        and inferred.isolated == ()
    )
    # a single atom has no isolation to report
    lone = g.build_graph(ChemicalAsset.from_symbols(["C"], [(0, 0, 0)]))
    assert lone.edges == frozenset() and lone.isolated == ()


def test_build_graph_uses_asset_bonds_then_inference():
    fx = FIXTURES["cyclohexane"]()
    inferred = g.build_graph(fx.asset)
    assert (
        inferred.supplied is False
        and inferred.edges == fx.bonds
        and inferred.isolated == ()
    )
    with_bonds = ChemicalAsset.from_symbols(
        ["C", "C", "C"], [(0, 0, 0), (9, 0, 0), (18, 0, 0)], bonds=[(0, 1)]
    )
    graph = g.build_graph(
        with_bonds
    )  # far apart: inference would find nothing, so these are asset.bonds
    assert graph.edges == {(0, 1)} and graph.supplied is True and graph.isolated == (2,)
    override = g.build_graph(with_bonds, bonds=[(1, 2)])
    assert override.edges == {(1, 2)}


def test_build_graph_empty_bonds_and_bad_input():
    asset = ChemicalAsset.from_symbols(["C", "C"], [(0, 0, 0), (1.5, 0, 0)])
    with raises(ErrorCode.INVALID_GEOMETRY_INPUT) as info:
        g.build_graph(asset, bonds=())
    assert (
        info.value.payload.suggested_fix == "pass None to use asset.bonds or inference"
    )
    with raises(ErrorCode.INVALID_GEOMETRY_INPUT):
        g.build_graph("not an asset")
    with raises(ErrorCode.INVALID_ATOM_INDEX):
        g.build_graph(asset, protected_bonds=[(0, 5)])


def test_build_graph_missing_element_data_passes_through():
    asset = ChemicalAsset.from_symbols(["C", "Og"], [(0, 0, 0), (1.5, 0, 0)])
    with raises(ErrorCode.MISSING_ELEMENT_DATA):
        g.build_graph(asset)
    assert g.build_graph(asset, bonds=[(0, 1)]).edges == {
        (0, 1)
    }  # supplied: no inference


def test_inputs_are_not_mutated():
    fx = FIXTURES["cyclohexane"]()
    bonds, protected, targets = sorted(fx.bonds), [(0, 1)], [0, 1, 2, 3]
    snapshot = (fx.asset.model_dump(), list(bonds), list(protected), list(targets))
    g.select_ring_cut_bond(fx.asset, targets, protected, bonds=bonds, pivot=(1, 2))
    graph = g.build_graph(fx.asset, bonds=bonds, protected_bonds=protected)
    g.forest_cut(graph, targets)
    g.scan_sides(graph, "dihedral", targets)
    assert (fx.asset.model_dump(), bonds, protected, targets) == snapshot


# ---- bridges, blocks, distances -----------------------------------------------------------------


def as_sets(parts):
    return {frozenset(p) for p in parts}


def test_bridges_and_blocks_two_rings_joined_by_a_bridge():
    edges = [(0, 1), (1, 2), (0, 2), (2, 3), (3, 4), (4, 5), (3, 5)]
    assert g.bridges(6, edges) == {(2, 3)}
    assert as_sets(g.blocks(6, edges)) == {
        frozenset({(0, 1), (1, 2), (0, 2)}),
        frozenset({(2, 3)}),
        frozenset({(3, 4), (4, 5), (3, 5)}),
    }


def test_blocks_two_rings_sharing_one_atom():
    edges = [(0, 1), (1, 2), (0, 2), (2, 3), (3, 4), (2, 4)]
    assert g.bridges(5, edges) == frozenset()
    assert as_sets(g.blocks(5, edges)) == {
        frozenset({(0, 1), (1, 2), (0, 2)}),
        frozenset({(2, 3), (3, 4), (2, 4)}),
    }


def test_blocks_theta_graph_and_trees():
    theta = [(0, 2), (1, 2), (0, 3), (1, 3), (0, 4), (1, 4)]
    assert g.bridges(5, theta) == frozenset()
    assert as_sets(g.blocks(5, theta)) == {frozenset(theta)}
    path = [(0, 1), (1, 2), (2, 3)]
    assert g.bridges(4, path) == set(path)
    assert as_sets(g.blocks(4, path)) == {frozenset({e}) for e in path}
    assert g.blocks(3, []) == () and g.bridges(3, []) == frozenset()


def test_blocks_two_components_and_isolated_atoms():
    edges = [(0, 1), (1, 2), (0, 2), (4, 5)]
    assert as_sets(g.blocks(7, edges)) == {
        frozenset({(0, 1), (1, 2), (0, 2)}),
        frozenset({(4, 5)}),
    }


def test_hop_distance():
    edges = [(0, 1), (1, 2), (2, 3), (5, 6)]
    assert g.hop_distance(7, edges, [0]) == [0, 1, 2, 3, 7, 7, 7]
    assert g.hop_distance(7, edges, [0, 3]) == [0, 1, 1, 0, 7, 7, 7]
    assert g.hop_distance(7, edges, [4]) == [7, 7, 7, 7, 0, 7, 7]
    assert g.hop_distance(3, [], []) == [3, 3, 3]


# ---- large n ------------------------------------------------------------------------------------


def test_large_ring_and_chain_run_without_recursion(capsys):
    depth = len(inspect.stack())
    old = sys.getrecursionlimit()
    sys.setrecursionlimit(
        depth + 120
    )  # far below 5,000: a recursive DFS would fail at once
    timings = {}
    try:
        for label, fx in (
            ("ring_polygon(5000)", ring_polygon(5000)),
            ("chain(5000)", chain(5000)),
        ):
            targets = fx.ring_atoms[:4] if fx.ring_atoms else (0, 1, 2, 3)
            t0 = time.perf_counter()
            graph = g.build_graph(fx.asset, bonds=fx.bonds)
            timings[f"{label} build_graph"] = time.perf_counter() - t0
            for name, call in (
                ("bridges", lambda graph=graph: g.bridges(graph.n, graph.edges)),
                ("blocks", lambda graph=graph: g.blocks(graph.n, graph.edges)),
                ("forest_cut", lambda graph=graph, t=targets: g.forest_cut(graph, t)),
                (
                    "scan_sides",
                    lambda graph=graph, t=targets: g.scan_sides(graph, "dihedral", t),
                ),
            ):
                t0 = time.perf_counter()
                result = call()
                timings[f"{label} {name}"] = time.perf_counter() - t0
                if label.startswith("ring") and name == "bridges":
                    assert result == frozenset()
                if label.startswith("ring") and name == "blocks":
                    assert len(result) == 1 and len(next(iter(result))) == 5000
                if label.startswith("chain") and name == "bridges":
                    assert len(result) == 4999
            t0 = time.perf_counter()
            if fx.ring_atoms:
                cut = g.select_ring_cut_bond(fx.asset, targets, bonds=fx.bonds)
                assert (cut.i, cut.j) == (
                    2501,
                    2502,
                )  # the bond farthest from atoms 0..3
                assert g.forest_cut(graph, targets) == (((2501, 2502), 0),)
                assert g.scan_sides(graph, "dihedral", targets).cuts == (
                    ((2501, 2502), 0),
                )
            else:
                with raises(NO_CUT):
                    g.select_ring_cut_bond(fx.asset, targets, bonds=fx.bonds)
                assert g.forest_cut(graph, targets) == ()
                assert g.scan_sides(graph, "dihedral", targets).cuts == ()
            timings[f"{label} select_ring_cut_bond"] = time.perf_counter() - t0
    finally:
        sys.setrecursionlimit(old)
    with capsys.disabled():
        for name, seconds in timings.items():
            print(f"\n[large-n] {name}: {seconds:.3f} s", end="")
        print()


def test_module_uses_no_recursion_or_banned_imports():
    path = Path(g.__file__)
    tree = path.read_text(encoding="utf-8")
    imports = re.findall(r"^\s*(?:from|import)\s+([\w.]+)", tree, flags=re.MULTILINE)
    assert not {i.split(".")[0] for i in imports} & {"networkx", "scipy", "rdkit"}
    parsed = ast.parse(tree)
    for func in (n for n in ast.walk(parsed) if isinstance(n, ast.FunctionDef)):
        calls = {
            c.func.id
            for c in ast.walk(func)
            if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)
        }
        assert func.name not in calls, f"{func.name} calls itself"


def test_only_the_selector_of_the_graph_module_is_exported_from_geom():
    from eta_chemkit.geom import ring_scan

    assert (
        geom.select_ring_cut_bond
        is g.select_ring_cut_bond
        is ring_scan.select_ring_cut_bond
    )
    assert "select_ring_cut_bond" in geom.__all__
    assert not any("graph" in name.lower() for name in geom.__all__)


# ---- metals and stereocentres ---------------------------------------------------------------------


def test_metal_set_is_pinned_literally():
    group_1_2 = {3, 4, 11, 12, 19, 20, 37, 38, 55, 56, 87, 88}
    d_block = (
        set(range(21, 31))
        | set(range(39, 49))
        | set(range(72, 81))
        | set(range(104, 113))
    )
    f_block = set(range(57, 72)) | set(range(89, 104))
    post_transition = {13, 31, 49, 50, 81, 82, 83, 84, 113, 114, 115, 116}
    assert g.METAL_Z == group_1_2 | d_block | f_block | post_transition
    assert len(g.METAL_Z) == 12 + 38 + 30 + 12
    for z in (
        1,
        2,
        5,
        6,
        14,
        32,
        33,
        51,
        52,
        53,
        54,
        117,
        118,
    ):  # H, He, B, C, Si, Ge, As, Sb, Te, I...
        assert z not in g.METAL_Z
    assert isinstance(g.METAL_Z, frozenset)


def test_stereocentres_graph_only_cases():
    chfclbr, graph = graph_only("C H F Cl Br", [(0, 1), (0, 2), (0, 3), (0, 4)])
    assert g.stereocentres(graph, chfclbr.atomic_numbers) == {0}
    # butan-2-ol: C1H3-C2H(OH)-C3H2-C4H3, atoms C0..C3 then O4 then hydrogens
    symbols = "C C C C O H H H H H H H H H H"
    bonds = [(0, 1), (1, 2), (2, 3), (1, 4)] + [
        (0, 5),
        (0, 6),
        (0, 7),
        (1, 8),
        (2, 9),
        (2, 10),
    ]
    bonds += [(3, 11), (3, 12), (3, 13), (4, 14)]
    butanol, graph = graph_only(symbols, bonds)
    assert g.stereocentres(graph, butanol.atomic_numbers) == {1}


def test_a_protected_edge_does_not_create_a_stereocentre():
    asset, with_protected = graph_only(
        "C F Cl Br I", [(0, 1), (0, 2), (0, 3)], protected=[(0, 4)]
    )
    assert g.stereocentres(with_protected, asset.atomic_numbers) == frozenset()
    _, covalent = graph_only("C F Cl Br I", [(0, 1), (0, 2), (0, 3), (0, 4)])
    assert g.stereocentres(covalent, asset.atomic_numbers) == {0}


def test_a_metal_is_never_a_stereocentre():
    asset, graph = graph_only("Ni F Cl Br I", [(0, 1), (0, 2), (0, 3), (0, 4)])
    assert g.stereocentres(graph, asset.atomic_numbers) == frozenset()


def test_stereocentres_on_the_fixtures():
    cis = FIXTURES["dimethylcyclohexane_cis12"]()
    ring_flagged = g.stereocentres(fixture_graph(cis), cis.asset.atomic_numbers) & set(
        cis.ring_atoms
    )
    assert ring_flagged == {0, 1}
    fmc = FIXTURES["fluoro_methyl_cyclohexane"]()
    ring_flagged = g.stereocentres(fixture_graph(fmc), fmc.asset.atomic_numbers) & set(
        fmc.ring_atoms
    )
    assert ring_flagged == {2, 4}
    nor = FIXTURES["norbornane"]()
    flagged = g.stereocentres(fixture_graph(nor), nor.asset.atomic_numbers)
    assert 0 not in flagged and 3 not in flagged
    quat = FIXTURES["dimethylbutane_22"]()
    assert 3 not in g.stereocentres(fixture_graph(quat), quat.asset.atomic_numbers)


# ---- select_ring_cut_bond -------------------------------------------------------------------------


def pick(fx: Fixture, targets, protected=(), pivot=None) -> tuple[int, int]:
    cut = g.select_ring_cut_bond(
        fx.asset, targets, protected, bonds=fx.bonds, pivot=pivot
    )
    assert isinstance(cut, Bond) and cut.order == 1.0
    return (cut.i, cut.j)


def test_select_cyclohexane_with_and_without_pivot():
    fx = FIXTURES["cyclohexane"]()
    assert pick(fx, (0, 1, 2, 3)) == (4, 5)
    assert pick(fx, (0, 1, 2, 3), pivot=(1, 2)) == (4, 5)
    assert pick(fx, (0, 1, 2, 3), pivot=(2, 1)) == (4, 5)
    assert pick(fx, [0, 1, 2, 3], pivot=Bond(i=1, j=2)) == (4, 5)
    # inference gives the same graph, so the same pick
    assert g.select_ring_cut_bond(fx.asset, (0, 1, 2, 3)) == Bond(i=4, j=5)


def test_select_fluoro_methyl_cyclohexane_is_a_tier_one_cut():
    fx = FIXTURES["fluoro_methyl_cyclohexane"]()
    assert pick(fx, (0, 1, 2, 3)) == (4, 5)
    assert g.forest_cut(fixture_graph(fx), (0, 1, 2, 3)) == (((4, 5), 1),)


def test_select_crown_12_4_pick_is_pinned_and_matches_the_key():
    fx = FIXTURES["crown_12_4"]()
    targets = first_four(fx)
    assert targets == (0, 1, 2, 3)
    assert pick(fx, targets) == (7, 8)
    # the key by hand: no end is a metal or a stereocentre (no 4-coordinate atoms with distinct
    # neighbours), so the winner is the ring bond with no end in the targets that lies farthest from
    # them: atoms 7 and 8 are four hops from the nearest target.
    hop = g.hop_distance(fx.asset.n_atoms, fx.bonds, targets)
    ring = ring_bonds(fx)
    free = [e for e in ring if not set(e) & set(targets)]
    best = min(free, key=lambda e: (-min(hop[e[0]], hop[e[1]]), e))
    assert best == (7, 8) and min(hop[7], hop[8]) == 4
    assert g.stereocentres(fixture_graph(fx), fx.asset.atomic_numbers) == frozenset()


def test_select_nickelacyclopentane_is_a_metal_tier_pick():
    fx = FIXTURES["nickelacyclopentane"]()
    assert pick(fx, (2, 3)) == (0, 1)
    assert g.forest_cut(fixture_graph(fx), (2, 3)) == (
        ((0, 1), 2),
    )  # tier 2: the Ni end
    # both free bonds (0,1) and (0,4) touch the metal and lie one hop from the targets: smaller pair wins
    assert pick(fx, (2, 3), protected=[(0, 1)]) == (0, 4)


def test_tier_three_graph_only_case():
    # a six-ring 0..5 with Ni at 4 and a stereocentre at 5 (neighbours Ni, C0, F, Cl)
    asset, graph = graph_only(
        "C C C C Ni C F Cl",
        [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (0, 5), (5, 6), (5, 7)],
    )
    assert g.stereocentres(graph, asset.atomic_numbers) == {5}
    assert g.forest_cut(graph, (0, 1, 2, 3)) == (((4, 5), 3),)
    cut = g.select_ring_cut_bond(asset, (0, 1, 2, 3), bonds=graph.edges)
    assert (cut.i, cut.j) == (4, 5)


def test_all_four_tiers_are_hit():
    tiers = {
        0: g.forest_cut(fixture_graph(FIXTURES["cyclohexane"]()), (0, 1, 2, 3))[0][1],
        1: g.forest_cut(
            fixture_graph(FIXTURES["fluoro_methyl_cyclohexane"]()), (0, 1, 2, 3)
        )[0][1],
        2: g.forest_cut(fixture_graph(FIXTURES["nickelacyclopentane"]()), (2, 3))[0][1],
    }
    _asset, graph = graph_only(
        "C C C C Ni C F Cl",
        [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (0, 5), (5, 6), (5, 7)],
    )
    tiers[3] = g.forest_cut(graph, (0, 1, 2, 3))[0][1]
    assert tiers == {0: 0, 1: 1, 2: 2, 3: 3}


def test_ranking_prefers_distance_then_the_smaller_pair():
    # an 8-ring, targets 0, 1, 2. Bonds (3,4), (4,5), (5,6) and (6,7) touch no target. Their
    # distance (fewest hops from either end to a target) is 1, 2, 2 and 1, so (4,5) and (5,6) tie
    # and the smaller pair wins.
    asset, graph = graph_only("C C C C C C C C", [(k, (k + 1) % 8) for k in range(8)])
    cut = g.select_ring_cut_bond(asset, (0, 1, 2), bonds=graph.edges)
    assert (cut.i, cut.j) == (4, 5)
    # two triangles, targets (0, 1): only the first triangle holds two targets. Its bonds (0,2)
    # and (1,2) both touch a target at distance 0, so the smaller pair wins.
    asset2, graph2 = graph_only(
        "C C C C C C", [(0, 1), (1, 2), (0, 2), (3, 4), (4, 5), (3, 5)]
    )
    cut2 = g.select_ring_cut_bond(asset2, (0, 1), bonds=graph2.edges)
    assert (cut2.i, cut2.j) == (0, 2)


def test_select_with_pivot_returns_the_smallest_key_cut_of_the_fewest_cut_set():
    # Fused rings 0-1-2-3-4-5 and 0-5-6-7-8 share the bond (0,5). With the pivot (2,3) removed the
    # block-cut-tree path from 2 to 3 runs bridge (1,2), bridge (0,1), ring B's block (0..8 via
    # 0,5), bridge (4,5), bridge (3,4). The scan atoms (1,2,3,4) exclude (1,2) and (3,4); the two
    # usable bridges (0,1) and (4,5) each separate the ends alone (one cut), ring B needs two, so
    # the fewest-cut set is one bridge and the smaller key (0,1) wins (mission R19).
    edges = [
        (0, 1),
        (1, 2),
        (2, 3),
        (3, 4),
        (4, 5),
        (0, 5),
        (5, 6),
        (6, 7),
        (7, 8),
        (0, 8),
    ]
    asset, graph = graph_only("C C C C C C C C C", edges)
    cut = g.select_ring_cut_bond(asset, (1, 2, 3, 4), bonds=graph.edges, pivot=(2, 3))
    assert (cut.i, cut.j) == (0, 1)
    sides = g.scan_sides(graph, "dihedral", (1, 2, 3, 4))
    assert sides.cuts == (((0, 1), 0),)
    check_minimal(sides)
    assert not any(e in {(5, 6), (6, 7), (7, 8), (0, 8), (0, 5)} for e, _ in sides.cuts)
    # a pivot outside every ring's block path leaves only the bridges it lies between as candidates
    chain_asset, chain_graph = graph_only("C C C C", [(0, 1), (1, 2), (2, 3), (0, 3)])
    around = g.select_ring_cut_bond(
        chain_asset, (0, 1), bonds=chain_graph.edges, pivot=(0, 1)
    )
    assert (around.i, around.j) in {(0, 3), (1, 2), (2, 3)}


def test_select_with_a_virtual_pivot():
    # the pivot (1, 4) is not a bond; the ring 0..5 still joins its atoms two ways
    edges = [(k, (k + 1) % 6) for k in range(6)]
    asset, graph = graph_only("C C C C C C", edges)
    cut = g.select_ring_cut_bond(asset, (1, 4), bonds=graph.edges, pivot=(1, 4))
    assert (cut.i, cut.j) in {tuple(sorted(e)) for e in edges}


def test_targets_in_no_ring_raise_the_pinned_error():
    fx = chain(6)
    with raises(NO_CUT) as info:
        g.select_ring_cut_bond(fx.asset, (0, 1, 2, 3), bonds=fx.bonds)
    payload = info.value.payload
    assert payload.expected_range == "target atoms on a ring"
    assert payload.suggested_fix == "no cut is needed"
    # one target in a ring and one outside it: no ring block holds two targets
    cyc = FIXTURES["fluoro_methyl_cyclohexane"]()
    f_atom = cyc.asset.symbols.index("F")
    with raises(NO_CUT) as info:
        g.select_ring_cut_bond(cyc.asset, (2, f_atom), bonds=cyc.bonds)
    assert info.value.payload.suggested_fix == "no cut is needed"
    # a pivot that is a bridge is not on a ring
    with raises(NO_CUT) as info:
        g.select_ring_cut_bond(cyc.asset, (2, 0), bonds=cyc.bonds, pivot=(2, f_atom))
    assert info.value.payload.expected_range == "target atoms on a ring"


def test_an_all_protected_ring_raises_the_pinned_error():
    fx = FIXTURES["cyclohexane"]()
    ring = ring_bonds(fx)
    with raises(NO_CUT) as info:
        g.select_ring_cut_bond(fx.asset, (0, 1, 2, 3), ring, bonds=fx.bonds)
    payload = info.value.payload
    assert payload.expected_range is None
    assert payload.suggested_fix == (
        "protected bonds: (0, 1), (0, 5), (1, 2), (2, 3), (3, 4), (4, 5); "
        "excluded bonds (adjacent target atoms): none; "
        "unprotect a bond or choose other target atoms"
    )
    # protecting only the bonds that could be cut leaves the adjacent-target exclusion to be named
    with raises(NO_CUT) as info:
        g.select_ring_cut_bond(
            fx.asset, (0, 1, 2, 3), [(3, 4), (4, 5), (0, 5)], bonds=fx.bonds
        )
    assert info.value.payload.suggested_fix == (
        "protected bonds: (0, 5), (3, 4), (4, 5); "
        "excluded bonds (adjacent target atoms): (0, 1), (1, 2), (2, 3); "
        "unprotect a bond or choose other target atoms"
    )


def test_select_fault_order():
    fx = FIXTURES["cyclohexane"]()
    with raises(
        ErrorCode.INVALID_GEOMETRY_INPUT
    ):  # the asset first, whatever else is wrong
        g.select_ring_cut_bond("nope", [99], [(3, 3)], bonds=[(1, 1)], pivot=(4, 4))
    with raises(ErrorCode.INVALID_ATOM_INDEX):  # targets before protected bonds
        g.select_ring_cut_bond(fx.asset, [99], [(3, 3)])
    with raises(ErrorCode.INVALID_BOND):  # protected bonds before bonds
        g.select_ring_cut_bond(fx.asset, [0, 1], [(3, 3)], bonds=[(0, 99)])
    with raises(ErrorCode.INVALID_ATOM_INDEX):  # bonds before the pivot
        g.select_ring_cut_bond(fx.asset, [0, 1], bonds=[(0, 99)], pivot=(4, 4))
    with raises(ErrorCode.INVALID_BOND):  # the pivot before element data
        bad = ChemicalAsset.from_symbols(["C", "Og"], [(0, 0, 0), (1, 0, 0)])
        g.select_ring_cut_bond(bad, [0, 1], pivot=(1, 1))
    with raises(ErrorCode.INVALID_ATOM_INDEX):  # repeated targets
        g.select_ring_cut_bond(fx.asset, [0, 0], bonds=fx.bonds)
    with raises(ErrorCode.INVALID_ATOM_INDEX):
        g.select_ring_cut_bond(fx.asset, [], bonds=fx.bonds)
    with raises(ErrorCode.INVALID_GEOMETRY_INPUT):
        g.select_ring_cut_bond(fx.asset, [0, 1], bonds=())
    with raises(ErrorCode.INVALID_BOND):
        g.select_ring_cut_bond(fx.asset, [0, 1], bonds=fx.bonds, pivot=(1,))


# ---- the protected property ---------------------------------------------------------------------------


def edge_of(bond: Bond) -> tuple[int, int]:
    return (bond.i, bond.j)


def check_protected(
    fx: Fixture, targets: tuple[int, ...], protected: list[tuple[int, int]]
) -> int:
    """Run the three cut choosers with ``protected``; return how many raised NO_CUTTABLE_BOND."""
    blocked = 0
    prot = {tuple(sorted(p)) for p in protected}
    graph = fixture_graph(fx, protected)
    assert prot <= graph.edges and graph.protected == prot
    try:
        cut = g.select_ring_cut_bond(fx.asset, targets, protected, bonds=fx.bonds)
        assert edge_of(cut) not in prot
    except ChemKitError as exc:
        assert exc.payload.error_code == NO_CUT
        blocked += 1
    try:
        cuts = g.forest_cut(graph, targets)
        assert not {e for e, _ in cuts} & prot
        left = graph.edges - {e for e, _ in cuts}
        assert (
            prot <= left and g.bridges(graph.n, left) == left
        )  # a forest holding every protected edge
    except ChemKitError as exc:
        assert exc.payload.error_code == NO_CUT
        blocked += 1
    try:
        sides = g.scan_sides(graph, "dihedral", targets)
        assert not {e for e, _ in sides.cuts} & prot
    except ChemKitError as exc:
        assert exc.payload.error_code == NO_CUT
        blocked += 1
    return blocked


@pytest.mark.parametrize("name", RING_FIXTURES)
def test_protected_ring_bonds_are_never_cut(name):
    fx = FIXTURES[name]()
    if name == "ts_like_diels_alder":
        check_protected(fx, first_four(fx), list(fx.protected))
        return
    targets = first_four(fx)
    for bond in ring_bonds(fx):
        check_protected(fx, targets, [bond])


def test_protected_property_actually_blocks_something():
    # a ring bond is protected only when it matters: a ring with all but one bond protected still cuts
    fx = FIXTURES["cyclohexane"]()
    ring = ring_bonds(fx)
    assert check_protected(fx, (0, 1, 2, 3), ring) == 3  # every chooser refuses
    assert (
        check_protected(fx, (0, 1, 2, 3), [e for e in ring if e != (3, 4)]) == 0
    )  # one cuttable bond


def test_ts_like_scans_never_cut_a_protected_pair():
    fx = FIXTURES["ts_like_diels_alder"]()
    graph = fixture_graph(fx, fx.protected)
    assert graph.protected == {(3, 4), (0, 5)}
    for pair in fx.protected:
        other = next(p for p in fx.protected if p != pair)
        sides = g.scan_sides(
            graph, "bond", pair
        )  # the pivot itself is scanned, not cut
        cut_edges = {e for e, _ in sides.cuts}
        assert not cut_edges & graph.protected
        assert other in graph.edges and other not in cut_edges
        assert sides.cuts and all(
            t == 0 for _, t in sides.cuts
        )  # a covalent bond cut at tier 0
        assert pair[0] in sides.side_a and pair[1] in sides.side_b
    assert g.select_ring_cut_bond(
        fx.asset, (0, 1, 2, 3), fx.protected, bonds=fx.bonds
    ) == Bond(i=4, j=5)


def test_a_protected_pair_may_equal_the_pivot():
    fx = FIXTURES["ts_like_diels_alder"]()
    cut = g.select_ring_cut_bond(
        fx.asset, (3, 2, 1, 0), fx.protected, bonds=fx.bonds, pivot=(3, 4)
    )
    assert edge_of(cut) not in {(3, 4), (0, 5)}


# ---- forest_cut ---------------------------------------------------------------------------------------


def test_forest_cut_pinned_results():
    cyc = FIXTURES["cyclohexane"]()
    assert g.forest_cut(fixture_graph(cyc), (0, 1, 2, 3)) == (((4, 5), 0),)
    nor = FIXTURES["norbornane"]()
    assert g.forest_cut(fixture_graph(nor), (0, 1, 2, 3)) == (((4, 5), 0), ((0, 6), 0))
    hexane = FIXTURES["n_hexane"]()
    assert g.forest_cut(fixture_graph(hexane), (0, 1, 2, 3)) == ()
    # moved () -> two cuts by mission R21 (lead ruling, release-0.3.0 NOTES.md, 2027-01-01): atoms 0,
    # 1, 2 are methyls on atom 3, so the chain pairs (0, 1) and (1, 2) are virtual edges and close
    # two cycles; the root rows hold (0, 1), (1, 2), (2, 3), so (0, 3) and (1, 3) are the unheld bonds
    dmb = FIXTURES["dimethylbutane_22"]()
    assert g.forest_cut(fixture_graph(dmb), (0, 1, 2, 3)) == (((0, 3), 0), ((1, 3), 0))


def test_forest_cut_joins_non_adjacent_roots_with_virtual_edges():
    cyc = FIXTURES["cyclohexane"]()
    assert g.forest_cut(fixture_graph(cyc), (0, 2, 4)) == (
        ((0, 1), 0),
        ((0, 5), 0),
        ((2, 3), 0),
    )
    # bonded consecutive roots: unchanged (the pins above and below stand)
    assert g.forest_cut(fixture_graph(cyc), (0, 1, 2, 3)) == (((4, 5), 0),)


def test_forest_cut_leaves_a_forest_on_every_fixture():
    for name in RING_FIXTURES:
        fx = FIXTURES[name]()
        graph = fixture_graph(fx, fx.protected)
        cuts = g.forest_cut(graph, first_four(fx))
        left = graph.edges - {e for e, _ in cuts}
        assert g.bridges(graph.n, left) == left, name
        cyclomatic = (
            len(graph.edges)
            - graph.n
            + len(
                {
                    frozenset(g._component(graph.n, graph.edges, v))
                    for v in range(graph.n)
                }
            )
        )
        assert len(cuts) == cyclomatic, (
            name
        )  # exactly as many cuts as independent cycles


def test_forest_cut_all_protected_triangle():
    _, graph = graph_only(
        "C C C", [(0, 1), (1, 2), (0, 2)], protected=[(0, 1), (1, 2), (0, 2)]
    )
    with raises(NO_CUT) as info:
        g.forest_cut(graph, (0,))
    assert "(0, 1), (0, 2), (1, 2)" in info.value.payload.suggested_fix


def test_forest_cut_roots_exclusion_names_adjacent_roots():
    _, graph = graph_only("C C C", [(0, 1), (1, 2), (0, 2)])
    # (0,1) and (1,2) join adjacent roots and are never cut; (0,2) is the only candidate
    assert g.forest_cut(graph, (0, 1, 2)) == (((0, 2), 0),)
    # protected (0,2) plus the excluded (0,1) and (1,2): nothing is left, and both are named
    _, mixed = graph_only("C C C", [(0, 1), (1, 2), (0, 2)], protected=[(0, 2)])
    with raises(NO_CUT) as info:
        g.forest_cut(mixed, (0, 1, 2))
    assert info.value.payload.suggested_fix == (
        "protected bonds: (0, 2); excluded bonds (adjacent target atoms): (0, 1), (1, 2); "
        "unprotect a bond or choose other target atoms"
    )


# ---- scan_sides ---------------------------------------------------------------------------------------


def check_minimal(sides: g.ScanSides) -> None:
    """Each cut joins the two sides: put back alone, it would connect them."""
    for (i, j), _ in sides.cuts:
        assert (i in sides.side_a and j in sides.side_b) or (
            j in sides.side_a and i in sides.side_b
        )
    assert sides.side_a.isdisjoint(sides.side_b) and sides.fixed.isdisjoint(
        sides.side_a | sides.side_b
    )


def test_scan_sides_norbornane_needs_two_cuts():
    fx = FIXTURES["norbornane"]()
    graph = fixture_graph(fx)
    sides = g.scan_sides(graph, "dihedral", (0, 1, 2, 3))
    assert sides.cuts == (((0, 6), 0), ((4, 5), 0))
    check_minimal(sides)
    assert {0, 1, 5} <= sides.side_a and {2, 3, 4, 6} <= sides.side_b


def test_scan_sides_trans_decalin_cut_sets_are_pinned():
    fx = FIXTURES["trans_decalin"]()
    graph = fixture_graph(fx)
    ring_a = {(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (0, 5)}
    sides = g.scan_sides(
        graph, "dihedral", (0, 1, 2, 3)
    )  # pivot (1, 2) lies in ring A only
    assert sides.cuts == (((4, 5), 0),)
    assert {e for e, _ in sides.cuts} <= ring_a
    check_minimal(sides)
    # the pivot on the fusion bond opens both rings: one cut in each
    fused = g.scan_sides(graph, "dihedral", (1, 0, 5, 4))
    assert fused.cuts == (((2, 3), 0), ((7, 8), 0))
    check_minimal(fused)
    # a pivot in ring B: ring A hangs on the fusion bond and is not on the path, so one cut in ring
    # B separates the ends (mission R19); the old loop cut (0, 5) and then opened ring A as well
    other = g.scan_sides(graph, "dihedral", (6, 7, 8, 9))
    assert other.cuts == (((0, 9), 0),)
    check_minimal(other)


def test_scan_sides_cyclohexane_angle_fixes_the_middle_atom():
    fx = FIXTURES["cyclohexane"]()
    graph = fixture_graph(fx)
    sides = g.scan_sides(graph, "angle", (0, 1, 2))
    # (3,4) and (4,5) both touch no scan atom and lie one hop from one; the smaller pair wins
    assert sides.cuts == (((3, 4), 0),)
    assert 1 in sides.fixed and 0 in sides.side_a and 2 in sides.side_b
    hydrogens_of_1 = {j for i, j in fx.bonds if i == 1 and fx.asset.symbols[j] == "H"}
    assert (
        hydrogens_of_1 and hydrogens_of_1 <= sides.fixed
    )  # reachable only through the vertex
    assert len(sides.side_a) + len(sides.side_b) + len(sides.fixed) == graph.n
    check_minimal(sides)


def test_scan_sides_acyclic_dihedral_and_bond():
    fx = FIXTURES["n_hexane"]()
    graph = fixture_graph(fx)
    sides = g.scan_sides(graph, "dihedral", (0, 1, 2, 3))
    assert sides.cuts == () and sides.fixed == frozenset()
    assert {0, 1} <= sides.side_a and {2, 3} <= sides.side_b
    bond = g.scan_sides(graph, "bond", (2, 3))
    assert bond.cuts == () and 2 in bond.side_a and 3 in bond.side_b
    check_minimal(sides)


def test_scan_sides_bond_in_a_ring_cuts_the_opposite_bond():
    fx = FIXTURES["cyclohexane"]()
    sides = g.scan_sides(fixture_graph(fx), "bond", (0, 1))
    assert len(sides.cuts) == 1 and sides.cuts[0][0] not in {(0, 1), (0, 5), (1, 2)}
    check_minimal(sides)


def test_scan_sides_side_check():
    # i is bonded to k, not to j, so it falls on the wrong side
    _, graph = graph_only("C C C C", [(0, 2), (1, 2), (2, 3)])
    with raises(ErrorCode.INVALID_SCAN_DEFINITION) as info:
        g.scan_sides(graph, "dihedral", (0, 1, 2, 3))
    assert info.value.payload.offending_atom_indices == (0,)
    assert "atom 0" in info.value.payload.message
    # bond and angle scans cannot fail the side check: their atoms are the ends themselves
    _, two = graph_only("C C C", [(0, 1)])
    apart = g.scan_sides(two, "bond", (0, 2))
    assert apart.cuts == () and apart.side_a == {0, 1} and apart.side_b == {2}


def test_scan_sides_input_errors():
    _, graph = graph_only("C C C C", [(0, 1), (1, 2), (2, 3)])
    with raises(ErrorCode.INVALID_SCAN_DEFINITION):
        g.scan_sides(graph, "dihedral", (0, 1, 2))
    with raises(ErrorCode.INVALID_SCAN_DEFINITION):
        g.scan_sides(graph, "torsion", (0, 1, 2, 3))  # type: ignore[arg-type]
    with raises(ErrorCode.INVALID_ATOM_INDEX):
        g.scan_sides(graph, "bond", (0, 9))
    with raises(ErrorCode.INVALID_ATOM_INDEX):
        g.scan_sides(graph, "bond", (1, 1))


def test_scan_sides_minimality_on_every_ring_fixture():
    for name in RING_FIXTURES:
        fx = FIXTURES[name]()
        graph = fixture_graph(fx, fx.protected)
        for kind, atoms in (
            ("dihedral", first_four(fx)),
            ("angle", first_four(fx)[:3]),
            ("bond", first_four(fx)[:2]),
        ):
            sides = g.scan_sides(graph, kind, atoms)
            check_minimal(sides)
            assert (
                len(sides.side_a) + len(sides.side_b) + len(sides.fixed) == graph.n
            ), (name, kind)


def test_no_scan_cuts_a_ring_block_when_a_usable_bridge_separates_the_ends():
    ring_a = {(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (0, 5)}
    ring_b = {(0, 9), (5, 6), (6, 7), (7, 8), (8, 9)}
    fx = FIXTURES["trans_decalin"]()
    graph = fixture_graph(fx)
    # decalin ring-B dihedral: ring A is a block on the path but ring-B bridges separate the ends
    sides = g.scan_sides(graph, "dihedral", (6, 7, 8, 9))
    assert len(sides.cuts) == 1 and sides.cuts[0][0] in ring_b
    assert not {e for e, _ in sides.cuts} & ring_a
    # the same for the ring-A dihedral: the cut stays in ring A's own path, never both rings
    assert len(g.scan_sides(graph, "dihedral", (0, 1, 2, 3)).cuts) == 1
    # the fused 6+5 graph: a usable bridge on the path wins over ring B's block
    edges = [
        (0, 1),
        (1, 2),
        (2, 3),
        (3, 4),
        (4, 5),
        (0, 5),
        (5, 6),
        (6, 7),
        (7, 8),
        (0, 8),
    ]
    _asset, fused = graph_only("C C C C C C C C C", edges)
    fused_sides = g.scan_sides(fused, "dihedral", (1, 2, 3, 4))
    assert len(fused_sides.cuts) == 1
    assert fused_sides.cuts[0][0] in {(0, 1), (4, 5)}


def test_a_ring_block_is_cut_when_the_only_bridges_on_the_path_are_excluded_or_protected():
    # norbornane (0,1,2,3): no usable bridge separates the ends, so a ring block is cut (two cuts)
    nor = FIXTURES["norbornane"]()
    sides = g.scan_sides(fixture_graph(nor), "dihedral", (0, 1, 2, 3))
    assert sides.cuts == (((0, 6), 0), ((4, 5), 0))
    # the fused 6+5 graph with both usable bridges protected: ring B (or ring A) block is cut
    edges = [
        (0, 1),
        (1, 2),
        (2, 3),
        (3, 4),
        (4, 5),
        (0, 5),
        (5, 6),
        (6, 7),
        (7, 8),
        (0, 8),
    ]
    asset, _graph = graph_only("C C C C C C C C C", edges)
    protected = frozenset({(0, 1), (4, 5)})
    guarded = g.build_graph(asset, edges, protected)
    cut_set = g.scan_sides(guarded, "dihedral", (1, 2, 3, 4))
    assert cut_set.cuts and all(e not in protected for e, _ in cut_set.cuts)
    assert len(cut_set.cuts) == 2
    check_minimal(cut_set)
