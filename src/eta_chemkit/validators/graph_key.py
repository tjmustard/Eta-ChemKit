"""``graph_key``: an exact, order-independent key of an asset's bond graph (release-0.4.0, R1, R9).

The key is ``"ck1:" + sha256(s)`` where ``s`` is the canonical serialisation
``ck1|n=<n>|z=<Z of canonical vertex 0>,...|e=<ci>-<cj>:<order .6g>;...|state=<charge>,<multiplicity>``.
Edges are listed with ``ci < cj`` in canonical indices, sorted. ``state`` reads ``-`` when
``with_state`` is false. The bond source is not in the key: the key is of the graph the chosen source
gives. Any change to ``s`` bumps the ``ck1`` prefix.
"""

from __future__ import annotations

import hashlib
import math
from typing import Any, Literal

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.errors import ChemKitError
from eta_chemkit.geom.mapping import BOND_RULES
from eta_chemkit.validators._isomorphism import PREFIX, Budget, Graph, canonical_form
from eta_chemkit.validators.preflight import _graph, _invalid, _is_int, _is_real

__all__ = ["graph_key"]


def _check(
    asset: Any, bonds: Any, rule: Any, scale: Any, with_state: Any, search_budget: Any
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
    if not isinstance(asset, ChemicalAsset):
        raise _invalid(f"asset must be a ChemicalAsset, got {type(asset).__name__}")
    if not _is_int(search_budget) or search_budget < 1:
        raise _invalid(f"search_budget must be an int >= 1, got {search_budget!r}")
    if not isinstance(with_state, bool):
        raise _invalid(f"with_state must be a bool, got {with_state!r}")
    if bonds == "asset" and len(asset.symbols) > 1 and not asset.bonds:
        raise _invalid("asset carries no bonds; use bonds='infer'")


def graph_key(
    asset: ChemicalAsset,
    *,
    bonds: Literal["infer", "asset"] = "infer",
    rule: str = "cordero_scaled",
    scale: float | None = None,
    with_state: bool = True,
    search_budget: int = 1_000_000,
) -> str:
    """``"ck1:"`` plus 64 hex digits: equal for isomorphic graphs under any atom order (R9).

    Isomorphic means the same elements and bond orders and, with ``with_state``, the same charge
    and multiplicity. The search stops at ``search_budget`` steps with
    ``ChemKitError(TOPOLOGY_SEARCH_LIMIT)``, never a guessed key.
    """
    _check(asset, bonds, rule, scale, with_state, search_budget)
    if bonds == "asset":
        edges = [(b.i, b.j, b.order) for b in asset.bonds]
    else:
        pairs, failure = _graph(asset, bonds, rule, scale)
        if failure is not None or pairs is None:
            raise ChemKitError(failure)
        edges = [(i, j, 1.0) for i, j in sorted(pairs)]
    graph = Graph.from_parts(asset.atomic_numbers, edges)
    form = canonical_form(graph, Budget(search_budget))
    state = f"{asset.charge},{asset.multiplicity}" if with_state else "-"
    text = f"{form.serial}|state={state}"
    return f"{PREFIX}:" + hashlib.sha256(text.encode("utf-8")).hexdigest()
