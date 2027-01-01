"""Conserved-core overlay and covalent bond inference for ``ChemicalAsset``."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

import numpy as np

from eta_chemkit.core.asset import Bond, ChemicalAsset
from eta_chemkit.core.elements import covalent_radius
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.core.frozen import FrozenMap, FrozenModel
from eta_chemkit.geom._checks import as_asset, as_real_scalar, check_indices, numeric_guard
from eta_chemkit.geom.alignment import MIN_PAIRS, AlignmentResult, kabsch_align

__all__ = ["BOND_RULES", "BondRule", "MappingResult", "infer_bonds", "map_conserved_core"]

_BOND_BLOCK_ROWS = 256  # rows of the pairwise matrix held at once; bounds memory to O(256 * n)


class MappingResult(FrozenModel):
    """A source asset aligned onto a target through a conserved core.

    ``deviations`` holds, per core pair in pair order, the Euclidean distance in angstrom between
    the aligned source atom and its target atom. ``core_rmsd`` equals ``alignment.rmsd`` and
    ``max(deviations)`` equals ``alignment.max_deviation``.
    """

    aligned: ChemicalAsset
    core_pairs: tuple[tuple[int, int], ...]
    deviations: tuple[float, ...]
    core_rmsd: float
    alignment: AlignmentResult


def map_conserved_core(
    source: ChemicalAsset,
    target: ChemicalAsset,
    core_indices_source: Sequence[int],
    core_indices_target: Sequence[int],
) -> MappingResult:
    """Align all of ``source`` onto ``target`` by the paired core atoms.

    ``core_indices_source[k]`` pairs with ``core_indices_target[k]``; paired atoms must have the
    same atomic number (``CORE_MISMATCH``, offending indices are the source atoms). Neither input
    is modified.
    """
    source = as_asset(source, name="source")
    target = as_asset(target, name="target")
    src = check_indices(
        core_indices_source, source.n_atoms, name="core_indices_source", allow_none=False
    )
    tgt = check_indices(
        core_indices_target, target.n_atoms, name="core_indices_target", allow_none=False
    )
    assert src is not None and tgt is not None
    if len(src) != len(tgt):
        raise ChemKitError(
            error_code=ErrorCode.LENGTH_MISMATCH,
            message=f"core lists differ in length: {len(src)} vs {len(tgt)}",
        )
    if len(src) < MIN_PAIRS:
        raise ChemKitError(
            error_code=ErrorCode.DEGENERATE_GEOMETRY,
            message=f"a core needs at least {MIN_PAIRS} pairs, got {len(src)}",
            measured_value=float(len(src)),
        )
    bad = [
        i
        for i, j in zip(src, tgt, strict=True)
        if source.atomic_numbers[i] != target.atomic_numbers[j]
    ]
    if bad:
        raise ChemKitError(
            error_code=ErrorCode.CORE_MISMATCH,
            message="paired core atoms have different atomic numbers",
            offending_atom_indices=tuple(bad),
        )
    aligned, alignment = kabsch_align(source, target, src, tgt)
    with numeric_guard():
        diff = aligned.coords_array()[list(src)] - target.coords_array()[list(tgt)]
        dev = np.linalg.norm(diff, axis=1)
    return MappingResult(
        aligned=aligned,
        core_pairs=tuple(zip(src, tgt, strict=True)),
        deviations=tuple(float(x) for x in dev),
        core_rmsd=alignment.rmsd,
        alignment=alignment,
    )


class BondRule(FrozenModel):
    """A named bond-perception rule, so that a caller can record which rule made a graph.

    ``form`` is ``"scaled"`` (``d <= factor * (r_i + r_j)``) or ``"additive"``
    (``d <= r_i + r_j + factor``). ``min_distance`` and ``max_distance`` are a floor and a cap in
    angstrom, or ``None``. ``hydrogen_pass`` is ``"none"`` or ``"rdkit_quick_remove"``, and
    ``precision`` is ``"float64"`` or ``"float32_widened"``. ``metal_variant`` is ``None`` or the
    ``variant`` passed to ``covalent_radius`` for every element that has one (``"l.s."``).
    """

    name: str
    radius_source: str
    metal_variant: Literal["l.s."] | None
    form: Literal["scaled", "additive"]
    factor: float
    min_distance: float | None
    max_distance: float | None
    hydrogen_pass: Literal["none", "rdkit_quick_remove"]
    precision: Literal["float64", "float32_widened"]
    citation: str


BOND_RULES: FrozenMap[str, BondRule] = FrozenMap(
    {
        "cordero_scaled": BondRule(
            name="cordero_scaled",
            radius_source="cordero2008",
            metal_variant=None,
            form="scaled",
            factor=1.20,
            min_distance=None,
            max_distance=None,
            hydrogen_pass="none",
            precision="float64",
            citation=(
                "Eta-ChemKit v0.3.0 infer_bonds: (d_ij)^2 <= (1.20 (r_i + r_j))^2 with the Cordero "
                "2008 covalent radii, Dalton Trans. 2008, 2832-2838, doi:10.1039/b801115j"
            ),
        ),
        "pyykko_scaled": BondRule(
            name="pyykko_scaled",
            radius_source="pyykko2009",
            metal_variant=None,
            form="scaled",
            factor=1.30,
            min_distance=None,
            max_distance=None,
            hydrogen_pass="none",
            precision="float64",
            citation=(
                "Eta-TSOpt 56a8b81 library/matcher.py covalent_graph: d_ij <= 1.30 (r_i + r_j) "
                "with the Pyykko and Atsumi 2009 radii, Chem. Eur. J. 15, 186-197, "
                "doi:10.1002/chem.200800987"
            ),
        ),
    }
)


def _hits_squared(sq: np.ndarray, r_rows: np.ndarray, r_all: np.ndarray, factor: float):
    """``cordero_scaled``: v0.3.0's comparison of squared distance with the squared limit."""
    limit = factor * (r_rows[:, None] + r_all[None, :])
    return sq <= limit * limit


def _hits_distance(sq: np.ndarray, r_rows: np.ndarray, r_all: np.ndarray, factor: float):
    """``pyykko_scaled``: ``sqrt((dx*dx + dy*dy) + dz*dz) <= factor * (r_i + r_j)``.

    ``sq`` is summed per axis in x, y, z order, which is the order ``np.linalg.norm`` of an
    ``(m, 3)`` array uses, so the distance equals Eta-TSOpt's bit for bit.
    """
    limit = factor * (r_rows[:, None] + r_all[None, :])
    return np.sqrt(sq) <= limit


_RULE_HITS = {"cordero_scaled": _hits_squared, "pyykko_scaled": _hits_distance}


def infer_bonds(
    asset: ChemicalAsset, scale: float | None = None, *, rule: str = "cordero_scaled"
) -> tuple[Bond, ...]:
    """Every pair ``i < j`` that the named rule calls bonded, as order-1.0 bonds.

    ``rule`` is a key of ``BOND_RULES``. ``cordero_scaled`` (the default, v0.3.0's behaviour)
    bonds a pair when ``d_ij**2 <= (scale * (r_i + r_j))**2`` with the Cordero 2008 radii and
    ``scale`` 1.20. ``pyykko_scaled`` bonds it when ``sqrt((dx*dx + dy*dy) + dz*dz) <=
    scale * (r_i + r_j)`` with the Pyykko 2009 radii as transcribed in Eta-TSOpt and ``scale``
    1.30, which equals Eta-TSOpt's ``covalent_graph``. ``scale=None`` means the rule's own factor;
    a given ``scale`` overrides it and must be a finite real number above 0.

    ``d_ij`` is the distance in angstrom and the comparison is inclusive; there is no lower cut-off
    and ``asset.bonds`` is ignored. The result is sorted by ``(i, j)`` and identical on every call.
    An unknown or non-``str`` ``rule`` raises ``INVALID_GEOMETRY_INPUT`` listing the rule names. An
    atom with no radius in the rule's source raises ``MISSING_ELEMENT_DATA`` naming every such
    atom, before any distance is computed.
    """
    if not isinstance(rule, str) or rule not in BOND_RULES:
        raise ChemKitError(
            error_code=ErrorCode.INVALID_GEOMETRY_INPUT,
            message=f"rule: unknown bond rule {rule!r}; registered: {sorted(BOND_RULES)}",
        )
    spec = BOND_RULES[rule]
    asset = as_asset(asset, name="asset")
    factor = spec.factor if scale is None else as_real_scalar(scale, name="scale", positive=True)
    # The default rule calls ``covalent_radius(z)`` as v0.3.0 did; only a rule that differs names more.
    lookup: dict[str, str] = {}
    if spec.radius_source != "cordero2008":
        lookup["source"] = spec.radius_source
    if spec.metal_variant is not None:
        lookup["variant"] = spec.metal_variant
    by_z: dict[int, float | None] = {}
    for z in asset.atomic_numbers:
        if z not in by_z:
            try:
                by_z[z] = covalent_radius(z, **lookup)
            except ChemKitError as exc:
                if exc.payload.error_code != ErrorCode.MISSING_ELEMENT_DATA:
                    raise  # e.g. INVALID_ELEMENT_DATA from a damaged data file
                by_z[z] = None
    missing = [i for i, z in enumerate(asset.atomic_numbers) if by_z[z] is None]
    if missing:
        raise ChemKitError(
            error_code=ErrorCode.MISSING_ELEMENT_DATA,
            message=f"no covalent radius is held for the element of atoms {missing}",
            offending_atom_indices=tuple(missing),
        )
    radii = np.array([by_z[z] for z in asset.atomic_numbers], dtype=np.float64)
    xyz = asset.coords_array()
    n = len(radii)
    hits = _RULE_HITS[rule]
    bonds: list[Bond] = []
    with numeric_guard():
        for start in range(0, n, _BOND_BLOCK_ROWS):
            stop = min(start + _BOND_BLOCK_ROWS, n)
            # Per-axis differences keep the working set at (block, n); no (block, n, 3) array.
            sq = np.zeros((stop - start, n))
            for axis in range(3):
                diff = xyz[start:stop, axis, None] - xyz[None, :, axis]
                sq += diff * diff
            hit = hits(sq, radii[start:stop], radii, factor)
            rows, cols = np.nonzero(hit)
            keep = cols > rows + start
            bonds.extend(
                Bond(i=int(r) + start, j=int(c), order=1.0)
                for r, c in zip(rows[keep], cols[keep], strict=True)
            )
    return tuple(bonds)
