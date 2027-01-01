"""``RunnerContract``: the one run procedure every engine runner shares (release-0.5.0, slice 02).

A runner is a small subclass. It says where its engine lives, how to probe it, what job files to
write, which argv to run and how to read the result. Everything else happens once, here: the
argument checks (R15), the pre-flight gate (R11), location (R6, R7), the isolated probe (R8), the
scratch directory and the process group with its hard wall-clock limit (R4), fail-closed
classification (R3), path scrubbing (R10), bounded tails (R14) and the post-optimisation geometry
and topology diff (R19, R21).

What raises and what does not: a caller fault raises ``ChemKitError(INVALID_RUNNER_INPUT)``; an
interrupt, or any exception raised while the engine runs, propagates after the process group is
killed and scratch is cleaned up; every engine-side outcome is a ``CalculationRecord``.

Subclass hooks (all private; a subclass sets the two class attributes and overrides the rest):

``_engine``
    The record's ``engine`` literal (``"xtb"``, ``"pyscf"``, ``"mace"`` or ``"uma"``).
``_supported_tasks``
    The tasks the engine runs, a subset of ``TASKS``.
``_locate()``
    Returns ``(absolute path | None, location_source, hint)``. ``_locate_executable`` implements
    R6 and R7 and is what a subclass normally calls. ``hint`` is the ``suggested_fix`` text of the
    ``MISSING_OPTIONAL_BACKEND`` record.
``_probe_argv(path)``
    The probe's full argv (``path`` first).
``_read_probe(exit_code, stdout)``
    Returns ``(ok, version | None, extra)``; ``extra`` is a mapping of typed values that joins
    the record's ``settings``.
``_probe_gap(task, extra)``
    Optional. A reason string when the probe shows the task cannot run (R9: ``opt`` without the
    optimiser), which gives ``MISSING_OPTIONAL_BACKEND`` before the engine starts; else ``None``.
``_write_job(scratch, asset, task)``
    Writes the job files into the scratch directory.
``_argv(path, task)``
    The engine's full argv (``path`` first; every later item a relative file name or a flag).
``_parse(scratch, task, exit_code, stdout_text)``
    Returns an ``Outcome``. ``stdout_text`` is the last 16,000 characters of stdout, never the
    whole stream. Only final-state evidence counts (R3).
``_settings()``
    The subclass's typed settings, merged into ``settings`` (thresholds as ``float``, counts as
    ``int``). ``imag_threshold_cm1`` in it sets the ``hess`` imaginary-mode threshold (R12).
``_extra_env()``
    Extra child-environment variables (slice 05's offline switches).
"""

from __future__ import annotations

import math
import os
import re
import shutil
import signal
import subprocess
import tempfile
import time
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from eta_chemkit import __version__
from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode, ErrorPayload
from eta_chemkit.core.frozen import FrozenMap
from eta_chemkit.core.io_xyz import read_xyz
from eta_chemkit.logging.records import CalculationRecord
from eta_chemkit.validators.preflight import PROFILES, preflight
from eta_chemkit.validators.topology_diff import TopologyDiffResult, diff_topology

__all__ = ["Outcome", "RunnerContract", "TASKS"]

TASKS: tuple[str, ...] = ("energy", "gradient", "opt", "hess")

_RUN_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")
_SEVERITY_RANK = {"ERROR": 0, "WARNING": 1, "INFO": 2}

PROBE_TIMEOUT_S = 30.0  # R8
_GRACE_S = 2.0  # R4: SIGTERM grace
_REAP_POLL_S = 0.05  # R4: poll after SIGKILL
_REAP_LIMIT_S = 2.0
_WAIT_POLL_S = 0.01
_TAIL_WINDOW_BYTES = 16_000  # R14
_TAIL_CHARS = 4_000
_SCRATCH_MARK = "<scratch>"
_THREAD_VARIABLES = ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")
_TMP_VARIABLES = ("TMPDIR", "TMP", "TEMP", "PYSCF_TMPDIR")
_OUTPUT_GEOMETRY_PROVENANCE = {
    "xyz_charge_source": "input",
    "xyz_multiplicity_source": "input",
}


@dataclass(frozen=True)
class Outcome:
    """What a parser read from one finished run (R3).

    ``success`` is the engine's documented positive signal for this task, from the final state.
    ``failure`` is ``None``, ``"SCF"``, ``"MAX_STEPS"`` or ``"IMPORT"``, again from final-state
    evidence only. ``gradient`` is n x 3 in hartree/bohr, ``frequencies_cm1`` signed,
    ``output_xyz`` a scratch-relative file name. ``missing`` names the file and value a required
    read could not find.
    """

    success: bool
    failure: str | None = None
    energy_hartree: float | None = None
    gradient: Sequence[Sequence[float]] | None = None
    frequencies_cm1: Sequence[float] | None = None
    output_xyz: str | None = None
    missing: str | None = None


# ---- small helpers -----------------------------------------------------------------------


def _invalid(message: str, *, fix: str | None = None) -> ChemKitError:
    return ChemKitError(
        error_code=ErrorCode.INVALID_RUNNER_INPUT, message=message, suggested_fix=fix
    )


def _payload(
    code: ErrorCode,
    message: str,
    *,
    severity: str = "ERROR",
    measured: float | None = None,
    fix: str | None = None,
) -> ErrorPayload:
    return ErrorPayload(
        error_code=code,
        severity=severity,
        message=message,
        measured_value=measured,
        suggested_fix=fix,
    )


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_real(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _finite(value: Any) -> bool:
    return _is_real(value) and math.isfinite(value)


def _check_int(name: str, value: Any, minimum: int) -> int:
    if not _is_int(value) or value < minimum:
        raise _invalid(f"{name} must be an int >= {minimum}, got {value!r}")
    return int(value)


def _scrub(text: str, paths: Sequence[str]) -> str:
    for path in sorted(paths, key=len, reverse=True):
        if path:
            text = text.replace(path, _SCRATCH_MARK)
    return text


def _sorted_errors(items: Sequence[ErrorPayload]) -> tuple[ErrorPayload, ...]:
    return tuple(sorted(items, key=lambda p: _SEVERITY_RANK[p.severity]))


def _read_tail(path: Path) -> str:
    """The last ``_TAIL_WINDOW_BYTES`` bytes of a file, decoded; never the whole file (R14)."""
    try:
        with open(path, "rb") as handle:
            size = handle.seek(0, os.SEEK_END)
            handle.seek(max(0, size - _TAIL_WINDOW_BYTES))
            data = handle.read(_TAIL_WINDOW_BYTES)
    except OSError:
        return ""
    return data.decode("utf-8", errors="replace")


def _group_alive(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _kill_group(proc: subprocess.Popen[bytes], pgid: int) -> bool:
    """R4: SIGTERM, a 2 s grace, SIGKILL, reap the leader, poll until the group is gone.

    Returns ``True`` when no process of the group answers any more. ``ProcessLookupError`` at any
    step means done. It is safe, and cheap, after a normal exit.
    """
    try:
        os.killpg(pgid, signal.SIGTERM)
    except ProcessLookupError:
        proc.poll()
        return True
    deadline = time.monotonic() + _GRACE_S
    while time.monotonic() < deadline:
        proc.poll()  # reaps the leader, so a dead leader no longer keeps the group visible
        if not _group_alive(pgid):
            return True
        time.sleep(0.02)
    try:
        os.killpg(pgid, signal.SIGKILL)
    except ProcessLookupError:
        proc.poll()
        return True
    try:
        proc.wait(timeout=_REAP_LIMIT_S * 2)
    except subprocess.TimeoutExpired:
        pass
    deadline = time.monotonic() + _REAP_LIMIT_S
    while True:
        if not _group_alive(pgid):
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(_REAP_POLL_S)


class _Job:
    """The mutable facts of one supervised process, filled in as it goes (read by cleanup)."""

    def __init__(self) -> None:
        self.started = False
        self.spawn_error: OSError | None = None
        self.timed_out = False
        self.exit_code: int | None = None
        self.wall_time_s = 0.0
        self.group_gone = True  # nothing started, so nothing alive
        self.pgid: int | None = None


class _Dir:
    """A ``mkdtemp`` directory with R4's ordering: removed only after its group is gone."""

    def __init__(self, root: str | None, prefix: str) -> None:
        try:
            self.path = Path(tempfile.mkdtemp(prefix=prefix, dir=root))
        except OSError as exc:
            raise ChemKitError(
                error_code=ErrorCode.IO_ERROR,
                message=f"cannot create a scratch directory: {exc.strerror or type(exc).__name__}",
            ) from exc
        self.job = _Job()
        self.names = [str(self.path), os.path.realpath(self.path)]

    def dispose(self, *, keep: bool) -> tuple[list[ErrorPayload], str | None]:
        """Remove the directory when allowed; return the warnings and the path left behind."""
        if not self.job.group_gone:
            return (
                [
                    _payload(
                        ErrorCode.IO_ERROR,
                        f"process group {self.job.pgid} still answered after SIGKILL; "
                        "the scratch directory was kept",
                        severity="WARNING",
                    )
                ],
                str(self.path),
            )
        if keep:
            return [], str(self.path)
        try:
            shutil.rmtree(self.path)
        except FileNotFoundError:
            return [], None
        except OSError as exc:
            return (
                [
                    _payload(
                        ErrorCode.IO_ERROR,
                        "could not remove the scratch directory: "
                        f"{exc.strerror or type(exc).__name__}",
                        severity="WARNING",
                    )
                ],
                str(self.path),
            )
        return [], None


@dataclass
class _Draft:
    """Everything a record needs that is known before the status is."""

    run_id: str
    started_at: str
    task: str
    settings: dict[str, Any]
    preflight_profile: str | None
    warnings: list[ErrorPayload]
    engine_version: str | None = None
    executable_path: str | None = None
    command: tuple[str, ...] = ()
    wall_time_s: float = 0.0
    exit_code: int | None = None
    stdout_tail: str = ""
    stderr_tail: str = ""
    scratch_dir: str | None = None


# ---- the contract ------------------------------------------------------------------------


class RunnerContract:
    """The shared run procedure. Subclass it per engine; see the module docstring for the hooks."""

    _engine: str = ""
    _supported_tasks: tuple[str, ...] = TASKS

    def __init__(
        self,
        *,
        timeout_s: float = 3600.0,
        keep_scratch: bool = False,
        scratch_root: str | os.PathLike[str] | None = None,
        threads: int = 1,
        preflight: str | None = "organic",
        preflight_active_bonds: Sequence[tuple[int, int]] = (),
        diff_budget: int = 1_000_000,
    ) -> None:
        if not _is_real(timeout_s) or not math.isfinite(timeout_s) or timeout_s <= 0:
            raise _invalid(f"timeout_s must be a finite number > 0, got {timeout_s!r}")
        if not isinstance(keep_scratch, bool):
            raise _invalid(f"keep_scratch must be a bool, got {keep_scratch!r}")
        if scratch_root is not None:
            try:
                root = os.fspath(scratch_root)
            except TypeError:
                raise _invalid("scratch_root must be a path or None") from None
            if not isinstance(root, str) or not root:
                raise _invalid("scratch_root must be a non-empty path or None")
            scratch_root = os.path.abspath(root)
        self._threads = _check_int("threads", threads, 1)
        if preflight is not None and (not isinstance(preflight, str) or preflight not in PROFILES):
            raise _invalid(
                f"preflight must be None or one of {sorted(PROFILES)}, got {preflight!r}"
            )
        bonds = self._check_active_bonds(preflight_active_bonds)
        self._diff_budget = _check_int("diff_budget", diff_budget, 1)
        self._timeout_s = float(timeout_s)
        self._keep_scratch = keep_scratch
        self._scratch_root = scratch_root
        self._preflight = preflight
        self._active_bonds = bonds

    @staticmethod
    def _check_active_bonds(value: Any) -> tuple[tuple[int, int], ...]:
        if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
            raise _invalid("preflight_active_bonds must be a sequence of (i, j) pairs")
        pairs: list[tuple[int, int]] = []
        for item in value:
            if (
                not isinstance(item, Sequence)
                or isinstance(item, (str, bytes))
                or len(item) != 2
                or not all(_is_int(x) for x in item)
            ):
                raise _invalid(f"preflight_active_bonds holds (int, int) pairs, got {item!r}")
            pairs.append((int(item[0]), int(item[1])))
        return tuple(pairs)

    # ---- hooks a subclass provides ----------------------------------------------------------

    def _locate(self) -> tuple[str | None, str, str]:
        raise NotImplementedError

    def _probe_argv(self, path: str) -> list[str]:
        raise NotImplementedError

    def _read_probe(
        self, exit_code: int, stdout: str
    ) -> tuple[bool, str | None, Mapping[str, Any]]:
        raise NotImplementedError

    def _probe_gap(self, task: str, extra: Mapping[str, Any]) -> str | None:
        return None

    def _write_job(self, scratch: Path, asset: ChemicalAsset, task: str) -> None:
        raise NotImplementedError

    def _argv(self, path: str, task: str) -> list[str]:
        raise NotImplementedError

    def _parse(self, scratch: Path, task: str, exit_code: int, stdout_text: str) -> Outcome:
        raise NotImplementedError

    def _settings(self) -> Mapping[str, Any]:
        return {}

    def _extra_env(self) -> Mapping[str, str]:
        return {}

    # ---- R6 and R7: a helper subclasses call from ``_locate`` -------------------------------

    def _locate_executable(
        self,
        argument: str | os.PathLike[str] | None,
        *,
        env_var: str,
        argument_name: str,
        path_name: str | None = None,
    ) -> tuple[str | None, str, str]:
        """R6's precedence (argument, environment variable, then ``PATH`` if ``path_name``).

        A location with ``/`` is made absolute against the caller's cwd (R7). A bare name is looked
        up on ``PATH`` with empty and ``.`` entries removed, and only when ``path_name`` is given.
        An empty argument or environment value raises ``INVALID_RUNNER_INPUT``.
        """
        hint = (
            f"Pass {argument_name}=<path to the {self._engine} installation> or set the "
            f"environment variable {env_var} to it"
        )
        if path_name is not None:
            hint += f", or put {path_name} on PATH"
        if argument is not None:
            source = "argument"
            raw = self._raw_location(argument, argument_name)
        elif os.environ.get(env_var) is not None:
            source = "env"
            raw = self._raw_location(os.environ[env_var], env_var)
        elif path_name is not None:
            source, raw = "path", path_name
        else:
            return None, "env", hint
        if "/" in raw:
            candidate: str | None = os.path.abspath(raw)
        elif path_name is None:
            raise _invalid(
                f"{argument_name if source == 'argument' else env_var} must be a path containing "
                f"'/', got a bare name; {self._engine} is never searched for on PATH"
            )
        else:
            entries = [
                e for e in os.environ.get("PATH", os.defpath).split(os.pathsep) if e and e != "."
            ]
            found = shutil.which(raw, path=os.pathsep.join(entries)) if entries else None
            candidate = os.path.abspath(found) if found else None
        if candidate is None or not (os.path.isfile(candidate) and os.access(candidate, os.X_OK)):
            return None, source, hint
        return candidate, source, hint

    @staticmethod
    def _raw_location(value: Any, name: str) -> str:
        try:
            text = os.fspath(value)
        except TypeError:
            raise _invalid(f"{name} must be a path, got {type(value).__name__}") from None
        if not isinstance(text, str) or not text:
            raise _invalid(f"{name} must be a non-empty path")
        return text

    # ---- the process group (R4) -------------------------------------------------------------

    def _wait_for_exit(self, proc: subprocess.Popen[bytes], timeout_s: float) -> bool:
        """Wait for the leader; return ``True`` when ``timeout_s`` ran out first."""
        deadline = time.perf_counter() + timeout_s
        while True:
            if proc.poll() is not None:
                return False
            if time.perf_counter() >= deadline:
                return True
            time.sleep(_WAIT_POLL_S)

    def _run_group(
        self, argv: list[str], directory: _Dir, *, env: dict[str, str], timeout_s: float
    ) -> _Job:
        """Run ``argv`` in its own session with files for stdout and stderr (R4).

        The group is killed in a ``finally`` on every exit path, a normal exit included, so the
        interrupt or exception that brought us here is re-raised only after cleanup.
        """
        job = directory.job
        out = open(directory.path / "stdout.txt", "wb")
        err = open(directory.path / "stderr.txt", "wb")
        job.group_gone = False  # alive until a kill confirms otherwise, from before Popen on
        proc: subprocess.Popen[bytes] | None = None
        try:
            started = time.perf_counter()
            try:
                proc = subprocess.Popen(
                    argv,
                    shell=False,
                    start_new_session=True,
                    stdin=subprocess.DEVNULL,
                    stdout=out,
                    stderr=err,
                    cwd=directory.path,
                    env=env,
                )
            except OSError as exc:
                job.spawn_error = exc
                job.group_gone = True  # nothing was started
                return job
            job.started = True
            job.pgid = proc.pid  # a session leader: its group id is its pid
            try:
                job.timed_out = self._wait_for_exit(proc, timeout_s)
            finally:
                job.wall_time_s = time.perf_counter() - started
        finally:
            try:
                if proc is not None:
                    job.group_gone = _kill_group(proc, proc.pid)
                    job.exit_code = proc.returncode
            finally:
                out.close()
                err.close()
        return job

    def _child_env(self, directory: _Dir) -> dict[str, str]:
        """R8: the inherited environment plus the forced CPU, thread and temp variables."""
        tmp = directory.path / "tmp"
        tmp.mkdir(exist_ok=True)
        env = dict(os.environ)
        env["CUDA_VISIBLE_DEVICES"] = ""
        for name in _THREAD_VARIABLES:
            env[name] = str(self._threads)
        for name in _TMP_VARIABLES:
            env[name] = str(tmp)
        env.update(self._extra_env())
        return env

    # ---- run() ------------------------------------------------------------------------------

    def run(
        self, asset: ChemicalAsset, task: str, *, run_id: str | None = None
    ) -> CalculationRecord:
        """Run one job and return its ``CalculationRecord`` (mission 5.5)."""
        # (a) R15: caller faults raise, before anything else happens.
        if not isinstance(asset, ChemicalAsset):
            raise _invalid(f"asset must be a ChemicalAsset, got {type(asset).__name__}")
        if not isinstance(task, str) or task not in TASKS:
            raise _invalid(f"task must be one of {TASKS}, got {task!r}")
        if task not in self._supported_tasks:
            raise _invalid(
                f"{self._engine} does not run the {task!r} task; it runs {self._supported_tasks}"
            )
        if run_id is not None and not (isinstance(run_id, str) and _RUN_ID.fullmatch(run_id)):
            raise _invalid("run_id must be a str matching [A-Za-z0-9._-]{1,64}")
        started_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        settings: dict[str, Any] = dict(self._settings())
        settings.update(
            threads=self._threads,
            timeout_s=self._timeout_s,
            diff_budget=self._diff_budget,
        )
        draft = _Draft(
            run_id=run_id or uuid.uuid4().hex,
            started_at=started_at,
            task=task,
            settings=settings,
            preflight_profile=self._preflight,
            warnings=[],
        )

        # (b) R11: the pre-flight gate. A failed report starts no process at all.
        if self._preflight is not None:
            report = preflight(asset, self._preflight, active_bonds=self._active_bonds)
            if not report.passed:
                return self._record(
                    draft, asset, "PREFLIGHT_FAILED", [*report.errors, *report.warnings]
                )
            draft.warnings.extend(report.warnings)

        # (c) R6, R7: where the engine is. Unresolved starts no process.
        path, source, hint = self._locate()
        draft.settings["location_source"] = source
        if path is None:
            return self._record(
                draft,
                asset,
                "MISSING_OPTIONAL_BACKEND",
                [
                    _payload(
                        ErrorCode.MISSING_OPTIONAL_BACKEND,
                        f"the {self._engine} engine was not found",
                        fix=hint,
                    )
                ],
            )
        draft.executable_path = path

        # (d) the probe, in its own directory, under the same group kill.
        probe = _Dir(self._scratch_root, f"chemkit-{self._engine}-probe-")
        try:
            probe_argv = self._probe_argv(path)
            self._run_group(
                probe_argv, probe, env=self._child_env(probe), timeout_s=PROBE_TIMEOUT_S
            )
            probe_stdout = _read_tail(probe.path / "stdout.txt")
            probe_stderr = _read_tail(probe.path / "stderr.txt")
        finally:
            probe_warnings, probe_kept = probe.dispose(keep=False)
        pjob = probe.job
        draft.warnings.extend(probe_warnings)
        draft.scratch_dir = probe_kept
        ok, version, extra = False, None, {}
        reason = f"the {self._engine} probe could not start"
        if pjob.spawn_error is not None:
            reason += f": {pjob.spawn_error.strerror or type(pjob.spawn_error).__name__}"
        elif pjob.timed_out:
            reason = f"the {self._engine} probe did not finish within {PROBE_TIMEOUT_S:g} s"
        else:
            if pjob.exit_code is None:  # never classify an unreaped leader as exit 0
                reason = f"the {self._engine} probe's exit status could not be read"
            else:
                ok, version, extra = self._read_probe(pjob.exit_code, probe_stdout)
                reason = (
                    f"the {self._engine} probe failed with exit code {pjob.exit_code}"
                    if not ok
                    else ""
                )
            if ok:
                gap = self._probe_gap(task, extra)
                if gap:
                    ok, reason = False, gap
        if not ok:
            draft.command = tuple(probe_argv)
            draft.exit_code = pjob.exit_code
            draft.stdout_tail = probe_stdout
            draft.stderr_tail = probe_stderr
            return self._record(
                draft,
                asset,
                "MISSING_OPTIONAL_BACKEND",
                [_payload(ErrorCode.MISSING_OPTIONAL_BACKEND, reason, fix=hint)],
                scrub=probe.names,
            )
        draft.settings.update(extra)
        draft.engine_version = version
        if version is None:
            draft.warnings.append(
                _payload(
                    ErrorCode.ENGINE_OUTPUT_UNPARSEABLE,
                    f"the {self._engine} version could not be read from the probe",
                    severity="WARNING",
                )
            )

        # (f) scratch, the job, the engine under R4, then classification.
        scratch = _Dir(self._scratch_root, f"chemkit-{self._engine}-")
        result: _Result | None = None
        try:
            result = self._execute(draft, asset, task, path, scratch)
        finally:
            scratch_warnings, kept = scratch.dispose(keep=self._keep_scratch)
        assert result is not None
        draft.warnings.extend(scratch_warnings)
        draft.scratch_dir = kept or draft.scratch_dir
        return self._finish(draft, asset, result, scratch.names)

    def _execute(
        self, draft: _Draft, asset: ChemicalAsset, task: str, path: str, scratch: _Dir
    ) -> _Result:
        env = self._child_env(scratch)
        self._write_job(scratch.path, asset, task)
        argv = self._argv(path, task)
        job = self._run_group(argv, scratch, env=env, timeout_s=self._timeout_s)
        draft.command = tuple(argv)
        draft.wall_time_s = job.wall_time_s
        draft.exit_code = job.exit_code
        stdout_text = _read_tail(scratch.path / "stdout.txt")
        draft.stdout_tail = stdout_text
        draft.stderr_tail = _read_tail(scratch.path / "stderr.txt")
        if job.spawn_error is not None:
            reason = job.spawn_error.strerror or type(job.spawn_error).__name__
            return _Result(
                "RUNTIME_ERROR",
                [_payload(ErrorCode.RUNTIME_ERROR, f"the engine could not start: {reason}")],
            )
        if job.timed_out:
            return _Result(
                "TIMEOUT",
                [
                    _payload(
                        ErrorCode.TIMEOUT,
                        f"the engine ran past timeout_s={self._timeout_s:g} s and was stopped",
                        measured=self._timeout_s,
                    )
                ],
            )
        if job.exit_code is None:  # row 8: an unreaped leader is never exit 0
            return _Result(
                "RUNTIME_ERROR",
                [_payload(ErrorCode.RUNTIME_ERROR, "the engine's exit status could not be read")],
            )
        return self._classify(asset, task, scratch.path, job.exit_code, stdout_text)

    # ---- R3: classification over a parser outcome -------------------------------------------

    def _classify(
        self, asset: ChemicalAsset, task: str, scratch: Path, exit_code: int, stdout_text: str
    ) -> _Result:
        def unparseable(what: str) -> _Result:
            return _Result(
                "RUNTIME_ERROR",
                [_payload(ErrorCode.ENGINE_OUTPUT_UNPARSEABLE, what)],
            )

        try:
            outcome = self._parse(scratch, task, exit_code, stdout_text)
        except Exception as exc:  # a parser fault never becomes a success
            return unparseable(f"the output could not be parsed ({type(exc).__name__})")
        if not isinstance(outcome, Outcome):
            return unparseable("the parser did not return an Outcome")
        if outcome.failure == "IMPORT":  # row 5
            return _Result(
                "MISSING_OPTIONAL_BACKEND",
                [
                    _payload(
                        ErrorCode.MISSING_OPTIONAL_BACKEND,
                        outcome.missing or f"the {self._engine} module could not be imported",
                    )
                ],
            )
        energy = float(outcome.energy_hartree) if _finite(outcome.energy_hartree) else None
        if outcome.failure == "SCF":  # row 6
            return _Result(
                "SCF_FAILED",
                [
                    _payload(
                        ErrorCode.SCF_FAILED, f"the SCF did not converge (exit code {exit_code})"
                    )
                ],
            )
        if outcome.failure == "MAX_STEPS":  # row 7
            result = _Result(
                "MAX_STEPS",
                [
                    _payload(
                        ErrorCode.MAX_STEPS,
                        f"the optimisation stopped at its step limit (exit code {exit_code})",
                    )
                ],
                energy=energy,
            )
            if task == "opt" and outcome.output_xyz is not None:
                geometry = self._read_geometry(asset, scratch, outcome.output_xyz)
                if isinstance(geometry, ChemicalAsset):
                    result.output_asset = geometry
                else:
                    result.extra.append(
                        _payload(
                            ErrorCode.ENGINE_OUTPUT_UNPARSEABLE,
                            f"the last geometry was not used: {geometry}",
                            severity="WARNING",
                        )
                    )
            return result
        if outcome.failure is not None:
            return unparseable(f"the parser reported an unknown failure {outcome.failure!r}")
        if exit_code != 0:  # row 8
            return _Result(
                "RUNTIME_ERROR",
                [_payload(ErrorCode.RUNTIME_ERROR, f"the engine exited with code {exit_code}")],
            )
        if outcome.success is not True:  # row 9: only a real True is a success signal
            what = outcome.missing or "the engine's success signal"
            return unparseable(f"exit 0 without a success signal; missing: {what}")
        # row 10 needs every required value, present and finite.
        if energy is None:
            return unparseable(
                f"required value missing or not finite: {outcome.missing or 'energy'}"
            )
        result = _Result("CONVERGED", [], energy=energy)
        if task == "gradient":
            grad = self._gradient(outcome.gradient, asset.n_atoms)
            if grad is None:
                return unparseable(
                    f"required value missing or malformed: {outcome.missing or 'gradient'}"
                )
            result.max_grad = max(math.sqrt(x * x + y * y + z * z) for x, y, z in grad)
        elif task == "hess":
            freqs = outcome.frequencies_cm1
            if (
                freqs is None
                or isinstance(freqs, (str, bytes))
                or len(freqs) == 0
                or not all(_finite(f) for f in freqs)
            ):
                return unparseable(
                    f"required value missing or malformed: {outcome.missing or 'frequencies'}"
                )
            threshold = float(self._settings().get("imag_threshold_cm1", 10.0))
            result.n_imag = sum(1 for f in freqs if f < -threshold)
        elif task == "opt":
            name = outcome.output_xyz
            if name is None:
                return unparseable(
                    f"required value missing: {outcome.missing or 'the optimised geometry file'}"
                )
            geometry = self._read_geometry(asset, scratch, name)
            if not isinstance(geometry, ChemicalAsset):
                return unparseable(f"the optimised geometry is unusable: {geometry}")
            result.output_asset = geometry
        return result

    @staticmethod
    def _gradient(value: Any, n_atoms: int) -> list[tuple[float, float, float]] | None:
        if value is None or isinstance(value, (str, bytes)) or len(value) != n_atoms:
            return None
        rows: list[tuple[float, float, float]] = []
        for row in value:
            if isinstance(row, (str, bytes)) or len(row) != 3 or not all(_finite(x) for x in row):
                return None
            rows.append((float(row[0]), float(row[1]), float(row[2])))
        return rows

    @staticmethod
    def _read_geometry(asset: ChemicalAsset, scratch: Path, name: str) -> ChemicalAsset | str:
        """R19: the engine's final geometry as a bond-less asset with the input's state."""
        if (
            not isinstance(name, str)
            or not name
            or name != os.path.basename(name)
            or name in (".", "..")
        ):
            return "the geometry file name is not a plain scratch-relative name"
        try:
            read = read_xyz(scratch / name)
        except (ChemKitError, OSError) as exc:
            code = exc.payload.error_code if isinstance(exc, ChemKitError) else "OSError"
            return f"{name} could not be read ({code})"
        if tuple(read.atomic_numbers) != tuple(asset.atomic_numbers):
            return f"{name} does not hold the input's elements in the input's order"
        try:
            return ChemicalAsset.from_symbols(
                asset.symbols,
                read.coords,
                charge=asset.charge,
                multiplicity=asset.multiplicity,
                provenance=dict(_OUTPUT_GEOMETRY_PROVENANCE),
            )
        except ChemKitError as exc:
            return f"{name} gave an invalid structure ({exc.payload.error_code})"

    # ---- record assembly (R10, R14, R19, R21) ------------------------------------------------

    def _finish(
        self, draft: _Draft, asset: ChemicalAsset, result: _Result, paths: Sequence[str]
    ) -> CalculationRecord:
        output = result.output_asset
        diff: TopologyDiffResult | None = None
        extra = list(result.extra)
        if output is not None:  # R21: outside timeout_s and wall_time_s
            try:
                diff = diff_topology(asset, output, bonds="infer", search_budget=self._diff_budget)
            except ChemKitError as exc:
                extra.append(exc.payload.model_copy(update={"severity": "WARNING"}))
        return self._record(
            draft,
            asset,
            result.status,
            [*result.errors, *extra],
            scrub=paths,
            energy=result.energy,
            max_grad=result.max_grad,
            n_imag=result.n_imag,
            output=output,
            diff=diff,
        )

    def _record(
        self,
        draft: _Draft,
        asset: ChemicalAsset,
        status: str,
        errors: Sequence[ErrorPayload],
        *,
        scrub: Sequence[str] = (),
        energy: float | None = None,
        max_grad: float | None = None,
        n_imag: int | None = None,
        output: ChemicalAsset | None = None,
        diff: TopologyDiffResult | None = None,
    ) -> CalculationRecord:
        payloads = []
        for item in [*errors, *draft.warnings]:
            if scrub:
                item = item.model_copy(
                    update={
                        "message": _scrub(item.message, scrub),
                        "suggested_fix": (
                            _scrub(item.suggested_fix, scrub) if item.suggested_fix else None
                        ),
                    }
                )
            payloads.append(item)
        return CalculationRecord(
            run_id=draft.run_id,
            engine=self._engine,
            engine_version=draft.engine_version,
            executable_path=draft.executable_path,
            command=draft.command,
            wall_time_s=draft.wall_time_s,
            status=status,
            energy_hartree=energy,
            max_grad=max_grad,
            n_imag_freqs=n_imag,
            input_asset=asset,
            output_asset=output,
            topology_diff=diff,
            errors=_sorted_errors(payloads),
            task=draft.task,
            settings=FrozenMap(draft.settings),
            started_at=draft.started_at,
            exit_code=draft.exit_code,
            stdout_tail=_scrub(draft.stdout_tail, scrub)[-_TAIL_CHARS:],
            stderr_tail=_scrub(draft.stderr_tail, scrub)[-_TAIL_CHARS:],
            scratch_dir=draft.scratch_dir,
            script_sha256=None,
            preflight_profile=draft.preflight_profile,
            chemkit_version=__version__,
        )


@dataclass
class _Result:
    """A classified outcome before record assembly."""

    status: str
    errors: list[ErrorPayload]
    energy: float | None = None
    max_grad: float | None = None
    n_imag: int | None = None
    output_asset: ChemicalAsset | None = None
    extra: list[ErrorPayload] | None = None

    def __post_init__(self) -> None:
        if self.extra is None:
            self.extra = []
