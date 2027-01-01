"""OPR.0.5.0.3: XtbRunner, proven with fakes (no real xtb is installed or run).

Argv, charge and multiplicity mapping, the documented success and failure markers, fail-closed
classification, and the three tasks whose success signal xtb's documentation does not give.
"""

from __future__ import annotations

from pathlib import Path

import _fake_engines as fe
import _validator_fixtures as fx
import pytest

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.runners import XtbRunner
from eta_chemkit.runners.xtb_runner import OPT_LEVELS

WATER = fx.to_asset(fx.h2o())


def _xtb(tmp_path: Path, body: str, **kw) -> XtbRunner:
    return XtbRunner(executable=fe.make_fake(tmp_path / "bin", "xtb", body), **kw)


def _codes(record, severity="ERROR"):
    return [p.error_code for p in record.errors if p.severity == severity]


def _opt(tmp_path, case="converged", asset=WATER, **kw):
    body = fe.xtb_fake(asset, case, **kw.pop("fake", {}))
    return _xtb(tmp_path, body, **kw).run(asset, "opt")


def test_argv_and_converged_values(tmp_path):
    rec = _opt(tmp_path)
    exe = rec.executable_path
    assert rec.command == (exe, "input.xyz", "--gfn", "2", "--chrg", "0", "--uhf", "0", "--opt", "normal")
    assert rec.status == "CONVERGED"
    assert rec.engine == "xtb" and rec.engine_version == "6.0.0"
    assert rec.energy_hartree == pytest.approx(fe.XTB_ENERGY)
    assert rec.max_grad is None and rec.n_imag_freqs is None
    assert rec.output_asset is not None and rec.output_asset.symbols == WATER.symbols
    assert rec.output_asset.coords[0][0] == pytest.approx(WATER.coords[0][0] + 0.01)
    assert rec.settings["gfn"] == 2 and rec.settings["opt_level"] == "normal"
    assert rec.settings["location_source"] == "argument"


def test_charge_and_multiplicity_mapping(tmp_path):
    cation = ChemicalAsset.from_symbols(
        WATER.symbols, WATER.coords, charge=1, multiplicity=2
    )
    rec = _opt(tmp_path, asset=cation, gfn=1, opt_level="tight", preflight=None)
    assert rec.command[2:] == ("--gfn", "1", "--chrg", "1", "--uhf", "1", "--opt", "tight")
    assert rec.status == "CONVERGED"


def test_max_steps_from_final_line_and_from_file(tmp_path):
    for i, case in enumerate(("max_line", "max_file")):
        rec = _opt(tmp_path / str(i), case)
        assert rec.status == "MAX_STEPS"
        assert _codes(rec) == [ErrorCode.MAX_STEPS]
        assert rec.output_asset is None  # the docs name no last-geometry file


def test_transient_scf_warning_in_a_converged_run(tmp_path):
    rec = _opt(tmp_path, "transient")
    assert rec.status == "CONVERGED" and not _codes(rec)


@pytest.mark.parametrize("case", ["no_signal", "no_xyz", "no_energy", "bad_order"])
def test_exit_zero_without_signal_or_value_is_unparseable(tmp_path, case):
    rec = _opt(tmp_path, case)
    assert rec.status == "RUNTIME_ERROR"
    assert _codes(rec) == [ErrorCode.ENGINE_OUTPUT_UNPARSEABLE]


def test_malformed_last_energy_row_is_not_replaced_by_an_earlier_row(tmp_path):
    bad = fe.fake_body(
        None,
        stdout=fe.XTB_CONVERGED + "\n" + fe.xtb_energy_box() + "| TOTAL ENERGY  -9.9x Eh |\n",
        files={"xtbopt.xyz": fe.write_xyz(WATER)},
        probe=fe.XTB_BANNER,
    )
    rec = _xtb(tmp_path, bad).run(WATER, "opt")
    assert rec.status == "RUNTIME_ERROR"
    assert _codes(rec) == [ErrorCode.ENGINE_OUTPUT_UNPARSEABLE]
    assert rec.energy_hartree is None


def test_contradictory_final_state_is_unparseable(tmp_path):
    rec = _opt(tmp_path, "both")
    assert rec.status == "RUNTIME_ERROR"
    assert _codes(rec) == [ErrorCode.ENGINE_OUTPUT_UNPARSEABLE]


def test_nonzero_exit_without_evidence_is_runtime_error(tmp_path):
    rec = _opt(tmp_path, "no_signal", fake={"exit_code": 3})
    assert rec.status == "RUNTIME_ERROR" and _codes(rec) == [ErrorCode.RUNTIME_ERROR]


def test_nonzero_exit_with_success_line_is_not_converged(tmp_path):
    rec = _opt(tmp_path, "converged", fake={"exit_code": 1})
    assert rec.status == "RUNTIME_ERROR" and _codes(rec) == [ErrorCode.RUNTIME_ERROR]


@pytest.mark.parametrize("task", ["energy", "gradient", "hess"])
def test_tasks_without_a_documented_success_signal_raise(tmp_path, task):
    runner = _xtb(tmp_path, fe.xtb_fake(WATER))
    with pytest.raises(ChemKitError) as info:
        runner.run(WATER, task)
    assert info.value.payload.error_code == ErrorCode.INVALID_RUNNER_INPUT
    assert "documentation" in info.value.payload.message


def test_unknown_task_and_bad_asset_raise(tmp_path):
    runner = _xtb(tmp_path, fe.xtb_fake(WATER))
    for args in ((WATER, "freq"), ("water", "opt")):
        with pytest.raises(ChemKitError) as info:
            runner.run(*args)
        assert info.value.payload.error_code == ErrorCode.INVALID_RUNNER_INPUT


@pytest.mark.parametrize(
    "kw",
    [
        {"gfn": 3}, {"gfn": -1}, {"gfn": True}, {"gfn": 2.0}, {"gfn": "2"},
        {"opt_level": "lax"}, {"opt_level": "vtight"}, {"opt_level": ""}, {"opt_level": None},
        {"opt_level": "NORMAL"},
    ],
)
def test_gfn_and_opt_level_checks(kw):
    with pytest.raises(ChemKitError) as info:
        XtbRunner(executable="/x/xtb", **kw)
    assert info.value.payload.error_code == ErrorCode.INVALID_RUNNER_INPUT


def test_every_documented_level_is_accepted():
    for level in OPT_LEVELS:
        XtbRunner(executable="/x/xtb", opt_level=level)
    assert "verytight" in OPT_LEVELS and "vtight" not in OPT_LEVELS


def test_missing_executable_starts_no_process(tmp_path, monkeypatch):
    monkeypatch.delenv(fe.ENV_VAR, raising=False)
    rec = XtbRunner(executable=tmp_path / "absent" / "xtb").run(WATER, "opt")
    assert rec.status == "MISSING_OPTIONAL_BACKEND"
    assert _codes(rec) == [ErrorCode.MISSING_OPTIONAL_BACKEND]
    assert rec.exit_code is None and rec.command == ()
    fix = rec.errors[0].suggested_fix
    assert "executable=" in fix and fe.ENV_VAR in fix


def test_environment_location_and_source(tmp_path, monkeypatch):
    exe = fe.make_fake(tmp_path / "bin", "xtb", fe.xtb_fake(WATER))
    monkeypatch.setenv(fe.ENV_VAR, str(exe))
    rec = XtbRunner().run(WATER, "opt")
    assert rec.status == "CONVERGED" and rec.settings["location_source"] == "env"


def test_timeout(tmp_path):
    body = fe.fake_body(None, pre="time.sleep(30)", probe=fe.XTB_BANNER)
    rec = _xtb(tmp_path, body, timeout_s=0.5).run(WATER, "opt")
    assert rec.status == "TIMEOUT" and _codes(rec) == [ErrorCode.TIMEOUT]


def test_probe_without_banner_warns_but_runs(tmp_path):
    body = fe.xtb_fake(WATER).replace(repr(fe.XTB_BANNER), repr("hello"), 1)
    rec = _xtb(tmp_path, body).run(WATER, "opt")
    assert rec.status == "CONVERGED" and rec.engine_version is None
    assert _codes(rec, "WARNING") == [ErrorCode.ENGINE_OUTPUT_UNPARSEABLE]
