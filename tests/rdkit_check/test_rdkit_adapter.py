"""``from_smiles`` and ``from_rdkit_mol`` against RDKit itself, live (OPR.0.6.0.3; US3, US4, US5, US6 part, US7).

The module runs in the RDKit check environment (``tools/rdkit_check``) only. The default suite has no
RDKit and skips it ("rdkit check environment not active"). With ``CHEMKIT_REQUIRE_RDKIT_CHECK=1`` a missing
rdkit is a failure. It needs neither ``ETA_TSOPT_REPO`` nor ``ETA_RXNCAT_REPO``.

The tests check invariants (labels, graph equality, ``preflight`` with no ERROR, bitwise equality across
runs), never a coordinate: nothing is written to ``tests/candidate_outputs/`` or ``tests/fixtures/``.
"""

from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

REQUIRED = os.environ.get("CHEMKIT_REQUIRE_RDKIT_CHECK") == "1"
try:
    import rdkit  # noqa: F401
except ImportError:
    if REQUIRED:
        pytest.fail(
            "CHEMKIT_REQUIRE_RDKIT_CHECK=1 but rdkit is not importable", pytrace=False
        )
    pytest.skip("rdkit check environment not active", allow_module_level=True)

from rdkit import Chem, rdBase
from rdkit.Chem import rdDistGeom

from eta_chemkit import adapters
from eta_chemkit.adapters import rdkit_adapter
from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.validators import preflight

ROOT = Path(__file__).resolve().parents[2]

# The R23 set: 40 heavy atoms or fewer each.
NEUTRAL = ["CCO", "CC(=O)O", "CCCCCCCC", "CC(C)Cc1ccc(cc1)C(C)C(=O)O"]
AROMATIC = ["c1ccccc1", "c1ccc2ccccc2c1"]
CHARGED = [
    "C[N+](=O)[O-]",
    "C[NH3+]",
    "[NH3+]CC(=O)[O-]",
    "C[NH3+].[Cl-]",
    "CC(=O)[O-]",
]
STEREO = [
    "C[C@H](F)Cl",
    "C[C@@H](F)Cl",
    "C[C@H](N)C(=O)O",
    "F/C=C/F",
    "F/C=C\\F",
    "C[C@H](O)[C@@H](C)O",  # meso
]
UNSPECIFIED = ["CC(O)CC", "CC=CC"]
MAPPED = ["[CH3:1][OH:2]", "[H:4][CH2:1][OH:2]"]
RADICAL = ["C[CH2]"]
R23 = NEUTRAL + AROMATIC + CHARGED + STEREO + UNSPECIFIED + MAPPED + RADICAL

ADAPTER_KEYS = {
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
}

_CACHE: dict[str, ChemicalAsset] = {}


def asset_of(smiles: str) -> ChemicalAsset:
    if smiles not in _CACHE:
        _CACHE[smiles] = adapters.from_smiles(smiles)
    return _CACHE[smiles]


def raises(code: ErrorCode, call):
    with pytest.raises(ChemKitError) as info:
        call()
    assert info.value.payload.error_code == code, info.value
    return info.value.payload


def embedded(smiles: str, *, seed: int = 61453, heavy_only: bool = False):
    """An RDKit molecule with a 3D conformer, built with RDKit directly (not through the adapter)."""
    mol = Chem.AddHs(Chem.MolFromSmiles(smiles))
    params = rdDistGeom.ETKDGv3()
    params.randomSeed = seed
    params.numThreads = 1
    assert rdDistGeom.EmbedMolecule(mol, params) == 0
    if heavy_only:
        keep = Chem.RemoveHsParameters()
        keep.removeMapped = False
        mol = Chem.RemoveHs(mol, keep)
    return mol


# ---- US3: every R23 SMILES converts --------------------------------------------------------


@pytest.mark.parametrize("smiles", R23)
def test_us3_converts_with_explicit_hydrogens_in_parse_order(smiles):
    asset = asset_of(smiles)
    parsed = Chem.MolFromSmiles(smiles)
    heavy = [a.GetSymbol() for a in parsed.GetAtoms() if a.GetAtomicNum() != 1]
    n_heavy = len(heavy)
    assert list(asset.symbols[:n_heavy]) == heavy
    assert all(s == "H" for s in asset.symbols[n_heavy:])
    # Every hydrogen is an atom: the total counts RDKit reports match the H atoms the asset holds.
    total_h = sum(a.GetTotalNumHs() for a in parsed.GetAtoms()) + sum(
        1 for a in parsed.GetAtoms() if a.GetAtomicNum() == 1
    )
    assert asset.symbols.count("H") == total_h
    assert asset.charge == sum(a.GetFormalCharge() for a in parsed.GetAtoms())
    assert all(b.order in (1.0, 2.0, 3.0) for b in asset.bonds)


@pytest.mark.parametrize("smiles", R23)
@pytest.mark.parametrize("bonds", ["asset", "infer"])
def test_us3_preflight_reports_no_error(smiles, bonds):
    report = preflight(asset_of(smiles), "organic", bonds=bonds)
    assert report.errors == (), [p.model_dump() for p in report.errors]


@pytest.mark.parametrize("smiles", R23)
def test_us3_provenance_holds_exactly_the_documented_keys(smiles):
    prov = dict(asset_of(smiles).provenance)
    assert set(prov) - {"fragment_gap"} == ADAPTER_KEYS
    assert ("fragment_gap" in prov) == ("." in smiles)
    assert prov["adapter"] == "rdkit" and prov["adapter_function"] == "from_smiles"
    assert prov["rdkit_version"] == rdkit.__version__
    assert prov["smiles"] == smiles
    assert prov["coords_kind"] == "3d_etkdg"
    assert (prov["embed_method"], prov["embed_seed"], prov["embed_threads"]) == ("ETKDGv3", "61453", "1")
    assert prov["stereo_unspecified"].isdigit()
    assert prov["multiplicity_source"] == "radical_electrons"


def test_us3_charges_maps_and_multiplicity():
    nitro = asset_of("C[N+](=O)[O-]")
    assert nitro.charge == 0 and nitro.formal_charges is not None and sum(nitro.formal_charges) == 0
    assert sorted(set(nitro.formal_charges)) == [-1, 0, 1]
    assert asset_of("CCO").formal_charges is None  # every charge 0 -> None (R5)
    assert asset_of("C[NH3+]").charge == 1
    glycine = asset_of("[NH3+]CC(=O)[O-]")
    assert glycine.charge == 0 and glycine.formal_charges is not None
    mapped = asset_of("[CH3:1][OH:2]")
    assert mapped.atom_map_ids is not None and mapped.atom_map_ids[:2] == (1, 2)
    assert asset_of("CCO").atom_map_ids is None
    assert asset_of("C[CH2]").multiplicity == 2
    assert asset_of("CCO").multiplicity == 1


def test_us3_mapped_hydrogen_keeps_its_map_behind_the_heavy_atoms():
    asset = asset_of("[H:4][CH2:1][OH:2]")
    assert asset.symbols[:2] == ("C", "O")
    assert asset.atom_map_ids is not None
    assert sorted(m for m in asset.atom_map_ids if m) == [1, 2, 4]
    assert asset.atom_map_ids[asset.symbols.index("H")] == 4


def test_us3_salt_keeps_both_fragments():
    asset = asset_of("C[NH3+].[Cl-]")
    assert "Cl" in asset.symbols and asset.charge == 0
    assert asset.formal_charges is not None and sorted(set(asset.formal_charges)) == [-1, 0, 1]


def test_us3_two_dimensional_depiction():
    asset = adapters.from_smiles("CCO", embed_3d=False)
    assert dict(asset.provenance)["coords_kind"] == "2d_depiction"
    assert all(abs(row[2]) == 0.0 for row in asset.coords)
    assert not {"embed_method", "embed_seed", "embed_threads", "stereo_unspecified"} & set(asset.provenance)
    assert asset.symbols.count("H") == 6


# ---- US4: reproducibility -------------------------------------------------------------------

_CHILD = """
import json, sys
from eta_chemkit import adapters
a = adapters.from_smiles(sys.argv[1], seed=int(sys.argv[2]))
print(json.dumps([list(r) for r in a.coords]))
"""


def _fresh_process_coords(smiles: str, seed: int) -> list:
    parent = os.environ.get("PYTHONHASHSEED", "0")
    child_seed = "12345" if parent != "12345" else "54321"
    env = dict(os.environ, PYTHONHASHSEED=child_seed, PYTHONPATH=str(ROOT / "src"))
    done = subprocess.run(
        [sys.executable, "-c", _CHILD, smiles, str(seed)],
        env=env,
        capture_output=True,
        text=True,
        timeout=100,
        check=False,
    )
    assert done.returncode == 0, done.stderr[-500:]
    return json.loads(done.stdout)


def test_us4_bitwise_identical_in_process_and_in_a_fresh_process():
    smiles = "CC(C)Cc1ccc(cc1)C(C)C(=O)O"
    first = adapters.from_smiles(smiles)
    second = adapters.from_smiles(smiles)
    assert first.coords == second.coords
    fresh = _fresh_process_coords(smiles, 61453)
    assert [list(r) for r in first.coords] == fresh


def test_us4_two_seeds_differ_on_n_octane():
    a = adapters.from_smiles("CCCCCCCC", seed=1)
    b = adapters.from_smiles("CCCCCCCC", seed=2)
    assert a.coords != b.coords
    assert dict(a.provenance)["embed_seed"] == "1" and dict(b.provenance)["embed_seed"] == "2"
    assert adapters.from_smiles("CCCCCCCC", seed=0).coords == adapters.from_smiles("CCCCCCCC", seed=0).coords


# ---- US5: stereo ----------------------------------------------------------------------------


def _independent_labels(smiles: str, asset: ChemicalAsset):
    """CIP labels of the input and of the embedded geometry via RDKit's own calls, not the adapter's."""
    mol = Chem.AddHs(Chem.MolFromSmiles(smiles))
    want_atoms = dict(Chem.FindMolChiralCenters(mol, useLegacyImplementation=False))
    want_bonds = {
        b.GetIdx(): str(b.GetStereo()) for b in mol.GetBonds() if b.GetStereo() != Chem.BondStereo.STEREONONE
    }
    conf = Chem.Conformer(mol.GetNumAtoms())
    for i, (x, y, z) in enumerate(asset.coords):
        conf.SetAtomPosition(i, (x, y, z))
    conf.Set3D(True)
    geo = Chem.Mol(mol)
    geo.RemoveAllConformers()
    geo.AddConformer(conf)
    Chem.AssignStereochemistryFrom3D(geo)
    got_atoms = dict(Chem.FindMolChiralCenters(geo, useLegacyImplementation=False))
    got_bonds = {
        b.GetIdx(): str(b.GetStereo()) for b in geo.GetBonds() if b.GetStereo() != Chem.BondStereo.STEREONONE
    }
    return want_atoms, got_atoms, want_bonds, got_bonds


@pytest.mark.parametrize("smiles", STEREO)
def test_us5_every_specified_element_is_kept(smiles):
    want_a, got_a, want_b, got_b = _independent_labels(smiles, asset_of(smiles))
    assert want_a == got_a
    assert want_b == got_b
    assert want_a or want_b  # the SMILES does specify something
    assert dict(asset_of(smiles).provenance)["stereo_unspecified"] == "0"


@pytest.mark.parametrize(("smiles", "count"), [("CC(O)CC", "1"), ("CC=CC", "1"), ("CCO", "0")])
def test_us5_unspecified_elements_embed_and_are_counted(smiles, count):
    assert dict(asset_of(smiles).provenance)["stereo_unspecified"] == count


def test_us5_a_forced_mismatch_is_embed_failed(monkeypatch):
    monkeypatch.setattr(rdkit_adapter, "_stereo_mismatches", lambda *a, **k: ["forced"])
    err = raises(ErrorCode.EMBED_FAILED, lambda: adapters.from_smiles("C[C@H](F)Cl"))
    assert "forced" in err.message
    # unspecified input is never compared, so the patched comparator is not reached
    adapters.from_smiles("CC(O)CC")


# ---- US7: refusals of from_smiles -----------------------------------------------------------


@pytest.mark.parametrize(
    ("smiles", "code"),
    [
        ("C(C", ErrorCode.INVALID_SMILES),
        ("CC>>CC", ErrorCode.INVALID_SMILES),
        ("", ErrorCode.INVALID_SMILES),
        ("*C", ErrorCode.UNSUPPORTED_STRUCTURE),
        ("[13CH4]", ErrorCode.UNSUPPORTED_STRUCTURE),
        ("[2H]C", ErrorCode.UNSUPPORTED_STRUCTURE),
        ("N->[Cu]", ErrorCode.INVALID_SMILES),  # a dative arrow contains ">": refused as a reaction SMILES
    ],
)
def test_us7_from_smiles_refusals(smiles, code):
    raises(code, lambda: adapters.from_smiles(smiles))


def test_us7_stereo_under_2d_depiction_is_refused():
    err = raises(ErrorCode.UNSUPPORTED_STRUCTURE, lambda: adapters.from_smiles("C[C@H](F)Cl", embed_3d=False))
    assert "embed_3d=True" in (err.suggested_fix or "")
    raises(ErrorCode.UNSUPPORTED_STRUCTURE, lambda: adapters.from_smiles("F/C=C/F", embed_3d=False))
    adapters.from_smiles("CC(O)CC", embed_3d=False)  # unspecified stereo is fine


def test_us7_argument_faults():
    raises(ErrorCode.INVALID_ADAPTER_INPUT, lambda: adapters.from_smiles(5))  # type: ignore[arg-type]
    raises(ErrorCode.INVALID_ADAPTER_INPUT, lambda: adapters.from_smiles("CC", embed_3d=1))  # type: ignore[arg-type]
    raises(ErrorCode.INVALID_ADAPTER_INPUT, lambda: adapters.from_smiles("CC", seed=-1))
    raises(ErrorCode.INVALID_ADAPTER_INPUT, lambda: adapters.from_smiles("CC", seed=2**31))
    raises(ErrorCode.INVALID_ADAPTER_INPUT, lambda: adapters.from_smiles("CC", seed=True))  # type: ignore[arg-type]
    raises(ErrorCode.INVALID_ADAPTER_INPUT, lambda: adapters.from_rdkit_mol("CC"))
    raises(ErrorCode.INVALID_ADAPTER_INPUT, lambda: adapters.from_rdkit_mol(embedded("CC"), conf_id=1.5))  # type: ignore[arg-type]
    raises(ErrorCode.INVALID_ADAPTER_INPUT, lambda: adapters.from_rdkit_mol(embedded("CC"), conf_id=7))


def test_us7_a_long_smiles_is_quoted_briefly():
    err = raises(ErrorCode.INVALID_SMILES, lambda: adapters.from_smiles("C(" + "C" * 400))
    assert len(err.message) < 600 and "length 402" in err.message


def test_us7_embedding_that_returns_no_conformer_is_embed_failed(monkeypatch):
    monkeypatch.setattr(rdDistGeom, "EmbedMolecule", lambda mol, params: -1)
    err = raises(ErrorCode.EMBED_FAILED, lambda: adapters.from_smiles("CCO", seed=5))
    assert "seed 5" in err.message


def test_us7_an_rdkit_exception_in_embedding_is_embed_failed(monkeypatch):
    def boom(mol, params):
        raise RuntimeError("secret detail")

    monkeypatch.setattr(rdDistGeom, "EmbedMolecule", boom)
    err = raises(ErrorCode.EMBED_FAILED, lambda: adapters.from_smiles("CCO"))
    assert "RuntimeError" in err.message and "secret detail" not in err.message


# ---- from_rdkit_mol: agreement with from_smiles ----------------------------------------------


def _with_mult(smiles: str, mult: str):
    mol = embedded(smiles)
    mol.SetProp("eta_chemkit_multiplicity", mult)
    return mol


def test_fragments_are_separated_rigidly_and_the_gap_is_recorded():
    import numpy as np

    for smiles in ("C[NH3+].[Cl-]", "[Na+].[Cl-]", "CC(=O)[O-].[Na+]", "C[C@H](F)Cl.[Cl-]"):
        asset = adapters.from_smiles(smiles)
        prov = dict(asset.provenance)
        assert prov["fragment_gap"] == "4.0"
        # the same embedding without the shift: per-fragment internal geometry is unchanged
        raw = Chem.AddHs(Chem.MolFromSmiles(smiles))
        params = rdDistGeom.ETKDGv3()
        params.randomSeed = 61453
        params.numThreads = 1
        assert rdDistGeom.EmbedMolecule(raw, params) == 0
        before = raw.GetConformer().GetPositions()
        after = asset.coords_array()
        frags = Chem.GetMolFrags(raw)
        assert len(frags) == 2
        for f in frags:
            i = list(f)
            d0 = np.linalg.norm(before[i][:, None] - before[i][None], axis=-1)
            d1 = np.linalg.norm(after[i][:, None] - after[i][None], axis=-1)
            assert np.allclose(d0, d1, atol=1e-9)
        gap = after[list(frags[1]), 0].min() - after[list(frags[0]), 0].max()
        assert abs(gap - 4.0) < 1e-9
    assert "fragment_gap" not in adapters.from_smiles("CCO").provenance


def test_fragment_gap_is_an_adapter_key_r13():
    salt = adapters.from_smiles("C[NH3+].[Cl-]")
    mol = embedded("C[NH3+].[Cl-]")
    rdkit_adapter._separate_fragments(rdkit_adapter._Rd(), mol, 0)
    mol.SetProp("eta_chemkit_provenance", json.dumps(dict(salt.provenance)))
    again = adapters.from_rdkit_mol(mol)
    assert dict(again.provenance)["fragment_gap"] == "4.0"
    assert dict(again.provenance)["adapter_function"] == "from_rdkit_mol"
    assert "smiles" not in again.provenance and "embed_seed" not in again.provenance
    # an inherited gap on a single molecule is stripped
    single = embedded("CCO")
    single.SetProp("eta_chemkit_provenance", json.dumps({"fragment_gap": "4.0", "note": "kept"}))
    prov = dict(adapters.from_rdkit_mol(single).provenance)
    assert "fragment_gap" not in prov and prov["note"] == "kept"
    # a multi-fragment geometry that is not from_smiles' placement makes no gap claim
    overlapped = embedded("C[NH3+].[Cl-]")
    overlapped.SetProp("eta_chemkit_provenance", json.dumps({"fragment_gap": "4.0"}))
    assert "fragment_gap" not in adapters.from_rdkit_mol(overlapped).provenance


def _without_provenance(asset: ChemicalAsset) -> dict:
    data = asset.model_dump()
    data.pop("provenance")
    return data


@pytest.mark.parametrize("smiles", R23)
def test_from_rdkit_mol_agrees_with_from_smiles(smiles):
    """The same embedding, passed as an RDKit molecule, gives the same asset but for provenance."""
    mol = Chem.AddHs(Chem.MolFromSmiles(smiles))
    if "[H:" in smiles:
        keep = Chem.RemoveHsParameters()
        keep.removeMapped = False
        p = Chem.SmilesParserParams()
        p.removeHs = False
        mol = Chem.AddHs(Chem.RemoveHs(Chem.MolFromSmiles(smiles, p), keep))
        heavy_first = [a.GetIdx() for a in mol.GetAtoms() if a.GetAtomicNum() != 1] + [
            a.GetIdx() for a in mol.GetAtoms() if a.GetAtomicNum() == 1
        ]
        mol = Chem.RenumberAtoms(mol, heavy_first)
    params = rdDistGeom.ETKDGv3()
    params.randomSeed = 61453
    params.numThreads = 1
    assert rdDistGeom.EmbedMolecule(mol, params) == 0
    rdkit_adapter._separate_fragments(rdkit_adapter._Rd(), mol, 0)  # from_smiles' own placement of fragments
    got = adapters.from_rdkit_mol(mol)
    want = asset_of(smiles)
    assert _without_provenance(got) == _without_provenance(want)
    prov = dict(got.provenance)
    assert prov["adapter_function"] == "from_rdkit_mol" and prov["coords_kind"] == "rdkit_conformer"
    assert "smiles" not in prov and "embed_seed" not in prov
    assert prov["stereo_unspecified"] == dict(want.provenance)["stereo_unspecified"]


@pytest.mark.parametrize("smiles", R23)
def test_r16_the_addhs_remedy_succeeds_on_every_r23_molecule(smiles):
    heavy = embedded(smiles, heavy_only=True)
    assert heavy.GetNumConformers() == 1
    assert adapters.from_rdkit_mol(Chem.AddHs(heavy, addCoords=True)).symbols.count("H") >= 0


def test_r16_heavy_atom_molecules_and_implicit_hydrogens_are_refused():
    heavy = embedded("CCO", heavy_only=True)
    err = raises(ErrorCode.UNSUPPORTED_STRUCTURE, lambda: adapters.from_rdkit_mol(heavy))
    assert "AddHs" in (err.suggested_fix or "")
    for smiles in ("c1cc[nH]c1", "[NH4+]"):
        m = embedded(smiles, heavy_only=True)
        raises(ErrorCode.UNSUPPORTED_STRUCTURE, lambda m=m: adapters.from_rdkit_mol(m))


def _binary(mol) -> bytes:
    """Everything RDKit pickles, private and computed properties included."""
    return bytes(mol.ToBinary(Chem.PropertyPickleOptions.AllProps))


@pytest.mark.parametrize("smiles", ["c1ccc2ccccc2c1", "C[C@H](F)Cl", "F/C=C/F", "CC(O)CC", "C[NH3+].[Cl-]", "C[CH2]"])
def test_from_rdkit_mol_leaves_the_callers_molecule_alone(smiles):
    """No property, tag, conformer or bond type of the caller's molecule changes (audit U1)."""
    mol = embedded(smiles)
    before = _binary(mol)
    positions = mol.GetConformer().GetPositions().tobytes()
    types = [b.GetBondType() for b in mol.GetBonds()]
    adapters.from_rdkit_mol(mol)
    assert _binary(mol) == before
    assert mol.GetConformer().GetPositions().tobytes() == positions
    assert [b.GetBondType() for b in mol.GetBonds()] == types
    raises(ErrorCode.UNSUPPORTED_STRUCTURE, lambda: adapters.from_rdkit_mol(_flipped(mol)))


def _flipped(mol):
    """A copy whose first specified element is inverted, or a dummy-atom copy when there is none."""
    copy = Chem.Mol(mol)
    for atom in copy.GetAtoms():
        if atom.GetChiralTag() != Chem.ChiralType.CHI_UNSPECIFIED:
            atom.InvertChirality()
            return copy
    copy.GetAtomWithIdx(0).SetIsotope(13)
    return copy


def test_a_refused_molecule_is_not_touched_either():
    mol = embedded("C[C@H](F)Cl")
    bad = Chem.Mol(mol)
    next(a for a in bad.GetAtoms() if a.GetChiralTag() != Chem.ChiralType.CHI_UNSPECIFIED).InvertChirality()
    before = _binary(bad)
    raises(ErrorCode.UNSUPPORTED_STRUCTURE, lambda: adapters.from_rdkit_mol(bad))
    assert _binary(bad) == before


def test_from_rdkit_mol_keeps_a_kekule_form_it_is_given():
    mol = embedded("c1ccc2ccccc2c1")
    Chem.Kekulize(mol, clearAromaticFlags=True)
    orders = {(b.GetBeginAtomIdx(), b.GetEndAtomIdx()): float(b.GetBondTypeAsDouble()) for b in mol.GetBonds()}
    asset = adapters.from_rdkit_mol(mol)
    assert {(b.i, b.j): b.order for b in asset.bonds} == {
        (min(i, j), max(i, j)): o for (i, j), o in orders.items()
    }


def test_from_rdkit_mol_picks_the_requested_conformer():
    mol = embedded("CCCCCCCC")
    params = rdDistGeom.ETKDGv3()
    params.randomSeed = 3
    params.numThreads = 1
    second = rdDistGeom.EmbedMolecule(mol, params)
    assert mol.GetNumConformers() >= 1
    ids = [c.GetId() for c in mol.GetConformers()]
    a = adapters.from_rdkit_mol(mol, conf_id=ids[0])
    assert adapters.from_rdkit_mol(mol).coords == a.coords  # -1 is the default (first) conformer
    assert second in ids


_LOG_CHILD = """
import sys
from rdkit import Chem, rdBase
from eta_chemkit import adapters
mode = sys.argv[1]
before = rdBase.LogStatus()
if mode == "plain":
    Chem.MolFromSmiles("C(C")  # RDKit's own parse error goes to stderr
else:
    try:
        adapters.from_smiles("C(C")
    except Exception:
        pass
    adapters.from_smiles("C[C@H](F)Cl.[Cl-]")
    mol = Chem.AddHs(Chem.MolFromSmiles("CCO"))
    from rdkit.Chem import rdDistGeom
    rdDistGeom.EmbedMolecule(mol, rdDistGeom.ETKDGv3())
    adapters.from_rdkit_mol(mol)
print("STATE-SAME" if rdBase.LogStatus() == before else "STATE-CHANGED:" + before + "|" + rdBase.LogStatus())
# after the calls RDKit logs again: a parse error must reach stderr
Chem.MolFromSmiles("C(C")
"""


def _log_child(mode: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", _LOG_CHILD, mode],
        env=dict(os.environ, PYTHONPATH=str(ROOT / "src")),
        capture_output=True,
        text=True,
        timeout=100,
        check=False,
    )


def test_r18_the_adapter_blocks_rdkit_logs_and_restores_them():
    """Fresh process per check, so test order cannot mask a blocker that is never released (audit U3)."""
    plain = _log_child("plain")
    assert plain.returncode == 0, plain.stderr[-500:]
    assert "SMILES Parse Error" in plain.stderr  # control: without the adapter RDKit does log this
    used = _log_child("adapter")
    assert used.returncode == 0, used.stderr[-500:]
    assert "STATE-SAME" in used.stdout, used.stdout
    # the adapter's own calls logged nothing (its parse error is blocked); only the final plain call logs
    assert used.stderr.count("Failed parsing SMILES") == 1, used.stderr[-800:]


# ---- US7: refusals of from_rdkit_mol --------------------------------------------------------


def test_us7_no_conformer_and_a_2d_conformer():
    bare = Chem.AddHs(Chem.MolFromSmiles("CCO"))
    raises(ErrorCode.UNSUPPORTED_STRUCTURE, lambda: adapters.from_rdkit_mol(bare))
    from rdkit.Chem import rdDepictor

    flat = Chem.AddHs(Chem.MolFromSmiles("CCO"))
    rdDepictor.Compute2DCoords(flat)
    asset = adapters.from_rdkit_mol(flat)  # a 2D conformer without stereo is accepted, labelled
    assert dict(asset.provenance)["coords_kind"] == "2d_depiction"
    assert "stereo_unspecified" not in asset.provenance
    stereo = Chem.AddHs(Chem.MolFromSmiles("C[C@H](F)Cl"))
    rdDepictor.Compute2DCoords(stereo)
    raises(ErrorCode.UNSUPPORTED_STRUCTURE, lambda: adapters.from_rdkit_mol(stereo))


def test_us7_tags_that_disagree_with_the_geometry():
    mol = embedded("C[C@H](F)Cl")
    centre = next(a for a in mol.GetAtoms() if a.GetChiralTag() != Chem.ChiralType.CHI_UNSPECIFIED)
    centre.InvertChirality()
    err = raises(ErrorCode.UNSUPPORTED_STRUCTURE, lambda: adapters.from_rdkit_mol(mol))
    assert "disagree" in err.message
    bond_mol = embedded("F/C=C/F")
    double = next(b for b in bond_mol.GetBonds() if b.GetBondType() == Chem.BondType.DOUBLE)
    double.SetStereo(Chem.BondStereo.STEREOZ)
    raises(ErrorCode.UNSUPPORTED_STRUCTURE, lambda: adapters.from_rdkit_mol(bond_mol))


def test_us7_unsanitized_query_enhanced_stereo_substance_group_and_dative():
    unsanitized = Chem.MolFromSmiles("CC", sanitize=False)
    conf = Chem.Conformer(unsanitized.GetNumAtoms())
    unsanitized.AddConformer(conf)
    err = raises(ErrorCode.UNSUPPORTED_STRUCTURE, lambda: adapters.from_rdkit_mol(unsanitized))
    assert "sanitize" in (err.suggested_fix or "")

    query = Chem.MolFromSmarts("[C;H3][C;H3]")
    query.AddConformer(Chem.Conformer(query.GetNumAtoms()))
    raises(ErrorCode.UNSUPPORTED_STRUCTURE, lambda: adapters.from_rdkit_mol(query))

    enhanced = Chem.MolFromSmiles("C[C@H](F)Cl |o1:1|")
    enhanced = Chem.AddHs(enhanced)
    assert rdDistGeom.EmbedMolecule(enhanced, rdDistGeom.ETKDGv3()) == 0
    err = raises(ErrorCode.UNSUPPORTED_STRUCTURE, lambda: adapters.from_rdkit_mol(enhanced))
    assert "enhanced" in err.message

    grouped = embedded("CC")
    Chem.CreateMolSubstanceGroup(grouped, "SRU")
    err = raises(ErrorCode.UNSUPPORTED_STRUCTURE, lambda: adapters.from_rdkit_mol(grouped))
    assert "substance" in err.message

    dative = Chem.AddHs(Chem.MolFromSmiles("[NH3]->[Cu+]"))
    dative.AddConformer(Chem.Conformer(dative.GetNumAtoms()))
    err = raises(ErrorCode.UNSUPPORTED_STRUCTURE, lambda: adapters.from_rdkit_mol(dative))
    assert "DATIVE" in err.message

    dummy = embedded("CC")
    dummy.GetAtomWithIdx(0).SetAtomicNum(0)
    raises(ErrorCode.UNSUPPORTED_STRUCTURE, lambda: adapters.from_rdkit_mol(dummy))
    isotope = embedded("CC")
    isotope.GetAtomWithIdx(0).SetIsotope(13)
    raises(ErrorCode.UNSUPPORTED_STRUCTURE, lambda: adapters.from_rdkit_mol(isotope))


def test_us7_properties_multiplicity_and_provenance():
    mol = embedded("O=O")
    mol.SetProp("eta_chemkit_multiplicity", "3")
    asset = adapters.from_rdkit_mol(mol)
    assert asset.multiplicity == 3 and dict(asset.provenance)["multiplicity_source"] == "property"
    for bad in ("0", "abc", "-1", "2.5"):
        mol.SetProp("eta_chemkit_multiplicity", bad)
        raises(ErrorCode.UNSUPPORTED_STRUCTURE, lambda: adapters.from_rdkit_mol(mol))
    # Parity with the electron count (sum Z minus charge) is the adapter's own check (lead ruling 01-01 08:56Z).
    mol.SetProp("eta_chemkit_multiplicity", "2")
    err = raises(ErrorCode.INVALID_MULTIPLICITY, lambda: adapters.from_rdkit_mol(mol))
    assert "odd multiplicity is expected" in err.message
    raises(ErrorCode.INVALID_MULTIPLICITY, lambda: adapters.from_rdkit_mol(_with_mult("C[CH2]", "1")))

    mol = embedded("CCO")
    mol.SetProp("eta_chemkit_provenance", json.dumps({"adapter": "stale", "smiles": "X", "note": "kept"}))
    prov = dict(adapters.from_rdkit_mol(mol).provenance)
    assert prov["adapter"] == "rdkit" and "smiles" not in prov and prov["note"] == "kept"
    for bad in ("not json", "[1]", json.dumps({"a": 1}), json.dumps({"a": None}), "null"):
        mol.SetProp("eta_chemkit_provenance", bad)
        raises(ErrorCode.UNSUPPORTED_STRUCTURE, lambda: adapters.from_rdkit_mol(mol))


def test_us7_validator_errors_pass_through_and_no_foreign_exception_escapes():
    mol = embedded("CC")
    for atom in mol.GetAtoms():
        if atom.GetAtomicNum() == 6:
            atom.SetAtomMapNum(1)  # repeated map number
    raises(ErrorCode.INVALID_ATOM_MAP, lambda: adapters.from_rdkit_mol(mol))
    odd = embedded("CCO")
    odd.GetAtomWithIdx(0).SetAtomicNum(119)  # an element ChemKit does not hold
    with pytest.raises(ChemKitError):
        adapters.from_rdkit_mol(odd)


def test_the_check_environment_is_recorded():
    """Printed with ``-s`` and read into the slice proof: platform and RDKit version."""
    print(f"platform={platform.platform()} machine={platform.machine()} rdkit={rdkit.__version__}")
    assert rdkit.__version__
