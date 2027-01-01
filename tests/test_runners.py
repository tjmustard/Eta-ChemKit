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


# ---- OPR.0.5.0.4: PyscfRunner, proven with fakes (no pyscf is installed, imported or run) ---------

import hashlib  # noqa: E402
import json  # noqa: E402
import pkgutil  # noqa: E402
from importlib import resources  # noqa: E402

import eta_chemkit  # noqa: E402
from eta_chemkit.runners import PyscfRunner  # noqa: E402


def _py(tmp_path: Path, result, **kw) -> PyscfRunner:
    body = result if isinstance(result, str) else fe.pyscf_fake(result)
    return PyscfRunner(python=fe.make_fake(tmp_path / "bin", "python", body), **kw)


def _ok(tmp_path, task="energy", asset=WATER, **kw):
    return _py(tmp_path, fe.pyscf_result(asset, task), **kw).run(asset, task)


def test_pyscf_argv_probe_and_values(tmp_path):
    rec = _ok(tmp_path, keep_scratch=True)
    py = rec.executable_path
    assert rec.command == (py, "-I", "run_pyscf.py")
    assert rec.status == "CONVERGED" and rec.engine == "pyscf" and rec.engine_version == "2.15.1"
    assert rec.energy_hartree == pytest.approx(-76.0) and rec.max_grad is None
    assert rec.settings["location_source"] == "argument"
    assert rec.settings["method"] == "HF" and rec.settings["basis"] == "def2-svp"
    assert rec.settings["conv_tol"] == 1e-9 and rec.settings["max_cycle"] == 100
    assert rec.settings["grid_level"] == 3 and rec.settings["max_memory_mb"] == 4000
    assert "xc" not in rec.settings


def test_pyscf_gradient_fills_max_grad(tmp_path):
    rec = _ok(tmp_path, "gradient")
    assert rec.status == "CONVERGED" and rec.max_grad == pytest.approx(0.03)


def test_template_bytes_identical_across_jobs_and_sha_matches(tmp_path):
    template = resources.files("eta_chemkit.runners").joinpath("_scripts/run_pyscf.py.tmpl")
    expected = hashlib.sha256(template.read_bytes()).hexdigest()
    other = ChemicalAsset.from_symbols(WATER.symbols, WATER.coords, charge=1, multiplicity=2)
    seen = []
    for i, (asset, kw) in enumerate(
        [(WATER, {}), (other, {"basis": "sto-3g", "preflight": None})]
    ):
        rec = _py(tmp_path / str(i), fe.pyscf_result(asset), keep_scratch=True, **kw).run(
            asset, "energy"
        )
        assert rec.status == "CONVERGED" and rec.script_sha256 == expected
        seen.append((Path(rec.scratch_dir) / "run_pyscf.py").read_bytes())
    assert seen[0] == seen[1] == template.read_bytes()


def test_hostile_strings_reach_only_job_json(tmp_path):
    hostile = ["\"; import os", "a\nb", "__import__('os').system('x')"]
    template = resources.files("eta_chemkit.runners").joinpath("_scripts/run_pyscf.py.tmpl")
    for i, text in enumerate(hostile):
        rec = _py(
            tmp_path / str(i),
            fe.pyscf_result(WATER),
            method="DFT",
            xc=text,
            basis=text,
            keep_scratch=True,
        ).run(WATER, "energy", run_id="ok.id-1")
        scratch = Path(rec.scratch_dir)
        job = json.loads((scratch / "job.json").read_text(encoding="utf-8"))
        assert job["xc"] == text and job["basis"] == text
        assert (scratch / "run_pyscf.py").read_bytes() == template.read_bytes()
        assert text not in (scratch / "run_pyscf.py").read_text(encoding="utf-8")


def test_job_json_is_sorted_and_carries_charge_and_spin(tmp_path):
    cation = ChemicalAsset.from_symbols(WATER.symbols, WATER.coords, charge=1, multiplicity=2)
    rec = _py(tmp_path, fe.pyscf_result(cation), keep_scratch=True, preflight=None).run(
        cation, "energy"
    )
    text = (Path(rec.scratch_dir) / "job.json").read_text(encoding="utf-8")
    job = json.loads(text)
    assert job["charge"] == 1 and job["multiplicity"] == 2 and job["task"] == "energy"
    assert text == json.dumps(job, sort_keys=True, ensure_ascii=False)


def test_scf_not_converged_is_scf_failed(tmp_path):
    rec = _py(tmp_path, fe.pyscf_result(WATER, scf_converged=False)).run(WATER, "energy")
    assert rec.status == "SCF_FAILED" and _codes(rec) == [ErrorCode.SCF_FAILED]


@pytest.mark.parametrize("bad", [None, "yes", 1, 0])
def test_flag_missing_or_not_a_bool_is_unparseable(tmp_path, bad):
    result = fe.pyscf_result(WATER)
    if bad is None:
        del result["scf_converged"]
    else:
        result["scf_converged"] = bad
    rec = _py(tmp_path, result).run(WATER, "energy")
    assert rec.status == "RUNTIME_ERROR" and _codes(rec) == [ErrorCode.ENGINE_OUTPUT_UNPARSEABLE]


def test_missing_energy_or_result_file_is_unparseable(tmp_path):
    for i, result in enumerate(({"scf_converged": True}, None)):
        rec = _py(tmp_path / str(i), result).run(WATER, "energy")
        assert rec.status == "RUNTIME_ERROR"
        assert _codes(rec) == [ErrorCode.ENGINE_OUTPUT_UNPARSEABLE]


def test_gradient_missing_or_wrong_shape_is_unparseable(tmp_path):
    for i, grad in enumerate((None, [[0.0, 0.0, 0.1]])):
        result = fe.pyscf_result(WATER, "gradient", gradient=grad)
        rec = _py(tmp_path / str(i), result).run(WATER, "gradient")
        assert rec.status == "RUNTIME_ERROR"
        assert _codes(rec) == [ErrorCode.ENGINE_OUTPUT_UNPARSEABLE]


def test_caught_import_error_is_missing_backend(tmp_path):
    for i, kind in enumerate(("ImportError", "ModuleNotFoundError")):
        result = {"error": {"type": kind, "message": "No module named 'pyscf'"}}
        rec = _py(tmp_path / str(i), fe.pyscf_fake(result, exit_code=2)).run(WATER, "energy")
        assert rec.status == "MISSING_OPTIONAL_BACKEND"
        assert _codes(rec) == [ErrorCode.MISSING_OPTIONAL_BACKEND]


def test_other_caught_error_is_runtime_error(tmp_path):
    result = {"error": {"type": "ValueError", "message": "boom"}}
    rec = _py(tmp_path, fe.pyscf_fake(result, exit_code=2)).run(WATER, "energy")
    assert rec.status == "RUNTIME_ERROR" and _codes(rec) == [ErrorCode.RUNTIME_ERROR]


def test_exit_zero_with_an_error_record_is_never_converged(tmp_path):
    result = {"error": {"type": "ValueError", "message": "x"}, **fe.pyscf_result(WATER)}
    rec = _py(tmp_path, fe.pyscf_fake(result, exit_code=0)).run(WATER, "energy")
    assert rec.status == "RUNTIME_ERROR"
    assert _codes(rec) == [ErrorCode.ENGINE_OUTPUT_UNPARSEABLE]


def test_nonzero_exit_with_converged_result_is_not_converged(tmp_path):
    rec = _py(tmp_path, fe.pyscf_fake(fe.pyscf_result(WATER), exit_code=1)).run(WATER, "energy")
    assert rec.status == "RUNTIME_ERROR" and _codes(rec) == [ErrorCode.RUNTIME_ERROR]


def test_pyscf_absent_in_the_python_starts_no_run(tmp_path):
    body = fe.pyscf_fake(fe.pyscf_result(WATER), probe=fe.PYSCF_PROBE_MISSING)
    rec = _py(tmp_path, body, keep_scratch=True).run(WATER, "energy")
    assert rec.status == "MISSING_OPTIONAL_BACKEND"
    assert "pyscf" in rec.errors[0].message
    assert rec.command[1:2] == ("-I",) and rec.command[2] == "-c"


def test_probe_failure_and_garbage_are_missing_backend(tmp_path):
    for i, body in enumerate(
        (
            fe.pyscf_fake(None, probe_exit=1),
            fe.pyscf_fake(None, probe="not json"),
            fe.pyscf_fake(None, probe="[1]"),
        )
    ):
        rec = _py(tmp_path / str(i), body).run(WATER, "energy")
        assert rec.status == "MISSING_OPTIONAL_BACKEND"


@pytest.mark.parametrize("task", ["opt", "hess"])
def test_unsupported_tasks_raise_and_start_nothing(tmp_path, task):
    runner = _py(tmp_path, fe.pyscf_result(WATER))
    with pytest.raises(ChemKitError) as info:
        runner.run(WATER, task)
    assert info.value.payload.error_code == ErrorCode.INVALID_RUNNER_INPUT
    if task == "opt":
        assert "licence" in info.value.payload.message
    else:
        assert "documentation" in info.value.payload.message


def test_template_imports_no_geometric_and_reads_only_job_json():
    text = (
        resources.files("eta_chemkit.runners")
        .joinpath("_scripts/run_pyscf.py.tmpl")
        .read_text(encoding="utf-8")
    )
    assert "geometric" not in text.lower()
    assert "job.json" in text and "os.environ" not in text and "print(" not in text


def test_python_location_never_falls_back(tmp_path, monkeypatch):
    monkeypatch.delenv("ETA_CHEMKIT_PYSCF_PYTHON", raising=False)
    rec = PyscfRunner().run(WATER, "energy")
    assert rec.status == "MISSING_OPTIONAL_BACKEND" and rec.command == ()
    assert "python=" in rec.errors[0].suggested_fix
    assert "ETA_CHEMKIT_PYSCF_PYTHON" in rec.errors[0].suggested_fix
    with pytest.raises(ChemKitError):
        PyscfRunner(python="python").run(WATER, "energy")  # a bare name is never searched
    with pytest.raises(ChemKitError):
        PyscfRunner(python="").run(WATER, "energy")


def test_python_from_environment(tmp_path, monkeypatch):
    exe = fe.make_fake(tmp_path / "bin", "python", fe.pyscf_fake(fe.pyscf_result(WATER)))
    monkeypatch.setenv("ETA_CHEMKIT_PYSCF_PYTHON", str(exe))
    rec = PyscfRunner().run(WATER, "energy")
    assert rec.status == "CONVERGED" and rec.settings["location_source"] == "env"


@pytest.mark.parametrize(
    "kw",
    [
        {"method": "MP2"}, {"method": "hf"}, {"method": None},
        {"method": "DFT"}, {"method": "DFT", "xc": ""}, {"method": "HF", "xc": "b3lyp"},
        {"basis": ""}, {"basis": 3},
        {"conv_tol": 0}, {"conv_tol": -1e-9}, {"conv_tol": float("nan")}, {"conv_tol": True},
        {"max_cycle": 0}, {"max_cycle": True}, {"max_cycle": 1.5},
        {"grid_level": -1}, {"grid_level": 10}, {"grid_level": True},
        {"max_memory_mb": 0}, {"max_memory_mb": "4000"},
    ],
)
def test_pyscf_argument_checks(kw):
    with pytest.raises(ChemKitError) as info:
        PyscfRunner(python="/x/python", **kw)
    assert info.value.payload.error_code == ErrorCode.INVALID_RUNNER_INPUT


def test_dft_settings_carry_xc():
    runner = PyscfRunner(python="/x/python", method="DFT", xc="b3lyp", grid_level=5)
    assert runner._settings()["xc"] == "b3lyp" and runner._settings()["grid_level"] == 5


def test_scripts_folder_is_not_a_package():
    names = {m.name for m in pkgutil.walk_packages(eta_chemkit.__path__, "eta_chemkit.")}
    assert not any("_scripts" in n for n in names)
    assert not (Path(eta_chemkit.__file__).parent / "runners" / "_scripts" / "__init__.py").exists()


def test_wheel_carries_the_template(tmp_path):
    import shutil
    import subprocess
    import zipfile

    uv = shutil.which("uv")
    root = Path(eta_chemkit.__file__).resolve().parents[2]
    if uv is None or not (root / "pyproject.toml").is_file():
        pytest.skip("uv or the source tree is not available")
    out = tmp_path / "dist"
    done = subprocess.run(
        [uv, "build", "--wheel", "--out-dir", str(out), str(root)],
        capture_output=True,
        timeout=100,
    )
    assert done.returncode == 0, done.stderr.decode()[-500:]
    (wheel,) = out.glob("*.whl")
    names = zipfile.ZipFile(wheel).namelist()
    assert "eta_chemkit/runners/_scripts/run_pyscf.py.tmpl" in names
    assert not any(n.endswith("_scripts/__init__.py") for n in names)
