"""Conserved-core overlay and covalent bond inference for ``ChemicalAsset``."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

import numpy as np

from eta_chemkit.core.asset import Bond, ChemicalAsset
from eta_chemkit.core.elements import covalent_radius
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.core.frozen import FrozenMap, FrozenModel
from eta_chemkit.geom._checks import (
    as_asset,
    as_real_scalar,
    check_indices,
    numeric_guard,
)
from eta_chemkit.geom._rdkit_rule import cells_in_range, connectivity_edges
from eta_chemkit.geom.alignment import MIN_PAIRS, AlignmentResult, kabsch_align

__all__ = [
    "BOND_RULES",
    "BondRule",
    "MappingResult",
    "infer_bonds",
    "map_conserved_core",
]

_BOND_BLOCK_ROWS = (
    256  # rows of the pairwise matrix held at once; bounds memory to O(256 * n)
)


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
        core_indices_source,
        source.n_atoms,
        name="core_indices_source",
        allow_none=False,
    )
    tgt = check_indices(
        core_indices_target,
        target.n_atoms,
        name="core_indices_target",
        allow_none=False,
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
        "rdkit_connectivity": BondRule(
            name="rdkit_connectivity",
            radius_source="cordero2008",
            metal_variant="l.s.",
            form="additive",
            factor=0.45,
            min_distance=0.40,
            max_distance=5.45,
            hydrogen_pass="rdkit_quick_remove",
            precision="float32_widened",
            citation=(
                "RDKit Release_2026_09_2 (BSD-3-Clause) DetermineConnectivity / ConnectTheDots, "
                "as a behaviour reference: additive 0.45 A, 0.40 A floor, 5.45 A cap, float32 "
                "coordinates and Cordero 2008 radii (low spin for Mn, Fe, Co), quick hydrogen pass; "
                "equals Eta-RxnCat bec7fa5 mapping/report.perceive_bonds on Linux x86-64 for Z 1-96 "
                "except V (Cordero 1.53, RDKit 1.52) and Ra (2.21, 2.20), where pairs within about "
                "0.01 A of the limit can differ"
            ),
        ),
    }
)


def _hits_squared(sq: np.ndarray, r_rows: np.ndarray, r_all: np.ndarray, factor: float):
    """``cordero_scaled``: v0.3.0's comparison of squared distance with the squared limit."""
    limit = factor * (r_rows[:, None] + r_all[None, :])
    return sq <= limit * limit


def _hits_distance(
    sq: np.ndarray, r_rows: np.ndarray, r_all: np.ndarray, factor: float
):
    """``pyykko_scaled``: ``sqrt((dx*dx + dy*dy) + dz*dz) <= factor * (r_i + r_j)``.

    ``sq`` is summed per axis in x, y, z order, which is the order ``np.linalg.norm`` of an
    ``(m, 3)`` array uses, so the distance equals Eta-TSOpt's bit for bit.
    """
    limit = factor * (r_rows[:, None] + r_all[None, :])
    return np.sqrt(sq) <= limit


_RULE_HITS = {
    "cordero_scaled": _hits_squared,
    "pyykko_scaled": _hits_distance,
}  # the rdkit rule has its own engine


def _radius(z: int, lookup: dict[str, str], variant: str | None) -> float | None:
    """The radius of element ``z`` for a rule, or ``None`` when its source holds none.

    A rule with a ``metal_variant`` uses that row where the source has one (Mn, Fe, Co for
    ``"l.s."``) and the element's default row for every other element; that is the rule's definition.
    """
    try:
        if variant is not None:
            try:
                return covalent_radius(z, variant=variant, **lookup)
            except ChemKitError as exc:
                if exc.payload.error_code != ErrorCode.MISSING_ELEMENT_DATA:
                    raise
        return covalent_radius(z, **lookup)
    except ChemKitError as exc:
        if exc.payload.error_code != ErrorCode.MISSING_ELEMENT_DATA:
            raise  # e.g. INVALID_ELEMENT_DATA from a damaged data file
        return None


def _rdkit_bonds(
    xyz: np.ndarray, radii: np.ndarray, atomic_numbers: Sequence[int]
) -> tuple[Bond, ...]:
    """``rdkit_connectivity``: RDKit's ``DetermineConnectivity`` graph (see ``_rdkit_rule``)."""
    far = np.flatnonzero(~cells_in_range(xyz)).tolist()
    if far:
        raise ChemKitError(
            error_code=ErrorCode.INVALID_GEOMETRY_INPUT,
            message=f"coordinates of atoms {far} are too large for the rdkit_connectivity hash key",
            offending_atom_indices=tuple(far),
        )
    is_h = np.array([z == 1 for z in atomic_numbers], dtype=np.bool_)
    with numeric_guard():
        edges = connectivity_edges(xyz, radii, is_h)
    return tuple(Bond(i=i, j=j, order=1.0) for i, j in edges)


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

    ``rdkit_connectivity`` returns the bonds RDKit's ``DetermineConnectivity`` gives (release
    2026.9.2, Linux x86-64, as Eta-RxnCat's ``perceive_bonds`` calls it), in pure numpy: the radii are
    Cordero 2008 with the low-spin row for Mn, Fe and Co (every other element takes its default row,
    which is this rule's definition, not a fallback), a pair bonds when ``0.40 <= d <= 5.45`` and
    ``d <= r_i + r_j + 0.45`` in float32-widened arithmetic, candidates come in RDKit's spatial-hash
    order, and each hydrogen with several bonds keeps one (RDKit's quick-remove pass, then its
    nearest). It takes no ``scale``: any non-``None`` ``scale`` raises ``INVALID_GEOMETRY_INPUT``.
    Divergences from RDKit: V and Ra keep Cordero 2008's 1.53 and 2.21 A where RDKit's table holds
    1.52 and 2.20, so a pair with V or Ra within about 0.01 A of the limit can differ (the claim
    is Z 1-96 except V and Ra); and, raising instead: Z 97-118 raise ``MISSING_ELEMENT_DATA`` (RDKit
    silently uses 1.9 A), and coordinates whose hash key would overflow a 32-bit int (about 1.6e7 A)
    raise ``INVALID_GEOMETRY_INPUT``. On other platforms RDKit itself can differ by an ulp at a
    boundary pair. See ``geom/_rdkit_rule.py`` for the behaviour emulated.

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
    if spec.form == "additive" and scale is not None:
        raise ChemKitError(
            error_code=ErrorCode.INVALID_GEOMETRY_INPUT,
            message=f"scale: rule {rule!r} takes no scale (its extension is fixed); pass None",
        )
    factor = (
        spec.factor
        if scale is None
        else as_real_scalar(scale, name="scale", positive=True)
    )
    # The default rule calls ``covalent_radius(z)`` as v0.3.0 did; only a rule that differs names more.
    lookup: dict[str, str] = {}
    if spec.radius_source != "cordero2008":
        lookup["source"] = spec.radius_source
    by_z: dict[int, float | None] = {}
    for z in asset.atomic_numbers:
        if z not in by_z:
            by_z[z] = _radius(z, lookup, spec.metal_variant)
    missing = [i for i, z in enumerate(asset.atomic_numbers) if by_z[z] is None]
    if missing:
        raise ChemKitError(
            error_code=ErrorCode.MISSING_ELEMENT_DATA,
            message=f"no covalent radius is held for the element of atoms {missing}",
            offending_atom_indices=tuple(missing),
        )
    radii = np.array([by_z[z] for z in asset.atomic_numbers], dtype=np.float64)
    xyz = asset.coords_array()
    if spec.hydrogen_pass == "rdkit_quick_remove":
        return _rdkit_bonds(xyz, radii, asset.atomic_numbers)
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
