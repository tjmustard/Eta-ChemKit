"""Synthetic-metadata tests for tools/licence_gate.py (no network, no install)."""

import importlib.util
import sys
from email.message import Message
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "licence_gate", Path(__file__).resolve().parent.parent / "tools" / "licence_gate.py"
)
assert _SPEC is not None and _SPEC.loader is not None
gate = importlib.util.module_from_spec(_SPEC)
sys.modules["licence_gate"] = gate
_SPEC.loader.exec_module(gate)

ALLOWED = frozenset({"MIT", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0"})


def make_config(**overrides):
    base = {
        "allowed": ALLOWED,
        "exceptions": frozenset(),
        "deny": frozenset({"ase"}),
        "classifiers": {
            "MIT License": "MIT",
            "GNU Lesser General Public License v3 (LGPLv3)": "LGPL-3.0",
        },
        "names": {},
        "admits": (),
        "lock_only": (),
        "build_time": (),
    }
    base.update(overrides)
    return gate.Config(**base)


def meta(expression=None, licence=None, classifiers=()):
    message = Message()
    if expression is not None:
        message["License-Expression"] = expression
    if licence is not None:
        message["License"] = licence
    for classifier in classifiers:
        message["Classifier"] = classifier
    return message


def verdict(message, name="pkg", config=None):
    return gate.judge(name, "1.0", message, config or make_config())


def test_allowed_expression_passes():
    assert verdict(meta("MIT")).allowed


def test_lgpl_expression_fails():
    assert not verdict(meta("LGPL-3.0-or-later")).allowed


def test_unknown_field_fails():
    assert not verdict(meta(licence="UNKNOWN")).allowed
    assert not verdict(meta()).allowed


def test_substring_trap_permitted_fails():
    # "PERMITTED" contains the letters of "MIT"; only exact ids may match.
    assert not verdict(meta(licence="PERMITTED")).allowed
    assert not verdict(meta("PERMITTED")).allowed


def test_or_passes_when_either_side_allowed():
    assert verdict(meta("GPL-3.0-only OR MIT")).allowed
    assert verdict(meta("MIT OR GPL-3.0-only")).allowed
    assert not verdict(meta("GPL-3.0-only OR LGPL-3.0-only")).allowed


def test_and_needs_both_sides_allowed():
    assert verdict(meta("MIT AND BSD-3-Clause")).allowed
    assert not verdict(meta("MIT AND GPL-3.0-only")).allowed


def test_parentheses_group():
    assert verdict(meta("(MIT OR GPL-3.0-only) AND Apache-2.0")).allowed
    assert not verdict(meta("(GPL-3.0-only OR LGPL-3.0-only) AND MIT")).allowed
    assert not verdict(meta("(MIT")).allowed


def test_with_needs_an_allowed_exception():
    expression = "MIT WITH LLVM-exception"
    assert not verdict(meta(expression)).allowed
    assert verdict(
        meta(expression), config=make_config(exceptions=frozenset({"LLVM-exception"}))
    ).allowed


def test_classifier_resolution_is_exact():
    assert verdict(meta(classifiers=["License :: OSI Approved :: MIT License"])).allowed
    lgpl = "License :: OSI Approved :: GNU Lesser General Public License v3 (LGPLv3)"
    assert not verdict(meta(classifiers=[lgpl])).allowed
    assert not verdict(meta(classifiers=["License :: OSI Approved :: Unmapped License"])).allowed


def test_full_licence_text_field_fails():
    assert not verdict(meta(licence="MIT\nPermission is hereby granted")).allowed


def test_ase_fails_under_any_licence():
    result = verdict(meta("MIT"), name="ASE")
    assert not result.allowed and result.source == "deny"


def test_admit_widens_one_package_only():
    admits = (gate.Admit("typing-extensions", frozenset({"PSF-2.0"}), frozenset(), "TJ"),)
    config = make_config(admits=admits)
    assert verdict(meta("PSF-2.0"), name="typing_extensions", config=config).allowed
    assert not verdict(meta("PSF-2.0"), name="other", config=config).allowed


def write_dist(root: Path, name: str, version: str, expression: str | None) -> None:
    folder = root / f"{name}-{version}.dist-info"
    folder.mkdir(parents=True)
    lines = ["Metadata-Version: 2.4", f"Name: {name}", f"Version: {version}"]
    if expression is not None:
        lines.append(f"License-Expression: {expression}")
    (folder / "METADATA").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_lock(path: Path, packages: dict[str, str]) -> None:
    text = "".join(f'[[package]]\nname = "{n}"\nversion = "{v}"\n\n' for n, v in packages.items())
    path.write_text("version = 1\n\n" + text, encoding="utf-8")


def write_pyproject(path: Path, dependencies: str = "") -> None:
    path.write_text(
        f'[project]\nname = "eta-chemkit"\nversion = "0.1.0"\ndependencies = [{dependencies}]\n',
        encoding="utf-8",
    )


def run_gate(tmp_path, installed, lock, config=None, dependencies=""):
    tmp_path = tmp_path / f"run{len(list(tmp_path.glob('run*')))}"
    tmp_path.mkdir()
    site = tmp_path / "site"
    site.mkdir()
    for name, (version, expression) in installed.items():
        write_dist(site, name, version, expression)
    write_lock(tmp_path / "uv.lock", lock)
    write_pyproject(tmp_path / "pyproject.toml", dependencies)
    return gate.run(
        config or make_config(),
        [str(site)],
        tmp_path / "uv.lock",
        tmp_path / "pyproject.toml",
    )


def test_run_passes_when_every_locked_package_is_installed(tmp_path):
    _, fails = run_gate(
        tmp_path, {"alpha": ("1.0", "MIT")}, {"alpha": "1.0", "eta-chemkit": "0.1.0"}
    )
    assert fails == []


def test_run_fails_naming_the_package(tmp_path):
    _, fails = run_gate(tmp_path, {"alpha": ("1.0", "LGPL-3.0-only")}, {"alpha": "1.0"})
    assert any(line.startswith("FAIL alpha:1.0") for line in fails)


def test_ase_installed_fails_whatever_its_licence(tmp_path):
    _, fails = run_gate(tmp_path, {"ase": ("3.0", "MIT")}, {"ase": "3.0"})
    assert any("ase" in line for line in fails)


def test_uninstalled_lock_package_missing_from_lock_only_fails(tmp_path):
    _, fails = run_gate(tmp_path, {"alpha": ("1.0", "MIT")}, {"alpha": "1.0", "colorama": "0.4.6"})
    assert any("colorama" in line and "not in lock-only" in line for line in fails)


def test_uninstalled_lock_package_in_lock_only_passes(tmp_path):
    config = make_config(lock_only=(gate.LockOnly("colorama", "0.4.6", "BSD-3-Clause", "index"),))
    _, fails = run_gate(
        tmp_path,
        {"alpha": ("1.0", "MIT")},
        {"alpha": "1.0", "colorama": "0.4.6"},
        config,
    )
    assert fails == []


def test_lock_only_licence_outside_the_list_fails(tmp_path):
    config = make_config(lock_only=(gate.LockOnly("colorama", "0.4.6", "GPL-3.0-only", "index"),))
    _, fails = run_gate(tmp_path, {}, {"colorama": "0.4.6"}, config)
    assert any("colorama" in line for line in fails)


def test_lock_only_entry_at_another_version_is_stale(tmp_path):
    config = make_config(lock_only=(gate.LockOnly("colorama", "0.4.5", "BSD-3-Clause", "index"),))
    _, fails = run_gate(tmp_path, {}, {"colorama": "0.4.6"}, config)
    assert any("stale" in line for line in fails)


def test_lock_only_entry_not_in_the_lock_is_stale(tmp_path):
    config = make_config(lock_only=(gate.LockOnly("ghost", "1.0", "MIT", "index"),))
    _, fails = run_gate(tmp_path, {}, {}, config)
    assert any("ghost" in line and "stale" in line for line in fails)


def test_build_time_package_absent_passes_and_present_fails(tmp_path):
    entry = gate.BuildTime("pathspec", "1.1.1", "MPL-2.0", "hatchling", "TJ")
    config = make_config(build_time=(entry,))
    _, fails = run_gate(tmp_path, {"alpha": ("1.0", "MIT")}, {"alpha": "1.0"}, config)
    assert fails == []
    _, fails = run_gate(
        tmp_path,
        {"alpha": ("1.0", "MIT")},
        {"alpha": "1.0", "pathspec": "1.1.1"},
        config,
    )
    assert any("pathspec" in line and "uv.lock" in line for line in fails)


def test_build_time_package_installed_or_required_fails(tmp_path):
    entry = gate.BuildTime("pathspec", "1.1.1", "MPL-2.0", "hatchling", "TJ")
    config = make_config(build_time=(entry,))
    _, fails = run_gate(tmp_path, {"pathspec": ("1.1.1", "MPL-2.0")}, {}, config)
    assert any("pathspec" in line and "installed environment" in line for line in fails)
    _, fails = run_gate(tmp_path, {}, {}, config, dependencies='"pathspec>=1"')
    assert any("pathspec" in line and "runtime requirements" in line for line in fails)


def test_config_loads_from_the_project_pyproject():
    config = gate.load_config(Path(__file__).resolve().parent.parent / "pyproject.toml")
    assert "ase" in config.deny
    assert "ase" not in {p for p in config.allowed}


def test_missing_config_table_is_an_error(tmp_path):
    path = tmp_path / "pyproject.toml"
    path.write_text("[project]\nname = 'x'\n", encoding="utf-8")
    with pytest.raises(gate.ConfigError):
        gate.load_config(path)


def test_project_entry_without_version_is_skipped(tmp_path):
    lock = tmp_path / "uv.lock"
    lock.write_text(
        'version = 1\n\n[[package]]\nname = "eta-chemkit"\nsource = { editable = "." }\n\n'
        '[[package]]\nname = "alpha"\nversion = "1.0"\n',
        encoding="utf-8",
    )
    assert gate.locked(lock) == [("alpha", "1.0")]


PROJECT_PYPROJECT = Path(__file__).resolve().parent.parent / "pyproject.toml"


def test_shellingham_isc_is_admitted_for_that_package_only():
    """TJ Q-1 A (qitem-20270101111639-f7bb527ec8509637): ISC, for shellingham, by either metadata form."""
    config = gate.load_config(PROJECT_PYPROJECT)
    by_field = meta(licence="ISC License")
    by_classifier = meta(
        licence="ISC License", classifiers=["License :: OSI Approved :: ISC License (ISCL)"]
    )
    for message in (by_field, by_classifier):
        assert verdict(message, name="shellingham", config=config).allowed
        assert not verdict(message, name="some-other-isc-package", config=config).allowed
    assert "ISC" not in config.allowed


def test_the_base_install_export_holds_neither_typer_nor_shellingham():
    import shutil
    import subprocess

    uv = shutil.which("uv")
    if uv is None:
        pytest.skip("uv is not installed")
    root = PROJECT_PYPROJECT.parent
    done = subprocess.run(
        [uv, "export", "--frozen", "--no-dev", "--no-emit-project", "--format", "requirements-txt"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    text = done.stdout.lower()
    assert "typer" not in text and "shellingham" not in text
    with_extra = subprocess.run(
        [
            uv,
            "export",
            "--frozen",
            "--no-dev",
            "--no-emit-project",
            "--extra",
            "cli",
            "--format",
            "requirements-txt",
        ],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert with_extra.returncode == 0, with_extra.stderr
    assert "typer==" in with_extra.stdout.lower() and "shellingham==" in with_extra.stdout.lower()
