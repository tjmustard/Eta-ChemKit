"""OPR.0.5.0.2: the runner contract, proven through a test-only subclass driving fakes.

Nothing here runs a real engine. Every fake is a ``#!/bin/sh`` wrapper that ``exec``s
``sys.executable -I -S`` on a body the test writes into ``tmp_path`` (R17). Timeouts are sub-second.
Death of a grandchild is proven by pipe EOF (a FIFO whose write end the grandchild holds), never by
probing a PID.
"""

from __future__ import annotations

import _thread
import json
import math
import os
import select
import threading
import time
from pathlib import Path

import _fake_engines as fe
import _validator_fixtures as fx
import pytest

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.core.io_xyz import write_xyz
from eta_chemkit.logging import CalculationRecord, append_jsonl, read_jsonl
from eta_chemkit.runners import TASKS, RunnerContract
from eta_chemkit.runners import contract as contract_module
from eta_chemkit.runners._units import (
    BOHR_ANGSTROM,
    HARTREE_EV,
    ev_per_angstrom_to_hartree_per_bohr,
)
from eta_chemkit.validators import diff_topology, preflight

WATER = fx.to_asset(fx.h2o())
ETHANE = fx.ethane_geometry()
CLASH = fx.to_asset(fx.h_h_clash(0.3))
FAST = 0.5  # every kill-path timeout, in seconds


# ---- helpers ---------------------------------------------------------------------------------


def _round_trips(record: CalculationRecord, tmp_path: Path) -> None:
    """Every record these tests produce survives append_jsonl and read_jsonl."""
    log = tmp_path / f"log-{record.run_id}.jsonl"
    append_jsonl(record, log)
    (back,) = read_jsonl(log)
    assert back == record


def _engine(tmp_path: Path, body: str, name: str = "fake", **kw) -> fe.FakeEngine:
    exe = fe.make_fake(tmp_path / "bin", name, body)
    return fe.FakeEngine(executable=exe, **kw)


def _run(tmp_path: Path, outcome, task="energy", asset=WATER, **opts):
    """Run one fake. ``outcome`` is a dict for ``fake_body``'s outcome, or a full body string."""
    body = outcome if isinstance(outcome, str) else fe.fake_body(outcome, **opts.pop("body", {}))
    engine = _engine(tmp_path, body, **opts)
    record = engine.run(asset, task)
    _round_trips(record, tmp_path)
    return record


def _codes(record, severity="ERROR"):
    return [p.error_code for p in record.errors if p.severity == severity]


class Fifo:
    """The read end of a FIFO. A grandchild holding the write end is alive until EOF arrives."""

    def __init__(self, path: Path) -> None:
        os.mkfifo(path)
        self.path = path
        self.fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)

    def eof_within(self, seconds: float = 5.0) -> bool:
        deadline = time.monotonic() + seconds
        while True:
            try:
                if os.read(self.fd, 64) == b"":
                    return True
            except BlockingIOError:
                pass
            if time.monotonic() >= deadline:
                return False
            select.select([self.fd], [], [], 0.05)

    def close(self) -> None:
        os.close(self.fd)


@pytest.fixture
def fifo(tmp_path):
    f = Fifo(tmp_path / "pipe")
    yield f
    f.close()


def _grandchild_pre(fifo: Fifo, marker: Path, *, ignore_term: bool = False) -> str:
    """Fake code: hold the FIFO's write end in a forked grandchild of the same group."""
    return "\n".join(
        [
            "signal.signal(signal.SIGTERM, signal.SIG_IGN)" if ignore_term else "",
            f"_w = os.open({str(fifo.path)!r}, os.O_WRONLY)",
            "if os.fork() == 0:",
            f"    open({str(marker)!r}, 'w').write('up')",
            "    time.sleep(60)",
            "    os._exit(0)",
            f"while not os.path.exists({str(marker)!r}):",
            "    time.sleep(0.01)",
        ]
    )


SLEEP = "time.sleep(60)"


def _nothing_left(root: Path) -> bool:
    return not any(root.iterdir())


# ---- units -----------------------------------------------------------------------------------


def test_units_are_codata_2022_and_convert_a_force():
    assert HARTREE_EV == 27.211386245981
    assert BOHR_ANGSTROM == 0.529177210544
    assert ev_per_angstrom_to_hartree_per_bohr(1.0) == pytest.approx(BOHR_ANGSTROM / HARTREE_EV)
    assert TASKS == ("energy", "gradient", "opt", "hess")


def test_the_contract_is_exported_from_the_runners_package():
    import eta_chemkit.runners as runners

    assert runners.RunnerContract is RunnerContract
    assert runners.__all__ == [
        "PyscfRunner",
        "RunnerContract",
        "TASKS",
        "XtbRunner",
    ]  # slices 03, 04 add runners


# ---- R15: caller faults raise INVALID_RUNNER_INPUT -------------------------------------------


def _assert_invalid(call):
    with pytest.raises(ChemKitError) as info:
        call()
    assert info.value.payload.error_code == ErrorCode.INVALID_RUNNER_INPUT.value


@pytest.mark.parametrize(
    "kw",
    [
        {"timeout_s": 0},
        {"timeout_s": -1.0},
        {"timeout_s": math.nan},
        {"timeout_s": math.inf},
        {"timeout_s": True},
        {"timeout_s": "5"},
        {"keep_scratch": "yes"},
        {"keep_scratch": 1},
        {"scratch_root": ""},
        {"scratch_root": 5},
        {"threads": 0},
        {"threads": True},
        {"threads": 1.5},
        {"preflight": "nope"},
        {"preflight": 3},
        {"preflight_active_bonds": "ab"},
        {"preflight_active_bonds": [(1,)]},
        {"preflight_active_bonds": [(1, True)]},
        {"preflight_active_bonds": [(1, 2.0)]},
        {"diff_budget": 0},
        {"diff_budget": True},
        {"diff_budget": 2.5},
    ],
)
def test_constructor_arguments_raise_invalid_runner_input(kw):
    _assert_invalid(lambda: fe.FakeEngine(**kw))


def test_constructor_accepts_the_documented_defaults_and_ints_as_timeouts():
    fe.FakeEngine()
    fe.FakeEngine(timeout_s=5, preflight=None, preflight_active_bonds=[[0, 1]])


def test_run_arguments_raise_before_anything_starts(tmp_path):
    marker = tmp_path / "started"
    body = f"open({str(marker)!r}, 'w').write('x')\n" + fe.fake_body({"success": True})
    engine = _engine(tmp_path, body)
    for call in (
        lambda: engine.run("water", "energy"),
        lambda: engine.run(WATER, "frequencies"),
        lambda: engine.run(WATER, 3),
        lambda: engine.run(WATER, "energy", run_id="has space"),
        lambda: engine.run(WATER, "energy", run_id=""),
        lambda: engine.run(WATER, "energy", run_id="x" * 65),
        lambda: engine.run(WATER, "energy", run_id=5),
    ):
        _assert_invalid(call)
    assert not marker.exists()


def test_a_task_the_engine_does_not_support_raises(tmp_path):
    class EnergyOnly(fe.FakeEngine):
        _supported_tasks = ("energy",)

    engine = EnergyOnly(executable=tmp_path / "absent")
    _assert_invalid(lambda: engine.run(WATER, "opt"))


def test_run_id_is_kept_or_generated():
    given = fe.FakeEngine(executable="/absent/engine").run(WATER, "energy", run_id="My_run-1.a")
    assert given.run_id == "My_run-1.a"
    auto = fe.FakeEngine(executable="/absent/engine").run(WATER, "energy")
    assert len(auto.run_id) == 32 and all(c in "0123456789abcdef" for c in auto.run_id)


# ---- US3, R6, R7: locating the engine ---------------------------------------------------------


def test_an_absent_engine_is_a_record_and_starts_no_process(tmp_path, monkeypatch):
    marker = tmp_path / "started"
    decoy = f"open({str(marker)!r}, 'w').write('x')\n" + fe.fake_body({"success": True})
    fe.make_fake(tmp_path / "pathdir", "xtb", decoy)  # would run if anything searched PATH
    monkeypatch.setenv("PATH", str(tmp_path / "pathdir"))
    monkeypatch.delenv(fe.ENV_VAR, raising=False)
    record = fe.FakeEngine(executable=tmp_path / "does-not-exist").run(WATER, "energy")
    _round_trips(record, tmp_path)
    assert record.status == "MISSING_OPTIONAL_BACKEND"
    assert [p.error_code for p in record.errors] == ["MISSING_OPTIONAL_BACKEND"]
    (payload,) = record.errors
    assert payload.severity == "ERROR"
    assert "xtb" in payload.message
    assert "executable" in payload.suggested_fix and fe.ENV_VAR in payload.suggested_fix
    assert record.executable_path is None and record.command == ()
    assert record.wall_time_s == 0.0 and record.exit_code is None
    assert record.settings["location_source"] == "argument"
    assert not marker.exists()


def _named_fake(tmp_path, directory, name, label):
    return fe.make_fake(
        tmp_path / directory,
        name,
        fe.fake_body(fe.converged(WATER, "energy"), probe=f"fake-engine {label}"),
    )


def test_r6_precedence_argument_then_env_then_path(tmp_path, monkeypatch):
    arg = _named_fake(tmp_path, "a", "fake", "ARG")
    env = _named_fake(tmp_path, "b", "fake", "ENV")
    _named_fake(tmp_path, "c", "xtb", "PATH")
    monkeypatch.setenv("PATH", str(tmp_path / "c"))
    monkeypatch.setenv(fe.ENV_VAR, str(env))
    first = fe.FakeEngine(executable=arg).run(WATER, "energy")
    assert (first.engine_version, first.settings["location_source"]) == ("ARG", "argument")
    second = fe.FakeEngine().run(WATER, "energy")
    assert (second.engine_version, second.settings["location_source"]) == ("ENV", "env")
    monkeypatch.delenv(fe.ENV_VAR)
    third = fe.FakeEngine().run(WATER, "energy")
    assert (third.engine_version, third.settings["location_source"]) == ("PATH", "path")
    for record in (first, second, third):
        assert record.status == "CONVERGED"
        assert os.path.isabs(record.executable_path)
        assert record.command[0] == record.executable_path
        _round_trips(record, tmp_path)


def test_nothing_anywhere_is_missing_with_source_path(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    monkeypatch.delenv(fe.ENV_VAR, raising=False)
    record = fe.FakeEngine().run(WATER, "energy")
    assert record.status == "MISSING_OPTIONAL_BACKEND"
    assert record.settings["location_source"] == "path"
    assert "PATH" in record.errors[0].suggested_fix


def test_an_env_value_that_is_not_an_executable_is_missing(tmp_path, monkeypatch):
    plain = tmp_path / "plain.txt"
    plain.write_text("not executable")
    monkeypatch.setenv(fe.ENV_VAR, str(plain))
    record = fe.FakeEngine().run(WATER, "energy")
    assert record.status == "MISSING_OPTIONAL_BACKEND"
    assert record.settings["location_source"] == "env"
    assert (
        fe.FakeEngine(executable=tmp_path).run(WATER, "energy").status == "MISSING_OPTIONAL_BACKEND"
    )


def test_an_empty_argument_or_env_value_is_a_caller_fault(monkeypatch):
    _assert_invalid(lambda: fe.FakeEngine(executable="").run(WATER, "energy"))
    monkeypatch.setenv(fe.ENV_VAR, "")
    _assert_invalid(lambda: fe.FakeEngine().run(WATER, "energy"))


def test_r7_a_relative_executable_runs_from_another_cwd(tmp_path, monkeypatch):
    _named_fake(tmp_path, "tools", "fake", "REL")
    monkeypatch.chdir(tmp_path)
    record = fe.FakeEngine(executable="tools/fake").run(WATER, "energy")
    assert record.status == "CONVERGED" and record.engine_version == "REL"
    assert record.executable_path == str(tmp_path / "tools" / "fake")
    assert os.path.isabs(record.command[0])


def test_r7_an_empty_or_dot_path_entry_never_finds_the_cwd(tmp_path, monkeypatch):
    _named_fake(tmp_path, ".", "xtb", "CWD")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv(fe.ENV_VAR, raising=False)
    for value in (os.pathsep + str(tmp_path / "nowhere"), ".", ""):
        monkeypatch.setenv("PATH", value)
        record = fe.FakeEngine().run(WATER, "energy")
        assert record.status == "MISSING_OPTIONAL_BACKEND", value


def test_a_python_style_location_never_searches_path(tmp_path, monkeypatch):
    class PythonStyle(fe.FakeEngine):
        def _locate(self):
            return self._locate_executable(
                self._executable, env_var="ETA_CHEMKIT_FAKE_PYTHON", argument_name="python"
            )

    monkeypatch.delenv("ETA_CHEMKIT_FAKE_PYTHON", raising=False)
    record = PythonStyle().run(WATER, "energy")
    assert record.status == "MISSING_OPTIONAL_BACKEND"
    _assert_invalid(lambda: PythonStyle(executable="python3").run(WATER, "energy"))


# ---- R11, US7: the pre-flight gate -------------------------------------------------------------


def test_a_failed_preflight_starts_no_process_and_carries_the_report(tmp_path):
    marker = tmp_path / "started"
    body = f"open({str(marker)!r}, 'w').write('x')\n" + fe.fake_body(fe.converged(CLASH, "energy"))
    record = _engine(tmp_path, body).run(CLASH, "energy")
    _round_trips(record, tmp_path)
    assert record.status == "PREFLIGHT_FAILED"
    report = preflight(CLASH, "organic")
    assert tuple(p for p in record.errors if p.severity == "ERROR") == report.errors
    assert "NUCLEAR_CLASH" in _codes(record)
    assert record.preflight_profile == "organic"
    assert record.command == () and record.executable_path is None and record.exit_code is None
    assert not marker.exists()  # not even the probe ran


def test_preflight_warnings_are_copied_into_a_passing_run(tmp_path):
    asset = fx.to_asset(fx.nh4_plus())
    report = preflight(asset, "organic")
    assert report.passed and report.warnings
    record = _run(tmp_path, fe.converged(asset, "energy"), asset=asset)
    assert record.status == "CONVERGED"
    assert tuple(p for p in record.errors) == report.warnings
    assert all(p.severity == "WARNING" for p in record.errors)


def test_preflight_none_skips_the_check(tmp_path):
    record = _run(tmp_path, fe.converged(CLASH, "energy"), asset=CLASH, preflight=None)
    assert record.status == "CONVERGED"
    assert record.preflight_profile is None and record.errors == ()


def test_an_unknown_profile_raises():
    _assert_invalid(lambda: fe.FakeEngine(preflight="ab-initio"))


def test_ts_guess_uses_the_active_bonds(tmp_path):
    asset = fx.to_asset(fx.sn2_ts())
    record = _run(
        tmp_path,
        fe.converged(asset, "energy"),
        asset=asset,
        preflight="ts_guess",
        preflight_active_bonds=[(0, 4), (0, 5)],
    )
    assert record.status == "CONVERGED" and record.preflight_profile == "ts_guess"
    # preflight's own caller fault passes through unchanged
    with pytest.raises(ChemKitError) as info:
        _engine(tmp_path, fe.fake_body({}), preflight="ts_guess").run(asset, "energy")
    assert info.value.payload.error_code == ErrorCode.INVALID_VALIDATION_INPUT.value


# ---- the probe (R8, R9) ------------------------------------------------------------------------


def test_a_failing_probe_is_missing_and_the_engine_never_starts(tmp_path):
    marker = tmp_path / "started"
    body = (
        "import sys\n"
        "if '--version' in sys.argv:\n    print('broken'); sys.exit(7)\n"
        f"open({str(marker)!r}, 'w').write('x')\n"
    )
    record = _run(tmp_path, body)
    assert record.status == "MISSING_OPTIONAL_BACKEND"
    assert "7" in record.errors[0].message
    assert record.command[-1] == "--version" and record.exit_code == 7
    assert not marker.exists()


def test_a_probe_that_does_not_finish_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(contract_module, "PROBE_TIMEOUT_S", FAST)
    body = "import sys, time\nif '--version' in sys.argv:\n    time.sleep(60)\n"
    root = tmp_path / "s"
    root.mkdir()
    start = time.monotonic()
    record = _run(tmp_path, body, scratch_root=root)
    assert time.monotonic() - start < 10
    assert record.status == "MISSING_OPTIONAL_BACKEND"
    assert "did not finish" in record.errors[0].message
    assert _nothing_left(root)


def test_a_probe_gap_hook_reports_a_missing_optimiser_before_the_engine_starts(tmp_path):
    marker = tmp_path / "started"

    class NeedsOptimiser(fe.FakeEngine):
        def _probe_gap(self, task, extra):
            return "the optimiser is not installed" if task == "opt" else None

    body = f"open({str(marker)!r}, 'w').write('x')\n"
    exe = fe.make_fake(tmp_path / "bin", "fake", "import sys\nprint('fake-engine 1')\n")
    record = NeedsOptimiser(executable=exe).run(WATER, "opt")
    assert record.status == "MISSING_OPTIONAL_BACKEND"
    assert record.errors[0].message == "the optimiser is not installed"
    assert body and not marker.exists()


def test_an_unreadable_version_is_a_warning_not_a_failure(tmp_path):
    record = _run(tmp_path, fe.fake_body(fe.converged(WATER, "energy"), probe="fake-engine"))
    assert record.status == "CONVERGED" and record.engine_version is None
    assert _codes(record, "WARNING") == ["ENGINE_OUTPUT_UNPARSEABLE"]


def test_probe_extras_join_the_settings(tmp_path):
    class Extra(fe.FakeEngine):
        def _read_probe(self, exit_code, stdout):
            return True, "9.9", {"helper_version": "0.1", "helper_ok": True}

    exe = fe.make_fake(tmp_path / "bin", "fake", fe.fake_body(fe.converged(WATER, "energy")))
    record = Extra(executable=exe).run(WATER, "energy")
    assert record.engine_version == "9.9"
    assert record.settings["helper_version"] == "0.1" and record.settings["helper_ok"] is True


def test_r8_the_child_environment_in_the_probe_and_the_engine(tmp_path):
    names = ("CUDA_VISIBLE_DEVICES", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")
    tmp_names = ("TMPDIR", "TMP", "TEMP", "PYSCF_TMPDIR")
    dump = (
        "for _k in " + repr(names + tmp_names + ("EXTRA_SWITCH",)) + ":\n"
        "    sys.stderr.write(_k + '=' + os.environ.get(_k, '<unset>') + '\\n')\n"
    )
    probe_dump = (
        "import os, sys\n"
        "if '--version' in sys.argv:\n"
        "    print('fake-engine 1'); sys.stdout.flush()\n"
        + "".join("    " + line + "\n" for line in dump.splitlines())
        + "    sys.exit(3)\n"
    )
    probe_record = _run(tmp_path, probe_dump, threads=3, env={"EXTRA_SWITCH": "1"})
    assert probe_record.status == "MISSING_OPTIONAL_BACKEND"
    run_record = _run(
        tmp_path,
        fe.fake_body(fe.converged(WATER, "energy"), pre=dump),
        threads=3,
        env={"EXTRA_SWITCH": "1"},
    )
    assert run_record.status == "CONVERGED"
    for tail in (probe_record.stderr_tail, run_record.stderr_tail):
        lines = dict(line.split("=", 1) for line in tail.splitlines() if "=" in line)
        assert lines["CUDA_VISIBLE_DEVICES"] == ""
        assert {lines[n] for n in names[1:]} == {"3"}
        assert {lines[n] for n in tmp_names} == {"<scratch>/tmp"}
        assert lines["EXTRA_SWITCH"] == "1"


# ---- the record's own fields and settings -------------------------------------------------------


def test_a_converged_energy_record_is_complete(tmp_path):
    before = time.time()
    record = _run(
        tmp_path,
        fe.converged(WATER, "energy"),
        typed={"gfn": 2, "thresh": 10.0},
        threads=2,
        timeout_s=30,
        diff_budget=77,
        body={"stdout": "hello\n"},
    )
    assert record.status == "CONVERGED" and record.errors == ()
    assert record.engine == "xtb" and record.engine_version == "1.2.3"
    assert record.task == "energy" and record.energy_hartree == -76.0
    assert record.max_grad is None and record.n_imag_freqs is None
    assert record.input_asset == WATER and record.output_asset is None
    assert record.topology_diff is None and record.exit_code == 0
    assert record.stdout_tail == "hello\n" and record.stderr_tail == ""
    assert record.scratch_dir is None and record.script_sha256 is None
    assert record.preflight_profile == "organic"
    assert record.command == (record.executable_path, "input.xyz", "--energy")
    assert record.wall_time_s >= 0
    settings = dict(record.settings)
    assert settings == {
        "gfn": 2,
        "thresh": 10.0,
        "threads": 2,
        "timeout_s": 30.0,
        "diff_budget": 77,
        "location_source": "argument",
    }
    assert type(settings["timeout_s"]) is float and type(settings["threads"]) is int
    import re

    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", record.started_at)
    assert (
        abs(
            time.mktime(time.strptime(record.started_at, "%Y-%m-%dT%H:%M:%SZ"))
            - time.timezone
            - before
        )
        < 5
    )
    from eta_chemkit import __version__

    assert record.chemkit_version == __version__


def test_no_fake_without_a_success_signal_is_converged(tmp_path):
    for task in TASKS:
        for outcome in (
            {"success": False},
            {"success": False, "energy_hartree": -1.0},
            {},
        ):
            record = _run(tmp_path, outcome, task=task)
            assert record.status != "CONVERGED", (task, outcome)
            assert record.status == "RUNTIME_ERROR"
            assert _codes(record) == ["ENGINE_OUTPUT_UNPARSEABLE"]


# ---- R3: the classification rows ----------------------------------------------------------------


def test_row_5_an_import_failure_is_a_missing_backend(tmp_path):
    record = _run(
        tmp_path, {"success": False, "failure": "IMPORT", "missing": "no module named engine"}
    )
    assert record.status == "MISSING_OPTIONAL_BACKEND"
    assert record.errors[0].message == "no module named engine"


@pytest.mark.parametrize("exit_code", [0, 1])
def test_row_6_an_scf_failure_wins_over_the_exit_code(tmp_path, exit_code):
    record = _run(
        tmp_path,
        {"success": False, "failure": "SCF"},
        task="gradient",
        body={"exit_code": exit_code},
    )
    assert record.status == "SCF_FAILED" and _codes(record) == ["SCF_FAILED"]
    assert record.exit_code == exit_code and record.energy_hartree is None


def test_row_7_max_steps_without_a_geometry(tmp_path):
    record = _run(tmp_path, {"success": False, "failure": "MAX_STEPS"}, task="opt")
    assert record.status == "MAX_STEPS" and _codes(record) == ["MAX_STEPS"]
    assert record.output_asset is None and record.topology_diff is None


def test_row_8_a_nonzero_exit_is_a_runtime_error(tmp_path):
    record = _run(tmp_path, {"success": True, "energy_hartree": -1.0}, body={"exit_code": 3})
    assert record.status == "RUNTIME_ERROR" and _codes(record) == ["RUNTIME_ERROR"]
    assert "3" in record.errors[0].message and record.exit_code == 3


def test_row_8_a_signal_death_is_a_runtime_error(tmp_path):
    body = fe.fake_body(None, post="os.kill(os.getpid(), signal.SIGKILL)")
    record = _run(tmp_path, body)
    assert record.status == "RUNTIME_ERROR" and _codes(record) == ["RUNTIME_ERROR"]
    assert record.exit_code == -9


def test_row_9_exit_zero_without_the_signal_names_what_is_missing(tmp_path):
    record = _run(tmp_path, {"success": False, "missing": "out.log: normal termination line"})
    assert record.status == "RUNTIME_ERROR" and _codes(record) == ["ENGINE_OUTPUT_UNPARSEABLE"]
    assert "out.log: normal termination line" in record.errors[0].message
    record = _run(tmp_path, None)  # no outcome file at all
    assert "outcome.json" in record.errors[0].message


def test_row_9_a_required_value_missing_or_malformed(tmp_path):
    bad = [
        ("energy", {"success": True}),
        ("energy", {"success": True, "energy_hartree": None, "missing": "energy line"}),
        ("gradient", {"success": True, "energy_hartree": -1.0}),
        ("gradient", {"success": True, "energy_hartree": -1.0, "gradient": [[0, 0, 0]]}),
        (
            "gradient",
            {"success": True, "energy_hartree": -1.0, "gradient": [[0, 0, 0]] * 2 + [[0, 0]]},
        ),
        (
            "gradient",
            {"success": True, "energy_hartree": -1.0, "gradient": [[0, 0, 0]] * 2 + [[0, 0, "x"]]},
        ),
        ("hess", {"success": True, "energy_hartree": -1.0}),
        ("hess", {"success": True, "energy_hartree": -1.0, "frequencies_cm1": []}),
        ("opt", {"success": True, "energy_hartree": -1.0}),
        ("opt", {"success": True, "energy_hartree": -1.0, "output_xyz": "absent.xyz"}),
        ("opt", {"success": True, "energy_hartree": -1.0, "output_xyz": "../escape.xyz"}),
    ]
    for task, outcome in bad:
        record = _run(tmp_path, outcome, task=task)
        assert record.status == "RUNTIME_ERROR", (task, outcome)
        assert _codes(record) == ["ENGINE_OUTPUT_UNPARSEABLE"], (task, outcome)


@pytest.mark.parametrize("value", ["nan", "inf"])
def test_row_9_a_non_finite_value_is_never_converged(tmp_path, value):
    body = fe.fake_body(
        None,
        pre="",
        post=(
            "open('outcome.json', 'w').write("
            f'\'{{"success": true, "energy_hartree": {("NaN" if value == "nan" else "Infinity")}}}\')'
        ),
    )
    record = _run(tmp_path, body)
    assert record.status == "RUNTIME_ERROR" and _codes(record) == ["ENGINE_OUTPUT_UNPARSEABLE"]


def test_row_9_an_unparseable_outcome_never_escapes_as_an_exception(tmp_path):
    body = fe.fake_body(None, post="open('outcome.json', 'w').write('{not json')")
    record = _run(tmp_path, body)
    assert record.status == "RUNTIME_ERROR" and _codes(record) == ["ENGINE_OUTPUT_UNPARSEABLE"]


def test_row_10_converged_per_task(tmp_path):
    energy = _run(tmp_path, fe.converged(WATER, "energy"))
    assert (energy.status, energy.energy_hartree, energy.max_grad) == ("CONVERGED", -76.0, None)
    grad = _run(tmp_path, fe.converged(WATER, "gradient"), task="gradient")
    assert grad.status == "CONVERGED"
    assert grad.max_grad == pytest.approx(0.03)  # the largest row norm, hartree/bohr
    hess = _run(tmp_path, fe.converged(WATER, "hess"), task="hess")
    assert hess.status == "CONVERGED" and hess.n_imag_freqs == 0 and hess.max_grad is None
    # -5 cm-1 sits inside the default band, so a near-zero mode is never counted (R12)
    imaginary = _run(
        tmp_path,
        fe.converged(WATER, "hess", frequencies_cm1=[-800.0, -3.0, 0.0, 1500.0]),
        task="hess",
    )
    assert imaginary.n_imag_freqs == 1


def test_r12_the_imaginary_threshold_comes_from_the_typed_settings(tmp_path):
    outcome = fe.converged(WATER, "hess", frequencies_cm1=[-50.0, -9.0, -10.0, 0.0, 400.0])
    assert (
        _run(tmp_path, outcome, task="hess").n_imag_freqs == 1
    )  # default 10.0: only -50 is below -10
    loose = _run(tmp_path, outcome, task="hess", typed={"imag_threshold_cm1": 5.0})
    assert loose.n_imag_freqs == 3 and loose.settings["imag_threshold_cm1"] == 5.0
    assert (
        _run(tmp_path, outcome, task="hess", typed={"imag_threshold_cm1": 100.0}).n_imag_freqs == 0
    )


def test_a_transient_failure_line_followed_by_final_success_is_converged(tmp_path):
    record = _run(
        tmp_path,
        fe.converged(WATER, "energy"),
        body={"stdout": "SCF not converged at step 3\nSCF converged at step 9\n"},
    )
    assert record.status == "CONVERGED" and record.errors == ()


# ---- US4 and R4: the process group ---------------------------------------------------------------


def test_a_timeout_is_a_record_with_a_timeout_payload(tmp_path):
    s = tmp_path / "s"
    s.mkdir()
    record = _run(
        tmp_path,
        fe.fake_body(fe.converged(WATER, "energy"), pre=SLEEP),
        timeout_s=FAST,
        scratch_root=s,
    )
    assert record.status == "TIMEOUT" and _codes(record) == ["TIMEOUT"]
    assert record.errors[0].measured_value == FAST
    assert FAST <= record.wall_time_s < 5
    assert record.energy_hartree is None and record.scratch_dir is None
    assert _nothing_left(s)


@pytest.mark.parametrize("keep", [False, True])
def test_timeout_leaves_the_grandchild_dead_and_scratch_per_keep_scratch(tmp_path, fifo, keep):
    marker = tmp_path / "up"
    root = tmp_path / "scratch"
    root.mkdir()
    pre = _grandchild_pre(fifo, marker) + "\n" + SLEEP
    record = _run(
        tmp_path,
        fe.fake_body(fe.converged(WATER, "energy"), pre=pre),
        timeout_s=FAST,
        scratch_root=root,
        keep_scratch=keep,
    )
    assert record.status == "TIMEOUT"
    assert marker.exists()  # the grandchild really ran
    assert fifo.eof_within(5.0)
    left = list(root.iterdir())
    if keep:
        assert len(left) == 1 and record.scratch_dir == str(left[0])
        assert left[0].name.startswith("chemkit-xtb-")
    else:
        assert left == [] and record.scratch_dir is None


def test_a_group_that_ignores_sigterm_is_killed_after_the_grace(tmp_path, fifo):
    marker = tmp_path / "up"
    root = tmp_path / "scratch"
    root.mkdir()
    pre = _grandchild_pre(fifo, marker, ignore_term=True) + "\n" + SLEEP
    start = time.monotonic()
    record = _run(tmp_path, fe.fake_body(None, pre=pre), timeout_s=FAST, scratch_root=root)
    assert record.status == "TIMEOUT"
    assert 2.0 <= time.monotonic() - start < 9  # the 2 s grace, then SIGKILL
    assert fifo.eof_within(5.0) and _nothing_left(root)


def test_a_keyboard_interrupt_propagates_after_cleanup(tmp_path, fifo):
    marker = tmp_path / "up"
    root = tmp_path / "scratch"
    root.mkdir()
    pre = _grandchild_pre(fifo, marker) + "\n" + SLEEP
    engine = _engine(tmp_path, fe.fake_body(None, pre=pre), timeout_s=30, scratch_root=root)
    timer = threading.Timer(1.0, _thread.interrupt_main)
    timer.start()
    try:
        with pytest.raises(KeyboardInterrupt):
            engine.run(WATER, "energy")
    finally:
        timer.cancel()
    assert marker.exists() and fifo.eof_within(5.0) and _nothing_left(root)


def test_an_exception_raised_while_waiting_propagates_after_cleanup(tmp_path, fifo):
    marker = tmp_path / "up"
    root = tmp_path / "scratch"
    root.mkdir()

    class Exploding(fe.FakeEngine):
        def _wait_for_exit(self, proc, timeout_s):
            deadline = time.monotonic() + 5
            while not marker.exists() and time.monotonic() < deadline:
                time.sleep(0.01)
            raise RuntimeError("injected into the wait")

    exe = fe.make_fake(
        tmp_path / "bin",
        "fake",
        fe.fake_body(None, pre=_grandchild_pre(fifo, marker) + "\n" + SLEEP),
    )
    with pytest.raises(RuntimeError, match="injected into the wait"):
        Exploding(executable=exe, timeout_s=30, scratch_root=root).run(WATER, "energy")
    assert fifo.eof_within(5.0) and _nothing_left(root)


def test_a_normal_exit_still_kills_a_daemonised_grandchild(tmp_path, fifo):
    marker = tmp_path / "up"
    root = tmp_path / "scratch"
    root.mkdir()
    pre = _grandchild_pre(fifo, marker)  # the leader waits for the grandchild, then exits
    record = _run(tmp_path, fe.fake_body(fe.converged(WATER, "energy"), pre=pre), scratch_root=root)
    assert record.status == "CONVERGED" and marker.exists()
    assert fifo.eof_within(5.0) and _nothing_left(root)


def test_a_probe_leaves_no_grandchild_either(tmp_path, fifo):
    marker = tmp_path / "up"
    root = tmp_path / "scratch"
    root.mkdir()
    body = (
        "import os, signal, sys, time\n"
        "if '--version' in sys.argv:\n"
        + "".join("    " + line + "\n" for line in _grandchild_pre(fifo, marker).splitlines())
        + "    print('fake-engine 1'); sys.exit(0)\n"
        + fe.fake_body(fe.converged(WATER, "energy"))
    )
    record = _run(tmp_path, body, scratch_root=root)
    assert record.status == "CONVERGED" and marker.exists()
    assert fifo.eof_within(5.0) and _nothing_left(root)


def test_scratch_that_cannot_be_removed_is_a_warning_and_the_status_stands(tmp_path):
    if os.geteuid() == 0:
        pytest.skip("permissions do not bind root")
    root = tmp_path / "scratch"
    root.mkdir()
    post = "os.mkdir('locked'); open('locked/f', 'w').close(); os.chmod('locked', 0o500)"
    try:
        record = _run(
            tmp_path, fe.fake_body(fe.converged(WATER, "energy"), post=post), scratch_root=root
        )
        assert record.status == "CONVERGED"
        assert _codes(record) == [] and _codes(record, "WARNING") == ["IO_ERROR"]
        assert "scratch" in record.errors[0].message
        left = list(root.iterdir())
        assert len(left) == 1 and record.scratch_dir == str(left[0])
        assert str(left[0]) not in record.errors[0].message
    finally:
        for locked in root.glob("*/locked"):
            locked.chmod(0o700)


@pytest.mark.parametrize("keep", [False, True])
def test_a_group_that_will_not_die_keeps_scratch_and_warns(tmp_path, monkeypatch, keep):
    real_kill = contract_module._kill_group
    calls = []

    def stubborn(proc, pgid):  # the probe's group dies normally; the engine's never answers
        calls.append(pgid)
        if len(calls) == 1:
            return real_kill(proc, pgid)
        real_kill(proc, pgid)
        return False

    monkeypatch.setattr(contract_module, "_kill_group", stubborn)
    root = tmp_path / "scratch"
    root.mkdir()
    record = _run(tmp_path, fe.converged(WATER, "energy"), scratch_root=root, keep_scratch=keep)
    assert record.status == "CONVERGED" and _codes(record, "WARNING") == ["IO_ERROR"]
    assert "process group" in record.errors[0].message
    (kept,) = list(root.iterdir())
    assert record.scratch_dir == str(kept)


@pytest.mark.parametrize("bad", ["false", "true", 1, 0, None, [], {}])
def test_only_a_real_true_is_a_success_signal(tmp_path, bad):
    record = _run(tmp_path, {"success": bad, "energy_hartree": -76.0})
    assert record.status == "RUNTIME_ERROR" and _codes(record) == ["ENGINE_OUTPUT_UNPARSEABLE"]


def _unreaped(monkeypatch, *, on_call):
    """Make the n-th supervised process (1 probe, 2 engine) leave its leader unreaped."""
    real_wait = contract_module.RunnerContract._wait_for_exit
    real_kill = contract_module._kill_group
    state = {"n": 0}

    def wait(self, proc, timeout_s):
        state["n"] += 1
        if state["n"] != on_call:
            return real_wait(self, proc, timeout_s)
        time.sleep(0.4)  # the fake has exited; nobody polls it, so it stays a zombie
        return False

    def kill(proc, pgid):
        if state["n"] != on_call:
            return real_kill(proc, pgid)
        try:
            os.killpg(pgid, 9)
        except ProcessLookupError:
            pass
        return True  # group confirmed gone, leader never reaped: returncode stays None

    monkeypatch.setattr(contract_module.RunnerContract, "_wait_for_exit", wait)
    monkeypatch.setattr(contract_module, "_kill_group", kill)


def test_an_unreaped_engine_leader_is_a_runtime_error_never_exit_zero(tmp_path, monkeypatch):
    _unreaped(monkeypatch, on_call=2)
    record = _run(tmp_path, fe.converged(WATER, "energy"))
    assert record.status == "RUNTIME_ERROR" and _codes(record) == ["RUNTIME_ERROR"]
    assert record.exit_code is None and "exit status" in record.errors[0].message


def test_an_unreaped_probe_leader_is_never_read_as_exit_zero(tmp_path, monkeypatch):
    _unreaped(monkeypatch, on_call=1)
    record = _run(tmp_path, fe.converged(WATER, "energy"))
    assert record.status == "MISSING_OPTIONAL_BACKEND"
    assert "exit status" in record.errors[0].message


def test_an_interrupt_right_after_popen_still_kills_the_group(tmp_path, fifo, monkeypatch):
    """The window between Popen returning and the wait: the kill sits in the same try."""
    marker = tmp_path / "up"
    root = tmp_path / "scratch"
    root.mkdir()
    real_job = contract_module._Job
    seen = {"engine": 0}

    class Interrupting(real_job):
        @property
        def pgid(self):
            return self._pgid

        @pgid.setter
        def pgid(self, value):
            self._pgid = value
            if value is not None:
                seen["engine"] += 1
                if seen["engine"] == 2:  # the probe is the first supervised process
                    deadline = time.monotonic() + 5
                    while not marker.exists() and time.monotonic() < deadline:
                        time.sleep(0.01)
                    raise KeyboardInterrupt

    monkeypatch.setattr(contract_module, "_Job", Interrupting)
    exe = fe.make_fake(
        tmp_path / "bin",
        "fake",
        fe.fake_body(None, pre=_grandchild_pre(fifo, marker) + "\n" + SLEEP),
    )
    with pytest.raises(KeyboardInterrupt):
        fe.FakeEngine(executable=exe, timeout_s=30, scratch_root=root).run(WATER, "energy")
    assert marker.exists() and fifo.eof_within(5.0) and _nothing_left(root)


# ---- US6, R19, R21: the optimised geometry and the topology diff -----------------------------------


def _moved_ethane() -> ChemicalAsset:
    return fx.ethane_methyl_exchange()


def _opt_outcome(asset, output, **over):
    text = write_xyz(output)
    body = {
        "outcome": fe.converged(asset, "opt", output_xyz="opt.xyz", **over),
        "files": {"opt.xyz": text},
    }
    return body


def test_an_optimisation_carries_the_output_geometry_and_the_diff(tmp_path):
    after = _moved_ethane()
    spec = _opt_outcome(ETHANE, after)
    record = _run(
        tmp_path,
        fe.fake_body(spec["outcome"], files=spec["files"]),
        task="opt",
        asset=ETHANE,
        diff_budget=1,
    )
    assert record.status == "CONVERGED" and record.errors == ()
    out = record.output_asset
    assert out is not None
    assert tuple(out.symbols) == tuple(ETHANE.symbols) and out.bonds == ()
    assert (out.charge, out.multiplicity) == (ETHANE.charge, ETHANE.multiplicity)
    assert dict(out.provenance) == {
        "xyz_charge_source": "input",
        "xyz_multiplicity_source": "input",
    }
    assert "xyz_comment" not in out.provenance
    assert record.topology_diff == diff_topology(ETHANE, out, bonds="infer", search_budget=1)
    assert record.topology_diff.tier == "EQUIVALENT_RELABELED"


def test_the_output_keeps_the_inputs_charge_and_multiplicity(tmp_path):
    cation = fx.with_state(ETHANE, 1, 2)
    spec = _opt_outcome(cation, ETHANE)
    record = _run(
        tmp_path,
        fe.fake_body(spec["outcome"], files=spec["files"]),
        task="opt",
        asset=cation,
        preflight=None,
    )
    assert record.status == "CONVERGED"
    assert (record.output_asset.charge, record.output_asset.multiplicity) == (1, 2)


def test_an_unchanged_geometry_diffs_as_identical(tmp_path):
    spec = _opt_outcome(ETHANE, ETHANE)
    record = _run(
        tmp_path, fe.fake_body(spec["outcome"], files=spec["files"]), task="opt", asset=ETHANE
    )
    assert record.topology_diff.tier == "IDENTICAL_INDEXED"


def test_a_search_limit_in_the_diff_is_a_warning_and_the_status_stands(tmp_path, monkeypatch):
    def limited(*args, **kwargs):
        assert kwargs["search_budget"] == 1 and kwargs["bonds"] == "infer"
        raise ChemKitError(
            error_code=ErrorCode.TOPOLOGY_SEARCH_LIMIT,
            message="the search reached its budget",
            measured_value=1.0,
        )

    monkeypatch.setattr(contract_module, "diff_topology", limited)
    spec = _opt_outcome(ETHANE, _moved_ethane())
    record = _run(
        tmp_path,
        fe.fake_body(spec["outcome"], files=spec["files"]),
        task="opt",
        asset=ETHANE,
        diff_budget=1,
    )
    assert record.status == "CONVERGED" and record.topology_diff is None
    assert record.output_asset is not None
    assert _codes(record) == [] and _codes(record, "WARNING") == ["TOPOLOGY_SEARCH_LIMIT"]


def test_max_steps_with_a_last_geometry_carries_the_geometry_and_the_diff(tmp_path):
    after = _moved_ethane()
    outcome = {
        "success": False,
        "failure": "MAX_STEPS",
        "energy_hartree": -5.0,
        "output_xyz": "last.xyz",
    }
    record = _run(
        tmp_path,
        fe.fake_body(outcome, files={"last.xyz": write_xyz(after)}, exit_code=1),
        task="opt",
        asset=ETHANE,
    )
    assert record.status == "MAX_STEPS" and _codes(record) == ["MAX_STEPS"]
    assert record.energy_hartree == -5.0
    assert record.output_asset is not None
    assert record.topology_diff == diff_topology(ETHANE, record.output_asset, bonds="infer")


def test_max_steps_with_an_unusable_geometry_keeps_the_status(tmp_path):
    outcome = {"success": False, "failure": "MAX_STEPS", "output_xyz": "last.xyz"}
    record = _run(
        tmp_path,
        fe.fake_body(outcome, files={"last.xyz": "not an xyz file"}),
        task="opt",
        asset=ETHANE,
    )
    assert record.status == "MAX_STEPS" and record.output_asset is None
    assert _codes(record, "WARNING") == ["ENGINE_OUTPUT_UNPARSEABLE"]


def test_a_reordered_or_wrong_element_geometry_is_unparseable(tmp_path):
    other = fx.to_asset(fx.methanol())
    spec = _opt_outcome(ETHANE, other)
    record = _run(
        tmp_path, fe.fake_body(spec["outcome"], files=spec["files"]), task="opt", asset=ETHANE
    )
    assert record.status == "RUNTIME_ERROR" and _codes(record) == ["ENGINE_OUTPUT_UNPARSEABLE"]


# ---- US13, R10: nothing leaks --------------------------------------------------------------------


def test_the_scratch_path_never_reaches_a_record(tmp_path, monkeypatch):
    monkeypatch.setenv("CHEMKIT_SENTINEL_SECRET", "s3cret-value-1f9c")
    leak = (
        "sys.stderr.write('cwd=' + os.getcwd() + '\\n')\n"
        "sys.stderr.write('argv=' + repr(sys.argv) + '\\n')\n"
        "sys.stdout.write('tmp=' + os.environ['TMPDIR'] + '\\n')\n"
    )
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link"
    link.symlink_to(real)  # the scratch path as given differs from its realpath
    record = _run(
        tmp_path, fe.fake_body(fe.converged(WATER, "energy"), pre=leak), scratch_root=link
    )
    text = record.model_dump_json()
    assert record.status == "CONVERGED"
    assert "cwd=<scratch>" in record.stderr_tail and "<scratch>/tmp" in record.stdout_tail
    assert str(real) not in text and str(link) not in text and "chemkit-xtb-" not in text
    assert "s3cret-value-1f9c" not in text and "CHEMKIT_SENTINEL_SECRET" not in text
    assert all(str(real) not in part and str(link) not in part for part in record.command)


def test_a_scrubbed_message_and_a_kept_scratch(tmp_path):
    root = tmp_path / "scratch"
    root.mkdir()
    noisy = "sys.stderr.write('where ' + os.getcwd())"
    record = _run(
        tmp_path,
        fe.fake_body(None, pre=noisy, exit_code=2),
        scratch_root=root,
        keep_scratch=True,
    )
    (kept,) = list(root.iterdir())
    assert record.status == "RUNTIME_ERROR" and record.scratch_dir == str(kept)
    assert str(kept) not in record.model_dump_json().replace(json.dumps(str(kept))[1:-1], "", 1)
    assert "where <scratch>" in record.stderr_tail


def test_no_engine_run_puts_the_scratch_path_in_the_command(tmp_path):
    record = _run(tmp_path, fe.converged(WATER, "energy"))
    assert record.command[1:] == ("input.xyz", "--energy")


# ---- R14: tails and memory -------------------------------------------------------------------------


def test_a_huge_stream_gives_a_four_thousand_character_tail_and_a_bounded_read(
    tmp_path, monkeypatch
):
    read_sizes: list[int] = []
    real_open = open

    class Spy:
        def __init__(self, handle):
            self._handle = handle

        def read(self, *args):
            data = self._handle.read(*args)
            read_sizes.append(len(data))
            return data

        def __getattr__(self, name):
            return getattr(self._handle, name)

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return self._handle.__exit__(*exc)

    monkeypatch.setattr(
        contract_module, "open", lambda *a, **k: Spy(real_open(*a, **k)), raising=False
    )
    big = (
        "_chunk = ('0123456789' * 100 + '\\n') * 1\n"
        "for _ in range(5 * 1000):\n    sys.stdout.write(_chunk)\n"
        "sys.stdout.write('THE-END')\n"
    )
    record = _run(tmp_path, fe.fake_body(fe.converged(WATER, "energy"), pre=big))
    assert record.status == "CONVERGED"
    assert len(record.stdout_tail) == 4000 and record.stdout_tail.endswith("THE-END")
    assert read_sizes and max(read_sizes) <= 16_000


def test_tails_decode_bad_bytes_with_replacement(tmp_path):
    bad = "sys.stdout.buffer.write(b'ok \\xff\\xfe end'); sys.stdout.flush()"
    record = _run(tmp_path, fe.fake_body(fe.converged(WATER, "energy"), pre=bad))
    assert record.status == "CONVERGED" and record.stdout_tail.endswith("end")
    assert "\ufffd" in record.stdout_tail


# ---- engines that cannot start ------------------------------------------------------------------------


def test_a_spawn_failure_after_a_good_probe_is_a_runtime_error(tmp_path, monkeypatch):
    class Bad(fe.FakeEngine):
        def _argv(self, path, task):
            return [str(tmp_path / "no-such-binary")]

    exe = fe.make_fake(tmp_path / "bin", "fake", fe.fake_body(fe.converged(WATER, "energy")))
    root = tmp_path / "scratch"
    root.mkdir()
    record = Bad(executable=exe, scratch_root=root).run(WATER, "energy")
    assert record.status == "RUNTIME_ERROR" and _codes(record) == ["RUNTIME_ERROR"]
    assert "could not start" in record.errors[0].message and _nothing_left(root)


def test_the_contract_defines_every_hook_a_subclass_must_supply():
    base = RunnerContract()
    for call in (
        lambda: base._locate(),
        lambda: base._probe_argv("x"),
        lambda: base._read_probe(0, ""),
        lambda: base._write_job(Path("."), WATER, "energy"),
        lambda: base._argv("x", "energy"),
        lambda: base._parse(Path("."), "energy", 0, ""),
    ):
        with pytest.raises(NotImplementedError):
            call()


# ---- FrozenMap JSON keys (lead-authorised scope addition) ------------------------------------------


def _map_model():
    from eta_chemkit.core.frozen import FrozenMap, FrozenModel

    class Holder(FrozenModel):
        m: FrozenMap[int, int]

    return Holder


def test_frozen_map_int_keys_accept_canonical_decimal_strings_from_json():
    holder = _map_model()
    back = holder.model_validate_json('{"m": {"0": 5, "7": 1, "-3": 2, "10": 0}}')
    assert dict(back.m) == {0: 5, 7: 1, -3: 2, 10: 0}
    for bad in ("01", "+1", " 1", "1 ", "1.0", "1e2", "a", "-0", "-01", "", "\u0661"):
        with pytest.raises(ValueError):
            holder.model_validate_json(json.dumps({"m": {bad: 1}}))


def test_frozen_map_serialisation_and_python_input_are_unchanged():
    holder = _map_model()
    assert holder(m={2: 3, 0: 1}).model_dump_json() == '{"m":{"2":3,"0":1}}'
    assert holder.model_validate({"m": {1: 2}}).m[1] == 2
    for bad in ({"1": 2}, {1.0: 2}, {True: 2}):
        with pytest.raises(ValueError):
            holder.model_validate({"m": bad})


def _every_tier_diffs():
    unchanged = diff_topology(ETHANE, ETHANE)
    relabelled = diff_topology(ETHANE, _moved_ethane())
    changed = diff_topology(fx.methanol(), fx.methanol_stretched())
    return unchanged, relabelled, changed


def test_a_topology_diff_of_every_tier_round_trips_through_json():
    unchanged, relabelled, changed = _every_tier_diffs()
    assert [d.tier for d in (unchanged, relabelled, changed)] == [
        "IDENTICAL_INDEXED",
        "EQUIVALENT_RELABELED",
        "CHEMICALLY_CHANGED",
    ]
    assert unchanged.permutation_map is None and changed.permutation_map is None
    assert relabelled.permutation_map is not None
    for diff in (unchanged, relabelled, changed):
        back = type(diff).model_validate_json(diff.model_dump_json())
        assert back == diff and back.permutation_map == diff.permutation_map


def test_a_record_carrying_a_relabelled_diff_round_trips_through_jsonl(tmp_path):
    spec = _opt_outcome(ETHANE, _moved_ethane())
    record = _run(
        tmp_path, fe.fake_body(spec["outcome"], files=spec["files"]), task="opt", asset=ETHANE
    )
    assert record.topology_diff.permutation_map is not None
    log = tmp_path / "relabelled.jsonl"
    append_jsonl(record, log)
    (back,) = read_jsonl(log)
    assert back == record
    assert CalculationRecord.model_validate_json(record.model_dump_json()) == record
