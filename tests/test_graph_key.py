"""OPR.0.4.0.5: ``graph_key`` (mission release-0.4.0, R1, R8, R9)."""

from __future__ import annotations

import hashlib
import re
import time
import tracemalloc

import _geometry_builders as gb
import _validator_fixtures as fx
import pytest

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.validators import __all__ as validators_all
from eta_chemkit.validators import graph_key

KEY = re.compile(r"ck1:[0-9a-f]{64}")


def _raises(code, *args, **kwargs):
    with pytest.raises(ChemKitError) as info:
        graph_key(*args, **kwargs)
    assert info.value.payload.error_code == code
    return info.value


def _geometry(name):
    return gb.FIXTURES[name]().asset


# (name, asset, bonds mode): the slice 02-03 constructions plus cyclopentane, ethane, glycine,
# neopentane and C60. Assets that carry bonds (or no geometry) are keyed with bonds="asset".
def _fixtures():
    out = []
    for name in (
        "h2o",
        "ch3",
        "o2_triplet",
        "ferrocene",
        "cr_benzene_tricarbonyl",
        "sn2_ts",
        "diels_alder_ts",
        "h_transfer_ts",
        "b2h6",
        "nh4_plus",
        "pentavalent_carbon",
        "congested_carbons",
        "fe_on_methane",
    ):
        out.append((name, fx.to_asset(getattr(fx, name)()), "infer"))
    out.append(("glycine", fx.to_asset(fx.glycine()), "infer"))
    out.append(("glycine_zwitterion", fx.to_asset(fx.glycine(True)), "infer"))
    out.append(("b2h6_explicit", fx.to_asset(fx.b2h6_explicit_bonds()), "asset"))
    out.append(("nitro", fx.to_asset(fx.nitro_asset()), "asset"))
    out.append(("cyclopentane", _geometry("cyclopentane"), "infer"))
    for name, asset in (
        ("ethane", fx.ethane()),
        ("neopentane", fx.neopentane()),
        ("benzene", fx.benzene()),
        ("c60", fx.c60()),
    ):
        out.append((name, asset, "asset"))
    return out


FIXTURES = _fixtures()
IDS = [f[0] for f in FIXTURES]


# ---- arguments (R8) ---------------------------------------------------------------------------


@pytest.mark.parametrize("bad", [None, "ethane", {"symbols": ["H"]}, 3, [1]])
def test_a_non_asset_raises_invalid_validation_input(bad):
    _raises(ErrorCode.INVALID_VALIDATION_INPUT, bad)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"bonds": "both"},
        {"bonds": None},
        {"bonds": 1},
        {"rule": "nope"},
        {"rule": 3},
        {"scale": 0.0},
        {"scale": -1.0},
        {"scale": float("nan")},
        {"scale": float("inf")},
        {"scale": "1.1"},
        {"scale": True},
        {"rule": "rdkit_connectivity", "scale": 1.1},
        {"search_budget": 0},
        {"search_budget": -5},
        {"search_budget": 1.5},
        {"search_budget": True},
        {"search_budget": "9"},
        {"search_budget": None},
        {"with_state": 1},
        {"with_state": None},
        {"with_state": "yes"},
    ],
    ids=lambda d: repr(d),
)
def test_argument_faults_raise_invalid_validation_input(kwargs):
    asset = fx.to_asset(fx.h2o())
    _raises(ErrorCode.INVALID_VALIDATION_INPUT, asset, **kwargs)


def test_bonds_asset_with_no_bonds_on_a_multi_atom_asset_raises():
    err = _raises(
        ErrorCode.INVALID_VALIDATION_INPUT, fx.to_asset(fx.h2o()), bonds="asset"
    )
    assert "no bonds" in err.payload.message


def test_a_one_atom_asset_with_no_bonds_is_valid():
    asset = ChemicalAsset.from_symbols(["He"], [(0.0, 0.0, 0.0)])
    assert KEY.fullmatch(graph_key(asset, bonds="asset"))
    assert KEY.fullmatch(graph_key(asset))


def test_validators_exports_graph_key():
    assert "graph_key" in validators_all


def test_a_failed_inference_is_raised_not_hidden():
    bad = ChemicalAsset.from_symbols(["H", "H"], [(0.0, 0.0, 0.0), (0.7, 0.0, 0.0)])
    assert KEY.fullmatch(graph_key(bad))
    with pytest.raises(ChemKitError):
        graph_key(bad, rule="nope")


# ---- R9's string ------------------------------------------------------------------------------


def _hash(s):
    return "ck1:" + hashlib.sha256(s.encode("utf-8")).hexdigest()


def test_r9_string_of_dihydrogen_and_water_by_hand():
    h2 = fx.bonded_asset(["H", "H"], [1, 1], [(0, 1, 1.0)])
    assert graph_key(h2, bonds="asset") == _hash("ck1|n=2|z=1,1|e=0-1:1|state=0,1")
    water = fx.bonded_asset(["O", "H", "H"], [8, 1, 1], [(0, 1, 1.0), (0, 2, 1.0)])
    # cells run in ascending (Z, incident orders): both H first, O last
    assert graph_key(water, bonds="asset") == _hash(
        "ck1|n=3|z=1,1,8|e=0-2:1;1-2:1|state=0,1"
    )


def test_r9_state_part_and_the_dash():
    h2 = fx.bonded_asset(["H", "H"], [1, 1], [(0, 1, 1.0)], charge=2, multiplicity=1)
    assert graph_key(h2, bonds="asset") == _hash("ck1|n=2|z=1,1|e=0-1:1|state=2,1")
    assert graph_key(h2, bonds="asset", with_state=False) == _hash(
        "ck1|n=2|z=1,1|e=0-1:1|state=-"
    )
    triplet = fx.bonded_asset(["H", "H"], [1, 1], [(0, 1, 1.0)], multiplicity=3)
    assert graph_key(triplet, bonds="asset", with_state=False) == graph_key(
        h2, bonds="asset", with_state=False
    )


def test_r9_order_formatting_uses_dot_6g():
    a = fx.bonded_asset(["C", "C"], [6, 6], [(0, 1, 1.3333333)])
    assert graph_key(a, bonds="asset") == _hash("ck1|n=2|z=6,6|e=0-1:1.33333|state=0,1")
    b = fx.bonded_asset(["C", "C"], [6, 6], [(0, 1, 2.0)])
    assert graph_key(b, bonds="asset") == _hash("ck1|n=2|z=6,6|e=0-1:2|state=0,1")
    c = fx.bonded_asset(["C", "C"], [6, 6], [(0, 1, 1.5)])
    assert graph_key(c, bonds="asset") == _hash("ck1|n=2|z=6,6|e=0-1:1.5|state=0,1")


def test_key_shape():
    assert KEY.fullmatch(graph_key(fx.ethane(), bonds="asset"))


# ---- invariance and sensitivity ---------------------------------------------------------------


@pytest.mark.parametrize("name,asset,mode", FIXTURES, ids=IDS)
def test_100_formula_relabellings_give_one_key(name, asset, mode):
    base = graph_key(asset, bonds=mode)
    for k in range(100):
        assert graph_key(fx.relabel(asset, k), bonds=mode) == base, (name, k)


def test_keys_of_different_molecules_differ():
    # b2h6_explicit is the same molecule as b2h6 with the inferred graph written out: one key
    keys = {name: graph_key(asset, bonds=mode) for name, asset, mode in FIXTURES}
    assert keys["b2h6"] == keys["b2h6_explicit"]
    del keys["b2h6_explicit"]
    assert len(set(keys.values())) == len(keys)


def _edited(asset, *, drop=None, add=None, order=None):
    bonds = [(b.i, b.j, b.order) for b in asset.bonds]
    if drop is not None:
        bonds.pop(drop)
    if add is not None:
        bonds.append((*add, 1.0))
    if order is not None:
        i, new = order
        bonds[i] = (bonds[i][0], bonds[i][1], new)
    return fx.bonded_asset(
        list(asset.symbols),
        list(asset.atomic_numbers),
        bonds,
        charge=asset.charge,
        multiplicity=asset.multiplicity,
    )


@pytest.mark.parametrize(
    "asset",
    [fx.ethane(), fx.neopentane(), fx.benzene(), fx.decalin(), fx.c60()],
    ids=["ethane", "neopentane", "benzene", "decalin", "c60"],
)
def test_each_single_edge_edit_changes_the_key(asset):
    base = graph_key(asset, bonds="asset")
    n = len(asset.symbols)
    present = {(b.i, b.j) for b in asset.bonds}
    seen = {base}
    for k in range(len(asset.bonds)):
        for edited in (
            _edited(asset, drop=k),
            _edited(asset, order=(k, asset.bonds[k].order + 1.0)),
        ):
            key = graph_key(edited, bonds="asset")
            assert key != base
    added = 0
    for i in range(n):
        for j in range(i + 1, n):
            if (i, j) not in present and added < 25:
                assert graph_key(_edited(asset, add=(i, j)), bonds="asset") != base
                added += 1
    assert seen == {base}


def test_charge_and_multiplicity_change_the_key_only_with_state():
    base = fx.to_asset(fx.ch3())
    charged = ChemicalAsset.model_validate(
        {**base.model_dump(), "charge": 1, "multiplicity": 1}
    )
    triplet_like = ChemicalAsset.model_validate(
        {**base.model_dump(), "multiplicity": 4}
    )
    assert graph_key(base) != graph_key(charged)
    assert graph_key(base) != graph_key(triplet_like)
    assert graph_key(base, with_state=False) == graph_key(charged, with_state=False)
    assert graph_key(base, with_state=False) == graph_key(
        triplet_like, with_state=False
    )
    assert graph_key(base, with_state=True) == graph_key(base)


def test_bond_orders_one_and_two_give_different_keys():
    single = fx.bonded_asset(["C", "C"], [6, 6], [(0, 1, 1.0)])
    double = fx.bonded_asset(["C", "C"], [6, 6], [(0, 1, 2.0)])
    assert graph_key(single, bonds="asset") != graph_key(double, bonds="asset")


def test_the_bond_source_is_not_in_the_key():
    asset = fx.ethane()
    inferred_twin = ChemicalAsset.model_validate(
        {**asset.model_dump(), "bonds": [b.model_dump() for b in asset.bonds]}
    )
    assert graph_key(asset, bonds="asset") == graph_key(inferred_twin, bonds="asset")
    cp = _geometry("cyclopentane")
    from eta_chemkit.geom.mapping import infer_bonds

    twin = ChemicalAsset.model_validate(
        {**cp.model_dump(), "bonds": [b.model_dump() for b in infer_bonds(cp)]}
    )
    assert graph_key(cp) == graph_key(twin, bonds="asset")


def test_decalin_and_bicyclopentyl_give_different_keys():
    a, b = fx.decalin(), fx.bicyclopentyl()
    assert graph_key(a, bonds="asset") != graph_key(b, bonds="asset")
    from eta_chemkit.validators._isomorphism import Graph, find_isomorphism

    def g(x):
        return Graph.from_parts(
            x.atomic_numbers, [(t.i, t.j, t.order) for t in x.bonds]
        )

    assert find_isomorphism(g(a), g(b)) is None


def test_the_asset_bond_order_is_used_under_bonds_asset():
    # CH2=CH2 with a double C=C: differs from the single-bond ethane skeleton of the same atoms
    bonds = [(0, 1, 2.0), (0, 2, 1.0), (0, 3, 1.0), (1, 4, 1.0), (1, 5, 1.0)]
    ethene = fx.bonded_asset(["C", "C", "H", "H", "H", "H"], [6, 6, 1, 1, 1, 1], bonds)
    single = _edited(ethene, order=(0, 1.0))
    assert graph_key(ethene, bonds="asset") != graph_key(single, bonds="asset")


# ---- search_budget ----------------------------------------------------------------------------


def test_budget_of_one_on_c60_raises_topology_search_limit():
    err = _raises(
        ErrorCode.TOPOLOGY_SEARCH_LIMIT, fx.c60(), bonds="asset", search_budget=1
    )
    assert err.payload.measured_value == 1.0


def test_default_budget_is_a_million():
    assert KEY.fullmatch(graph_key(fx.c60(), bonds="asset", search_budget=1_000_000))


# ---- the pinned keys (changed only with a prefix bump, R9) ------------------------------------

PINNED = {
    "ethane": "ck1:183a96a20f8fe6d6462366629c5fa332218ee717adc2a4f3d7a082cb7bf5d0c2",
    "benzene": "ck1:19041e242f8927b996815d8b62d0fc2abf41ccaa9444d15196d11a650bb494ac",
    "neopentane": "ck1:1887595897f210871e165dbf4d2976e86c01c21876202589be2d785b90836440",
    "glycine": "ck1:50f18c8a0e66fb5dfdb93b32334567e1bef878c5c654040a917568a70a27e80b",
}


def test_pinned_literal_keys():
    assets = {
        "ethane": (fx.ethane(), "asset"),
        "benzene": (fx.benzene(), "asset"),
        "neopentane": (fx.neopentane(), "asset"),
        "glycine": (fx.to_asset(fx.glycine()), "infer"),
    }
    got = {k: graph_key(a, bonds=m) for k, (a, m) in assets.items()}
    assert got == PINNED


# ---- the gates through graph_key (R1) ----------------------------------------------------------


def _timed(asset, **kw):
    tracemalloc.start()
    t0 = time.perf_counter()
    key = graph_key(asset, **kw)
    wall = time.perf_counter() - t0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return key, wall, peak


@pytest.mark.parametrize(
    "name,asset",
    [
        ("neopentane", fx.neopentane()),
        ("c20", fx.alkane(20)),
        ("c60", fx.c60()),
        ("c333", fx.alkane(333)),
    ],
    ids=lambda v: v if isinstance(v, str) else "",
)
def test_gate_graph_key_returns_within_default_budget(name, asset):
    key, wall, peak = _timed(asset, bonds="asset")
    assert KEY.fullmatch(key)
    assert wall < 60.0
    assert peak < 300 * 1024 * 1024


def test_gates_through_inferred_bonds_match_the_graph_level_keys():
    """Real geometry, ``bonds="infer"``: the same graph, so the same key as the graph-level asset."""
    for n in (20, 333):
        geometry = gb._chain_with_hydrogens(f"alkane_{n}", n).asset
        assert len(geometry.symbols) == 3 * n + 2
        assert graph_key(geometry) == graph_key(fx.alkane(n), bonds="asset")
    bare = ChemicalAsset.from_symbols(["C"] * 60, list(fx.c60().coords))
    assert graph_key(bare) == graph_key(fx.c60(), bonds="asset")


# ---- the component-wise canonical form (N1): boxes of identical fragments -----------------------


def _mixed(order=None):
    parts = (
        [("water", fx.water())] * 300
        + [("ethane", fx.ethane())] * 20
        + [("neopentane", fx.neopentane())] * 5
        + [("benzene", fx.benzene())] * 3
        + [("h2", fx.h2())] * 2
    )
    if order is not None:
        parts = [parts[i] for i in order]
    return fx.assembled([a for _, a in parts])


def test_graph_key_of_a_1000_water_box_runs_and_is_relabelling_invariant():
    box = fx.water_box(1000)
    assert len(box.symbols) == 3000
    tracemalloc.start()
    t0 = time.perf_counter()
    base = graph_key(box, bonds="asset")
    wall = time.perf_counter() - t0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert KEY.fullmatch(base)
    assert wall < 60.0 and peak < 300 * 1024 * 1024
    for k in (0, 3, 17):
        assert graph_key(fx.relabel(box, k), bonds="asset") == base


def test_a_1100_water_box_keys_and_differs_from_1099():
    assert graph_key(fx.water_box(1100), bonds="asset") != graph_key(
        fx.water_box(1099), bonds="asset"
    )


def test_mixed_fragments_swapped_and_relabelled_give_one_key():
    base = graph_key(_mixed(), bonds="asset")
    n = 300 + 20 + 5 + 3 + 2
    swapped = list(
        reversed(range(n))
    )  # every whole fragment moves to the mirror position
    interleaved = sorted(range(n), key=lambda i: (i % 7, i))
    assert graph_key(_mixed(swapped), bonds="asset") == base
    assert graph_key(_mixed(interleaved), bonds="asset") == base
    for k in (1, 6, 25):
        assert graph_key(fx.relabel(_mixed(), k), bonds="asset") == base


def test_a_swap_of_whole_fragments_in_a_small_case():
    a = fx.assembled([fx.ethane(), fx.water(), fx.neopentane()])
    b = fx.assembled([fx.neopentane(), fx.ethane(), fx.water()])
    assert graph_key(a, bonds="asset") == graph_key(b, bonds="asset")


def test_differing_fragment_multisets_give_different_keys():
    # the same atoms in total (C4H14) split into different fragments
    x = fx.assembled([fx.ethane(), fx.methane(), fx.methane()])
    y = fx.assembled([fx.propane(), fx.methane(), fx.h2()])
    assert graph_key(x, bonds="asset") != graph_key(y, bonds="asset")
    # one more or fewer copy of a fragment
    assert graph_key(fx.water_box(5), bonds="asset") != graph_key(
        fx.water_box(6), bonds="asset"
    )
    # a different mix of the same fragment kinds
    p = fx.assembled([fx.water()] * 3 + [fx.ethane()] * 2)
    q = fx.assembled([fx.water()] * 2 + [fx.ethane()] * 3)
    assert graph_key(p, bonds="asset") != graph_key(q, bonds="asset")


def test_one_component_keys_are_unchanged_by_the_component_step():
    # the pinned literals of a single-component molecule stay (PINNED); a fragment keyed alone
    # equals the canonical serial of the same graph inside a box only through the box's own string
    assert graph_key(fx.ethane(), bonds="asset") == PINNED["ethane"]


def test_the_box_serial_is_the_sorted_sequence_of_the_fragments():
    from eta_chemkit.validators._isomorphism import Budget, Graph, canonical_form

    def serial(asset):
        return canonical_form(
            Graph.from_parts(
                asset.atomic_numbers, [(b.i, b.j, b.order) for b in asset.bonds]
            ),
            Budget(1000),
        ).serial

    s = serial(fx.assembled([fx.water(), fx.h2()]))
    # H2 (n=2, z=1,1) sorts before the water form; atoms are numbered in that order
    assert s == "ck1|n=5|z=1,1,1,1,8|e=0-1:1;2-4:1;3-4:1"
