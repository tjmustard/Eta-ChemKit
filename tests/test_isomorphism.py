"""OPR.0.4.0.5: the private graph engine (mission release-0.4.0, R1), tested on graphs."""

from __future__ import annotations

import ast
import time
import tracemalloc
from pathlib import Path

import _validator_fixtures as fx
import pytest

from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.validators._isomorphism import (
    Budget,
    Graph,
    canonical_form,
    find_isomorphism,
)

ENGINE = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "eta_chemkit"
    / "validators"
    / "_isomorphism.py"
)


def graph_of(asset):
    return Graph.from_parts(
        asset.atomic_numbers, [(b.i, b.j, b.order) for b in asset.bonds]
    )


def edge_set(graph):
    return {(i, j): o for i, j, o in graph.edges}


def assert_is_isomorphism(g1, g2, mapping):
    """``mapping`` is a bijection of atoms that carries g1's edges, orders and elements onto g2's."""
    assert sorted(mapping) == list(range(g1.n))
    assert sorted(mapping.values()) == list(range(g2.n))
    assert all(g1.z[i] == g2.z[mapping[i]] for i in range(g1.n))
    mapped = {}
    for (i, j), o in edge_set(g1).items():
        a, b = sorted((mapping[i], mapping[j]))
        mapped[(a, b)] = o
    assert mapped == edge_set(g2)


# ---- the source statement (item 1) -------------------------------------------------------------


def test_module_cites_the_paper_and_says_no_code_was_read():
    doc = ast.get_docstring(ast.parse(ENGINE.read_text(encoding="utf-8")))
    assert "10.1016/j.jsc.2013.09.003" in doc
    assert "McKay" in doc and "Piperno" in doc
    assert "no code read" in doc


def test_engine_imports_only_the_standard_library_and_the_package():
    tree = ast.parse(ENGINE.read_text(encoding="utf-8"))
    roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            roots.add((node.module or "").split(".")[0])
    assert roots <= {
        "__future__",
        "collections",
        "typing",
        "eta_chemkit",
        "dataclasses",
    }, roots


# ---- the budget --------------------------------------------------------------------------------


def test_budget_counts_steps_and_raises_with_the_steps_used():
    b = Budget(2)
    b.step()
    b.step()
    assert b.used == 2
    with pytest.raises(ChemKitError) as info:
        b.step()
    assert info.value.payload.error_code == ErrorCode.TOPOLOGY_SEARCH_LIMIT
    assert info.value.payload.measured_value == 2.0


def test_budget_of_one_on_c60_raises_topology_search_limit():
    with pytest.raises(ChemKitError) as info:
        canonical_form(graph_of(fx.c60()), Budget(1))
    assert info.value.payload.error_code == ErrorCode.TOPOLOGY_SEARCH_LIMIT
    assert info.value.payload.measured_value == 1.0


def test_a_graph_refinement_makes_discrete_needs_no_step():
    # glycine-like asymmetric chain: refinement alone separates every atom, so budget 1 is enough
    asset = fx.bonded_asset(
        ["C", "N", "O", "F"], [6, 7, 8, 9], [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0)]
    )
    budget = Budget(1)
    canonical_form(graph_of(asset), budget)
    assert budget.used == 0


# ---- canonical form ---------------------------------------------------------------------------


def _serial(asset):
    return canonical_form(graph_of(asset), Budget(1_000_000)).serial


@pytest.mark.parametrize(
    "asset",
    [
        fx.ethane(),
        fx.neopentane(),
        fx.decalin(),
        fx.bicyclopentyl(),
        fx.c60(),
        fx.alkane(8),
    ],
    ids=["ethane", "neopentane", "decalin", "bicyclopentyl", "c60", "octane"],
)
def test_canonical_form_is_invariant_under_relabelling(asset):
    base = _serial(asset)
    for k in (0, 1, 2, 7, 31):
        assert _serial(fx.relabel(asset, k)) == base


def test_canonical_labelling_reproduces_the_serial():
    asset = fx.neopentane()
    g = graph_of(asset)
    form = canonical_form(g, Budget(10_000))
    assert sorted(form.labelling) == list(range(g.n))
    z_by_canon = [0] * g.n
    for atom, c in enumerate(form.labelling):
        z_by_canon[c] = g.z[atom]
    assert f"z={','.join(map(str, z_by_canon))}" in form.serial
    edges = sorted(
        tuple(sorted((form.labelling[i], form.labelling[j]))) + (o,)
        for i, j, o in g.edges
    )
    text = ";".join(f"{a}-{b}:{format(o, '.6g')}" for a, b, o in edges)
    assert form.serial.endswith(f"|e={text}")


def test_single_atom_and_isolated_atoms():
    one = canonical_form(Graph.from_parts([6], []), Budget(1))
    assert one.serial == "ck1|n=1|z=6|e="
    two = canonical_form(Graph.from_parts([1, 1], []), Budget(1))
    assert two.serial == "ck1|n=2|z=1,1|e="
    assert (
        canonical_form(Graph.from_parts([2, 1, 1], []), Budget(1)).serial
        == "ck1|n=3|z=1,1,2|e="
    )


def test_orders_are_part_of_the_graph():
    single = Graph.from_parts([6, 6], [(0, 1, 1.0)])
    double = Graph.from_parts([6, 6], [(0, 1, 2.0)])
    assert (
        canonical_form(single, Budget(5)).serial
        != canonical_form(double, Budget(5)).serial
    )


def test_twin_classes_respect_closed_and_open_neighbourhoods():
    # a triangle of identical atoms is one closed-twin class; a 4-cycle has two open-twin pairs
    tri = Graph.from_parts([6, 6, 6], [(0, 1, 1.0), (1, 2, 1.0), (0, 2, 1.0)])
    sq = Graph.from_parts([6] * 4, [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0), (0, 3, 1.0)])
    for g in (tri, sq):
        b = Budget(100)
        form = canonical_form(g, b)
        assert form.serial.startswith(f"ck1|n={g.n}|")
    # a triangle with one unequal order is not one class: the orders decide the canonical form
    tri2 = Graph.from_parts([6, 6, 6], [(0, 1, 2.0), (1, 2, 1.0), (0, 2, 1.0)])
    tri3 = Graph.from_parts([6, 6, 6], [(0, 1, 1.0), (1, 2, 2.0), (0, 2, 1.0)])
    assert (
        canonical_form(tri2, Budget(100)).serial
        == canonical_form(tri3, Budget(100)).serial
    )
    assert (
        canonical_form(tri2, Budget(100)).serial
        != canonical_form(tri, Budget(100)).serial
    )


def test_non_isomorphic_1wl_pair_gets_different_canonical_forms():
    assert _serial(fx.decalin()) != _serial(fx.bicyclopentyl())


def test_regular_graphs_that_refinement_cannot_split_are_still_told_apart():
    # the 6-cycle against two triangles: both 2-regular on six identical atoms
    cycle = Graph.from_parts([6] * 6, [(i, (i + 1) % 6, 1.0) for i in range(6)])
    tris = Graph.from_parts(
        [6] * 6,
        [(0, 1, 1.0), (1, 2, 1.0), (0, 2, 1.0), (3, 4, 1.0), (4, 5, 1.0), (3, 5, 1.0)],
    )
    assert (
        canonical_form(cycle, Budget(1000)).serial
        != canonical_form(tris, Budget(1000)).serial
    )
    assert find_isomorphism(cycle, tris, budget=1000) is None


# ---- find_isomorphism --------------------------------------------------------------------------


def test_identity_first_on_the_same_graph():
    for asset in (fx.neopentane(), fx.c60(), fx.decalin()):
        g = graph_of(asset)
        m = find_isomorphism(g, g)
        assert m == {i: i for i in range(g.n)}


@pytest.mark.parametrize(
    "asset",
    [fx.neopentane(), fx.decalin(), fx.bicyclopentyl(), fx.c60(), fx.alkane(12)],
    ids=["neopentane", "decalin", "bicyclopentyl", "c60", "dodecane"],
)
def test_found_maps_are_validated_on_relabelled_graphs(asset):
    g = graph_of(asset)
    for k in (1, 5, 40):
        g2 = graph_of(fx.relabel(asset, k))
        m = find_isomorphism(g, g2)
        assert m is not None
        assert_is_isomorphism(g, g2, m)


def test_decalin_and_bicyclopentyl_are_not_isomorphic():
    assert (
        find_isomorphism(graph_of(fx.decalin()), graph_of(fx.bicyclopentyl())) is None
    )
    assert (
        find_isomorphism(graph_of(fx.bicyclopentyl()), graph_of(fx.decalin())) is None
    )


def test_histogram_mismatch_returns_none_without_a_step():
    b = Budget(1_000_000)
    assert (
        find_isomorphism(graph_of(fx.ethane()), graph_of(fx.neopentane()), budget=b)
        is None
    )
    assert b.used == 0
    same_size_other_element = Graph.from_parts([6, 7], [(0, 1, 1.0)])
    assert (
        find_isomorphism(
            Graph.from_parts([6, 6], [(0, 1, 1.0)]), same_size_other_element
        )
        is None
    )


def test_orders_must_match():
    a = Graph.from_parts([6, 6, 6], [(0, 1, 1.0), (1, 2, 2.0)])
    b = Graph.from_parts([6, 6, 6], [(0, 1, 1.0), (1, 2, 1.0)])
    assert find_isomorphism(a, b) is None
    c = Graph.from_parts([6, 6, 6], [(0, 1, 2.0), (1, 2, 1.0)])
    m = find_isomorphism(a, c)
    assert m == {0: 2, 1: 1, 2: 0}


def test_pinned_atoms_map_to_themselves():
    asset = fx.neopentane()
    g = graph_of(asset)
    # relabel k=3 moves the centre; pinning it to itself then has no map
    g2 = graph_of(fx.relabel(asset, 3))
    free = find_isomorphism(g, g2)
    assert free is not None and free[0] != 0
    assert find_isomorphism(g, g2, pinned=(0,)) is None
    # an automorphism-fixing pin: pin the centre and one methyl of neopentane on itself
    m = find_isomorphism(g, g, pinned=(0, 1))
    assert m[0] == 0 and m[1] == 1


def test_pinned_respected_when_a_map_exists():
    # 0-1-2 path with the ends pinned: the identity is the only map
    g = Graph.from_parts([6, 6, 6], [(0, 1, 1.0), (1, 2, 1.0)])
    assert find_isomorphism(g, g, pinned=(0,)) == {0: 0, 1: 1, 2: 2}
    h = Graph.from_parts([6, 6, 6], [(1, 0, 1.0), (0, 2, 1.0)])  # centre is atom 0
    assert find_isomorphism(g, h, pinned=(1,)) is None
    assert find_isomorphism(g, h) == {0: 1, 1: 0, 2: 2}


def test_admissible_is_respected_and_the_search_goes_on():
    g = graph_of(fx.neopentane())
    seen = []

    def no_fixed_centre_methyl(m):
        seen.append(dict(m))
        return m[1] != 1

    m = find_isomorphism(g, g, admissible=no_fixed_centre_methyl)
    assert m is not None and m[1] != 1
    assert_is_isomorphism(g, g, m)
    assert seen[0] == {i: i for i in range(g.n)}  # identity offered first
    assert len(seen) > 1
    assert find_isomorphism(g, g, admissible=lambda m: False) is None


def test_twin_members_map_identity_first():
    # the three H of one methyl are interchangeable: mapping the molecule to itself moves none
    asset = fx.ethane()
    g = graph_of(asset)
    assert find_isomorphism(g, g) == {i: i for i in range(g.n)}


def test_find_isomorphism_respects_the_budget():
    g = graph_of(fx.c60())
    g2 = graph_of(fx.relabel(fx.c60(), 9))
    with pytest.raises(ChemKitError) as info:
        find_isomorphism(g, g2, budget=1)
    assert info.value.payload.error_code == ErrorCode.TOPOLOGY_SEARCH_LIMIT


def test_pinned_index_outside_a_graph_is_a_value_error():
    g = Graph.from_parts([6, 6], [(0, 1, 1.0)])
    with pytest.raises(ValueError):
        find_isomorphism(g, g, pinned=(5,))


# ---- the R1 gates (each under 60 s and 300 MB; recorded by the proof, asserted here) -----------

GATES = {
    "neopentane": lambda: fx.neopentane(),
    "c20": lambda: fx.alkane(20),
    "c60": lambda: fx.c60(),
}


@pytest.mark.parametrize("name", sorted(GATES))
def test_gate_returns_within_the_default_budget(name):
    g = graph_of(GATES[name]())
    budget = Budget(1_000_000)
    tracemalloc.start()
    t0 = time.perf_counter()
    canonical_form(g, budget)
    wall = time.perf_counter() - t0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert budget.used < 1_000_000
    assert wall < 60.0
    assert peak < 300 * 1024 * 1024


def test_gate_1000_atom_alkane_returns_within_the_default_budget():
    g = graph_of(fx.alkane(333))
    assert g.n == 1001
    budget = Budget(1_000_000)
    tracemalloc.start()
    t0 = time.perf_counter()
    canonical_form(g, budget)
    wall = time.perf_counter() - t0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert budget.used < 1_000_000
    assert wall < 60.0
    assert peak < 300 * 1024 * 1024


def test_relabelled_1000_atom_alkane_finds_a_valid_map():
    asset = fx.alkane(333)
    g, g2 = graph_of(asset), graph_of(fx.relabel(asset, 4))
    m = find_isomorphism(g, g2)
    assert m is not None
    assert_is_isomorphism(g, g2, m)


# ---- the engine against brute force on small graphs ---------------------------------------------


def _all_pairs(n):
    return [(i, j) for i in range(n) for j in range(i + 1, n)]


def _brute_canonical(z, edges, n):
    """The smallest relabelled (z, sorted edge list) over every permutation of ``n`` atoms."""
    import itertools

    best = None
    for perm in itertools.permutations(range(n)):
        zz = [0] * n
        for i in range(n):
            zz[perm[i]] = z[i]
        ee = sorted(
            (min(perm[i], perm[j]), max(perm[i], perm[j]), o) for i, j, o in edges
        )
        cand = (tuple(zz), tuple(ee))
        if best is None or cand < best:
            best = cand
    return best


def _check_classes(graphs, n):
    by_brute = {}
    by_engine = {}
    for idx, (z, edges) in enumerate(graphs):
        g = Graph.from_parts(z, edges)
        by_brute.setdefault(_brute_canonical(z, edges, n), []).append(idx)
        by_engine.setdefault(canonical_form(g, Budget(100_000)).serial, []).append(idx)
    assert sorted(by_brute.values()) == sorted(by_engine.values())
    return by_brute


def test_canonical_form_classes_match_brute_force_on_all_graphs_of_5_atoms():
    pairs = _all_pairs(5)
    graphs = []
    for mask in range(1 << len(pairs)):
        graphs.append(
            ([6] * 5, [(i, j, 1.0) for k, (i, j) in enumerate(pairs) if mask >> k & 1])
        )
    classes = _check_classes(graphs, 5)
    assert len(classes) == 34  # the graphs on 5 unlabelled vertices


def test_canonical_form_classes_match_brute_force_with_orders_and_elements():
    pairs = _all_pairs(4)
    graphs = []
    for code in range(3 ** len(pairs)):
        edges, c = [], code
        for i, j in pairs:
            c, d = divmod(c, 3)
            if d:
                edges.append((i, j, float(d)))
        for z in ([6, 6, 6, 6], [6, 6, 7, 7], [6, 7, 7, 8]):
            graphs.append((z, edges))
    _check_classes(graphs, 4)


def test_canonical_form_classes_match_brute_force_on_sampled_graphs_of_6_atoms():
    pairs = _all_pairs(6)
    graphs, state = [], 12345
    for _ in range(500):
        edges = []
        for i, j in pairs:
            state = (state * 1103515245 + 12345) % (1 << 31)
            if state >> 16 & 3 == 0:
                edges.append((i, j, 1.0))
        graphs.append(([6] * 6, edges))
    _check_classes(graphs, 6)


def test_find_isomorphism_agrees_with_brute_force_on_all_graphs_of_5_atoms():
    pairs = _all_pairs(5)
    graphs = []
    for mask in range(1 << len(pairs)):
        graphs.append(
            Graph.from_parts(
                [6] * 5,
                [(i, j, 1.0) for k, (i, j) in enumerate(pairs) if mask >> k & 1],
            )
        )
    canon = [canonical_form(g, Budget(100_000)).serial for g in graphs]
    for a in range(0, len(graphs), 7):
        for b in range(0, len(graphs), 13):
            m = find_isomorphism(graphs[a], graphs[b], budget=100_000)
            assert (m is not None) == (canon[a] == canon[b])
            if m is not None:
                assert_is_isomorphism(graphs[a], graphs[b], m)


# ---- depth safety (U1): no RecursionError inside the budget ------------------------------------


def _water_graph(k):
    z = [8, 1, 1] * k
    edges = []
    for m in range(k):
        edges += [(3 * m, 3 * m + 1, 1.0), (3 * m, 3 * m + 2, 1.0)]
    return Graph.from_parts(z, edges)


def _hub_graph(k):
    """A hub joined to ``k`` identical two-atom arms: the search must individualise ``k`` times."""
    z = [6] + [6, 7] * k
    edges = [(0, 1 + 2 * i, 1.0) for i in range(k)] + [
        (1 + 2 * i, 2 + 2 * i, 1.0) for i in range(k)
    ]
    return Graph.from_parts(z, edges)


def test_more_than_1000_identical_fragments_find_a_map_without_recursion_error():
    g = _water_graph(1100)
    budget = Budget(1_000_000)
    m = find_isomorphism(g, g, budget=budget)
    assert m == {i: i for i in range(g.n)}
    assert 1000 < budget.used < 1_000_000


def test_more_than_1000_identical_fragments_canonicalise():
    form = canonical_form(_water_graph(1100), Budget(1_000_000))
    assert sorted(form.labelling) == list(range(3300))


def test_a_search_deeper_than_the_recursion_limit_still_returns():
    import inspect
    import sys

    g = _hub_graph(30)
    g2 = Graph.from_parts(list(g.z), [(i, j, o) for i, j, o in g.edges])
    saved = sys.getrecursionlimit()
    sys.setrecursionlimit(len(inspect.stack(0)) + 15)  # under the 30 nested levels
    try:
        form = canonical_form(g, Budget(1_000_000))
        m = find_isomorphism(g, g2, budget=Budget(1_000_000))
    finally:
        sys.setrecursionlimit(saved)
    assert sorted(form.labelling) == list(range(g.n))
    assert m == {i: i for i in range(g.n)}


def test_a_budget_smaller_than_the_depth_raises_the_limit_error_not_recursion_error():
    g = _hub_graph(30)
    with pytest.raises(ChemKitError) as info:
        canonical_form(g, Budget(5))
    assert info.value.payload.error_code == ErrorCode.TOPOLOGY_SEARCH_LIMIT
    with pytest.raises(ChemKitError):
        find_isomorphism(g, g, budget=5)
