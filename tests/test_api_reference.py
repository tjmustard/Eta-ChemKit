"""v0.7.0 slice 09: the agent skill, the generated API reference and their drift checks.

Covers US13 (``SKILL.md``: frontmatter, one runnable example, R5 and R7 statements) and US14
(``API_REFERENCE.md`` matches the live API: R11's formatter rules, the ``--check`` exit codes and
the add, remove and change cases). The generator ``tools/gen_api_reference.py`` is loaded by file
path; its drift cases run in-process against the live API with ``monkeypatch``.
"""

from __future__ import annotations

import ast
import dataclasses
import enum
import importlib
import importlib.util
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "eta-chemkit"
SKILL = SKILL_DIR / "SKILL.md"
REFERENCE = SKILL_DIR / "API_REFERENCE.md"
GENERATOR = ROOT / "tools" / "gen_api_reference.py"

MARKER = "<!-- runnable-example -->"


class Colour(enum.Enum):
    RED = 1


NAME_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


# --- SKILL.md helpers (R18) -------------------------------------------------------------------


def example_blocks(text: str) -> list[str]:
    """The fenced ``python`` block directly after each marker line; raise ``ValueError`` unless
    there is exactly one marker and it is directly followed by a ``python`` fence."""
    lines = text.splitlines()
    marks = [i for i, line in enumerate(lines) if line.strip() == MARKER]
    if len(marks) != 1:
        raise ValueError(f"expected exactly one {MARKER} line, found {len(marks)}")
    at = marks[0]
    if at + 1 >= len(lines) or lines[at + 1].strip() != "```python":
        raise ValueError("the marker is not directly followed by a ```python fence")
    body: list[str] = []
    for line in lines[at + 2 :]:
        if line.strip() == "```":
            return ["\n".join(body) + "\n"]
        body.append(line)
    raise ValueError("the python fence is never closed")


def frontmatter(text: str) -> dict[str, str]:
    lines = text.splitlines()
    assert lines and lines[0] == "---", "SKILL.md must open with a frontmatter block"
    fields: dict[str, str] = {}
    for line in lines[1:]:
        if line == "---":
            return fields
        key, sep, value = line.partition(":")
        assert sep, f"frontmatter line without a colon: {line!r}"
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        fields[key.strip()] = value
    raise AssertionError("SKILL.md frontmatter is never closed")


@pytest.fixture(scope="module")
def skill_text() -> str:
    return SKILL.read_text(encoding="utf-8")


# --- the generator, loaded by path --------------------------------------------------------------


@pytest.fixture(scope="module")
def gen():
    spec = importlib.util.spec_from_file_location("gen_api_reference", GENERATOR)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["gen_api_reference"] = module
    try:
        spec.loader.exec_module(module)
        yield module
    finally:
        sys.modules.pop("gen_api_reference", None)


def run_generator(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", str(GENERATOR), *args],
        capture_output=True,
        text=True,
        cwd=ROOT,
        timeout=60,
        check=False,
    )


# --- US13: the skill -----------------------------------------------------------------------------


def test_marker_checks_fail_for_zero_two_and_unfenced_markers() -> None:
    fence = "```python\nprint(1)\n```\n"
    assert example_blocks(f"intro\n{MARKER}\n{fence}") == ["print(1)\n"]
    with pytest.raises(ValueError, match="found 0"):
        example_blocks(f"intro\n{fence}")
    with pytest.raises(ValueError, match="found 2"):
        example_blocks(f"{MARKER}\n{fence}\n{MARKER}\n{fence}")
    with pytest.raises(ValueError, match="not directly followed"):
        example_blocks(f"{MARKER}\n\n{fence}")
    with pytest.raises(ValueError, match="not directly followed"):
        example_blocks(f"{MARKER}\n```sh\nls\n```\n")


def test_skill_frontmatter(skill_text: str) -> None:
    fields = frontmatter(skill_text)
    assert fields["name"] == "eta-chemkit" == SKILL.parent.name
    assert NAME_PATTERN.match(fields["name"])
    assert 0 < len(fields["description"]) <= 1024


def test_skill_states_the_exit_rule_the_mode_and_the_install_line(skill_text: str) -> None:
    # R5's joint rule for `run`
    for phrase in (
        "exit 1",
        "record.status",
        "record.errors",
        "exit 3",
        "MISSING_OPTIONAL_BACKEND",
        "`mace`",
        "`uma`",
    ):
        assert phrase in skill_text, phrase
    # R7's `mode` meaning
    for phrase in (
        "`double`",
        "`single`",
        "side A",
        "side B",
        "-\u0394/2",
        "+\u0394/2",
        "not the double-ended Z-matrix builder",
    ):
        assert phrase in skill_text, phrase
    # R23: eta-chem is never described without its install line and its failure
    assert "pip install 'eta-chemkit[cli]'" in skill_text
    assert "one Python script" in skill_text
    assert "API_REFERENCE.md" in skill_text
    assert "0-based" in skill_text


def test_skill_and_reference_hold_no_home_path(skill_text: str) -> None:
    for text in (skill_text, REFERENCE.read_text(encoding="utf-8")):
        assert "/home/" not in text
        assert "/Users/" not in text
        assert str(ROOT) not in text


def _xyz(coords: list[tuple[str, float, float, float]]) -> str:
    rows = [f"{sym} {x:.6f} {y:.6f} {z:.6f}" for sym, x, y, z in coords]
    return "\n".join([str(len(rows)), "water", *rows, ""])


def test_runnable_example_runs_and_its_imports_resolve(skill_text: str, tmp_path: Path) -> None:
    (code,) = example_blocks(skill_text)
    water = [("O", 0.0, 0.0, 0.1173), ("H", 0.0, 0.7572, -0.4692), ("H", 0.0, -0.7572, -0.4692)]
    turn = math.radians(37.0)
    moved = [
        (
            s,
            x * math.cos(turn) - y * math.sin(turn) + 1.5,
            x * math.sin(turn) + y * math.cos(turn) - 0.5,
            z + 2.0,
        )
        for s, x, y, z in water
    ]
    before, after = tmp_path / "before.xyz", tmp_path / "after.xyz"
    before.write_text(_xyz(water), encoding="utf-8")
    after.write_text(_xyz(moved), encoding="utf-8")
    script = tmp_path / "example.py"
    script.write_text(code, encoding="utf-8")

    done = subprocess.run(
        [sys.executable, "-I", str(script), str(before), str(after)],
        capture_output=True,
        text=True,
        cwd=tmp_path,
        timeout=60,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert isinstance(json.loads(done.stdout), dict)

    tree = ast.parse(code)
    imported: list[tuple[str, str | None]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == "eta_chemkit":
            imported += [(node.module or "", alias.name) for alias in node.names]
        elif isinstance(node, ast.Import):
            imported += [
                (a.name, None) for a in node.names if a.name.split(".")[0] == "eta_chemkit"
            ]
    assert {name for _, name in imported} >= {"preflight", "kabsch_align", "diff_topology"}
    for module_name, name in imported:
        module = importlib.import_module(module_name)
        if name is not None:
            assert hasattr(module, name), f"{module_name}.{name} does not resolve"


# --- US14: the generator and the reference ---------------------------------------------------------


def test_check_passes_on_the_committed_reference() -> None:
    done = run_generator("--check")
    assert done.returncode == 0, done.stderr


def test_rendering_is_byte_identical_across_runs(tmp_path: Path) -> None:
    first, second = tmp_path / "one.md", tmp_path / "two.md"
    assert run_generator("--output", str(first)).returncode == 0
    assert run_generator("--output", str(second)).returncode == 0
    assert first.read_bytes() == second.read_bytes() == REFERENCE.read_bytes()


def test_check_exits_one_on_a_difference(tmp_path: Path) -> None:
    changed = tmp_path / "API_REFERENCE.md"
    changed.write_bytes(REFERENCE.read_bytes() + b"extra\n")
    done = run_generator("--check", "--output", str(changed))
    assert done.returncode == 1
    assert run_generator("--check", "--output", str(tmp_path / "missing.md")).returncode == 1


def test_in_process_rendering_equals_the_committed_file(gen) -> None:
    assert gen.render() == REFERENCE.read_text(encoding="utf-8")
    assert gen.render() == gen.render()


def test_reference_carries_the_sections_it_promises(gen) -> None:
    text = REFERENCE.read_text(encoding="utf-8")
    from eta_chemkit.core import ERROR_CODES
    from eta_chemkit.cli.main import COMMANDS

    for code in ERROR_CODES:
        assert code in text
    for command in COMMANDS:
        assert " ".join(command.path) in text
        for option in command.options:
            assert option.flag in text
    for constant in ("TASKS", "PROFILES", "TIERS", "STATUSES", "BOND_RULES"):
        assert constant in text
    assert "0x" not in text


def _render_differs(gen) -> bool:
    return gen.render() != REFERENCE.read_text(encoding="utf-8")


def test_a_public_name_added_or_removed_changes_the_rendering(gen, monkeypatch) -> None:
    from eta_chemkit import validators

    assert not _render_differs(gen)

    def brand_new(x: int) -> int:
        """A function nobody documented."""
        return x

    monkeypatch.setattr(validators, "brand_new", brand_new, raising=False)
    monkeypatch.setattr(validators, "__all__", [*validators.__all__, "brand_new"])
    assert _render_differs(gen)

    monkeypatch.undo()
    assert not _render_differs(gen)
    monkeypatch.setattr(validators, "__all__", [n for n in validators.__all__ if n != "graph_key"])
    assert _render_differs(gen)


def test_a_changed_signature_changes_the_rendering(gen, monkeypatch) -> None:
    from eta_chemkit import geom

    def centroid(asset, extra: float = 1.0):  # not the real signature
        """Centroid."""

    monkeypatch.setattr(geom, "centroid", centroid)
    assert _render_differs(gen)


@pytest.mark.parametrize("change", ["add", "remove", "change"])
def test_a_model_field_change_changes_the_rendering(gen, monkeypatch, change: str) -> None:
    from pydantic import create_model

    from eta_chemkit import validators

    base = validators.TopologyDiffResult
    fields = {name: (info.annotation, info) for name, info in base.model_fields.items()}
    if change == "add":
        fields["brand_new_field"] = (int, 0)
    elif change == "remove":
        fields.pop(next(iter(fields)))
    else:
        name = next(iter(fields))
        fields[name] = (str | None, None)
    replacement = create_model(base.__name__, __base__=None, __module__=base.__module__, **fields)
    monkeypatch.setattr(validators, "TopologyDiffResult", replacement)
    assert _render_differs(gen)


@pytest.mark.parametrize("change", ["add", "remove"])
def test_an_error_code_change_changes_the_rendering(gen, monkeypatch, change: str) -> None:
    from eta_chemkit import core

    codes = set(core.ERROR_CODES)
    if change == "add":
        codes.add("BRAND_NEW_CODE")
    else:
        codes.discard(sorted(codes)[0])
    monkeypatch.setattr(core, "ERROR_CODES", frozenset(codes))
    assert _render_differs(gen)


@pytest.mark.parametrize("change", ["add", "remove", "change"])
def test_a_cli_option_change_changes_the_rendering(gen, monkeypatch, change: str) -> None:
    from eta_chemkit.cli import main

    first, *rest = main.COMMANDS
    if change == "add":
        options = (*first.options, main.Opt("--brand-new", "A new option.", "flag"))
    elif change == "remove":
        options = first.options[:-1]
    else:
        options = (dataclasses.replace(first.options[0], help="Changed help."), *first.options[1:])
    patched = (dataclasses.replace(first, options=options), *rest)
    monkeypatch.setattr(main, "COMMANDS", patched)
    assert _render_differs(gen)


# --- R11: the formatter's refusals ---------------------------------------------------------------


def test_default_formatter_renders_the_allowed_kinds(gen) -> None:
    fmt = gen.format_default
    assert fmt(None, "x") == "None"
    assert fmt(True, "x") == "True"
    assert fmt(3, "x") == "3"
    assert fmt(1.5, "x") == "1.5"
    assert fmt("a", "x") == "'a'"
    assert fmt((1, 2), "x") == "(1, 2)"
    assert fmt((1,), "x") == "(1,)"
    assert fmt((), "x") == "()"
    assert fmt(Colour.RED, "x") == "Colour.RED"


def test_unknown_default_exits_two_naming_the_object(gen, monkeypatch, capsys) -> None:
    from eta_chemkit import geom

    def fragile(x: int, y: object = object()) -> None:
        """Has a default no formatter may print."""

    monkeypatch.setattr(geom, "centroid", fragile)
    assert gen.main(["--check"]) == 2
    assert "centroid" in capsys.readouterr().err


def test_a_rendering_with_0x_exits_two(gen, monkeypatch, capsys) -> None:
    from eta_chemkit import geom

    def hexy(x: int, y: str = "0xdeadbeef") -> None:
        """Has a default whose rendering holds 0x."""

    monkeypatch.setattr(geom, "centroid", hexy)
    assert gen.main(["--check"]) == 2
    assert "centroid" in capsys.readouterr().err


def test_an_unrenderable_annotation_exits_two(gen, monkeypatch, capsys) -> None:
    from eta_chemkit import geom

    def odd(x: "NoSuchName") -> None:  # noqa: F821 - unresolvable on purpose
        """An annotation that cannot be resolved."""

    monkeypatch.setattr(geom, "centroid", odd)
    assert gen.main(["--check"]) == 2
    assert "centroid" in capsys.readouterr().err
