"""Z-matrix conversion for ``ChemicalAsset``: ``xyz_to_zmatrix`` and ``zmatrix_to_xyz``.

Units are angstrom and degrees; indices are 0-based. A row ``r`` places atom ``atom_idx`` with
``bond_ref``, ``angle_ref`` and ``dihedral_ref``:

* ``angle_deg = angle(atom, bond_ref, angle_ref)``, the angle at ``bond_ref``;
* ``dihedral_deg = dihedral(dihedral_ref, angle_ref, bond_ref, atom)`` with the IUPAC sign of
  ``measure_dihedral`` and range ``(-180, 180]``.

Reference order (geometry only: no bond graph, no element data), mission v0.3.0 R4:

* row 0 has no references, row 1 has ``bond_ref`` = row 0's atom;
* for ``r >= 2`` the ``bond_ref`` is the earlier atom nearest the new atom (ties: earliest row);
* ``angle_ref`` is, among the earlier atoms other than ``bond_ref`` sorted by
  ``(distance to bond_ref, row)``, the first whose angle at ``bond_ref`` lies in
  ``[COLLINEAR_MIN_DEG, COLLINEAR_MAX_DEG]``; if none does, the one with the smallest
  ``|angle - 90|`` (ties by the same sort);
* for ``r >= 3`` the ``dihedral_ref`` is chosen the same way among the remaining atoms, sorted by
  ``(distance to angle_ref, row)`` and tested by the angle ``(bond_ref, angle_ref, candidate)``;
  if none lies in the window, the one with the largest bend sine at ``angle_ref``.

One private predicate, ``_frame_defined``, decides whether a reference triple spans a plane; the
writer and the reader both use it (mission R15). Where the plane is undefined the writer stores
a dihedral of ``0.0`` and the reader builds the same fixed perpendicular frame, so the round
trip never depends on a near-singular cross product.

Every function runs its arithmetic inside ``numeric_guard()`` and modifies no input.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
from pydantic import model_validator

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.core.frozen import FrozenModel
from eta_chemkit.geom._checks import (
    as_asset,
    check_indices,
    numeric_guard,
    require_finite,
)
from eta_chemkit.geom.transforms import MIN_ARM_LENGTH, _scaled_norm

__all__ = [
    "COLLINEAR_MAX_DEG",
    "COLLINEAR_MIN_DEG",
    "ZMATRIX_FRAME_MIN_SIN",
    "ZMatrixRow",
    "xyz_to_zmatrix",
    "zmatrix_to_xyz",
]

COLLINEAR_MIN_DEG = 1.0  # a reference angle below this is treated as collinear
COLLINEAR_MAX_DEG = 179.0  # a reference angle above this is treated as collinear
ZMATRIX_FRAME_MIN_SIN = 1e-9  # a reference triple needs a bend sine of at least this

_ROW_FIELDS = (
    "atom_idx",
    "symbol",
    "bond_ref",
    "bond_len",
    "angle_ref",
    "angle_deg",
    "dihedral_ref",
    "dihedral_deg",
)
_REF_FIELDS = ("bond_ref", "angle_ref", "dihedral_ref")
_PAIRS = (
    ("bond_ref", "bond_len"),
    ("angle_ref", "angle_deg"),
    ("dihedral_ref", "dihedral_deg"),
)
_COS_1_DEG = math.cos(math.radians(1.0))


def _zfail(
    message: str, indices: Sequence[int] = (), measured: float | None = None
) -> ChemKitError:
    return ChemKitError(
        error_code=ErrorCode.INVALID_ZMATRIX,
        message=message,
        offending_atom_indices=tuple(indices),
        measured_value=measured,
    )


def _is_int(value: object) -> bool:
    return isinstance(value, (int, np.integer)) and not isinstance(
        value, (bool, np.bool_)
    )


def _is_real(value: object) -> bool:
    return isinstance(value, (int, float, np.integer, np.floating)) and not isinstance(
        value, (bool, np.bool_)
    )


class ZMatrixRow(FrozenModel):
    """One Z-matrix row: an atom and the references that place it.

    Lengths are angstrom, angles degrees. ``angle_deg`` is in ``[0, 180]``. The references form a
    prefix (bond, then angle, then dihedral); each reference comes with its value.
    """

    atom_idx: int
    symbol: str
    bond_ref: int | None = None
    bond_len: float | None = None
    angle_ref: int | None = None
    angle_deg: float | None = None
    dihedral_ref: int | None = None
    dihedral_deg: float | None = None

    @model_validator(mode="before")
    @classmethod
    def _check(cls, data: Any) -> Any:
        if isinstance(data, ZMatrixRow) or not isinstance(data, Mapping):
            return data
        raw_idx = data.get("atom_idx")
        head = f"ZMatrixRow atom_idx={raw_idx!r}"
        shown = (int(raw_idx),) if _is_int(raw_idx) and int(raw_idx) >= 0 else ()

        def fail(field: str, why: str, measured: float | None = None) -> ChemKitError:
            return _zfail(f"{head}: field {field!r} {why}", shown, measured)

        unknown = sorted(str(k) for k in data if k not in _ROW_FIELDS)
        if unknown:
            raise _zfail(f"{head}: unknown field(s) {unknown}", shown)
        for name in ("atom_idx", "symbol"):
            if name not in data:
                raise fail(name, "is required")
        if not _is_int(raw_idx) or int(raw_idx) < 0:
            raise fail("atom_idx", f"must be a non-negative integer, got {raw_idx!r}")
        if not isinstance(data["symbol"], str):
            raise fail(
                "symbol", f"must be a string, got {type(data['symbol']).__name__}"
            )
        out: dict[str, Any] = {"atom_idx": int(raw_idx), "symbol": data["symbol"]}

        for name in _REF_FIELDS:
            ref = data.get(name)
            if ref is not None:
                if not _is_int(ref) or int(ref) < 0:
                    raise fail(
                        name, f"must be a non-negative integer or None, got {ref!r}"
                    )
                ref = int(ref)
            out[name] = ref
        for name in ("bond_len", "angle_deg", "dihedral_deg"):
            val = data.get(name)
            if val is not None:
                if not _is_real(val):
                    raise fail(
                        name, f"must be a real number or None, got {type(val).__name__}"
                    )
                try:
                    val = float(val)
                except OverflowError:
                    raise fail(name, "must be finite") from None
                if not math.isfinite(val):
                    raise fail(name, "must be finite")
            out[name] = val

        if out["bond_len"] is not None and out["bond_len"] < MIN_ARM_LENGTH:
            raise fail(
                "bond_len",
                f"{out['bond_len']:.3g} is below {MIN_ARM_LENGTH:g} angstrom",
                out["bond_len"],
            )
        if out["angle_deg"] is not None and not 0.0 <= out["angle_deg"] <= 180.0:
            raise fail(
                "angle_deg",
                f"{out['angle_deg']:.6g} is outside [0, 180]",
                out["angle_deg"],
            )
        for ref_name, val_name in _PAIRS:
            if (out[ref_name] is None) != (out[val_name] is None):
                raise fail(ref_name, f"and {val_name!r} must be given together")
        given = [out[name] is not None for name in _REF_FIELDS]
        if given != sorted(given, reverse=True):
            raise fail(
                "bond_ref",
                "references must form a prefix: bond, then angle, then dihedral",
            )
        refs = [out[name] for name in _REF_FIELDS if out[name] is not None]
        if len(set(refs)) != len(refs):
            raise fail(
                "bond_ref", f"references must be distinct from each other, got {refs}"
            )
        if out["atom_idx"] in refs:
            raise fail("bond_ref", "a reference must differ from atom_idx")
        return out


# ---- the geometry, shared by writer and reader -------------------------------------------


def _unit_arm(u: np.ndarray) -> np.ndarray | None:
    """``u`` over its largest absolute component, or ``None`` for the zero vector."""
    m = float(np.max(np.abs(u)))
    if m == 0.0:
        return None
    return u / m


def _bend_sine(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> float:
    """The sine of the angle ``a-b-c`` at ``b``; ``0.0`` when either arm is zero (item 3)."""
    u, v = _unit_arm(a - b), _unit_arm(c - b)
    if u is None or v is None:
        return 0.0
    return float(
        np.linalg.norm(np.cross(u, v)) / (np.linalg.norm(u) * np.linalg.norm(v))
    )


def _frame_defined(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> bool:
    """The one predicate: does the reference triple ``(dihedral_ref, angle_ref, bond_ref)`` span a plane."""
    return _bend_sine(a, b, c) >= ZMATRIX_FRAME_MIN_SIN


def _angle_deg(u: np.ndarray, v: np.ndarray) -> float:
    """The angle between two arm vectors in degrees, ``0.0`` when either is zero."""
    su, sv = _unit_arm(u), _unit_arm(v)
    if su is None or sv is None:
        return 0.0
    return float(
        np.degrees(np.arctan2(float(np.linalg.norm(np.cross(su, sv))), float(su @ sv)))
    )


def _dihedral_deg(a: np.ndarray, b: np.ndarray, c: np.ndarray, d: np.ndarray) -> float:
    """The dihedral ``a-b-c-d`` by ``measure_dihedral``'s atan2 formula, without its sine rule."""
    arms = (b - a, c - b, d - c)
    norms = [_scaled_norm(x) for x in arms]
    if min(norms) == 0.0:
        return 0.0
    u1, u2, u3 = (x / n for x, n in zip(arms, norms, strict=True))
    c12, c23 = np.cross(u1, u2), np.cross(u2, u3)
    phi = float(np.degrees(np.arctan2(float(u1 @ c23), float(c12 @ c23))))
    return 180.0 if phi == -180.0 else phi


def _perpendicular_normal(bc_hat: np.ndarray) -> np.ndarray:
    """The fixed plane normal for an undefined frame (item 3): ``unit(p x bc)``."""
    p = np.array([1.0, 0.0, 0.0])
    if abs(float(bc_hat @ p)) > _COS_1_DEG:
        p = np.array([0.0, 1.0, 0.0])
    n = np.cross(p, bc_hat)
    return n / np.linalg.norm(n)


def _place(
    a: np.ndarray,
    b: np.ndarray,
    c: np.ndarray,
    length: float,
    angle: float,
    dihedral: float,
) -> np.ndarray:
    """NERF: the point at ``length`` from ``c`` with angle ``(point, c, b)`` and dihedral ``(a, b, c, point)``."""
    bc = c - b
    bc_hat = bc / _scaled_norm(bc)
    if _frame_defined(a, b, c):
        ab = b - a
        n = np.cross(ab / _scaled_norm(ab), bc_hat)
        n = n / np.linalg.norm(n)
    else:
        n = _perpendicular_normal(bc_hat)
    m = np.cross(n, bc_hat)
    cos_t, sin_t = _trig(angle)
    phi = math.radians(dihedral)
    return c + length * (
        -cos_t * bc_hat + sin_t * (math.cos(phi) * m + math.sin(phi) * n)
    )


def _trig(angle_deg: float) -> tuple[float, float]:
    """``(cos, sin)`` of a bond angle, exact at 0 and 180 degrees so a linear placement is linear."""
    if angle_deg == 0.0:
        return 1.0, 0.0
    if angle_deg == 180.0:
        return -1.0, 0.0
    t = math.radians(angle_deg)
    return math.cos(t), math.sin(t)


# ---- writer ------------------------------------------------------------------------------


def xyz_to_zmatrix(
    asset: ChemicalAsset, order: Sequence[int] | None = None
) -> list[ZMatrixRow]:
    """The Z-matrix of ``asset``, one row per atom in ``order`` (default ``0..n-1``).

    ``order`` must be a permutation of ``0..n-1``. The references follow the module docstring.
    """
    asset = as_asset(asset, name="asset")
    n = asset.n_atoms
    chosen = check_indices(order, n, name="order")
    if chosen is None:
        chosen = tuple(range(n))
    elif len(chosen) != n:
        raise ChemKitError(
            error_code=ErrorCode.INVALID_ATOM_INDEX,
            message=f"order: lists {len(chosen)} atoms, an order must list all {n}",
        )
    xyz = asset.coords_array()
    rows: list[ZMatrixRow] = []

    def dist(i: int, j: int) -> float:
        return _scaled_norm(xyz[i] - xyz[j])

    with numeric_guard():
        for r, atom in enumerate(chosen):
            symbol = asset.symbols[atom]
            if r == 0:
                rows.append(ZMatrixRow(atom_idx=atom, symbol=symbol))
                continue
            earlier = chosen[:r]
            bond = min(
                earlier, key=lambda p: dist(atom, p)
            )  # first minimum: the earliest row
            if r == 1:
                rows.append(
                    ZMatrixRow(
                        atom_idx=atom,
                        symbol=symbol,
                        bond_ref=bond,
                        bond_len=dist(atom, bond),
                    )
                )
                continue
            angle_ref, angle = _pick_angle_ref(xyz, earlier, atom, bond, dist)
            row: dict[str, Any] = {
                "atom_idx": atom,
                "symbol": symbol,
                "bond_ref": bond,
                "bond_len": dist(atom, bond),
                "angle_ref": angle_ref,
                "angle_deg": angle,
            }
            if r >= 3:
                dihedral_ref = _pick_dihedral_ref(xyz, earlier, bond, angle_ref, dist)
                a, b, c = xyz[dihedral_ref], xyz[angle_ref], xyz[bond]
                row["dihedral_ref"] = dihedral_ref
                row["dihedral_deg"] = (
                    _dihedral_deg(a, b, c, xyz[atom])
                    if _frame_defined(a, b, c)
                    else 0.0
                )
            rows.append(ZMatrixRow(**row))
    return rows


def _pick_angle_ref(xyz, earlier, atom, bond, dist) -> tuple[int, float]:
    """The ``angle_ref`` of ``atom`` and the angle at ``bond`` it gives (item 2)."""
    candidates = sorted((p for p in earlier if p != bond), key=lambda p: dist(bond, p))
    angles = [_angle_deg(xyz[atom] - xyz[bond], xyz[p] - xyz[bond]) for p in candidates]
    for p, ang in zip(candidates, angles, strict=True):
        if COLLINEAR_MIN_DEG <= ang <= COLLINEAR_MAX_DEG:
            return p, ang
    best = min(range(len(candidates)), key=lambda k: abs(angles[k] - 90.0))
    return candidates[best], angles[best]


def _pick_dihedral_ref(xyz, earlier, bond, angle_ref, dist) -> int:
    """The ``dihedral_ref`` for a row whose ``bond_ref`` and ``angle_ref`` are fixed (item 2)."""
    candidates = sorted(
        (p for p in earlier if p not in (bond, angle_ref)),
        key=lambda p: dist(angle_ref, p),
    )
    for p in candidates:
        ang = _angle_deg(xyz[bond] - xyz[angle_ref], xyz[p] - xyz[angle_ref])
        if COLLINEAR_MIN_DEG <= ang <= COLLINEAR_MAX_DEG:
            return p
    return max(candidates, key=lambda p: _bend_sine(xyz[p], xyz[angle_ref], xyz[bond]))


# ---- reader ------------------------------------------------------------------------------


def _check_rows(rows: object) -> tuple[ZMatrixRow, ...]:
    """The cross-row faults of item 6, in the documented order."""
    if isinstance(rows, (str, bytes)) or not isinstance(rows, Sequence):
        raise _zfail(
            f"rows must be a sequence of ZMatrixRow, got {type(rows).__name__}"
        )
    if len(rows) == 0:
        raise _zfail("a Z-matrix needs at least one row")
    for pos, row in enumerate(rows):
        if not isinstance(row, ZMatrixRow):
            raise _zfail(f"row {pos}: needs a ZMatrixRow, got {type(row).__name__}")
    items = tuple(rows)
    n = len(items)
    idx = sorted(row.atom_idx for row in items)
    if idx != list(range(n)):
        raise _zfail(f"rows: atom_idx values must be exactly 0..{n - 1}, got {idx}")
    seen: set[int] = set()
    for pos, row in enumerate(items):
        refs = [
            getattr(row, name) for name in _REF_FIELDS if getattr(row, name) is not None
        ]
        if len(refs) != min(pos, 3):
            raise _zfail(
                f"row {pos}: atom {row.atom_idx} has {len(refs)} references, needs {min(pos, 3)}",
                (row.atom_idx,),
            )
        late = [ref for ref in refs if ref not in seen]
        if late:
            raise _zfail(
                f"row {pos}: atom {row.atom_idx} refers to {late}, not the atom of an earlier row",
                (row.atom_idx,),
            )
        seen.add(row.atom_idx)
    return items


def zmatrix_to_xyz(
    rows: Sequence[ZMatrixRow], charge: int = 0, multiplicity: int = 1
) -> ChemicalAsset:
    """Place the atoms of ``rows`` and return them as a ``ChemicalAsset`` (no bonds, no map ids).

    Row 0 is at the origin, row 1 on the +z axis, row 2 in the ``xz`` half-plane with ``x > 0``
    (on the z-axis when its angle is 0 or 180), later rows by NERF. Atom ``row.atom_idx`` sits at
    index ``row.atom_idx``.
    """
    items = _check_rows(rows)
    n = len(items)
    pos = np.zeros((n, 3))
    with numeric_guard():
        for k, row in enumerate(items):
            here = row.atom_idx
            if k == 0:
                continue
            assert row.bond_ref is not None and row.bond_len is not None
            c = pos[row.bond_ref]
            if k == 1:
                pos[here] = (0.0, 0.0, row.bond_len)
                continue
            assert row.angle_ref is not None and row.angle_deg is not None
            b = pos[row.angle_ref]
            if k == 2:
                toward = 1.0 if b[2] > c[2] else -1.0  # rows 0 and 1 lie on the z-axis
                cos_t, sin_t = _trig(row.angle_deg)
                pos[here] = c + row.bond_len * np.array([sin_t, 0.0, cos_t * toward])
                continue
            assert row.dihedral_ref is not None and row.dihedral_deg is not None
            a = pos[row.dihedral_ref]
            pos[here] = _place(a, b, c, row.bond_len, row.angle_deg, row.dihedral_deg)
    require_finite(pos, name="coordinates")
    symbols = [""] * n
    for row in items:
        symbols[row.atom_idx] = row.symbol
    coords = tuple((float(x), float(y), float(z)) for x, y, z in pos)
    return ChemicalAsset.from_symbols(
        symbols, coords, charge=charge, multiplicity=multiplicity
    )
