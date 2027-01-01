"""The private graph engine behind ``graph_key`` and the topology diff (mission release-0.4.0, R1).

It is an individualisation-refinement search in the style of McKay B. D., Piperno A., "Practical
graph isomorphism, II", J. Symb. Comput. 60 (2014) 94-112, doi 10.1016/j.jsc.2013.09.003. It was
written from that paper's description of the method alone: no code read, from nauty, Traces, bliss,
saucy, networkx, RDKit or any page that reproduces one. The parts, each in the paper's terms:

* **Refinement**: an equitable partition, counting neighbours per cell with the bond order in the
  count key, run after the initial colouring and after every individualisation. Cells are ranked
  by their sorted signatures, so the ordered partition depends only on the graph and never on the
  atom numbering.
* **Twin reduction**: atoms in the same cell with the same open or closed neighbourhood, and the same
  incident orders, are interchangeable. The search runs on the quotient graph in which each twin
  class is one weighted vertex, and the answer is expanded back (ascending input index in a class).
* **Target cell**: the first smallest non-singleton cell in cell order.
* **Canonical labelling**: the form of a graph is the sorted sequence of its connected components'
  forms (elementary graph theory); each component's form is the leaf whose R9 serialisation is
  lexicographically smallest. Two leaves
  with one serialisation give an automorphism, and at every node one branch per orbit of the stored
  automorphisms that fix the current path is explored (orbit pruning).
* **Depth**: both searches keep an explicit stack, so the depth is bounded by the atom count and never
  by the interpreter's recursion limit.
* **Isomorphism search**: joint refinement of two graphs as one disjoint union, a histogram check at
  every node, and identity-first candidates.

One *step* is one candidate individualisation tried, on either side, and a shared :class:`Budget`
counts them. It is checked before each step and raises ``ChemKitError(TOPOLOGY_SEARCH_LIMIT)`` with
the steps used in ``measured_value``. The module imports the standard library and ``core.errors``
only.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from eta_chemkit.core.errors import ChemKitError, ErrorCode

__all__ = ["Budget", "CanonicalForm", "Graph", "canonical_form", "find_isomorphism"]

PREFIX = "ck1"  # the serialisation prefix (R9); any change to the string bumps it


class Budget:
    """A shared step counter (R1). ``step`` is called before each candidate individualisation."""

    def __init__(self, limit: int) -> None:
        self.limit = int(limit)
        self.used = 0

    def step(self) -> None:
        if self.used >= self.limit:
            raise ChemKitError(
                error_code=ErrorCode.TOPOLOGY_SEARCH_LIMIT,
                message=(
                    f"the graph search used all {self.limit} of its steps without finishing; "
                    "raise search_budget or simplify the graph"
                ),
                measured_value=float(self.used),
                suggested_fix="raise search_budget",
            )
        self.used += 1


def _as_budget(budget: int | Budget | None) -> Budget:
    if isinstance(budget, Budget):
        return budget
    return Budget(1_000_000 if budget is None else budget)


@dataclass(frozen=True)
class Graph:
    """``n`` atoms with atomic numbers ``z`` and weighted edges ``(i, j, order)``, ``i < j``."""

    n: int
    z: tuple[int, ...]
    edges: tuple[tuple[int, int, float], ...]

    @classmethod
    def from_parts(
        cls, z: Sequence[int], edges: Iterable[tuple[int, int, float]]
    ) -> Graph:
        zs = tuple(int(v) for v in z)
        n = len(zs)
        seen: set[tuple[int, int]] = set()
        out: list[tuple[int, int, float]] = []
        for i, j, order in edges:
            a, b = (int(i), int(j)) if int(i) < int(j) else (int(j), int(i))
            if a == b or not 0 <= a < b < n:
                raise ValueError(
                    f"edge ({i}, {j}) is not a pair of distinct atoms below {n}"
                )
            if (a, b) in seen:
                raise ValueError(f"edge ({a}, {b}) is listed twice")
            seen.add((a, b))
            out.append((a, b, float(order)))
        out.sort()
        return cls(n, zs, tuple(out))


@dataclass(frozen=True)
class CanonicalForm:
    """The canonical serialisation (R9 without its state part) and the labelling that gives it.

    ``labelling[atom]`` is the canonical index of ``atom``.
    """

    serial: str
    labelling: tuple[int, ...]


# ---- twin reduction: the quotient graph ---------------------------------------------------------


class _Quotient:
    """Twin classes of a graph as weighted vertices, with the class-to-class edges."""

    def __init__(self, graph: Graph, pinned: frozenset[int]) -> None:
        n = graph.n
        adj: list[dict[int, float]] = [{} for _ in range(n)]
        for i, j, o in graph.edges:
            adj[i][j] = o
            adj[j][i] = o
        # open twins: the same element and the same (neighbour, order) set; never adjacent
        by_key: dict[tuple[Any, ...], list[int]] = {}
        for v in range(n):
            if v not in pinned:
                by_key.setdefault(
                    (graph.z[v], tuple(sorted(adj[v].items()))), []
                ).append(v)
        classes: list[list[int]] = []
        internal: list[float] = []
        taken: set[int] = set()
        for group in by_key.values():
            if len(group) > 1:
                classes.append(group)
                internal.append(0.0)
                taken.update(group)
        # closed twins: adjacent, the same element, the same neighbours and orders besides each other
        parent = list(range(n))

        def find(x: int) -> int:
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        for i, j, _ in graph.edges:
            if (
                i in pinned
                or j in pinned
                or i in taken
                or j in taken
                or graph.z[i] != graph.z[j]
            ):
                continue
            if {k: o for k, o in adj[i].items() if k != j} == {
                k: o for k, o in adj[j].items() if k != i
            }:
                ri, rj = find(i), find(j)
                if ri != rj:
                    parent[max(ri, rj)] = min(ri, rj)
        closed: dict[int, list[int]] = {}
        for v in range(n):
            if v not in taken:
                closed.setdefault(find(v), []).append(v)
        for group in closed.values():
            orders = {adj[a].get(c) for a in group for c in group if a != c}
            if len(group) > 1 and None not in orders and len(orders) == 1:
                classes.append(group)
                internal.append(float(next(iter(orders))))
                taken.update(group)
        for v in range(n):
            if v not in taken:
                classes.append([v])
                internal.append(0.0)
        classes = [sorted(c) for c in classes]
        order = sorted(range(len(classes)), key=lambda c: classes[c][0])
        self.classes = [classes[c] for c in order]
        self.internal = [internal[c] for c in order]
        self.size = [len(c) for c in self.classes]
        self.class_of = [0] * n
        for c, group in enumerate(self.classes):
            for v in group:
                self.class_of[v] = c
        self.z = [graph.z[c[0]] for c in self.classes]
        self.qadj: list[dict[int, float]] = []
        for c, group in enumerate(self.classes):
            row: dict[int, float] = {}
            for x, o in adj[group[0]].items():
                d = self.class_of[x]
                if d != c:
                    row[d] = o
            self.qadj.append(row)
        self.key = [
            (
                self.z[c],
                self.size[c],
                self.internal[c],
                tuple(sorted(adj[group[0]].values())),
                group[0] if group[0] in pinned else -1,
            )
            for c, group in enumerate(self.classes)
        ]

    @property
    def count(self) -> int:
        return len(self.classes)


# ---- refinement ---------------------------------------------------------------------------------


def _dense(col: list[int]) -> list[int]:
    rank = {c: i for i, c in enumerate(sorted(set(col)))}
    return [rank[c] for c in col]


def _refine(col: list[int], nbrs: list[list[tuple[int, int]]], width: int) -> list[int]:
    """Equitable refinement of the ordered partition ``col`` (dense ranks), counting neighbours
    per cell with the order in the key. Cells are re-ranked by their sorted signatures, so the
    result is independent of vertex numbering."""
    cells = max(col) + 1 if col else 0
    n = len(col)
    while cells < n:
        sigs = [
            (col[v], tuple(sorted([col[w] * width + o for w, o in nbrs[v]])))
            for v in range(n)
        ]
        ranked = sorted(set(sigs))
        if len(ranked) == cells:
            return col
        index = {s: i for i, s in enumerate(ranked)}
        col = [index[s] for s in sigs]
        cells = len(ranked)
    return col


def _individualise(col: list[int], v: int) -> list[int]:
    """Make ``v`` the first member of its cell."""
    new = [2 * c + 1 for c in col]
    new[v] = 2 * col[v]
    return _dense(new)


def _encode(
    quotients: Sequence[_Quotient],
) -> tuple[list[list[tuple[int, int]]], int, list[int]]:
    """Joint neighbour lists of the quotients laid side by side, the order width and start colours."""
    table = sorted({o for q in quotients for row in q.qadj for o in row.values()})
    oid = {o: i for i, o in enumerate(table)}
    width = len(table) + 1
    nbrs: list[list[tuple[int, int]]] = []
    keys: list[tuple[Any, ...]] = []
    offset = 0
    for q in quotients:
        for c in range(q.count):
            nbrs.append([(offset + d, oid[o]) for d, o in q.qadj[c].items()])
            keys.append(q.key[c])
        offset += q.count
    rank = {k: i for i, k in enumerate(sorted(set(keys)))}
    return nbrs, width, [rank[k] for k in keys]


def _cells(col: list[int]) -> dict[int, list[int]]:
    cells: dict[int, list[int]] = {}
    for v, c in enumerate(col):
        cells.setdefault(c, []).append(v)
    return cells


# ---- canonical labelling ------------------------------------------------------------------------


def _canonical_connected(graph: Graph, b: Budget) -> CanonicalForm:
    """The canonical labelling of one connected graph: the leaf with the smallest serialisation."""
    q = _Quotient(graph, frozenset())
    nbrs, width, start = _encode([q])
    qn = q.count
    qedges = [(c, d, o) for c in range(qn) for d, o in q.qadj[c].items() if c < d]

    def serialise(pos: list[int]) -> tuple[str, list[int]]:
        order = sorted(range(qn), key=pos.__getitem__)
        first = [0] * qn
        total = 0
        zs: list[int] = []
        for v in order:
            first[v] = total
            total += q.size[v]
            zs.extend([q.z[v]] * q.size[v])
        edges: list[tuple[int, int, float]] = []
        for c, d, o in qedges:
            for x in range(q.size[c]):
                for y in range(q.size[d]):
                    a, e = first[c] + x, first[d] + y
                    edges.append((a, e, o) if a < e else (e, a, o))
        for c in range(qn):
            if q.size[c] > 1 and q.internal[c] > 0.0:
                for x in range(q.size[c]):
                    for y in range(x + 1, q.size[c]):
                        edges.append((first[c] + x, first[c] + y, q.internal[c]))
        edges.sort()
        text = ";".join(f"{a}-{e}:{format(o, '.6g')}" for a, e, o in edges)
        return f"{PREFIX}|n={graph.n}|z={','.join(map(str, zs))}|e={text}", first

    best: list[Any] = [None, None]  # serial, leaf positions
    seen: dict[str, list[int]] = {}
    autos: list[list[int]] = []

    def leaf(pos: list[int]) -> None:
        text, _ = serialise(pos)
        earlier = seen.get(text)
        if earlier is not None:
            inverse = [0] * qn
            for v, p in enumerate(pos):
                inverse[p] = v
            gamma = [inverse[earlier[v]] for v in range(qn)]
            autos.append(gamma)
        else:
            seen[text] = pos
        if best[0] is None or text < best[0]:
            best[0], best[1] = text, pos

    def enter(col: list[int], path: tuple[int, ...]) -> dict[str, Any] | None:
        col = _refine(col, nbrs, width)
        cells = _cells(col)
        if len(cells) == qn:
            leaf(col)
            return None
        _, target = min((len(vs), c) for c, vs in cells.items() if len(vs) > 1)
        return {
            "col": col,
            "path": path,
            "cands": cells[target],
            "next": 0,
            "tried": [],
            "orbit": [],
            "orbit_from": -1,
        }

    # depth-first, with an explicit stack: the depth is bounded by the atom count, not the
    # interpreter's recursion limit
    root = enter(_dense(start), ())
    stack = [root] if root is not None else []
    while stack:
        f = stack[-1]
        chosen = None
        while f["next"] < len(f["cands"]):
            v = f["cands"][f["next"]]
            f["next"] += 1
            if f["tried"] and autos:
                if f["orbit_from"] != len(autos):
                    f["orbit"] = _orbits(
                        qn, [g for g in autos if all(g[p] == p for p in f["path"])]
                    )
                    f["orbit_from"] = len(autos)
                rv = _find(f["orbit"], v)
                if any(_find(f["orbit"], t) == rv for t in f["tried"]):
                    continue
            chosen = v
            break
        if chosen is None:
            stack.pop()
            continue
        b.step()
        f["tried"].append(chosen)
        child = enter(_individualise(f["col"], chosen), (*f["path"], chosen))
        if child is not None:
            stack.append(child)

    text = best[0]
    first = serialise(best[1])[1]
    labelling = [0] * graph.n
    for c, group in enumerate(q.classes):
        for k, atom in enumerate(group):
            labelling[atom] = first[c] + k
    return CanonicalForm(text, tuple(labelling))


def _components(graph: Graph) -> list[list[int]]:
    """The connected components as ascending atom lists, ordered by their smallest atom."""
    parent = list(range(graph.n))
    for i, j, _ in graph.edges:
        ri, rj = _find(parent, i), _find(parent, j)
        if ri != rj:
            parent[max(ri, rj)] = min(ri, rj)
    groups: dict[int, list[int]] = {}
    for v in range(graph.n):
        groups.setdefault(_find(parent, v), []).append(v)
    return list(groups.values())


def canonical_form(graph: Graph, budget: int | Budget | None = None) -> CanonicalForm:
    """The canonical form of ``graph``: its connected components' canonical forms in sorted order.

    Each component is canonicalised by the search (the leaf with the smallest R9 serialisation),
    the components are ordered by their serialised form, and the atoms are numbered in that
    order (ties, equal forms, in ascending smallest atom). A connected graph is its own single
    component, so its form is the search's. Identical components (for example the waters of a
    box) are searched once per distinct labelled component and the result reused.
    """
    b = _as_budget(budget)
    if graph.n == 0:
        return CanonicalForm(f"{PREFIX}|n=0|z=|e=", ())
    adj_edges: dict[int, list[tuple[int, int, float]]] = {}
    comp_of = {}
    comps = _components(graph)
    for c, atoms in enumerate(comps):
        for a in atoms:
            comp_of[a] = c
    for i, j, o in graph.edges:
        adj_edges.setdefault(comp_of[i], []).append((i, j, o))
    cache: dict[tuple[Any, ...], CanonicalForm] = {}
    forms: list[tuple[str, int, CanonicalForm]] = []
    for c, atoms in enumerate(comps):
        local = {a: k for k, a in enumerate(atoms)}
        z = tuple(graph.z[a] for a in atoms)
        edges = tuple((local[i], local[j], o) for i, j, o in adj_edges.get(c, ()))
        key = (z, edges)
        form = cache.get(key)
        if form is None:
            form = _canonical_connected(Graph(len(atoms), z, edges), b)
            cache[key] = form
        forms.append((form.serial, c, form))
    if len(forms) == 1:
        return forms[0][2]  # one component holding every atom in order: its own form
    forms.sort(key=lambda t: (t[0], t[1]))
    labelling = [0] * graph.n
    zs: list[str] = []
    es: list[str] = []
    offset = 0
    for _, c, form in forms:
        atoms = comps[c]
        for k, a in enumerate(atoms):
            labelling[a] = offset + form.labelling[k]
        _head, _, rest = form.serial.partition("|z=")
        zpart, _, epart = rest.partition("|e=")
        zs.append(zpart)
        if epart:
            for item in epart.split(";"):
                pair, _, o = item.partition(":")
                x, _, y = pair.partition("-")
                es.append(f"{int(x) + offset}-{int(y) + offset}:{o}")
        offset += len(atoms)
    return CanonicalForm(
        f"{PREFIX}|n={graph.n}|z={','.join(zs)}|e={';'.join(es)}", tuple(labelling)
    )


def _find(parent: list[int], x: int) -> int:
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


def _orbits(n: int, perms: list[list[int]]) -> list[int]:
    """Union-find parents of the orbits of the group the permutations generate."""
    parent = list(range(n))
    for g in perms:
        for x in range(n):
            rx, ry = _find(parent, x), _find(parent, g[x])
            if rx != ry:
                parent[max(rx, ry)] = min(rx, ry)
    return parent


# ---- the isomorphism search ---------------------------------------------------------------------


def find_isomorphism(
    g1: Graph,
    g2: Graph,
    *,
    pinned: Iterable[int] = (),
    admissible: Callable[[dict[int, int]], bool] | None = None,
    budget: int | Budget | None = None,
) -> dict[int, int] | None:
    """The first isomorphism ``g1 -> g2`` that ``admissible`` accepts, or ``None``.

    The search is joint and identity-first (R1). Atoms in ``pinned`` must map to themselves (R4).
    ``admissible`` (default: always true) sees the complete map of atoms; twin classes are
    expanded to one representative assignment, members keeping their own index where the
    other side has it. A histogram mismatch returns ``None`` before any step is spent.
    """
    b = _as_budget(budget)
    pins = frozenset(int(p) for p in pinned)
    if any(not 0 <= p < g1.n for p in pins):
        raise ValueError(f"pinned atoms must be valid atoms of g1, got {sorted(pins)}")
    if g1.n != g2.n:
        return None
    if any(p >= g2.n for p in pins):
        raise ValueError(f"pinned atoms must be valid atoms of g2, got {sorted(pins)}")
    if g1.n == 0:
        return {}
    q1, q2 = _Quotient(g1, pins), _Quotient(g2, pins)
    nbrs, width, start = _encode([q1, q2])
    n1 = q1.count
    total = n1 + q2.count

    def expand(pairs: list[tuple[int, int]]) -> dict[int, int]:
        out: dict[int, int] = {}
        for u, w in pairs:
            m1, m2 = q1.classes[u], q2.classes[w]
            shared = set(m1) & set(m2)
            rest1 = [a for a in m1 if a not in shared]
            rest2 = [a for a in m2 if a not in shared]
            for a in shared:
                out[a] = a
            out.update(zip(rest1, rest2))
        return dict(sorted(out.items()))

    def enter(col: list[int]) -> tuple[str, Any]:
        """Refine and classify a node: ``("found", map)``, ``("dead", None)`` or ``("open", frame)``."""
        col = _refine(col, nbrs, width)
        cells = _cells(col)
        for members in cells.values():
            if sum(1 for v in members if v < n1) * 2 != len(members):
                return "dead", None  # histogram mismatch
        if len(cells) * 2 == total:
            result = expand([(m[0], m[1] - n1) for m in cells.values()])
            if admissible is None or admissible(result):
                return "found", result
            return "dead", None
        _, target = min((len(vs), c) for c, vs in cells.items() if len(vs) > 2)
        members = cells[target]
        u = members[0]
        candidates = [v - n1 for v in members if v >= n1]
        home = q2.class_of[q1.classes[u][0]]
        if home in candidates:
            candidates.remove(home)
            candidates.insert(0, home)
        return "open", {"col": col, "u": u, "cands": candidates, "next": 0}

    # depth-first with an explicit stack, so the depth is bounded by the atom count and never by
    # the interpreter's recursion limit
    state, value = enter(_dense(start))
    if state == "found":
        return value  # type: ignore[no-any-return]
    stack = [value] if state == "open" else []
    while stack:
        f = stack[-1]
        if f["next"] >= len(f["cands"]):
            stack.pop()
            continue
        w = f["cands"][f["next"]]
        f["next"] += 1
        b.step()
        new = [2 * c + 1 for c in f["col"]]
        new[f["u"]] = 2 * f["col"][f["u"]]
        new[n1 + w] = 2 * f["col"][f["u"]]
        state, value = enter(_dense(new))
        if state == "found":
            return value  # type: ignore[no-any-return]
        if state == "open":
            stack.append(value)
    return None
