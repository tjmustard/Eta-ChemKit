"""RDKit adapter: SMILES and ``rdkit.Chem.Mol`` to and from ``ChemicalAsset`` (release 0.6.0).

This slice holds the argument checks and the ``require`` call only; the conversions are built in later
slices and raise ``UNSUPPORTED_STRUCTURE`` ("not yet built"). Nothing here imports rdkit at module level.
"""

from __future__ import annotations

from typing import Any

from eta_chemkit.adapters._backend import require
from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode

_MAX_SMILES = 100_000
_ECHO = 200  # a SMILES is quoted to at most this many characters in a message (R19)
_SEED_LIMIT = 2**31


def _fail(code: ErrorCode, message: str, fix: str | None = None) -> ChemKitError:
    return ChemKitError(error_code=code, message=message, suggested_fix=fix)


def _quote(smiles: str) -> str:
    shown = smiles[:_ECHO] + ("..." if len(smiles) > _ECHO else "")
    return f"{shown!r} (length {len(smiles)})"


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _not_built(function: str) -> ChemKitError:
    return _fail(
        ErrorCode.UNSUPPORTED_STRUCTURE,
        f"{function} is not yet built",
        "use a later eta_chemkit release",
    )


def from_smiles(smiles: str, embed_3d: bool = True, *, seed: int = 61453) -> ChemicalAsset:
    """Build a ``ChemicalAsset`` from a SMILES string (release 0.6.0, mission §5.3)."""
    if not isinstance(smiles, str):
        raise _fail(
            ErrorCode.INVALID_ADAPTER_INPUT,
            f"smiles must be a str, got {type(smiles).__name__}",
            "pass the SMILES as a str",
        )
    if not isinstance(embed_3d, bool):
        raise _fail(
            ErrorCode.INVALID_ADAPTER_INPUT,
            f"embed_3d must be a bool, got {type(embed_3d).__name__}",
            "pass True or False",
        )
    if not _is_int(seed):
        raise _fail(
            ErrorCode.INVALID_ADAPTER_INPUT,
            f"seed must be an int, got {type(seed).__name__}",
            "pass an int from 0 to 2**31 - 1",
        )
    if not 0 <= seed < _SEED_LIMIT:
        raise _fail(
            ErrorCode.INVALID_ADAPTER_INPUT,
            f"seed must be from 0 to 2**31 - 1, got {seed}",
            "pass an int from 0 to 2**31 - 1",
        )
    if not smiles:
        raise _fail(ErrorCode.INVALID_SMILES, "the SMILES string is empty", "pass a non-empty SMILES")
    if len(smiles) > _MAX_SMILES:
        raise _fail(
            ErrorCode.INVALID_SMILES,
            f"the SMILES string is longer than {_MAX_SMILES} characters: {_quote(smiles)}",
            "split the input or pass a shorter SMILES",
        )
    if ">" in smiles:
        raise _fail(
            ErrorCode.INVALID_SMILES,
            f"the SMILES string contains '>' (a reaction SMILES): {_quote(smiles)}",
            "pass one molecule, not a reaction",
        )
    require("rdkit")
    raise _not_built("from_smiles")


def from_rdkit_mol(mol: Any, *, conf_id: int = -1) -> ChemicalAsset:
    """Build a ``ChemicalAsset`` from an ``rdkit.Chem.Mol`` (release 0.6.0, mission §5.3)."""
    if not _is_int(conf_id):
        raise _fail(
            ErrorCode.INVALID_ADAPTER_INPUT,
            f"conf_id must be an int, got {type(conf_id).__name__}",
            "pass an int (-1 is the default conformer)",
        )
    require("rdkit")
    chem = require("rdkit.Chem")
    if not isinstance(mol, chem.Mol):
        raise _fail(
            ErrorCode.INVALID_ADAPTER_INPUT,
            f"mol must be an rdkit.Chem.Mol, got {type(mol).__name__}",
            "pass an rdkit.Chem.Mol",
        )
    raise _not_built("from_rdkit_mol")


def to_rdkit_mol(asset: ChemicalAsset) -> Any:
    """Build an ``rdkit.Chem.Mol`` from a ``ChemicalAsset`` (release 0.6.0, mission §5.3)."""
    if not isinstance(asset, ChemicalAsset):
        raise _fail(
            ErrorCode.INVALID_ADAPTER_INPUT,
            f"asset must be a ChemicalAsset, got {type(asset).__name__}",
            "pass a ChemicalAsset",
        )
    require("rdkit")
    raise _not_built("to_rdkit_mol")
