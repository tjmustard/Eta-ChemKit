"""``diff_topology``: tell a harmless relabelling from a real change (release-0.4.0, R4, R10, R15, R16).

Three tiers, graph only (R6): ``IDENTICAL_INDEXED`` (same elements, bonds and state by index),
``EQUIVALENT_RELABELED`` (the graphs are isomorphic and the atoms that moved may, at equal element
order, only be H or degree-1 atoms) and ``CHEMICALLY_CHANGED``. The order and the short-circuits
are R10's. The search is slice 05's ``find_isomorphism``; this module adds the component-wise
matching that keeps a box of identical fragments cheap, the result model and the stereo check
(R3, slice 07).
"""

from __future__ import annotations

import math
from collections import Counter
from typing import Any, Literal

from pydantic import model_validator

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode, ErrorPayload
from eta_chemkit.core.frozen import FrozenMap, FrozenModel
from eta_chemkit.core.permutations import IndexPermutation
from eta_chemkit.geom._graph import BondGraph, stereocentres
from eta_chemkit.geom.mapping import BOND_RULES
from eta_chemkit.validators._isomorphism import (
    Budget,
    Graph,
    canonical_form,
    find_isomorphism,
)
from eta_chemkit.validators.preflight import _graph, _invalid, _is_int, _is_real

__all__ = ["TIERS", "TopologyDiffResult", "diff_topology"]

TIERS: tuple[str, ...] = (
    "IDENTICAL_INDEXED",
    "EQUIVALENT_RELABELED",
    "CHEMICALLY_CHANGED",
)
_SEVERITY = {
    "IDENTICAL_INDEXED": "INFO",
    "EQUIVALENT_RELABELED": "WARNING",
    "CHEMICALLY_CHANGED": "ERROR",
}
_LISTED = 10  # atom pairs named in one message; the payload's indices hold them all


class TopologyDiffResult(FrozenModel):
    """The outcome of ``diff_topology`` (mission §5.4).

    ``permutation_map`` (old to new, full over ``0..n-1``) is set for ``EQUIVALENT_RELABELED``
    only. ``moved_atoms`` are the old indices the search moved, sorted. ``permutation`` is the
    map as an ``IndexPermutation``.
    """

    tier: str
    severity: Literal["INFO", "WARNING", "ERROR"]
    permutation_map: FrozenMap[int, int] | None
    moved_atoms: tuple[int, ...]
    moiety_note: str | None
    broken_bonds: tuple[tuple[int, int], ...]
    formed_bonds: tuple[tuple[int, int], ...]
    changed_orders: tuple[tuple[int, int, float, float], ...]
    offending_atom_indices: tuple[int, ...]
    issues: tuple[ErrorPayload, ...]
    stereo_unjudged: tuple[int, ...]
    graph_compared: bool
    bond_source: str

    @model_validator(mode="after")
    def _consistent(self) -> TopologyDiffResult:
        if self.tier not in TIERS:
            raise ValueError(f"tier must be one of {TIERS}, got {self.tier!r}")
        if self.severity != _SEVERITY[self.tier]:
            raise ValueError(f"severity for {self.tier} must be {_SEVERITY[self.tier]}")
        if (self.permutation_map is not None) != (self.tier == "EQUIVALENT_RELABELED"):
            raise ValueError("permutation_map is set for EQUIVALENT_RELABELED only")
        if self.permutation_map is not None:
            n = len(self.permutation_map)
            keys, values = set(self.permutation_map), set(self.permutation_map.values())
            if keys != set(range(n)) or values != keys:
                raise ValueError("permutation_map must be a bijection on 0..n-1")
            moved = tuple(sorted(i for i, j in self.permutation_map.items() if i != j))
            if self.moved_atoms != moved:
                raise ValueError(
                    "moved_atoms must be the sorted i with permutation_map[i] != i"
                )
        if list(self.moved_atoms) != sorted(set(self.moved_atoms)):
            raise ValueError("moved_atoms must be sorted and unique")
        if (self.moiety_note is None) != (not self.moved_atoms):
            raise ValueError("moiety_note is set exactly when atoms moved")
        for name in ("broken_bonds", "formed_bonds"):
            pairs = getattr(self, name)
            if list(pairs) != sorted(pairs) or any(i >= j for i, j in pairs):
                raise ValueError(f"{name} must be sorted (i, j) pairs with i < j")
        if list(self.changed_orders) != sorted(self.changed_orders) or any(
            i >= j for i, j, _, _ in self.changed_orders
        ):
            raise ValueError(
                "changed_orders must be sorted (i, j, before, after) with i < j"
            )
        atoms: set[int] = set()
        for i, j in (*self.broken_bonds, *self.formed_bonds):
            atoms.update((i, j))
        for i, j, _, _ in self.changed_orders:
            atoms.update((i, j))
        for p in self.issues:
            if p.error_code == ErrorCode.STEREO_INVERTED.value:
                atoms.update(p.offending_atom_indices)
        if self.offending_atom_indices != tuple(sorted(atoms)):
            raise ValueError(
                "offending_atom_indices must be the sorted union of the listed atoms"
            )
        keys = [(p.error_code, p.offending_atom_indices) for p in self.issues]
        if keys != sorted(keys):
            raise ValueError("issues must be sorted by (code, indices)")
        if self.graph_compared == any(
            p.error_code == ErrorCode.COMPOSITION_CHANGED.value for p in self.issues
        ):
            raise ValueError(
                "graph_compared is False exactly after COMPOSITION_CHANGED"
            )
        if list(self.stereo_unjudged) != sorted(set(self.stereo_unjudged)):
            raise ValueError("stereo_unjudged must be sorted and unique")
        return self

    @property
    def permutation(self) -> IndexPermutation | None:
        """``permutation_map`` as an ``IndexPermutation`` (R16), or ``None``."""
        if self.permutation_map is None:
            return None
        return IndexPermutation.from_mapping(dict(self.permutation_map))


# ---- arguments ----------------------------------------------------------------------------------


def _check(
    before: Any, after: Any, bonds: Any, rule: Any, scale: Any, search_budget: Any
) -> None:
    if not isinstance(bonds, str) or bonds not in ("infer", "asset"):
        raise _invalid(f"bonds must be 'infer' or 'asset', got {bonds!r}")
    if not isinstance(rule, str) or rule not in BOND_RULES:
        raise _invalid(f"rule must be one of {sorted(BOND_RULES)}, got {rule!r}")
    if scale is not None and not (
        _is_real(scale) and math.isfinite(scale) and scale > 0
    ):
        raise _invalid(f"scale must be None or a positive finite real, got {scale!r}")
    if bonds == "infer" and scale is not None and BOND_RULES[rule].form == "additive":
        raise _invalid(f"scale must be None under rule {rule!r}, which takes no scale")
    for name, side in (("before", before), ("after", after)):
        if not isinstance(side, ChemicalAsset):
            raise _invalid(f"{name} must be a ChemicalAsset, got {type(side).__name__}")
    if not _is_int(search_budget) or search_budget < 1:
        raise _invalid(f"search_budget must be an int >= 1, got {search_budget!r}")
    if bonds == "asset":
        for name, side in (("before", before), ("after", after)):
            if len(side.symbols) > 1 and not side.bonds:
                raise _invalid(f"{name} carries no bonds; use bonds='infer'")


def _edges(
    asset: ChemicalAsset, bonds: str, rule: str, scale: float | None
) -> dict[tuple[int, int], float]:
    if bonds == "asset":
        return {(b.i, b.j): float(b.order) for b in asset.bonds}
    pairs, failure = _graph(asset, bonds, rule, scale)
    if failure is not None or pairs is None:
        raise ChemKitError(failure)
    return {p: 1.0 for p in pairs}


# ---- the matching -------------------------------------------------------------------------------


def _components(n: int, edges: Any) -> list[list[int]]:
    """Connected components as ascending atom lists, ordered by their smallest atom."""
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i, j in edges:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[max(ri, rj)] = min(ri, rj)
    groups: dict[int, list[int]] = {}
    for v in range(n):
        groups.setdefault(find(v), []).append(v)
    return list(groups.values())


def _sub(graph: Graph, atoms: list[int]) -> Graph:
    """The subgraph on ``atoms``, numbered in the order given."""
    local = {a: k for k, a in enumerate(atoms)}
    edges = [(local[i], local[j], o) for i, j, o in graph.edges if i in local]
    return Graph.from_parts([graph.z[a] for a in atoms], edges)


def _match(
    g1: Graph, g2: Graph, pins: frozenset[int], budget: Budget
) -> dict[int, int] | None:
    """An isomorphism ``g1 -> g2`` fixing ``pins``, found component by component.

    One component on each side is a plain ``find_isomorphism`` call. With several, a component
    holding pinned atoms can only map onto the component that holds them; the others are paired by
    canonical form (isomorphic components are interchangeable), the component with the same atoms
    first, and each pair is solved by ``find_isomorphism``. So a box of identical fragments costs
    one small search per fragment, not one joint search over all of them.
    """
    c1 = _components(g1.n, ((i, j) for i, j, _ in g1.edges))
    c2 = _components(g2.n, ((i, j) for i, j, _ in g2.edges))
    if len(c1) != len(c2):
        return None
    if len(c1) == 1:
        return find_isomorphism(g1, g2, pinned=pins, budget=budget)
    home = {a: k for k, atoms in enumerate(c2) for a in atoms}
    taken: set[int] = set()
    out: dict[int, int] = {}

    def pair(a1: list[int], a2: list[int]) -> bool:
        if len(a1) != len(a2):
            return False
        held = [a for a in a1 if a in pins]
        # one numbering for both sides: pinned atoms first (they map to themselves), then the
        # atoms both sides share, so a local identity is a global identity
        shared = [a for a in a1 if a in set(a2) and a not in pins]
        o1 = held + shared + [a for a in a1 if a not in pins and a not in set(a2)]
        o2 = (
            held
            + shared
            + [a for a in a2 if a not in set(held) and a not in set(shared)]
        )
        m = find_isomorphism(
            _sub(g1, o1), _sub(g2, o2), pinned=range(len(held)), budget=budget
        )
        if m is None:
            return False
        out.update({o1[i]: o2[j] for i, j in m.items()})
        return True

    free: list[int] = []
    for k, atoms in enumerate(c1):
        held = [a for a in atoms if a in pins]
        if not held:
            free.append(k)
            continue
        target = home[held[0]]
        if target in taken or any(home[a] != target for a in held):
            return None
        taken.add(target)
        if not pair(atoms, c2[target]):
            return None
    cache: dict[Any, str] = {}

    def serial(graph: Graph, atoms: list[int]) -> str:
        sub = _sub(graph, atoms)
        key = (sub.z, sub.edges)
        if key not in cache:
            cache[key] = canonical_form(sub, budget).serial
        return cache[key]

    waiting: dict[str, list[int]] = {}
    for k, atoms in enumerate(c2):
        if k not in taken:
            waiting.setdefault(serial(g2, atoms), []).append(k)
    for k in free:
        row = waiting.get(serial(g1, c1[k]))
        if not row:
            return None
        same = [t for t in row if c2[t] == c1[k]]
        target = same[0] if same else row[0]
        row.remove(target)
        if not pair(c1[k], c2[target]):
            return None
    return dict(sorted(out.items()))


# ---- the stereo hook (slice 07, mission R3) -----------------------------------------------------

_STEREO_MIN_VOLUME = (
    0.2  # |V| of an ideal tetrahedron is about 0.77; below this a centre is unjudged
)


def _signed_volume(coords: Any, centre: int, neighbours: Any) -> float:
    """``det[u1, u2, u3]`` of the unit vectors from ``centre`` to its first three ``neighbours``."""
    units = []
    for m in tuple(neighbours)[:3]:
        d = [coords[m][k] - coords[centre][k] for k in range(3)]
        norm = math.sqrt(d[0] * d[0] + d[1] * d[1] + d[2] * d[2])
        if norm == 0.0:
            return 0.0  # coincident atoms: no direction, so no judgement
        units.append([x / norm for x in d])
    (a0, a1, a2), (b0, b1, b2), (c0, c1, c2) = units
    return (
        a0 * (b1 * c2 - b2 * c1) - a1 * (b0 * c2 - b2 * c0) + a2 * (b0 * c1 - b1 * c0)
    )


def _stereo_findings(
    before: ChemicalAsset,
    after: ChemicalAsset,
    g_after: Graph,
    pi: dict[int, int],
    budget: Budget,
) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """``(inverted, unjudged)`` for the tier's ``pi`` (mission R3).

    The judged centres are ``stereocentres()`` of ``before``'s graph. ``pi`` is an isomorphism, so
    that graph is ``g_after`` pulled back through ``pi``: no second bond inference. A centre is
    judged when ``|V|`` is at least ``_STEREO_MIN_VOLUME`` in both structures. When ``pi`` inverts
    one, the inversion stands only if no unpinned automorphism ``sigma`` of ``after``'s graph
    makes ``sigma(pi)`` invert none of the judged centres (identity tried first), so a meso or C2
    relabel is never a finding. ``TOPOLOGY_SEARCH_LIMIT`` propagates.

    Known limit (slice 05 audit, deviation 1): the search offers ``admissible`` one representative
    twin assignment per class, so a judged centre that is itself a twin (two atoms bonded to the
    same four mutually distinct atoms) could be missed; essentially absent in real molecules.
    """
    if not pi:
        return (), ()
    back = {b: a for a, b in pi.items()}
    graph = BondGraph(
        n=len(pi),
        edges=frozenset(tuple(sorted((back[i], back[j]))) for i, j, _ in g_after.edges),  # type: ignore[misc]
        protected=frozenset(),
        supplied=True,
        isolated=(),
        atomic_numbers=tuple(before.atomic_numbers),
    )
    nbrs: dict[int, list[int]] = {}
    for i, j in graph.edges:
        nbrs.setdefault(i, []).append(j)
        nbrs.setdefault(j, []).append(i)
    judged: list[
        tuple[int, list[int], float]
    ] = []  # (centre, sorted neighbours, V_before)
    unjudged: list[int] = []
    inverted: list[int] = []
    for c in sorted(stereocentres(graph, before.atomic_numbers)):
        ns = sorted(nbrs[c])
        v0 = _signed_volume(before.coords, c, ns)
        v1 = _signed_volume(after.coords, pi[c], [pi[m] for m in ns])
        if abs(v0) < _STEREO_MIN_VOLUME or abs(v1) < _STEREO_MIN_VOLUME:
            unjudged.append(c)
            continue
        judged.append((c, ns, v0))
        if (v0 > 0) != (v1 > 0):
            inverted.append(c)
    if not inverted:
        return (), tuple(unjudged)

    def keeps_all(sigma: dict[int, int]) -> bool:
        for c, ns, v0 in judged:
            v = _signed_volume(after.coords, sigma[pi[c]], [sigma[pi[m]] for m in ns])
            if abs(v) >= _STEREO_MIN_VOLUME and (v0 > 0) != (v > 0):
                return False
        return True

    if (
        find_isomorphism(
            g_after, g_after, pinned=(), admissible=keeps_all, budget=budget
        )
        is not None
    ):
        return (), tuple(unjudged)
    return tuple(inverted), tuple(unjudged)


# ---- notes and payloads -------------------------------------------------------------------------


def _payload(
    code: ErrorCode,
    severity: str,
    message: str,
    indices: Any = (),
    measured: float | None = None,
    fix: str | None = None,
) -> ErrorPayload:
    return ErrorPayload(
        error_code=code,
        severity=severity,
        message=message,
        offending_atom_indices=tuple(sorted(set(indices))),
        measured_value=measured,
        suggested_fix=fix,
    )


def _pairs_text(pairs: list[tuple[int, ...]]) -> str:
    shown = ", ".join("(" + ", ".join(str(x) for x in p) + ")" for p in pairs[:_LISTED])
    more = len(pairs) - _LISTED
    return shown + (f" and {more} more" if more > 0 else "")


def _site_note(
    before: ChemicalAsset, graph: Graph, pi: dict[int, int], moved: list[int]
) -> str:
    """One clause per cycle of moved terminal atoms, in ascending index order (§5.4's form)."""
    nbrs: dict[int, list[int]] = {}
    for i, j, _ in graph.edges:
        nbrs.setdefault(i, []).append(j)
        nbrs.setdefault(j, []).append(i)

    def site(a: int) -> str:
        on = ", ".join(f"{before.symbols[b]} {b}" for b in sorted(nbrs.get(a, ())))
        return (
            f"{before.symbols[a]} {a} (on {on})"
            if on
            else f"{before.symbols[a]} {a} (unbonded)"
        )

    seen: set[int] = set()
    clauses: list[str] = []
    for start in moved:
        if start in seen:
            continue
        cycle = [start]
        seen.add(start)
        nxt = pi[start]
        while nxt != start:
            cycle.append(nxt)
            seen.add(nxt)
            nxt = pi[nxt]
        joiner = " <-> " if len(cycle) == 2 else " -> "
        text = joiner.join(site(a) for a in cycle)
        if len(cycle) > 2:
            text += f" -> {site(start)}"
        clauses.append(f"{text}: equivalent sites")
    return "; ".join(clauses)


# ---- the diff -----------------------------------------------------------------------------------


def diff_topology(
    before: ChemicalAsset,
    after: ChemicalAsset,
    *,
    bonds: Literal["infer", "asset"] = "infer",
    rule: str = "cordero_scaled",
    scale: float | None = None,
    search_budget: int = 1_000_000,
) -> TopologyDiffResult:
    """Compare two structures of one molecule by bond graph (R10's order and short-circuits).

    At equal element order only H and degree-1 atoms may move in ``EQUIVALENT_RELABELED`` (R4); when
    the element sequences differ by index (an engine reorder) any isomorphism is admissible. The
    search stops at ``search_budget`` steps with ``ChemKitError(TOPOLOGY_SEARCH_LIMIT)``, never a
    guessed tier. ``bonds``, ``rule`` and ``scale`` choose one bond source for both sides.
    """
    _check(before, after, bonds, rule, scale, search_budget)
    source = "asset" if bonds == "asset" else rule
    z1, z2 = tuple(before.atomic_numbers), tuple(after.atomic_numbers)
    n = len(z1)
    state_changed = (before.charge, before.multiplicity) != (
        after.charge,
        after.multiplicity,
    )
    state_issue = _payload(
        ErrorCode.CHARGE_STATE_CHANGED,
        "ERROR",
        f"charge/multiplicity changed from ({before.charge}, {before.multiplicity}) "
        f"to ({after.charge}, {after.multiplicity})",
    )

    def result(
        tier: str, issues: list[ErrorPayload], **fields: Any
    ) -> TopologyDiffResult:
        broken = fields.pop("broken", [])
        formed = fields.pop("formed", [])
        changed = fields.pop("changed", [])
        atoms: set[int] = set()
        for i, j in (*broken, *formed):
            atoms.update((i, j))
        for i, j, _, _ in changed:
            atoms.update((i, j))
        for p in issues:
            if p.error_code == ErrorCode.STEREO_INVERTED.value:
                atoms.update(p.offending_atom_indices)
        return TopologyDiffResult(
            tier=tier,
            severity=_SEVERITY[tier],
            permutation_map=fields.pop("pmap", None),
            moved_atoms=fields.pop("moved", ()),
            moiety_note=fields.pop("note", None),
            broken_bonds=tuple(broken),
            formed_bonds=tuple(formed),
            changed_orders=tuple(changed),
            offending_atom_indices=tuple(sorted(atoms)),
            issues=tuple(
                sorted(issues, key=lambda p: (p.error_code, p.offending_atom_indices))
            ),
            stereo_unjudged=fields.pop("unjudged", ()),
            graph_compared=fields.pop("compared", True),
            bond_source=source,
        )

    # 1. composition: returns at once
    if n != len(z2) or Counter(z1) != Counter(z2):
        issues = [
            _payload(
                ErrorCode.COMPOSITION_CHANGED,
                "ERROR",
                f"the composition changed: {n} atoms before, {len(z2)} after, "
                "or a different element count",
            )
        ]
        if state_changed:
            issues.append(state_issue)
        return result("CHEMICALLY_CHANGED", issues, compared=False)

    # 2. charge state adds its finding and the diff goes on; 3. one graph source for both sides
    e1 = _edges(before, bonds, rule, scale)
    e2 = _edges(after, bonds, rule, scale)
    issues = [state_issue] if state_changed else []
    same_order = z1 == z2
    budget = Budget(search_budget)
    g1 = Graph(n, z1, tuple(sorted((i, j, o) for (i, j), o in e1.items())))
    g2 = Graph(n, z2, tuple(sorted((i, j, o) for (i, j), o in e2.items())))

    # 4. R15: identical by index
    identical = same_order and e1 == e2
    pi: dict[int, int] | None
    if identical:
        pi = {v: v for v in range(n)}
    else:
        # 5. the pinned search (R4): at equal order only H and degree-1 atoms may move
        pins: frozenset[int] = frozenset()
        if same_order:
            degree = Counter(v for pair in e1 for v in pair)
            pins = frozenset(v for v in range(n) if z1[v] != 1 and degree[v] != 1)
        pi = _match(g1, g2, pins, budget)

    if pi is not None:
        moved = sorted(i for i, j in pi.items() if i != j)
        inverted, unjudged = _stereo_findings(before, after, g2, pi, budget)
        note = None
        if moved:
            issues.append(
                _payload(
                    ErrorCode.ATOMS_RELABELED,
                    "WARNING",
                    f"{len(moved)} atom(s) changed index: the graphs are equivalent under the map",
                    moved,
                    float(len(moved)),
                )
            )
            note = (
                _site_note(before, g1, pi, moved)
                if same_order
                else f"atom order changed: {len(moved)} of {n} atoms moved"
            )
        for c in inverted:
            issues.append(
                _payload(
                    ErrorCode.STEREO_INVERTED,
                    "ERROR",
                    f"the configuration of atom {c} is inverted by the relabelling",
                    (c,),
                )
            )
        if inverted or state_changed:
            tier = "CHEMICALLY_CHANGED"
        else:
            tier = "IDENTICAL_INDEXED" if identical else "EQUIVALENT_RELABELED"
        return result(
            tier,
            issues,
            pmap=FrozenMap(pi) if tier == "EQUIVALENT_RELABELED" else None,
            moved=tuple(moved),
            note=note,
            unjudged=tuple(sorted(unjudged)),
        )

    # 6. no admissible map
    broken: list[tuple[int, int]] = []
    formed: list[tuple[int, int]] = []
    changed: list[tuple[int, int, float, float]] = []
    if same_order:
        broken = sorted(set(e1) - set(e2))
        formed = sorted(set(e2) - set(e1))
        if bonds == "asset":
            changed = sorted(
                (i, j, e1[i, j], e2[i, j])
                for (i, j) in set(e1) & set(e2)
                if e1[i, j] != e2[i, j]
            )
        if broken:
            issues.append(
                _payload(
                    ErrorCode.BOND_BROKEN,
                    "ERROR",
                    f"{len(broken)} bond(s) broken: {_pairs_text(broken)}",
                    [a for p in broken for a in p],
                    float(len(broken)),
                )
            )
        if formed:
            issues.append(
                _payload(
                    ErrorCode.BOND_FORMED,
                    "ERROR",
                    f"{len(formed)} bond(s) formed: {_pairs_text(formed)}",
                    [a for p in formed for a in p],
                    float(len(formed)),
                )
            )
        if changed:
            issues.append(
                _payload(
                    ErrorCode.BOND_ORDER_CHANGED,
                    "ERROR",
                    f"{len(changed)} bond order(s) changed: {_pairs_text([(i, j) for i, j, _, _ in changed])}",
                    [a for i, j, _, _ in changed for a in (i, j)],
                    float(len(changed)),
                )
            )
    if not same_order:
        issues.append(
            _payload(
                ErrorCode.TOPOLOGY_CHANGED,
                "ERROR",
                "no isomorphism exists between the two bond graphs under the chosen bond source "
                f"({source}); the bond graph changed",
            )
        )
    # 7. fragments
    k1 = len(_components(n, e1))
    k2 = len(_components(n, e2))
    if k1 != k2:
        issues.append(
            _payload(
                ErrorCode.FRAGMENT_COUNT_CHANGED,
                "ERROR",
                f"the number of connected fragments changed from {k1} to {k2}",
                measured=float(k2),
            )
        )
    return result(
        "CHEMICALLY_CHANGED", issues, broken=broken, formed=formed, changed=changed
    )
