"""RDKit adapter: SMILES and ``rdkit.Chem.Mol`` to and from ``ChemicalAsset`` (release 0.6.0).

``from_smiles`` and ``from_rdkit_mol`` are built here on one shared converter, and ``to_rdkit_mol`` builds
the molecule back (mission section 5.3).
Nothing here imports rdkit at module level: each function requires it when called. The adapter is
written from RDKit's published documentation; each call's documentation page is cited in the slice proof.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any, TypeVar

from eta_chemkit.adapters._backend import require
from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode

_T = TypeVar("_T")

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


# ---- RDKit plumbing (every RDKit call is wrapped so only ChemKitError escapes, R14c) ----------------

_EMBED_METHOD = "ETKDGv3"
_PROVENANCE_PROP = "eta_chemkit_provenance"
_MULTIPLICITY_PROP = "eta_chemkit_multiplicity"
# The keys this adapter writes (mission section 5.4); an inherited ``eta_chemkit_provenance`` loses them (R13).
_ADAPTER_KEYS = frozenset(
    {
        "adapter",
        "adapter_function",
        "rdkit_version",
        "eta_chemkit_version",
        "smiles",
        "coords_kind",
        "embed_method",
        "embed_seed",
        "embed_threads",
        "stereo_unspecified",
        "multiplicity_source",
        "fragment_gap",
    }
)


class _Rd:
    """The RDKit modules one call needs, loaded on demand through ``require``."""

    def __init__(self) -> None:
        self.rdkit = require("rdkit")
        self.chem = require("rdkit.Chem")
        self.cip = require("rdkit.Chem.rdCIPLabeler")
        self.dist = require("rdkit.Chem.rdDistGeom")
        self.depict = require("rdkit.Chem.rdDepictor")
        self.base = require("rdkit.rdBase")

    @property
    def version(self) -> str:
        return str(self.rdkit.__version__)


def _guard(code: ErrorCode, doing: str, call: Callable[[], _T], fix: str | None = None) -> _T:
    """Run an RDKit call; an RDKit exception becomes ``code`` naming its type, never its text (R14c)."""
    try:
        return call()
    except ChemKitError:
        raise
    except Exception as exc:
        raise _fail(code, f"{doing} raised {type(exc).__name__}", fix) from None


class _Quiet:
    """RDKit's documented scoped log blocker (``rdBase.BlockLogs``) around one call (R18)."""

    def __init__(self, rd: _Rd) -> None:
        self._rd = rd
        self._blocker: Any = None

    def __enter__(self) -> None:
        self._blocker = self._rd.base.BlockLogs()

    def __exit__(self, *exc: object) -> None:
        self._blocker = (
            None  # the blocker restores the caller's log state when it goes out of scope
        )


def _atom_name(atom: Any) -> str:
    return f"atom {atom.GetIdx()} ({atom.GetSymbol()})"


def _label(obj: Any) -> str | None:
    return str(obj.GetProp("_CIPCode")) if obj.HasProp("_CIPCode") else None


def _check_atoms(mol: Any, *, who: str) -> None:
    """Refuse dummy atoms and isotope labels (mission section 5.3)."""
    for atom in mol.GetAtoms():
        if atom.GetAtomicNum() == 0:
            raise _fail(
                ErrorCode.UNSUPPORTED_STRUCTURE,
                f"{_atom_name(atom)} is a dummy atom, which a ChemicalAsset cannot hold",
                "replace the dummy atom with a real element",
            )
        if atom.GetIsotope() != 0:
            raise _fail(
                ErrorCode.UNSUPPORTED_STRUCTURE,
                f"{_atom_name(atom)} carries isotope label {atom.GetIsotope()}, which a ChemicalAsset cannot hold",
                f"remove the isotope label before {who}",
            )


def _check_bonds(rd: _Rd, mol: Any) -> bool:
    """Refuse any bond other than single, double, triple or aromatic; say whether one is aromatic."""
    kinds = rd.chem.BondType
    allowed = (kinds.SINGLE, kinds.DOUBLE, kinds.TRIPLE, kinds.AROMATIC)
    aromatic = False
    for bond in mol.GetBonds():
        kind = bond.GetBondType()
        if kind not in allowed:
            raise _fail(
                ErrorCode.UNSUPPORTED_STRUCTURE,
                f"bond {bond.GetIdx()} ({bond.GetBeginAtomIdx()}-{bond.GetEndAtomIdx()}) has bond type {kind}, "
                "which a ChemicalAsset cannot hold",
                "use single, double, triple or aromatic bonds only",
            )
        aromatic = aromatic or kind == kinds.AROMATIC
    return aromatic


def _stereo_scan(rd: _Rd, mol: Any) -> tuple[list[Any], int]:
    """Potential stereo elements of ``mol``: the specified ones, and the count of unspecified ones."""
    # On a copy: perceiving stereo writes private and computed properties onto the molecule it is given.
    info = list(rd.chem.FindPotentialStereo(rd.chem.Mol(mol)))
    specified = [i for i in info if i.specified == rd.chem.StereoSpecified.Specified]
    return specified, len(info) - len(specified)


def _stereo_mismatches(rd: _Rd, mol: Any, conf_id: int, specified: list[Any]) -> list[str]:
    """The R2 comparator: CIP labels of the specified elements, input against the conformer's geometry.

    The input's labels come from a copy of ``mol`` (its own tags); the geometry's from a second copy whose
    stereo is assigned from the 3D conformer. Both use RDKit's CIP labeler; atom indices are the input's.
    """
    chem = rd.chem
    reference = chem.Mol(mol)
    from_geometry = chem.Mol(mol)
    rd.cip.AssignCIPLabels(reference)
    chem.AssignStereochemistryFrom3D(from_geometry, confId=conf_id, replaceExistingTags=True)
    rd.cip.AssignCIPLabels(from_geometry)
    found: list[str] = []
    for item in specified:
        if item.type == chem.StereoType.Atom_Tetrahedral:
            want, got = (
                reference.GetAtomWithIdx(item.centeredOn),
                from_geometry.GetAtomWithIdx(item.centeredOn),
            )
            where = f"stereocentre at atom {item.centeredOn}"
        elif item.type == chem.StereoType.Bond_Double:
            want, got = (
                reference.GetBondWithIdx(item.centeredOn),
                from_geometry.GetBondWithIdx(item.centeredOn),
            )
            where = f"double bond {item.centeredOn}"
        else:
            found.append(
                f"stereo element of type {item.type} at {item.centeredOn} cannot be checked"
            )
            continue
        if _label(want) != _label(got):
            found.append(f"{where}: input {_label(want)}, geometry {_label(got)}")
    return found


def _multiplicity(mol: Any) -> tuple[int, str]:
    if mol.HasProp(_MULTIPLICITY_PROP):
        text = str(mol.GetProp(_MULTIPLICITY_PROP)).strip()
        if not (text.isascii() and text.isdigit()) or int(text) < 1:
            raise _fail(
                ErrorCode.UNSUPPORTED_STRUCTURE,
                f"{_MULTIPLICITY_PROP} must be an integer of at least 1, got {text[:40]!r}",
                "remove the property or set a valid multiplicity",
            )
        return int(text), "property"
    return sum(a.GetNumRadicalElectrons() for a in mol.GetAtoms()) + 1, "radical_electrons"


def _inherited_provenance(mol: Any) -> dict[str, str]:
    """Parse ``eta_chemkit_provenance`` (a JSON string map) and drop the keys this adapter writes (R13, R14a)."""
    if not mol.HasProp(_PROVENANCE_PROP):
        return {}
    text = str(mol.GetProp(_PROVENANCE_PROP))
    try:
        value = json.loads(text)
    except ValueError:
        value = None
    if not isinstance(value, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in value.items()
    ):
        raise _fail(
            ErrorCode.UNSUPPORTED_STRUCTURE,
            f"{_PROVENANCE_PROP} is not a string map",
            "remove the property or set it to a JSON object of strings",
        )
    return {k: v for k, v in value.items() if k not in _ADAPTER_KEYS}


def _convert(
    rd: _Rd,
    mol: Any,
    conf_id: int,
    *,
    function: str,
    coords_kind: str,
    extra: dict[str, str],
    inherited: dict[str, str],
    unspecified: int | None,
) -> ChemicalAsset:
    """The shared converter (mission section 5.3 step 4): an RDKit molecule with Hs and a conformer to an asset."""
    chem = rd.chem
    from eta_chemkit import __version__ as chemkit_version

    def build() -> ChemicalAsset:
        work = mol
        if _check_bonds(rd, mol):
            work = chem.Mol(mol)
            try:
                chem.Kekulize(work, clearAromaticFlags=True)
            except Exception as exc:
                raise _fail(
                    ErrorCode.UNSUPPORTED_STRUCTURE,
                    f"kekulizing the molecule raised {type(exc).__name__}",
                    "pass a molecule RDKit can kekulize",
                ) from None
        atoms = list(work.GetAtoms())
        charges = tuple(int(a.GetFormalCharge()) for a in atoms)
        maps = tuple(int(a.GetAtomMapNum()) for a in atoms)
        multiplicity, source = _multiplicity(work)
        electrons = sum(int(a.GetAtomicNum()) for a in atoms) - sum(charges)
        if (multiplicity % 2 == 1) != (electrons % 2 == 0):
            raise _fail(
                ErrorCode.INVALID_MULTIPLICITY,
                f"multiplicity {multiplicity} does not match {electrons} electrons (sum of Z minus charge): "
                f"{'an odd' if electrons % 2 == 0 else 'an even'} multiplicity is expected",
                "set eta_chemkit_multiplicity with the right parity, or check the charges and radicals",
            )
        conformer = work.GetConformer(conf_id)
        coords = [tuple(float(x) for x in row) for row in conformer.GetPositions()]
        bonds = [
            {
                "i": min(b.GetBeginAtomIdx(), b.GetEndAtomIdx()),
                "j": max(b.GetBeginAtomIdx(), b.GetEndAtomIdx()),
                "order": _order(chem, b),
            }
            for b in work.GetBonds()
        ]
        provenance = dict(inherited)
        provenance.update(
            {
                "adapter": "rdkit",
                "adapter_function": function,
                "rdkit_version": rd.version,
                "eta_chemkit_version": str(chemkit_version),
                "coords_kind": coords_kind,
                "multiplicity_source": source,
            }
        )
        if unspecified is not None:
            provenance["stereo_unspecified"] = str(unspecified)
        provenance.update(extra)
        try:
            return ChemicalAsset(
                symbols=tuple(a.GetSymbol() for a in atoms),
                atomic_numbers=tuple(int(a.GetAtomicNum()) for a in atoms),
                coords=coords,
                charge=sum(charges),
                multiplicity=multiplicity,
                bonds=bonds,
                atom_map_ids=maps if any(maps) else None,
                formal_charges=charges if any(charges) else None,
                provenance=provenance,
            )
        except ChemKitError:
            raise
        except Exception as exc:
            fields = ""
            errors = getattr(exc, "errors", None)
            if callable(errors):
                try:
                    fields = (
                        " (field "
                        + ", ".join(sorted({str(e["loc"][0]) for e in errors() if e.get("loc")}))
                        + ")"
                    )
                except Exception:
                    fields = ""
            raise _fail(
                ErrorCode.UNSUPPORTED_STRUCTURE,
                f"building the asset raised {type(exc).__name__}{fields}",
                "check the molecule's atoms, charges and atom maps",
            ) from None

    return _guard(ErrorCode.UNSUPPORTED_STRUCTURE, "converting the molecule", build)


def _order(chem: Any, bond: Any) -> float:
    kinds = chem.BondType
    return {kinds.SINGLE: 1.0, kinds.DOUBLE: 2.0, kinds.TRIPLE: 3.0}[bond.GetBondType()]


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
        raise _fail(
            ErrorCode.INVALID_SMILES, "the SMILES string is empty", "pass a non-empty SMILES"
        )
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
    rd = _Rd()
    with _Quiet(rd):
        return _from_smiles(rd, smiles, embed_3d, seed)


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
    rd = _Rd()
    with _Quiet(rd):
        return _from_rdkit_mol(rd, mol, conf_id)


def _parse(rd: _Rd, smiles: str) -> Any:
    """Parse with default sanitization (mission section 5.3 step 2).

    Hydrogens are removed as RDKit does by default, except hydrogens that carry an atom map number, which
    are kept so the map is not lost; kept hydrogens are moved behind the heavy atoms (R23).
    """
    chem = rd.chem

    def parse() -> Any:
        params = chem.SmilesParserParams()
        params.removeHs = False
        mol = chem.MolFromSmiles(smiles, params)
        if mol is None:
            return None
        keep = chem.RemoveHsParameters()
        keep.removeMapped = False
        mol = chem.RemoveHs(mol, keep)
        atoms = list(mol.GetAtoms())
        order = [a.GetIdx() for a in atoms if a.GetAtomicNum() != 1] + [
            a.GetIdx() for a in atoms if a.GetAtomicNum() == 1
        ]
        if order != list(range(len(order))):
            mol = chem.RenumberAtoms(mol, order)
        return mol

    try:
        mol = parse()
    except Exception as exc:
        raise _fail(
            ErrorCode.INVALID_SMILES,
            f"RDKit could not parse the SMILES ({type(exc).__name__}): {_quote(smiles)}",
            "check the SMILES syntax and valences",
        ) from None
    if mol is None:
        raise _fail(
            ErrorCode.INVALID_SMILES,
            f"RDKit could not parse the SMILES: {_quote(smiles)}",
            "check the SMILES syntax and valences",
        )
    return mol


_FRAGMENT_GAP = (
    4.0  # angstrom between the x extents of consecutive fragments (lead ruling 01-01 08:56Z)
)


def _separate_fragments(rd: _Rd, mol: Any, conf_id: int) -> int:
    """Shift fragments 2..n rigidly along +x, each 4.0 A past the previous one's extent; return the fragment count.

    ETKDG embeds each fragment on its own and leaves them overlapping. A rigid shift keeps every internal
    distance, angle and stereo label. The placement between fragments is arbitrary, not chemical.
    """
    frags = rd.chem.GetMolFrags(mol)
    if len(frags) < 2:
        return len(frags)
    conf = mol.GetConformer(conf_id)
    pos = conf.GetPositions()
    edge = float(pos[list(frags[0]), 0].max())
    for frag in frags[1:]:
        idx = list(frag)
        shift = edge + _FRAGMENT_GAP - float(pos[idx, 0].min())
        pos[idx, 0] += shift
        edge = float(pos[idx, 0].max())
    for i in range(mol.GetNumAtoms()):
        conf.SetAtomPosition(i, (float(pos[i, 0]), float(pos[i, 1]), float(pos[i, 2])))
    return len(frags)


def _from_smiles(rd: _Rd, smiles: str, embed_3d: bool, seed: int) -> ChemicalAsset:
    chem = rd.chem
    mol = _parse(rd, smiles)
    _check_atoms(mol, who="calling from_smiles")
    _check_bonds(rd, mol)
    specified, _ = _guard(
        ErrorCode.UNSUPPORTED_STRUCTURE, "finding stereo elements", lambda: _stereo_scan(rd, mol)
    )
    if not embed_3d and specified:
        raise _fail(
            ErrorCode.UNSUPPORTED_STRUCTURE,
            f"the SMILES specifies {len(specified)} stereo element(s), which 2D depiction coordinates cannot keep: "
            f"{_quote(smiles)}",
            "use embed_3d=True, or remove the stereo marks",
        )
    mol = _guard(ErrorCode.UNSUPPORTED_STRUCTURE, "adding hydrogens", lambda: chem.AddHs(mol))
    extra = {"smiles": smiles}
    if embed_3d:

        def embed() -> int:
            params = rd.dist.ETKDGv3()
            params.randomSeed = seed
            params.numThreads = 1
            return int(rd.dist.EmbedMolecule(mol, params))

        conf_id = _guard(
            ErrorCode.EMBED_FAILED, f"embedding with {_EMBED_METHOD} (seed {seed})", embed
        )
        if conf_id < 0:
            raise _fail(
                ErrorCode.EMBED_FAILED,
                f"{_EMBED_METHOD} returned no conformer (seed {seed}): {_quote(smiles)}",
                "try another seed, or check that the structure is geometrically possible",
            )
        n_fragments = _guard(
            ErrorCode.EMBED_FAILED,
            "placing fragments",
            lambda: _separate_fragments(rd, mol, conf_id),
        )
        if n_fragments > 1:
            extra["fragment_gap"] = str(_FRAGMENT_GAP)
        specified, unspecified = _guard(
            ErrorCode.EMBED_FAILED, "finding stereo elements", lambda: _stereo_scan(rd, mol)
        )
        wrong = _guard(
            ErrorCode.EMBED_FAILED,
            "checking stereo",
            lambda: _stereo_mismatches(rd, mol, conf_id, specified) if specified else [],
        )
        if wrong:
            raise _fail(
                ErrorCode.EMBED_FAILED,
                f"the embedding (seed {seed}) does not reproduce the specified stereo: {'; '.join(wrong)}",
                "try another seed",
            )
        kind: str | None = "3d_etkdg"
        extra.update({"embed_method": _EMBED_METHOD, "embed_seed": str(seed), "embed_threads": "1"})
    else:

        def depict() -> int:
            rd.depict.Compute2DCoords(mol)
            return int(mol.GetConformer().GetId())

        conf_id = _guard(ErrorCode.UNSUPPORTED_STRUCTURE, "computing 2D coordinates", depict)
        kind, unspecified = "2d_depiction", None
    return _convert(
        rd,
        mol,
        conf_id,
        function="from_smiles",
        coords_kind=str(kind),
        extra=extra,
        inherited={},
        unspecified=unspecified if embed_3d else None,
    )


def _refuse_mol(rd: _Rd, mol: Any) -> None:
    """The input refusals of ``from_rdkit_mol`` (R14c, R16, R17) that need no conformer."""
    chem = rd.chem
    try:
        for atom in mol.GetAtoms():
            atom.GetTotalNumHs()
        mol.GetRingInfo().NumRings()
    except RuntimeError:
        raise _fail(
            ErrorCode.UNSUPPORTED_STRUCTURE,
            "the molecule is not sanitized (implicit valences or ring information are missing)",
            "sanitize the molecule first (Chem.SanitizeMol)",
        ) from None
    for atom in mol.GetAtoms():
        if atom.HasQuery():
            raise _fail(
                ErrorCode.UNSUPPORTED_STRUCTURE,
                f"{_atom_name(atom)} is a query atom (a SMARTS molecule)",
                "pass a molecule built from a SMILES or a structure file, not a query",
            )
    for bond in mol.GetBonds():
        if bond.HasQuery():
            raise _fail(
                ErrorCode.UNSUPPORTED_STRUCTURE,
                f"bond {bond.GetIdx()} is a query bond (a SMARTS molecule)",
                "pass a molecule built from a SMILES or a structure file, not a query",
            )
    _check_atoms(mol, who="calling from_rdkit_mol")
    if len(mol.GetStereoGroups()) > 0:
        raise _fail(
            ErrorCode.UNSUPPORTED_STRUCTURE,
            f"the molecule has {len(mol.GetStereoGroups())} enhanced stereo group(s)",
            "remove the enhanced stereo groups",
        )
    if len(chem.GetMolSubstanceGroups(mol)) > 0:
        raise _fail(
            ErrorCode.UNSUPPORTED_STRUCTURE,
            f"the molecule has {len(chem.GetMolSubstanceGroups(mol))} substance group(s)",
            "remove the substance groups",
        )
    for atom in mol.GetAtoms():
        h_neighbours = sum(1 for n in atom.GetNeighbors() if n.GetAtomicNum() == 1)
        if atom.GetTotalNumHs() > h_neighbours:
            raise _fail(
                ErrorCode.UNSUPPORTED_STRUCTURE,
                f"{_atom_name(atom)} has {atom.GetTotalNumHs()} hydrogen(s) as counts, but only "
                f"{h_neighbours} hydrogen atom(s) as neighbours",
                "make the hydrogens explicit atoms: Chem.AddHs(mol, addCoords=True)",
            )
    _check_bonds(rd, mol)


def _placed_gap(rd: _Rd, mol: Any, conf_id: int) -> str | None:
    """``"4.0"`` when a multi-fragment input has ``from_smiles``' placement (consecutive x extents 4.0 A apart).

    ``from_rdkit_mol`` never moves atoms, so it records ``fragment_gap`` only when the geometry it reads
    really has that gap; any other multi-fragment geometry carries no such claim.
    """
    frags = rd.chem.GetMolFrags(mol)
    if len(frags) < 2:
        return None
    pos = mol.GetConformer(conf_id).GetPositions()
    for before, after in zip(frags, frags[1:]):
        gap = float(pos[list(after), 0].min()) - float(pos[list(before), 0].max())
        if abs(gap - _FRAGMENT_GAP) > 1e-6:
            return None
    return str(_FRAGMENT_GAP)


def _from_rdkit_mol(rd: _Rd, mol: Any, conf_id: int) -> ChemicalAsset:
    ids = [int(c.GetId()) for c in mol.GetConformers()]
    if not ids:
        raise _fail(
            ErrorCode.UNSUPPORTED_STRUCTURE,
            "the molecule has no conformer, so it has no coordinates",
            "embed or set a 3D conformer first",
        )
    if conf_id != -1 and conf_id not in ids:
        raise _fail(
            ErrorCode.INVALID_ADAPTER_INPUT,
            f"conf_id {conf_id} is not a conformer of the molecule (it has {ids})",
            "pass -1 or one of the molecule's conformer ids",
        )
    if conf_id == -1:
        conf_id = ids[0]
    _guard(ErrorCode.UNSUPPORTED_STRUCTURE, "checking the molecule", lambda: _refuse_mol(rd, mol))
    specified, unspecified = _guard(
        ErrorCode.UNSUPPORTED_STRUCTURE, "finding stereo elements", lambda: _stereo_scan(rd, mol)
    )
    is_3d = bool(
        _guard(
            ErrorCode.UNSUPPORTED_STRUCTURE,
            "reading the conformer",
            lambda: mol.GetConformer(conf_id).Is3D(),
        )
    )
    if specified and not is_3d:
        raise _fail(
            ErrorCode.UNSUPPORTED_STRUCTURE,
            f"the molecule specifies {len(specified)} stereo element(s) but its conformer {conf_id} is not 3D",
            "give the molecule a 3D conformer, or remove the stereo marks",
        )
    if specified:
        wrong = _guard(
            ErrorCode.UNSUPPORTED_STRUCTURE,
            "checking stereo",
            lambda: _stereo_mismatches(rd, mol, conf_id, specified),
        )
        if wrong:
            raise _fail(
                ErrorCode.UNSUPPORTED_STRUCTURE,
                f"the stereo tags disagree with the conformer's geometry: {'; '.join(wrong)}",
                "re-assign the stereo tags from the conformer, or fix the geometry",
            )
    inherited = _guard(
        ErrorCode.UNSUPPORTED_STRUCTURE,
        "reading the provenance property",
        lambda: _inherited_provenance(mol),
    )
    gap = _guard(
        ErrorCode.UNSUPPORTED_STRUCTURE,
        "reading fragment placement",
        lambda: _placed_gap(rd, mol, conf_id),
    )
    return _convert(
        rd,
        mol,
        conf_id,
        function="from_rdkit_mol",
        coords_kind="rdkit_conformer" if is_3d else "2d_depiction",
        extra={"fragment_gap": gap} if gap else {},
        inherited=inherited,
        unspecified=unspecified if is_3d else None,
    )


def _check_asset(asset: ChemicalAsset) -> None:
    """The refusals of ``to_rdkit_mol`` that need no RDKit (R3, R9, R20)."""
    if asset.formal_charges is None and asset.charge != 0:
        raise _fail(
            ErrorCode.UNSUPPORTED_STRUCTURE,
            f"the asset has charge {asset.charge} but per-atom charges unknown (formal_charges is None)",
            "set formal_charges on the asset (one integer per atom, summing to charge)",
        )
    for bond in asset.bonds:
        if bond.order not in (1.0, 2.0, 3.0):
            raise _fail(
                ErrorCode.UNSUPPORTED_STRUCTURE,
                f"bond {bond.i}-{bond.j} has order {bond.order}, and only orders 1, 2 and 3 can be built",
                "kekulize first: give each bond a Kekule order of 1, 2 or 3",
            )
    if asset.n_atoms > 1 and not asset.bonds:
        raise _fail(
            ErrorCode.UNSUPPORTED_STRUCTURE,
            f"the asset has {asset.n_atoms} atoms and no bonds, so RDKit would read it as separate atoms",
            "build bonds first (for example infer_bonds)",
        )


def _sanitize_ops(chem: Any) -> Any:
    """Every documented sanitize operation except aromaticity perception (R9) and radical finding (R15).

    ``SanitizeFlags.SANITIZE_SETAROMATICITY`` would replace the asset's Kekule bonds with aromatic ones.
    ``SanitizeFlags.SANITIZE_FINDRADICALS`` would put radical electrons on undervalent atoms, which the asset
    does not say (its multiplicity rides in ``eta_chemkit_multiplicity``).
    """
    flags = chem.SanitizeFlags
    return flags.SANITIZE_ALL ^ flags.SANITIZE_SETAROMATICITY ^ flags.SANITIZE_FINDRADICALS


def _build_mol(rd: _Rd, asset: ChemicalAsset) -> Any:
    """Mission section 5.3 steps 3-5: an editable molecule, one conformer, sanitized without aromaticity, stereo, properties."""
    chem = rd.chem
    from eta_chemkit import __version__ as chemkit_version

    kinds = {1.0: chem.BondType.SINGLE, 2.0: chem.BondType.DOUBLE, 3.0: chem.BondType.TRIPLE}
    editable = chem.RWMol()
    charges = asset.formal_charges or (0,) * asset.n_atoms
    maps = asset.atom_map_ids or (0,) * asset.n_atoms
    for number, charge, tag in zip(asset.atomic_numbers, charges, maps):
        atom = chem.Atom(int(number))
        atom.SetFormalCharge(int(charge))
        atom.SetNoImplicit(True)  # every hydrogen is an atom of the asset
        atom.SetAtomMapNum(int(tag))
        editable.AddAtom(atom)
    for bond in asset.bonds:
        editable.AddBond(int(bond.i), int(bond.j), kinds[bond.order])
    conformer = chem.Conformer(asset.n_atoms)
    for index, row in enumerate(asset.coords):
        conformer.SetAtomPosition(index, (float(row[0]), float(row[1]), float(row[2])))
    depiction = dict(asset.provenance).get("coords_kind") == "2d_depiction"
    conformer.Set3D(not depiction)
    editable.AddConformer(conformer, assignId=True)
    mol = editable.GetMol()
    try:
        chem.SanitizeMol(mol, sanitizeOps=_sanitize_ops(chem))
    except Exception as exc:
        raise _fail(
            ErrorCode.UNSUPPORTED_STRUCTURE,
            f"RDKit could not sanitize the molecule built from the asset ({type(exc).__name__})",
            "check the asset's bonds, charges and formal_charges against the valences of its elements",
        ) from None
    if not depiction:
        chem.AssignStereochemistryFrom3D(
            mol, confId=mol.GetConformer().GetId(), replaceExistingTags=True
        )
    mol.SetProp("eta_chemkit_charge", str(asset.charge))
    mol.SetProp(_MULTIPLICITY_PROP, str(asset.multiplicity))
    mol.SetProp(_PROVENANCE_PROP, json.dumps(dict(asset.provenance), sort_keys=True))
    mol.SetProp("eta_chemkit_version", str(chemkit_version))
    return mol


def to_rdkit_mol(asset: ChemicalAsset) -> Any:
    """Build an ``rdkit.Chem.Mol`` from a ``ChemicalAsset`` (release 0.6.0, mission §5.3)."""
    if not isinstance(asset, ChemicalAsset):
        raise _fail(
            ErrorCode.INVALID_ADAPTER_INPUT,
            f"asset must be a ChemicalAsset, got {type(asset).__name__}",
            "pass a ChemicalAsset",
        )
    require("rdkit")
    _check_asset(asset)
    rd = _Rd()
    with _Quiet(rd):
        return _guard(
            ErrorCode.UNSUPPORTED_STRUCTURE, "building the molecule", lambda: _build_mol(rd, asset)
        )
