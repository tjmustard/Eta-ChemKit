"""Eta-ChemKit: a validated, immutable chemical structure model and its exchange formats."""

__version__ = "0.6.0"

from typing import TYPE_CHECKING

if TYPE_CHECKING:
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
    from eta_chemkit.logging import CalculationRecord, append_jsonl, read_jsonl
    from eta_chemkit.runners import PyscfRunner, XtbRunner
    from eta_chemkit.validators import (
        PROFILES,
        TIERS,
        TopologyDiffResult,
        ValidationReport,
        diff_topology,
        graph_key,
        preflight,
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

# These names load their module on first access, so `import eta_chemkit` imports none of `core`
# (and so no numpy or pydantic), `validators`, `geom`, `logging` or `runners` (releases 0.4.0 R18,
# 0.5.0 R23 and 0.7.0 Q-2 A). `core` itself is a lazy submodule entry, so `eta_chemkit.core`
# stays reachable as an attribute.
_LAZY = {
    "core": "eta_chemkit",
    "ERROR_CODES": "eta_chemkit.core",
    "Bond": "eta_chemkit.core",
    "ChemKitError": "eta_chemkit.core",
    "ChemicalAsset": "eta_chemkit.core",
    "ErrorCode": "eta_chemkit.core",
    "ErrorPayload": "eta_chemkit.core",
    "FrozenMap": "eta_chemkit.core",
    "IndexPermutation": "eta_chemkit.core",
    "covalent_radius": "eta_chemkit.core",
    "read_xyz": "eta_chemkit.core",
    "read_xyz_trajectory": "eta_chemkit.core",
    "write_xyz": "eta_chemkit.core",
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
    if module is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    import importlib

    if name == "core":
        value: object = importlib.import_module("eta_chemkit.core")
    else:
        value = getattr(importlib.import_module(module), name)
    globals()[name] = value  # cache: later access is a plain global lookup
    return value


def __dir__() -> list[str]:
    return sorted(__all__)
