"""Eta-ChemKit: a validated, immutable chemical structure model and its exchange formats."""

__version__ = "0.6.0"

from eta_chemkit.core import (
    ERROR_CODES,
    Bond,
    ChemicalAsset,
    ChemKitError,
    ErrorCode,
    ErrorPayload,
    FrozenMap,
    IndexPermutation,
    covalent_radius,
    read_xyz,
    read_xyz_trajectory,
    write_xyz,
)

__all__ = [
    "ERROR_CODES",
    "PROFILES",
    "TIERS",
    "Bond",
    "CalculationRecord",
    "ChemKitError",
    "ChemicalAsset",
    "ErrorCode",
    "ErrorPayload",
    "FrozenMap",
    "IndexPermutation",
    "PyscfRunner",
    "TopologyDiffResult",
    "ValidationReport",
    "XtbRunner",
    "append_jsonl",
    "covalent_radius",
    "diff_topology",
    "graph_key",
    "preflight",
    "read_jsonl",
    "read_xyz",
    "read_xyz_trajectory",
    "write_xyz",
]

# These names load their module on first access, so `import eta_chemkit` still imports none of
# `validators`, `geom`, `logging` or `runners` (releases 0.4.0 R18 and 0.5.0 R23).
_LAZY = {
    "PROFILES": "eta_chemkit.validators",
    "TIERS": "eta_chemkit.validators",
    "TopologyDiffResult": "eta_chemkit.validators",
    "ValidationReport": "eta_chemkit.validators",
    "diff_topology": "eta_chemkit.validators",
    "graph_key": "eta_chemkit.validators",
    "preflight": "eta_chemkit.validators",
    "CalculationRecord": "eta_chemkit.logging",
    "append_jsonl": "eta_chemkit.logging",
    "read_jsonl": "eta_chemkit.logging",
    "PyscfRunner": "eta_chemkit.runners",
    "XtbRunner": "eta_chemkit.runners",
}


def __getattr__(name: str) -> object:
    module = _LAZY.get(name)
    if module is not None:
        import importlib

        return getattr(importlib.import_module(module), name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(__all__)
