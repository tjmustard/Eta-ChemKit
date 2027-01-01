"""Bond graph, ring blocks, cut ranking and the ring-cut selector (private; v0.3.0 slice 03).

Everything here is iterative: bridges and blocks use an explicit DFS stack, distances and
components use a queue, so a 5,000-atom ring or chain never reaches the recursion limit.
Atoms are 0-based and an edge is a sorted pair ``(i, j)`` with ``i < j``.

**No protected edge is ever cut.** Every function that chooses a cut leaves protected edges out of
its candidates and raises ``NO_CUTTABLE_BOND`` when nothing else is left. A metal or stereocentre
end only moves a bond down the ranking (a tier); it never excludes one.

**The ranking key** (mission R12), smallest first, is shared by ``select_ring_cut_bond``,
``forest_cut`` and ``scan_sides``::

    (touches_target, tier, -distance, i, j)

``touches_target`` is 1 when either end is a target atom; ``tier`` is ``2 * (an end is a metal) +
(an end is a stereocentre)``; ``distance`` is the fewest hops in ``G`` (plus the virtual pivot
edge, when there is one) from either end to any target atom.
"""

from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Literal

import numpy as np

from eta_chemkit.core.asset import Bond, ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.geom._checks import _is_int, as_asset, check_indices
from eta_chemkit.geom.mapping import infer_bonds

__all__ = [
    "METAL_Z",
    "BondGraph",
    "ScanSides",
    "blocks",
    "bridges",
    "build_graph",
    "forest_cut",
    "hop_distance",
    "normalise_pairs",
    "scan_sides",
    "select_ring_cut_bond",
    "stereocentres",
]

Edge = tuple[int, int]

# D-6: groups 1-2 except H; the d block (Z 21-30, 39-48, 72-80, 104-112); the lanthanoids and
# actinoids; and the post-transition metals Al, Ga, In, Sn, Tl, Pb, Bi, Po, Nh, Fl, Mc, Lv. The
# metalloids B, Si, Ge, As, Sb and Te are not metals.
METAL_Z: frozenset[int] = frozenset(
    {3, 4, 11, 12, 19, 20, 37, 38, 55, 56, 87, 88}
    | set(range(21, 31))
    | set(range(39, 49))
    | set(range(72, 81))
    | set(range(104, 113))
    | set(range(57, 72))
    | set(range(89, 104))
    | {13, 31, 49, 50, 81, 82, 83, 84, 113, 114, 115, 116}
)


@dataclass(frozen=True)
class BondGraph:
    """The bond graph ``G`` of one asset: covalent edges plus protected edges.

    ``edges`` is ``G`` (covalent union protected; a protected pair that is also covalent is one
    edge, protected). ``supplied`` is true when the covalent edges came from ``bonds`` or
    ``asset.bonds`` rather than from inference. ``isolated`` lists the degree-0 atoms of a supplied
    graph with ``n >= 2`` (an inferred graph's isolated atom is physical, so it is not reported).
    ``atomic_numbers`` lets the cut ranking compute its tiers; empty means every tier is 0.
    """

    n: int
    edges: frozenset[Edge]
    protected: frozenset[Edge]
    supplied: bool
    isolated: tuple[int, ...]
    atomic_numbers: tuple[int, ...] = ()


@dataclass(frozen=True)
class ScanSides:
    """The result of ``scan_sides``: the minimal cut set and the two moving sides.

    ``cuts`` holds ``(edge, tier)`` sorted by edge; ``fixed`` is every atom in neither side.
    """

    cuts: tuple[tuple[Edge, int], ...]
    side_a: frozenset[int]
    side_b: frozenset[int]
    fixed: frozenset[int]


# ---- errors -------------------------------------------------------------------------------


def _bond_error(message: str) -> ChemKitError:
    return ChemKitError(error_code=ErrorCode.INVALID_BOND, message=message)


def _index_error(message: str, offending: Sequence[int] = ()) -> ChemKitError:
    return ChemKitError(
        error_code=ErrorCode.INVALID_ATOM_INDEX,
        message=message,
        offending_atom_indices=tuple(offending),
    )


def _fmt(edges: Iterable[Edge]) -> str:
    listed = sorted(edges)
    return ", ".join(f"({i}, {j})" for i, j in listed) if listed else "none"


def _no_cut(
    message: str, protected: Iterable[Edge], excluded: Iterable[Edge]
) -> ChemKitError:
    protected, excluded = sorted(set(protected)), sorted(set(excluded) - set(protected))
    atoms = sorted({v for e in (*protected, *excluded) for v in e})
    return ChemKitError(
        error_code=ErrorCode.NO_CUTTABLE_BOND,
        message=message,
        offending_atom_indices=tuple(atoms),
        suggested_fix=(
            f"protected bonds: {_fmt(protected)}; excluded bonds (adjacent target atoms): "
            f"{_fmt(excluded)}; unprotect a bond or choose other target atoms"
        ),
    )


# ---- normalisation and construction --------------------------------------------------------


def _pair(item: object, n: int, *, name: str) -> Edge:
    if isinstance(item, Bond):
        i: object = item.i
        j: object = item.j
    elif (
        isinstance(item, (list, tuple))
        or (isinstance(item, np.ndarray) and item.ndim == 1)
    ) and len(item) == 2:
        i, j = item[0], item[1]
    else:
        raise _bond_error(
            f"{name}: a pair is a Bond or a sequence of two integers, got {item!r}"
        )
    if not (_is_int(i) and _is_int(j)):
        raise _bond_error(
            f"{name}: pair indices must be integers (bool is not): {item!r}"
        )
    a, b = int(i), int(j)  # type: ignore[call-overload]
    if a == b:
        raise _bond_error(f"{name}: a pair joins two different atoms, got ({a}, {b})")
    bad = [v for v in (a, b) if not 0 <= v < n]
    if bad:
        raise _index_error(f"{name}: atom indices {bad} are outside 0..{n - 1}", bad)
    return (a, b) if a < b else (b, a)


def normalise_pairs(pairs: object, n: int, *, name: str) -> tuple[Edge, ...]:
    """Atom pairs as a sorted tuple of unique ``(min, max)`` pairs.

    Each item is a ``Bond`` or a length-2 sequence of ``int`` (not ``bool``; numpy integers are
    fine). ``Bond.order`` is ignored and duplicates collapse. A malformed item or ``i == j`` raises
    ``INVALID_BOND``; an index outside ``0..n-1`` raises ``INVALID_ATOM_INDEX``.
    """
    if isinstance(pairs, (str, bytes, Mapping)) or not isinstance(pairs, Iterable):
        raise _bond_error(
            f"{name}: needs a sequence of atom pairs, got {type(pairs).__name__}"
        )
    return tuple(sorted({_pair(item, n, name=name) for item in pairs}))


def _check_inputs(
    asset: object, bonds: object, protected_bonds: object
) -> tuple[ChemicalAsset, frozenset[Edge], tuple[Edge, ...] | None]:
    """Asset, then protected pairs, then supplied bonds (the fault order of the mission)."""
    asset = as_asset(asset, name="asset")
    n = asset.n_atoms
    protected = frozenset(
        normalise_pairs(
            () if protected_bonds is None else protected_bonds,
            n,
            name="protected_bonds",
        )
    )
    explicit = None if bonds is None else normalise_pairs(bonds, n, name="bonds")
    if explicit is not None and not explicit:
        raise ChemKitError(
            error_code=ErrorCode.INVALID_GEOMETRY_INPUT,
            message="bonds is empty: an explicit bond list needs at least one pair",
            suggested_fix="pass None to use asset.bonds or inference",
        )
    return asset, protected, explicit


def _assemble(
    asset: ChemicalAsset, protected: frozenset[Edge], explicit: tuple[Edge, ...] | None
) -> BondGraph:
    n = asset.n_atoms
    if explicit is not None:
        covalent, supplied = frozenset(explicit), True
    elif asset.bonds:
        covalent, supplied = frozenset((b.i, b.j) for b in asset.bonds), True
    else:
        covalent, supplied = frozenset((b.i, b.j) for b in infer_bonds(asset)), False
    edges = covalent | protected
    isolated: tuple[int, ...] = ()
    if supplied and n >= 2:
        touched = {v for e in edges for v in e}
        isolated = tuple(v for v in range(n) if v not in touched)
    return BondGraph(
        n=n,
        edges=edges,
        protected=protected,
        supplied=supplied,
        isolated=isolated,
        atomic_numbers=tuple(asset.atomic_numbers),
    )


def build_graph(
    asset: ChemicalAsset,
    bonds: object = None,
    protected_bonds: object = (),
) -> BondGraph:
    """``G`` for ``asset``: ``bonds``, else ``asset.bonds`` if not empty, else ``infer_bonds``.

    The covalent edges are united with ``protected_bonds``. An explicitly empty ``bonds`` raises
    ``INVALID_GEOMETRY_INPUT``; the asset is not modified.
    """
    return _assemble(*_check_inputs(asset, bonds, protected_bonds))


# ---- bridges, blocks, distances -------------------------------------------------------------


def _adjacency(n: int, edges: Iterable[Edge]) -> list[list[int]]:
    adj: list[list[int]] = [[] for _ in range(n)]
    for i, j in edges:
        adj[i].append(j)
        adj[j].append(i)
    for row in adj:
        row.sort()
    return adj


def blocks(n: int, edges: Iterable[Edge]) -> tuple[frozenset[Edge], ...]:
    """Every biconnected component as a set of edges; a bridge is a one-edge block.

    Iterative lowpoint DFS with an edge stack. The result is sorted by each block's smallest edge.
    """
    adj = _adjacency(n, edges)
    disc = [-1] * n
    low = [0] * n
    clock = 0
    edge_stack: list[Edge] = []
    found: list[frozenset[Edge]] = []
    for root in range(n):
        if disc[root] != -1 or not adj[root]:
            continue
        disc[root] = low[root] = clock
        clock += 1
        stack: list[tuple[int, int, int]] = [
            (root, -1, 0)
        ]  # vertex, parent, next neighbour slot
        while stack:
            v, parent, slot = stack[-1]
            row = adj[v]
            descended = False
            while slot < len(row):
                w = row[slot]
                slot += 1
                if w == parent:
                    continue
                edge = (v, w) if v < w else (w, v)
                if disc[w] == -1:
                    edge_stack.append(edge)
                    disc[w] = low[w] = clock
                    clock += 1
                    stack[-1] = (v, parent, slot)
                    stack.append((w, v, 0))
                    descended = True
                    break
                if disc[w] < disc[v]:  # a back edge to an ancestor
                    edge_stack.append(edge)
                    low[v] = min(low[v], disc[w])
            if descended:
                continue
            stack.pop()
            if stack:
                u = stack[-1][0]
                low[u] = min(low[u], low[v])
                if low[v] >= disc[u]:
                    tree_edge = (u, v) if u < v else (v, u)
                    comp: list[Edge] = []
                    while True:
                        e = edge_stack.pop()
                        comp.append(e)
                        if e == tree_edge:
                            break
                    found.append(frozenset(comp))
    found.sort(key=min)
    return tuple(found)


def bridges(n: int, edges: Iterable[Edge]) -> frozenset[Edge]:
    """The edges that are not on any cycle (the one-edge blocks)."""
    return frozenset(next(iter(b)) for b in blocks(n, edges) if len(b) == 1)


def hop_distance(n: int, edges: Iterable[Edge], sources: Iterable[int]) -> list[int]:
    """Fewest hops from any source to each atom (multi-source BFS); unreachable is ``n``."""
    adj = _adjacency(n, edges)
    dist = [n] * n
    queue: deque[int] = deque()
    for s in sources:
        if dist[s] != 0:
            dist[s] = 0
            queue.append(s)
    while queue:
        v = queue.popleft()
        for w in adj[v]:
            if dist[w] == n:
                dist[w] = dist[v] + 1
                queue.append(w)
    return dist


def _component(n: int, edges: Iterable[Edge], start: int) -> set[int]:
    adj = _adjacency(n, edges)
    seen = {start}
    queue = deque([start])
    while queue:
        v = queue.popleft()
        for w in adj[v]:
            if w not in seen:
                seen.add(w)
                queue.append(w)
    return seen


def _path_blocks(
    n: int, edges: Iterable[Edge], a: int, b: int
) -> list[tuple[frozenset[Edge], int, int]] | None:
    """The blocks on the block-cut-tree path from ``a`` to ``b``, in path order, with entry and exit.

    Each item is ``(block edges, entry vertex, exit vertex)`` with the first entry ``a`` and the last
    exit ``b``; ``None`` when ``a`` and ``b`` are apart. The vertex-block incidence graph of one
    component is a tree, so the BFS path is the path. Iterative.
    """
    parts = blocks(n, edges)
    verts_of = [frozenset(v for e in blk for v in e) for blk in parts]
    incident: dict[int, list[int]] = defaultdict(list)
    for k, verts in enumerate(verts_of):
        for v in verts:
            incident[v].append(k)
    parent: dict[int, int] = {a: -1}
    queue = deque([a])
    while queue and b not in parent:
        node = queue.popleft()
        nxt = [n + k for k in incident[node]] if node < n else verts_of[node - n]
        for w in nxt:
            if w not in parent:
                parent[w] = node
                queue.append(w)
    if b not in parent:
        return None
    chain: list[int] = []
    node = b
    while node != -1:
        chain.append(node)
        node = parent[node]
    chain.reverse()  # a, block, vertex, block, ..., b
    return [
        (parts[chain[k] - n], chain[k - 1], chain[k + 1])
        for k in range(1, len(chain), 2)
    ]


def _path_block_edges(
    n: int, edges: Iterable[Edge], a: int, b: int
) -> frozenset[Edge] | None:
    """Edges of the blocks on the block-cut-tree path from ``a`` to ``b``; ``None`` if apart."""
    path = _path_blocks(n, edges, a, b)
    if path is None:
        return None
    return frozenset(e for blk, _, _ in path for e in blk)


# ---- metals and stereocentres ---------------------------------------------------------------


def stereocentres(graph: BondGraph, atomic_numbers: Sequence[int]) -> frozenset[int]:
    """Atoms that look like stereocentres, found by colour refinement on the covalent graph.

    This is a cut preference only. The covalent graph is ``G`` minus the protected edges. The seed
    colour is the rank of an atom's atomic number among the distinct atomic numbers present; each
    round the signature ``(colour, sorted neighbour colours)`` is ranked among the sorted distinct
    signatures, and refinement stops when the number of colours stops growing (at most ``n``
    rounds). A stereocentre is a non-metal with exactly four covalent neighbours whose final
    colours are pairwise distinct.

    1-WL can miss real centres: equal colours do not imply equivalent neighbours. There is no CIP
    analysis, no pseudo-asymmetry, no cis/trans or E/Z, and no 3-coordinate N, P or S.
    """
    n = graph.n
    adj = _adjacency(n, graph.edges - graph.protected)
    z = [int(v) for v in atomic_numbers]
    rank = {value: r for r, value in enumerate(sorted(set(z)))}
    colour = [rank[v] for v in z]
    count = len(rank)
    for _ in range(n):
        sig = [(colour[v], tuple(sorted(colour[w] for w in adj[v]))) for v in range(n)]
        order = {s: r for r, s in enumerate(sorted(set(sig)))}
        colour = [order[s] for s in sig]
        if len(order) <= count:
            break
        count = len(order)
    return frozenset(
        v
        for v in range(n)
        if z[v] not in METAL_Z
        and len(adj[v]) == 4
        and len({colour[w] for w in adj[v]}) == 4
    )


# ---- ranking ------------------------------------------------------------------------------


class _Ranking:
    """The shared cut key. Tiers and distances are computed on first use, from ``G`` only."""

    def __init__(
        self, graph: BondGraph, targets: Sequence[int], pivot: Edge | None = None
    ) -> None:
        self._graph = graph
        self._targets = tuple(targets)
        self._tset = frozenset(targets)
        self._pivot = pivot
        self._ready = False
        self._hop: list[int] = []
        self._metal: frozenset[int] = frozenset()
        self._stereo: frozenset[int] = frozenset()

    def _prepare(self) -> None:
        g = self._graph
        edges = g.edges | {self._pivot} if self._pivot is not None else g.edges
        self._hop = hop_distance(g.n, edges, self._targets)
        if len(g.atomic_numbers) == g.n:
            self._metal = frozenset(
                v for v, z in enumerate(g.atomic_numbers) if z in METAL_Z
            )
            self._stereo = stereocentres(g, g.atomic_numbers)
        self._ready = True

    def tier(self, edge: Edge) -> int:
        if not self._ready:
            self._prepare()
        i, j = edge
        return 2 * (i in self._metal or j in self._metal) + (
            i in self._stereo or j in self._stereo
        )

    def key(self, edge: Edge) -> tuple[int, int, int, int, int]:
        if not self._ready:
            self._prepare()
        i, j = edge
        touches = int(i in self._tset or j in self._tset)
        return (touches, self.tier(edge), -min(self._hop[i], self._hop[j]), i, j)

    def best(self, candidates: Iterable[Edge]) -> Edge:
        return min(candidates, key=self.key)


def _adjacent_pairs(atoms: Sequence[int]) -> frozenset[Edge]:
    """Pairs of atoms that sit next to each other in ``atoms``: never cut."""
    return frozenset((a, b) if a < b else (b, a) for a, b in pairwise(atoms))


def _separate_block(
    n: int,
    block: frozenset[Edge],
    entry: int,
    exit_: int,
    usable: frozenset[Edge],
    rank: _Ranking,
) -> list[tuple[Edge, int]] | None:
    """Greedy cuts inside one block until ``entry`` and ``exit_`` are apart, then minimality.

    Candidates are the block's usable edges; the best by the ranking key is cut each round, then
    every cut the block does not need is put back (reverse order). ``None`` when the block cannot
    be separated by its usable edges.
    """
    current = set(block)
    cuts: list[tuple[Edge, int]] = []
    while exit_ in _component(n, current, entry):
        candidates = [e for e in current if e in usable]
        if not candidates:
            return None
        best = rank.best(candidates)
        cuts.append((best, rank.tier(best)))
        current.discard(best)
    kept: list[tuple[Edge, int]] = []
    for edge, tier in reversed(cuts):
        if exit_ in _component(n, current | {edge}, entry):
            kept.append((edge, tier))
        else:
            current.add(edge)
    return kept


def _fewest_cuts(
    graph: BondGraph,
    open_edges: Iterable[Edge],
    end_a: int,
    end_b: int,
    excluded: frozenset[Edge],
    rank: _Ranking,
) -> tuple[list[tuple[Edge, int]] | None, frozenset[Edge]]:
    """The fewest-cut set that separates ``end_a`` from ``end_b`` in ``open_edges`` (mission R19).

    Each block on the path between the ends is separated on its own (``_separate_block``); a block
    that cannot be separated drops out. Among the survivors the one with the fewest cuts wins,
    ties by the sorted tuple of its cuts' ranking keys, smallest first. Returns ``(cuts, path
    edges)``: ``cuts`` is ``[]`` when the ends are already apart and ``None`` when no block
    survives. A cage block may get an inclusion-minimal set that is not minimum.
    """
    path = _path_blocks(graph.n, open_edges, end_a, end_b)
    if path is None:
        return [], frozenset()
    path_edges = frozenset(e for blk, _, _ in path for e in blk)
    usable = frozenset(
        e for e in path_edges if e not in graph.protected and e not in excluded
    )
    best: list[tuple[Edge, int]] | None = None
    best_rank: tuple[int, list[tuple[int, int, int, int, int]]] | None = None
    for blk, entry, exit_ in path:
        found = _separate_block(graph.n, blk, entry, exit_, usable, rank)
        if found is None:
            continue
        order = (len(found), sorted(rank.key(e) for e, _ in found))
        if best_rank is None or order < best_rank:
            best, best_rank = found, order
    return best, path_edges


# ---- the public selector --------------------------------------------------------------------


def select_ring_cut_bond(
    asset: ChemicalAsset,
    target_atoms: Sequence[int],
    protected_bonds: object = (),
    *,
    bonds: object = None,
    pivot: object = None,
) -> Bond:
    """The ring bond to cut so a motion of ``target_atoms`` is free of the ring, as a ``Bond``.

    Without ``pivot`` the candidates are the edges of every ring block that holds at least two
    target atoms. With ``pivot`` they are the edges on the block-cut-tree path between the pivot's
    atoms once the pivot edge is removed (it is added virtually first when absent). Protected edges
    and edges joining two atoms adjacent in ``target_atoms`` are never returned. Without ``pivot``
    the best candidate by the ranking key of this module wins. With ``pivot`` it is the
    smallest-key cut of the fewest-cut set that ``scan_sides`` would use (mission R19: the blocks
    on the path are separated one by one and the set with the fewest cuts wins, so a usable bridge
    beats a ring block; a cage block may get an inclusion-minimal set that is not minimum).

    Raises ``NO_CUTTABLE_BOND`` when the targets are on no ring (``expected_range`` "target atoms
    on a ring") or when every candidate is protected or excluded.
    """
    asset = as_asset(asset, name="asset")
    n = asset.n_atoms
    targets = check_indices(target_atoms, n, name="target_atoms", allow_none=False)
    assert targets is not None
    asset, protected, explicit = _check_inputs(asset, bonds, protected_bonds)
    pv = None if pivot is None else normalise_pairs((pivot,), n, name="pivot")[0]
    graph = _assemble(asset, protected, explicit)

    not_on_ring = ChemKitError(
        error_code=ErrorCode.NO_CUTTABLE_BOND,
        message="no ring holds the target atoms, so there is no ring bond to cut",
        offending_atom_indices=targets if pv is None else pv,
        expected_range="target atoms on a ring",
        suggested_fix="no cut is needed",
    )
    if pv is not None:
        open_ring = set(graph.edges)
        open_ring.discard(pv)
        excluded = _adjacent_pairs(targets)
        rank = _Ranking(graph, targets, pv)
        cuts, path_edges = _fewest_cuts(graph, open_ring, pv[0], pv[1], excluded, rank)
        if not path_edges:
            raise not_on_ring
        if cuts is None:
            raise _no_cut(
                "every ring bond that could be cut is protected or joins adjacent target atoms",
                path_edges & graph.protected,
                path_edges & excluded,
            )
        i, j = min((e for e, _ in cuts), key=rank.key)
        return Bond(i=i, j=j)
    tset = set(targets)
    candidates: set[Edge] = set()
    for blk in blocks(n, graph.edges):
        if len(blk) >= 2 and len({v for e in blk for v in e} & tset) >= 2:
            candidates |= blk
    if not candidates:
        raise not_on_ring
    excluded = _adjacent_pairs(targets)
    usable = [e for e in candidates if e not in graph.protected and e not in excluded]
    if not usable:
        raise _no_cut(
            "every ring bond that could be cut is protected or joins adjacent target atoms",
            candidates & graph.protected,
            candidates & excluded,
        )
    i, j = _Ranking(graph, targets, pv).best(usable)
    return Bond(i=i, j=j)


# ---- the builders' forest cut -----------------------------------------------------------------


def forest_cut(graph: BondGraph, roots: Sequence[int]) -> tuple[tuple[Edge, int], ...]:
    """The cuts that open ``G`` plus the roots' chain pairs into a forest, in cutting order.

    The root rows of a builder already hold the chain pairs of ``roots`` (each atom with the one
    before it), so the working set starts as the edges of ``G`` plus every chain pair that is not an
    edge of ``G`` (a virtual edge: a non-bonded focus or centre pair counts as joined). While some
    edge of the working set is on a cycle, the candidates are the non-bridge edges that are not
    protected and not a chain pair; the best by the ranking key (targets are the roots, distances
    measured in ``G`` alone, virtual edges ignored) is cut and the bridges are recomputed. A virtual
    edge is never cut and never returned, so the returned cuts are exactly the bonds of ``G`` that
    no row holds, and no protected bond is among them. A cycle with no candidate raises
    ``NO_CUTTABLE_BOND``; its excluded list holds the chain pairs on the cycle, virtual ones
    included. Iterative only.
    """
    rank = _Ranking(graph, roots)
    excluded = _adjacent_pairs(roots)
    working = set(graph.edges) | excluded
    cuts: list[tuple[Edge, int]] = []
    for _ in range(len(working) + 1):
        ring_edges = working - bridges(graph.n, working)
        if not ring_edges:
            break
        usable = [
            e for e in ring_edges if e not in graph.protected and e not in excluded
        ]
        if not usable:
            raise _no_cut(
                "a cycle remains whose every bond is protected or joins adjacent focus atoms",
                ring_edges & graph.protected,
                ring_edges & excluded,
            )
        best = rank.best(usable)
        cuts.append((best, rank.tier(best)))
        working.discard(best)
    return tuple(cuts)


# ---- the scans' minimal cut loop ----------------------------------------------------------------


def scan_sides(
    graph: BondGraph, kind: Literal["bond", "angle", "dihedral"], atoms: Sequence[int]
) -> ScanSides:
    """The fewest cuts that separate a scan's two sides, and the sides themselves (mission R19).

    Ends and pivot: a bond ``(i, j)`` has ends ``i, j`` with the edge ``i-j`` removed; an angle
    ``(i, j, k)`` has ends ``i, k`` with the vertex ``j`` removed; a dihedral ``(i, j, k, l)`` has
    ends ``j, k`` with the edge ``j-k`` removed. On that graph the blocks on the block-cut-tree
    path between the ends are each separated on their own: the best usable edge of the block (by
    the shared ranking key) is cut until the block's entry and exit vertex are apart, then every
    cut the block does not need is put back. A block that cannot be separated drops out. The
    surviving set with the fewest cuts wins, ties by the sorted tuple of its cuts' ranking keys,
    so a usable bridge on the path beats a ring block. A cage block may get an inclusion-minimal
    set that is not minimum. ``side_a`` is the component of the first end,
    ``side_b`` of the second, and every other atom is fixed. A scan whose atoms land on the wrong
    side raises ``INVALID_SCAN_DEFINITION``.
    """
    sizes = {"bond": 2, "angle": 3, "dihedral": 4}
    if kind not in sizes or len(atoms) != sizes[kind]:
        raise ChemKitError(
            error_code=ErrorCode.INVALID_SCAN_DEFINITION,
            message=f"a {kind} scan needs {sizes.get(kind, '?')} atoms, got {len(atoms)}",
        )
    n = graph.n
    scan = check_indices(atoms, n, name="atoms", allow_none=False)
    assert scan is not None
    if kind == "bond":
        end_a, end_b = scan
        pivot: Edge | None = (min(scan), max(scan))
    elif kind == "angle":
        end_a, end_b = scan[0], scan[2]
        pivot = None
    else:
        end_a, end_b = scan[1], scan[2]
        pivot = (min(end_a, end_b), max(end_a, end_b))

    current = set(graph.edges)
    if pivot is not None:
        current.discard(pivot)
    else:
        current = {e for e in current if scan[1] not in e}
    rank = _Ranking(graph, scan, pivot)
    excluded = _adjacent_pairs(scan)
    found, path_edges = _fewest_cuts(graph, current, end_a, end_b, excluded, rank)
    if found is None:
        raise _no_cut(
            "the scan's ends stay connected and every bond between them is protected or "
            "joins adjacent scan atoms",
            path_edges & graph.protected,
            path_edges & excluded,
        )
    kept = found
    current -= {e for e, _ in kept}
    side_a = frozenset(_component(n, current, end_a))
    side_b = frozenset(_component(n, current, end_b))
    fixed = frozenset(range(n)) - side_a - side_b

    wanted: tuple[tuple[int, frozenset[int]], ...]
    if kind == "bond":
        wanted = ((scan[0], side_a), (scan[1], side_b))
    elif kind == "angle":
        wanted = ((scan[0], side_a), (scan[2], side_b))
    else:
        wanted = (
            (scan[0], side_a),
            (scan[1], side_a),
            (scan[2], side_b),
            (scan[3], side_b),
        )
    for atom, side in wanted:
        if atom not in side:
            raise ChemKitError(
                error_code=ErrorCode.INVALID_SCAN_DEFINITION,
                message=(
                    f"atom {atom} is not on the {'first' if side is side_a else 'second'} "
                    f"side of the {kind} scan {tuple(scan)}"
                ),
                offending_atom_indices=(atom,),
            )
    return ScanSides(
        cuts=tuple(sorted(kept)), side_a=side_a, side_b=side_b, fixed=fixed
    )
