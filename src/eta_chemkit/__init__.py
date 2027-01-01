"""Eta-ChemKit: a validated, immutable chemical structure model and its exchange formats."""

__version__ = "0.4.0"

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
    "ChemKitError",
    "ChemicalAsset",
    "ErrorCode",
    "ErrorPayload",
    "FrozenMap",
    "IndexPermutation",
    "TopologyDiffResult",
    "ValidationReport",
    "covalent_radius",
    "diff_topology",
    "graph_key",
    "preflight",
    "read_xyz",
    "read_xyz_trajectory",
    "write_xyz",
]

# The validators names load on first access, so `import eta_chemkit` still imports neither
# `validators` nor `geom` (mission release-0.4.0, R18).
_LAZY = frozenset(
    {
        "PROFILES",
        "TIERS",
        "TopologyDiffResult",
        "ValidationReport",
        "diff_topology",
        "graph_key",
        "preflight",
    }
)


def __getattr__(name: str) -> object:
    if name in _LAZY:
        from eta_chemkit import validators

        return getattr(validators, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(__all__)
