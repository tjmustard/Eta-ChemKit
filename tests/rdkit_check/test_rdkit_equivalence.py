"""``rdkit_connectivity`` against RDKit itself, live (OPR.0.3.1.4, mission R2, R8, R18; US5).

Every structure is run through ``infer_bonds(a, rule="rdkit_connectivity")`` and through the attributed
copy of Eta-RxnCat's ``perceive_bonds`` (``tests/oracles/rxncat_perceive_bonds.py``, RDKit's
``DetermineConnectivity``); any difference fails with the structure, the edges only in ChemKit and the
edges only in RDKit. The module runs in the RDKit check environment (``tools/rdkit_check``) only.

The default suite has no RDKit and skips the module with "rdkit check environment not active". With
``CHEMKIT_REQUIRE_RDKIT_CHECK=1`` a missing rdkit, or an unset ``ETA_TSOPT_REPO`` or
``ETA_RXNCAT_REPO``, is a failure. Nothing is written to ``tests/candidate_outputs/`` or
``tests/fixtures/``, and no coordinate of Eta-TSOpt is committed (read with ``git show`` at test time).
"""

from __future__ import annotations

import os
import platform
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

REQUIRED = os.environ.get("CHEMKIT_REQUIRE_RDKIT_CHECK") == "1"
try:
    import rdkit  # noqa: F401
except ImportError:
    if REQUIRED:
        pytest.fail(
            "CHEMKIT_REQUIRE_RDKIT_CHECK=1 but rdkit is not importable", pytrace=False
        )
    pytest.skip("rdkit check environment not active", allow_module_level=True)

import _bond_sets as sets
import numpy as np
from _geometry_builders import FIXTURES
from oracles.rxncat_perceive_bonds import as_state, perceive_bonds
from test_bond_rules_tsopt import ALLOW_LIST, TSOPT_COMMIT, read_allow_listed

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.geom import infer_bonds

RULE = "rdkit_connectivity"


def _edges(bonds) -> frozenset[tuple[int, int]]:
    return frozenset((b.i, b.j) for b in bonds)


def _oracle(asset: ChemicalAsset) -> frozenset[tuple[int, int]]:
    return frozenset(perceive_bonds(as_state(asset)))


def _compare(label: str, assets: list[tuple[str, ChemicalAsset]]) -> int:
    failures = []
    for name, asset in assets:
        got = _edges(infer_bonds(asset, rule=RULE))
        expected = _oracle(asset)
        if got != expected:
            failures.append(
                f"{name}: symbols={list(asset.symbols)} coords={asset.coords_array().tolist()} "
                f"only in ChemKit={sorted(got - expected)} only in RDKit={sorted(expected - got)}"
            )
    assert not failures, (
        f"{label}: {len(failures)} of {len(assets)} differ:\n" + "\n".join(failures[:5])
    )
    print(f"SET {label}: {len(assets)} structures, 0 differences")
    return len(assets)


def test_the_environment_is_recorded():
    import rdkit

    print(
        f"ENV platform={platform.platform()} machine={platform.machine()} rdkit={rdkit.__version__}"
    )
    assert rdkit.__version__


def test_required_mode_has_both_repositories():
    if REQUIRED:
        for var in ("ETA_TSOPT_REPO", "ETA_RXNCAT_REPO"):
            assert os.environ.get(var), (
                f"CHEMKIT_REQUIRE_RDKIT_CHECK=1 but {var} is not set"
            )


def test_builder_structures():
    assets = [(name, build().asset) for name, build in sorted(FIXTURES.items())]
    assert _compare("builders", assets) == len(FIXTURES) >= 19


def test_seeded_boxes_set_a():
    assert (
        _compare(
            "a: seeded boxes",
            [(f"box{k}", a) for k, a in enumerate(sets.seeded_boxes())],
        )
        == 200
    )


def test_h_clusters_set_b():
    assert (
        _compare(
            "b: H clusters", [(f"hcl{k}", a) for k, a in enumerate(sets.h_clusters())]
        )
        == 200
    )


def test_boundary_pairs_set_c():
    assets = sets.rdkit_boundary_set()
    named = [(f"rdkit_boundary{k}", a) for k, a in enumerate(assets)]
    # the preconditions: ``at`` bonds and one float32 step above does not, by RDKit itself
    for k in range(0, len(assets), 3):
        assert _oracle(assets[k + 1]) == {(0, 1)}, k
        assert _oracle(assets[k + 2]) == set(), k
    assert _compare("c: rdkit boundary", named) == len(assets)
    # the other rules' boundary sets are ordinary inputs here too
    other = [
        (f"cordero_boundary{k}", a) for k, a in enumerate(sets.cordero_boundary_set())
    ]
    other += [
        (f"pyykko_boundary{k}", a) for k, a in enumerate(sets.pyykko_boundary_set())
    ]
    _compare("c: other rules' boundaries", other)


def test_cap_set_d():
    assert (
        _compare("d: cap", [(f"cap{k}", a) for k, a in enumerate(sets.cap_set())]) == 4
    )


def test_order_lattices_set_e():
    assets = sets.order_lattices()
    assert (
        _compare("e: order lattices", [(f"lat{k}", a) for k, a in enumerate(assets)])
        == 60
    )


def test_synthetic_cases_agree_with_rdkit():
    cases = sets.rdkit_cases()
    for name, (asset, expected) in cases.items():
        assert _oracle(asset) == expected, (
            f"{name}: the hand-derived literal disagrees with RDKit"
        )
    _compare("R8 synthetic", [(n, a) for n, (a, _e) in cases.items()])


# R18, ruled by the lead 01-01: ChemKit keeps Cordero 2008 Table 2 (V 1.53, Ra 2.21, read twice from the
# paper); RDKit's table holds 1.52 and 2.20. These two are the rule's only named radius divergences.
RCOV_DIVERGENCES = {23: (1.53, 1.52), 88: (2.21, 2.20)}


def test_rcov_float32_images_equal_rdkits_for_z_1_to_96_except_v_and_ra():
    from rdkit import Chem

    from eta_chemkit.core.elements import SYMBOLS

    table = Chem.GetPeriodicTable()
    differing = {}
    for z in range(1, 97):
        mine = np.float32(sets.rdkit_radius(SYMBOLS[z - 1]))
        theirs = np.float32(table.GetRcovalent(z))
        if mine != theirs:
            differing[z] = (
                sets.rdkit_radius(SYMBOLS[z - 1]),
                float(table.GetRcovalent(z)),
            )
    assert differing == RCOV_DIVERGENCES, differing
    print(
        "R18: 94 float32 images equal (Mn/Fe/Co low spin); differ only V and Ra:",
        differing,
    )


def test_tsopt_allow_list():
    repo = os.environ.get("ETA_TSOPT_REPO")
    if not repo:
        pytest.skip(
            "ETA_TSOPT_REPO is not set"
        )  # REQUIRED mode fails in the test above
    assets = read_allow_listed(repo, TSOPT_COMMIT, ALLOW_LIST)
    assert len(assets) == 3
    _compare("ADR-0016 (Eta-TSOpt 56a8b81)", sorted(assets.items()))


# Eta-RxnCat allow-list (OPR.0.3.1.5, mission R3, US8). Structures are read at test time from the
# repository named by ``ETA_RXNCAT_REPO`` by ``git -C <repo> show``-style access at the pinned commit
# only (argument list, no shell, ``core.fsmonitor=false``, blob oid checked); no coordinate is committed.
#
# Lineage rule: an entry is listed only if RxnCat's own metadata says RxnCat computed it and its whole
# input lineage is free of OIN-SMILES, a paper's SI, held-out data and third-party datasets.
# Included (two), both from ``tests/e2e/data/cases/sn2-cl-identity-parthiban2001/SOURCES.md`` at
# ``bec7fa5``: "No coordinate comes from the paper. ``seeds.py`` (in this directory) writes
# ``xyz/cpx.xyz``, ``xyz/ts.xyz`` and ``graph/sn2.graph.yaml``" (cpx: C1 at the origin, Cl0 at +z 1.8 A,
# Cl2 at -z 3.2 A, C-H 1.09 A; ts: both C-Cl 2.3 A, planar CH3, C-H 1.08 A: hand-set round numbers).
# ``docs/licence-inventory.md`` agrees: "No coordinates. One printed number (13.61 kcal/mol) ... the
# case's structures are built by ``seeds.py``".
# Excluded, with the reason from RxnCat's own metadata (no candidate was opened):
#   - tests/e2e/data/structures/starts/* (35 start files) and the v0.10.7 results built from them:
#     ``RECIPE.md`` and ADR-0112 say the elements, bonds and atom order "came from the 23 old structure
#     files" (the replaced ones whose source did not allow sharing), so the lineage reaches a paper's SI.
#   - tests/e2e/data/cases/ru-metathesis-martinez2022 and its results: coordinates from the paper's SI.
#   - cpa-aza-cope-falcone2021, nhc-michael-wang2020, ir-ps-hydrogenation-faiges2021: read from the
#     user's own copy of the SI; their results descend from SI coordinates.
#   - tests/fixtures/v0.10.5 and v0.10.6 sn2 ts_review results (UMA/GFN2 saddles): relaxed outputs whose
#     input lineage the metadata consulted does not state; unstated means excluded (the seeds above are
#     the entries).
#   - tests/fixtures/v0.10.0 cu_ts / crest_cu_ts: no provenance statement read in the metadata consulted.
#   - tests/fixtures/v0.3.0 to v0.8.0 (XYZ or JSON structure fixtures): origin not stated in the
#     metadata consulted; excluded.
ETA_RXNCAT_COMMIT = "bec7fa5"
_SN2 = "tests/e2e/data/cases/sn2-cl-identity-parthiban2001/xyz"
RXNCAT_ALLOW_LIST = {
    "sn2_cpx": (f"{_SN2}/cpx.xyz", "b5083f3df88c4520b2d5e95a9feb9bb13da40e1f"),
    "sn2_ts": (f"{_SN2}/ts.xyz", "84c1ac59b911fbaf1f3b8ae2ae7d2d8f565c086f"),
}


def test_rxncat_allow_list():
    repo = os.environ.get("ETA_RXNCAT_REPO")
    if not repo:
        pytest.skip(
            "ETA_RXNCAT_REPO is not set"
        )  # REQUIRED mode fails in the test above
    assets = read_allow_listed(repo, ETA_RXNCAT_COMMIT, RXNCAT_ALLOW_LIST)
    assert len(assets) == 2
    _compare("Eta-RxnCat allow-list (bec7fa5)", sorted(assets.items()))
