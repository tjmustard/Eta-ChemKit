"""``CalculationRecord`` and the strict JSONL log (release-0.5.0, slice 01; R1, R13, mission 5.5).

One record is one engine run. ``append_jsonl`` writes one line under an advisory lock;
``read_jsonl`` refuses anything it cannot read exactly, so a log is never half-trusted.
"""

from __future__ import annotations

import fcntl
import json
import math
import os
import re
from datetime import datetime
from typing import Any, Literal

from pydantic import field_serializer, field_validator, model_validator

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.errors import ERROR_CODES, ChemKitError, ErrorCode, ErrorPayload
from eta_chemkit.core.frozen import FrozenMap, FrozenModel
from eta_chemkit.validators.topology_diff import TopologyDiffResult

__all__ = ["CalculationRecord", "STATUSES", "append_jsonl", "read_jsonl"]

STATUSES: tuple[str, ...] = (
    "CONVERGED",
    "SCF_FAILED",
    "MAX_STEPS",
    "TIMEOUT",
    "MISSING_OPTIONAL_BACKEND",
    "RUNTIME_ERROR",
    "PREFLIGHT_FAILED",
)

RECORD_SCHEMA = "ck-record/1"
# ``ck-record/2`` is the schema of a record whose input or output asset carries
# ``formal_charges`` (release-0.6.0, R4); a v0.5.0 reader refuses it as an unknown schema.
RECORD_SCHEMAS: tuple[str, ...] = ("ck-record/1", "ck-record/2")

# The seven codes a runner outcome owns (R1). A PREFLIGHT_FAILED record carries preflight's own
# codes verbatim, so it may carry any registered code except these.
_RUNNER_OUTCOME_CODES: frozenset[str] = frozenset(
    {
        ErrorCode.MISSING_OPTIONAL_BACKEND.value,
        ErrorCode.SCF_FAILED.value,
        ErrorCode.TIMEOUT.value,
        ErrorCode.MAX_STEPS.value,
        ErrorCode.RUNTIME_ERROR.value,
        ErrorCode.ENGINE_OUTPUT_UNPARSEABLE.value,
        ErrorCode.INVALID_RUNNER_INPUT.value,
    }
)

# R1's status-to-codes table, for the ERROR payloads of each non-CONVERGED status.
_ALLOWED_ERROR_CODES: dict[str, frozenset[str]] = {
    "SCF_FAILED": frozenset({ErrorCode.SCF_FAILED.value}),
    "MAX_STEPS": frozenset({ErrorCode.MAX_STEPS.value}),
    "TIMEOUT": frozenset({ErrorCode.TIMEOUT.value}),
    "MISSING_OPTIONAL_BACKEND": frozenset({ErrorCode.MISSING_OPTIONAL_BACKEND.value}),
    "RUNTIME_ERROR": frozenset(
        {ErrorCode.RUNTIME_ERROR.value, ErrorCode.ENGINE_OUTPUT_UNPARSEABLE.value}
    ),
    "PREFLIGHT_FAILED": ERROR_CODES - _RUNNER_OUTCOME_CODES,
}

_RUN_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")
_STARTED_AT = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")
_SEVERITY_RANK = {"ERROR": 0, "WARNING": 1, "INFO": 2}


def _carries_charges(asset: ChemicalAsset | None) -> bool:
    """Whether an asset has ``formal_charges`` set (a tuple of zeros counts)."""
    return asset is not None and asset.formal_charges is not None


class CalculationRecord(FrozenModel):
    """The facts of one engine run, frozen and JSON-serialisable (mission 5.5)."""

    run_id: str
    engine: Literal["xtb", "pyscf", "mace", "uma"]
    engine_version: str | None
    executable_path: str | None
    command: tuple[str, ...]
    wall_time_s: float
    status: Literal[
        "CONVERGED",
        "SCF_FAILED",
        "MAX_STEPS",
        "TIMEOUT",
        "MISSING_OPTIONAL_BACKEND",
        "RUNTIME_ERROR",
        "PREFLIGHT_FAILED",
    ]
    energy_hartree: float | None
    max_grad: float | None
    n_imag_freqs: int | None
    input_asset: ChemicalAsset
    output_asset: ChemicalAsset | None
    topology_diff: TopologyDiffResult | None
    errors: tuple[ErrorPayload, ...]
    record_schema: Literal["ck-record/1", "ck-record/2"] = RECORD_SCHEMA
    task: Literal["energy", "gradient", "opt", "hess"]
    settings: FrozenMap[str, str | int | float | bool]
    started_at: str
    exit_code: int | None
    stdout_tail: str
    stderr_tail: str
    scratch_dir: str | None
    script_sha256: str | None
    preflight_profile: str | None
    chemkit_version: str

    @field_validator("run_id")
    @classmethod
    def _run_id_pattern(cls, value: str) -> str:
        if not _RUN_ID.fullmatch(value):
            raise ValueError("run_id must match [A-Za-z0-9._-]{1,64}")
        return value

    @field_validator("started_at")
    @classmethod
    def _started_at_format(cls, value: str) -> str:
        if not _STARTED_AT.fullmatch(value):
            raise ValueError("started_at must be YYYY-MM-DDTHH:MM:SSZ")
        try:
            datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
        except ValueError as exc:
            raise ValueError(f"started_at is not a real UTC time: {value}") from exc
        return value

    @field_validator("wall_time_s")
    @classmethod
    def _wall_time(cls, value: float) -> float:
        if not math.isfinite(value) or value < 0:
            raise ValueError("wall_time_s must be finite and >= 0")
        return value

    @field_validator("energy_hartree")
    @classmethod
    def _energy(cls, value: float | None) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError("energy_hartree must be finite")
        return value

    @field_validator("max_grad")
    @classmethod
    def _max_grad(cls, value: float | None) -> float | None:
        if value is not None and (not math.isfinite(value) or value < 0):
            raise ValueError("max_grad must be finite and >= 0")
        return value

    @field_validator("n_imag_freqs")
    @classmethod
    def _n_imag(cls, value: int | None) -> int | None:
        if value is not None and value < 0:
            raise ValueError("n_imag_freqs must be >= 0")
        return value

    @field_validator("settings")
    @classmethod
    def _settings_finite(cls, value: FrozenMap[str, Any]) -> FrozenMap[str, Any]:
        for key, item in value.items():
            if isinstance(item, float) and not math.isfinite(item):
                raise ValueError(f"settings[{key!r}] must be finite")
        return value

    @field_serializer("settings")
    def _settings_by_runtime_type(self, value: FrozenMap[str, Any]) -> dict[str, Any]:
        # Dump each value by its runtime type: the declared union order made Pydantic 2.6 write
        # a bool as 1.0 (v0.7.1). Returning Any values keeps bool, int, float and str exact.
        return dict(value)

    @model_validator(mode="after")
    def _invariants(self) -> CalculationRecord:
        derived = (
            "ck-record/2"
            if _carries_charges(self.input_asset) or _carries_charges(self.output_asset)
            else "ck-record/1"
        )
        if "record_schema" not in self.model_fields_set:
            # Left out by the caller: take the value the assets imply (R4). Not a
            # before-validator: one would hand JSON input to the strict fields as Python
            # lists, which strict mode refuses.
            object.__setattr__(self, "record_schema", derived)
        elif self.record_schema != derived:
            raise ValueError(
                f"record_schema {self.record_schema!r} does not match its assets;"
                f" they imply {derived!r}"
            )
        self._check_status_codes()
        self._check_assets()
        if self.n_imag_freqs is not None and self.task != "hess":
            raise ValueError("n_imag_freqs is set for the hess task only")
        ranks = [_SEVERITY_RANK[p.severity] for p in self.errors]
        if ranks != sorted(ranks):
            raise ValueError("errors must be ordered ERROR, then WARNING, then INFO")
        return self

    def _check_status_codes(self) -> None:
        error_codes = [p.error_code for p in self.errors if p.severity == "ERROR"]
        if self.status == "CONVERGED":
            if error_codes:
                raise ValueError("a CONVERGED record carries no ERROR payload")
            if self.energy_hartree is None:
                raise ValueError("a CONVERGED record needs energy_hartree")
            return
        if not error_codes:
            raise ValueError(f"a {self.status} record needs at least one ERROR payload")
        allowed = _ALLOWED_ERROR_CODES[self.status]
        for code in error_codes:
            if code not in allowed:
                raise ValueError(f"error code {code} is not allowed under status {self.status}")

    def _check_assets(self) -> None:
        if self.output_asset is not None and self.task != "opt":
            raise ValueError("output_asset is set for the opt task only")
        if self.topology_diff is not None and self.output_asset is None:
            raise ValueError("topology_diff needs an output_asset")
        if self.task == "opt" and self.status == "CONVERGED":
            if self.output_asset is None:
                raise ValueError("a CONVERGED opt record needs an output_asset")
        if self.output_asset is not None and (
            tuple(self.output_asset.symbols) != tuple(self.input_asset.symbols)
        ):
            raise ValueError("output_asset must have the input's symbols in the same order")


# ---- JSONL (R13) -----------------------------------------------------------------------


def _basename(path: Any) -> str:
    return os.path.basename(os.fspath(path)) or "<path>"


def _path(path: Any) -> str:
    try:
        return os.fspath(path)
    except TypeError:
        raise ChemKitError(
            error_code=ErrorCode.IO_ERROR,
            message=f"path must be a str or os.PathLike, got {type(path).__name__}",
        ) from None


def _io_error(action: str, path: str, exc: OSError) -> ChemKitError:
    reason = exc.strerror or type(exc).__name__
    return ChemKitError(
        error_code=ErrorCode.IO_ERROR,
        message=f"cannot {action} {_basename(path)}: {reason}",
    )


def append_jsonl(record: CalculationRecord, path: str | os.PathLike[str]) -> None:
    """Append one record as one ``\\n``-terminated UTF-8 line, under ``flock(LOCK_EX)``.

    The line goes out in one ``os.write`` on an ``O_APPEND`` descriptor (looping only on a short
    write). There is no ``fsync``: a crash can lose the last line, and ``read_jsonl`` reports a
    torn one.
    """
    if not isinstance(record, CalculationRecord):
        raise ChemKitError(
            error_code=ErrorCode.INVALID_RECORD,
            message=f"append_jsonl takes a CalculationRecord, got {type(record).__name__}",
        )
    target = _path(path)
    data = (record.model_dump_json() + "\n").encode("utf-8")
    try:
        fd = os.open(target, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    except OSError as exc:
        raise _io_error("open", target, exc) from exc
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        try:
            view = memoryview(data)
            while view:
                written = os.write(fd, view)
                view = view[written:]
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
    except OSError as exc:
        raise _io_error("append to", target, exc) from exc
    finally:
        os.close(fd)


def _bad_line(number: int, why: str, fix: str | None = None) -> ChemKitError:
    return ChemKitError(
        error_code=ErrorCode.INVALID_RECORD,
        message=f"line {number}: {why}",
        suggested_fix=fix,
    )


def read_jsonl(path: str | os.PathLike[str]) -> tuple[CalculationRecord, ...]:
    """Read a log written by ``append_jsonl``; strict, in file order.

    A malformed line, a validation failure, an unknown ``record_schema``, an empty line or a
    final line without ``\\n`` raises ``INVALID_RECORD`` naming the 1-based line. An empty file
    returns ``()``.
    """
    target = _path(path)
    try:
        with open(target, "rb") as handle:
            data = handle.read()
    except OSError as exc:
        raise _io_error("read", target, exc) from exc
    if not data:
        return ()
    lines = data.split(b"\n")
    torn = lines.pop() != b""  # the piece after the last "\n"; empty when the file is terminated
    if torn:
        lines.append(data[data.rfind(b"\n") + 1 :])
    records: list[CalculationRecord] = []
    for number, raw in enumerate(lines, start=1):
        if torn and number == len(lines):
            raise _bad_line(
                number,
                "the final line has no newline; a write was cut short",
                f"truncate the file to remove the incomplete final line {number}",
            )
        if not raw:
            raise _bad_line(number, "empty line")
        try:
            text = raw.decode("utf-8")
            loaded = json.loads(text)
        except (UnicodeDecodeError, ValueError) as exc:
            raise _bad_line(number, f"not valid JSON ({type(exc).__name__})") from None
        if not isinstance(loaded, dict):
            raise _bad_line(number, "a record must be a JSON object")
        schema = loaded.get("record_schema")
        if not isinstance(schema, str) or schema not in RECORD_SCHEMAS:
            raise _bad_line(
                number,
                f"unknown record_schema {schema!r}; this reader understands"
                f" {' and '.join(repr(s) for s in RECORD_SCHEMAS)} only",
            )
        try:
            records.append(CalculationRecord.model_validate_json(text))
        except ValueError as exc:
            raise _bad_line(number, f"not a valid CalculationRecord ({schema}): {exc}") from None
    return tuple(records)
