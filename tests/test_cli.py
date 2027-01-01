"""OPR.0.7.0.5: the ``eta-chem`` shell: parser, command spec, I/O rules and the import budget.

Mission release-0.7.0: R1 (a)-(b), R3, R6, R10, R14, R16. Commands are registered but not yet
implemented (slices 06-08), so the tests that reach a command replace its ``_commands`` function
with a fake, or expect the stub's ``NotImplementedError`` to end as exit 70.
"""

from __future__ import annotations

import dataclasses
import errno
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

FORBIDDEN = (
    "numpy",
    "pydantic",
    "pydantic_core",
    "scipy",
    "rdkit",
    "eta_chemkit.core",
    "eta_chemkit.geom",
    "eta_chemkit.validators",
    "eta_chemkit.runners",
    "eta_chemkit.logging",
    "eta_chemkit.adapters",
    "eta_chemkit.cli._commands",
    "eta_chemkit.cli.models",
)

COMMAND_PATHS = (
    ("validate",),
    ("diff",),
    ("align",),
    ("scan", "dihedral"),
    ("zmat", "convert"),
    ("run",),
)

# Fake values only: no real file is read by any test that reaches a fake command.
SCAN_OK = ["--atoms", "0,1,2,3", "--start", "0", "--end", "30", "--step", "15"]


def _main():
    from eta_chemkit.cli.main import main

    return main


def _io():
    from eta_chemkit.cli import _io as module

    return module


# --------------------------------------------------------------------------------------
# R10: the import budget, three entry paths, one subprocess each
# --------------------------------------------------------------------------------------

CHILD = textwrap.dedent(
    """
    import importlib.metadata, runpy, sys
    path, out, *argv = sys.argv[1:]
    sys.argv = ["eta-chem", *argv]
    code = 0
    try:
        if path == "main":
            from eta_chemkit.cli.main import main
            code = main(argv)
        elif path == "runpy":
            runpy.run_module("eta_chemkit.cli", run_name="__main__")
        elif path == "console":
            (ep,) = importlib.metadata.entry_points(group="console_scripts", name="eta-chem")
            code = ep.load()()
        else:
            raise SystemExit("unknown entry path " + path)
    except SystemExit as exc:
        code = exc.code if exc.code is not None else 0
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\\n".join(sorted(sys.modules)))
    raise SystemExit(code)
    """
)


def _forbidden_in(modules: list[str]) -> list[str]:
    return sorted(
        name
        for name in FORBIDDEN
        if any(key == name or key.startswith(name + ".") for key in modules)
    )


def _modules_of(tmp_path: Path, args: list[str]) -> tuple[subprocess.CompletedProcess, list[str]]:
    out = tmp_path / "modules.txt"
    done = subprocess.run(
        [sys.executable, "-I", "-c", CHILD, *args[:1], str(out), *args[1:]],
        capture_output=True,
        text=True,
        check=False,
    )
    modules = out.read_text(encoding="utf-8").splitlines() if out.exists() else []
    return done, modules


def test_environment_baseline_has_no_forbidden_module(tmp_path):
    out = tmp_path / "baseline.txt"
    done = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            f"import sys; open({str(out)!r}, 'w').write('\\n'.join(sorted(sys.modules)))",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    preloaded = _forbidden_in(out.read_text(encoding="utf-8").splitlines())
    assert preloaded == [], f"environment preloads {preloaded}"


BUDGET_ARGV = [
    ["--help"],
    ["--version"],
    ["validate", "--help"],
    ["diff", "--help"],
    ["align", "--help"],
    ["scan", "dihedral", "--help"],
    ["zmat", "convert", "--help"],
    ["run", "--help"],
]


@pytest.mark.parametrize("entry", ["main", "runpy", "console"])
@pytest.mark.parametrize("argv", BUDGET_ARGV, ids=lambda a: " ".join(a))
def test_help_and_version_load_no_scientific_module(tmp_path, entry, argv):
    done, modules = _modules_of(tmp_path, [entry, *argv])
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip(), "help or version wrote nothing"
    assert modules, "the child wrote no module list"
    assert _forbidden_in(modules) == []


def test_version_prints_the_package_version_only():
    import eta_chemkit

    done = subprocess.run(
        [sys.executable, "-I", "-m", "eta_chemkit.cli", "--version"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout == eta_chemkit.__version__ + "\n"


def test_console_script_is_registered_in_pyproject():
    root = Path(__file__).resolve().parents[1]
    text = (root / "pyproject.toml").read_text(encoding="utf-8")
    assert '[project.scripts]\neta-chem = "eta_chemkit.cli.main:main"' in text


# --------------------------------------------------------------------------------------
# R10 (choices) and R14 (COMMANDS): may import chemistry
# --------------------------------------------------------------------------------------


def _options(path: tuple[str, ...]):
    from eta_chemkit.cli.main import COMMANDS

    (spec,) = [c for c in COMMANDS if c.path == path]
    return {o.flag: o for o in spec.options}


def test_commands_spec_is_a_tuple_of_frozen_dataclasses_for_the_six_commands():
    from eta_chemkit.cli.main import COMMANDS

    assert isinstance(COMMANDS, tuple)
    assert [c.path for c in COMMANDS] == list(COMMAND_PATHS)
    for spec in COMMANDS:
        assert dataclasses.is_dataclass(spec)
        with pytest.raises(dataclasses.FrozenInstanceError):
            spec.path = ("x",)  # type: ignore[misc]
        for option in spec.options:
            assert dataclasses.is_dataclass(option)
            with pytest.raises(dataclasses.FrozenInstanceError):
                option.flag = "--x"  # type: ignore[misc]


def test_every_command_has_json_and_the_options_of_section_5_3():
    expected = {
        ("validate",): {"--profile", "--active-bond", "--json"},
        ("diff",): {"--json"},
        ("align",): {"--out", "--force", "--json"},
        ("scan", "dihedral"): {
            "--atoms",
            "--start",
            "--end",
            "--step",
            "--mode",
            "--out-dir",
            "--force",
            "--json",
        },
        ("zmat", "convert"): {"--to-zmat", "--to-xyz", "--json"},
        ("run",): {
            "--task",
            "--executable",
            "--python",
            "--profile",
            "--no-preflight",
            "--active-bond",
            "--timeout",
            "--threads",
            "--gfn",
            "--opt-level",
            "--method",
            "--basis",
            "--xc",
            "--record",
            "--out",
            "--force",
            "--json",
        },
    }
    for path, flags in expected.items():
        assert set(_options(path)) == flags, path


def test_choices_equal_the_api():
    from typing import get_args

    from eta_chemkit import PROFILES, CalculationRecord, PyscfRunner, XtbRunner

    assert _options(("validate",))["--profile"].choices == tuple(PROFILES)
    assert _options(("run",))["--profile"].choices == tuple(PROFILES)
    from eta_chemkit.cli.main import COMMANDS

    (run,) = [c for c in COMMANDS if c.path == ("run",)]
    (engine,) = [a for a in run.args if a.name == "engine"]
    assert engine.choices == get_args(CalculationRecord.model_fields["engine"].annotation)
    assert {XtbRunner._engine, PyscfRunner._engine} <= set(engine.choices)
    assert engine.choices == ("xtb", "pyscf", "mace", "uma")
    assert _options(("scan", "dihedral"))["--mode"].choices == ("double", "single")
    assert _options(("scan", "dihedral"))["--mode"].default == "double"


def test_scan_help_states_what_mode_means():
    done = subprocess.run(
        [sys.executable, "-I", "-m", "eta_chemkit.cli", "scan", "dihedral", "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    text = " ".join(done.stdout.split())
    assert "side A" in text and "side B" in text and "double-ended" in text


# --------------------------------------------------------------------------------------
# R6: exit 2 is argv shape only; empty stdout, usage on stderr, also under --json
# --------------------------------------------------------------------------------------

USAGE_CASES = [
    [],
    ["bogus"],
    ["scan"],
    ["zmat"],
    ["validate"],
    ["validate", "a.xyz", "--bogus"],
    ["validate", "a.xyz", "--profile", "bogus"],
    ["validate", "a.xyz", "--active-bond", "1"],
    ["validate", "a.xyz", "--active-bond", "a,b"],
    ["validate", "a.xyz", "--active-bond", "1,2,3"],
    ["diff", "a.xyz"],
    ["align", "a.xyz"],
    ["scan", "dihedral", "a.xyz", "--start", "0", "--end", "30", "--step", "15"],
    ["scan", "dihedral", "a.xyz", "--atoms", "0,1,2", "--start", "0", "--end", "3", "--step", "1"],
    ["scan", "dihedral", "a.xyz", "--atoms", "0,1,2,x", "--start", "0", "--end", "3", "--step", "1"],
    ["scan", "dihedral", "a.xyz", "--atoms", "0,1,2,3", "--start", "x", "--end", "3", "--step", "1"],
    ["scan", "dihedral", "a.xyz", *SCAN_OK, "--mode", "triple"],
    ["zmat", "convert", "a.xyz", "--to-zmat", "--to-xyz"],
    ["run", "bogus", "a.xyz"],
    ["run", "xtb"],
    ["run", "xtb", "a.xyz", "--threads", "two"],
    ["run", "xtb", "a.xyz", "--timeout", "soon"],
    ["run", "xtb", "a.xyz", "--gfn", "two"],
    ["run", "xtb", "a.xyz", "--profile", "organic", "--no-preflight"],
    ["run", "xtb", "a.xyz", "--no-preflight", "--active-bond", "0,1"],
    ["run", "xtb", "a.xyz", "--method", "HF"],
    ["run", "xtb", "a.xyz", "--basis", "def2-svp"],
    ["run", "xtb", "a.xyz", "--xc", "pbe"],
    ["run", "xtb", "a.xyz", "--python", "/usr/bin/python3"],
    ["run", "pyscf", "a.xyz", "--gfn", "2"],
    ["run", "pyscf", "a.xyz", "--opt-level", "tight"],
    ["run", "pyscf", "a.xyz", "--executable", "/opt/xtb/bin/xtb"],
]


@pytest.mark.parametrize("json_flag", [[], ["--json"]], ids=["text", "json"])
@pytest.mark.parametrize("argv", USAGE_CASES, ids=lambda a: " ".join(a) or "(none)")
def test_usage_errors_exit_2_with_empty_stdout(capsys, argv, json_flag):
    code = _main()([*argv, *json_flag])
    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert "usage" in captured.err.lower()


def test_usage_error_exit_status_of_the_module_entry_is_2():
    done = subprocess.run(
        [sys.executable, "-I", "-m", "eta_chemkit.cli", "validate", "--json"],
        capture_output=True,
        check=False,
    )
    assert done.returncode == 2
    assert done.stdout == b""
    assert b"usage" in done.stderr.lower()


def test_double_dash_ends_options_and_a_dash_is_a_plain_path(monkeypatch, capsys):
    seen = {}

    def fake(args):
        seen["input"] = args.input
        return _io().CommandResult(text="ok\n")

    monkeypatch.setattr("eta_chemkit.cli._commands.validate", fake)
    assert _main()(["validate", "--", "-"]) == 0
    assert seen["input"] == "-"
    assert capsys.readouterr().out == "ok\n"


def test_engine_options_of_the_right_engine_parse(monkeypatch):
    seen = {}

    def fake(args):
        seen["gfn"] = args.gfn
        seen["bonds"] = args.active_bond
        return _io().CommandResult(text="")

    monkeypatch.setattr("eta_chemkit.cli._commands.run", fake)
    assert _main()(["run", "xtb", "a.xyz", "--gfn", "1", "--active-bond", "0,1"]) == 0
    assert seen == {"gfn": 1, "bonds": [(0, 1)]}


# --------------------------------------------------------------------------------------
# Exit mapping (section 5.3) with fake commands
# --------------------------------------------------------------------------------------


class _Model:
    """Stands in for a pydantic model: only ``model_dump_json`` is used by the shell."""

    def __init__(self, data):
        self.data = data

    def model_dump_json(self, **_kw):
        return json.dumps(self.data, ensure_ascii=False, separators=(",", ":"))


def _patch(monkeypatch, name, fn):
    monkeypatch.setattr(f"eta_chemkit.cli._commands.{name}", fn)


@pytest.mark.parametrize("exit_code", [0, 1])
def test_json_result_is_one_line_and_the_exit_code_is_the_commands(monkeypatch, capsys, exit_code):
    _patch(
        monkeypatch,
        "diff",
        lambda args: _io().CommandResult(model=_Model({"n": 1}), exit_code=exit_code),
    )
    assert _main()(["diff", "a.xyz", "b.xyz", "--json"]) == exit_code
    captured = capsys.readouterr()
    assert captured.out == '{"n":1}\n'
    assert captured.err == ""


def test_text_result_goes_to_stdout_without_json(monkeypatch, capsys):
    _patch(
        monkeypatch, "diff", lambda args: _io().CommandResult(model=_Model({"n": 1}), text="hi\n")
    )
    assert _main()(["diff", "a.xyz", "b.xyz"]) == 0
    assert capsys.readouterr().out == "hi\n"


def test_chemkit_error_is_an_error_payload_on_stdout_under_json(monkeypatch, capsys):
    from eta_chemkit import ChemKitError, ErrorPayload

    def boom(args):
        raise ChemKitError(error_code="INVALID_ZMATRIX", message="bad rows")

    _patch(monkeypatch, "zmat_convert", boom)
    assert _main()(["zmat", "convert", "a.xyz", "--json"]) == 3
    captured = capsys.readouterr()
    assert captured.out.endswith("\n") and captured.out.count("\n") == 1
    payload = ErrorPayload.model_validate_json(captured.out)
    assert (payload.error_code, payload.message) == ("INVALID_ZMATRIX", "bad rows")


def test_chemkit_error_is_a_bracketed_line_on_stderr_without_json(monkeypatch, capsys):
    from eta_chemkit import ChemKitError

    def boom(args):
        raise ChemKitError(error_code="INVALID_ZMATRIX", message="bad rows")

    _patch(monkeypatch, "zmat_convert", boom)
    assert _main()(["zmat", "convert", "a.xyz"]) == 3
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip() == "[INVALID_ZMATRIX] bad rows"


@pytest.mark.parametrize("json_flag", [[], ["--json"]])
def test_memory_error_is_runtime_error_exit_3(monkeypatch, capsys, json_flag):
    def boom(args):
        raise MemoryError

    _patch(monkeypatch, "diff", boom)
    assert _main()(["diff", "a.xyz", "b.xyz", *json_flag]) == 3
    captured = capsys.readouterr()
    if json_flag:
        payload = json.loads(captured.out)
        assert payload["error_code"] == "RUNTIME_ERROR"
        assert payload["message"] == "out of memory"
    else:
        assert captured.out == ""
        assert captured.err.strip() == "[RUNTIME_ERROR] out of memory"


@pytest.mark.parametrize("json_flag", [[], ["--json"]])
def test_unexpected_exception_is_exit_70_with_a_traceback_and_empty_stdout(
    monkeypatch, capsys, json_flag
):
    def boom(args):
        raise ZeroDivisionError("a bug")

    _patch(monkeypatch, "diff", boom)
    assert _main()(["diff", "a.xyz", "b.xyz", *json_flag]) == 70
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Traceback" in captured.err and "ZeroDivisionError" in captured.err


@pytest.mark.parametrize(
    "argv",
    [
        ["validate", "a.xyz"],
        ["diff", "a.xyz", "b.xyz"],
        ["align", "a.xyz", "b.xyz"],
        ["scan", "dihedral", "a.xyz", *SCAN_OK],
        ["zmat", "convert", "a.xyz"],
        ["run", "xtb", "a.xyz"],
        ["run", "uma", "a.xyz"],
    ],
    ids=lambda a: " ".join(a[:2]),
)
def test_every_unimplemented_command_is_a_stub_that_ends_as_exit_70(capsys, argv):
    assert _main()([*argv, "--json"]) == 70
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "NotImplementedError" in captured.err


def test_keyboard_interrupt_is_exit_130_with_empty_stdout(monkeypatch, capsys):
    def boom(args):
        raise KeyboardInterrupt

    _patch(monkeypatch, "diff", boom)
    assert _main()(["diff", "a.xyz", "b.xyz", "--json"]) == 130
    assert capsys.readouterr().out == ""


def test_a_command_without_a_model_under_json_is_a_bug_exit_70(monkeypatch, capsys):
    _patch(monkeypatch, "diff", lambda args: _io().CommandResult(text="x"))
    assert _main()(["diff", "a.xyz", "b.xyz", "--json"]) == 70
    assert capsys.readouterr().out == ""


def test_failed_write_keeps_the_model_on_stdout_and_exits_4(monkeypatch, capsys, tmp_path):
    from eta_chemkit import ChemKitError

    done = tmp_path / "done.txt"

    def good():
        done.write_text("ok")

    def bad():
        raise ChemKitError(error_code="IO_ERROR", message="cannot write out.xyz")

    _patch(
        monkeypatch,
        "align",
        lambda args: _io().CommandResult(
            model=_Model({"aligned": 1}), writes=(("done.txt", good), ("out.xyz", bad))
        ),
    )
    assert _main()(["align", "a.xyz", "b.xyz", "--json"]) == 4
    captured = capsys.readouterr()
    assert captured.out == '{"aligned":1}\n'
    assert "[IO_ERROR] cannot write out.xyz" in captured.err
    assert done.read_text() == "ok"  # a write already made stays


def test_oserror_of_a_pending_write_is_io_error_exit_4(monkeypatch, capsys):
    def bad():
        raise PermissionError(errno.EACCES, "denied")

    _patch(
        monkeypatch,
        "align",
        lambda args: _io().CommandResult(model=_Model({"n": 0}), writes=(("out.xyz", bad),)),
    )
    assert _main()(["align", "a.xyz", "b.xyz", "--json"]) == 4
    captured = capsys.readouterr()
    assert captured.out == '{"n":0}\n'
    assert "[IO_ERROR]" in captured.err


def test_a_failed_write_does_not_change_exit_1_into_a_silent_pass(monkeypatch, capsys):
    def bad():
        raise OSError(errno.ENOSPC, "full")

    _patch(
        monkeypatch,
        "run",
        lambda args: _io().CommandResult(
            model=_Model({"s": "FAILED"}), exit_code=1, writes=(("log", bad),)
        ),
    )
    assert _main()(["run", "xtb", "a.xyz", "--json"]) == 4
    assert capsys.readouterr().out == '{"s":"FAILED"}\n'


def test_stdout_is_utf8_whatever_the_locale_and_stderr_never_raises(tmp_path):
    child = textwrap.dedent(
        """
        import sys
        from eta_chemkit import ChemKitError
        from eta_chemkit.cli import _commands, _io
        from eta_chemkit.cli.main import main

        def ok(args):
            return _io.CommandResult(text="caf\\u00e9\\n")

        def bad(args):
            raise ChemKitError(error_code="IO_ERROR", message="caf\\u00e9")

        _commands.validate = ok
        _commands.diff = bad
        a = main(["validate", "a.xyz"])
        b = main(["diff", "a.xyz", "b.xyz"])
        sys.exit(10 * a + b)
        """
    )
    env = {**os.environ, "PYTHONIOENCODING": "ascii"}
    done = subprocess.run(
        [sys.executable, "-c", child], capture_output=True, env=env, check=False
    )
    assert done.returncode == 3, done.stderr
    assert done.stdout == "café\n".encode()
    assert done.stderr.decode("ascii").strip() == "[IO_ERROR] caf\\xe9"


def test_a_closed_stdout_pipe_is_exit_141_without_a_traceback():
    child = textwrap.dedent(
        """
        import sys
        from eta_chemkit.cli import _commands, _io
        from eta_chemkit.cli.main import main

        _commands.validate = lambda args: _io.CommandResult(text="x" * 200000 + "\\n")
        sys.exit(main(["validate", "a.xyz"]))
        """
    )
    read_end, write_end = os.pipe()
    os.close(read_end)  # the reader has gone before the first byte is written
    try:
        done = subprocess.run(
            [sys.executable, "-I", "-c", child], stdout=write_end, capture_output=False,
            stderr=subprocess.PIPE, check=False,
        )
    finally:
        os.close(write_end)
    assert done.returncode == 141
    assert done.stderr == b""


@pytest.mark.parametrize("entry", ["main", "runpy", "console"])
@pytest.mark.parametrize("argv", [["--help"], ["--version"], ["run", "--help"]], ids=" ".join)
def test_help_and_version_into_a_closed_pipe_are_exit_141_without_a_traceback(
    tmp_path, entry, argv
):
    read_end, write_end = os.pipe()
    os.close(read_end)  # the reader has gone before the first byte is written
    try:
        done = subprocess.run(
            [sys.executable, "-I", "-c", CHILD, entry, str(tmp_path / "m.txt"), *argv],
            stdout=write_end,
            stderr=subprocess.PIPE,
            check=False,
        )
    finally:
        os.close(write_end)
    assert done.returncode == 141
    assert done.stderr == b""


# --------------------------------------------------------------------------------------
# R3: _io.check_input, rows (2), (3), (4)
# --------------------------------------------------------------------------------------


def _code(excinfo) -> str:
    return excinfo.value.payload.error_code


def test_check_input_accepts_a_regular_file_and_returns_a_path_as_given(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "a.xyz").write_text("x")
    got = _io().check_input("a.xyz")
    assert got == Path("a.xyz") and not got.is_absolute()


def test_check_input_accepts_exactly_64_mib_and_refuses_one_byte_more(tmp_path):
    ok = tmp_path / "ok.xyz"
    big = tmp_path / "big.xyz"
    with open(ok, "wb") as fh:
        fh.truncate(64 * 1024 * 1024)
    with open(big, "wb") as fh:
        fh.truncate(64 * 1024 * 1024 + 1)
    assert _io().check_input(str(ok)) == ok
    from eta_chemkit import ChemKitError

    with pytest.raises(ChemKitError) as exc:
        _io().check_input(str(big))
    assert _code(exc) == "IO_ERROR"
    assert str(big) in exc.value.payload.message


def test_check_input_missing_file_is_io_error_naming_the_path_as_given(tmp_path, monkeypatch):
    from eta_chemkit import ChemKitError

    monkeypatch.chdir(tmp_path)
    with pytest.raises(ChemKitError) as exc:
        _io().check_input("nope/missing.xyz")
    assert _code(exc) == "IO_ERROR"
    assert "nope/missing.xyz" in exc.value.payload.message
    assert str(tmp_path) not in exc.value.payload.message  # R16: never abspath


def test_check_input_refuses_a_directory_a_fifo_and_dev_zero(tmp_path):
    from eta_chemkit import ChemKitError

    fifo = tmp_path / "pipe.xyz"
    os.mkfifo(fifo)
    targets = [str(tmp_path), str(fifo)]
    if os.path.exists("/dev/zero"):
        targets.append("/dev/zero")
    for target in targets:
        with pytest.raises(ChemKitError) as exc:
            _io().check_input(target)
        assert _code(exc) == "IO_ERROR", target


def test_check_input_invalid_utf8_path_never_puts_a_surrogate_in_the_message(tmp_path):
    from eta_chemkit import ChemKitError

    arg = os.fsdecode(os.fsencode(str(tmp_path / "bad")) + b"\xff.xyz")
    with pytest.raises(ChemKitError) as exc:
        _io().check_input(arg)
    assert _code(exc) == "IO_ERROR"
    message = exc.value.payload.message
    message.encode("utf-8")  # a lone surrogate would raise here
    assert "\\xff" in message and "UTF-8" in message
    exc.value.payload.model_dump_json().encode("utf-8")


def test_check_input_oserror_in_the_check_is_io_error(tmp_path, monkeypatch):
    from eta_chemkit import ChemKitError

    target = str(tmp_path / "locked.xyz")
    real = os.stat

    def stat_fails(path, *a, **kw):
        if os.fspath(path) == target:
            raise PermissionError(errno.EACCES, "denied")
        return real(path, *a, **kw)

    monkeypatch.setattr("eta_chemkit.cli._io.os.stat", stat_fails)
    with pytest.raises(ChemKitError) as exc:
        _io().check_input(target)
    assert _code(exc) == "IO_ERROR"


def test_input_faults_reach_the_exit_table_as_exit_3_with_the_code(monkeypatch, capsys, tmp_path):
    from eta_chemkit import ErrorPayload

    _patch(monkeypatch, "validate", lambda args: _io().check_input(args.input) and None)
    assert _main()(["validate", str(tmp_path / "missing.xyz"), "--json"]) == 3
    payload = ErrorPayload.model_validate_json(capsys.readouterr().out)
    assert payload.error_code == "IO_ERROR"


# --------------------------------------------------------------------------------------
# R1 (a): _io.check_outputs, nothing computed and nothing written
# --------------------------------------------------------------------------------------


def _refused(**kwargs) -> str:
    from eta_chemkit import ChemKitError

    with pytest.raises(ChemKitError) as exc:
        _io().check_outputs(**kwargs)
    return exc.value.payload.error_code


def test_check_outputs_with_nothing_requested_passes():
    _io().check_outputs()


def test_out_absent_in_a_writable_directory_passes_and_writes_nothing(tmp_path):
    _io().check_outputs(out=str(tmp_path / "new.xyz"))
    assert os.listdir(tmp_path) == []


def test_out_existing_is_refused_without_force_and_kept_with_force(tmp_path):
    target = tmp_path / "a.xyz"
    target.write_text("old")
    assert _refused(out=str(target)) == "IO_ERROR"
    _io().check_outputs(out=str(target), force=True)
    assert target.read_text() == "old"


def test_out_dangling_symlink_counts_as_present(tmp_path):
    link = tmp_path / "dangling.xyz"
    link.symlink_to(tmp_path / "nowhere.xyz")
    assert _refused(out=str(link)) == "IO_ERROR"
    _io().check_outputs(out=str(link), force=True)


def test_out_force_refuses_an_existing_directory(tmp_path):
    (tmp_path / "d").mkdir()
    assert _refused(out=str(tmp_path / "d"), force=True) == "IO_ERROR"
    assert _refused(out=str(tmp_path / "d")) == "IO_ERROR"


def test_out_parent_must_exist_be_a_directory_and_be_writable(tmp_path, monkeypatch):
    assert _refused(out=str(tmp_path / "missing" / "a.xyz")) == "IO_ERROR"
    (tmp_path / "file").write_text("x")
    assert _refused(out=str(tmp_path / "file" / "a.xyz")) == "IO_ERROR"
    (tmp_path / "ro").mkdir()
    real = os.access
    locked = str(tmp_path / "ro")

    def access(path, mode, *a, **kw):
        if os.fspath(path) == locked:
            return False
        return real(path, mode, *a, **kw)

    monkeypatch.setattr("eta_chemkit.cli._io.os.access", access)
    assert _refused(out=str(tmp_path / "ro" / "a.xyz")) == "IO_ERROR"


def test_out_relative_name_uses_the_current_directory_as_parent(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _io().check_outputs(out="a.xyz")


def test_out_dir_rules(tmp_path):
    present = tmp_path / "frames"
    present.mkdir()
    _io().check_outputs(out_dir=str(present))  # an existing writable directory
    _io().check_outputs(out_dir=str(tmp_path / "later"))  # absent, parent exists
    assert not (tmp_path / "later").exists()  # the directory is created only after the result
    (tmp_path / "plain").write_text("x")
    assert _refused(out_dir=str(tmp_path / "plain")) == "IO_ERROR"
    assert _refused(out_dir=str(tmp_path / "nope" / "deeper")) == "IO_ERROR"


def test_out_dir_stale_frames_are_refused_without_force(tmp_path):
    (tmp_path / "frame_0000.xyz").write_text("x")
    (tmp_path / "notes.txt").write_text("other files are ignored")
    assert _refused(out_dir=str(tmp_path), frames=3) == "IO_ERROR"
    assert _refused(out_dir=str(tmp_path)) == "IO_ERROR"


def test_out_dir_with_force_allows_this_scans_names_and_refuses_any_other_frame(tmp_path):
    (tmp_path / "frame_0000.xyz").write_text("x")
    (tmp_path / "frame_0002.xyz").write_text("x")
    (tmp_path / "notes.txt").write_text("other files are ignored")
    _io().check_outputs(out_dir=str(tmp_path), force=True, frames=3)
    (tmp_path / "frame_0003.xyz").write_text("x")  # a name this 3-frame scan would not write
    assert _refused(out_dir=str(tmp_path), force=True, frames=3) == "IO_ERROR"
    assert sorted(os.listdir(tmp_path)) == [
        "frame_0000.xyz",
        "frame_0002.xyz",
        "frame_0003.xyz",
        "notes.txt",
    ]  # the CLI never deletes


def test_record_rules(tmp_path):
    log = tmp_path / "log.jsonl"
    _io().check_outputs(record=str(log))  # absent, parent writable
    log.write_text("x")
    _io().check_outputs(record=str(log))  # append-only: existing is fine, no --force needed
    (tmp_path / "d").mkdir()
    assert _refused(record=str(tmp_path / "d")) == "IO_ERROR"
    assert _refused(record=str(tmp_path / "missing" / "log.jsonl")) == "IO_ERROR"


def test_check_outputs_refuses_a_non_utf8_target_name(tmp_path):
    bad = os.fsdecode(os.fsencode(str(tmp_path)) + b"/\xff.xyz")
    assert _refused(out=bad) == "IO_ERROR"


# --------------------------------------------------------------------------------------
# R1 (b): _io.write_new, exclusive and leaving no temp file
# --------------------------------------------------------------------------------------


def test_write_new_writes_utf8_bytes_and_leaves_no_temp_file(tmp_path):
    target = tmp_path / "a.xyz"
    _io().write_new(str(target), "1\ncaf\u00e9\nH 0 0 0\n")
    assert target.read_bytes() == "1\ncaf\u00e9\nH 0 0 0\n".encode()
    assert os.listdir(tmp_path) == ["a.xyz"]


def test_write_new_refuses_an_existing_target_and_keeps_it(tmp_path):
    from eta_chemkit import ChemKitError

    target = tmp_path / "a.xyz"
    target.write_text("old")
    with pytest.raises(ChemKitError) as exc:
        _io().write_new(str(target), "new")
    assert _code(exc) == "IO_ERROR" and "exists" in exc.value.payload.message
    assert target.read_text() == "old"
    assert os.listdir(tmp_path) == ["a.xyz"]


def test_write_new_refuses_a_symlink_even_a_dangling_one_and_never_writes_through(tmp_path):
    from eta_chemkit import ChemKitError

    real = tmp_path / "real.xyz"
    real.write_text("real")
    live = tmp_path / "live.xyz"
    live.symlink_to(real)
    dangling = tmp_path / "dangling.xyz"
    dangling.symlink_to(tmp_path / "nowhere.xyz")
    for link in (live, dangling):
        with pytest.raises(ChemKitError) as exc:
            _io().write_new(str(link), "new")
        assert _code(exc) == "IO_ERROR"
    assert real.read_text() == "real"
    assert not (tmp_path / "nowhere.xyz").exists()
    assert sorted(os.listdir(tmp_path)) == ["dangling.xyz", "live.xyz", "real.xyz"]


def test_write_new_without_hard_links_is_io_error_not_a_replace(tmp_path, monkeypatch):
    from eta_chemkit import ChemKitError

    def no_link(*a, **kw):
        raise OSError(errno.EPERM, "hard links not supported")

    monkeypatch.setattr("eta_chemkit.cli._io.os.link", no_link)
    target = tmp_path / "a.xyz"
    with pytest.raises(ChemKitError) as exc:
        _io().write_new(str(target), "new")
    assert _code(exc) == "IO_ERROR"
    assert not target.exists()  # no fallback to replacing
    assert os.listdir(tmp_path) == []


def test_write_new_in_a_missing_directory_is_io_error(tmp_path):
    from eta_chemkit import ChemKitError

    with pytest.raises(ChemKitError) as exc:
        _io().write_new(str(tmp_path / "missing" / "a.xyz"), "x")
    assert _code(exc) == "IO_ERROR"


def test_write_new_cannot_be_raced_the_target_created_after_the_check_is_kept(tmp_path):
    from eta_chemkit import ChemKitError

    target = tmp_path / "a.xyz"
    _io().check_outputs(out=str(target))
    target.write_text("appeared after the check")
    with pytest.raises(ChemKitError):
        _io().write_new(str(target), "new")
    assert target.read_text() == "appeared after the check"
    assert os.listdir(tmp_path) == ["a.xyz"]


# --------------------------------------------------------------------------------------
# emit and the module-level rules of the shell
# --------------------------------------------------------------------------------------


def test_emit_writes_text_and_model_json_as_utf8_bytes(capsys):
    assert _io().emit("caf\u00e9\n") is True
    assert _io().emit(_Model({"k": "v"})) is True
    assert capsys.readouterr().out == 'café\n{"k":"v"}\n'


def test_the_shell_modules_import_only_the_standard_library_at_module_level():
    import ast

    root = Path(__file__).resolve().parents[1] / "src" / "eta_chemkit" / "cli"
    for name in ("main.py", "_io.py", "__init__.py"):
        tree = ast.parse((root / name).read_text(encoding="utf-8"))
        for node in tree.body:
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            for mod in names:
                top = mod.split(".")[0]
                assert top not in {"numpy", "pydantic", "scipy", "rdkit"}, (name, mod)
                assert mod not in {
                    "eta_chemkit.core",
                    "eta_chemkit.geom",
                    "eta_chemkit.validators",
                    "eta_chemkit.runners",
                    "eta_chemkit.logging",
                    "eta_chemkit.adapters",
                    "eta_chemkit.cli._commands",
                    "eta_chemkit.cli.models",
                }, (name, mod)


def test_cli_package_exports_the_three_output_models_lazily():
    import eta_chemkit.cli as cli

    assert set(cli.__all__) == {"AlignOutput", "ScanOutput", "ZMatrixOutput"}
    assert cli._LAZY == {
        "AlignOutput": "eta_chemkit.cli.models",
        "ScanOutput": "eta_chemkit.cli.models",
        "ZMatrixOutput": "eta_chemkit.cli.models",
    }
    assert dir(cli) == sorted(cli.__all__)
    with pytest.raises(AttributeError):
        cli.no_such_name



@pytest.mark.parametrize("suffix", ["/", "//"])
def test_out_dir_with_trailing_separators_is_accepted_when_absent(tmp_path, suffix):
    _io().check_outputs(out_dir=str(tmp_path / "later") + suffix)
    assert os.listdir(tmp_path) == []
    (tmp_path / "there").mkdir()
    _io().check_outputs(out_dir=str(tmp_path / "there") + suffix)


def test_out_dir_trailing_separator_on_a_file_or_missing_parent_is_still_refused(tmp_path):
    (tmp_path / "plain").write_text("x")
    assert _refused(out_dir=str(tmp_path / "plain") + "/") == "IO_ERROR"
    assert _refused(out_dir=str(tmp_path / "nope" / "deeper") + "/") == "IO_ERROR"
