"""Optional adapters between ChemKit's ``ChemicalAsset`` and other chemistry toolkits.

The RDKit adapter is here (``from_smiles``, ``from_rdkit_mol``, ``to_rdkit_mol``). The OIN-SMILES
adapter is deferred pending TJ's go; only the backend-neutral ``_backend.require`` is in place for it.

Nothing in this package imports a third-party backend at import time: each function requires it when
called and raises ``MISSING_OPTIONAL_BACKEND`` if it is absent. ``import eta_chemkit`` does not import
this package.
"""

from __future__ import annotations

__all__ = ["from_rdkit_mol", "from_smiles", "to_rdkit_mol"]

# Each name loads its module on first access (the release 0.4.0 R18 pattern).
_LAZY = {
    "from_rdkit_mol": "eta_chemkit.adapters.rdkit_adapter",
    "from_smiles": "eta_chemkit.adapters.rdkit_adapter",
    "to_rdkit_mol": "eta_chemkit.adapters.rdkit_adapter",
}


def __getattr__(name: str) -> object:
    module = _LAZY.get(name)
    if module is not None:
        import importlib

        return getattr(importlib.import_module(module), name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(__all__)
