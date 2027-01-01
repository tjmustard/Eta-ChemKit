"""The one index rule, input rule and numeric guard every ``geom`` function uses.

Check order for every ``geom`` function (v0.2.0 mission R14a); each step raises before the next:

1. asset or coordinate arguments, in signature order;
2. each index argument in signature order (type, range, repeats, emptiness);
3. other array and scalar arguments, in signature order;
4. cross-argument lengths (``LENGTH_MISMATCH``);
5. pair count;
6. ``CORE_MISMATCH``;
7. element data (``MISSING_ELEMENT_DATA``);
8. numeric degeneracy.

A case these helpers do not cover extends this module; it does not get a local variant.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from numbers import Integral
from typing import Any

import numpy as np

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode

__all__ = [
    "as_asset",
    "as_nonzero_direction",
    "as_real_array",
    "as_real_scalar",
    "check_distinct",
    "check_index",
    "check_indices",
    "numeric_guard",
    "require_finite",
]


def _input_error(message: str, **fields: Any) -> ChemKitError:
    return ChemKitError(
        error_code=ErrorCode.INVALID_GEOMETRY_INPUT, message=message, **fields
    )


def _index_error(message: str, offending: Sequence[int] = ()) -> ChemKitError:
    return ChemKitError(
        error_code=ErrorCode.INVALID_ATOM_INDEX,
        message=message,
        offending_atom_indices=tuple(offending),
    )


def _is_int(value: object) -> bool:
    """A Python ``int`` or numpy integer; never ``bool`` or ``numpy.bool_``."""
    return isinstance(value, (int, np.integer)) and not isinstance(
        value, (bool, np.bool_)
    )


def _integers(values: Sequence[object]) -> tuple[int, ...]:
    return tuple(int(v) for v in values if _is_int(v))  # type: ignore[call-overload]


def check_index(i: object, n: int, *, name: str) -> int:
    """One atom index: an integer (not a bool) with ``0 <= i < n``; ``-1`` is not wrapped."""
    if not _is_int(i):
        raise _index_error(
            f"{name}: an atom index must be an integer, got {type(i).__name__}"
        )
    value = int(i)  # type: ignore[call-overload]
    if not 0 <= value < n:
        raise _index_error(
            f"{name}: atom index {value} is outside 0..{n - 1}", (value,)
        )
    return value


def check_indices(
    indices: Sequence[object] | None,
    n: int,
    *,
    name: str,
    allow_none: bool = True,
) -> tuple[int, ...] | None:
    """A sequence of atom indices; ``None`` means all atoms. Order: type, range, repeats, empty."""
    if indices is None:
        if allow_none:
            return None
        raise _index_error(f"{name}: atom indices are required")
    if isinstance(indices, (str, bytes)) or not isinstance(
        indices, (Sequence, np.ndarray)
    ):
        raise _index_error(f"{name}: atom indices must be a sequence of integers")
    items = list(indices)
    bad_type = [v for v in items if not _is_int(v)]
    if bad_type:
        raise _index_error(
            f"{name}: atom indices must be integers, got {type(bad_type[0]).__name__}",
            _integers(bad_type),
        )
    values = tuple(int(v) for v in items)  # type: ignore[call-overload]
    out_of_range = [v for v in values if not 0 <= v < n]
    if out_of_range:
        raise _index_error(
            f"{name}: atom indices {out_of_range} are outside 0..{n - 1}", out_of_range
        )
    repeats = sorted(v for v, count in Counter(values).items() if count > 1)
    if repeats:
        raise _index_error(f"{name}: atom indices repeat: {repeats}", repeats)
    if not values:
        raise _index_error(f"{name}: an explicit index sequence must not be empty")
    return values


def check_distinct(*indices: int) -> None:
    """Raise ``INVALID_ATOM_INDEX`` when a measure's indices repeat."""
    repeats = sorted({v for v in indices if indices.count(v) > 1})
    if repeats:
        raise _index_error(
            f"atom indices must be distinct, repeated: {repeats}", repeats
        )


def as_real_array(x: object, shape: Sequence[int], *, name: str) -> np.ndarray:
    """A new ``float64`` array of real, finite numbers with the given shape.

    ``-1`` in ``shape`` means any length ``>= 1``. Bool, complex, object and string data fail.
    """
    try:
        arr = np.asarray(x)
    except (TypeError, ValueError) as exc:
        raise _input_error(f"{name}: not an array of real numbers") from exc
    if arr.dtype.kind not in "iuf":
        raise _input_error(f"{name}: needs a real numeric array, got dtype {arr.dtype}")
    want = tuple(shape)
    ok = arr.ndim == len(want) and all(
        (got >= 1) if w == -1 else got == w
        for got, w in zip(arr.shape, want, strict=True)
    )
    if not ok:
        raise _input_error(f"{name}: shape {arr.shape} does not match {want}")
    with np.errstate(
        over="ignore", invalid="ignore"
    ):  # a cast overflow becomes inf, caught below
        out = np.array(arr, dtype=np.float64, copy=True)
    if not np.all(np.isfinite(out)):
        raise _input_error(f"{name}: values must be finite")
    return out


def as_nonzero_direction(x: object, size: int, *, name: str) -> np.ndarray:
    """A unit vector from a nonzero direction, scaled by its largest component first."""
    arr = as_real_array(x, (size,), name=name)
    scale = float(np.max(np.abs(arr)))
    if not np.isfinite(scale) or not scale > 0.0:
        raise _input_error(f"{name}: a nonzero direction is required")
    scaled = arr / scale
    return scaled / np.linalg.norm(scaled)


def as_real_scalar(x: object, *, name: str, positive: bool = False) -> float:
    """A finite real scalar (not a bool); ``> 0`` when ``positive``."""
    ok = isinstance(x, (Integral, float, np.integer, np.floating))
    if not ok or isinstance(x, (bool, np.bool_)):
        raise _input_error(f"{name}: needs a real number, got {type(x).__name__}")
    try:
        value = float(x)  # type: ignore[arg-type]
    except OverflowError as exc:  # an int too large for a float
        raise _input_error(f"{name}: must be finite") from exc
    if not np.isfinite(value):
        raise _input_error(f"{name}: must be finite")
    if positive and not value > 0.0:
        raise _input_error(f"{name}: must be > 0", measured_value=value)
    return value


def as_asset(x: object, *, name: str) -> ChemicalAsset:
    """Reject anything that is not a ``ChemicalAsset``."""
    if not isinstance(x, ChemicalAsset):
        raise _input_error(f"{name}: needs a ChemicalAsset, got {type(x).__name__}")
    return x


@contextmanager
def numeric_guard() -> Iterator[None]:
    """Raise numpy floating-point faults as ``INVALID_GEOMETRY_INPUT`` instead of warning.

    Overflow, invalid and divide faults raise. Underflow is not a fault: a result that rounds
    toward zero is a legitimate tiny number, and the measures judge it by scaled norms.
    """
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            yield
    except FloatingPointError as exc:
        raise _input_error("numeric overflow or invalid operation") from exc


def require_finite(arr: object, *, name: str) -> None:
    """A computed result must be finite (never ``NON_FINITE_COORDINATE``)."""
    if not np.all(np.isfinite(np.asarray(arr, dtype=np.float64))):
        raise _input_error(f"{name}: computed result is not finite")
