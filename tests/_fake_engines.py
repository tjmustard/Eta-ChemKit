"""Test-only fake engines for the runner contract (release-0.5.0, slice 02; R17).

No real engine, and no engine's format, appears here. ``FakeEngine`` is a ``RunnerContract``
subclass named ``"xtb"`` that reads a small ``outcome.json`` the fake writes, so the contract is
tested apart from any engine's own output.

Each fake is a ``#!/bin/sh`` wrapper that runs ``exec "<sys.executable>" -I -S "<fake>.py" "$@"``
with every path quoted; the Python body sits next to it. No shebang carries interpreter flags.
"""

from __future__ import annotations

import json
import os
import stat
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.io_xyz import write_xyz
from eta_chemkit.runners.contract import Outcome, RunnerContract

ENV_VAR = "ETA_CHEMKIT_XTB"
VERSION_LINE = "fake-engine 1.2.3"


def make_fake(directory: Path, name: str, body: str) -> Path:
    """Write ``<name>.py`` (the body) and the executable ``<name>`` wrapper; return the wrapper."""
    directory.mkdir(parents=True, exist_ok=True)
    script = directory / f"{name}.py"
    script.write_text(body, encoding="utf-8")
    wrapper = directory / name
    wrapper.write_text(
        f'#!/bin/sh\nexec "{sys.executable}" -I -S "{script}" "$@"\n', encoding="utf-8"
    )
    wrapper.chmod(wrapper.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return wrapper


def fake_body(
    outcome: Mapping[str, Any] | None = None,
    *,
    exit_code: int = 0,
    stdout: str = "",
    stderr: str = "",
    files: Mapping[str, str] | None = None,
    pre: str = "",
    post: str = "",
    probe: str | None = None,
) -> str:
    """Python source for a fake engine.

    With ``--version`` it prints ``probe`` (default the version line) and exits 0. Otherwise it
    runs ``pre``, writes ``outcome.json`` from ``outcome`` (skipped when ``None``) and ``files``
    into the cwd, prints ``stdout`` and ``stderr``, runs ``post`` and exits with ``exit_code``.
    """
    return "\n".join(
        [
            "import json, os, signal, sys, time",
            "if '--version' in sys.argv:",
            f"    print({(VERSION_LINE if probe is None else probe)!r}); sys.exit(0)",
            pre,
            f"_outcome = json.loads({json.dumps(outcome)!r})",
            "if _outcome is not None:",
            "    open('outcome.json', 'w').write(json.dumps(_outcome))",
            f"for _name, _text in json.loads({json.dumps(dict(files or {}))!r}).items():",
            "    open(_name, 'w').write(_text)",
            f"sys.stdout.write({stdout!r}); sys.stdout.flush()",
            f"sys.stderr.write({stderr!r}); sys.stderr.flush()",
            post,
            f"sys.exit({exit_code})",
            "",
        ]
    )


def converged(asset: ChemicalAsset, task: str, **over: Any) -> dict[str, Any]:
    """A fake's outcome for a successful run of ``task`` on ``asset``."""
    base: dict[str, Any] = {"success": True, "energy_hartree": -76.0}
    if task == "gradient":
        base["gradient"] = [[0.0, 0.0, 0.01 * (i + 1)] for i in range(asset.n_atoms)]
    if task == "hess":
        base["frequencies_cm1"] = [-5.0, 0.0, 1500.0, 3600.0]
    base.update(over)
    return base


class FakeEngine(RunnerContract):
    """``engine == "xtb"``; finds its fake the way the real runner will (R6, R7)."""

    _engine = "xtb"
    _supported_tasks = ("energy", "gradient", "opt", "hess")

    def __init__(
        self,
        *,
        executable: str | os.PathLike[str] | None = None,
        typed: Mapping[str, Any] | None = None,
        env: Mapping[str, str] | None = None,
        **kw: Any,
    ) -> None:
        super().__init__(**kw)
        self._executable = executable
        self._typed = dict(typed or {})
        self._env = dict(env or {})

    def _locate(self) -> tuple[str | None, str, str]:
        return self._locate_executable(
            self._executable, env_var=ENV_VAR, argument_name="executable", path_name="xtb"
        )

    def _probe_argv(self, path: str) -> list[str]:
        return [path, "--version"]

    def _read_probe(self, exit_code: int, stdout: str) -> tuple[bool, str | None, Mapping[str, Any]]:
        if exit_code != 0 or not stdout.startswith("fake-engine"):
            return False, None, {}
        parts = stdout.split()
        return True, (parts[1] if len(parts) > 1 else None), {}

    def _write_job(self, scratch: Path, asset: ChemicalAsset, task: str) -> None:
        write_xyz(asset, scratch / "input.xyz")

    def _argv(self, path: str, task: str) -> list[str]:
        return [path, "input.xyz", f"--{task}"]

    def _parse(self, scratch: Path, task: str, exit_code: int, stdout_text: str) -> Outcome:
        target = scratch / "outcome.json"
        if not target.is_file():
            return Outcome(success=False, missing="outcome.json")
        return Outcome(**json.loads(target.read_text(encoding="utf-8")))

    def _settings(self) -> Mapping[str, Any]:
        return self._typed

    def _extra_env(self) -> Mapping[str, str]:
        return self._env


# ---- xtb fakes (slice 03) ---------------------------------------------------------------
# The marker lines are the ones xtb's documentation shows (cited in xtb_runner's docstring); the
# numbers are the project's own. Nothing here is captured xtb output.

XTB_BANNER = "* xtb version 6.0.0 (0000000) compiled by 'fake@fake' on 2000-01-01"
XTB_CONVERGED = "*** GEOMETRY OPTIMIZATION CONVERGED AFTER 7 ITERATIONS ***"
XTB_FAILED = "*** FAILED TO CONVERGE GEOMETRY OPTIMIZATION IN 500 ITERATIONS ***"
XTB_ENERGY = -5.25
XTB_SCF_WARNING = "SCF not converged in this step, continuing"


def xtb_energy_box(energy: float = XTB_ENERGY) -> str:
    return f"| TOTAL ENERGY {energy:22.12f} Eh   |\n| GRADIENT NORM 0.000100000000 Eh/a |\n"


def xtb_fake(
    asset: ChemicalAsset,
    case: str = "converged",
    *,
    shift: float = 0.01,
    exit_code: int = 0,
    files: Mapping[str, str] | None = None,
) -> str:
    """Body of a fake xtb for ``case``: converged, max_line, max_file, no_signal, both,
    transient, no_xyz, no_energy, bad_order."""
    moved = ChemicalAsset.from_symbols(
        asset.symbols,
        [(x + shift, y, z) for x, y, z in asset.coords],
        charge=asset.charge,
        multiplicity=asset.multiplicity,
    )
    xyz = write_xyz(moved)
    if case == "bad_order":
        swapped = ChemicalAsset.from_symbols(
            list(reversed(asset.symbols)),
            list(reversed([tuple(c) for c in asset.coords])),
            charge=asset.charge,
            multiplicity=asset.multiplicity,
        )
        xyz = write_xyz(swapped)
    out: dict[str, str] = {}
    text = XTB_BANNER + "\n"
    if case == "transient":
        text += XTB_SCF_WARNING + "\n"
    if case in ("converged", "transient", "both", "no_xyz", "bad_order"):
        text += XTB_CONVERGED + "\n"
    if case in ("max_line", "both"):
        text += XTB_FAILED + "\n"
    if case != "no_energy":
        text += xtb_energy_box()
    if case not in ("no_xyz", "max_line", "max_file", "no_signal"):
        out["xtbopt.xyz"] = xyz
    if case == "max_file":
        out["NOT_CONVERGED"] = ""
    out.update(files or {})
    return fake_body(None, stdout=text, files=out, exit_code=exit_code, probe=XTB_BANNER)


# ---- pyscf fakes (slice 04) --------------------------------------------------------------
# The fake "python" answers the probe (``-c``) and, for the run, writes a canned ``result.json``.
# It never imports pyscf and never runs the copied template.

PYSCF_PROBE_OK = '{"pyscf": "2.15.1"}'
PYSCF_PROBE_MISSING = '{"pyscf": null}'


def pyscf_result(
    asset: ChemicalAsset, task: str = "energy", **over: Any
) -> dict[str, Any]:
    """A canned ``result.json`` for a converged run."""
    base: dict[str, Any] = {"scf_converged": True, "energy_hartree": -76.0}
    if task == "gradient":
        base["gradient"] = [[0.0, 0.0, 0.01 * (i + 1)] for i in range(asset.n_atoms)]
    base.update(over)
    return {k: v for k, v in base.items() if v is not None}


def pyscf_fake(
    result: Mapping[str, Any] | None,
    *,
    exit_code: int = 0,
    probe: str = PYSCF_PROBE_OK,
    probe_exit: int = 0,
    pre: str = "",
) -> str:
    """Body of a fake python: ``-c`` prints ``probe``; otherwise writes ``result`` to result.json."""
    return "\n".join(
        [
            "import json, sys, time",
            "if '-c' in sys.argv:",
            f"    print({probe!r}); sys.exit({probe_exit})",
            pre,
            f"_result = json.loads({json.dumps(result)!r})",
            "if _result is not None:",
            "    open('result.json', 'w').write(json.dumps(_result))",
            f"sys.exit({exit_code})",
            "",
        ]
    )
