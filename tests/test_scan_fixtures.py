"""v0.3.0 slice 05: the scan fixture generator and the promoted-file check (mission R1, R9).

The generator (``tools/build_scan_fixtures.py``) is loaded by file path. Its Eta-TSOpt part is
tested on a throwaway git repository built in ``tmp_path``; no real Eta-TSOpt path is used.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from _geometry_builders import FIXTURES

from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.core.io_xyz import read_xyz
from eta_chemkit.geom import (
    build_double_ended_zmatrix,
    build_focused_zmatrix,
    infer_bonds,
    kabsch_align,
    scan_bond,
    select_ring_cut_bond,
    xyz_to_zmatrix,
    zmatrix_to_xyz,
)

pytestmark = pytest.mark.filterwarnings("error")

ROOT = Path(__file__).resolve().parent.parent
FIXTURE_ROOT = ROOT / "tests" / "fixtures" / "scan"

# The builder names TJ's promotion must hold, pinned here so a partial set fails.
EXPECTED_BUILDERS = (
    "acetylene",
    "co2",
    "crown_12_4",
    "cyclohexane",
    "cyclooctadecane",
    "cyclooctadecane_scrambled",
    "cyclopentane",
    "diacetylene_methyl",
    "dimethylbutane_22",
    "dimethylcyclohexane_cis12",
    "fluoro_methyl_cyclohexane",
    "n_hexane",
    "near_linear_0p01",
    "near_linear_0p3",
    "near_linear_0p8",
    "nickelacyclopentane",
    "norbornane",
    "trans_decalin",
    "ts_like_diels_alder",
)


def _load_tool():
    spec = importlib.util.spec_from_file_location(
        "build_scan_fixtures", ROOT / "tools" / "build_scan_fixtures.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["build_scan_fixtures"] = module
    spec.loader.exec_module(module)
    return module


tool = _load_tool()

_GIT_ENV = {
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_SYSTEM": os.devnull,
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.invalid",
}


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(
        [
            "git",
            "-c",
            "core.hooksPath=/dev/null",
            "-c",
            "commit.gpgsign=false",
            "-C",
            str(repo),
            *args,
        ],
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, **_GIT_ENV},
    )
    return done.stdout.strip()


def _max_dev(a, b) -> float:
    return float(np.max(np.abs(np.asarray(a.coords) - np.asarray(b.coords))))


def test_pinned_names_match_the_builders():
    assert tuple(sorted(FIXTURES)) == EXPECTED_BUILDERS


def test_builder_part_writes_every_fixture(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("ETA_TSOPT_REPO", raising=False)
    out = tmp_path / "out"
    assert tool.main(["--out", str(out)]) == 0
    assert (
        "tsopt: skipped (no --tsopt-repo or ETA_TSOPT_REPO)" in capsys.readouterr().out
    )
    files = sorted(p.name for p in (out / "builders").iterdir())
    assert files == sorted(f"{n}.xyz" for n in FIXTURES)
    assert sorted(p.name for p in out.iterdir()) == ["MANIFEST.json", "builders"]
    for name, build in FIXTURES.items():
        want = build().asset
        got = read_xyz(out / "builders" / f"{name}.xyz")
        assert got.symbols == want.symbols
        assert _max_dev(got, want) <= 1e-9
    manifest = json.loads((out / "MANIFEST.json").read_text())
    assert manifest == {"builders": sorted(FIXTURES), "tsopt": [], "dropped": {}}


def test_builder_part_is_deterministic(tmp_path, monkeypatch):
    monkeypatch.delenv("ETA_TSOPT_REPO", raising=False)
    assert tool.main(["--out", str(tmp_path / "a")]) == 0
    assert tool.main(["--out", str(tmp_path / "b")]) == 0
    for name in FIXTURES:
        a = read_xyz(tmp_path / "a" / "builders" / f"{name}.xyz")
        b = read_xyz(tmp_path / "b" / "builders" / f"{name}.xyz")
        assert a == b


# ---- the Eta-TSOpt part, on a temporary repository ---------------------------------------------

GOOD_XYZ = "3\ncharge=0 multiplicity=1 extra\nO 0.0 0.0 0.1\nH 0.0 0.75 -0.5 9 9\nH 0.0 -0.75 -0.5\n"
SCAN_XYZ = GOOD_XYZ + "3\nsecond frame\nO 5 5 5\nH 5 5 6\nH 5 6 5\n"
SOURCES = """schema: hacf.sources/v1
entries:
- glob: good/**
  verdict: own
  provenance: made by the project
  checked:
    by: x
- path: other/ts.xyz
  verdict: research-use
  provenance: not ours
"""


@pytest.fixture
def temp_repo(tmp_path, monkeypatch):
    repo = tmp_path / "fake-tsopt"
    repo.mkdir()
    _git(repo, "init", "-q")
    (repo / "good").mkdir()
    (repo / "other").mkdir()
    (repo / "good" / "ts.xyz").write_text(GOOD_XYZ)
    (repo / "good" / "scan.xyz").write_text(SCAN_XYZ)
    (repo / "other" / "ts.xyz").write_text(GOOD_XYZ)
    (repo / "SOURCES.yml").write_text(SOURCES)
    _git(repo, "add", "good", "other", "SOURCES.yml")
    _git(repo, "commit", "-q", "-m", "fixtures")
    monkeypatch.setattr(
        tool,
        "ALLOW_LIST",
        {
            "kept_ts": ("good/ts.xyz", False),
            "kept_scan_f0": ("good/scan.xyz", True),
            "dropped_ts": ("other/ts.xyz", False),
            "missing": ("good/absent.xyz", False),
        },
    )
    monkeypatch.delenv("ETA_TSOPT_REPO", raising=False)
    return repo, _git(repo, "rev-parse", "HEAD")


def test_tsopt_keeps_own_and_drops_the_rest(tmp_path, temp_repo, capsys):
    repo, sha = temp_repo
    out = tmp_path / "out"
    assert (
        tool.main(
            ["--out", str(out), "--tsopt-repo", str(repo), "--tsopt-commit", sha[:8]]
        )
        == 0
    )
    text = capsys.readouterr().out
    assert "tsopt: kept kept_ts" in text and "tsopt: dropped dropped_ts" in text
    manifest = json.loads((out / "MANIFEST.json").read_text())
    assert manifest["tsopt"] == ["kept_scan_f0", "kept_ts"]
    assert (
        manifest["dropped"]["dropped_ts"]
        == "SOURCES.yml verdict is research-use, not own"
    )
    assert manifest["dropped"]["missing"] == "path not present at the commit"
    assert sorted(p.name for p in (out / "tsopt").iterdir()) == [
        "kept_scan_f0.provenance.json",
        "kept_scan_f0.xyz",
        "kept_ts.provenance.json",
        "kept_ts.xyz",
    ]
    side = json.loads((out / "tsopt" / "kept_ts.provenance.json").read_text())
    assert side == {
        "repository": "https://github.com/tjmustard/Eta-TSOpt",
        "path": "good/ts.xyz",
        "commit": sha,
        "blob": _git(repo, "rev-parse", f"{sha}:good/ts.xyz"),
        "tsopt_sources_verdict": "own",
        "licence": "MIT",
        "frame": 0,
        "protected_bonds": None,
    }
    asset = read_xyz(out / "tsopt" / "kept_ts.xyz")
    assert asset.symbols == ("O", "H", "H")
    assert (
        _max_dev(asset, read_xyz(out / "tsopt" / "kept_scan_f0.xyz")) <= 1e-9
    )  # first frame only


def test_tsopt_drops_transition1x_and_unparsable(tmp_path, temp_repo, monkeypatch):
    repo, _ = temp_repo
    (repo / "good" / "bad.xyz").write_text("not an xyz\n")
    _git(repo, "add", "good")
    _git(repo, "commit", "-q", "-m", "add a bad file")
    (repo / "good" / "t1x.xyz").write_text(GOOD_XYZ)
    _git(repo, "add", "good")
    _git(repo, "commit", "-q", "-m", "derived from Transition1X data")
    sha = _git(repo, "rev-parse", "HEAD")
    monkeypatch.setattr(
        tool,
        "ALLOW_LIST",
        {"bad": ("good/bad.xyz", False), "t1x": ("good/t1x.xyz", False)},
    )
    out = tmp_path / "out"
    assert (
        tool.main(["--out", str(out), "--tsopt-repo", str(repo), "--tsopt-commit", sha])
        == 0
    )
    dropped = json.loads((out / "MANIFEST.json").read_text())["dropped"]
    assert dropped["bad"].startswith("does not parse")
    assert dropped["t1x"] == "commit message mentions Transition1x"


def test_tsopt_entry_mentioning_transition1x_is_dropped(
    tmp_path, temp_repo, monkeypatch
):
    repo, _ = temp_repo
    (repo / "SOURCES.yml").write_text(
        SOURCES.replace("made by the project", "from transition1x")
    )
    _git(repo, "add", "SOURCES.yml")
    _git(repo, "commit", "-q", "-m", "edit")
    sha = _git(repo, "rev-parse", "HEAD")
    out = tmp_path / "out"
    assert (
        tool.main(["--out", str(out), "--tsopt-repo", str(repo), "--tsopt-commit", sha])
        == 0
    )
    dropped = json.loads((out / "MANIFEST.json").read_text())["dropped"]
    assert dropped["kept_ts"] == "SOURCES.yml entry mentions Transition1x"


def test_non_repository_and_missing_commit_exit_2(tmp_path, temp_repo, capsys):
    plain = tmp_path / "plain"
    plain.mkdir()
    assert tool.main(["--out", str(tmp_path / "o1"), "--tsopt-repo", str(plain)]) == 2
    assert "not a git repository" in capsys.readouterr().err
    repo, _ = temp_repo
    assert (
        tool.main(
            [
                "--out",
                str(tmp_path / "o2"),
                "--tsopt-repo",
                str(repo),
                "--tsopt-commit",
                "deadbee",
            ]
        )
        == 2
    )
    assert "no commit deadbee" in capsys.readouterr().err
    assert (
        tool.main(
            ["--out", str(tmp_path / "o3"), "--tsopt-repo", str(tmp_path / "nope")]
        )
        == 2
    )


def test_environment_variable_supplies_the_repository(tmp_path, temp_repo, monkeypatch):
    repo, sha = temp_repo
    monkeypatch.setenv("ETA_TSOPT_REPO", str(repo))
    out = tmp_path / "out"
    assert tool.main(["--out", str(out), "--tsopt-commit", sha]) == 0
    assert json.loads((out / "MANIFEST.json").read_text())["tsopt"] == [
        "kept_scan_f0",
        "kept_ts",
    ]


def test_the_script_runs_isolated(tmp_path, monkeypatch):
    monkeypatch.delenv("ETA_TSOPT_REPO", raising=False)
    done = subprocess.run(
        [
            sys.executable,
            "-I",
            str(ROOT / "tools" / "build_scan_fixtures.py"),
            "--out",
            str(tmp_path / "o"),
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=tmp_path,
    )
    assert done.returncode == 0, done.stderr
    assert "tsopt: skipped (no --tsopt-repo or ETA_TSOPT_REPO)" in done.stdout
    assert (tmp_path / "o" / "MANIFEST.json").is_file()


@pytest.mark.parametrize(
    "path",
    [
        "tests/data/heldout/ru/ts.xyz",
        "research/heldout_x/ts.xyz",
        "benchmarks/sets/a.xyz",
        "benchmarks/x.xyz",
        "research/restricted/ts.xyz",
        "src/eta_tsopt/library/data/sources.json",
        "tests/data/eta_contract/a.json",
        "tests/data/eta_contract.json",
    ],
)
def test_off_limits_patterns(path):
    assert tool.is_off_limits(path) is not None


@pytest.mark.parametrize("name", sorted(tool.ALLOW_LIST))
def test_the_real_allow_list_is_clear_of_the_off_limits_filter(name):
    assert tool.is_off_limits(tool.ALLOW_LIST[name][0]) is None


def test_the_allow_list_is_exactly_the_four_paths():
    assert {k: v[0] for k, v in tool.ALLOW_LIST.items()} == {
        "diels_alder_c6_ts": "research/cores/v0.6.0/diels_alder_c6_4plus2_v1/ts.xyz",
        "pd_oa_arcl_scan_f0": "research/cores/v0.7.0/measure-2r/pd_oa_arcl/scan.xyz",
        "sn2_cl_ch3cl_ts": "research/priors/own/sn2_cl_ch3cl/ts.xyz",
        "pyscf_sn2_ts": "tests/fixtures/pyscf_sn2/ts.xyz",
    }
    assert tool.TSOPT_COMMIT == "56a8b81"


def test_sources_reader_and_verdicts():
    entries = tool.parse_sources(SOURCES)
    assert tool.sources_verdict(entries, "good/a/b.xyz")[0] == "own"
    assert tool.sources_verdict(entries, "other/ts.xyz")[0] == "research-use"
    assert tool.sources_verdict(entries, "elsewhere/x.xyz")[0] == "none"
    # ``*`` stops at a slash; ``**`` does not
    one = tool.parse_sources("entries:\n- glob: a/*.xyz\n  verdict: own\n")
    assert tool.sources_verdict(one, "a/b.xyz")[0] == "own"
    assert tool.sources_verdict(one, "a/b/c.xyz")[0] == "none"
    # one non-own entry over the same path wins
    both = tool.parse_sources(
        "entries:\n- glob: a/**\n  verdict: own\n- path: a/x.xyz\n  verdict: unknown\n"
    )
    assert tool.sources_verdict(both, "a/x.xyz")[0] == "unknown"


def test_first_frame_reader():
    symbols, coords, comment = tool.first_frame(SCAN_XYZ)
    assert (
        symbols == ["O", "H", "H"]
        and len(coords) == 3
        and comment.startswith("charge=0")
    )
    for bad in ("", "x\ny\n", "3\nc\nO 0 0 0\n", "1\nc\nO 0 0\n"):
        with pytest.raises(ValueError):
            tool.first_frame(bad)


# ---- the promoted files (mission R9 b) ---------------------------------------------------------


def _check_builders(root: Path) -> None:
    for name in EXPECTED_BUILDERS:
        path = root / "builders" / f"{name}.xyz"
        assert path.is_file(), f"promoted set is partial: {name}.xyz is missing"
        want = FIXTURES[name]().asset
        got = read_xyz(path)
        assert got.symbols == want.symbols
        assert _max_dev(got, want) <= 1e-9, name


def _check_tsopt(root: Path) -> int:
    checked = 0
    for path in sorted((root / "tsopt").glob("*.xyz")):
        asset = read_xyz(path)
        rows = xyz_to_zmatrix(asset)
        _, fit = kabsch_align(zmatrix_to_xyz(rows), asset)
        assert fit.rmsd < 1e-6 and fit.max_deviation < 1e-6, path.name
        sidecar = json.loads(path.with_suffix(".provenance.json").read_text())
        protected = sidecar.get("protected_bonds")
        if protected:
            _check_protected(asset, [tuple(sorted(p)) for p in protected])
        checked += 1
    return checked


def _check_protected(asset, protected) -> None:
    """No builder or scan cuts a protected bond; ``NO_CUTTABLE_BOND`` is an allowed outcome."""
    bonds = infer_bonds(asset)
    nbrs: dict[int, list[int]] = {}
    for b in bonds:
        nbrs.setdefault(b.i, []).append(b.j)
        nbrs.setdefault(b.j, []).append(b.i)

    def cuts(items) -> set[tuple[int, int]]:
        return {(b.i, b.j) for b in items}

    for i, j in protected:
        try:
            cut = select_ring_cut_bond(asset, [i, j], protected)
            assert (cut.i, cut.j) not in protected
        except ChemKitError as exc:
            assert exc.payload.error_code == ErrorCode.NO_CUTTABLE_BOND
        try:
            zm = build_focused_zmatrix(asset, [i, j], protected_bonds=protected)
            assert not cuts(zm.cut_bonds) & set(protected)
        except ChemKitError as exc:
            assert exc.payload.error_code == ErrorCode.NO_CUTTABLE_BOND
        outer_i = [a for a in nbrs.get(i, []) if a != j]
        outer_j = [a for a in nbrs.get(j, []) if a != i]
        if outer_i and outer_j and outer_i[0] != outer_j[0]:
            try:
                zm = build_double_ended_zmatrix(
                    asset, [outer_i[0], i, j, outer_j[0]], protected_bonds=protected
                )
                assert not cuts(zm.cut_bonds) & set(protected)
            except ChemKitError as exc:
                assert exc.payload.error_code in {
                    ErrorCode.NO_CUTTABLE_BOND,
                    ErrorCode.DEGENERATE_GEOMETRY,
                }
        try:
            dist = float(
                np.linalg.norm(np.array(asset.coords[i]) - np.array(asset.coords[j]))
            )
            for frame in scan_bond(asset, (i, j), [dist], protected_bonds=protected):
                assert not cuts(frame.cut_bonds) & set(protected)
        except ChemKitError as exc:
            assert exc.payload.error_code == ErrorCode.NO_CUTTABLE_BOND


def test_promoted_files_match_the_builders_and_hold_the_properties():
    if not FIXTURE_ROOT.is_dir():
        pytest.skip("awaiting TJ's promotion (Q-1 B)")
    _check_builders(FIXTURE_ROOT)
    _check_tsopt(FIXTURE_ROOT)


def test_the_promoted_check_passes_on_a_generated_set(tmp_path, monkeypatch):
    """The check itself, run on the generator's own output with a protected pair in a ring."""
    monkeypatch.delenv("ETA_TSOPT_REPO", raising=False)
    root = tmp_path / "scan"
    assert tool.main(["--out", str(root)]) == 0
    _check_builders(root)
    (root / "tsopt").mkdir()
    ring = FIXTURES["cyclohexane"]().asset
    from eta_chemkit.core.io_xyz import write_xyz

    write_xyz(ring, root / "tsopt" / "ring.xyz")
    (root / "tsopt" / "ring.provenance.json").write_text(
        json.dumps({"protected_bonds": [[0, 1]]})
    )
    assert _check_tsopt(root) == 1


def test_a_partial_promoted_set_fails(tmp_path, monkeypatch):
    monkeypatch.delenv("ETA_TSOPT_REPO", raising=False)
    root = tmp_path / "scan"
    assert tool.main(["--out", str(root)]) == 0
    (root / "builders" / "co2.xyz").unlink()
    with pytest.raises(AssertionError, match="partial"):
        _check_builders(root)


def test_a_drifted_promoted_file_fails(tmp_path, monkeypatch):
    monkeypatch.delenv("ETA_TSOPT_REPO", raising=False)
    root = tmp_path / "scan"
    assert tool.main(["--out", str(root)]) == 0
    path = root / "builders" / "co2.xyz"
    path.write_text(path.read_text().replace("0.0000000000", "0.0000100000", 1))
    with pytest.raises(AssertionError):
        _check_builders(root)
