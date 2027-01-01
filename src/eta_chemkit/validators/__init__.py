"""Validation for Eta-ChemKit: ``preflight``, ``diff_topology`` and ``graph_key``.

This package imports ``core`` and ``geom`` only. ``eta_chemkit`` itself does not import it.
"""

from eta_chemkit.validators.graph_key import graph_key
from eta_chemkit.validators.preflight import PROFILES, ValidationReport, preflight
from eta_chemkit.validators.topology_diff import (
    TIERS,
    TopologyDiffResult,
    diff_topology,
)

__all__ = [
    "PROFILES",
    "TIERS",
    "TopologyDiffResult",
    "ValidationReport",
    "diff_topology",
    "graph_key",
    "preflight",
]
