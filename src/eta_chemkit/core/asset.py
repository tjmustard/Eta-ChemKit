"""``Bond`` and ``ChemicalAsset``: the immutable structure every other module consumes.

Every domain check runs in one ``model_validator(mode="before")`` on the raw input, in a
fixed order (mission section 5.4, R1), so field order never decides which error code wins.
The validator also normalises (numpy to Python floats and ints, raw bonds to sorted ``Bond``
values, provenance to ``FrozenMap``); the strict fields then only see well-typed values.

Step 0 faults (a misspelt keyword, a string coordinate, a non-sequence ``symbols``) are
Pydantic ``ValidationError``s. Every other fault is a ``ChemKitError`` with a registered
code, raised unwrapped through Pydantic.
"""

# ruff: noqa: TRY004  (step-0 type faults must be ValueError: Pydantic wraps only ValueError)

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from numbers import Real
from typing import Any, Self

import numpy as np
from pydantic import SerializerFunctionWrapHandler, model_serializer, model_validator

from eta_chemkit.core.elements import SYMBOLS, symbol_to_z, z_to_symbol
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.core.frozen import FrozenMap, FrozenModel

__all__ = ["Bond", "ChemicalAsset"]

_ASSET_FIELDS = frozenset(
    {
        "symbols",
        "atomic_numbers",
        "coords",
        "charge",
        "multiplicity",
        "bonds",
        "atom_map_ids",
        "formal_charges",
        "provenance",
    }
)
_BOND_FIELDS = frozenset({"i", "j", "order"})


def _fail(
    code: ErrorCode,
    message: str,
    *,
    indices: Sequence[int] = (),
    measured: float | None = None,
    expected: str | None = None,
) -> ChemKitError:
    return ChemKitError(
        error_code=code,
        message=message,
        offending_atom_indices=tuple(indices),
        measured_value=measured,
        expected_range=expected,
    )


def _is_seq(value: Any) -> bool:
    """A real sequence: a list, tuple or numpy array of ndim >= 1, never a ``str`` or ``bytes``."""
    if isinstance(value, np.ndarray):
        return value.ndim >= 1
    return isinstance(value, Sequence) and not isinstance(
        value, str | bytes | bytearray
    )


def _as_int(value: Any) -> int | None:
    """``value`` as an ``int``, or ``None`` for ``bool``, floats and anything non-integral."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int | np.integer):
        return int(value)
    return None


def _as_float(value: Any) -> float:
    """``float(value)``; an int too large for a float is infinity."""
    try:
        return float(value)
    except OverflowError:
        return math.inf


def _real(value: Any) -> float:
    """A real number (no ``bool``, no string) as a Python float, else a step-0 ``ValueError``."""
    if isinstance(value, bool | np.bool_) or not isinstance(value, Real):
        raise ValueError(
            f"coordinates must be real numbers, got {type(value).__name__}"
        )
    return _as_float(value)


def _read_coords(raw: Any) -> tuple[int, tuple[tuple[float, float, float], ...] | None]:
    """Parse raw coordinates into ``(row count, rows)``; ``rows`` is ``None`` for a bad shape.

    A non-numeric element is a step-0 ``ValueError``. Shape faults are reported later, as
    ``LENGTH_MISMATCH``, so the caller can order them after ``EMPTY_ASSET``.
    """
    if isinstance(raw, np.ndarray):
        if raw.ndim == 0:
            raise ValueError("coords must be a sequence of (x, y, z) rows")
        if raw.dtype.kind in "iuf":
            ok = raw.ndim == 2 and raw.shape[1] == 3
            rows = (
                tuple(tuple(r) for r in raw.astype(np.float64).tolist()) if ok else None
            )
            return raw.shape[0], rows  # type: ignore[return-value]
        raw = raw.tolist()
    if not _is_seq(raw):
        raise ValueError("coords must be a sequence of (x, y, z) rows")
    shape_ok = True
    rows_out: list[tuple[float, ...]] = []
    for row in raw:
        if isinstance(row, np.ndarray):
            row = row.tolist()
        if _is_seq(row):
            values: list[float] = []
            for value in row:
                if _is_seq(value):
                    shape_ok = False
                else:
                    values.append(_real(value))
            if len(row) != 3:
                shape_ok = False
            rows_out.append(tuple(values))
        else:
            _real(
                row
            )  # a string, bool or None row is a type fault; a bare number a shape fault
            shape_ok = False
    return len(raw), (tuple(rows_out) if shape_ok else None)  # type: ignore[return-value]


def _bond_fields(item: Any) -> tuple[int, int, float]:
    """Read and type-check one raw bond; raises ``INVALID_BOND``. Does not check ranges."""
    if isinstance(item, Bond):
        i, j, order = item.i, item.j, item.order
    elif isinstance(item, Mapping):
        if not set(item) <= _BOND_FIELDS or "i" not in item or "j" not in item:
            raise _fail(
                ErrorCode.INVALID_BOND,
                f"a bond mapping needs i, j and optional order: {item!r}",
            )
        i, j, order = item["i"], item["j"], item.get("order", 1.0)
    elif _is_seq(item) and len(item) in (2, 3):
        i, j = item[0], item[1]
        order = item[2] if len(item) == 3 else 1.0
    else:
        raise _fail(
            ErrorCode.INVALID_BOND,
            f"a bond is (i, j), (i, j, order) or a mapping: {item!r}",
        )
    ii, jj = _as_int(i), _as_int(j)
    if ii is None or jj is None:
        raise _fail(
            ErrorCode.INVALID_BOND,
            f"bond indices must be integers (bool is not): {(i, j)!r}",
        )
    if isinstance(order, bool | np.bool_) or not isinstance(order, Real):
        raise _fail(
            ErrorCode.INVALID_BOND, f"bond order must be a real number: {order!r}"
        )
    value = _as_float(order)
    if not math.isfinite(value) or value <= 0:
        raise _fail(
            ErrorCode.INVALID_BOND,
            f"bond order must be finite and > 0: {order!r}",
            measured=value if math.isfinite(value) else None,
            expected="finite, > 0",
        )
    return ii, jj, value


class Bond(FrozenModel):
    """A bond between atoms ``i < j`` (0-based) with a positive finite ``order``."""

    i: int
    j: int
    order: float = 1.0

    @model_validator(mode="before")
    @classmethod
    def _check(cls, data: Any) -> Any:
        if isinstance(data, Bond) or not isinstance(data, Mapping):
            return data
        unknown = [k for k in data if k not in _BOND_FIELDS]
        if unknown:
            raise ValueError(f"unknown field(s): {sorted(map(str, unknown))}")
        if "i" not in data or "j" not in data:
            raise ValueError("a bond needs i and j")
        i, j, order = _bond_fields(data)
        if not 0 <= i < j:
            raise _fail(
                ErrorCode.INVALID_BOND, f"a bond needs 0 <= i < j, got i={i}, j={j}"
            )
        return {"i": i, "j": j, "order": order}


class ChemicalAsset(FrozenModel):
    """An immutable, internally consistent molecular structure.

    ``atom_map_ids`` holds ``>= 0`` values, non-zero values unique, ``0`` meaning unmapped.
    ``formal_charges`` (optional) holds one integer per atom and sums to ``charge``; ``None``
    (no charge sites) and a tuple of zeros are different values, and ``None`` is left out of
    every dump so a v0.5.0 asset's JSON is unchanged.
    ``bonds`` are stored sorted by ``(i, j)``. Coordinates are in angstrom.
    """

    symbols: tuple[str, ...]
    atomic_numbers: tuple[int, ...]
    coords: tuple[tuple[float, float, float], ...]
    charge: int = 0
    multiplicity: int = 1
    bonds: tuple[Bond, ...] = ()
    atom_map_ids: tuple[int, ...] | None = None
    formal_charges: tuple[int, ...] | None = None
    provenance: FrozenMap[str, str] = FrozenMap()

    @model_validator(mode="before")
    @classmethod
    def _normalise(cls, data: Any) -> Any:
        if isinstance(data, ChemicalAsset) or not isinstance(data, Mapping):
            return data

        # Step 0: types. Pydantic reports these as ValidationError.
        unknown = [k for k in data if k not in _ASSET_FIELDS]
        if unknown:
            raise ValueError(f"unknown field(s): {sorted(map(str, unknown))}")
        missing = [k for k in ("symbols", "atomic_numbers", "coords") if k not in data]
        if missing:
            raise ValueError(f"missing required field(s): {missing}")
        for name in ("symbols", "atomic_numbers"):
            if not _is_seq(data[name]):
                raise ValueError(f"{name} must be a sequence")
        n_rows, rows = _read_coords(data["coords"])
        raw_maps = data.get("atom_map_ids")
        if raw_maps is not None and not _is_seq(raw_maps):
            raise ValueError("atom_map_ids must be a sequence or None")
        raw_charges = data.get("formal_charges")
        if raw_charges is not None:
            if not _is_seq(raw_charges):
                raise ValueError("formal_charges must be a sequence or None")
            if any(_as_int(c) is None for c in raw_charges):
                raise ValueError("formal_charges must be integers (bool is not)")
        raw_bonds = data.get("bonds", ())
        if not _is_seq(raw_bonds):
            raise ValueError("bonds must be a sequence")
        raw_prov = data.get("provenance", {})
        if not isinstance(raw_prov, Mapping):
            raise ValueError("provenance must be a mapping")
        for key, value in raw_prov.items():
            if not isinstance(key, str) or not isinstance(value, str):
                raise ValueError("provenance keys and values must be strings")

        symbols = list(data["symbols"])
        numbers = list(data["atomic_numbers"])
        n = len(symbols)

        # Step 1: EMPTY_ASSET
        if n == 0 or n_rows == 0:
            raise _fail(ErrorCode.EMPTY_ASSET, "an asset needs at least one atom")

        # Step 2: LENGTH_MISMATCH
        if rows is None:
            raise _fail(
                ErrorCode.LENGTH_MISMATCH,
                "coords must have shape (n, 3): every row needs exactly three numbers",
                expected="(n, 3)",
            )
        lengths = {"symbols": n, "atomic_numbers": len(numbers), "coords": len(rows)}
        if raw_maps is not None:
            lengths["atom_map_ids"] = len(raw_maps)
        if raw_charges is not None:
            lengths["formal_charges"] = len(raw_charges)
        if len(set(lengths.values())) > 1:
            raise _fail(
                ErrorCode.LENGTH_MISMATCH, f"per-atom lengths disagree: {lengths}"
            )

        # Step 3: INVALID_ELEMENT
        for idx, (sym, z) in enumerate(zip(symbols, numbers, strict=True)):
            if not isinstance(sym, str) or sym not in SYMBOLS:
                raise _fail(
                    ErrorCode.INVALID_ELEMENT,
                    f"atom {idx}: unknown or non-canonical element symbol {sym!r}",
                    indices=(idx,),
                    expected="canonical symbol, e.g. 'Cl'",
                )
            zi = _as_int(z)
            if zi is None or not 1 <= zi <= len(SYMBOLS):
                raise _fail(
                    ErrorCode.INVALID_ELEMENT,
                    f"atom {idx}: atomic number must be an integer in 1-{len(SYMBOLS)}: {z!r}",
                    indices=(idx,),
                    expected=f"1-{len(SYMBOLS)}",
                )
        numbers = [int(_as_int(z) or 0) for z in numbers]
        symbols = [str(s) for s in symbols]

        # Step 4: SYMBOL_NUMBER_MISMATCH
        mismatched = [
            i
            for i, (s, z) in enumerate(zip(symbols, numbers, strict=True))
            if symbol_to_z(s) != z
        ]
        if mismatched:
            first = mismatched[0]
            raise _fail(
                ErrorCode.SYMBOL_NUMBER_MISMATCH,
                f"atom {first}: symbol {symbols[first]!r} is not atomic number {numbers[first]}"
                f" ({z_to_symbol(numbers[first])!r})",
                indices=mismatched,
            )

        # Step 5: NON_FINITE_COORDINATE
        bad = [
            i for i, row in enumerate(rows) if not all(math.isfinite(v) for v in row)
        ]
        if bad:
            raise _fail(
                ErrorCode.NON_FINITE_COORDINATE,
                f"non-finite coordinate in atom(s) {bad}",
                indices=bad,
            )

        # Step 6: INVALID_CHARGE
        raw_charge = data.get("charge", 0)
        charge = _as_int(raw_charge)
        if charge is None:
            raise _fail(
                ErrorCode.INVALID_CHARGE,
                f"charge must be an integer (bool is not): {raw_charge!r}",
            )

        # Step 7: INVALID_MULTIPLICITY
        raw_mult = data.get("multiplicity", 1)
        mult = _as_int(raw_mult)
        if mult is None:
            raise _fail(
                ErrorCode.INVALID_MULTIPLICITY,
                f"multiplicity must be an integer (bool is not): {raw_mult!r}",
            )
        if mult < 1:
            raise _fail(
                ErrorCode.INVALID_MULTIPLICITY,
                f"multiplicity must be >= 1, got {mult}",
                measured=float(mult),
                expected=">= 1",
            )

        # Step 8: INVALID_BOND
        parsed: dict[tuple[int, int], float] = {}
        for item in raw_bonds:
            i, j, order = _bond_fields(item)
            if i < 0 or j < 0 or i >= j or j >= n:
                raise _fail(
                    ErrorCode.INVALID_BOND,
                    f"bond ({i}, {j}) needs 0 <= i < j < {n}",
                    indices=[k for k in (i, j) if 0 <= k < n],
                    expected=f"0 <= i < j < {n}",
                )
            if (i, j) in parsed:
                raise _fail(
                    ErrorCode.INVALID_BOND, f"duplicate bond ({i}, {j})", indices=(i, j)
                )
            parsed[(i, j)] = order
        bonds = tuple(Bond(i=i, j=j, order=o) for (i, j), o in sorted(parsed.items()))

        # Step 9: INVALID_ATOM_MAP
        maps: tuple[int, ...] | None = None
        if raw_maps is not None:
            ids: list[int] = []
            seen: set[int] = set()
            for idx, value in enumerate(raw_maps):
                mid = _as_int(value)
                if mid is None or mid < 0:
                    raise _fail(
                        ErrorCode.INVALID_ATOM_MAP,
                        f"atom {idx}: atom map id must be an integer >= 0 (bool is not): {value!r}",
                        indices=(idx,),
                    )
                if mid != 0 and mid in seen:
                    raise _fail(
                        ErrorCode.INVALID_ATOM_MAP,
                        f"atom {idx}: atom map id {mid} is repeated",
                        indices=(idx,),
                    )
                seen.add(mid)
                ids.append(mid)
            maps = tuple(ids)

        # Step 10: INVALID_CHARGE (formal charges must sum to the total charge)
        charges: tuple[int, ...] | None = None
        if raw_charges is not None:
            charges = tuple(int(_as_int(c) or 0) for c in raw_charges)
            if sum(charges) != charge:
                raise _fail(
                    ErrorCode.INVALID_CHARGE,
                    f"formal_charges sum to {sum(charges)}, but charge is {charge}",
                    measured=float(sum(charges)),
                    expected=f"sum equal to charge ({charge})",
                )

        return {
            "symbols": tuple(symbols),
            "atomic_numbers": tuple(numbers),
            "coords": rows,
            "charge": charge,
            "multiplicity": mult,
            "bonds": bonds,
            "atom_map_ids": maps,
            "formal_charges": charges,
            "provenance": FrozenMap(dict(raw_prov)),
        }

    @model_serializer(mode="wrap")
    def _omit_absent_formal_charges(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, Any]:
        """Leave ``formal_charges`` out of a dump only when it is ``None`` (v0.5.0 bytes, R8).

        A wrap-mode ``model_serializer`` (documented in pydantic 2.6) rather than
        ``exclude_none``, which would also drop ``atom_map_ids: null``.
        """
        dumped = handler(self)
        if self.formal_charges is None:
            dumped.pop("formal_charges", None)
        return dumped  # type: ignore[no-any-return]

    @property
    def n_atoms(self) -> int:
        """Number of atoms."""
        return len(self.symbols)

    def coords_array(self) -> np.ndarray:
        """A fresh, read-only ``(n, 3)`` ``float64`` copy of the coordinates."""
        array = np.array(self.coords, dtype=np.float64)
        array.setflags(write=False)
        return array

    @classmethod
    def from_symbols(cls, symbols: Sequence[str], coords: Any, **kw: Any) -> Self:
        """Build an asset from symbols alone, filling ``atomic_numbers``.

        An unknown symbol gets the placeholder ``0`` so the validator reports it as
        ``INVALID_ELEMENT`` in its normal place in the order.
        """
        if not _is_seq(symbols):
            return cls(symbols=symbols, atomic_numbers=(), coords=coords, **kw)
        numbers = tuple(
            symbol_to_z(s) if isinstance(s, str) and s in SYMBOLS else 0
            for s in symbols
        )
        return cls(symbols=tuple(symbols), atomic_numbers=numbers, coords=coords, **kw)
