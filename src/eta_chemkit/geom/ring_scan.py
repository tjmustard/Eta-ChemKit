"""Focus-first and double-ended Z-matrix builders, and bond, angle and dihedral scans (v0.3.0).

**Builders.** ``build_focused_zmatrix`` and ``build_double_ended_zmatrix`` turn the bond graph
``G`` into a spanning forest that keeps every protected bond (``forest_cut``) and write one
Z-matrix row per atom in work numbering. Their ``cut_bonds`` are the bonds of ``G`` that no row
holds (original numbering, sorted); no protected bond is ever among them. Non-bonded focus or
centre atoms count as joined, so they can open more bonds than ``G``'s own cycles.

**Scans.** ``scan_bond``, ``scan_angle`` and ``scan_dihedral`` move rigid sides: ``G``, the cuts
and the sides come from ``scan_sides`` once, on the input, and no frame re-infers bonds. A scan's
``cut_bonds`` are only the cuts that separate the two sides (the fewest, mission R19), each
reported in every frame as a ring closure with its change in length. The returned assets keep the
input numbering and identity. ChemKit never relaxes the seam: a cut bond is stretched or
compressed as the rigid motion dictates, and the strain is reported, never repaired. Warnings are
returned in each ``ScanFrame``; they are never raised.

Units are angstrom and degrees; indices are 0-based. Every function is pure and runs its
arithmetic inside ``numeric_guard()``.
"""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Iterator, Sequence
from typing import Any, Literal

import numpy as np

from eta_chemkit.core.asset import Bond, ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode, ErrorPayload
from eta_chemkit.core.frozen import FrozenModel
from eta_chemkit.core.permutations import IndexPermutation
from eta_chemkit.geom._checks import (
    as_asset,
    as_real_scalar,
    check_indices,
    numeric_guard,
    require_finite,
)
from eta_chemkit.geom._graph import (
    BondGraph,
    Edge,
    _assemble,
    _check_inputs,
    forest_cut,
    scan_sides,
    select_ring_cut_bond,
)
from eta_chemkit.geom.transforms import (
    MIN_ARM_LENGTH,
    _scaled_norm,
    _with_coords,
    measure_angle,
    measure_dihedral,
    measure_distance,
)
from eta_chemkit.geom.zmatrix import (
    COLLINEAR_MAX_DEG,
    COLLINEAR_MIN_DEG,
    ZMatrixRow,
    _angle_deg,
    _bend_sine,
    _dihedral_deg,
    _frame_defined,
)

__all__ = [
    "RingClosure",
    "ScanFrame",
    "ScanZMatrix",
    "build_double_ended_zmatrix",
    "build_focused_zmatrix",
    "scan_angle",
    "scan_bond",
    "scan_dihedral",
    "select_ring_cut_bond",
]

_TIER_REASON = {
    1: "a stereocentre end",
    2: "a metal end",
    3: "both a metal end and a stereocentre end",
}


class ScanZMatrix(FrozenModel):
    """A builder's result: rows in work numbering, the permutation and the ring openings.

    ``rows`` hold work indices (``atom_idx`` and every reference); ``permutation`` maps original
    to work numbering. ``cut_bonds`` (original numbering, sorted by ``(i, j)``) are the bonds of
    ``G`` that no row holds, so every ring bond the rows leave open (non-bonded focus or centre
    atoms count as joined, so they can open more bonds than ``G``'s cycles); none is protected. ``focus`` is in original
    numbering (the builder's ``focus``, or ``(i, j, k, l)`` of the double-ended builder).
    """

    rows: tuple[ZMatrixRow, ...]
    permutation: IndexPermutation
    cut_bonds: tuple[Bond, ...]
    focus: tuple[int, ...]
    kind: Literal["focused", "double_ended"]


class RingClosure(FrozenModel):
    """One cut bond in one frame: its length and its change from the input length (angstrom)."""

    bond: Bond
    distance: float
    delta: float


class ScanFrame(FrozenModel):
    """One scan frame, in the input numbering.

    ``cut_bonds`` and ``ring_closures`` list the scan's cuts in ``(i, j)`` order (only the cuts
    that separate the scan's sides). ``ring_closure_distance`` and ``ring_closure_delta`` are the
    closure with the largest ``|delta|`` (ties: smallest ``(i, j)``), or ``None`` without a cut.
    ``warnings`` are ``RING_CLOSURE_STRAIN`` (one per cut), ``CUT_BOND_FALLBACK`` (one per cut of
    tier 1-3) and ``ISOLATED_ATOM``, in that order; they are never raised.
    """

    asset: ChemicalAsset
    target_value: float
    cut_bonds: tuple[Bond, ...]
    ring_closure_distance: float | None
    ring_closure_delta: float | None
    ring_closures: tuple[RingClosure, ...]
    warnings: tuple[ErrorPayload, ...]


# ---- argument checks -----------------------------------------------------------------------


def _input_error(message: str, **fields: Any) -> ChemKitError:
    return ChemKitError(
        error_code=ErrorCode.INVALID_GEOMETRY_INPUT, message=message, **fields
    )


def _atoms(
    value: object, n: int, *, name: str, low: int, high: int | None = None
) -> tuple[int, ...]:
    """Step 2: distinct atom indices, ``low`` to ``high`` of them (``high`` defaults to ``low``)."""
    top = low if high is None else high
    indices = check_indices(value, n, name=name, allow_none=False)  # type: ignore[arg-type]
    assert indices is not None
    if not low <= len(indices) <= top:
        wanted = f"exactly {low}" if low == top else f"{low} to {top}"
        raise ChemKitError(
            error_code=ErrorCode.INVALID_ATOM_INDEX,
            message=f"{name}: needs {wanted} distinct atoms, got {len(indices)}",
            offending_atom_indices=indices,
        )
    return indices


def _check_targets(
    kind: str, targets: object, mode: object, strain_tolerance: object
) -> tuple[list[float], str, float]:
    """Step 4: targets, then ``mode``, then ``strain_tolerance`` (all ``INVALID_GEOMETRY_INPUT``)."""
    if isinstance(targets, (str, bytes)) or not isinstance(
        targets, (Sequence, np.ndarray)
    ):
        raise _input_error(
            f"targets: needs a sequence of numbers, got {type(targets).__name__}"
        )
    items = list(targets)
    if not items:
        raise _input_error("targets: needs at least one value")
    values = [as_real_scalar(v, name="targets") for v in items]
    for v in values:
        if kind == "bond" and not v >= MIN_ARM_LENGTH:
            raise _input_error(
                f"targets: a bond target must be >= {MIN_ARM_LENGTH:g} angstrom, got {v!r}",
                measured_value=v,
            )
        if kind == "angle" and not 1.0 <= v <= 179.0:
            raise _input_error(
                f"targets: an angle target must lie in [1.0, 179.0] degrees, got {v!r}",
                measured_value=v,
                expected_range="[1.0, 179.0]",
            )
    if not isinstance(mode, str) or mode not in ("double", "single"):
        raise _input_error(f"mode: must be 'double' or 'single', got {mode!r}")
    tol = as_real_scalar(strain_tolerance, name="strain_tolerance")
    if tol < 0.0:
        raise _input_error("strain_tolerance: must be >= 0", measured_value=tol)
    return values, mode, tol


# ---- builders ------------------------------------------------------------------------------


def _degenerate(
    message: str, atoms: Sequence[int], measured: float | None = None
) -> ChemKitError:
    return ChemKitError(
        error_code=ErrorCode.DEGENERATE_GEOMETRY,
        message=message,
        offending_atom_indices=tuple(atoms),
        measured_value=measured,
    )


class _Placement:
    """Rows in placement order, in original atom numbers; converted to work numbering at the end."""

    def __init__(self, asset: ChemicalAsset, graph: BondGraph) -> None:
        self.symbols = asset.symbols
        self.xyz = asset.coords_array()
        self.adj: dict[int, list[int]] = {v: [] for v in range(graph.n)}
        for i, j in graph.edges:
            self.adj[i].append(j)
            self.adj[j].append(i)
        self.order: list[int] = []
        self.row_of: dict[int, int] = {}
        self.refs: dict[int, tuple[int | None, int | None, int | None]] = {}
        self.values: dict[int, tuple[float | None, float | None, float | None]] = {}

    def dist(self, a: int, b: int) -> float:
        return _scaled_norm(self.xyz[a] - self.xyz[b])

    def add(
        self,
        atom: int,
        refs: tuple[int | None, int | None, int | None],
        values: tuple[float | None, float | None, float | None],
    ) -> None:
        self.row_of[atom] = len(self.order)
        self.order.append(atom)
        self.refs[atom] = refs
        self.values[atom] = values

    def _candidates(self, parent: int, exclude: set[int]) -> Iterator[int]:
        """Reference candidates: the parent's own refs, its placed G neighbours, then the rest."""
        seen = set(exclude)
        own = self.refs[parent]
        for c in (own[0], own[1]):
            if c is not None and c not in seen:
                seen.add(c)
                yield c
        for c in sorted(
            (v for v in self.adj[parent] if v in self.row_of), key=self.row_of.get
        ):  # type: ignore[arg-type]
            if c not in seen:
                seen.add(c)
                yield c
        rest = [p for p in self.order if p not in seen]
        rest.sort(key=lambda p: (self.dist(parent, p), self.row_of[p]))
        yield from rest

    def pick_angle_ref(self, atom: int, parent: int) -> tuple[int, float]:
        xyz = self.xyz
        arm = xyz[atom] - xyz[parent]
        tried: list[tuple[int, float]] = []
        for c in self._candidates(parent, {atom, parent}):
            ang = _angle_deg(arm, xyz[c] - xyz[parent])
            if COLLINEAR_MIN_DEG <= ang <= COLLINEAR_MAX_DEG:
                return c, ang
            tried.append((c, ang))
        return min(tried, key=lambda t: abs(t[1] - 90.0))

    def pick_dihedral_ref(self, atom: int, parent: int, angle_ref: int) -> int:
        xyz = self.xyz
        arm = xyz[parent] - xyz[angle_ref]
        tried: list[int] = []
        for c in self._candidates(parent, {atom, parent, angle_ref}):
            ang = _angle_deg(arm, xyz[c] - xyz[angle_ref])
            if COLLINEAR_MIN_DEG <= ang <= COLLINEAR_MAX_DEG:
                return c
            tried.append(c)
        return max(tried, key=lambda c: _bend_sine(xyz[c], xyz[angle_ref], xyz[parent]))

    def place_child(self, atom: int, parent: int) -> None:
        """Append ``atom`` with ``parent`` as ``bond_ref`` and the guarded angle and dihedral refs."""
        xyz = self.xyz
        length = self.dist(atom, parent)
        if length < MIN_ARM_LENGTH:
            raise _degenerate(
                f"atoms {parent} and {atom} are {length:.3g} A apart, below {MIN_ARM_LENGTH:g} A",
                (parent, atom),
                length,
            )
        row = len(self.order)
        if row == 1:
            self.add(atom, (parent, None, None), (length, None, None))
            return
        angle_ref, angle = self.pick_angle_ref(atom, parent)
        if row == 2:
            self.add(atom, (parent, angle_ref, None), (length, angle, None))
            return
        dihedral_ref = self.pick_dihedral_ref(atom, parent, angle_ref)
        a, b, c = xyz[dihedral_ref], xyz[angle_ref], xyz[parent]
        dihedral = _dihedral_deg(a, b, c, xyz[atom]) if _frame_defined(a, b, c) else 0.0
        self.add(atom, (parent, angle_ref, dihedral_ref), (length, angle, dihedral))

    def fill(self, roots: Sequence[int], tree: dict[int, list[int]]) -> None:
        """Breadth-first from ``roots`` (already placed), then attach every other component."""
        frontier = list(roots)
        self._grow(frontier, tree)
        n = len(self.symbols)
        while len(self.order) < n:
            todo = [v for v in range(n) if v not in self.row_of]
            placed = self.xyz[np.array(self.order)]
            best: tuple[float, int, int] | None = None
            for u in todo:
                d = np.linalg.norm(placed - self.xyz[u], axis=1)
                k = int(np.argmin(d))  # first minimum: the earliest row
                cand = (float(d[k]), k, u)
                if best is None or cand < best:
                    best = cand
            assert best is not None
            _, k, u = best
            self.place_child(u, self.order[k])
            self._grow([u], tree)

    def _grow(self, frontier: list[int], tree: dict[int, list[int]]) -> None:
        queue = deque([frontier])
        while queue:
            layer = queue.popleft()
            nxt: list[int] = []
            for parent in layer:
                for child in sorted(tree[parent]):
                    if child not in self.row_of:
                        self.place_child(child, parent)
                        nxt.append(child)
            if nxt:
                queue.append(nxt)


def _tree(graph: BondGraph, cuts: Sequence[tuple[Edge, int]]) -> dict[int, list[int]]:
    cut = {e for e, _ in cuts}
    tree: dict[int, list[int]] = {v: [] for v in range(graph.n)}
    for i, j in sorted(graph.edges - cut):
        tree[i].append(j)
        tree[j].append(i)
    return tree


def _finish_builder(
    place: _Placement,
    permutation: IndexPermutation,
    graph: BondGraph,
    *,
    focus: tuple[int, ...],
    kind: Literal["focused", "double_ended"],
) -> ScanZMatrix:
    """Rows in work numbering; ``cut_bonds`` are the edges of ``G`` that no row holds."""
    w = permutation.orig_to_work
    held = {
        (min(a, p[0]), max(a, p[0])) for a, p in place.refs.items() if p[0] is not None
    }
    unheld = sorted(e for e in graph.edges if e not in held)

    def conv(v: int | None) -> int | None:
        return None if v is None else int(w[v])

    rows = []
    for atom in place.order:
        (b, a, d), (bl, ad, dd) = place.refs[atom], place.values[atom]
        rows.append(
            ZMatrixRow(
                atom_idx=int(w[atom]),
                symbol=place.symbols[atom],
                bond_ref=conv(b),
                bond_len=bl,
                angle_ref=conv(a),
                angle_deg=ad,
                dihedral_ref=conv(d),
                dihedral_deg=dd,
            )
        )
    return ScanZMatrix(
        rows=tuple(rows),
        permutation=permutation,
        cut_bonds=tuple(Bond(i=i, j=j) for i, j in unheld),
        focus=focus,
        kind=kind,
    )


def build_focused_zmatrix(
    asset: ChemicalAsset,
    focus: Sequence[int],
    *,
    bonds: object = None,
    protected_bonds: object = (),
) -> ScanZMatrix:
    """A Z-matrix whose first rows are the ``focus`` atoms (2 to 4 distinct atoms).

    Work numbering puts ``focus`` at ``0..len(focus)-1`` (``IndexPermutation.from_front_focus``).
    Row ``m`` of the focus is ``focus[m]`` with ``bond_ref = focus[m-1]``, ``angle_ref =
    focus[m-2]`` and ``dihedral_ref = focus[m-3]`` where they exist; an angle arm below
    ``MIN_ARM_LENGTH`` or a dihedral frame that is undefined raises ``DEGENERATE_GEOMETRY``. The
    other atoms follow breadth-first over the spanning forest of ``G`` (the bond graph minus
    ``forest_cut``) from every focus atom, ordered by ``(layer, parent row, original index)``;
    a component with no focus atom is attached to the nearest placed atom as a geometric
    reference only. ``cut_bonds`` are the bonds of ``G`` that no row holds (no protected bond is
    ever one; non-bonded consecutive focus atoms count as joined and can open more bonds than
    ``G``'s cycles); the rows reproduce the input geometry, ring closures included, up to the cut bonds
    themselves, which no row enforces. Fault order: asset, ``focus``, ``bonds`` and
    ``protected_bonds``, ``MISSING_ELEMENT_DATA``, ``DEGENERATE_GEOMETRY``, ``NO_CUTTABLE_BOND``.
    """
    asset = as_asset(asset, name="asset")
    n = asset.n_atoms
    chosen = _atoms(focus, n, name="focus", low=2, high=4)
    asset, protected, explicit = _check_inputs(asset, bonds, protected_bonds)
    graph = _assemble(asset, protected, explicit)
    with numeric_guard():
        place = _Placement(asset, graph)
        xyz = place.xyz
        for m, atom in enumerate(chosen):
            if m == 0:
                place.add(atom, (None, None, None), (None, None, None))
                continue
            bond_ref = chosen[m - 1]
            length = place.dist(atom, bond_ref)
            if length < MIN_ARM_LENGTH:
                raise _degenerate(
                    f"focus atoms {bond_ref} and {atom} are {length:.3g} A apart",
                    (bond_ref, atom),
                    length,
                )
            if m == 1:
                place.add(atom, (bond_ref, None, None), (length, None, None))
                continue
            angle_ref = chosen[m - 2]
            arm = place.dist(angle_ref, bond_ref)
            if arm < MIN_ARM_LENGTH:
                raise _degenerate(
                    f"focus atoms {angle_ref} and {bond_ref} are {arm:.3g} A apart",
                    (angle_ref, bond_ref),
                    arm,
                )
            angle = _angle_deg(
                xyz[atom] - xyz[bond_ref], xyz[angle_ref] - xyz[bond_ref]
            )
            if m == 2:
                place.add(atom, (bond_ref, angle_ref, None), (length, angle, None))
                continue
            dihedral_ref = chosen[m - 3]
            a, b, c = xyz[dihedral_ref], xyz[angle_ref], xyz[bond_ref]
            if not _frame_defined(a, b, c):
                raise _degenerate(
                    f"focus atoms {dihedral_ref}, {angle_ref}, {bond_ref} do not span a plane",
                    (dihedral_ref, angle_ref, bond_ref),
                )
            dihedral = _dihedral_deg(a, b, c, xyz[atom])
            place.add(
                atom, (bond_ref, angle_ref, dihedral_ref), (length, angle, dihedral)
            )
        cuts = forest_cut(graph, chosen)
        place.fill(chosen, _tree(graph, cuts))
    permutation = IndexPermutation.from_front_focus(n, chosen)
    return _finish_builder(place, permutation, graph, focus=chosen, kind="focused")


def build_double_ended_zmatrix(
    asset: ChemicalAsset,
    center_atoms: Sequence[int],
    *,
    bonds: object = None,
    protected_bonds: object = (),
) -> ScanZMatrix:
    """A Z-matrix for a dihedral ``(i, j, k, l)`` scanned from both ends (``center_atoms``).

    Work order is ``j, k, i, l`` then the rest by ascending original index. The rows are ``j``;
    ``k`` (bond ``j``); ``i`` (bond ``j``, angle ``k``); ``l`` (bond ``k``, angle ``j``, dihedral
    ``i``), so the ``l`` row's dihedral is ``measure_dihedral(i, j, k, l)``; a degenerate one
    raises ``DEGENERATE_GEOMETRY``. The other atoms follow as in ``build_focused_zmatrix`` from
    the four roots. ``cut_bonds`` are the bonds of ``G`` that no row holds (never a protected
    bond; the chain pairs ``(i, j)``, ``(j, k)`` and ``(k, l)`` are held by the root rows, so a
    non-bonded one counts as joined); ``focus`` is ``(i, j, k, l)``. Fault order as ``build_focused_zmatrix``.
    """
    asset = as_asset(asset, name="asset")
    n = asset.n_atoms
    i, j, k, l = _atoms(center_atoms, n, name="center_atoms", low=4)
    asset, protected, explicit = _check_inputs(asset, bonds, protected_bonds)
    graph = _assemble(asset, protected, explicit)
    with numeric_guard():
        place = _Placement(asset, graph)
        xyz = place.xyz

        def arm(a: int, b: int) -> float:
            length = place.dist(a, b)
            if length < MIN_ARM_LENGTH:
                raise _degenerate(
                    f"atoms {a} and {b} are {length:.3g} A apart", (a, b), length
                )
            return length

        place.add(j, (None, None, None), (None, None, None))
        place.add(k, (j, None, None), (arm(k, j), None, None))
        angle_i = _angle_deg(xyz[i] - xyz[j], xyz[k] - xyz[j])
        place.add(i, (j, k, None), (arm(i, j), angle_i, None))
        dihedral = measure_dihedral(
            asset, i, j, k, l
        )  # raises DEGENERATE_GEOMETRY itself
        angle_l = _angle_deg(xyz[l] - xyz[k], xyz[j] - xyz[k])
        place.add(l, (k, j, i), (arm(l, k), angle_l, dihedral))
        roots = (j, k, i, l)
        cuts = forest_cut(
            graph, (i, j, k, l)
        )  # chain pairs (i,j), (j,k), (k,l): the root rows
        place.fill(roots, _tree(graph, cuts))
    mapping = {j: 0, k: 1, i: 2, l: 3}
    rest = [v for v in range(n) if v not in mapping]
    mapping.update({v: 4 + r for r, v in enumerate(rest)})
    permutation = IndexPermutation.from_mapping(mapping)
    return _finish_builder(
        place, permutation, graph, focus=(i, j, k, l), kind="double_ended"
    )


# ---- scans ---------------------------------------------------------------------------------


def _wrap(angle: float) -> float:
    """``angle`` in degrees wrapped into ``(-180, 180]``."""
    value = ((angle + 180.0) % 360.0) - 180.0
    return 180.0 if value == -180.0 else value


def _unit(v: np.ndarray) -> np.ndarray:
    """``v`` scaled to unit length without overflow or underflow."""
    return v / _scaled_norm(v)


def _rotation(axis: np.ndarray, angle_deg: float) -> np.ndarray:
    theta = math.radians(angle_deg)
    s, c = math.sin(theta), math.cos(theta)
    k = np.array(
        [[0.0, -axis[2], axis[1]], [axis[2], 0.0, -axis[0]], [-axis[1], axis[0], 0.0]]
    )
    return np.eye(3) + s * k + (1.0 - c) * (k @ k)


def _warnings(
    cuts: Sequence[tuple[Edge, int]],
    closures: Sequence[RingClosure],
    tolerance: float,
    isolated: Sequence[int],
) -> tuple[ErrorPayload, ...]:
    out: list[ErrorPayload] = []
    for closure in closures:
        a, b = closure.bond.i, closure.bond.j
        strained = abs(closure.delta) > tolerance
        out.append(
            ErrorPayload(
                error_code=ErrorCode.RING_CLOSURE_STRAIN,
                severity="WARNING" if strained else "INFO",
                message=(
                    f"ring bond ({a}, {b}) is cut by the scan and re-measured at "
                    f"{closure.distance:.4f} A, {closure.delta:+.4f} A from the input; the seam "
                    "is reported, not relaxed"
                ),
                offending_atom_indices=(a, b),
                measured_value=closure.delta,
                expected_range=f"|delta| <= {tolerance:g}",
            )
        )
    for (a, b), tier in cuts:
        if tier >= 1:
            out.append(
                ErrorPayload(
                    error_code=ErrorCode.CUT_BOND_FALLBACK,
                    severity="WARNING",
                    message=(
                        f"the scan had to cut ring bond ({a}, {b}), which has "
                        f"{_TIER_REASON[tier]}: no cheaper ring bond separated the sides"
                    ),
                    offending_atom_indices=(a, b),
                )
            )
    if isolated:
        out.append(
            ErrorPayload(
                error_code=ErrorCode.ISOLATED_ATOM,
                severity="WARNING",
                message=(
                    f"atoms {list(isolated)} have no bond in the supplied graph and stay with "
                    "the fixed set"
                ),
                offending_atom_indices=tuple(isolated),
            )
        )
    return tuple(out)


def _scan(
    kind: Literal["bond", "angle", "dihedral"],
    asset: ChemicalAsset,
    atoms: object,
    targets: object,
    mode: object,
    bonds: object,
    protected_bonds: object,
    strain_tolerance: object,
) -> list[ScanFrame]:
    asset = as_asset(asset, name="asset")
    n = asset.n_atoms
    size = {"bond": 2, "angle": 3, "dihedral": 4}[kind]
    scan = _atoms(atoms, n, name="atoms", low=size)
    asset, protected, explicit = _check_inputs(asset, bonds, protected_bonds)
    values, move, tol = _check_targets(kind, targets, mode, strain_tolerance)
    graph = _assemble(asset, protected, explicit)

    if kind == "bond":
        current = measure_distance(asset, *scan)
        if current < MIN_ARM_LENGTH:
            raise _degenerate(
                f"bond atoms {scan} are {current:.3g} A apart", scan, current
            )
    elif kind == "angle":
        current = measure_angle(asset, *scan)
        if not 1.0 <= current <= 179.0:
            raise _degenerate(
                f"the angle {current:.6g} degrees has no rotation axis",
                scan,
                current,
            )
    else:
        current = measure_dihedral(asset, *scan)
    sides = scan_sides(graph, kind, scan)  # NO_CUTTABLE_BOND, INVALID_SCAN_DEFINITION

    side_a = np.array(sorted(sides.side_a), dtype=np.intp)
    side_b = np.array(sorted(sides.side_b), dtype=np.intp)
    x0 = asset.coords_array()
    cuts = sides.cuts
    cut_bonds = tuple(Bond(i=a, j=b) for (a, b), _ in cuts)
    base = {e: _scaled_norm(x0[e[0]] - x0[e[1]]) for e, _ in cuts}

    with numeric_guard():
        if kind == "bond":
            direction = _unit(x0[scan[1]] - x0[scan[0]])
            pivot = None
            axis = None
        elif kind == "angle":
            axis = _unit(np.cross(x0[scan[0]] - x0[scan[1]], x0[scan[2]] - x0[scan[1]]))
            pivot = x0[scan[1]].copy()
            direction = None
        else:
            axis = _unit(x0[scan[2]] - x0[scan[1]])
            pivot = x0[scan[1]].copy()
            direction = None

        frames: list[ScanFrame] = []
        for target in values:
            delta = _wrap(target - current) if kind == "dihedral" else target - current
            shift_a, shift_b = (
                (-delta / 2.0, delta / 2.0) if move == "double" else (0.0, delta)
            )
            x = x0.copy()
            for index, amount in ((side_a, shift_a), (side_b, shift_b)):
                if amount == 0.0 or index.size == 0:
                    continue
                if direction is not None:
                    x[index] = x0[index] + amount * direction
                else:
                    assert axis is not None and pivot is not None
                    rot = _rotation(axis, amount)
                    x[index] = (x0[index] - pivot) @ rot.T + pivot
            require_finite(x, name="scan coordinates")
            closures = []
            for (a, b), _tier in cuts:
                dist = _scaled_norm(x[a] - x[b])
                closures.append(
                    RingClosure(
                        bond=Bond(i=a, j=b), distance=dist, delta=dist - base[(a, b)]
                    )
                )
            lead = None
            for (
                c
            ) in closures:  # largest |delta|; ties keep the first, the smallest (a, b)
                if lead is None or abs(c.delta) > abs(lead.delta):
                    lead = c
            frames.append(
                ScanFrame(
                    asset=_with_coords(asset, x),
                    target_value=_wrap(target) if kind == "dihedral" else float(target),
                    cut_bonds=cut_bonds,
                    ring_closure_distance=None if lead is None else lead.distance,
                    ring_closure_delta=None if lead is None else lead.delta,
                    ring_closures=tuple(closures),
                    warnings=_warnings(cuts, closures, tol, graph.isolated),
                )
            )
    return frames


def scan_bond(
    asset: ChemicalAsset,
    atoms: tuple[int, int],
    targets: Sequence[float],
    *,
    mode: str = "double",
    bonds: object = None,
    protected_bonds: object = (),
    strain_tolerance: float = 0.05,
) -> list[ScanFrame]:
    """One frame per target distance (angstrom) between ``atoms = (i, j)``.

    ``G``, the cuts and the two sides come from ``scan_sides`` once, on the input. ``mode="double"``
    moves side A by ``-delta/2`` and side B by ``+delta/2`` along ``unit(x_j - x_i)``;
    ``"single"`` keeps A fixed and moves B by ``delta``. Atoms in neither side never move. Each
    frame keeps the input numbering and identity; ``cut_bonds`` are only the ring bonds cut to
    separate the sides, and each is reported as a ``RingClosure`` (ChemKit never relaxes the seam).
    Scanning one partial bond of a Diels-Alder-like TS with the other protected may cut a covalent
    bond at tier 0, which is legal and reported. Fault order: asset, ``atoms``, ``bonds`` and
    ``protected_bonds``, the other arguments, ``MISSING_ELEMENT_DATA``, degeneracy,
    ``NO_CUTTABLE_BOND``, ``INVALID_SCAN_DEFINITION``.
    """
    return _scan(
        "bond", asset, atoms, targets, mode, bonds, protected_bonds, strain_tolerance
    )


def scan_angle(
    asset: ChemicalAsset,
    atoms: tuple[int, int, int],
    targets: Sequence[float],
    *,
    mode: str = "double",
    bonds: object = None,
    protected_bonds: object = (),
    strain_tolerance: float = 0.05,
) -> list[ScanFrame]:
    """One frame per target angle (degrees, in ``[1, 179]``) ``i-j-k`` at ``atoms = (i, j, k)``.

    Side A holds ``i`` and side B ``k``; atoms in neither (``j`` and anything behind it) never
    move. The rotation axis is ``unit((x_i - x_j) x (x_k - x_j))`` through ``x_j``; ``double`` and
    ``single`` as in ``scan_bond``. A current angle above 179 or below 1 degrees has no axis and
    raises ``DEGENERATE_GEOMETRY``. Everything else is as ``scan_bond``: input numbering, ring
    closures per cut, no relaxation of the seam.
    """
    return _scan(
        "angle", asset, atoms, targets, mode, bonds, protected_bonds, strain_tolerance
    )


def scan_dihedral(
    asset: ChemicalAsset,
    atoms: tuple[int, int, int, int],
    targets: Sequence[float],
    *,
    mode: str = "double",
    bonds: object = None,
    protected_bonds: object = (),
    strain_tolerance: float = 0.05,
) -> list[ScanFrame]:
    """One frame per target dihedral (degrees; any real) ``i-j-k-l`` at ``atoms = (i, j, k, l)``.

    Side A holds ``i, j`` and side B ``k, l``; the rotation is about ``unit(x_k - x_j)`` through
    ``x_j``. ``target_value`` is stored normalised to ``(-180, 180]`` and the move is the wrapped
    difference. ``double`` and ``single`` as in ``scan_bond``. Everything else is as ``scan_bond``:
    input numbering, ring closures per cut (a ring dihedral cuts the fewest bonds that free the
    sides), no relaxation of the seam.
    """
    return _scan(
        "dihedral",
        asset,
        atoms,
        targets,
        mode,
        bonds,
        protected_bonds,
        strain_tolerance,
    )
