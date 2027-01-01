"""``preflight``: check a structure before a calculation is spent on it.

Tier 1 needs no bond graph: construction faults, nuclear clashes and charge/multiplicity parity.
Tier 2 builds the bond graph (``bonds``, ``rule``, ``scale``) and runs the structure checks:
``METAL_IN_ORGANIC_PROFILE``, ``ACTIVE_BOND_OUT_OF_RANGE``, ``VALENCE_EXCEEDED`` and
``COORDINATION_IMPLAUSIBLE``. A
chemistry fault is reported, never raised; only a caller fault raises (mission release-0.4.0, R7).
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
from eta_chemkit.geom._graph import METAL_Z
from eta_chemkit.geom.mapping import BOND_RULES, infer_bonds
from eta_chemkit.validators._valence import VALENCE, valence_severity

__all__ = ["PROFILES", "ValidationReport", "preflight"]

PROFILES: tuple[str, ...] = ("organic", "organometallic", "ts_guess")

_MAX_PER_CODE = (
    50  # payloads kept per code; the rest are counted in one REPORT_TRUNCATED (R11)
)
_CLASH_DISTANCE = 0.50  # angstrom: a pair closer than this is a NUCLEAR_CLASH
_CLASH_D2 = 0.25  # the square of the above, compared with squared distances
_CLASH_ROWS = 128  # rows of the pair matrix held at once: memory is O(128 * n)
_MAX_SITES = 12  # a metal with more haptic sites than this is implausible (R13)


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
    if scale is not None and not (
        _is_real(scale) and math.isfinite(scale) and scale > 0
    ):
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
        raise _invalid(
            f"active_bonds must be a sequence of integer pairs, got {active_bonds!r}"
        )
    pairs: list[tuple[int, int]] = []
    seen: set[tuple[int, int]] = set()
    for item in active_bonds:
        if (
            isinstance(item, str)
            or not isinstance(item, Sequence)
            or len(item) != 2
            or not all(_is_int(v) for v in item)
        ):
            raise _invalid(
                f"active_bonds entries must be pairs of integers, got {item!r}"
            )
        i, j = int(item[0]), int(item[1])
        if i == j:
            raise _invalid(f"active_bonds entry joins an atom to itself: ({i}, {j})")
        key = (min(i, j), max(i, j))
        if key in seen:
            raise _invalid(f"active_bonds lists the pair {key} twice")
        seen.add(key)
        pairs.append((i, j))
    if bonds == "infer" and scale is not None and BOND_RULES[rule].form == "additive":
        raise _invalid(f"scale must be None under rule {rule!r}, which takes no scale")
    if profile == "ts_guess" and not pairs:
        raise _invalid(
            "active_bonds is required and must be non-empty under profile 'ts_guess'"
        )
    if profile != "ts_guess" and pairs:
        raise _invalid(
            f"active_bonds is only allowed under profile 'ts_guess', not {profile!r}"
        )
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


def _graph(
    asset: ChemicalAsset, bonds: str, rule: str, scale: float | None
) -> tuple[set[tuple[int, int]] | None, ErrorPayload | None]:
    """The bond graph as ``(i, j)`` pairs with ``i < j``, or the ERROR payload of a failed inference.

    An ``infer_bonds`` failure (for example ``MISSING_ELEMENT_DATA``) is a fact about the structure
    under the chosen rule, so it is reported and there is no fallback to another rule.
    """
    if bonds == "asset":
        return {(b.i, b.j) for b in asset.bonds}, None
    try:
        return {(b.i, b.j) for b in infer_bonds(asset, scale, rule=rule)}, None
    except ChemKitError as err:
        return None, err.payload


def _haptic_sites(
    edges: set[tuple[int, int]], metal: int, metals: frozenset[int]
) -> int:
    """The number of sites of ``metal``: one per metal neighbour, plus one per connected set of
    contact atoms (non-metal neighbours joined by graph edges that avoid every metal)."""
    contacts: set[int] = set()
    partners = 0
    for i, j in edges:
        if metal not in (i, j):
            continue
        other = j if i == metal else i
        if other in metals:
            partners += 1
        else:
            contacts.add(other)
    parent = {c: c for c in contacts}

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i, j in edges:
        if i in contacts and j in contacts:
            parent[find(i)] = find(j)
    return partners + len({find(c) for c in contacts})


def _valence_findings(
    asset: ChemicalAsset,
    edges: set[tuple[int, int]],
    bonds: str,
    profile: str,
    metals: frozenset[int],
) -> list[ErrorPayload]:
    """``VALENCE_EXCEEDED`` payloads sorted by atom index (R5).

    The count is the sum of bond orders over the counted edges: 1 per edge under ``bonds="infer"``,
    the asset's orders under ``"asset"``. A bond to a metal is not counted for a non-metal under
    ``organometallic`` and ``ts_guess``. Metals and elements outside the table are not checked.
    """
    zs = asset.atomic_numbers
    orders = {(b.i, b.j): b.order for b in asset.bonds} if bonds == "asset" else {}
    skip_metal = profile != "organic"
    count = [0.0] * len(zs)
    for i, j in edges:
        if skip_metal and (i in metals or j in metals):
            continue
        order = orders.get((i, j), 1.0)
        count[i] += order
        count[j] += order
    found: list[ErrorPayload] = []
    for i, z in enumerate(zs):
        if i in metals or z not in VALENCE:
            continue
        severity = valence_severity(
            z, count[i], infer=bonds == "infer", ts_guess=profile == "ts_guess"
        )
        if severity is None:
            continue
        neutral, charged = VALENCE[z]
        limit = (
            f"<= {neutral}"
            if charged == neutral
            else f"<= {neutral} (<= {charged} if charged)"
        )
        message = f"atom {i} ({asset.symbols[i]}) has bond-order sum {count[i]:g}, above {neutral}"
        if z == 5 and bonds == "infer" and count[i] > charged:
            message += "; possible multicentre 3c-2e bonding, inferred bonds"
        found.append(
            ErrorPayload(
                error_code=ErrorCode.VALENCE_EXCEEDED,
                severity=severity,
                message=message,
                offending_atom_indices=(i,),
                measured_value=count[i],
                expected_range=limit,
                suggested_fix="check the bonds, the charge and the geometry",
            )
        )
    return found


def _tier_2(
    asset: ChemicalAsset,
    profile: str,
    active: tuple[tuple[int, int], ...],
    bonds: str,
    rule: str,
    scale: float | None,
    active_bond_range: tuple[float, float],
) -> tuple[list[ErrorPayload], list[ErrorPayload], str]:
    """Tier 2: the graph, then the structure checks in the fixed order (mission 5.4).

    Returns the payloads, the ``REPORT_TRUNCATED`` payloads for the caller to append last, and
    the bond source. Slice 08 adds the vdW clash at its place in the order.
    """
    source = "asset" if bonds == "asset" else rule
    edges, failure = _graph(asset, bonds, rule, scale)
    if edges is None:
        return [failure], [], source  # the graph failed: Tier 2 stops
    payloads: list[ErrorPayload] = []
    truncated: list[ErrorPayload] = []
    zs = asset.atomic_numbers
    metals = frozenset(i for i, z in enumerate(zs) if z in METAL_Z)

    if profile == "organic" and metals:
        listed = sorted(metals)
        payloads.append(
            ErrorPayload(
                error_code=ErrorCode.METAL_IN_ORGANIC_PROFILE,
                severity="WARNING",
                message=f"metal atoms {listed} are present under the organic profile",
                offending_atom_indices=tuple(listed),
                suggested_fix="use profile 'organometallic'",
            )
        )

    if profile == "ts_guess":
        lo, hi = active_bond_range
        pairs = sorted({(min(i, j), max(i, j)) for i, j in active})
        xyz = asset.coords_array()
        bad = []
        for i, j in pairs:
            d = float(np.linalg.norm(xyz[i] - xyz[j]))
            if not lo <= d <= hi:
                bad.append((i, j, d))
        for i, j, d in bad[:_MAX_PER_CODE]:
            payloads.append(
                ErrorPayload(
                    error_code=ErrorCode.ACTIVE_BOND_OUT_OF_RANGE,
                    message=f"active pair ({i}, {j}) is {d:.3f} A apart, outside [{lo}, {hi}] A",
                    offending_atom_indices=(i, j),
                    measured_value=d,
                    expected_range=f"[{lo}, {hi}] A",
                    suggested_fix="move the atoms or pass a wider active_bond_range",
                )
            )
        if len(bad) > _MAX_PER_CODE:
            truncated.append(_truncation(ErrorCode.ACTIVE_BOND_OUT_OF_RANGE, len(bad)))
        edges -= set(pairs)  # an active pair is never a bond for the later checks

    over = _valence_findings(asset, edges, bonds, profile, metals)
    payloads.extend(over[:_MAX_PER_CODE])
    if len(over) > _MAX_PER_CODE:
        truncated.append(_truncation(ErrorCode.VALENCE_EXCEEDED, len(over)))

    crowded = []
    for m in sorted(metals):
        sites = _haptic_sites(edges, m, metals)
        if sites > _MAX_SITES:
            crowded.append((m, sites))
    for m, sites in crowded[:_MAX_PER_CODE]:
        payloads.append(
            ErrorPayload(
                error_code=ErrorCode.COORDINATION_IMPLAUSIBLE,
                severity="WARNING",
                message=f"metal atom {m} has {sites} coordination sites",
                offending_atom_indices=(m,),
                measured_value=float(sites),
                expected_range=f"<= {_MAX_SITES} sites",
                suggested_fix="check the bond source; a haptic ligand counts as one site",
            )
        )
    if len(crowded) > _MAX_PER_CODE:
        truncated.append(_truncation(ErrorCode.COORDINATION_IMPLAUSIBLE, len(crowded)))
    return payloads, truncated, source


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
    active = _check_arguments(
        asset, profile, active_bonds, active_bond_range, bonds, rule, scale
    )

    if isinstance(asset, ChemicalAsset):
        built = asset
    else:
        try:
            built = ChemicalAsset.model_validate(asset)
        except (
            ChemKitError
        ) as err:  # any construction fault: the structure is bad (R7 step 2)
            return _report(profile, [err.payload], (1,), None)
        except ValidationError as err:
            first = err.errors()[0]
            where = ".".join(str(part) for part in first["loc"]) or "asset"
            raise _invalid(
                f"asset is not a valid ChemicalAsset ({where}): {first['msg']}"
            ) from err

    n = built.n_atoms
    outside = sorted({k for pair in active_bonds for k in pair if not 0 <= k < n})
    if outside:
        raise ChemKitError(
            error_code=ErrorCode.INVALID_ATOM_INDEX,
            message=f"active_bonds index outside 0..{n - 1}: {outside}",
            offending_atom_indices=tuple(outside),
            expected_range=f"0 <= index < {n}",
        )

    if bonds == "asset" and n > 1 and not built.bonds:  # R8, a step 3 check
        raise _invalid("asset carries no bonds; use bonds='infer'")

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
        tier_2, tier_2_truncated, bond_source = _tier_2(
            built, profile, active, bonds, rule, scale, active_bond_range
        )
        payloads.extend(tier_2)
        truncated.extend(tier_2_truncated)
        tiers_run = (1, 2)

    payloads.extend(truncated)  # REPORT_TRUNCATED closes the fixed check order
    return _report(profile, payloads, tiers_run, bond_source)
