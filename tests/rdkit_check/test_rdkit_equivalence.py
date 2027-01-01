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
        pytest.fail("CHEMKIT_REQUIRE_RDKIT_CHECK=1 but rdkit is not importable", pytrace=False)
    pytest.skip("rdkit check environment not active", allow_module_level=True)

import _bond_sets as sets  # noqa: E402
import numpy as np  # noqa: E402
from _geometry_builders import FIXTURES  # noqa: E402
from oracles.rxncat_perceive_bonds import as_state, perceive_bonds  # noqa: E402
from test_bond_rules_tsopt import ALLOW_LIST, TSOPT_COMMIT, read_allow_listed  # noqa: E402

from eta_chemkit.core.asset import ChemicalAsset  # noqa: E402
from eta_chemkit.geom import infer_bonds  # noqa: E402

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
    assert not failures, f"{label}: {len(failures)} of {len(assets)} differ:\n" + "\n".join(
        failures[:5]
    )
    print(f"SET {label}: {len(assets)} structures, 0 differences")
    return len(assets)


def test_the_environment_is_recorded():
    import rdkit

    print(f"ENV platform={platform.platform()} machine={platform.machine()} rdkit={rdkit.__version__}")
    assert rdkit.__version__


def test_required_mode_has_both_repositories():
    if REQUIRED:
        for var in ("ETA_TSOPT_REPO", "ETA_RXNCAT_REPO"):
            assert os.environ.get(var), f"CHEMKIT_REQUIRE_RDKIT_CHECK=1 but {var} is not set"


def test_builder_structures():
    assets = [(name, build().asset) for name, build in sorted(FIXTURES.items())]
    assert _compare("builders", assets) == len(FIXTURES) >= 19


def test_seeded_boxes_set_a():
    assert _compare("a: seeded boxes", [(f"box{k}", a) for k, a in enumerate(sets.seeded_boxes())]) == 200


def test_h_clusters_set_b():
    assert _compare("b: H clusters", [(f"hcl{k}", a) for k, a in enumerate(sets.h_clusters())]) == 200


def test_boundary_pairs_set_c():
    assets = sets.rdkit_boundary_set()
    named = [(f"rdkit_boundary{k}", a) for k, a in enumerate(assets)]
    # the preconditions: ``at`` bonds and one float32 step above does not, by RDKit itself
    for k in range(0, len(assets), 3):
        assert _oracle(assets[k + 1]) == {(0, 1)}, k
        assert _oracle(assets[k + 2]) == set(), k
    assert _compare("c: rdkit boundary", named) == len(assets)
    # the other rules' boundary sets are ordinary inputs here too
    other = [(f"cordero_boundary{k}", a) for k, a in enumerate(sets.cordero_boundary_set())]
    other += [(f"pyykko_boundary{k}", a) for k, a in enumerate(sets.pyykko_boundary_set())]
    _compare("c: other rules' boundaries", other)


def test_cap_set_d():
    assert _compare("d: cap", [(f"cap{k}", a) for k, a in enumerate(sets.cap_set())]) == 4


def test_order_lattices_set_e():
    assets = sets.order_lattices()
    assert _compare("e: order lattices", [(f"lat{k}", a) for k, a in enumerate(assets)]) == 60


def test_synthetic_cases_agree_with_rdkit():
    cases = sets.rdkit_cases()
    for name, (asset, expected) in cases.items():
        assert _oracle(asset) == expected, f"{name}: the hand-derived literal disagrees with RDKit"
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
            differing[z] = (sets.rdkit_radius(SYMBOLS[z - 1]), float(table.GetRcovalent(z)))
    assert differing == RCOV_DIVERGENCES, differing
    print("R18: 94 float32 images equal (Mn/Fe/Co low spin); differ only V and Ra:", differing)


def test_tsopt_allow_list():
    repo = os.environ.get("ETA_TSOPT_REPO")
    if not repo:
        pytest.skip("ETA_TSOPT_REPO is not set")  # REQUIRED mode fails in the test above
    assets = read_allow_listed(repo, TSOPT_COMMIT, ALLOW_LIST)
    assert len(assets) == 3
    _compare("ADR-0016 (Eta-TSOpt 56a8b81)", sorted(assets.items()))
