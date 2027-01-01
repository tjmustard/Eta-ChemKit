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
    [
        "scan",
        "dihedral",
        "a.xyz",
        "--atoms",
        "0,1,2,x",
        "--start",
        "0",
        "--end",
        "3",
        "--step",
        "1",
    ],
    [
        "scan",
        "dihedral",
        "a.xyz",
        "--atoms",
        "0,1,2,3",
        "--start",
        "x",
        "--end",
        "3",
        "--step",
        "1",
    ],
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
    done = subprocess.run([sys.executable, "-c", child], capture_output=True, env=env, check=False)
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
            [sys.executable, "-I", "-c", child],
            stdout=write_end,
            capture_output=False,
            stderr=subprocess.PIPE,
            check=False,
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


# --------------------------------------------------------------------------------------
# OPR.0.7.0.6: validate, diff, zmat convert and the CLI output models (US5-US8, R3 (1), R6, R17)
# --------------------------------------------------------------------------------------

WATER = "3\nwater\nO 0.0 0.0 0.1173\nH 0.0 0.7572 -0.4692\nH 0.0 -0.7572 -0.4692\n"
WATER_BROKEN = "3\nwater broken\nO 0.0 0.0 0.1173\nH 0.0 0.7572 -0.4692\nH 0.0 -4.7572 -0.4692\n"
# Two atoms at the same point: the pre-flight validator must refuse it.
CLASH = "2\nclash\nC 0.0 0.0 0.0\nC 0.0 0.0 0.0\n"
MARKER = "ZZ-DISTINCT-MARKER-ZZ"


def _xyz(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return str(path)


def _run_json(capsys, argv):
    code = _main()([*argv, "--json"])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def _one_line(out):
    assert out.endswith("\n") and out.count("\n") == 1, out
    assert "Traceback" not in out
    return out


def test_cli_models_round_trip_and_are_frozen_models():
    from eta_chemkit.cli.models import AlignOutput, ScanOutput, ZMatrixOutput
    from eta_chemkit.core import ChemicalAsset
    from eta_chemkit.core.frozen import FrozenModel
    from eta_chemkit.geom import (
        ZMatrixRow,
        kabsch_align,
        scan_dihedral,
        xyz_to_zmatrix,
    )

    for cls in (AlignOutput, ScanOutput, ZMatrixOutput):
        assert issubclass(cls, FrozenModel)
    assert set(ZMatrixOutput.model_fields) == {"rows", "charge", "multiplicity"}
    assert set(AlignOutput.model_fields) == {"aligned", "result"}
    assert set(ScanOutput.model_fields) == {"frames"}
    from eta_chemkit.core import read_xyz

    asset = read_xyz(_write_tmp(WATER))
    assert isinstance(asset, ChemicalAsset)
    rows = tuple(xyz_to_zmatrix(asset))
    assert all(isinstance(r, ZMatrixRow) for r in rows)
    z = ZMatrixOutput(rows=rows, charge=0, multiplicity=1)
    assert ZMatrixOutput.model_validate_json(z.model_dump_json()) == z
    assert kabsch_align and scan_dihedral  # the API the other two models are built from


def _write_tmp(text):
    import tempfile

    handle = tempfile.NamedTemporaryFile("w", suffix=".xyz", delete=False, encoding="utf-8")
    with handle:
        handle.write(text)
    return handle.name


def test_cli_package_resolves_the_models_lazily_to_the_models_module():
    import eta_chemkit.cli as cli
    from eta_chemkit.cli import models

    assert cli.ZMatrixOutput is models.ZMatrixOutput
    assert cli.AlignOutput is models.AlignOutput
    assert cli.ScanOutput is models.ScanOutput


def test_validate_passed_json_equals_the_api_and_exits_0(tmp_path, capsys):
    from eta_chemkit.core import read_xyz
    from eta_chemkit.validators import ValidationReport, preflight

    path = _xyz(tmp_path, "w.xyz", WATER)
    code, out, _ = _run_json(capsys, ["validate", path])
    report = ValidationReport.model_validate_json(_one_line(out))
    assert code == 0 and report.passed
    assert report == preflight(read_xyz(Path(path)), "organic")
    assert ValidationReport.model_validate_json(report.model_dump_json()) == report


def test_validate_not_passed_exits_1_with_the_api_report(tmp_path, capsys):
    from eta_chemkit.core import read_xyz
    from eta_chemkit.validators import ValidationReport, preflight

    path = _xyz(tmp_path, "c.xyz", CLASH)
    code, out, _ = _run_json(capsys, ["validate", path])
    report = ValidationReport.model_validate_json(_one_line(out))
    assert code == 1 and not report.passed
    assert report == preflight(read_xyz(Path(path)), "organic")


def test_validate_without_json_prints_the_report_and_keeps_the_exit(tmp_path, capsys):
    path = _xyz(tmp_path, "w.xyz", WATER)
    assert _main()(["validate", path]) == 0
    assert "passed" in capsys.readouterr().out


def test_validate_ts_guess_without_active_bond_is_invalid_validation_input_exit_3(tmp_path, capsys):
    from eta_chemkit.core import ErrorPayload

    path = _xyz(tmp_path, "w.xyz", WATER)
    code, out, _ = _run_json(capsys, ["validate", path, "--profile", "ts_guess"])
    assert code == 3
    assert ErrorPayload.model_validate_json(_one_line(out)).error_code == "INVALID_VALIDATION_INPUT"


def test_validate_active_bond_with_another_profile_is_exit_3(tmp_path, capsys):
    from eta_chemkit.core import ErrorPayload

    path = _xyz(tmp_path, "w.xyz", WATER)
    code, out, _ = _run_json(capsys, ["validate", path, "--active-bond", "0,1"])
    assert code == 3
    assert ErrorPayload.model_validate_json(_one_line(out)).error_code == "INVALID_VALIDATION_INPUT"


def test_validate_ts_guess_with_a_bond_equals_the_api(tmp_path, capsys):
    from eta_chemkit.core import read_xyz
    from eta_chemkit.validators import ValidationReport, preflight

    path = _xyz(tmp_path, "w.xyz", WATER)
    code, out, _ = _run_json(
        capsys,
        ["validate", path, "--profile", "ts_guess", "--active-bond", "0,1", "--active-bond", "0,2"],
    )
    report = ValidationReport.model_validate_json(_one_line(out))
    expected = preflight(read_xyz(Path(path)), "ts_guess", active_bonds=[(0, 1), (0, 2)])
    assert report == expected and code == (0 if expected.passed else 1)


def test_validate_out_of_range_active_bond_is_the_apis_code_exit_3_never_2(tmp_path, capsys):
    from eta_chemkit.core import ErrorPayload

    path = _xyz(tmp_path, "w.xyz", WATER)
    code, out, _ = _run_json(
        capsys, ["validate", path, "--profile", "ts_guess", "--active-bond", "0,99"]
    )
    from eta_chemkit.core import ChemKitError, read_xyz
    from eta_chemkit.validators import preflight

    with pytest.raises(ChemKitError) as api:
        preflight(read_xyz(Path(path)), "ts_guess", active_bonds=[(0, 99)])
    payload = ErrorPayload.model_validate_json(_one_line(out))
    assert code == 3 and payload.error_code == api.value.payload.error_code


def test_validate_missing_input_is_io_error_exit_3(tmp_path, capsys):
    from eta_chemkit.core import ErrorPayload

    code, out, _ = _run_json(capsys, ["validate", str(tmp_path / "none.xyz")])
    assert code == 3
    assert ErrorPayload.model_validate_json(_one_line(out)).error_code == "IO_ERROR"


def test_validate_directory_input_is_io_error_exit_3(tmp_path, capsys):
    from eta_chemkit.core import ErrorPayload

    code, out, _ = _run_json(capsys, ["validate", str(tmp_path)])
    assert code == 3
    assert ErrorPayload.model_validate_json(out).error_code == "IO_ERROR"


def test_validate_passes_read_xyz_a_path_not_a_str(tmp_path, monkeypatch, capsys):
    import eta_chemkit.core as core

    seen = []
    real = core.read_xyz

    def spy(arg):
        seen.append(type(arg))
        return real(arg)

    monkeypatch.setattr("eta_chemkit.core.read_xyz", spy)
    path = _xyz(tmp_path, "w.xyz", WATER)
    assert _main()(["validate", path, "--json"]) == 0
    capsys.readouterr()
    assert seen and all(t is Path or issubclass(t, Path) for t in seen)


def test_diff_unchanged_json_equals_the_api_and_exits_0(tmp_path, capsys):
    from eta_chemkit.core import read_xyz
    from eta_chemkit.validators import TopologyDiffResult, diff_topology

    a = _xyz(tmp_path, "a.xyz", WATER)
    b = _xyz(tmp_path, "b.xyz", WATER)
    code, out, _ = _run_json(capsys, ["diff", a, b])
    result = TopologyDiffResult.model_validate_json(_one_line(out))
    assert code == 0 and result.tier != "CHEMICALLY_CHANGED"
    assert result == diff_topology(read_xyz(Path(a)), read_xyz(Path(b)))


def test_diff_changed_exits_1_exactly_when_the_tier_is_chemically_changed(tmp_path, capsys):
    from eta_chemkit.core import read_xyz
    from eta_chemkit.validators import TopologyDiffResult, diff_topology

    a = _xyz(tmp_path, "a.xyz", WATER)
    b = _xyz(tmp_path, "b.xyz", WATER_BROKEN)
    code, out, _ = _run_json(capsys, ["diff", a, b])
    result = TopologyDiffResult.model_validate_json(_one_line(out))
    assert result == diff_topology(read_xyz(Path(a)), read_xyz(Path(b)))
    assert result.tier == "CHEMICALLY_CHANGED" and code == 1


def test_diff_missing_file_is_io_error_exit_3_naming_the_path_as_given(tmp_path, capsys):
    from eta_chemkit.core import ErrorPayload

    a = _xyz(tmp_path, "a.xyz", WATER)
    missing = str(tmp_path / "gone.xyz")
    code, out, _ = _run_json(capsys, ["diff", a, missing])
    payload = ErrorPayload.model_validate_json(_one_line(out))
    assert code == 3 and payload.error_code == "IO_ERROR" and missing in payload.message


def test_diff_checks_both_inputs_before_computing(tmp_path, monkeypatch, capsys):
    import eta_chemkit.validators as validators

    called = []
    monkeypatch.setattr(validators, "diff_topology", lambda *a, **k: called.append(1))
    a = _xyz(tmp_path, "a.xyz", WATER)
    assert _main()(["diff", str(tmp_path / "gone.xyz"), a, "--json"]) == 3
    capsys.readouterr()
    assert called == []


def test_zmat_to_zmat_json_equals_zmatrix_output_of_the_api(tmp_path, capsys):
    from eta_chemkit.cli.models import ZMatrixOutput
    from eta_chemkit.core import read_xyz
    from eta_chemkit.geom import xyz_to_zmatrix

    path = _xyz(tmp_path, "w.xyz", WATER)
    asset = read_xyz(Path(path))
    for extra in ([], ["--to-zmat"]):
        code, out, _ = _run_json(capsys, ["zmat", "convert", path, *extra])
        model = ZMatrixOutput.model_validate_json(_one_line(out))
        assert code == 0
        assert model == ZMatrixOutput(
            rows=tuple(xyz_to_zmatrix(asset)), charge=asset.charge, multiplicity=asset.multiplicity
        )


def test_zmat_to_xyz_round_trips_the_file_to_zmat_wrote(tmp_path, capsys):
    from eta_chemkit.core import ChemicalAsset, write_xyz
    from eta_chemkit.cli.models import ZMatrixOutput
    from eta_chemkit.geom import zmatrix_to_xyz

    path = _xyz(tmp_path, "w.xyz", WATER)
    _, out, _ = _run_json(capsys, ["zmat", "convert", path])
    zfile = _xyz(tmp_path, "z.json", out)
    z = ZMatrixOutput.model_validate_json(out)
    expected = zmatrix_to_xyz(z.rows, z.charge, z.multiplicity)
    code, out2, _ = _run_json(capsys, ["zmat", "convert", zfile, "--to-xyz"])
    assert code == 0
    assert ChemicalAsset.model_validate_json(_one_line(out2)) == expected
    assert _main()(["zmat", "convert", zfile, "--to-xyz"]) == 0
    assert capsys.readouterr().out == write_xyz(expected)


@pytest.mark.parametrize(
    "content",
    [
        f"not json {MARKER}",
        f'{{"rows": "{MARKER}", "charge": 0, "multiplicity": 1}}',
        f'{{"{MARKER}": 1}}',
        f'[1, 2, "{MARKER}"]',
        f'{{"rows": [], "charge": "{MARKER}", "multiplicity": 1}}',
    ],
    ids=["not-json", "bad-rows", "unknown-field", "not-an-object", "bad-charge"],
)
def test_zmat_to_xyz_malformed_input_is_invalid_zmatrix_and_never_echoes_bytes(
    tmp_path, capsys, content
):
    from eta_chemkit.core import ErrorPayload

    path = _xyz(tmp_path, "z.json", content)
    code, out, err = _run_json(capsys, ["zmat", "convert", path, "--to-xyz"])
    payload = ErrorPayload.model_validate_json(_one_line(out))
    assert code == 3 and payload.error_code == "INVALID_ZMATRIX"
    assert len(payload.message) <= 200
    assert MARKER not in out and MARKER not in err
    code = _main()(["zmat", "convert", path, "--to-xyz"])
    captured = capsys.readouterr()
    assert code == 3 and MARKER not in captured.out + captured.err


def test_zmat_to_xyz_non_utf8_input_is_invalid_zmatrix(tmp_path, capsys):
    from eta_chemkit.core import ErrorPayload

    path = tmp_path / "z.json"
    path.write_bytes(b'{"rows": "\xff\xfe"}')
    code, out, err = _run_json(capsys, ["zmat", "convert", str(path), "--to-xyz"])
    assert code == 3
    assert ErrorPayload.model_validate_json(out).error_code == "INVALID_ZMATRIX"
    assert "Traceback" not in err


def test_zmat_to_xyz_chemkit_error_from_the_api_keeps_its_own_code(tmp_path, capsys):
    from eta_chemkit.core import ErrorPayload

    # Valid ZMatrixOutput shape, but an empty row list: zmatrix_to_xyz decides what that means.
    path = _xyz(tmp_path, "z.json", '{"rows": [], "charge": 0, "multiplicity": 1}')
    code, out, _ = _run_json(capsys, ["zmat", "convert", path, "--to-xyz"])
    payload = ErrorPayload.model_validate_json(_one_line(out))
    assert code == 3 and payload.error_code != "IO_ERROR"


def test_zmat_to_xyz_is_bounded_by_the_input_size_ceiling(tmp_path, capsys):
    from eta_chemkit.core import ErrorPayload

    path = tmp_path / "big.json"
    with open(path, "wb") as handle:
        handle.truncate(64 * 1024 * 1024 + 1)
    code, out, _ = _run_json(capsys, ["zmat", "convert", str(path), "--to-xyz"])
    assert code == 3 and ErrorPayload.model_validate_json(out).error_code == "IO_ERROR"


def test_zmat_convert_both_directions_is_usage_exit_2(tmp_path, capsys):
    path = _xyz(tmp_path, "w.xyz", WATER)
    assert _main()(["zmat", "convert", path, "--to-zmat", "--to-xyz", "--json"]) == 2
    assert capsys.readouterr().out == ""


def test_zmat_to_zmat_on_a_non_xyz_file_is_a_chemkit_error_not_exit_70(tmp_path, capsys):
    path = _xyz(tmp_path, "bad.xyz", "this is not xyz\n")
    code, out, err = _run_json(capsys, ["zmat", "convert", path])
    assert code == 3 and "Traceback" not in err


US5_ROWS = {
    "validate-passed": (0, ["validate", "{w}"], "ValidationReport"),
    "validate-not-passed": (1, ["validate", "{c}"], "ValidationReport"),
    "validate-ts-guess-no-bond": (3, ["validate", "{w}", "--profile", "ts_guess"], "ErrorPayload"),
    "diff-unchanged": (0, ["diff", "{w}", "{w}"], "TopologyDiffResult"),
    "diff-changed": (1, ["diff", "{w}", "{b}"], "TopologyDiffResult"),
    "diff-missing-file": (3, ["diff", "{w}", "{missing}"], "ErrorPayload"),
    "zmat-to-zmat": (0, ["zmat", "convert", "{w}"], "ZMatrixOutput"),
    "zmat-to-xyz": (0, ["zmat", "convert", "{z}", "--to-xyz"], "ChemicalAsset"),
    "zmat-bad-json": (3, ["zmat", "convert", "{bad}", "--to-xyz"], "ErrorPayload"),
}


@pytest.mark.parametrize("row", list(US5_ROWS), ids=list(US5_ROWS))
def test_us5_every_json_row_is_one_line_that_parses_with_the_model_the_exit_code_names(
    row, tmp_path, capsys
):
    import eta_chemkit.cli.models as cli_models
    import eta_chemkit.core as core
    import eta_chemkit.validators as validators

    files = {
        "w": _xyz(tmp_path, "w.xyz", WATER),
        "c": _xyz(tmp_path, "c.xyz", CLASH),
        "b": _xyz(tmp_path, "b.xyz", WATER_BROKEN),
        "bad": _xyz(tmp_path, "bad.json", "{not json"),
        "missing": str(tmp_path / "missing.xyz"),
    }
    _, zout, _ = _run_json(capsys, ["zmat", "convert", files["w"]])
    files["z"] = _xyz(tmp_path, "z.json", zout)
    expected_code, argv, model_name = US5_ROWS[row]
    code, out, err = _run_json(capsys, [part.format(**files) for part in argv])
    assert code == expected_code
    assert out.endswith("\n") and out.count("\n") == 1
    assert "Traceback" not in out and "Traceback" not in err
    model = {**vars(cli_models), **vars(core), **vars(validators)}[model_name]
    model.model_validate_json(out)


# --------------------------------------------------------------------------------------
# OPR.0.7.0.6 iteration 2: no input bytes in an error message; control characters escaped
# --------------------------------------------------------------------------------------

ESC_KEY = "\x1b]0;pwned\x07" + MARKER


def _valid_zmatrix(tmp_path, capsys):
    path = _xyz(tmp_path, "w.xyz", WATER)
    _, out, _ = _run_json(capsys, ["zmat", "convert", path])
    return json.loads(out)


def _bad_zmatrix_variants(doc):
    top = dict(doc, **{ESC_KEY: 1})
    inner = json.loads(json.dumps(doc))
    inner["rows"][0][ESC_KEY] = 1
    return {"top-level-key": top, "row-key": inner}


@pytest.mark.parametrize("where", ["top-level-key", "row-key"])
@pytest.mark.parametrize("key", [MARKER, ESC_KEY], ids=["marker", "escape"])
@pytest.mark.parametrize("json_flag", [["--json"], []], ids=["json", "plain"])
def test_zmat_to_xyz_unknown_keys_are_never_echoed_and_no_control_byte_escapes(
    tmp_path, capsys, where, key, json_flag
):
    from eta_chemkit.core import ErrorPayload

    doc = _valid_zmatrix(tmp_path, capsys)
    if where == "top-level-key":
        doc[key] = 1
    else:
        doc["rows"][0][key] = 1
    path = _xyz(tmp_path, "bad.json", json.dumps(doc))
    code = _main()(["zmat", "convert", path, "--to-xyz", *json_flag])
    captured = capsys.readouterr()
    assert code == 3
    assert MARKER not in captured.out and MARKER not in captured.err
    for stream in (captured.out, captured.err):
        assert "\x1b" not in stream and "\x07" not in stream
    if json_flag:
        payload = ErrorPayload.model_validate_json(captured.out)
        assert payload.error_code == "INVALID_ZMATRIX" and len(payload.message) <= 200


def test_zmat_to_xyz_legitimate_errors_still_name_the_field_location(tmp_path, capsys):
    from eta_chemkit.core import ErrorPayload

    doc = _valid_zmatrix(tmp_path, capsys)
    doc["charge"] = "x"
    path = _xyz(tmp_path, "bad.json", json.dumps(doc))
    _, out, _ = _run_json(capsys, ["zmat", "convert", path, "--to-xyz"])
    assert "charge" in ErrorPayload.model_validate_json(out).message


@pytest.mark.parametrize("json_flag", [["--json"], []], ids=["json", "plain"])
def test_a_control_character_in_a_file_name_is_escaped_in_the_message(tmp_path, capsys, json_flag):
    name = str(tmp_path / "a\x1b[31mb\x07\x9bc.xyz")
    code = _main()(["validate", name, *json_flag])
    captured = capsys.readouterr()
    assert code == 3
    for stream in (captured.out, captured.err):
        assert "\x1b" not in stream and "\x07" not in stream and "\x9b" not in stream
    assert "\\x1b" in captured.out + captured.err


def test_clean_escapes_c0_and_c1_and_keeps_printable_text():
    clean = _io().clean
    assert clean("a\x00\x1b\x07\x7f\x9b\x85z") == "a\\x00\\x1b\\x07\\x7f\\x9b\\x85z"
    assert clean("plain text é 日本") == "plain text é 日本"
    assert clean("tab\tnew\nline") == "tab\\x09new\\x0aline"


# --------------------------------------------------------------------------------------
# OPR.0.7.0.7: align and scan dihedral, with mission R1's output safety (US5, US9, US10, R7, R8)
# --------------------------------------------------------------------------------------

# Hydrogen peroxide: H0-O1-O2-H3, a dihedral of 90 degrees, four atoms in one chain.
PEROXIDE = "4\nperoxide\nO 0.0 0.0 0.0\nO 1.45 0.0 0.0\nH -0.3 0.92 0.0\nH 1.75 0.0 0.92\n"
PEROXIDE_SHIFTED = (
    "4\nperoxide shifted\nO 0.5 0.3 0.1\nO 1.95 0.3 0.1\nH 0.2 1.22 0.1\nH 2.25 0.3 1.02\n"
)
SCAN3 = ["--atoms", "2,0,1,3", "--start", "0", "--end", "30", "--step", "15"]


def _targets():
    from eta_chemkit.cli import _commands

    return _commands.scan_targets


def _refusal(*numbers) -> str:
    from eta_chemkit import ChemKitError

    with pytest.raises(ChemKitError) as excinfo:
        _targets()(*numbers)
    return excinfo.value.payload.error_code


@pytest.mark.parametrize(
    ("start", "end", "step", "count", "first", "last"),
    [
        (-180.0, 180.0, 15.0, 24, -180.0, 165.0),
        (0.0, 0.0, 10.0, 1, 0.0, 0.0),
        (0.0, 360.0, 10.0, 36, 0.0, 350.0),
        (30.0, 0.0, -15.0, 3, 30.0, 0.0),
        (0.0, 30.0, 15.0, 3, 0.0, 30.0),
        (0.0, 99.9, 0.1, 1000, 0.0, 99.9),
    ],
)
def test_r8_targets_count_and_drop_the_duplicate_endpoint(start, end, step, count, first, last):
    got = _targets()(start, end, step)
    assert len(got) == count
    assert got[0] == pytest.approx(first) and got[-1] == pytest.approx(last)


@pytest.mark.parametrize(
    "numbers",
    [
        (0.0, 720.0, 10.0),  # 0 and 360 repeat
        (0.0, 100.0, 0.0),  # zero step
        (float("nan"), 10.0, 5.0),
        (0.0, float("nan"), 5.0),
        (0.0, 10.0, float("nan")),
        (0.0, float("inf"), 5.0),
        (float("-inf"), 10.0, 5.0),
        (0.0, 10.0, float("inf")),
        (0.0, 100.0, -10.0),  # sign mismatch
        (100.0, 0.0, 10.0),
        (0.0, 100.1, 0.1),  # 1,001 targets
        (0.0, 1e300, 1e-300),  # a ratio that overflows
        (-1e308, 1e308, 1.0),  # a span that overflows
    ],
)
def test_r8_targets_refuse_a_bad_definition_with_its_own_code(numbers):
    assert _refusal(*numbers) == "INVALID_SCAN_DEFINITION"


def test_r8_targets_refuse_a_repeat_that_is_not_the_closing_endpoint():
    assert _refusal(0.0, 400.0, 20.0) == "INVALID_SCAN_DEFINITION"  # 0 and 360 both appear
    assert len(_targets()(10.0, 190.0, 180.0)) == 2  # 10 and 190 differ: accepted


def _peroxide(tmp_path, name="p.xyz", text=PEROXIDE):
    return _xyz(tmp_path, name, text)


def _api_frames(text, atoms, targets, mode="double"):
    from eta_chemkit.core import read_xyz
    from eta_chemkit.geom import scan_dihedral

    return scan_dihedral(read_xyz(text), atoms, targets, mode=mode)


class _Spy:
    """Counts calls to an API function the command imports at call time."""

    def __init__(self, monkeypatch, module, name):
        import importlib

        self.calls = 0
        target = importlib.import_module(module)
        real = getattr(target, name)

        def wrapper(*args, **kwargs):
            self.calls += 1
            return real(*args, **kwargs)

        monkeypatch.setattr(target, name, wrapper)


# ---- align ----------------------------------------------------------------------------


def test_align_json_equals_the_api_and_exits_0(tmp_path, capsys):
    from eta_chemkit.cli.models import AlignOutput
    from eta_chemkit.core import read_xyz
    from eta_chemkit.geom import kabsch_align

    mobile = _peroxide(tmp_path, "m.xyz", PEROXIDE_SHIFTED)
    reference = _peroxide(tmp_path, "r.xyz", PEROXIDE)
    code, out, err = _run_json(capsys, ["align", mobile, reference])
    aligned, result = kabsch_align(read_xyz(Path(mobile)), read_xyz(Path(reference)))
    assert code == 0, err
    assert AlignOutput.model_validate_json(_one_line(out)) == AlignOutput(
        aligned=aligned, result=result
    )


def test_align_out_reads_back_equal_and_prints_the_model(tmp_path, capsys):
    from eta_chemkit.core import read_xyz, write_xyz
    from eta_chemkit.geom import kabsch_align

    mobile = _peroxide(tmp_path, "m.xyz", PEROXIDE_SHIFTED)
    reference = _peroxide(tmp_path, "r.xyz", PEROXIDE)
    target = tmp_path / "aligned.xyz"
    code, out, _ = _run_json(capsys, ["align", mobile, reference, "--out", str(target)])
    aligned, _ = kabsch_align(read_xyz(Path(mobile)), read_xyz(Path(reference)))
    assert code == 0 and out.count("\n") == 1
    assert target.read_text(encoding="utf-8") == write_xyz(aligned)
    assert read_xyz(target) == read_xyz(write_xyz(aligned))
    assert os.listdir(tmp_path).count("aligned.xyz") == 1
    assert not [n for n in os.listdir(tmp_path) if n.endswith(".tmp")]


def test_align_without_json_prints_the_model_as_text(tmp_path, capsys):
    mobile = _peroxide(tmp_path, "m.xyz", PEROXIDE_SHIFTED)
    reference = _peroxide(tmp_path, "r.xyz", PEROXIDE)
    assert _main()(["align", mobile, reference]) == 0
    assert '"aligned"' in capsys.readouterr().out


def test_align_existing_out_is_refused_before_computing_and_kept(tmp_path, capsys, monkeypatch):
    mobile = _peroxide(tmp_path, "m.xyz", PEROXIDE_SHIFTED)
    reference = _peroxide(tmp_path, "r.xyz", PEROXIDE)
    target = tmp_path / "out.xyz"
    target.write_text("KEEP ME")
    spy = _Spy(monkeypatch, "eta_chemkit.geom", "kabsch_align")
    code, out, _ = _run_json(capsys, ["align", mobile, reference, "--out", str(target)])
    from eta_chemkit.core import ErrorPayload

    assert code == 3 and spy.calls == 0
    assert ErrorPayload.model_validate_json(_one_line(out)).error_code == "IO_ERROR"
    assert target.read_text() == "KEEP ME"


def test_align_out_checks_happen_before_either_file_is_parsed(tmp_path, capsys, monkeypatch):
    from eta_chemkit.core import ErrorPayload

    spy = _Spy(monkeypatch, "eta_chemkit.core", "read_xyz")
    bad = str(tmp_path / "nodir" / "out.xyz")
    mobile = _peroxide(tmp_path, "m.xyz", PEROXIDE_SHIFTED)
    reference = _peroxide(tmp_path, "r.xyz", PEROXIDE)
    code, out, _ = _run_json(capsys, ["align", mobile, reference, "--out", bad])
    assert code == 3 and spy.calls == 0
    assert ErrorPayload.model_validate_json(out).error_code == "IO_ERROR"


def test_align_force_replaces_a_file_and_replaces_a_symlink_never_writing_through(tmp_path, capsys):
    mobile = _peroxide(tmp_path, "m.xyz", PEROXIDE_SHIFTED)
    reference = _peroxide(tmp_path, "r.xyz", PEROXIDE)
    plain = tmp_path / "plain.xyz"
    plain.write_text("old")
    assert _main()(["align", mobile, reference, "--out", str(plain), "--force"]) == 0
    assert plain.read_text().startswith("4\n")
    behind = tmp_path / "behind.xyz"
    behind.write_text("TARGET OF THE LINK")
    link = tmp_path / "link.xyz"
    link.symlink_to(behind)
    capsys.readouterr()
    assert _main()(["align", mobile, reference, "--out", str(link), "--force"]) == 0
    assert behind.read_text() == "TARGET OF THE LINK"
    assert not link.is_symlink() and link.read_text().startswith("4\n")


def test_align_force_refuses_a_directory_as_out(tmp_path, capsys):
    mobile = _peroxide(tmp_path, "m.xyz", PEROXIDE_SHIFTED)
    reference = _peroxide(tmp_path, "r.xyz", PEROXIDE)
    (tmp_path / "d").mkdir()
    code, out, _ = _run_json(
        capsys, ["align", mobile, reference, "--out", str(tmp_path / "d"), "--force"]
    )
    assert code == 3 and '"IO_ERROR"' in out


def test_align_a_target_created_between_check_and_write_is_refused_and_untouched(
    tmp_path, capsys, monkeypatch
):
    """The race: the check passes, the file appears before the write; it is never replaced."""
    import eta_chemkit.geom as geom

    mobile = _peroxide(tmp_path, "m.xyz", PEROXIDE_SHIFTED)
    reference = _peroxide(tmp_path, "r.xyz", PEROXIDE)
    target = tmp_path / "out.xyz"
    real = geom.kabsch_align

    def racing(*args, **kwargs):
        target.write_text("THE RACER")
        return real(*args, **kwargs)

    monkeypatch.setattr(geom, "kabsch_align", racing)
    code, out, err = _run_json(capsys, ["align", mobile, reference, "--out", str(target)])
    from eta_chemkit.cli.models import AlignOutput

    assert code == 4
    AlignOutput.model_validate_json(_one_line(out))  # the model is still on stdout
    assert "[IO_ERROR]" in err and "exists" in err
    assert target.read_text() == "THE RACER"
    assert sorted(os.listdir(tmp_path)) == ["m.xyz", "out.xyz", "r.xyz"]


def test_align_a_failed_write_gives_the_model_and_exit_4(tmp_path, capsys, monkeypatch):
    from eta_chemkit.cli.models import AlignOutput

    mobile = _peroxide(tmp_path, "m.xyz", PEROXIDE_SHIFTED)
    reference = _peroxide(tmp_path, "r.xyz", PEROXIDE)

    def boom(path, text):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(_io(), "write_new", boom)
    code, out, err = _run_json(
        capsys, ["align", mobile, reference, "--out", str(tmp_path / "o.xyz")]
    )
    assert code == 4
    AlignOutput.model_validate_json(_one_line(out))
    assert err.count("[IO_ERROR]") == 1 and "Traceback" not in err
    assert not (tmp_path / "o.xyz").exists()


def test_align_readback_mismatch_is_a_failed_write(tmp_path, capsys, monkeypatch):
    mobile = _peroxide(tmp_path, "m.xyz", PEROXIDE_SHIFTED)
    reference = _peroxide(tmp_path, "r.xyz", PEROXIDE)
    real = _io().write_new

    def corrupting(path, text):
        real(path, text + "extra\n")

    monkeypatch.setattr(_io(), "write_new", corrupting)
    code, out, err = _run_json(
        capsys, ["align", mobile, reference, "--out", str(tmp_path / "o.xyz")]
    )
    assert code == 4 and out.count("\n") == 1 and "[IO_ERROR]" in err


def test_align_missing_input_is_io_error_exit_3(tmp_path, capsys):
    reference = _peroxide(tmp_path, "r.xyz", PEROXIDE)
    code, out, _ = _run_json(capsys, ["align", str(tmp_path / "none.xyz"), reference])
    assert code == 3 and '"IO_ERROR"' in out


# ---- scan dihedral ------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ["double", "single"])
def test_scan_json_frames_equal_the_api_for_both_modes(tmp_path, capsys, mode):
    from eta_chemkit.cli.models import ScanOutput

    path = _peroxide(tmp_path)
    argv = ["scan", "dihedral", path, *SCAN3, "--mode", mode]
    code, out, err = _run_json(capsys, argv)
    assert code == 0, err
    got = ScanOutput.model_validate_json(_one_line(out))
    assert got.frames == tuple(_api_frames(PEROXIDE, (2, 0, 1, 3), [0.0, 15.0, 30.0], mode))


def test_scan_default_mode_is_double(tmp_path, capsys):
    from eta_chemkit.cli.models import ScanOutput

    path = _peroxide(tmp_path)
    _, out, _ = _run_json(capsys, ["scan", "dihedral", path, *SCAN3])
    assert ScanOutput.model_validate_json(out).frames == tuple(
        _api_frames(PEROXIDE, (2, 0, 1, 3), [0.0, 15.0, 30.0], "double")
    )


def test_scan_minus_180_to_180_step_15_gives_24_frames(tmp_path, capsys):
    from eta_chemkit.cli.models import ScanOutput

    path = _peroxide(tmp_path)
    code, out, _ = _run_json(
        capsys,
        ["scan", "dihedral", path, "--atoms", "2,0,1,3", "--start=-180", "--end=180", "--step=15"],
    )
    assert code == 0
    assert len(ScanOutput.model_validate_json(out).frames) == 24


@pytest.mark.parametrize(
    ("start", "end", "step", "frames"),
    [
        ("-180", "180", "15", 24),
        ("-1e1", "10", "5", 5),
        ("0", "-30", "-15", 3),
        ("0", "0", "-1e1", 1),
    ],
)
def test_a_negative_float_as_a_separate_argument_works_for_start_end_and_step(
    tmp_path, capsys, start, end, step, frames
):
    from eta_chemkit.cli.models import ScanOutput

    path = _peroxide(tmp_path)
    code, out, err = _run_json(
        capsys,
        [
            "scan",
            "dihedral",
            path,
            "--atoms",
            "2,0,1,3",
            "--start",
            start,
            "--end",
            end,
            "--step",
            step,
        ],
    )
    assert code == 0, err
    assert len(ScanOutput.model_validate_json(out).frames) == frames


@pytest.mark.parametrize("flag", ["--start", "--end", "--step"])
def test_a_negative_infinity_is_parsed_then_refused_by_r8_with_its_own_code(tmp_path, capsys, flag):
    from eta_chemkit.core import ErrorPayload

    path = _peroxide(tmp_path)
    values = {"--start": "0", "--end": "30", "--step": "15"}
    values[flag] = "-inf"
    argv = ["scan", "dihedral", path, "--atoms", "2,0,1,3"]
    for key, value in values.items():
        argv += [key, value]
    code, out, _ = _run_json(capsys, argv)
    assert code == 3
    assert ErrorPayload.model_validate_json(_one_line(out)).error_code == "INVALID_SCAN_DEFINITION"


def test_a_garbage_negative_value_is_still_a_usage_error(tmp_path, capsys):
    path = _peroxide(tmp_path)
    code = _main()(
        [
            "scan",
            "dihedral",
            path,
            "--atoms",
            "2,0,1,3",
            "--start",
            "-abc",
            "--end",
            "1",
            "--step",
            "1",
        ]
    )
    assert code == 2 and capsys.readouterr().out == ""


def test_a_value_after_double_dash_is_not_rewritten(tmp_path, capsys):
    path = _peroxide(tmp_path)
    code = _main()(
        [
            "scan",
            "dihedral",
            "--atoms",
            "2,0,1,3",
            "--start",
            "0",
            "--end",
            "30",
            "--step",
            "15",
            "--",
            path,
        ]
    )
    assert code == 0


def test_double_ended_flag_does_not_exist(tmp_path, capsys):
    path = _peroxide(tmp_path)
    code = _main()(["scan", "dihedral", path, *SCAN3, "--double-ended"])
    assert code == 2 and capsys.readouterr().out == ""


@pytest.mark.parametrize(
    "numbers",
    [
        ("0", "720", "10"),
        ("0", "100", "0"),
        ("0", "nan", "5"),
        ("0", "100", "-10"),
        ("0", "100.1", "0.1"),
    ],
)
def test_r8_refusal_is_exit_3_before_scanning_and_before_out_dir_is_touched(
    tmp_path, capsys, monkeypatch, numbers
):
    from eta_chemkit.core import ErrorPayload

    path = _peroxide(tmp_path)
    spy = _Spy(monkeypatch, "eta_chemkit.geom", "scan_dihedral")
    target = tmp_path / "frames"
    code, out, _ = _run_json(
        capsys,
        [
            "scan",
            "dihedral",
            path,
            "--atoms",
            "2,0,1,3",
            "--start",
            numbers[0],
            "--end",
            numbers[1],
            "--step",
            numbers[2],
            "--out-dir",
            str(target),
        ],
    )
    assert code == 3 and spy.calls == 0 and not target.exists()
    assert ErrorPayload.model_validate_json(_one_line(out)).error_code == "INVALID_SCAN_DEFINITION"


def test_an_atom_index_out_of_range_is_the_sdks_code_exit_3(tmp_path, capsys):
    from eta_chemkit import ChemKitError
    from eta_chemkit.core import ErrorPayload, read_xyz
    from eta_chemkit.geom import scan_dihedral

    path = _peroxide(tmp_path)
    code, out, _ = _run_json(
        capsys,
        [
            "scan",
            "dihedral",
            path,
            "--atoms",
            "0,1,2,99",
            "--start",
            "0",
            "--end",
            "30",
            "--step",
            "15",
        ],
    )
    with pytest.raises(ChemKitError) as api:
        scan_dihedral(read_xyz(Path(path)), (0, 1, 2, 99), [0.0])
    assert api.value.payload.error_code == "INVALID_ATOM_INDEX"
    assert code == 3
    assert ErrorPayload.model_validate_json(_one_line(out)).error_code == "INVALID_ATOM_INDEX"


def test_invalid_geometry_input_from_the_sdk_passes_through_with_its_own_code(tmp_path):
    """Values the parser cannot produce (a bad ``mode``) reach ``scan_dihedral``'s own check."""
    import argparse

    from eta_chemkit import ChemKitError
    from eta_chemkit.cli import _commands

    path = _peroxide(tmp_path)
    args = argparse.Namespace(
        input=path,
        atoms=(2, 0, 1, 3),
        start=0.0,
        end=30.0,
        step=15.0,
        mode="triple",
        out_dir=None,
        force=False,
        json=True,
    )
    with pytest.raises(ChemKitError) as excinfo:
        _commands.scan_dihedral(args)
    assert excinfo.value.payload.error_code == "INVALID_GEOMETRY_INPUT"


def test_scan_out_dir_writes_frames_that_read_back_equal(tmp_path, capsys):
    from eta_chemkit.core import read_xyz, write_xyz

    path = _peroxide(tmp_path)
    target = tmp_path / "frames"
    code, out, err = _run_json(capsys, ["scan", "dihedral", path, *SCAN3, "--out-dir", str(target)])
    assert code == 0, err
    frames = _api_frames(PEROXIDE, (2, 0, 1, 3), [0.0, 15.0, 30.0])
    assert sorted(os.listdir(target)) == [f"frame_{k:04d}.xyz" for k in range(3)]
    for k, frame in enumerate(frames):
        text = write_xyz(frame.asset)
        assert (target / f"frame_{k:04d}.xyz").read_bytes() == text.encode("utf-8")
        assert read_xyz(target / f"frame_{k:04d}.xyz") == read_xyz(text)


def test_scan_out_dir_is_created_only_after_the_whole_scan_exists(tmp_path, capsys, monkeypatch):
    import eta_chemkit.geom as geom

    path = _peroxide(tmp_path)
    target = tmp_path / "frames"
    seen = []
    real = geom.scan_dihedral

    def watching(*args, **kwargs):
        seen.append(target.exists())
        return real(*args, **kwargs)

    monkeypatch.setattr(geom, "scan_dihedral", watching)
    assert _main()(["scan", "dihedral", path, *SCAN3, "--out-dir", str(target)]) == 0
    assert seen == [False] and target.is_dir()


def test_scan_stale_frame_is_refused_before_computing_and_nothing_is_written(
    tmp_path, capsys, monkeypatch
):
    from eta_chemkit.core import ErrorPayload

    path = _peroxide(tmp_path)
    target = tmp_path / "frames"
    target.mkdir()
    (target / "frame_0000.xyz").write_text("OLD")
    spy = _Spy(monkeypatch, "eta_chemkit.geom", "scan_dihedral")
    code, out, _ = _run_json(capsys, ["scan", "dihedral", path, *SCAN3, "--out-dir", str(target)])
    assert code == 3 and spy.calls == 0
    assert ErrorPayload.model_validate_json(_one_line(out)).error_code == "IO_ERROR"
    assert os.listdir(target) == ["frame_0000.xyz"]
    assert (target / "frame_0000.xyz").read_text() == "OLD"


def test_scan_force_replaces_this_scans_frames_and_refuses_a_foreign_stale_frame(tmp_path, capsys):
    path = _peroxide(tmp_path)
    target = tmp_path / "frames"
    target.mkdir()
    (target / "frame_0001.xyz").write_text("OLD")
    (target / "notes.txt").write_text("not a frame")
    assert _main()(["scan", "dihedral", path, *SCAN3, "--out-dir", str(target), "--force"]) == 0
    assert (target / "frame_0001.xyz").read_text().startswith("4\n")
    assert (target / "notes.txt").read_text() == "not a frame"
    (target / "frame_0009.xyz").write_text("FOREIGN")
    capsys.readouterr()
    code, out, _ = _run_json(
        capsys, ["scan", "dihedral", path, *SCAN3, "--out-dir", str(target), "--force"]
    )
    assert code == 3 and '"IO_ERROR"' in out
    assert (target / "frame_0009.xyz").read_text() == "FOREIGN"  # the CLI never deletes


def test_scan_other_files_in_out_dir_are_ignored(tmp_path):
    path = _peroxide(tmp_path)
    target = tmp_path / "frames"
    target.mkdir()
    (target / "readme.txt").write_text("x")
    assert _main()(["scan", "dihedral", path, *SCAN3, "--out-dir", str(target)]) == 0
    assert (target / "readme.txt").read_text() == "x"


def test_scan_out_dir_that_is_a_file_or_has_no_parent_is_io_error_exit_3(tmp_path, capsys):
    path = _peroxide(tmp_path)
    afile = tmp_path / "afile"
    afile.write_text("x")
    for bad in (afile, tmp_path / "no" / "such"):
        code, out, _ = _run_json(capsys, ["scan", "dihedral", path, *SCAN3, "--out-dir", str(bad)])
        assert code == 3 and '"IO_ERROR"' in out


def test_scan_a_directory_created_between_check_and_write_is_refused(tmp_path, capsys, monkeypatch):
    import eta_chemkit.geom as geom

    path = _peroxide(tmp_path)
    target = tmp_path / "frames"
    real = geom.scan_dihedral

    def racing(*args, **kwargs):
        target.mkdir()
        (target / "racer.txt").write_text("RACER")
        return real(*args, **kwargs)

    monkeypatch.setattr(geom, "scan_dihedral", racing)
    code, out, err = _run_json(capsys, ["scan", "dihedral", path, *SCAN3, "--out-dir", str(target)])
    from eta_chemkit.cli.models import ScanOutput

    assert code == 4
    ScanOutput.model_validate_json(_one_line(out))
    assert "[IO_ERROR]" in err
    assert (target / "racer.txt").read_text() == "RACER"


def test_scan_a_frame_created_between_check_and_write_is_refused_and_untouched(
    tmp_path, capsys, monkeypatch
):
    import eta_chemkit.geom as geom

    path = _peroxide(tmp_path)
    target = tmp_path / "frames"
    target.mkdir()
    real = geom.scan_dihedral

    def racing(*args, **kwargs):
        (target / "frame_0001.xyz").write_text("THE RACER")
        return real(*args, **kwargs)

    monkeypatch.setattr(geom, "scan_dihedral", racing)
    code, _, err = _run_json(capsys, ["scan", "dihedral", path, *SCAN3, "--out-dir", str(target)])
    assert code == 4 and "[IO_ERROR]" in err
    assert (target / "frame_0001.xyz").read_text() == "THE RACER"
    assert (target / "frame_0000.xyz").read_text().startswith("4\n")  # a made write stays


def test_scan_a_failed_third_frame_write_keeps_the_first_two_and_lists_them(
    tmp_path, capsys, monkeypatch
):
    from eta_chemkit.cli.models import ScanOutput

    path = _peroxide(tmp_path)
    target = tmp_path / "frames"
    real = _io().write_new

    def failing(where, text):
        if where.endswith("frame_0002.xyz"):
            raise OSError(errno.EIO, "Input/output error")
        real(where, text)

    monkeypatch.setattr(_io(), "write_new", failing)
    code, out, err = _run_json(capsys, ["scan", "dihedral", path, *SCAN3, "--out-dir", str(target)])
    assert code == 4
    assert len(ScanOutput.model_validate_json(_one_line(out)).frames) == 3
    assert sorted(os.listdir(target)) == ["frame_0000.xyz", "frame_0001.xyz"]
    assert err.count("[IO_ERROR]") == 1
    assert "frame_0000.xyz" in err.split("already written:")[1]
    assert "frame_0001.xyz" in err.split("already written:")[1]


def test_scan_without_json_prints_the_model_and_keeps_exit_4_on_a_failed_write(
    tmp_path, capsys, monkeypatch
):
    path = _peroxide(tmp_path)

    def boom(where, text):
        raise OSError(errno.EIO, "Input/output error")

    monkeypatch.setattr(_io(), "write_new", boom)
    code = _main()(["scan", "dihedral", path, *SCAN3, "--out-dir", str(tmp_path / "f")])
    captured = capsys.readouterr()
    assert code == 4 and '"frames"' in captured.out and "[IO_ERROR]" in captured.err


def test_write_error_text_never_echoes_input_bytes_or_control_characters(tmp_path, capsys):
    path = _peroxide(tmp_path)
    odd = tmp_path / "bad\x1b[31mname"
    odd.mkdir()
    (odd / "frame_0000.xyz").write_text("x")
    code, out, err = _run_json(capsys, ["scan", "dihedral", path, *SCAN3, "--out-dir", str(odd)])
    assert code == 3 and "\x1b" not in out and "\x1b" not in err


# ---- US5: the --json rows of the writing commands ---------------------------------------------

US5_WRITE_ROWS = {
    "align-success": 0,
    "align-existing-out": 3,
    "align-failed-write": 4,
    "scan-success-double": 0,
    "scan-success-single": 0,
    "scan-r8-refusal": 3,
    "scan-bad-atom": 3,
    "scan-stale-frame": 3,
    "scan-failed-write": 4,
}


@pytest.mark.parametrize("row", list(US5_WRITE_ROWS), ids=list(US5_WRITE_ROWS))
def test_us5_write_rows_are_one_line_that_parses_with_the_model_the_exit_code_names(
    row, tmp_path, capsys, monkeypatch
):
    import eta_chemkit.cli.models as cli_models
    import eta_chemkit.core as core

    m = _peroxide(tmp_path, "m.xyz", PEROXIDE_SHIFTED)
    r = _peroxide(tmp_path, "r.xyz", PEROXIDE)
    stale = tmp_path / "stale"
    stale.mkdir()
    (stale / "frame_0000.xyz").write_text("OLD")
    existing = tmp_path / "existing.xyz"
    existing.write_text("OLD")

    def boom(where, text):
        raise OSError(errno.EIO, "Input/output error")

    base = ["scan", "dihedral", r]
    argv, model_name = {
        "align-success": (["align", m, r], "AlignOutput"),
        "align-existing-out": (["align", m, r, "--out", str(existing)], "ErrorPayload"),
        "align-failed-write": (["align", m, r, "--out", str(tmp_path / "o.xyz")], "AlignOutput"),
        "scan-success-double": ([*base, *SCAN3, "--mode", "double"], "ScanOutput"),
        "scan-success-single": ([*base, *SCAN3, "--mode", "single"], "ScanOutput"),
        "scan-r8-refusal": (
            [*base, "--atoms", "2,0,1,3", "--start", "0", "--end", "720", "--step", "10"],
            "ErrorPayload",
        ),
        "scan-bad-atom": (
            [*base, "--atoms", "0,1,2,99", "--start", "0", "--end", "30", "--step", "15"],
            "ErrorPayload",
        ),
        "scan-stale-frame": ([*base, *SCAN3, "--out-dir", str(stale)], "ErrorPayload"),
        "scan-failed-write": ([*base, *SCAN3, "--out-dir", str(tmp_path / "new")], "ScanOutput"),
    }[row]
    if row.endswith("failed-write"):
        monkeypatch.setattr(_io(), "write_new", boom)
    code, out, err = _run_json(capsys, argv)
    assert code == US5_WRITE_ROWS[row], err
    assert out.endswith("\n") and out.count("\n") == 1
    assert "Traceback" not in out and "Traceback" not in err
    {**vars(cli_models), **vars(core)}[model_name].model_validate_json(out)


# --------------------------------------------------------------------------------------
# OPR.0.7.0.7 iteration 2: negative integer lists, R7's help verbatim, clean "already written"
# --------------------------------------------------------------------------------------

R7_SENTENCE = (
    "`double`: side A (atoms on i's side) rotates by -\u0394/2 and side B by +\u0394/2; "
    "`single`: only side B rotates by \u0394. This is the SDK's `mode`, not the double-ended "
    "Z-matrix builder."
)


def test_a_negative_atom_index_is_the_apis_code_exit_3_not_a_usage_error(tmp_path, capsys):
    from eta_chemkit.core import ErrorPayload

    path = _peroxide(tmp_path)
    for joined in (["--atoms", "-1,0,1,3"], ["--atoms=-1,0,1,3"]):
        code, out, _ = _run_json(
            capsys,
            ["scan", "dihedral", path, *joined, "--start", "0", "--end", "30", "--step", "15"],
        )
        assert code == 3
        assert ErrorPayload.model_validate_json(out).error_code == "INVALID_ATOM_INDEX"


def test_a_negative_active_bond_is_the_apis_code_exit_3_not_a_usage_error(tmp_path, capsys):
    from eta_chemkit.core import ErrorPayload

    path = _xyz(tmp_path, "w.xyz", WATER)
    for joined in (["--active-bond", "-1,2"], ["--active-bond=-1,2"]):
        code, out, _ = _run_json(capsys, ["validate", path, "--profile", "ts_guess", *joined])
        assert code == 3
        assert ErrorPayload.model_validate_json(out).error_code in {
            "INVALID_ATOM_INDEX",
            "INVALID_VALIDATION_INPUT",
        }


@pytest.mark.parametrize(
    "argv",
    [
        [
            "scan",
            "dihedral",
            "{p}",
            "--atoms",
            "-1,abc",
            "--start",
            "0",
            "--end",
            "30",
            "--step",
            "15",
        ],
        [
            "scan",
            "dihedral",
            "{p}",
            "--atoms",
            "-1,0,1",
            "--start",
            "0",
            "--end",
            "30",
            "--step",
            "15",
        ],
        ["validate", "{p}", "--active-bond", "-1,abc"],
        ["validate", "{p}", "--active-bond", "-1,2,3"],
    ],
    ids=lambda a: " ".join(a[3:5]),
)
def test_a_negative_list_that_is_not_integers_of_the_right_shape_stays_a_usage_error(
    tmp_path, capsys, argv
):
    path = _peroxide(tmp_path)
    assert _main()([part.format(p=path) for part in argv]) == 2
    assert capsys.readouterr().out == ""


def _help_child(env_extra, argv):
    env = {**os.environ, **env_extra}
    return subprocess.run(
        [sys.executable, "-I", "-m", "eta_chemkit.cli", *argv],
        capture_output=True,
        env=env,
        check=False,
    )


@pytest.mark.parametrize(
    "env",
    [
        {"PYTHONIOENCODING": "ascii"},
        {"LC_ALL": "C", "LANG": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"},
        {"PYTHONIOENCODING": "utf-8"},
    ],
    ids=["ascii", "C-locale", "utf-8"],
)
def test_scan_help_carries_r7s_sentence_verbatim_in_any_locale(env):
    done = _help_child(
        {**env, "COLUMNS": "2000", "PYTHONPATH": os.pathsep.join(sys.path)},
        ["scan", "dihedral", "--help"],
    )
    assert done.returncode == 0, done.stderr
    assert R7_SENTENCE in " ".join(done.stdout.decode("utf-8").split())
    assert b"Traceback" not in done.stderr


def test_scan_help_into_a_closed_pipe_is_still_exit_141(tmp_path):
    read_end, write_end = os.pipe()
    os.close(read_end)
    try:
        done = subprocess.run(
            [sys.executable, "-I", "-m", "eta_chemkit.cli", "scan", "dihedral", "--help"],
            stdout=write_end,
            stderr=subprocess.PIPE,
            check=False,
            env={
                **os.environ,
                "PYTHONIOENCODING": "ascii",
                "PYTHONPATH": os.pathsep.join(sys.path),
            },
        )
    finally:
        os.close(write_end)
    assert done.returncode == 141 and done.stderr == b""


@pytest.mark.parametrize("json_flag", [["--json"], []], ids=["json", "plain"])
def test_already_written_line_and_every_path_line_have_no_raw_escape(
    tmp_path, capsys, monkeypatch, json_flag
):
    path = _peroxide(tmp_path)
    target = tmp_path / "f\x1b[31mdir"
    real = _io().write_new

    def failing(where, text):
        if where.endswith("frame_0002.xyz"):
            raise OSError(errno.EIO, "Input/output error")
        real(where, text)

    monkeypatch.setattr(_io(), "write_new", failing)
    code = _main()(["scan", "dihedral", path, *SCAN3, "--out-dir", str(target), *json_flag])
    captured = capsys.readouterr()
    assert code == 4
    assert "\x1b" not in captured.err and "\x1b" not in captured.out
    assert (
        "already written:" in captured.err and "\\x1b" in captured.err.split("already written:")[1]
    )


# --------------------------------------------------------------------------------------
# OPR.0.7.0.8: ``eta-chem run`` over the xtb and PySCF runners, with fakes only
# --------------------------------------------------------------------------------------

import signal  # noqa: E402
import time  # noqa: E402

import _fake_engines as fe  # noqa: E402


def _water_asset():
    from eta_chemkit.core import read_xyz

    return read_xyz(WATER)


def _fake_xtb(tmp_path, case="converged", **kw):
    """One fake per case, in its own directory, so two cases in one test never overwrite each other."""
    body = fe.xtb_fake(_water_asset(), case, **kw)
    return str(fe.make_fake(tmp_path / f"bin-{case}", "xtb", body))


def _fake_pyscf(tmp_path, **kw):
    body = fe.pyscf_fake(fe.pyscf_result(_water_asset()), **kw)
    return str(fe.make_fake(tmp_path / "pybin", "python", body))


def _record(out):
    from eta_chemkit.logging import CalculationRecord

    return CalculationRecord.model_validate_json(_one_line(out))


def _runner_outcome(engine, exe, *, task=None, **kw):
    """What the runner itself gives for the same path, called directly (ADR-0033)."""
    from eta_chemkit.core import ChemKitError
    from eta_chemkit.runners import PyscfRunner, XtbRunner

    asset = _water_asset()
    try:
        if engine == "xtb":
            return XtbRunner(executable=exe, **kw).run(asset, task or "opt")
        return PyscfRunner(python=exe, **kw).run(asset, task or "energy")
    except ChemKitError as err:
        return err


def test_run_xtb_converged_is_a_calculation_record_and_exit_0(tmp_path, capsys):
    w = _xyz(tmp_path, "w.xyz", WATER)
    code, out, err = _run_json(capsys, ["run", "xtb", w, "--executable", _fake_xtb(tmp_path)])
    rec = _record(out)
    assert code == 0, err
    assert rec.status == "CONVERGED" and rec.engine == "xtb" and rec.task == "opt"
    assert rec.output_asset is not None


def test_run_pyscf_default_task_is_energy_and_converged_is_exit_0(tmp_path, capsys):
    w = _xyz(tmp_path, "w.xyz", WATER)
    code, out, err = _run_json(capsys, ["run", "pyscf", w, "--python", _fake_pyscf(tmp_path)])
    rec = _record(out)
    assert code == 0, err
    assert rec.engine == "pyscf" and rec.task == "energy" and rec.status == "CONVERGED"


def test_run_not_converged_is_exit_1_with_the_record_on_stdout(tmp_path, capsys):
    w = _xyz(tmp_path, "w.xyz", WATER)
    exe = _fake_xtb(tmp_path, "max_line")
    code, out, _ = _run_json(capsys, ["run", "xtb", w, "--executable", exe])
    assert code == 1 and _record(out).status == "MAX_STEPS"


def test_run_without_json_prints_the_record_and_keeps_the_exit_code(tmp_path, capsys):
    w = _xyz(tmp_path, "w.xyz", WATER)
    code = _main()(["run", "xtb", w, "--executable", _fake_xtb(tmp_path)])
    captured = capsys.readouterr()
    assert code == 0 and '"CONVERGED"' in captured.out


@pytest.mark.parametrize("engine", ["mace", "uma"])
@pytest.mark.parametrize("json_flag", [["--json"], []], ids=["json", "plain"])
def test_run_mace_and_uma_are_a_structured_refusal_before_any_read(
    tmp_path, capsys, monkeypatch, engine, json_flag
):
    from eta_chemkit.core import ErrorPayload

    def no_process(*a, **k):
        raise AssertionError("a process was started")

    monkeypatch.setattr(subprocess, "Popen", no_process)
    code = _main()(["run", engine, str(tmp_path / "missing.xyz"), *json_flag])
    captured = capsys.readouterr()
    assert code == 3
    if json_flag:
        payload = ErrorPayload.model_validate_json(_one_line(captured.out))
        assert payload.error_code == "MISSING_OPTIONAL_BACKEND"
    else:
        assert "MISSING_OPTIONAL_BACKEND" in captured.err and captured.out == ""
    assert "IO_ERROR" not in captured.out + captured.err


@pytest.mark.parametrize("engine", ["mace", "uma"])
def test_run_mace_and_uma_import_no_runner_module(tmp_path, engine):
    done, modules = _modules_of(
        tmp_path, ["main", "run", engine, str(tmp_path / "x.xyz"), "--json"]
    )
    assert done.returncode == 3, done.stderr
    assert "MISSING_OPTIONAL_BACKEND" in done.stdout
    assert not [m for m in modules if m.startswith("eta_chemkit.runners")]


def test_run_input_and_outputs_are_checked_before_the_engine_starts(tmp_path, capsys, monkeypatch):
    from eta_chemkit.core import ErrorPayload

    def no_process(*a, **k):
        raise AssertionError("a process was started")

    monkeypatch.setattr(subprocess, "Popen", no_process)
    w = _xyz(tmp_path, "w.xyz", WATER)
    exe = _fake_xtb(tmp_path)
    existing = tmp_path / "there.xyz"
    existing.write_text("OLD")
    for argv in (
        ["run", "xtb", str(tmp_path / "missing.xyz"), "--executable", exe],
        ["run", "xtb", w, "--executable", exe, "--out", str(existing)],
        ["run", "xtb", w, "--executable", exe, "--out", str(tmp_path / "no" / "o.xyz")],
        ["run", "xtb", w, "--executable", exe, "--record", str(tmp_path / "no" / "log.jsonl")],
        ["run", "xtb", w, "--executable", exe, "--record", str(tmp_path)],
    ):
        code, out, _ = _run_json(capsys, argv)
        assert code == 3
        assert ErrorPayload.model_validate_json(_one_line(out)).error_code == "IO_ERROR"
    assert existing.read_text() == "OLD"


def test_run_an_absent_xtb_is_the_runners_record_exit_1_not_exit_3(tmp_path, capsys):
    w = _xyz(tmp_path, "w.xyz", WATER)
    code, out, _ = _run_json(
        capsys, ["run", "xtb", w, "--executable", str(tmp_path / "nope" / "xtb")]
    )
    rec = _record(out)
    assert code == 1 and rec.status == "MISSING_OPTIONAL_BACKEND"
    assert [e.error_code for e in rec.errors] == ["MISSING_OPTIONAL_BACKEND"]


def test_run_an_absent_pyscf_is_the_runners_record_exit_1(tmp_path, capsys):
    w = _xyz(tmp_path, "w.xyz", WATER)
    code, out, _ = _run_json(
        capsys, ["run", "pyscf", w, "--python", str(tmp_path / "nope" / "python")]
    )
    assert code == 1 and _record(out).status == "MISSING_OPTIONAL_BACKEND"


@pytest.mark.parametrize(
    "engine, flag", [("xtb", "--executable"), ("pyscf", "--python")], ids=["xtb", "pyscf"]
)
@pytest.mark.parametrize("kind", ["missing", "bare-name", "not-executable"])
def test_run_passes_executable_and_python_through_unchanged_adr_0033(
    tmp_path, capsys, engine, flag, kind
):
    w = _xyz(tmp_path, "w.xyz", WATER)
    plain = tmp_path / "plain"
    plain.write_text("x")
    path = {
        "missing": str(tmp_path / "nowhere" / "engine"),
        "bare-name": "eta-no-such-engine",
        "not-executable": str(plain),
    }[kind]
    direct = _runner_outcome(engine, path)
    code, out, _ = _run_json(capsys, ["run", engine, w, flag, path])
    if hasattr(direct, "status"):
        rec = _record(out)
        assert code == 1 and rec.status == direct.status
        assert [e.error_code for e in rec.errors] == [e.error_code for e in direct.errors]
        assert rec.command == direct.command and rec.settings == direct.settings
    else:
        from eta_chemkit.core import ErrorPayload

        assert code == 3
        assert (
            ErrorPayload.model_validate_json(_one_line(out)).error_code == direct.payload.error_code
        )


def test_run_bad_task_is_the_runners_invalid_runner_input_exit_3(tmp_path, capsys):
    from eta_chemkit.core import ErrorPayload

    w = _xyz(tmp_path, "w.xyz", WATER)
    for argv in (
        ["run", "xtb", w, "--executable", _fake_xtb(tmp_path), "--task", "bogus"],
        ["run", "xtb", w, "--executable", _fake_xtb(tmp_path), "--task", "energy"],
        ["run", "pyscf", w, "--python", _fake_pyscf(tmp_path), "--task", "opt"],
    ):
        code, out, _ = _run_json(capsys, argv)
        assert code == 3
        assert ErrorPayload.model_validate_json(_one_line(out)).error_code == "INVALID_RUNNER_INPUT"


def _spy(monkeypatch, name):
    import eta_chemkit.runners as runners

    real = getattr(runners, name)
    seen: dict = {}

    class Spy(real):  # type: ignore[valid-type, misc]
        def __init__(self, **kw):
            seen.clear()
            seen.update(kw)
            super().__init__(**kw)

    monkeypatch.setattr(runners, name, Spy)
    return seen


def test_run_builds_the_runner_with_only_the_options_given(tmp_path, capsys, monkeypatch):
    w = _xyz(tmp_path, "w.xyz", WATER)
    exe = _fake_xtb(tmp_path)
    seen = _spy(monkeypatch, "XtbRunner")
    assert _main()(["run", "xtb", w, "--executable", exe, "--json"]) == 0
    assert seen == {"executable": exe}
    capsys.readouterr()
    args = [
        "run",
        "xtb",
        w,
        "--executable",
        exe,
        "--gfn",
        "1",
        "--opt-level",
        "tight",
        "--timeout",
        "30.5",
        "--threads",
        "2",
        "--profile",
        "ts_guess",
        "--active-bond",
        "0,1",
        "--active-bond",
        "1,2",
        "--json",
    ]
    _main()(args)
    assert seen == {
        "executable": exe,
        "gfn": 1,
        "opt_level": "tight",
        "timeout_s": 30.5,
        "threads": 2,
        "preflight": "ts_guess",
        "preflight_active_bonds": ((0, 1), (1, 2)),
    }
    capsys.readouterr()
    assert _main()(["run", "xtb", w, "--executable", exe, "--no-preflight", "--json"]) == 0
    assert seen == {"executable": exe, "preflight": None}


def test_run_builds_the_pyscf_runner_with_its_own_options(tmp_path, capsys, monkeypatch):
    w = _xyz(tmp_path, "w.xyz", WATER)
    py = _fake_pyscf(tmp_path)
    seen = _spy(monkeypatch, "PyscfRunner")
    _main()(
        [
            "run",
            "pyscf",
            w,
            "--python",
            py,
            "--method",
            "DFT",
            "--basis",
            "sto-3g",
            "--xc",
            "b3lyp",
            "--json",
        ]
    )
    assert seen == {"python": py, "method": "DFT", "basis": "sto-3g", "xc": "b3lyp"}
    capsys.readouterr()


@pytest.mark.parametrize(
    "argv",
    [
        ["run", "xtb", "{w}", "--no-preflight", "--active-bond", "0,1"],
        ["run", "xtb", "{w}", "--profile", "organic", "--no-preflight"],
        ["run", "pyscf", "{w}", "--gfn", "2"],
        ["run", "pyscf", "{w}", "--opt-level", "tight"],
        ["run", "pyscf", "{w}", "--executable", "/x/xtb"],
        ["run", "xtb", "{w}", "--method", "HF"],
        ["run", "xtb", "{w}", "--basis", "sto-3g"],
        ["run", "xtb", "{w}", "--xc", "b3lyp"],
        ["run", "xtb", "{w}", "--python", "/x/python"],
    ],
    ids=lambda a: " ".join(a[1:2] + a[3:]),
)
def test_run_option_rules_are_usage_errors_exit_2_with_empty_stdout(tmp_path, capsys, argv):
    w = _xyz(tmp_path, "w.xyz", WATER)
    assert _main()([*[part.format(w=w) for part in argv], "--json"]) == 2
    assert capsys.readouterr().out == ""


def test_run_profile_with_an_active_bond_is_the_runners_own_check(tmp_path, capsys):
    from eta_chemkit.core import ChemKitError, ErrorPayload

    w = _xyz(tmp_path, "w.xyz", WATER)
    exe = _fake_xtb(tmp_path)
    with pytest.raises(ChemKitError) as raised:
        from eta_chemkit.runners import XtbRunner

        XtbRunner(executable=exe, preflight="organic", preflight_active_bonds=((0, 1),)).run(
            _water_asset(), "opt"
        )
    code, out, _ = _run_json(
        capsys,
        ["run", "xtb", w, "--executable", exe, "--profile", "organic", "--active-bond", "0,1"],
    )
    assert code == 3
    assert (
        ErrorPayload.model_validate_json(_one_line(out)).error_code
        == raised.value.payload.error_code
    )


@pytest.mark.parametrize("flag", ["--timeout", "--threads"])
def test_run_negative_numbers_reach_the_runner_exit_3_not_a_usage_error(tmp_path, capsys, flag):
    from eta_chemkit.core import ErrorPayload

    w = _xyz(tmp_path, "w.xyz", WATER)
    exe = _fake_xtb(tmp_path)
    for joined in ([flag, "-5"], [f"{flag}=-5"]):
        code, out, _ = _run_json(capsys, ["run", "xtb", w, "--executable", exe, *joined])
        assert code == 3
        assert ErrorPayload.model_validate_json(_one_line(out)).error_code == "INVALID_RUNNER_INPUT"
    code, out, _ = _run_json(capsys, ["run", "xtb", w, "--executable", exe, "--timeout", "-inf"])
    assert code == 3


def test_run_negative_active_bond_is_the_apis_code_not_a_usage_error(tmp_path, capsys):
    from eta_chemkit.core import ErrorPayload

    w = _xyz(tmp_path, "w.xyz", WATER)
    exe = _fake_xtb(tmp_path)
    code, out, _ = _run_json(
        capsys,
        ["run", "xtb", w, "--executable", exe, "--profile", "ts_guess", "--active-bond", "-1,2"],
    )
    assert code in (1, 3)
    assert "Traceback" not in out


def test_run_help_is_utf8_and_exit_0_in_any_locale():
    for env in ({"PYTHONIOENCODING": "ascii"}, {"LC_ALL": "C", "LANG": "C", "PYTHONUTF8": "0"}):
        done = _help_child({**env, "PYTHONPATH": os.pathsep.join(sys.path)}, ["run", "--help"])
        assert done.returncode == 0, done.stderr
        assert b"--record" in done.stdout and b"Traceback" not in done.stderr


# ---- R1: --record and --out after the record exists ---------------------------------------


def test_run_record_appends_one_line_and_out_writes_the_output_asset(tmp_path, capsys):
    from eta_chemkit.core import read_xyz
    from eta_chemkit.logging import read_jsonl

    w = _xyz(tmp_path, "w.xyz", WATER)
    log = tmp_path / "log.jsonl"
    log.write_text("")
    target = tmp_path / "o.xyz"
    exe = _fake_xtb(tmp_path)
    argv = ["run", "xtb", w, "--executable", exe, "--record", str(log), "--out", str(target)]
    code, out, err = _run_json(capsys, argv)
    rec = _record(out)
    assert code == 0, err
    from eta_chemkit.core import write_xyz

    assert read_xyz(target) == read_xyz(write_xyz(rec.output_asset))
    assert [r.run_id for r in read_jsonl(log)] == [rec.run_id]
    # A second run appends: the log is never replaced, and --force does not apply to it.
    code, out, _ = _run_json(
        capsys,
        [
            "run",
            "xtb",
            w,
            "--executable",
            exe,
            "--record",
            str(log),
            "--out",
            str(target),
            "--force",
        ],
    )
    assert code == 0
    assert len(read_jsonl(log)) == 2


def test_run_record_creates_a_missing_log(tmp_path, capsys):
    w = _xyz(tmp_path, "w.xyz", WATER)
    log = tmp_path / "new.jsonl"
    code, _, _ = _run_json(
        capsys, ["run", "xtb", w, "--executable", _fake_xtb(tmp_path), "--record", str(log)]
    )
    assert code == 0 and len(log.read_text().splitlines()) == 1


def test_run_out_without_force_never_replaces_an_existing_file(tmp_path, capsys):
    w = _xyz(tmp_path, "w.xyz", WATER)
    existing = tmp_path / "o.xyz"
    existing.write_text("OLD")
    code, _, _ = _run_json(
        capsys, ["run", "xtb", w, "--executable", _fake_xtb(tmp_path), "--out", str(existing)]
    )
    assert code == 3 and existing.read_text() == "OLD"
    code, _, _ = _run_json(
        capsys,
        ["run", "xtb", w, "--executable", _fake_xtb(tmp_path), "--out", str(existing), "--force"],
    )
    assert code == 0 and existing.read_text() != "OLD"


def test_run_out_with_no_output_asset_is_one_stderr_line_and_the_exit_is_unaffected(
    tmp_path, capsys
):
    w = _xyz(tmp_path, "w.xyz", WATER)
    target = tmp_path / "o.xyz"
    exe = _fake_xtb(tmp_path, "max_line")
    code, out, err = _run_json(capsys, ["run", "xtb", w, "--executable", exe, "--out", str(target)])
    assert code == 1 and _record(out).output_asset is None
    assert not target.exists()
    assert len([line for line in err.splitlines() if line]) == 1 and "output" in err


def test_run_failed_record_write_prints_the_model_and_exits_4(tmp_path, capsys, monkeypatch):
    w = _xyz(tmp_path, "w.xyz", WATER)
    log = tmp_path / "log.jsonl"
    target = tmp_path / "o.xyz"

    def boom(record, path):
        raise OSError(errno.EIO, "Input/output error")

    monkeypatch.setattr("eta_chemkit.logging.records.append_jsonl", boom)
    code, out, err = _run_json(
        capsys,
        [
            "run",
            "xtb",
            w,
            "--executable",
            _fake_xtb(tmp_path),
            "--record",
            str(log),
            "--out",
            str(target),
        ],
    )
    assert code == 4
    assert _record(out).status == "CONVERGED"
    assert err.count("[IO_ERROR]") == 1 and "already written" in err and target.exists()


def test_run_failed_out_write_prints_the_model_and_exits_4(tmp_path, capsys, monkeypatch):
    w = _xyz(tmp_path, "w.xyz", WATER)
    log = tmp_path / "log.jsonl"

    def boom(where, text):
        raise OSError(errno.EIO, "Input/output error")

    monkeypatch.setattr(_io(), "write_new", boom)
    code, out, err = _run_json(
        capsys,
        [
            "run",
            "xtb",
            w,
            "--executable",
            _fake_xtb(tmp_path),
            "--record",
            str(log),
            "--out",
            str(tmp_path / "o.xyz"),
        ],
    )
    assert code == 4 and _record(out).status == "CONVERGED"
    assert len(log.read_text().splitlines()) == 1  # the record write still happened


def test_run_not_converged_with_a_failed_write_is_still_exit_4(tmp_path, capsys, monkeypatch):
    w = _xyz(tmp_path, "w.xyz", WATER)

    def boom(record, path):
        raise OSError(errno.EIO, "Input/output error")

    monkeypatch.setattr("eta_chemkit.logging.records.append_jsonl", boom)
    code, out, _ = _run_json(
        capsys,
        [
            "run",
            "xtb",
            w,
            "--executable",
            _fake_xtb(tmp_path, "max_line"),
            "--record",
            str(tmp_path / "l"),
        ],
    )
    assert code == 4 and _record(out).status == "MAX_STEPS"


# ---- US5: the --json rows of run ---------------------------------------------------------------

US5_RUN_ROWS = {
    "run-converged": 0,
    "run-not-converged": 1,
    "run-absent-engine": 1,
    "run-mace": 3,
    "run-uma": 3,
    "run-bad-task": 3,
    "run-existing-out": 3,
    "run-failed-out-write": 4,
    "run-failed-record-write": 4,
}


@pytest.mark.parametrize("row", list(US5_RUN_ROWS), ids=list(US5_RUN_ROWS))
def test_us5_run_rows_are_one_line_that_parses_with_the_model_the_exit_code_names(
    row, tmp_path, capsys, monkeypatch
):
    import eta_chemkit.core as core
    import eta_chemkit.logging as logging_pkg

    w = _xyz(tmp_path, "w.xyz", WATER)
    ok = _fake_xtb(tmp_path)
    existing = tmp_path / "existing.xyz"
    existing.write_text("OLD")

    def boom_write(where, text):
        raise OSError(errno.EIO, "Input/output error")

    def boom_append(record, path):
        raise OSError(errno.EIO, "Input/output error")

    base = ["run", "xtb", w, "--executable", ok]
    argv, model_name = {
        "run-converged": (base, "CalculationRecord"),
        "run-not-converged": (
            ["run", "xtb", w, "--executable", _fake_xtb(tmp_path, "max_line")],
            "CalculationRecord",
        ),
        "run-absent-engine": (
            ["run", "xtb", w, "--executable", str(tmp_path / "none" / "xtb")],
            "CalculationRecord",
        ),
        "run-mace": (["run", "mace", w], "ErrorPayload"),
        "run-uma": (["run", "uma", w], "ErrorPayload"),
        "run-bad-task": ([*base, "--task", "bogus"], "ErrorPayload"),
        "run-existing-out": ([*base, "--out", str(existing)], "ErrorPayload"),
        "run-failed-out-write": ([*base, "--out", str(tmp_path / "o.xyz")], "CalculationRecord"),
        "run-failed-record-write": (
            [*base, "--record", str(tmp_path / "l.jsonl")],
            "CalculationRecord",
        ),
    }[row]
    if row == "run-failed-out-write":
        monkeypatch.setattr(_io(), "write_new", boom_write)
    if row == "run-failed-record-write":
        monkeypatch.setattr("eta_chemkit.logging.records.append_jsonl", boom_append)
    code, out, err = _run_json(capsys, argv)
    assert code == US5_RUN_ROWS[row], err
    assert out.endswith("\n") and out.count("\n") == 1
    assert "Traceback" not in out and "Traceback" not in err
    {**vars(logging_pkg), **vars(core)}[model_name].model_validate_json(out)


# ---- R2: signals ---------------------------------------------------------------------------------

SLEEPER = """
with open(MARKER + '.tmp', 'w') as _f:
    _f.write(str(os.getpgrp()))
os.replace(MARKER + '.tmp', MARKER)
time.sleep(60)
"""


def _wait_for(predicate, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.02)
    return None


def _start_run_child(tmp_path, marker, scratch):
    body = fe.fake_body(None, pre=f"MARKER = {str(marker)!r}\n" + SLEEPER, probe=fe.XTB_BANNER)
    exe = fe.make_fake(tmp_path / "bin", "xtb", body)
    w = _xyz(tmp_path, "w.xyz", WATER)
    env = {**os.environ, "TMPDIR": str(scratch), "PYTHONPATH": os.pathsep.join(sys.path)}
    return subprocess.Popen(
        [
            sys.executable,
            "-I",
            "-m",
            "eta_chemkit.cli",
            "run",
            "xtb",
            w,
            "--executable",
            str(exe),
            "--json",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL),
    )


@pytest.mark.parametrize(
    "signum, code",
    [(signal.SIGTERM, 143), (signal.SIGHUP, 129), (signal.SIGINT, 130)],
    ids=["SIGTERM", "SIGHUP", "SIGINT"],
)
def test_signal_mid_run_exits_128_plus_n_and_leaves_no_engine_or_scratch(tmp_path, signum, code):
    marker = tmp_path / "pgid"
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    child = _start_run_child(tmp_path, marker, scratch)
    pgid = None
    try:
        text = _wait_for(lambda: marker.read_text().strip() if marker.exists() else "", 5)
        assert text, child.poll()
        pgid = int(text)
        assert os.killpg(pgid, 0) is None  # the engine's group is alive before the signal
        child.send_signal(signum)
        out, err = child.communicate(timeout=30)
    finally:
        if child.poll() is None:
            child.kill()
            child.communicate()
    assert child.returncode == code, err
    assert out == b""

    def gone():
        try:
            os.killpg(pgid, 0)
        except ProcessLookupError:
            return True
        return False

    assert _wait_for(gone, 5), "the engine's process group is still alive 5 s after the signal"
    assert os.listdir(scratch) == []
    if signum != signal.SIGINT:
        assert len([line for line in err.decode().splitlines() if line]) == 1


def test_main_installs_its_signal_handlers_only_for_its_own_duration(tmp_path, capsys):
    before = {s: signal.getsignal(s) for s in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT)}
    seen = {}

    def spy(args):
        seen.update({s: signal.getsignal(s) for s in before})
        return _io().CommandResult(text="")

    import eta_chemkit.cli._commands as commands

    original = commands.diff
    commands.diff = spy
    try:
        assert _main()(["diff", "a.xyz", "b.xyz"]) == 0
    finally:
        commands.diff = original
    assert seen[signal.SIGTERM] is not before[signal.SIGTERM]
    assert seen[signal.SIGHUP] is not before[signal.SIGHUP]
    assert {s: signal.getsignal(s) for s in before} == before


def test_main_restores_the_handlers_after_a_usage_error_and_after_a_signal(monkeypatch, capsys):
    before = {s: signal.getsignal(s) for s in (signal.SIGTERM, signal.SIGHUP)}
    assert _main()(["diff"]) == 2
    assert {s: signal.getsignal(s) for s in before} == before
    capsys.readouterr()

    def killed(args):
        # Without main's handler the signal would end pytest itself: refuse to send it then.
        assert signal.getsignal(signal.SIGTERM) != before[signal.SIGTERM]
        os.kill(os.getpid(), signal.SIGTERM)
        raise AssertionError("the handler should have raised")

    _patch(monkeypatch, "diff", killed)
    assert _main()(["diff", "a.xyz", "b.xyz", "--json"]) == 143
    captured = capsys.readouterr()
    assert captured.out == "" and len(captured.err.strip().splitlines()) == 1
    assert {s: signal.getsignal(s) for s in before} == before


# --------------------------------------------------------------------------------------
# OPR.0.7.0.11: the Typer front end (TJ Q-1 A): the missing extra (US16, R23) and the spec
# --------------------------------------------------------------------------------------

MISSING_CHILD = textwrap.dedent(
    """
    import importlib.metadata, runpy, sys
    how, stub, path, *argv = sys.argv[1:]
    if how == "absent":
        sys.modules["typer"] = None
    else:  # a typer that raises something that is not an ImportError
        sys.path.insert(0, stub)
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
    except SystemExit as exc:
        code = exc.code if exc.code is not None else 0
    raise SystemExit(code)
    """
)

_MISSING_ARGVS = (["--help"], ["--version"], ["diff", "a.xyz", "b.xyz"], ["run", "xtb", "a.xyz"])


def _missing_run(tmp_path, how, path, argv):
    stub = tmp_path / "stub"
    (stub / "typer").mkdir(parents=True, exist_ok=True)
    (stub / "typer" / "__init__.py").write_text(
        "raise RuntimeError('boom SECRET-TEXT /home/nobody')\n", encoding="utf-8"
    )
    return subprocess.run(
        [sys.executable, "-I", "-c", MISSING_CHILD, how, str(stub), path, *argv],
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("how", ["absent", "raises"])
@pytest.mark.parametrize("path", ["main", "runpy", "console"])
@pytest.mark.parametrize("argv", _MISSING_ARGVS, ids=" ".join)
def test_missing_extra_is_one_clear_error_exit_3(tmp_path, how, path, argv):
    plain = _missing_run(tmp_path, how, path, argv)
    assert plain.returncode == 3, plain.stderr
    assert plain.stdout == ""
    lines = plain.stderr.strip().splitlines()
    assert lines and lines[0].startswith("[MISSING_OPTIONAL_BACKEND] ")
    assert "SECRET-TEXT" not in plain.stderr and "/home/nobody" not in plain.stderr
    assert "eta-chemkit[cli]" in plain.stderr

    as_json = _missing_run(tmp_path, how, path, [*argv, "--json"])
    assert as_json.returncode == 3, as_json.stderr
    assert as_json.stderr == ""
    payload = json.loads(as_json.stdout)
    assert payload["error_code"] == "MISSING_OPTIONAL_BACKEND"
    assert payload["suggested_fix"] == "pip install 'eta-chemkit[cli]'"
    assert "SECRET-TEXT" not in as_json.stdout and "/home/nobody" not in as_json.stdout
    if how == "raises":
        assert "RuntimeError" in payload["message"]


def test_typer_app_equals_the_command_spec():
    """The Typer app, read through Typer's public API, carries exactly what COMMANDS says."""
    import typer.main

    from eta_chemkit.cli import main as cli_main

    root = typer.main.get_command(cli_main.build_app())
    for spec in cli_main.COMMANDS:
        node = root
        for part in spec.path:
            node = node.commands[part]
        positionals = [p for p in node.params if p.param_type_name == "argument"]
        options = {
            flag: p
            for p in node.params
            if p.param_type_name == "option"
            for flag in p.opts
            if flag.startswith("--")
        }
        assert [p.name for p in positionals] == [a.name for a in spec.args], spec.path
        for arg, param in zip(spec.args, positionals, strict=True):
            assert param.required is True
            assert param.metavar == arg.metavar
        for opt in spec.options:
            param = options[opt.flag]
            if opt.kind == "flag":
                assert param.is_flag is True
                continue
            assert param.multiple is (opt.kind == "append"), opt.flag
            assert param.required is opt.required, opt.flag
            assert param.default == opt.default or (param.default is None and opt.default is None)
            assert param.metavar == opt.metavar, opt.flag
        assert set(options) - {"--help"} == {o.flag for o in spec.options}, spec.path


_DUMMY = {"str": "x", "int": "1", "float": "1", "int_pair": "0,1", "int_quad": "0,1,2,3"}


def _valid_argv(spec, skip=None):
    """A parseable argv for ``spec``: every argument and required option with a dummy value."""
    argv = list(spec.path)
    for arg in spec.args:
        argv.append(arg.choices[0] if arg.choices else _DUMMY[arg.type])
    for opt in spec.options:
        if opt.required and opt.flag != skip:
            argv += [opt.flag, _DUMMY[opt.type]]
    return argv


def _parse_only(argv):
    """Parse ``argv`` through the Typer app's public ``main`` without dispatching anything."""
    import typer.main

    from eta_chemkit.cli import main as cli_main

    sink = {}
    command = typer.main.get_command(cli_main.build_app(sink))
    command.main(args=argv, prog_name="eta-chem", standalone_mode=False)
    return sink


def test_every_declared_choice_parses_and_a_non_choice_is_a_usage_error(capsys):
    from eta_chemkit.cli import main as cli_main

    seen = 0
    for spec in cli_main.COMMANDS:
        for position, arg in enumerate(spec.args):
            if not arg.choices:
                continue
            for choice in arg.choices:
                argv = _valid_argv(spec)
                argv[len(spec.path) + position] = choice
                assert _parse_only(argv)["values"][arg.name] == choice
                seen += 1
            argv = _valid_argv(spec)
            argv[len(spec.path) + position] = "zz-not-a-choice"
            assert _main()(argv) == 2
            captured = capsys.readouterr()
            assert captured.out == "" and "usage" in captured.err.lower()
        for opt in spec.options:
            if not opt.choices:
                continue
            for choice in opt.choices:
                argv = [*_valid_argv(spec, skip=opt.flag), opt.flag, choice]
                assert _parse_only(argv)["values"][opt.dest] == choice
                seen += 1
            argv = [*_valid_argv(spec, skip=opt.flag), opt.flag, "zz-not-a-choice"]
            assert _main()(argv) == 2
            captured = capsys.readouterr()
            assert captured.out == "" and "usage" in captured.err.lower()
    assert seen == 12  # 4 engines, 3 + 3 profiles, 2 modes


HELP_REJECTED = [
    ["bogus", "--help"],
    ["bogus", "--help", "--json"],
    ["scan", "bogus", "--help"],
    ["zmat", "nope", "--help"],
    ["validate", "--profile", "--help"],
    ["run", "--task", "--help"],
    ["validate", "--bogus", "--help"],
    ["--bogus", "--help"],
    # a value the command would refuse, before --help (type conversion, choices, shapes)
    ["validate", "--profile", "nope", "--help"],
    ["validate", "--profile=nope", "--help"],
    ["run", "nwchem", "--help"],
    ["run", "xtb", "--threads", "1.5", "--help"],
    ["run", "xtb", "--timeout", "x", "--help"],
    ["run", "xtb", "--profile", "nope", "--help"],
    ["scan", "dihedral", "--start", "x", "--help"],
    ["scan", "dihedral", "--mode", "triple", "--help"],
    ["scan", "dihedral", "--atoms", "1,2", "--help"],
    ["scan", "dihedral", "--atoms", "a,b,c,d", "--help"],
    ["validate", "--active-bond", "1", "--help"],
    ["validate", "--active-bond", "1,x", "--help"],
    ["run", "xtb", "--active-bond", "1,2,3", "--help"],
]


@pytest.mark.parametrize("json_flag", [[], ["--json"]], ids=["plain", "json"])
@pytest.mark.parametrize("argv", HELP_REJECTED, ids=" ".join)
def test_help_after_an_unknown_command_or_a_dangling_option_is_a_usage_error(
    capsys, argv, json_flag
):
    assert _main()([*argv, *json_flag]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "usage" in captured.err.lower()


HELP_ACCEPTED = [
    ["--help"],
    ["scan", "--help"],
    ["scan", "dihedral", "--help"],
    ["zmat", "convert", "--help"],
    ["validate", "--profile", "organic", "--help"],
    ["validate", "--profile=organic", "--help"],
    ["validate", "--json", "--help"],
    ["run", "xtb", "--timeout", "-5", "--help"],
    ["scan", "dihedral", "--start", "-inf", "--help"],
    ["run", "--help", "--bogus"],
    ["run", "pyscf", "--profile", "organic", "--help"],
    ["run", "xtb", "--threads", "-1", "--help"],
    ["scan", "dihedral", "--atoms", "-1,0,1,3", "--start", "-inf", "--end", "1e1", "--help"],
    ["validate", "--active-bond", "-1,2", "--help"],
    ["validate", "--active-bond", "0,1", "--active-bond", "1,2", "--help"],
    ["scan", "dihedral", "--mode", "single", "--help"],
    ["diff", "a", "b", "c", "--help"],
    ["run", "xtb", "--python", "p", "--help"],  # shape rules run after parsing, as under argparse
]


@pytest.mark.parametrize("argv", HELP_ACCEPTED, ids=" ".join)
def test_a_well_formed_help_request_is_help_exit_0_and_loads_no_pydantic(tmp_path, argv):
    done, modules = _modules_of(tmp_path, ["main", *argv])
    assert done.returncode == 0, done.stderr
    assert done.stdout.lower().startswith("usage")
    assert _forbidden_in(modules) == []


def test_the_cli_extra_pins_typer_and_the_base_install_does_not():
    import tomllib

    root = Path(__file__).resolve().parent.parent
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    extra = project["project"]["optional-dependencies"]["cli"]
    assert extra == ["typer>=0.35.0"]
    base = " ".join(project["project"]["dependencies"]).lower()
    assert "typer" not in base and "shellingham" not in base
    dev = project["dependency-groups"]["dev"]
    assert "eta-chemkit[cli]" in dev or "typer>=0.35.0" in dev


def test_version_before_help_prints_the_version(capsys):
    from eta_chemkit import __version__

    assert _main()(["--version", "--help"]) == 0
    captured = capsys.readouterr()
    assert captured.out == __version__ + "\n" and captured.err == ""
    assert _main()(["--help", "--version"]) == 0
    assert capsys.readouterr().out.lower().startswith("usage")
