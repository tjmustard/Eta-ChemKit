"""``PyscfRunner``: PySCF through the user's own Python, ``energy`` only (release-0.5.0, slice 04).

PySCF (Apache-2.0; pyscf 2.15.1 read from its PyPI record and LICENSE header) is never bundled,
installed or imported by ChemKit. The runner runs the fixed ``_scripts/run_pyscf.py.tmpl`` in the
Python the user names (``python=`` or ``ETA_CHEMKIT_PYSCF_PYTHON``; never ``PATH``, never
``sys.executable``), isolated with ``-I`` and fed only through ``job.json`` (R9, R16). It is
documented, not measured (mission Q-3 A): a real PySCF that behaves otherwise gives a caught
exception (``RUNTIME_ERROR``) or ``ENGINE_OUTPUT_UNPARSEABLE``, never a wrong ``CONVERGED`` (R3).

Sources, PySCF's public documentation only
    gto.html (https://pyscf.org/user/gto.html): ``Mole.atom`` as a nested list and the ``unit``
    attribute (ChemKit passes ``unit="Angstrom"`` explicitly);
    ``Mole.spin`` is 2S, the number of unpaired electrons; ``mol.max_memory`` is in MB.
    scf.html (https://pyscf.org/user/scf.html) and its API page
    (https://pyscf.org/pyscf_api_docs/pyscf.scf.html): ``RHF``/``UHF``/``RKS``/``UKS``;
    ``mf.conv_tol``, ``mf.max_cycle``; ``mf.converged`` is "Whether the SCF iteration converged".
    dft.html (https://pyscf.org/user/dft.html): ``mf.xc``; ``mf.grids.level`` from 0 to 9, default 3.

Which tasks ship (R3, lead rulings 01-01 in release-0.5.0 NOTES.md)
    Only ``energy``: success is ``scf_converged = bool(mf.converged)``, written by the template and
    required to be a real ``True``; ``False`` is ``SCF_FAILED``. Every other task refuses with
    ``INVALID_RUNNER_INPUT`` and starts nothing:
    ``gradient``  the PySCF pages read give no shape or unit for the gradient array (the
                  pyscf.grad API page says the return value of ``kernel`` is "not strictly
                  defined"), so ChemKit cannot cite the unit R12 needs.
    ``hess``      the pages read give neither the Hessian's shape and units nor
                  ``harmonic_analysis``'s return keys (hessian.html and the thermo API page
                  returned 404).
    ``opt``       needs geomeTRIC, whose licence (a BSD-3-Clause variant with an added non-AI
                  clause) awaits TJ's decision; the template imports no ``geometric``.

Per-task table
    energy    template: ``mf.kernel()``, ``mf.e_tot`` (hartree); flag ``scf_converged``; file
              ``result.json``; fills ``energy_hartree``. ``max_grad`` and ``n_imag_freqs`` are None.
    gradient, hess, opt    refused, reasons above.
"""

from __future__ import annotations

import json
import math
import os
from collections.abc import Mapping
from typing import Any

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.runners._script_runner import ScriptRunner
from eta_chemkit.runners.contract import TASKS

__all__ = ["PyscfRunner"]

ENV_VAR = "ETA_CHEMKIT_PYSCF_PYTHON"

_PROBE = (
    "import importlib.util, importlib.metadata, json\n"
    "try:\n"
    "    v = importlib.metadata.version('pyscf') if importlib.util.find_spec('pyscf') else None\n"
    "except Exception:\n"
    "    v = None\n"
    "print(json.dumps({'pyscf': v}))\n"
)
_REFUSED = {
    "gradient": (
        "PySCF's documentation gives no shape or unit for the gradient array (its kernel return "
        "is 'not strictly defined'), so the 'gradient' task is not supported"
    ),
    "opt": (
        "PySCF's opt task needs geomeTRIC, whose licence awaits TJ's decision, so it is not "
        "supported yet"
    ),
    "hess": (
        "PySCF's documentation pages give no Hessian shape, unit or harmonic-analysis result "
        "keys, so the 'hess' task has no documented signal and is not supported"
    ),
}


def _invalid(message: str) -> ChemKitError:
    return ChemKitError(error_code=ErrorCode.INVALID_RUNNER_INPUT, message=message)


def _int(name: str, value: Any, minimum: int, maximum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise _invalid(f"{name} must be an int >= {minimum}, got {value!r}")
    if maximum is not None and value > maximum:
        raise _invalid(f"{name} must be <= {maximum}, got {value!r}")
    return int(value)


class PyscfRunner(ScriptRunner):
    """Run a PySCF SCF for ``energy``; see the module docstring."""

    _engine = "pyscf"
    _script = "pyscf"
    _env_var = ENV_VAR
    _probe_text = _PROBE
    _supported_tasks = ("energy",)

    def __init__(
        self,
        *,
        python: str | os.PathLike[str] | None = None,
        method: str = "HF",
        basis: str = "def2-svp",
        xc: str | None = None,
        conv_tol: float = 1e-9,
        max_cycle: int = 100,
        grid_level: int = 3,
        max_memory_mb: int = 4000,
        **contract: Any,
    ) -> None:
        super().__init__(python=python, **contract)
        if not isinstance(method, str) or method not in ("HF", "DFT"):
            raise _invalid(f"method must be 'HF' or 'DFT', got {method!r}")
        if not isinstance(basis, str) or not basis:
            raise _invalid("basis must be a non-empty str")
        if method == "DFT" and (not isinstance(xc, str) or not xc):
            raise _invalid("method='DFT' needs xc, a non-empty str")
        if method == "HF" and xc is not None:
            raise _invalid("xc is only for method='DFT'")
        if (
            isinstance(conv_tol, bool)
            or not isinstance(conv_tol, (int, float))
            or not math.isfinite(conv_tol)
            or conv_tol <= 0
        ):
            raise _invalid(f"conv_tol must be a finite number > 0, got {conv_tol!r}")
        self._method, self._basis, self._xc = method, basis, xc
        self._conv_tol = float(conv_tol)
        self._max_cycle = _int("max_cycle", max_cycle, 1)
        self._grid_level = _int("grid_level", grid_level, 0, 9)
        self._max_memory_mb = _int("max_memory_mb", max_memory_mb, 1)

    def run(self, asset: ChemicalAsset, task: str, **kw: Any):  # type: ignore[override]
        if isinstance(asset, ChemicalAsset) and task in _REFUSED:
            raise _invalid(_REFUSED[task])
        return super().run(asset, task, **kw)

    def _read_probe(
        self, exit_code: int, stdout: str
    ) -> tuple[bool, str | None, Mapping[str, Any]]:
        if exit_code != 0:
            return False, None, {}
        try:
            data = json.loads(stdout.strip().splitlines()[-1])
            version = data["pyscf"]
        except (ValueError, IndexError, KeyError, TypeError):
            return False, None, {}
        if version is None:
            return True, None, {"_pyscf_missing": True}
        return True, (version if isinstance(version, str) else None), {}

    def _probe_gap(self, task: str, extra: Mapping[str, Any]) -> str | None:
        if extra.get("_pyscf_missing"):
            return "pyscf is not importable in that Python"
        return None

    def _job(self, asset: ChemicalAsset, task: str) -> Mapping[str, Any]:
        return {
            "task": task,
            "symbols": list(asset.symbols),
            "coords_angstrom": [[float(c) for c in row] for row in asset.coords],
            "charge": asset.charge,
            "multiplicity": asset.multiplicity,
            "method": self._method,
            "basis": self._basis,
            "xc": self._xc,
            "conv_tol": self._conv_tol,
            "max_cycle": self._max_cycle,
            "grid_level": self._grid_level,
            "max_memory_mb": self._max_memory_mb,
        }

    def _settings(self) -> Mapping[str, Any]:
        out: dict[str, Any] = {
            "method": self._method,
            "basis": self._basis,
            "conv_tol": self._conv_tol,
            "max_cycle": self._max_cycle,
            "grid_level": self._grid_level,
            "max_memory_mb": self._max_memory_mb,
        }
        if self._xc is not None:
            out["xc"] = self._xc
        return out
