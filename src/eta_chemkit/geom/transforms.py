"""Rigid transforms and internal-coordinate measures over immutable ``ChemicalAsset`` values.

Units are angstrom and degrees. Rotations are active and right-handed. Every function validates
its arguments through ``geom/_checks.py`` in that module's documented check order and runs its
arithmetic inside ``numeric_guard()``, so a huge but finite input that overflows raises
``INVALID_GEOMETRY_INPUT`` and never warns. No input is modified.

Degeneracy criteria (v0.2.0 mission R2):

* an arm shorter than ``MIN_ARM_LENGTH`` angstrom is degenerate for an angle or a dihedral;
* a dihedral also needs both bond-pair sines to reach ``DIHEDRAL_MIN_SIN``.
  A linear *angle* is not degenerate: it is exactly 180 or 0 degrees.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.typing import ArrayLike

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.geom._checks import (
    as_asset,
    as_nonzero_direction,
    as_real_array,
    as_real_scalar,
    check_distinct,
    check_index,
    check_indices,
    numeric_guard,
    require_finite,
)

__all__ = [
    "DIHEDRAL_MIN_SIN",
    "MIN_ARM_LENGTH",
    "centroid",
    "measure_angle",
    "measure_dihedral",
    "measure_distance",
    "rotate_quaternion",
    "rotate_rodrigues",
    "translate",
]

MIN_ARM_LENGTH = 1e-8  # angstrom: a shorter bond vector has no usable direction
DIHEDRAL_MIN_SIN = 1e-3  # a dihedral needs |sin| of both bond-pair angles at least this


def _degenerate(
    message: str, measured: float, indices: tuple[int, ...]
) -> ChemKitError:
    return ChemKitError(
        error_code=ErrorCode.DEGENERATE_GEOMETRY,
        message=message,
        offending_atom_indices=indices,
        measured_value=float(measured),
    )


def _with_coords(asset: ChemicalAsset, array: np.ndarray) -> ChemicalAsset:
    """A new asset with ``array`` as its coordinates and every other field equal."""
    require_finite(array, name="coordinates")
    coords = tuple((float(r[0]), float(r[1]), float(r[2])) for r in array)
    return asset.model_copy(update={"coords": coords})


def centroid(
    coords: ChemicalAsset | ArrayLike, indices: Sequence[int] | None = None
) -> np.ndarray:
    """The unweighted mean position, a new ``(3,)`` ``float64`` array.

    ``coords`` is an asset or an ``(n, 3)`` real array with ``n >= 1``; ``indices`` limits the
    atoms used.
    """
    if isinstance(coords, ChemicalAsset):
        arr = coords.coords_array()
    else:
        arr = as_real_array(coords, (-1, 3), name="coords")
    chosen = check_indices(indices, arr.shape[0], name="indices")
    with numeric_guard():
        pts = arr if chosen is None else arr[list(chosen)]
        out = np.array(pts.mean(axis=0), dtype=np.float64)
    require_finite(out, name="centroid")
    return out


def translate(asset: ChemicalAsset, vector: ArrayLike) -> ChemicalAsset:
    """A new asset with ``vector`` (angstrom) added to every coordinate."""
    asset = as_asset(asset, name="asset")
    v = as_real_array(vector, (3,), name="vector")
    with numeric_guard():
        moved = asset.coords_array() + v
    return _with_coords(asset, moved)


def _rotate(
    asset: ChemicalAsset,
    matrix: np.ndarray,
    origin: ArrayLike | None,
    chosen: tuple[int, ...] | None,
) -> ChemicalAsset:
    """Apply ``x' = R (x - o) + o`` to the chosen atoms; the others keep their exact tuples."""
    o = None if origin is None else as_real_array(origin, (3,), name="origin")
    idx = list(range(asset.n_atoms)) if chosen is None else list(chosen)
    arr = asset.coords_array()
    with numeric_guard():
        pts = arr[idx]
        pivot = pts.mean(axis=0) if o is None else o
        rotated = (pts - pivot) @ matrix.T + pivot
    require_finite(rotated, name="rotated coordinates")
    new = list(asset.coords)
    for row, atom in zip(rotated, idx, strict=True):
        new[atom] = (float(row[0]), float(row[1]), float(row[2]))
    return asset.model_copy(update={"coords": tuple(new)})


def rotate_rodrigues(
    asset: ChemicalAsset,
    axis: ArrayLike,
    angle_deg: float,
    origin: ArrayLike | None = None,
    subset: Sequence[int] | None = None,
) -> ChemicalAsset:
    """Rotate about ``axis`` by ``angle_deg`` degrees (active, right-handed).

    ``origin=None`` is the centroid of the rotated atoms; ``subset`` limits the rotated atoms.
    """
    asset = as_asset(asset, name="asset")
    chosen = check_indices(subset, asset.n_atoms, name="subset")
    k = as_nonzero_direction(axis, 3, name="axis")
    angle = as_real_scalar(angle_deg, name="angle_deg")
    with numeric_guard():
        theta = np.radians(angle)
        sin_t, cos_t = np.sin(theta), np.cos(theta)
        cross = np.array([[0.0, -k[2], k[1]], [k[2], 0.0, -k[0]], [-k[1], k[0], 0.0]])
        matrix = np.eye(3) + sin_t * cross + (1.0 - cos_t) * (cross @ cross)
    return _rotate(asset, matrix, origin, chosen)


def rotate_quaternion(
    asset: ChemicalAsset,
    quat_wxyz: ArrayLike,
    origin: ArrayLike | None = None,
    subset: Sequence[int] | None = None,
) -> ChemicalAsset:
    """Rotate by the quaternion ``(w, x, y, z)`` (Hamilton, ``v' = q v q*``), normalised."""
    asset = as_asset(asset, name="asset")
    chosen = check_indices(subset, asset.n_atoms, name="subset")
    w, x, y, z = (
        float(c) for c in as_nonzero_direction(quat_wxyz, 4, name="quat_wxyz")
    )
    with numeric_guard():
        matrix = np.array(
            [
                [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)],
            ]
        )
    return _rotate(asset, matrix, origin, chosen)


def _points(
    asset: object, indices: Sequence[tuple[str, object]]
) -> tuple[tuple[np.ndarray, ...], tuple[int, ...]]:
    """Check the asset, then each index in order, then distinctness; return the positions."""
    a = as_asset(asset, name="asset")
    values = tuple(check_index(v, a.n_atoms, name=name) for name, v in indices)
    check_distinct(*values)
    arr = a.coords_array()
    return tuple(arr[v] for v in values), values


def _scaled_norm(u: np.ndarray) -> float:
    """``m * ||u / m||`` with ``m = max|u|``; ``0.0`` when ``m == 0``. Safe from under/overflow."""
    m = float(np.max(np.abs(u)))
    if m == 0.0:
        return 0.0
    return m * float(np.linalg.norm(u / m))


def measure_distance(asset: ChemicalAsset, i: int, j: int) -> float:
    """The distance between atoms ``i`` and ``j`` in angstrom."""
    (xi, xj), _ = _points(asset, (("i", i), ("j", j)))
    with numeric_guard():
        d = _scaled_norm(xj - xi)
    require_finite(d, name="distance")
    return d


def measure_angle(asset: ChemicalAsset, i: int, j: int, k: int) -> float:
    """The angle ``i-j-k`` at ``j`` in degrees, in ``[0, 180]``; collinear is not an error."""
    (xi, xj, xk), idx = _points(asset, (("i", i), ("j", j), ("k", k)))
    with numeric_guard():
        u, v = xi - xj, xk - xj
        nu, nv = _scaled_norm(u), _scaled_norm(v)
        if nu < MIN_ARM_LENGTH or nv < MIN_ARM_LENGTH:
            raise _degenerate(
                f"angle arm length {min(nu, nv):.3g} A is below {MIN_ARM_LENGTH:g} A",
                min(nu, nv),
                idx,
            )
        sin_part = float(np.linalg.norm(np.cross(u, v)))
        angle = float(np.degrees(np.arctan2(sin_part, float(np.dot(u, v)))))
    require_finite(angle, name="angle")
    return angle


def measure_dihedral(asset: ChemicalAsset, i: int, j: int, k: int, l: int) -> float:
    """The dihedral ``i-j-k-l`` in degrees, in ``(-180, 180]`` (IUPAC sign convention)."""
    (xi, xj, xk, xl), idx = _points(asset, (("i", i), ("j", j), ("k", k), ("l", l)))
    with numeric_guard():
        b1, b2, b3 = xj - xi, xk - xj, xl - xk
        n1, n2, n3 = (_scaled_norm(b) for b in (b1, b2, b3))
        shortest = min(n1, n2, n3)
        if shortest < MIN_ARM_LENGTH:
            raise _degenerate(
                f"dihedral arm length {shortest:.3g} A is below {MIN_ARM_LENGTH:g} A",
                shortest,
                idx,
            )
        u1, u2, u3 = b1 / n1, b2 / n2, b3 / n3  # each arm over its own scaled norm
        c12, c23 = np.cross(u1, u2), np.cross(u2, u3)
        sin_a = float(np.linalg.norm(c12))
        sin_b = float(np.linalg.norm(c23))
        low = min(sin_a, sin_b)
        if low < DIHEDRAL_MIN_SIN:
            raise _degenerate(
                f"dihedral bond-pair sine {low:.3g} is below {DIHEDRAL_MIN_SIN:g}",
                low,
                idx,
            )
        phi = float(
            np.degrees(np.arctan2(float(np.dot(u1, c23)), float(np.dot(c12, c23))))
        )
    require_finite(phi, name="dihedral")
    return 180.0 if phi == -180.0 else phi
