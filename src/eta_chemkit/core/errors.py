"""The registered error taxonomy: codes, the structured payload and the one exception type."""

from __future__ import annotations

from enum import StrEnum
from typing import Any, Literal

from pydantic import field_validator

from eta_chemkit.core.frozen import FrozenModel


class ErrorCode(StrEnum):
    """Registered error codes. Values are literal strings equal to the member name (R15)."""

    # v0.1.0
    INVALID_ELEMENT = "INVALID_ELEMENT"
    SYMBOL_NUMBER_MISMATCH = "SYMBOL_NUMBER_MISMATCH"
    LENGTH_MISMATCH = "LENGTH_MISMATCH"
    EMPTY_ASSET = "EMPTY_ASSET"
    NON_FINITE_COORDINATE = "NON_FINITE_COORDINATE"
    INVALID_MULTIPLICITY = "INVALID_MULTIPLICITY"
    INVALID_CHARGE = "INVALID_CHARGE"
    INVALID_BOND = "INVALID_BOND"
    INVALID_ATOM_MAP = "INVALID_ATOM_MAP"
    INVALID_PERMUTATION = "INVALID_PERMUTATION"
    XYZ_PARSE_ERROR = "XYZ_PARSE_ERROR"
    XYZ_WRITE_ERROR = "XYZ_WRITE_ERROR"
    IO_ERROR = "IO_ERROR"
    # reserved by the Master Handoff section 2 rule 5 for v0.5.0
    MISSING_OPTIONAL_BACKEND = "MISSING_OPTIONAL_BACKEND"
    SCF_FAILED = "SCF_FAILED"
    TIMEOUT = "TIMEOUT"
    # v0.2.0
    INVALID_ATOM_INDEX = "INVALID_ATOM_INDEX"
    INVALID_GEOMETRY_INPUT = "INVALID_GEOMETRY_INPUT"
    DEGENERATE_GEOMETRY = "DEGENERATE_GEOMETRY"
    MISSING_ELEMENT_DATA = "MISSING_ELEMENT_DATA"
    CORE_MISMATCH = "CORE_MISMATCH"
    INVALID_ELEMENT_DATA = "INVALID_ELEMENT_DATA"
    # v0.3.0
    INVALID_ZMATRIX = "INVALID_ZMATRIX"
    NO_CUTTABLE_BOND = "NO_CUTTABLE_BOND"
    INVALID_SCAN_DEFINITION = "INVALID_SCAN_DEFINITION"
    RING_CLOSURE_STRAIN = "RING_CLOSURE_STRAIN"
    CUT_BOND_FALLBACK = "CUT_BOND_FALLBACK"
    ISOLATED_ATOM = "ISOLATED_ATOM"
    # v0.4.0: pre-flight validation and topology diff
    INVALID_VALIDATION_INPUT = "INVALID_VALIDATION_INPUT"
    NUCLEAR_CLASH = "NUCLEAR_CLASH"
    CHARGE_MULTIPLICITY_MISMATCH = "CHARGE_MULTIPLICITY_MISMATCH"
    REPORT_TRUNCATED = "REPORT_TRUNCATED"
    VALENCE_EXCEEDED = "VALENCE_EXCEEDED"
    VDW_CLASH = "VDW_CLASH"
    METAL_IN_ORGANIC_PROFILE = "METAL_IN_ORGANIC_PROFILE"
    COORDINATION_IMPLAUSIBLE = "COORDINATION_IMPLAUSIBLE"
    ACTIVE_BOND_OUT_OF_RANGE = "ACTIVE_BOND_OUT_OF_RANGE"
    ATOMS_RELABELED = "ATOMS_RELABELED"
    BOND_BROKEN = "BOND_BROKEN"
    BOND_FORMED = "BOND_FORMED"
    BOND_ORDER_CHANGED = "BOND_ORDER_CHANGED"
    TOPOLOGY_CHANGED = "TOPOLOGY_CHANGED"
    COMPOSITION_CHANGED = "COMPOSITION_CHANGED"
    CHARGE_STATE_CHANGED = "CHARGE_STATE_CHANGED"
    FRAGMENT_COUNT_CHANGED = "FRAGMENT_COUNT_CHANGED"
    STEREO_INVERTED = "STEREO_INVERTED"
    TOPOLOGY_SEARCH_LIMIT = "TOPOLOGY_SEARCH_LIMIT"
    # v0.5.0: calculation records and the runner contract
    MAX_STEPS = "MAX_STEPS"
    RUNTIME_ERROR = "RUNTIME_ERROR"
    ENGINE_OUTPUT_UNPARSEABLE = "ENGINE_OUTPUT_UNPARSEABLE"
    INVALID_RUNNER_INPUT = "INVALID_RUNNER_INPUT"
    INVALID_RECORD = "INVALID_RECORD"
    # v0.6.0: adapters
    INVALID_ADAPTER_INPUT = "INVALID_ADAPTER_INPUT"
    INVALID_SMILES = "INVALID_SMILES"
    EMBED_FAILED = "EMBED_FAILED"
    UNSUPPORTED_STRUCTURE = "UNSUPPORTED_STRUCTURE"


ERROR_CODES: frozenset[str] = frozenset(member.value for member in ErrorCode)


class ErrorPayload(FrozenModel):
    """The structured content of a ``ChemKitError``."""

    error_code: str
    severity: Literal["ERROR", "WARNING", "INFO"] = "ERROR"
    message: str
    offending_atom_indices: tuple[int, ...] = ()
    measured_value: float | None = None
    expected_range: str | None = None
    suggested_fix: str | None = None

    @field_validator("error_code", mode="before")
    @classmethod
    def _registered_code(cls, value: Any) -> Any:
        if isinstance(value, ErrorCode):
            return value.value
        if isinstance(value, str) and value in ERROR_CODES:
            return value
        raise ValueError(f"unregistered error_code: {value!r}")


class ChemKitError(Exception):
    """Raised for every domain failure; subclasses ``Exception``, not ``ValueError`` (D-2)."""

    payload: ErrorPayload

    def __init__(self, payload: ErrorPayload | None = None, /, **fields: Any) -> None:
        if payload is None:
            payload = ErrorPayload(**fields)
        elif not isinstance(payload, ErrorPayload):
            raise TypeError(
                "the positional argument of ChemKitError must be an ErrorPayload, "
                f"got {type(payload).__name__}; pass keyword fields instead"
            )
        elif fields:
            raise TypeError("pass either a payload or keyword fields, not both")
        self.payload = payload
        super().__init__(payload)

    def __str__(self) -> str:
        return f"[{self.payload.error_code}] {self.payload.message}"
