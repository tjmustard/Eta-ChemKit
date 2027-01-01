"""``ScriptRunner``: the shared base for Python engines run through a fixed script (release-0.5.0, slice 04).

A Python engine is not a program on ``PATH``: it is a package in an interpreter the user names. The
runner never searches for one and never falls back to ``sys.executable`` (R6). It copies the
engine's fixed template, ``_scripts/run_<engine>.py.tmpl``, into scratch byte for byte, writes every
caller value into ``job.json`` and runs ``[python, "-I", "run_<engine>.py"]`` (R9, R16). No caller
value is ever interpolated into the script, so the script's bytes, and its ``script_sha256``, are the
same for every job.

``result.json`` is the template's own account of the run. Its keys:

``error``
    ``{"type", "message"}`` when the template caught an exception (exit code 2).
``energy_hartree``, ``gradient``, ``frequencies_cm1``, ``output_xyz``
    Values, in the units the contract expects (R12).
``scf_converged``, ``opt_converged``
    Explicit booleans. A run is a success only when every flag the task needs is a real ``True``
    (R3). A ``False`` flag gives ``SCF`` or ``MAX_STEPS``; a missing or non-boolean flag is
    ``missing`` and ends as ``ENGINE_OUTPUT_UNPARSEABLE``.

Subclass hooks, on top of ``RunnerContract``'s: ``_script`` (the engine name in the file names),
``_env_var``, ``_probe_text`` and ``_job(asset, task)``, which returns the JSON-ready job mapping;
``_required_flags(task)`` names the flags a task needs. ``_read_probe`` and ``_probe_gap`` stay the
subclass's.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from collections.abc import Mapping
from importlib import resources
from pathlib import Path
from typing import Any

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.logging.records import CalculationRecord
from eta_chemkit.runners.contract import Outcome, RunnerContract, _Draft

__all__ = ["ScriptRunner"]

_IMPORT_ERRORS = ("ImportError", "ModuleNotFoundError")
_FLAG_FAILURE = {"scf_converged": "SCF", "opt_converged": "MAX_STEPS"}


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if math.isfinite(value) else None


class ScriptRunner(RunnerContract):
    """Base for Python-engine runners; see the module docstring."""

    _script: str = ""  # "pyscf" -> _scripts/run_pyscf.py.tmpl, run_pyscf.py in scratch
    _env_var: str = ""
    _probe_text: str = ""

    def __init__(self, *, python: str | os.PathLike[str] | None = None, **contract: Any) -> None:
        super().__init__(**contract)
        self._python = python
        self._script_sha: str | None = None

    # ---- hooks ------------------------------------------------------------------------------

    def _job(self, asset: ChemicalAsset, task: str) -> Mapping[str, Any]:
        raise NotImplementedError

    def _required_flags(self, task: str) -> tuple[str, ...]:
        return ("scf_converged",)

    # ---- the contract's hooks ---------------------------------------------------------------

    def run(self, asset: ChemicalAsset, task: str, **kw: Any) -> CalculationRecord:
        self._script_sha = None  # set only once this run has copied the template
        return super().run(asset, task, **kw)

    def _locate(self) -> tuple[str | None, str, str]:
        return self._locate_executable(
            self._python, env_var=self._env_var, argument_name="python", path_name=None
        )

    def _probe_argv(self, path: str) -> list[str]:
        return [path, "-I", "-c", self._probe_text]

    def _write_job(self, scratch: Path, asset: ChemicalAsset, task: str) -> None:
        name = f"run_{self._script}.py"
        data = resources.files("eta_chemkit.runners").joinpath(f"_scripts/{name}.tmpl").read_bytes()
        (scratch / name).write_bytes(data)
        self._script_sha = hashlib.sha256(data).hexdigest()
        job = json.dumps(dict(self._job(asset, task)), sort_keys=True, ensure_ascii=False)
        (scratch / "job.json").write_bytes(job.encode("utf-8"))

    def _argv(self, path: str, task: str) -> list[str]:
        return [path, "-I", f"run_{self._script}.py"]

    def _parse(self, scratch: Path, task: str, exit_code: int, stdout_text: str) -> Outcome:
        target = scratch / "result.json"
        if not target.is_file():
            return Outcome(success=False, missing="result.json")
        try:
            data = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return Outcome(success=False, missing="a readable result.json")
        if not isinstance(data, dict):
            return Outcome(success=False, missing="a result.json object")
        error = data.get("error")
        if error is not None:
            kind = error.get("type") if isinstance(error, dict) else None
            if kind in _IMPORT_ERRORS:
                message = error.get("message")
                return Outcome(
                    success=False,
                    failure="IMPORT",
                    missing=(
                        f"the {self._engine} module could not be imported in that Python"
                        if not isinstance(message, str)
                        else f"{kind}: {message}"
                    ),
                )
            return Outcome(success=False, missing=f"no error-free result ({kind})")
        flags = self._required_flags(task)
        for flag in flags:
            value = data.get(flag)
            if value is False:
                return Outcome(
                    success=False,
                    failure=_FLAG_FAILURE[flag],
                    energy_hartree=_number(data.get("energy_hartree")),
                    output_xyz=data.get("output_xyz") if flag == "opt_converged" else None,
                )
        for flag in flags:
            if data.get(flag) is not True:
                return Outcome(success=False, missing=f"the {flag} flag")
        frequencies = data.get("frequencies_cm1")
        return Outcome(
            success=True,
            energy_hartree=_number(data.get("energy_hartree")),
            gradient=data.get("gradient"),
            frequencies_cm1=frequencies if isinstance(frequencies, list) else None,
            output_xyz=data.get("output_xyz"),
            missing=None if _number(data.get("energy_hartree")) is not None else "energy_hartree",
        )

    def _record(  # type: ignore[override]
        self, draft: _Draft, asset: ChemicalAsset, status: str, errors: Any, **kw: Any
    ) -> CalculationRecord:
        record = super()._record(draft, asset, status, errors, **kw)
        if self._script_sha is None:
            return record
        return record.model_copy(update={"script_sha256": self._script_sha})
