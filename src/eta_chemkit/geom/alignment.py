"""Least-squares rigid alignment (Kabsch) of one ``ChemicalAsset`` onto another.

Units are angstrom. Paired points ``P`` (mobile) and ``Q`` (reference) are centred about their
means; ``H = Pc^T Qc``; ``U, S, V^T = svd(H)``; ``d = sign(det(V U^T))`` (``0`` is kept as ``+1``);
``R = V diag(1, 1, d) U^T`` and ``t = q_mean - R p_mean``. Every mobile atom moves by
``x' = R x + t``. ``det(R) = +1`` always: a mirror image is fitted by the best *proper*
rotation, never reflected.

``rmsd`` and ``max_deviation`` are measured from the moved paired coordinates against ``Q``,
not from the singular values.

Degeneracy (v0.2.0 mission R5): with singular values ``s1 >= s2 >= s3``, the fit is degenerate
when ``s2 <= KABSCH_RANK_TOL * s1`` (collinear or coincident pairs) or when ``d < 0`` and
``s2 - s3 <= KABSCH_RANK_TOL * s1`` (the reflection is ambiguous). A degenerate set returns a
result and never raises: its RMSD is still the minimum over proper rotations and ``det(R) = +1``,
but ``R``, ``t`` and the coordinates of unpaired atoms are unspecified.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.core.frozen import FrozenModel
from eta_chemkit.geom._checks import (
    _input_error,
    as_asset,
    check_indices,
    numeric_guard,
    require_finite,
)
from eta_chemkit.geom.transforms import _with_coords

__all__ = ["KABSCH_RANK_TOL", "AlignmentResult", "kabsch_align"]

KABSCH_RANK_TOL = (
    1e-6  # relative singular-value gap below which a fit is flagged degenerate
)

MIN_PAIRS = 3


class AlignmentResult(FrozenModel):
    """The fitted rigid motion ``x' = R x + t`` and its quality.

    ``rotation_matrix`` is row-major; ``degenerate`` flags a fit whose ``R`` and ``t`` are
    unspecified (see the module docstring).
    """

    rmsd: float
    max_deviation: float
    rotation_matrix: tuple[
        tuple[float, float, float],
        tuple[float, float, float],
        tuple[float, float, float],
    ]
    translation_vector: tuple[float, float, float]
    n_pairs: int
    degenerate: bool

    def rotation_array(self) -> np.ndarray:
        """A fresh, read-only ``(3, 3)`` ``float64`` copy of the rotation matrix."""
        array = np.array(self.rotation_matrix, dtype=np.float64)
        array.setflags(write=False)
        return array

    def translation_array(self) -> np.ndarray:
        """A fresh, read-only ``(3,)`` ``float64`` copy of the translation vector."""
        array = np.array(self.translation_vector, dtype=np.float64)
        array.setflags(write=False)
        return array


def _pair_indices(
    mobile: ChemicalAsset,
    reference: ChemicalAsset,
    mobile_indices: Sequence[int] | None,
    ref_indices: Sequence[int] | None,
) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """Validate and resolve both index lists in the documented check order."""
    m = check_indices(mobile_indices, mobile.n_atoms, name="mobile_indices")
    r = check_indices(ref_indices, reference.n_atoms, name="ref_indices")
    m_all = tuple(range(mobile.n_atoms)) if m is None else m
    r_all = tuple(range(reference.n_atoms)) if r is None else r
    if len(m_all) != len(r_all):
        raise ChemKitError(
            error_code=ErrorCode.LENGTH_MISMATCH,
            message=f"cannot pair {len(m_all)} mobile atoms with {len(r_all)} reference atoms",
        )
    if len(m_all) < MIN_PAIRS:
        raise ChemKitError(
            error_code=ErrorCode.DEGENERATE_GEOMETRY,
            message=f"alignment needs at least {MIN_PAIRS} pairs, got {len(m_all)}",
            measured_value=float(len(m_all)),
        )
    return m_all, r_all


def kabsch_align(
    mobile: ChemicalAsset,
    reference: ChemicalAsset,
    mobile_indices: Sequence[int] | None = None,
    ref_indices: Sequence[int] | None = None,
) -> tuple[ChemicalAsset, AlignmentResult]:
    """Move the whole ``mobile`` asset so its paired atoms best fit ``reference``.

    ``mobile_indices[k]`` is paired with ``ref_indices[k]``; ``None`` means every atom in
    order. Returns the moved asset (bonds, atom map ids, charge, multiplicity and provenance
    unchanged) and the :class:`AlignmentResult`. Neither input is modified. A degenerate set
    (3 or more pairs) returns a result with ``degenerate=True``; its ``R``, ``t`` and the
    unpaired atoms' coordinates are unspecified.
    """
    mobile = as_asset(mobile, name="mobile")
    reference = as_asset(reference, name="reference")
    m_idx, r_idx = _pair_indices(mobile, reference, mobile_indices, ref_indices)
    all_mobile = mobile.coords_array()
    p = all_mobile[list(m_idx)]
    q = reference.coords_array()[list(r_idx)]
    with numeric_guard():
        p_mean, q_mean = p.mean(axis=0), q.mean(axis=0)
        h = (p - p_mean).T @ (q - q_mean)
        try:
            u, s, vt = np.linalg.svd(h)
        except np.linalg.LinAlgError as exc:
            raise _input_error("singular value decomposition did not converge") from exc
        v = vt.T
        d = float(np.sign(np.linalg.det(v @ u.T)))
        d = 1.0 if d == 0.0 else d
        rot = v @ np.diag([1.0, 1.0, d]) @ u.T
        trans = q_mean - rot @ p_mean
        moved = p @ rot.T + trans
        dev = np.linalg.norm(moved - q, axis=1)
        rmsd = float(np.sqrt(np.mean(dev**2)))
        max_dev = float(dev.max())
        s1, s2, s3 = (float(x) for x in s)
        tol = KABSCH_RANK_TOL * s1
        degenerate = bool(s1 == 0.0 or s2 <= tol or (d < 0.0 and (s2 - s3) <= tol))
        everything = all_mobile @ rot.T + trans
    for name, value in (("rotation", rot), ("translation", trans), ("rmsd", rmsd)):
        require_finite(value, name=name)
    rows = rot.tolist()
    result = AlignmentResult(
        rmsd=rmsd,
        max_deviation=max_dev,
        rotation_matrix=(tuple(rows[0]), tuple(rows[1]), tuple(rows[2])),
        translation_vector=tuple(trans.tolist()),
        n_pairs=len(m_idx),
        degenerate=degenerate,
    )
    return _with_coords(mobile, everything), result
