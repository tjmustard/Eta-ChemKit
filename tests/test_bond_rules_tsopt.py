"""``pyykko_scaled`` on the Eta-TSOpt allow-list of ADR-0016 (OPR.0.3.1.3, mission R3, US4).

The structures are read at test time from the repository named by ``ETA_TSOPT_REPO``, by
``git -C <repo> show 56a8b81:<path>`` only (an argument list, no shell, ``core.fsmonitor=false``);
no coordinate is committed here. The blob oids are pinned below, so a repository whose content
differs fails. With ``ETA_TSOPT_REPO`` unset the gated test skips, or fails when
``CHEMKIT_REQUIRE_RDKIT_CHECK=1`` is set. A set variable whose repository lacks the commit, or whose
blob differs, is a failure.

Allow-list (release-0.3.0 R1(a), slice 05 of that release): Eta-TSOpt's own ``SOURCES.yml`` at
56a8b81 marks the three paths below ``own``. The fourth candidate, ``pyscf_sn2_ts``
(``tests/fixtures/pyscf_sn2/ts.xyz``), has no covering entry there (verdict none), so it is dropped.
"""

from __future__ import annotations

import os
import subprocess

import pytest
from oracles import tsopt_covalent_graph as tsopt
from oracles.chemkit_v030_infer_bonds import v030_infer_bonds

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.geom import infer_bonds

TSOPT_COMMIT = "56a8b81"

# name -> (path in Eta-TSOpt, blob oid at TSOPT_COMMIT); first frame only.
ALLOW_LIST = {
    "diels_alder_c6_ts": (
        "research/cores/v0.6.0/diels_alder_c6_4plus2_v1/ts.xyz",
        "7854d860bbcd679c8f240b2f3077ebf6480c8d18",
    ),
    "pd_oa_arcl_scan_f0": (
        "research/cores/v0.7.0/measure-2r/pd_oa_arcl/scan.xyz",
        "2cefd541e747ef7a6163ccb9e3c7891319294adb",
    ),
    "sn2_cl_ch3cl_ts": (
        "research/priors/own/sn2_cl_ch3cl/ts.xyz",
        "9966c5734ad66ba9fdc31dd763ddc81fa48e2ac8",
    ),
}
DROPPED = {
    "pyscf_sn2_ts": "Eta-TSOpt SOURCES.yml at 56a8b81 has no covering entry (verdict none)"
}


def _git(repo: str, *args: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
    return subprocess.run(
        ["git", "-c", "core.fsmonitor=false", "-C", repo, *args],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


def _first_frame(text: str) -> ChemicalAsset:
    lines = text.splitlines()
    n = int(lines[0].split()[0])
    rows = [line.split() for line in lines[2 : 2 + n]]
    assert len(rows) == n
    return ChemicalAsset.from_symbols(
        [r[0] for r in rows], [(float(r[1]), float(r[2]), float(r[3])) for r in rows]
    )


def read_allow_listed(
    repo: str, commit: str, entries: dict[str, tuple[str, str]]
) -> dict[str, ChemicalAsset]:
    """Each entry's first frame, or ``pytest.fail`` when the commit is missing or an oid differs."""
    found = _git(repo, "rev-parse", "--verify", "--quiet", f"{commit}^{{commit}}")
    if found.returncode != 0:
        pytest.fail(f"the repository has no commit {commit}")
    out = {}
    for name, (path, oid) in entries.items():
        blob = _git(repo, "rev-parse", f"{commit}:{path}")
        if blob.returncode != 0:
            pytest.fail(f"{name}: path is not present at {commit}")
        if blob.stdout.strip() != oid:
            pytest.fail(
                f"{name}: blob {blob.stdout.strip()} differs from the pinned {oid}"
            )
        shown = _git(repo, "show", f"{commit}:{path}")
        if shown.returncode != 0:
            pytest.fail(f"{name}: git show failed")
        out[name] = _first_frame(shown.stdout)
    return out


def _edges(bonds) -> frozenset[tuple[int, int]]:
    return frozenset((b.i, b.j) for b in bonds)


# ---- the gated run ---------------------------------------------------------------------------


def _repo() -> str:
    repo = os.environ.get("ETA_TSOPT_REPO")
    if not repo:
        if os.environ.get("CHEMKIT_REQUIRE_RDKIT_CHECK") == "1":
            pytest.fail("CHEMKIT_REQUIRE_RDKIT_CHECK=1 but ETA_TSOPT_REPO is not set")
        pytest.skip("ETA_TSOPT_REPO is not set")
    return repo


def test_pyykko_scaled_equals_the_tsopt_oracle_on_the_allow_listed_structures():
    assets = read_allow_listed(_repo(), TSOPT_COMMIT, ALLOW_LIST)
    assert sorted(assets) == sorted(ALLOW_LIST) and len(assets) == 3
    for name, asset in assets.items():
        got = infer_bonds(asset, rule="pyykko_scaled")
        expected = tsopt.covalent_graph(asset.symbols, asset.coords_array())
        assert _edges(got) == expected, name
        assert len(expected) > 0, name
        # The default rule is still v0.3.0's on the same structures.
        assert infer_bonds(asset) == v030_infer_bonds(asset), name
    print(f"ran, {len(assets)} structures, dropped: {sorted(DROPPED)}")


# ---- the gate's own faults, on a throwaway repository ------------------------------------------


@pytest.fixture
def tiny_repo(tmp_path):
    repo = str(tmp_path)
    assert _git(repo, "init", "-q").returncode == 0
    (tmp_path / "a.xyz").write_text("2\nc\nH 0 0 0\nH 0 0 0.74\n")
    assert _git(repo, "add", "a.xyz").returncode == 0
    commit = _git(
        repo,
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@example.invalid",
        "commit",
        "-q",
        "-m",
        "x",
    )
    assert commit.returncode == 0
    head = _git(repo, "rev-parse", "HEAD").stdout.strip()
    oid = _git(repo, "rev-parse", "HEAD:a.xyz").stdout.strip()
    return repo, head, oid


def test_a_good_entry_reads(tiny_repo):
    repo, head, oid = tiny_repo
    assets = read_allow_listed(repo, head, {"a": ("a.xyz", oid)})
    assert _edges(infer_bonds(assets["a"], rule="pyykko_scaled")) == {(0, 1)}


def test_a_missing_commit_fails(tiny_repo):
    repo, _head, oid = tiny_repo
    with pytest.raises(pytest.fail.Exception, match="no commit"):
        read_allow_listed(repo, "0" * 40, {"a": ("a.xyz", oid)})


def test_a_wrong_oid_fails(tiny_repo):
    repo, head, _oid = tiny_repo
    with pytest.raises(pytest.fail.Exception, match="differs from the pinned"):
        read_allow_listed(repo, head, {"a": ("a.xyz", "1" * 40)})


def test_a_missing_path_fails(tiny_repo):
    repo, head, oid = tiny_repo
    with pytest.raises(pytest.fail.Exception, match="not present"):
        read_allow_listed(repo, head, {"a": ("nope.xyz", oid)})


def test_unset_repository_skips_or_fails_by_the_require_variable(monkeypatch):
    monkeypatch.delenv("ETA_TSOPT_REPO", raising=False)
    monkeypatch.delenv("CHEMKIT_REQUIRE_RDKIT_CHECK", raising=False)
    with pytest.raises(pytest.skip.Exception):
        _repo()
    monkeypatch.setenv("CHEMKIT_REQUIRE_RDKIT_CHECK", "1")
    with pytest.raises(pytest.fail.Exception, match="ETA_TSOPT_REPO is not set"):
        _repo()
