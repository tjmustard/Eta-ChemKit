"""``IndexPermutation``: a validated bijection on ``0..n-1`` that reorders a ``ChemicalAsset``.

Indices are 0-based throughout (D-6). ``orig_to_work[o] = w`` means original atom ``o`` sits at
work index ``w``; ``work_to_orig`` is its exact inverse. One ``mode="before"`` validator runs
every check, so no invalid permutation can exist. Step 0 faults (a misspelt keyword, a
non-mapping field) are Pydantic ``ValidationError``s; every other fault is a ``ChemKitError``
with code ``INVALID_PERMUTATION``, raised unwrapped through Pydantic.
"""

# ruff: noqa: TRY004  (step-0 type faults must be ValueError: Pydantic wraps only ValueError)

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Self

import numpy as np
from pydantic import model_validator

from eta_chemkit.core.asset import Bond, ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.core.frozen import FrozenMap, FrozenModel

__all__ = ["IndexPermutation"]

_FIELDS = ("orig_to_work", "work_to_orig")


def _fail(
    message: str, *, indices: Sequence[int] = (), expected: str | None = None
) -> ChemKitError:
    return ChemKitError(
        error_code=ErrorCode.INVALID_PERMUTATION,
        message=message,
        offending_atom_indices=tuple(indices),
        expected_range=expected,
    )


def _as_int(value: Any) -> int | None:
    """``value`` as an ``int``, or ``None`` for ``bool``, floats and anything non-integral."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int | np.integer):
        return int(value)
    return None


def _clean_map(name: str, raw: Mapping[Any, Any]) -> dict[int, int]:
    """Copy ``raw`` to a plain ``dict[int, int]``; ``bool`` or non-integer keys/values fail."""
    if len(raw) == 0:
        raise _fail("a permutation needs at least one atom", expected="n_atoms >= 1")
    out: dict[int, int] = {}
    for key, value in raw.items():
        k, v = _as_int(key), _as_int(value)
        if k is None or v is None:
            raise _fail(
                f"{name}: keys and values must be integers (bool is not): {key!r} -> {value!r}"
            )
        out[k] = v
    return out


class IndexPermutation(FrozenModel):
    """A bijection on ``0..n-1`` with its exact inverse; both maps are read-only."""

    orig_to_work: FrozenMap[int, int]
    work_to_orig: FrozenMap[int, int]

    @model_validator(mode="before")
    @classmethod
    def _check(cls, data: Any) -> Any:
        if isinstance(data, IndexPermutation) or not isinstance(data, Mapping):
            return data

        # Step 0: types. Pydantic reports these as ValidationError.
        unknown = [k for k in data if k not in _FIELDS]
        if unknown:
            raise ValueError(f"unknown field(s): {sorted(map(str, unknown))}")
        missing = [k for k in _FIELDS if k not in data]
        if missing:
            raise ValueError(f"missing required field(s): {missing}")
        for name in _FIELDS:
            if not isinstance(data[name], Mapping):
                raise ValueError(f"{name} must be a mapping")

        o2w = _clean_map("orig_to_work", data["orig_to_work"])
        w2o = _clean_map("work_to_orig", data["work_to_orig"])

        n = len(o2w)
        expected = f"a bijection on 0..{n - 1}"
        if len(w2o) != n:
            raise _fail(
                f"the two maps differ in size: {n} vs {len(w2o)}", expected=expected
            )
        stray = sorted(k for k in o2w if not 0 <= k < n)
        if stray:
            raise _fail(
                f"orig_to_work must be total over 0..{n - 1}; offending keys {stray}",
                indices=[k for k in stray if k >= 0],
                expected=expected,
            )
        if sorted(o2w.values()) != list(range(n)):
            raise _fail(
                f"orig_to_work must be injective onto 0..{n - 1}", expected=expected
            )
        if sorted(w2o) != list(range(n)):
            raise _fail(
                f"work_to_orig must be total over 0..{n - 1}", expected=expected
            )
        wrong = sorted(o for o, w in o2w.items() if w2o[w] != o)
        if wrong:
            raise _fail(
                "work_to_orig is not the inverse of orig_to_work",
                indices=wrong,
                expected=expected,
            )
        return {"orig_to_work": FrozenMap(o2w), "work_to_orig": FrozenMap(w2o)}

    @property
    def n_atoms(self) -> int:
        """Number of atoms the permutation acts on (``>= 1``)."""
        return len(self.orig_to_work)

    @classmethod
    def from_mapping(cls, orig_to_work: Mapping[int, int]) -> Self:
        """Build from ``orig_to_work`` alone, deriving ``work_to_orig``."""
        inverse: dict[Any, Any] = {}
        if isinstance(orig_to_work, Mapping):
            try:
                inverse = {v: k for k, v in orig_to_work.items()}
            except TypeError:  # an unhashable value: the validator reports it
                inverse = {}
        return cls(orig_to_work=orig_to_work, work_to_orig=inverse)

    @classmethod
    def from_front_focus(cls, n_atoms: int, focus_indices: Sequence[int]) -> Self:
        """Move ``focus_indices`` to ``0..k-1`` in the order given; the rest keep their order."""
        n = _as_int(n_atoms)
        if n is None or n < 1:
            raise _fail(
                f"n_atoms must be an integer >= 1 (bool is not): {n_atoms!r}",
                expected=">= 1",
            )
        is_seq = (
            focus_indices.ndim >= 1
            if isinstance(focus_indices, np.ndarray)
            else isinstance(focus_indices, Sequence)
            and not isinstance(focus_indices, str | bytes)
        )
        if not is_seq:
            raise _fail(
                f"focus_indices must be a sequence of integers: {focus_indices!r}"
            )
        focus: list[int] = []
        for raw in focus_indices:
            idx = _as_int(raw)
            if idx is None:
                raise _fail(f"focus indices must be integers (bool is not): {raw!r}")
            if not 0 <= idx < n:
                raise _fail(
                    f"focus index {idx} is outside 0..{n - 1}",
                    indices=[idx] if idx >= 0 else (),
                    expected=f"0..{n - 1}",
                )
            focus.append(idx)
        if len(set(focus)) != len(focus):
            dup = sorted({i for i in focus if focus.count(i) > 1})
            raise _fail(f"duplicate focus index(es) {dup}", indices=dup)
        chosen = set(focus)
        order = focus + [
            i for i in range(n) if i not in chosen
        ]  # order[w] = original index
        return cls(
            orig_to_work={o: w for w, o in enumerate(order)},
            work_to_orig=dict(enumerate(order)),
        )

    def apply(self, asset: ChemicalAsset) -> ChemicalAsset:
        """Reorder ``asset`` so original atom ``work_to_orig[w]`` sits at work index ``w``."""
        return self._permute(asset, self.orig_to_work, self.work_to_orig)

    def invert(self, asset: ChemicalAsset) -> ChemicalAsset:
        """The inverse of ``apply``: the same reordering with the two maps swapped."""
        return self._permute(asset, self.work_to_orig, self.orig_to_work)

    def _permute(
        self, asset: ChemicalAsset, to_new: Mapping[int, int], to_old: Mapping[int, int]
    ) -> ChemicalAsset:
        """Atom ``to_old[new]`` moves to index ``new``; charge, multiplicity, provenance stay; charges move with their atoms."""
        if not isinstance(asset, ChemicalAsset):
            raise _fail(f"expected a ChemicalAsset, got {type(asset).__name__}")
        if asset.n_atoms != self.n_atoms:
            raise _fail(
                f"the asset has {asset.n_atoms} atoms, the permutation acts on {self.n_atoms}",
                expected=f"{self.n_atoms} atoms",
            )
        order = [to_old[w] for w in range(self.n_atoms)]
        bonds = []
        for b in asset.bonds:
            i, j = sorted((to_new[b.i], to_new[b.j]))
            bonds.append(Bond(i=i, j=j, order=b.order))
        bonds.sort(key=lambda b: (b.i, b.j))
        maps = asset.atom_map_ids
        charges = asset.formal_charges
        return ChemicalAsset(
            symbols=tuple(asset.symbols[o] for o in order),
            atomic_numbers=tuple(asset.atomic_numbers[o] for o in order),
            coords=tuple(asset.coords[o] for o in order),
            charge=asset.charge,
            multiplicity=asset.multiplicity,
            bonds=tuple(bonds),
            atom_map_ids=None if maps is None else tuple(maps[o] for o in order),
            formal_charges=None if charges is None else tuple(charges[o] for o in order),
            provenance=asset.provenance,
        )
