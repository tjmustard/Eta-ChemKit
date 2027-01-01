"""``preflight``: check a structure before a calculation is spent on it.

Tier 1 needs no bond graph: construction faults, nuclear clashes and charge/multiplicity parity.
Tier 2 (the graph checks) is an empty hook in this slice. A chemistry fault is reported, never
raised; only a caller fault raises (mission release-0.4.0, R7).
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from numbers import Integral, Real
from typing import Any, Literal

import numpy as np
from pydantic import ValidationError, model_validator

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode, ErrorPayload
from eta_chemkit.core.frozen import FrozenModel
from eta_chemkit.geom.mapping import BOND_RULES

__all__ = ["PROFILES", "ValidationReport", "preflight"]

PROFILES: tuple[str, ...] = ("organic", "organometallic", "ts_guess")

_MAX_PER_CODE = 50  # payloads kept per code; the rest are counted in one REPORT_TRUNCATED (R11)
_CLASH_DISTANCE = 0.50  # angstrom: a pair closer than this is a NUCLEAR_CLASH
_CLASH_D2 = 0.25  # the square of the above, compared with squared distances
_CLASH_ROWS = 128  # rows of the pair matrix held at once: memory is O(128 * n)

# Construction faults that are reported as the only error (R7 step 2).
_REPORTED_CONSTRUCTION = frozenset(
    {
        ErrorCode.EMPTY_ASSET.value,
        ErrorCode.NON_FINITE_COORDINATE.value,
        ErrorCode.LENGTH_MISMATCH.value,
        ErrorCode.SYMBOL_NUMBER_MISMATCH.value,
        ErrorCode.INVALID_ELEMENT.value,
        ErrorCode.INVALID_CHARGE.value,
        ErrorCode.INVALID_MULTIPLICITY.value,
        ErrorCode.INVALID_BOND.value,
    }
)


class ValidationReport(FrozenModel):
    """The outcome of ``preflight``.

    ``errors`` holds ERROR payloads only and ``warnings`` the WARNING and INFO ones, each in the
    fixed check order with each code sorted by its atom indices. ``tiers_run`` is ``(1,)`` or
    ``(1, 2)``. ``bond_source`` is ``"asset"``, a ``BOND_RULES`` key, or ``None`` when Tier 2 did
    not run.
    """

    passed: bool
    profile: str
    errors: tuple[ErrorPayload, ...]
    warnings: tuple[ErrorPayload, ...]
    tiers_run: tuple[int, ...]
    bond_source: str | None

    @model_validator(mode="after")
    def _consistent(self) -> ValidationReport:
        if self.passed != (len(self.errors) == 0):
            raise ValueError("passed must equal (len(errors) == 0)")
        if any(p.severity != "ERROR" for p in self.errors):
            raise ValueError("errors may hold ERROR payloads only")
        if any(p.severity == "ERROR" for p in self.warnings):
            raise ValueError("warnings may hold WARNING and INFO payloads only")
        return self


def _invalid(message: str) -> ChemKitError:
    return ChemKitError(error_code=ErrorCode.INVALID_VALIDATION_INPUT, message=message)


def _is_real(value: Any) -> bool:
    return isinstance(value, Real) and not isinstance(value, bool)


def _is_int(value: Any) -> bool:
    return isinstance(value, Integral) and not isinstance(value, bool)


def _check_arguments(
    asset: Any,
    profile: Any,
    active_bonds: Any,
    active_bond_range: Any,
    bonds: Any,
    rule: Any,
    scale: Any,
) -> tuple[tuple[int, int], ...]:
    """R7 step 1: every argument fault that needs no atom count. Returns the active pairs."""
    if not isinstance(profile, str) or profile not in PROFILES:
        raise _invalid(f"profile must be one of {PROFILES}, got {profile!r}")
    if not isinstance(bonds, str) or bonds not in ("infer", "asset"):
        raise _invalid(f"bonds must be 'infer' or 'asset', got {bonds!r}")
    if not isinstance(rule, str) or rule not in BOND_RULES:
        raise _invalid(f"rule must be one of {sorted(BOND_RULES)}, got {rule!r}")
    if scale is not None and not (_is_real(scale) and math.isfinite(scale) and scale > 0):
        raise _invalid(f"scale must be None or a positive finite real, got {scale!r}")
    if (
        isinstance(active_bond_range, str)
        or not isinstance(active_bond_range, Sequence)
        or len(active_bond_range) != 2
        or not all(_is_real(v) and math.isfinite(v) for v in active_bond_range)
        or not 0 < active_bond_range[0] <= active_bond_range[1]
    ):
        raise _invalid(
            f"active_bond_range must be two finite reals with 0 < lo <= hi, got {active_bond_range!r}"
        )
    if isinstance(active_bonds, str) or not isinstance(active_bonds, Sequence):
        raise _invalid(f"active_bonds must be a sequence of integer pairs, got {active_bonds!r}")
    pairs: list[tuple[int, int]] = []
    seen: set[tuple[int, int]] = set()
    for item in active_bonds:
        if (
            isinstance(item, str)
            or not isinstance(item, Sequence)
            or len(item) != 2
            or not all(_is_int(v) for v in item)
        ):
            raise _invalid(f"active_bonds entries must be pairs of integers, got {item!r}")
        i, j = int(item[0]), int(item[1])
        if i == j:
            raise _invalid(f"active_bonds entry joins an atom to itself: ({i}, {j})")
        key = (min(i, j), max(i, j))
        if key in seen:
            raise _invalid(f"active_bonds lists the pair {key} twice")
        seen.add(key)
        pairs.append((i, j))
    if profile == "ts_guess" and not pairs:
        raise _invalid("active_bonds is required and must be non-empty under profile 'ts_guess'")
    if profile != "ts_guess" and pairs:
        raise _invalid(f"active_bonds is only allowed under profile 'ts_guess', not {profile!r}")
    if not isinstance(asset, (ChemicalAsset, Mapping)):
        raise _invalid(
            f"asset must be a ChemicalAsset or a mapping of its fields, got {type(asset).__name__}"
        )
    return tuple(pairs)


def _clash_pass(asset: ChemicalAsset) -> tuple[list[ErrorPayload], int]:
    """Count the pairs closer than 0.50 A and build payloads for the first ``_MAX_PER_CODE``.

    Works in row blocks of squared distances. A block is counted first; payloads are built only
    while fewer than ``_MAX_PER_CODE`` are kept, so a collapsed geometry never materialises its
    clashing pairs. Rows are visited in order and columns ascend within a row, so the kept pairs
    are the first ones by ``(i, j)``. Returns the payloads and the number of pairs in all.
    """
    xyz = asset.coords_array()
    n = xyz.shape[0]
    cols = np.arange(n)
    kept: list[ErrorPayload] = []
    total = 0
    for start in range(0, n - 1, _CLASH_ROWS):
        stop = min(start + _CLASH_ROWS, n - 1)  # the last atom has no partner above it
        rows = np.arange(start, stop)
        d2 = np.zeros((stop - start, n), dtype=np.float64)
        for axis in range(3):
            diff = xyz[start:stop, axis][:, None] - xyz[None, :, axis]
            d2 += diff * diff
        hits = (d2 < _CLASH_D2) & (cols[None, :] > rows[:, None])
        per_row = hits.sum(axis=1)
        total += int(per_row.sum())
        if len(kept) >= _MAX_PER_CODE or not per_row.any():
            continue
        for local in np.flatnonzero(per_row):
            need = _MAX_PER_CODE - len(kept)
            if need <= 0:
                break
            i = start + int(local)
            for j in np.flatnonzero(hits[local])[:need]:
                d = math.sqrt(float(d2[local, j]))
                kept.append(
                    ErrorPayload(
                        error_code=ErrorCode.NUCLEAR_CLASH,
                        message=f"atoms {i} and {int(j)} are {d:.3f} A apart",
                        offending_atom_indices=(i, int(j)),
                        measured_value=d,
                        expected_range=f">= {_CLASH_DISTANCE:.2f} A",
                        suggested_fix="check the geometry for overlapping atoms",
                    )
                )
    return kept, total


def _parity(asset: ChemicalAsset) -> ErrorPayload | None:
    """One ``CHARGE_MULTIPLICITY_MISMATCH`` when ``(charge, multiplicity)`` cannot be met (US4)."""
    n_e = sum(asset.atomic_numbers) - asset.charge
    unpaired = asset.multiplicity - 1
    if n_e < 0 or (n_e - unpaired) % 2 != 0 or unpaired > n_e:
        return ErrorPayload(
            error_code=ErrorCode.CHARGE_MULTIPLICITY_MISMATCH,
            message=(
                f"charge {asset.charge} and multiplicity {asset.multiplicity} are impossible "
                f"with {n_e} electrons"
            ),
            measured_value=float(n_e),
            expected_range="n_e >= multiplicity - 1 and n_e - (multiplicity - 1) even",
            suggested_fix="check the charge and the multiplicity",
        )
    return None


def _truncation(code: ErrorCode, total: int) -> ErrorPayload:
    omitted = total - _MAX_PER_CODE
    return ErrorPayload(
        error_code=ErrorCode.REPORT_TRUNCATED,
        severity="INFO",
        message=f"{omitted} further {code.value} finding(s) are not listed; {_MAX_PER_CODE} shown",
        measured_value=float(omitted),
    )


def _tier_2(asset: ChemicalAsset, bonds: str, rule: str) -> tuple[list[ErrorPayload], str]:
    """Tier 2 hook: no checks yet (slices 02, 03 and 08 add them). Names the bond source."""
    return [], ("asset" if bonds == "asset" else rule)


def _report(
    profile: str,
    payloads: Sequence[ErrorPayload],
    tiers_run: tuple[int, ...],
    bond_source: str | None,
) -> ValidationReport:
    errors = tuple(p for p in payloads if p.severity == "ERROR")
    warnings = tuple(p for p in payloads if p.severity != "ERROR")
    return ValidationReport(
        passed=not errors,
        profile=profile,
        errors=errors,
        warnings=warnings,
        tiers_run=tiers_run,
        bond_source=bond_source,
    )


def preflight(
    asset: ChemicalAsset | Mapping[str, Any],
    profile: str = "organic",
    *,
    active_bonds: Sequence[tuple[int, int]] = (),
    active_bond_range: tuple[float, float] = (1.40, 2.60),
    bonds: Literal["infer", "asset"] = "infer",
    rule: str = "cordero_scaled",
    scale: float | None = None,
) -> ValidationReport:
    """Check ``asset`` against ``profile`` and return a ``ValidationReport``.

    A chemistry fault is reported in the report, never raised. A caller fault raises
    ``ChemKitError``: ``INVALID_VALIDATION_INPUT`` for a bad argument (or a mapping of the wrong
    types) and ``INVALID_ATOM_INDEX`` for an ``active_bonds`` index outside the asset. A mapping
    that fails the asset's own checks is reported as the only error, with Tier 2 not run.
    """
    _check_arguments(asset, profile, active_bonds, active_bond_range, bonds, rule, scale)

    if isinstance(asset, ChemicalAsset):
        built = asset
    else:
        try:
            built = ChemicalAsset.model_validate(asset)
        except ChemKitError as err:
            if err.payload.error_code not in _REPORTED_CONSTRUCTION:
                raise
            return _report(profile, [err.payload], (1,), None)
        except ValidationError as err:
            first = err.errors()[0]
            where = ".".join(str(part) for part in first["loc"]) or "asset"
            raise _invalid(f"asset is not a valid ChemicalAsset ({where}): {first['msg']}") from err

    n = built.n_atoms
    outside = sorted({k for pair in active_bonds for k in pair if not 0 <= k < n})
    if outside:
        raise ChemKitError(
            error_code=ErrorCode.INVALID_ATOM_INDEX,
            message=f"active_bonds index outside 0..{n - 1}: {outside}",
            offending_atom_indices=tuple(outside),
            expected_range=f"0 <= index < {n}",
        )

    payloads: list[ErrorPayload] = []
    truncated: list[ErrorPayload] = []

    clashes, clash_total = _clash_pass(built)
    payloads.extend(clashes)
    if clash_total > _MAX_PER_CODE:
        truncated.append(_truncation(ErrorCode.NUCLEAR_CLASH, clash_total))

    parity = _parity(built)
    if parity is not None:
        payloads.append(parity)

    tiers_run: tuple[int, ...] = (1,)
    bond_source: str | None = None
    if clash_total == 0:  # R7 step 5: a clash stops Tier 2; a parity failure does not
        tier_2, bond_source = _tier_2(built, bonds, rule)
        payloads.extend(tier_2)
        tiers_run = (1, 2)

    payloads.extend(truncated)  # REPORT_TRUNCATED closes the fixed check order
    return _report(profile, payloads, tiers_run, bond_source)
