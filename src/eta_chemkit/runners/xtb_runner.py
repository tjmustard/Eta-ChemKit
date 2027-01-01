"""``XtbRunner``: xtb as an external program, geometry optimisation only (release-0.5.0, slice 03).

xtb (grimme-lab/xtb) is LGPL-3.0. ChemKit runs it only as an installed executable; its source is
never read, and nothing of it is bundled. Everything below comes from xtb's public documentation,
https://xtb-docs.readthedocs.io/en/latest/ (pages named per row). It is documented, not measured
(mission Q-3 A): a real xtb whose output differs gives ``ENGINE_OUTPUT_UNPARSEABLE`` or
``MISSING_OPTIONAL_BACKEND``, never a wrong ``CONVERGED`` (R3).

Which tasks ship (R3, lead ruling in release-0.5.0 NOTES.md)
    Only ``opt`` has a documented positive success signal. ``energy`` (``--sp``), ``gradient``
    (``--grad``) and ``hess`` (``--hess``) have none in the documentation: the only "normal
    termination of xtb" line is the ``--version`` example (setup.html, "Precompiled Binaries from
    GitHub"), the gradient file is documented only as "Turbomole readable"
    (commandline.html, "Runtypes > Gradient"), the ``vibspectrum`` file is not documented, and the
    ``SUMMARY`` box of sp.html is a result, not a termination marker. Those three tasks raise
    ``INVALID_RUNNER_INPUT`` and are not built on an absence of failure lines.

The ``opt`` table (R20)
    argv      ``[exe, "input.xyz", "--gfn", g, "--chrg", q, "--uhf", m - 1, "--opt", level]``
              (commandline.html, "Options" and "Runtypes"; ``--chrg``/``--uhf`` override
              ``.CHRG``/``.UHF``, sp.html "Charge and Multiplicity").
    probe     ``[exe, "--version"]``; the version is read from the line
              ``* xtb version <v> (<hash>) compiled by ... on <date>`` (setup.html).
    success   ``*** GEOMETRY OPTIMIZATION CONVERGED AFTER <n> ITERATIONS ***``
              (basics.html "Geometry Optimizations"; optimization.html "Example 1: ethyne"),
              with no ``NOT_CONVERGED`` file.
    failure   MAX_STEPS: ``*** FAILED TO CONVERGE GEOMETRY OPTIMIZATION IN <n> ITERATIONS ***`` or
              the empty file ``NOT_CONVERGED`` (optimization.html "Convergence problems"). Both
              are final-state evidence; per-step lines are never read. No SCF-failure text or exit
              status is documented, so ``SCF_FAILED`` is never produced. The docs name no
              last-geometry file for a failed run, so ``MAX_STEPS`` carries no ``output_asset``.
    files     ``xtbopt.xyz`` (optimization.html "Example 1"), read by ``read_xyz`` with the
              contract's atom-order check (R19).
    energy    the last ``TOTAL ENERGY <x> Eh`` row of the final box (optimization.html
              "Example 1"; hartree).
    filled    ``energy_hartree`` and ``output_asset``; ``max_grad`` and ``n_imag_freqs`` are None.
    levels    ``crude sloppy loose normal tight verytight extreme`` (commandline.html, "Runtypes >
              Geometry optimization"). optimization.html's table spells the seventh ``vtight`` and
              adds ``lax``; the docs do not say which spelling the flag accepts, so the
              command-line form is pinned and the table-only names are refused.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.core.io_xyz import write_xyz
from eta_chemkit.runners.contract import TASKS, Outcome, RunnerContract

__all__ = ["OPT_LEVELS", "XtbRunner"]

OPT_LEVELS: tuple[str, ...] = (
    "crude",
    "sloppy",
    "loose",
    "normal",
    "tight",
    "verytight",
    "extreme",
)
ENV_VAR = "ETA_CHEMKIT_XTB"

_VERSION = re.compile(r"^\s*\*?\s*xtb version\s+(\S+)", re.MULTILINE)
_CONVERGED = re.compile(r"\*\*\* GEOMETRY OPTIMIZATION CONVERGED AFTER\s+\d+\s+ITERATIONS \*\*\*")
_FAILED = re.compile(
    r"\*\*\* FAILED TO CONVERGE GEOMETRY OPTIMIZATION IN\s+\d+\s+ITERATIONS \*\*\*"
)
_ENERGY = re.compile(r"TOTAL ENERGY\s+(-?\d+\.\d+)\s+Eh")
_ENERGY_MARK = "TOTAL ENERGY"
_NO_SIGNAL = (
    "xtb's documentation names no positive success signal for the {task!r} task, so ChemKit "
    "does not run it (only 'opt' is supported)"
)


def _invalid(message: str) -> ChemKitError:
    return ChemKitError(error_code=ErrorCode.INVALID_RUNNER_INPUT, message=message)


class XtbRunner(RunnerContract):
    """Run ``xtb --opt`` in a scratch directory; see the module docstring for the table.

    Per-instance state: the asset's charge and multiplicity are kept on the instance between
    ``_write_job`` and ``_argv`` (the contract's ``_argv`` gets no asset). Sequential reuse of one
    instance, with different assets, is safe; one instance must not run from two threads at once.
    """

    _engine = "xtb"
    _supported_tasks = ("opt",)

    def __init__(
        self,
        *,
        executable: str | os.PathLike[str] | None = None,
        gfn: int = 2,
        opt_level: str = "normal",
        **contract: Any,
    ) -> None:
        super().__init__(**contract)
        if isinstance(gfn, bool) or not isinstance(gfn, int) or gfn not in (0, 1, 2):
            raise _invalid(f"gfn must be 0, 1 or 2, got {gfn!r}")
        if not isinstance(opt_level, str) or opt_level not in OPT_LEVELS:
            raise _invalid(f"opt_level must be one of {OPT_LEVELS}, got {opt_level!r}")
        self._executable = executable
        self._gfn = int(gfn)
        self._opt_level = opt_level
        self._charge = 0
        self._multiplicity = 1

    def run(self, asset: ChemicalAsset, task: str, **kw: Any):  # type: ignore[override]
        if isinstance(asset, ChemicalAsset) and task in TASKS and task != "opt":
            raise _invalid(_NO_SIGNAL.format(task=task))
        return super().run(asset, task, **kw)

    def _locate(self) -> tuple[str | None, str, str]:
        return self._locate_executable(
            self._executable, env_var=ENV_VAR, argument_name="executable", path_name="xtb"
        )

    def _probe_argv(self, path: str) -> list[str]:
        return [path, "--version"]

    def _read_probe(
        self, exit_code: int, stdout: str
    ) -> tuple[bool, str | None, Mapping[str, Any]]:
        if exit_code != 0:
            return False, None, {}
        match = _VERSION.search(stdout)
        return True, (match.group(1) if match else None), {}

    def _write_job(self, scratch: Path, asset: ChemicalAsset, task: str) -> None:
        write_xyz(asset, scratch / "input.xyz")
        # ``_argv`` gets no asset, so the state it needs is kept here (run() calls this first).
        self._charge = asset.charge
        self._multiplicity = asset.multiplicity

    def _argv(self, path: str, task: str) -> list[str]:
        return [
            path,
            "input.xyz",
            "--gfn",
            str(self._gfn),
            "--chrg",
            str(self._charge),
            "--uhf",
            str(self._multiplicity - 1),
            "--opt",
            self._opt_level,
        ]

    def _parse(self, scratch: Path, task: str, exit_code: int, stdout_text: str) -> Outcome:
        converged = _CONVERGED.search(stdout_text) is not None
        failed = _FAILED.search(stdout_text) is not None or (scratch / "NOT_CONVERGED").exists()
        # The LAST line holding the marker must parse; an earlier good row is never a fallback.
        rows = [line for line in stdout_text.splitlines() if _ENERGY_MARK in line]
        match = _ENERGY.search(rows[-1]) if rows else None
        energy = float(match.group(1)) if match else None
        if failed and converged:  # contradictory final state: trust neither
            return Outcome(success=False, missing="a consistent final state (converged and failed)")
        if failed:
            return Outcome(success=False, failure="MAX_STEPS", energy_hartree=energy)
        if not converged:
            return Outcome(
                success=False, missing="the documented 'GEOMETRY OPTIMIZATION CONVERGED' line"
            )
        return Outcome(
            success=True,
            energy_hartree=energy,
            output_xyz="xtbopt.xyz",
            missing="the final TOTAL ENERGY row" if energy is None else None,
        )

    def _settings(self) -> Mapping[str, Any]:
        return {"gfn": self._gfn, "opt_level": self._opt_level}
