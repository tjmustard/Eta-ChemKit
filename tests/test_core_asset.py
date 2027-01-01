"""Core asset tests. Sections: slice 02 primitives; 03 asset; 04 IndexPermutation; 05 XYZ."""

from __future__ import annotations

import copy
import json
import math
import pickle
import subprocess
import sys
import time
from collections.abc import Mapping
from types import MappingProxyType

import numpy as np
import pydantic
import pytest
from pydantic import ValidationError

from eta_chemkit.core.asset import Bond, ChemicalAsset
from eta_chemkit.core.elements import (
    SYMBOLS,
    normalise_symbol,
    symbol_to_z,
    z_to_symbol,
)
from eta_chemkit.core.errors import ERROR_CODES, ChemKitError, ErrorCode, ErrorPayload
from eta_chemkit.core.frozen import FrozenMap, FrozenModel
from eta_chemkit.core.io_xyz import read_xyz, read_xyz_trajectory, write_xyz
from eta_chemkit.core.permutations import IndexPermutation

# ---- FrozenMap -------------------------------------------------------------------------


def test_frozenmap_is_immutable():
    m = FrozenMap({"a": "1"})
    with pytest.raises(TypeError):
        m["b"] = "2"  # type: ignore[index]
    with pytest.raises(TypeError):
        del m["a"]  # type: ignore[attr-defined]
    with pytest.raises(TypeError):
        m._data = {}  # type: ignore[misc]


def test_frozenmap_copies_input():
    src = {"a": "1"}
    m = FrozenMap(src)
    src["a"] = "changed"
    src["b"] = "2"
    assert dict(m) == {"a": "1"}


def test_frozenmap_equals_any_mapping():
    m = FrozenMap({"a": 1, "b": 2})
    assert m == {"a": 1, "b": 2}
    assert m == MappingProxyType({"a": 1, "b": 2})
    assert m == FrozenMap({"b": 2, "a": 1})
    assert m != {"a": 1}
    assert m != [("a", 1)]
    assert isinstance(m, Mapping)


def test_frozenmap_hash_and_set_membership():
    a = FrozenMap({"b": 2, "a": 1})
    b = FrozenMap({"a": 1, "b": 2})
    assert hash(a) == hash(b) == hash(tuple(sorted({"a": 1, "b": 2}.items())))
    assert len({a, b}) == 1


def test_frozenmap_pickle_and_deepcopy():
    m = FrozenMap({"a": "1"})
    assert pickle.loads(pickle.dumps(m)) == m
    assert isinstance(pickle.loads(pickle.dumps(m)), FrozenMap)
    assert copy.deepcopy(m) == m
    assert copy.copy(m) == m
    assert "FrozenMap" in repr(m)


class _Holder(FrozenModel):
    data: FrozenMap[str, str] = FrozenMap()
    n: int = 0


def test_frozenmap_in_pydantic_validates_from_any_mapping_and_serialises_as_dict():
    h = _Holder(data=MappingProxyType({"k": "v"}))
    assert isinstance(h.data, FrozenMap)
    assert h.data == {"k": "v"}
    assert h.model_dump() == {"data": {"k": "v"}, "n": 0}
    assert type(h.model_dump()["data"]) is dict
    assert json.loads(h.model_dump_json()) == {"data": {"k": "v"}, "n": 0}
    with pytest.raises(ValidationError):
        _Holder(data={"k": 1})  # strict value type
    with pytest.raises(ValidationError):
        _Holder(data=["k"])


def test_frozenmodel_holding_frozenmap_has_value_semantics():
    h = _Holder(data={"k": "v"}, n=1)
    twin = _Holder(data={"k": "v"}, n=1)
    assert pickle.loads(pickle.dumps(h)) == h
    assert copy.deepcopy(h) == h
    assert hash(h) == hash(twin)
    assert len({h, twin}) == 1
    with pytest.raises(ValidationError):
        h.n = 2  # type: ignore[misc]


# ---- FrozenModel overrides -------------------------------------------------------------


class _Checked(FrozenModel):
    x: int


def test_model_copy_update_revalidates():
    m = _Checked(x=1)
    assert m.model_copy(update={"x": 2}) == _Checked(x=2)
    with pytest.raises(ValidationError):
        m.model_copy(update={"x": "bad"})
    with pytest.raises(ValidationError):
        m.model_copy(update={"nope": 1})
    assert m.model_copy() == m


def test_model_construct_validates():
    # Override held: model_construct validates (R7), no fallback taken.
    assert _Checked.model_construct(x=3) == _Checked(x=3)
    with pytest.raises(ValidationError):
        _Checked.model_construct(x="bad")


def test_frozenmodel_config_forbids_extra_and_is_strict():
    with pytest.raises(ValidationError):
        _Checked(x=1, y=2)  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        _Checked(x="1")  # strict
    with pytest.raises(ValidationError):
        _Checked(x=True)  # strict: bool is not an int


# ---- errors ----------------------------------------------------------------------------

_EXPECTED_CODES = sorted(
    [
        "EMPTY_ASSET",
        "INVALID_ATOM_MAP",
        "INVALID_BOND",
        "INVALID_CHARGE",
        "INVALID_ELEMENT",
        "INVALID_MULTIPLICITY",
        "INVALID_PERMUTATION",
        "IO_ERROR",
        "LENGTH_MISMATCH",
        "MISSING_OPTIONAL_BACKEND",
        "NON_FINITE_COORDINATE",
        "SCF_FAILED",
        "SYMBOL_NUMBER_MISMATCH",
        "TIMEOUT",
        "XYZ_PARSE_ERROR",
        "XYZ_WRITE_ERROR",
        "INVALID_ATOM_INDEX",
        "INVALID_GEOMETRY_INPUT",
        "DEGENERATE_GEOMETRY",
        "MISSING_ELEMENT_DATA",
        "CORE_MISMATCH",
        "INVALID_ELEMENT_DATA",
        "INVALID_ZMATRIX",
        "NO_CUTTABLE_BOND",
        "INVALID_SCAN_DEFINITION",
        "RING_CLOSURE_STRAIN",
        "CUT_BOND_FALLBACK",
        "ISOLATED_ATOM",
        "INVALID_VALIDATION_INPUT",
        "NUCLEAR_CLASH",
        "CHARGE_MULTIPLICITY_MISMATCH",
        "REPORT_TRUNCATED",
        "VALENCE_EXCEEDED",
        "VDW_CLASH",
        "METAL_IN_ORGANIC_PROFILE",
        "COORDINATION_IMPLAUSIBLE",
        "ACTIVE_BOND_OUT_OF_RANGE",
        "ATOMS_RELABELED",
        "BOND_BROKEN",
        "BOND_FORMED",
        "BOND_ORDER_CHANGED",
        "TOPOLOGY_CHANGED",
        "COMPOSITION_CHANGED",
        "CHARGE_STATE_CHANGED",
        "FRAGMENT_COUNT_CHANGED",
        "STEREO_INVERTED",
        "TOPOLOGY_SEARCH_LIMIT",
        "MAX_STEPS",
        "RUNTIME_ERROR",
        "ENGINE_OUTPUT_UNPARSEABLE",
        "INVALID_RUNNER_INPUT",
        "INVALID_RECORD",
        "INVALID_ADAPTER_INPUT",
        "INVALID_SMILES",
        "EMBED_FAILED",
        "UNSUPPORTED_STRUCTURE",
    ]
)


def test_error_code_list_is_pinned_and_value_equals_name():
    assert len(ErrorCode) == 56
    assert sorted(m.value for m in ErrorCode) == _EXPECTED_CODES
    assert ERROR_CODES == frozenset(_EXPECTED_CODES)
    for member in ErrorCode:
        assert member.value == member.name


def test_error_payload_registry_and_extra_keys():
    p = ErrorPayload(error_code=ErrorCode.INVALID_ELEMENT, message="m")
    assert p.error_code == "INVALID_ELEMENT"
    assert ErrorPayload(error_code="TIMEOUT", message="m").error_code == "TIMEOUT"
    with pytest.raises(ValidationError):
        ErrorPayload(error_code="NOPE", message="m")
    with pytest.raises(ValidationError):
        ErrorPayload(error_code="TIMEOUT", message="m", mesage="typo")  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        ErrorPayload(error_code="TIMEOUT", message="m", severity="FATAL")  # type: ignore[arg-type]


def test_error_payload_json_has_all_seven_fields_and_value_semantics():
    p = ErrorPayload(
        error_code="EMPTY_ASSET", message="m", offending_atom_indices=(1, 2)
    )
    dumped = json.loads(p.model_dump_json())
    assert set(dumped) == {
        "error_code",
        "severity",
        "message",
        "offending_atom_indices",
        "measured_value",
        "expected_range",
        "suggested_fix",
    }
    assert pickle.loads(pickle.dumps(p)) == p
    assert copy.deepcopy(p) == p
    assert len({p, copy.deepcopy(p)}) == 1


def test_chemkit_error_forms_and_str():
    payload = ErrorPayload(error_code="INVALID_ELEMENT", message="bad Xx")
    e1 = ChemKitError(payload)
    e2 = ChemKitError(error_code=ErrorCode.INVALID_ELEMENT, message="bad Xx")
    assert e1.args == (payload,)
    assert e2.payload == payload
    assert str(e1) == "[INVALID_ELEMENT] bad Xx"
    assert str(e1).startswith("[INVALID_ELEMENT]")
    assert issubclass(ChemKitError, Exception)
    assert issubclass(ChemKitError, ValueError) is False
    assert issubclass(ChemKitError, AssertionError) is False
    with pytest.raises(TypeError):
        ChemKitError(payload, message="x")


def test_chemkit_error_pickle_round_trip():
    err = ChemKitError(
        error_code="INVALID_ELEMENT", message="bad Xx", measured_value=1.5
    )
    back = pickle.loads(pickle.dumps(err))
    assert back.payload == err.payload
    assert str(back).startswith("[INVALID_ELEMENT]")


# ---- elements --------------------------------------------------------------------------


def test_element_table_and_spot_checks():
    assert len(SYMBOLS) == 118
    assert len(set(SYMBOLS)) == 118
    assert [symbol_to_z(s) for s in ("H", "C", "Cl", "Og")] == [1, 6, 17, 118]
    assert [z_to_symbol(z) for z in (1, 6, 17, 118)] == ["H", "C", "Cl", "Og"]
    assert [z_to_symbol(z) for z in (113, 115, 117, 118)] == ["Nh", "Mc", "Ts", "Og"]
    for z in range(1, 119):
        assert symbol_to_z(z_to_symbol(z)) == z


def test_normalise_symbol():
    assert normalise_symbol("CL") == "Cl"
    assert normalise_symbol("cl") == "Cl"
    assert normalise_symbol("6") == "C"
    assert normalise_symbol(" 118 ") == "Og"
    assert normalise_symbol("h") == "H"


@pytest.mark.parametrize("bad", ["Xx", "", "0", "119", "-1", "6.0", "١"])
def test_normalise_symbol_unknowns_raise(bad):
    with pytest.raises(ChemKitError) as ei:
        normalise_symbol(bad)
    assert ei.value.payload.error_code == "INVALID_ELEMENT"


def test_symbol_to_z_is_canonical_case_only():
    for bad in ("CL", "cl", "Xx", ""):
        with pytest.raises(ChemKitError) as ei:
            symbol_to_z(bad)
        assert ei.value.payload.error_code == "INVALID_ELEMENT"


@pytest.mark.parametrize("bad", [0, 119, -1, True, False, 6.0, "6"])
def test_z_to_symbol_unknowns_raise(bad):
    with pytest.raises(ChemKitError) as ei:
        z_to_symbol(bad)  # type: ignore[arg-type]
    assert ei.value.payload.error_code == "INVALID_ELEMENT"


# ---- slice 03: Bond and ChemicalAsset -------------------------------------------------

NAN = float("nan")
INF = float("inf")


def _kw(**over):
    """Valid water-like kwargs, with overrides."""
    base = {
        "symbols": ("O", "H", "H"),
        "atomic_numbers": (8, 1, 1),
        "coords": ((0.0, 0.0, 0.0), (0.96, 0.0, 0.0), (-0.24, 0.93, 0.0)),
    }
    base.update(over)
    return base


def _code(**over) -> str:
    with pytest.raises(ChemKitError) as ei:
        ChemicalAsset(**_kw(**over))
    return ei.value.payload.error_code


def _rich() -> ChemicalAsset:
    return ChemicalAsset(
        **_kw(
            charge=-1,
            multiplicity=2,
            bonds=[(1, 2, 0.5), (0, 1)],
            atom_map_ids=[3, 0, 1],
            provenance={"title": "water", "source": "test"},
        )
    )


@pytest.mark.parametrize(
    ("over", "code"),
    [
        (
            {"coords": ((NAN, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0))},
            "NON_FINITE_COORDINATE",
        ),
        (
            {"coords": ((0.0, 0.0, 0.0), (INF, 0.0, 0.0), (1.0, 1.0, 1.0))},
            "NON_FINITE_COORDINATE",
        ),
        (
            {"coords": ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, -INF, 1.0))},
            "NON_FINITE_COORDINATE",
        ),
        ({"atomic_numbers": (8, 1)}, "LENGTH_MISMATCH"),
        ({"symbols": ("O", "H")}, "LENGTH_MISMATCH"),
        ({"coords": ((0.0, 0.0, 0.0),)}, "LENGTH_MISMATCH"),
        ({"atom_map_ids": (1, 2)}, "LENGTH_MISMATCH"),
        ({"symbols": (), "atomic_numbers": (), "coords": ()}, "EMPTY_ASSET"),
        ({"multiplicity": 0}, "INVALID_MULTIPLICITY"),
        ({"multiplicity": -2}, "INVALID_MULTIPLICITY"),
        ({"symbols": ("O", "Xx", "H")}, "INVALID_ELEMENT"),
        ({"symbols": ("O", "CL", "H")}, "INVALID_ELEMENT"),
        ({"symbols": ("O", "h", "H")}, "INVALID_ELEMENT"),
        ({"atomic_numbers": (8, 0, 1)}, "INVALID_ELEMENT"),
        ({"atomic_numbers": (8, 119, 1)}, "INVALID_ELEMENT"),
        ({"atomic_numbers": (8, -1, 1)}, "INVALID_ELEMENT"),
        ({"atomic_numbers": (8, 1.0, 1)}, "INVALID_ELEMENT"),
        ({"atomic_numbers": (8, 2, 1)}, "SYMBOL_NUMBER_MISMATCH"),
        ({"bonds": [(2, 1)]}, "INVALID_BOND"),
        ({"bonds": [(1, 1)]}, "INVALID_BOND"),
        ({"bonds": [(-1, 1)]}, "INVALID_BOND"),
        ({"bonds": [(0, 3)]}, "INVALID_BOND"),
        ({"bonds": [(0, 1), (0, 1)]}, "INVALID_BOND"),
        ({"bonds": [(0, 1, NAN)]}, "INVALID_BOND"),
        ({"bonds": [(0, 1, INF)]}, "INVALID_BOND"),
        ({"bonds": [(0, 1, 0.0)]}, "INVALID_BOND"),
        ({"bonds": [(0, 1, -1.0)]}, "INVALID_BOND"),
        ({"bonds": [(0, 1, "1")]}, "INVALID_BOND"),
        ({"bonds": [(0,)]}, "INVALID_BOND"),
        ({"bonds": ["01"]}, "INVALID_BOND"),
        ({"bonds": [{"i": 0, "j": 1, "kind": "x"}]}, "INVALID_BOND"),
        ({"atom_map_ids": (1, -1, 2)}, "INVALID_ATOM_MAP"),
        ({"atom_map_ids": (1, 1, 2)}, "INVALID_ATOM_MAP"),
        ({"atom_map_ids": (1.5, 0, 2)}, "INVALID_ATOM_MAP"),
        ({"charge": 1.5}, "INVALID_CHARGE"),
        ({"charge": "1"}, "INVALID_CHARGE"),
    ],
)
def test_us3_each_fault_has_its_code(over, code):
    assert _code(**over) == code


@pytest.mark.parametrize(
    ("over", "code"),
    [
        ({"charge": True}, "INVALID_CHARGE"),
        ({"multiplicity": True}, "INVALID_MULTIPLICITY"),
        ({"multiplicity": False}, "INVALID_MULTIPLICITY"),
        ({"atomic_numbers": (8, True, 1)}, "INVALID_ELEMENT"),
        ({"bonds": [(True, 2)]}, "INVALID_BOND"),
        ({"bonds": [(0, True)]}, "INVALID_BOND"),
        ({"bonds": [(0, 1, True)]}, "INVALID_BOND"),
        ({"bonds": [{"i": 0, "j": True}]}, "INVALID_BOND"),
        ({"atom_map_ids": (1, True, 2)}, "INVALID_ATOM_MAP"),
        ({"charge": np.bool_(True)}, "INVALID_CHARGE"),
    ],
)
def test_us3_bool_in_every_integer_field_raises_the_domain_code(over, code):
    assert _code(**over) == code


def test_us3_error_payload_carries_indices_and_values():
    with pytest.raises(ChemKitError) as ei:
        ChemicalAsset(**_kw(coords=((NAN, 0, 0), (0, 0, 0), (0, INF, 0))))
    assert ei.value.payload.offending_atom_indices == (0, 2)
    with pytest.raises(ChemKitError) as ei:
        ChemicalAsset(**_kw(multiplicity=0))
    assert ei.value.payload.measured_value == 0.0
    assert str(ei.value).startswith("[INVALID_MULTIPLICITY]")


@pytest.mark.parametrize(
    "over",
    [
        {"coords": ((0.0, 0.0, 0.0), ("1.0", 0.0, 0.0), (1.0, 1.0, 1.0))},
        {"coords": np.array([["0", "0", "0"]] * 3)},
        {"coords": ((0.0, 0.0, 0.0), (True, 0.0, 0.0), (1.0, 1.0, 1.0))},
        {"coords": np.array([[True, False, True]] * 3)},
        {"coords": "abc"},
        {"coords": ("abc", "def", "ghi")},
        {"multiplicty": 3},
        {"symbols": "OHH"},
        {"atomic_numbers": 8},
        {"bonds": 5},
        {"atom_map_ids": 5},
        {"symbols": np.array("O")},
        {"atomic_numbers": np.array(8)},
        {"atom_map_ids": np.array(5)},
        {"bonds": np.array(5)},
        {"provenance": {"k": 1}},
        {"provenance": {1: "v"}},
        {"provenance": [("k", "v")]},
    ],
)
def test_us3_step0_type_faults_are_validation_errors(over):
    with pytest.raises(ValidationError):
        ChemicalAsset(**_kw(**over))


def test_us3_zero_d_array_bond_item_is_invalid_bond():
    assert _code(bonds=[np.array(5)]) == "INVALID_BOND"
    assert _code(bonds=[None]) == "INVALID_BOND"


def test_us3_missing_required_field_and_non_mapping_input():
    with pytest.raises(ValidationError):
        ChemicalAsset(symbols=("H",), coords=((0.0, 0.0, 0.0),))  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        ChemicalAsset.model_validate([1, 2, 3])


def test_us3_multi_fault_ladder_follows_the_documented_order():
    """Remove the earliest fault each time; the next code in section 5.4's order appears."""
    kw = _kw(
        atomic_numbers=(8, 1),  # LENGTH_MISMATCH
        symbols=("O", "CL", "H"),  # INVALID_ELEMENT
        coords=(
            (NAN, 0.0, 0.0),
            (0.0, 0.0, 0.0),
            (1.0, 1.0, 1.0),
        ),  # NON_FINITE_COORDINATE
        charge=True,  # INVALID_CHARGE
        multiplicity=0,  # INVALID_MULTIPLICITY
        bonds=[(2, 0)],  # INVALID_BOND
        atom_map_ids=(1, 1, 1),  # INVALID_ATOM_MAP
    )

    def code() -> str:
        with pytest.raises(ChemKitError) as ei:
            ChemicalAsset(**kw)
        return ei.value.payload.error_code

    assert code() == "LENGTH_MISMATCH"
    # atom_map_ids has 3 entries, atomic_numbers 2: fixing atomic_numbers resolves it.
    kw["atomic_numbers"] = (8, 17, 1)
    assert code() == "INVALID_ELEMENT"
    kw["symbols"] = ("O", "Cl", "H")
    assert code() == "NON_FINITE_COORDINATE"
    kw["coords"] = ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0))
    assert code() == "INVALID_CHARGE"
    kw["charge"] = 0
    assert code() == "INVALID_MULTIPLICITY"
    kw["multiplicity"] = 1
    assert code() == "INVALID_BOND"
    kw["bonds"] = [(0, 1)]
    assert code() == "INVALID_ATOM_MAP"
    kw["atom_map_ids"] = (1, 2, 3)
    assert ChemicalAsset(**kw).n_atoms == 3


def test_us3_ladder_empty_and_symbol_mismatch_positions():
    # EMPTY_ASSET precedes LENGTH_MISMATCH.
    assert (
        _code(symbols=(), atomic_numbers=(8,), coords=((0.0, 0.0, 0.0),))
        == "EMPTY_ASSET"
    )
    # LENGTH_MISMATCH (shape) precedes INVALID_ELEMENT.
    assert (
        _code(symbols=("Xx", "H", "H"), coords=((0.0, 0.0),) * 3) == "LENGTH_MISMATCH"
    )
    # SYMBOL_NUMBER_MISMATCH precedes NON_FINITE_COORDINATE.
    assert (
        _code(atomic_numbers=(8, 2, 1), coords=((NAN, 0, 0), (0, 0, 0), (0, 0, 0)))
        == "SYMBOL_NUMBER_MISMATCH"
    )


def test_pinned_validator_passes_chemkiterror_through_unwrapped():
    """D-2, R-3: a ChemKitError raised in a mode='before' validator is not wrapped."""
    with pytest.raises(ChemKitError) as ei:
        ChemicalAsset(**_kw(coords=((NAN, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0))))
    assert not isinstance(ei.value, ValidationError)
    assert ei.value.payload.error_code == "NON_FINITE_COORDINATE"
    print(f"pydantic {pydantic.VERSION}")


# ---- US4: value semantics ---------------------------------------------------------------


def test_us4_fields_cannot_be_assigned():
    a = _rich()
    for name, value in [
        ("charge", 5),
        ("symbols", ("H",)),
        ("provenance", {}),
        ("bonds", ()),
    ]:
        with pytest.raises(ValidationError):
            setattr(a, name, value)
    with pytest.raises(ValidationError):
        a.extra = 1  # type: ignore[attr-defined]


def test_us4_provenance_is_immutable_and_copied():
    src = {"k": "v"}
    a = ChemicalAsset(**_kw(provenance=src))
    with pytest.raises(TypeError):
        a.provenance["k"] = "other"  # type: ignore[index]
    with pytest.raises(TypeError):
        del a.provenance["k"]  # type: ignore[attr-defined]
    src["k"] = "changed"
    src["new"] = "x"
    assert dict(a.provenance) == {"k": "v"}


def test_us4_input_sequences_are_copied():
    coords = [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [2.0, 0.0, 0.0]]
    a = ChemicalAsset(**_kw(coords=coords))
    coords[0][0] = 99.0
    assert a.coords[0][0] == 0.0


def test_us4_coords_array_is_a_fresh_readonly_float64_copy():
    a = _rich()
    arr = a.coords_array()
    assert arr.shape == (3, 3)
    assert arr.dtype == np.float64
    assert arr.flags.writeable is False
    with pytest.raises(ValueError):
        arr[0, 0] = 1.0
    assert a.coords_array() is not arr
    assert np.array_equal(a.coords_array(), arr)


def test_us4_pickle_deepcopy_hash_and_set():
    a = _rich()
    b = pickle.loads(pickle.dumps(a))
    c = copy.deepcopy(a)
    assert b == a
    assert c == a
    assert hash(a) == hash(b) == hash(c)
    assert len({a, b, c}) == 1
    assert {a: 1}[b] == 1
    assert ChemicalAsset(**_kw()) != a


def test_us4_model_copy_without_update_is_equal_and_with_update_revalidates():
    a = _rich()
    assert a.model_copy() == a
    assert a.model_copy(update={"charge": 3}).charge == 3
    with pytest.raises(ChemKitError) as ei:
        a.model_copy(update={"multiplicity": 0})
    assert ei.value.payload.error_code == "INVALID_MULTIPLICITY"
    with pytest.raises(ChemKitError):
        a.model_copy(update={"bonds": [(0, 9)]})


def test_us4_model_construct_validates():
    with pytest.raises(ChemKitError) as ei:
        ChemicalAsset.model_construct(**_kw(multiplicity=0))
    assert ei.value.payload.error_code == "INVALID_MULTIPLICITY"
    assert ChemicalAsset.model_construct(**_kw()) == ChemicalAsset(**_kw())


def test_us4_model_validate_of_an_instance_returns_an_equal_asset():
    a = _rich()
    assert ChemicalAsset.model_validate(a) == a


# ---- US5: numpy and from_symbols --------------------------------------------------------


@pytest.mark.parametrize(
    "dtype", [np.float64, np.float32, np.int64, np.int32, np.uint8]
)
def test_us5_numpy_dtypes_become_python_float_triples(dtype):
    arr = np.array([[0, 0, 0], [1, 0, 0], [2, 1, 0]], dtype=dtype)
    a = ChemicalAsset(**_kw(coords=arr))
    assert a.coords == ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (2.0, 1.0, 0.0))
    assert all(type(v) is float for row in a.coords for v in row)


def test_us5_nested_sequences_and_numpy_rows_and_numpy_scalars():
    a = ChemicalAsset(
        symbols=np.array(["O", "H"]),
        atomic_numbers=np.array([8, 1]),
        coords=[np.array([0.0, 0.0, 0.0]), (1, 0, np.float32(0.5))],
        charge=np.int64(1),
        multiplicity=np.int32(2),
        bonds=[(np.int64(0), np.int64(1))],
    )
    assert a.atomic_numbers == (8, 1)
    assert type(a.atomic_numbers[0]) is int
    assert a.coords[1] == (1.0, 0.0, 0.5)
    assert (a.charge, a.multiplicity) == (1, 2)
    assert type(a.charge) is int


def test_us5_from_symbols_fills_atomic_numbers():
    a = ChemicalAsset.from_symbols(
        ["O", "H", "H"], np.zeros((3, 3)), charge=1, multiplicity=2
    )
    assert a.atomic_numbers == (8, 1, 1)
    assert a.charge == 1
    assert a.symbols == ("O", "H", "H")


@pytest.mark.parametrize(
    ("symbols", "coords", "code"),
    [
        (["Xx"], [[0, 0, 0]], "INVALID_ELEMENT"),
        (["CL"], [[0, 0, 0]], "INVALID_ELEMENT"),
        ([6], [[0, 0, 0]], "INVALID_ELEMENT"),
        (["C", "H"], [[0, 0, 0]], "LENGTH_MISMATCH"),
        ([], [], "EMPTY_ASSET"),
    ],
)
def test_us5_from_symbols_faults(symbols, coords, code):
    with pytest.raises(ChemKitError) as ei:
        ChemicalAsset.from_symbols(symbols, coords)
    assert ei.value.payload.error_code == code


def test_us5_from_symbols_rejects_a_bare_string():
    with pytest.raises(ValidationError):
        ChemicalAsset.from_symbols("OHH", np.zeros((3, 3)))


@pytest.mark.parametrize(
    "coords",
    [
        np.zeros((3, 2)),
        np.zeros((3, 4)),
        np.zeros((3,)),
        np.zeros((3, 3, 1)),
        [[0, 0, 0], [0, 0], [0, 0, 0]],
        [[0, 0, 0], [0, 0, 0, 0], [0, 0, 0]],
        [0, 0, 0],
    ],
)
def test_us5_bad_shapes_are_length_mismatch(coords):
    assert _code(coords=coords) == "LENGTH_MISMATCH"


def test_us5_string_coordinate_is_rejected():
    with pytest.raises(ValidationError):
        ChemicalAsset(**_kw(coords=(("1.0", 0.0, 0.0),) * 3))


# ---- US6: canonical bond order ----------------------------------------------------------


def test_us6_bonds_sorted_and_order_insensitive():
    a = ChemicalAsset(**_kw(bonds=[(1, 2), (0, 2, 2.0), (0, 1)]))
    b = ChemicalAsset(**_kw(bonds=[(0, 1), (1, 2), (0, 2, 2.0)]))
    assert [(x.i, x.j) for x in a.bonds] == [(0, 1), (0, 2), (1, 2)]
    assert a == b
    assert hash(a) == hash(b)
    assert len({a, b}) == 1


def test_us6_bond_input_forms_agree():
    forms = [
        [(0, 1, 1.5)],
        [{"i": 0, "j": 1, "order": 1.5}],
        [Bond(i=0, j=1, order=1.5)],
        [[0, 1, 1.5]],
    ]
    assets = [ChemicalAsset(**_kw(bonds=f)) for f in forms]
    assert all(x == assets[0] for x in assets)
    assert ChemicalAsset(**_kw(bonds=[(0, 1)])).bonds[0].order == 1.0


@pytest.mark.parametrize(
    "kwargs",
    [
        {"i": 2, "j": 0},
        {"i": 1, "j": 1},
        {"i": -1, "j": 1},
        {"i": 0, "j": 1, "order": 0.0},
        {"i": 0, "j": 1, "order": -1.0},
        {"i": 0, "j": 1, "order": NAN},
        {"i": 0, "j": 1, "order": INF},
        {"i": True, "j": 2},
        {"i": 0, "j": 1, "order": True},
    ],
)
def test_us6_standalone_bond_faults(kwargs):
    with pytest.raises(ChemKitError) as ei:
        Bond(**kwargs)
    assert ei.value.payload.error_code == "INVALID_BOND"


def test_us6_standalone_bond_type_faults_and_value_semantics():
    for bad in [{"i": 0}, {"i": 0, "j": 1, "kind": "x"}, {"i": "0", "j": 1}]:
        with pytest.raises((ValidationError, ChemKitError)):
            Bond(**bad)
    b = Bond(i=0, j=1)
    assert b.order == 1.0
    assert pickle.loads(pickle.dumps(b)) == b
    assert copy.deepcopy(b) == b
    assert hash(b) == hash(Bond(i=0, j=1, order=1.0))
    with pytest.raises(ValidationError):
        b.i = 3  # type: ignore[misc]
    with pytest.raises(ChemKitError):
        b.model_copy(update={"j": 0})


# ---- US13: JSON round trip --------------------------------------------------------------


def test_us13_json_round_trip_is_lossless():
    a = _rich()
    text = a.model_dump_json()
    assert ChemicalAsset.model_validate_json(text) == a
    data = json.loads(text)
    assert isinstance(data["provenance"], dict)
    assert data["provenance"] == {"title": "water", "source": "test"}
    assert data["bonds"][0] == {"i": 0, "j": 1, "order": 1.0}
    assert ChemicalAsset.model_validate(data) == a


def test_us13_json_round_trip_without_optional_fields():
    a = ChemicalAsset(**_kw())
    assert ChemicalAsset.model_validate_json(a.model_dump_json()) == a
    assert json.loads(a.model_dump_json())["atom_map_ids"] is None


def test_us13_json_with_a_domain_fault_raises_chemkiterror():
    bad = json.loads(_rich().model_dump_json())
    bad["multiplicity"] = 0
    with pytest.raises(ChemKitError) as ei:
        ChemicalAsset.model_validate_json(json.dumps(bad))
    assert ei.value.payload.error_code == "INVALID_MULTIPLICITY"


# ---- R12: informational timing ----------------------------------------------------------


def test_r12_construction_time_of_a_ten_thousand_atom_asset(record_property):
    n = 10_000
    rng = np.random.default_rng(0)
    coords = rng.uniform(-10, 10, size=(n, 3))
    bonds = [(i, i + 1) for i in range(n - 1)]
    start = time.perf_counter()
    a = ChemicalAsset.from_symbols(["C"] * n, coords, bonds=bonds)
    elapsed = time.perf_counter() - start
    record_property("construct_seconds_1e4_atoms", round(elapsed, 4))
    print(f"construct 10^4 atoms + {n - 1} bonds: {elapsed:.3f} s")
    assert a.n_atoms == n
    assert math.isfinite(elapsed)


# ---- slice 04: IndexPermutation ---------------------------------------------------------


def _perm_code(call) -> str:
    with pytest.raises(ChemKitError) as ei:
        call()
    return ei.value.payload.error_code


def _water() -> ChemicalAsset:
    return ChemicalAsset(**_kw())


def _random_asset(n: int = 12, seed: int = 7) -> ChemicalAsset:
    rng = np.random.default_rng(seed)
    coords = rng.uniform(-5, 5, size=(n, 3))
    bonds = [(i, i + 1, 1.5) for i in range(0, n - 1, 2)] + [(0, n - 1)]
    maps = [0 if i % 3 == 0 else i + 10 for i in range(n)]
    return ChemicalAsset.from_symbols(
        ["C", "H", "O", "N"] * (n // 4),
        coords,
        bonds=bonds,
        atom_map_ids=maps,
        charge=1,
        multiplicity=2,
        provenance={"k": "v"},
    )


def _random_perm(n: int = 12, seed: int = 3) -> IndexPermutation:
    order = np.random.default_rng(seed).permutation(n).tolist()
    return IndexPermutation.from_mapping({o: w for w, o in enumerate(order)})


# US9: validation


def test_us9_valid_construction_and_frozen_maps():
    p = IndexPermutation(orig_to_work={0: 1, 1: 0}, work_to_orig={0: 1, 1: 0})
    assert p.n_atoms == 2
    assert isinstance(p.orig_to_work, FrozenMap)
    assert isinstance(p.work_to_orig, FrozenMap)
    with pytest.raises(TypeError):
        p.orig_to_work[0] = 5  # type: ignore[index]
    with pytest.raises(pydantic.ValidationError):
        p.orig_to_work = FrozenMap({0: 0})  # type: ignore[misc]


def test_us9_from_mapping_derives_the_inverse():
    p = IndexPermutation.from_mapping({0: 2, 1: 0, 2: 1})
    assert dict(p.work_to_orig) == {2: 0, 0: 1, 1: 2}


@pytest.mark.parametrize(
    ("o2w", "w2o"),
    [
        ({}, {}),
        ({0: 1, 1: 0}, {0: 0, 1: 1}),  # not mutual inverses
        ({0: 0, 1: 1}, {0: 0}),  # sizes differ
        ({0: 0, 2: 1}, {0: 0, 1: 2}),  # not total over 0..n-1
        ({1: 0, 2: 1}, {0: 1, 1: 2}),  # starts at 1
        ({-1: 0, 0: 1}, {0: -1, 1: 0}),  # negative key
        ({0: 0, 1: 0}, {0: 0, 1: 0}),  # not injective
        ({True: 0, 2: 1}, {0: 1, 1: 1}),  # bool key
        ({False: 1, 1: 0}, {0: 1, 1: 0}),  # bool key
        ({0: True, 1: 0}, {0: 1, 1: 0}),  # bool value
        ({0: 0, 1: 1}, {False: 0, 1: 1}),  # bool key in the inverse
        ({0: 0, 1: 1}, {0: 0, 1: True}),  # bool value in the inverse
        ({0: 0.0, 1: 1}, {0: 0, 1: 1}),  # float value
        ({"0": 0}, {0: "0"}),  # string
        ({0: None}, {0: 0}),  # None
        ({0: np.bool_(True)}, {1: 0}),  # numpy bool
        ({0: np.float64(0)}, {0: 0}),  # numpy float
        ({0: np.array(0)}, {0: 0}),  # 0-d array value (unhashable-safe, not an int)
        ({0: (0,)}, {0: 0}),  # tuple value
    ],
)
def test_us9_invalid_constructions_are_invalid_permutation(o2w, w2o):
    assert _perm_code(lambda: IndexPermutation(orig_to_work=o2w, work_to_orig=w2o)) == (
        "INVALID_PERMUTATION"
    )


@pytest.mark.parametrize(
    "o2w",
    [
        {},
        {0: 0, 1: 0},
        {0: 2, 1: 0},
        {True: 0},
        {0: True},
        {0: [0]},
        {0: {}},
        {0: np.array([0])},
    ],
)
def test_us9_from_mapping_faults(o2w):
    assert (
        _perm_code(lambda: IndexPermutation.from_mapping(o2w)) == "INVALID_PERMUTATION"
    )


@pytest.mark.parametrize("bad", [None, 3, "ab", [(0, 0)], np.array(1), np.arange(3)])
def test_us9_from_mapping_non_mapping_is_a_validation_error(bad):
    with pytest.raises(ValidationError):
        IndexPermutation.from_mapping(bad)  # type: ignore[arg-type]


def test_us9_step_zero_type_faults_and_misspelt_keyword():
    with pytest.raises(ValidationError):
        IndexPermutation(orig_to_work={0: 0}, work_to_orig={0: 0}, orig_to_wrk={})
    with pytest.raises(ValidationError):
        IndexPermutation(orig_to_work={0: 0})
    with pytest.raises(ValidationError):
        IndexPermutation(orig_to_work=[0], work_to_orig=[0])
    with pytest.raises(ValidationError):
        IndexPermutation(orig_to_work=np.array(0), work_to_orig=np.array(0))
    with pytest.raises(ValidationError):
        IndexPermutation.model_validate(None)


def test_us9_numpy_integer_scalars_are_normalised_to_int():
    p = IndexPermutation.from_mapping(
        {np.int64(0): np.int32(1), np.int8(1): np.uint8(0)}
    )
    assert all(type(k) is int and type(v) is int for k, v in p.orig_to_work.items())
    assert all(type(k) is int and type(v) is int for k, v in p.work_to_orig.items())
    assert p == IndexPermutation.from_mapping({0: 1, 1: 0})


def test_us9_value_semantics():
    p = _random_perm()
    q = IndexPermutation.from_mapping(dict(p.orig_to_work))
    assert p == q
    assert hash(p) == hash(q)
    assert len({p, q}) == 1
    assert pickle.loads(pickle.dumps(p)) == p
    assert copy.deepcopy(p) == p
    assert copy.copy(p) == p
    assert p != IndexPermutation.from_mapping({i: i for i in range(12)})
    assert p.model_copy() == p
    with pytest.raises(ChemKitError):
        p.model_copy(update={"work_to_orig": {0: 0}})
    with pytest.raises(ChemKitError):
        IndexPermutation.model_construct(orig_to_work={0: 1}, work_to_orig={0: 1})


# US7: from_front_focus


def test_us7_handoff_example_ijkl_to_0123():
    i, j, k, l = 7, 3, 9, 5
    p = IndexPermutation.from_front_focus(10, [i, j, k, l])
    assert [p.orig_to_work[x] for x in (i, j, k, l)] == [0, 1, 2, 3]
    rest = [x for x in range(10) if x not in (i, j, k, l)]
    assert [p.orig_to_work[x] for x in rest] == [4, 5, 6, 7, 8, 9]


def test_us7_focus_in_input_order_and_rest_keep_relative_order():
    p = IndexPermutation.from_front_focus(6, [4, 1])
    assert dict(p.work_to_orig) == {0: 4, 1: 1, 2: 0, 3: 2, 4: 3, 5: 5}
    assert dict(p.orig_to_work) == {4: 0, 1: 1, 0: 2, 2: 3, 3: 4, 5: 5}


@pytest.mark.parametrize("focus", [[], (), range(0), np.array([], dtype=int)])
def test_us7_empty_focus_is_the_identity(focus):
    p = IndexPermutation.from_front_focus(5, focus)
    assert dict(p.orig_to_work) == {i: i for i in range(5)}
    a = _random_asset()
    assert IndexPermutation.from_front_focus(12, focus).apply(a) == a


def test_us7_full_focus_and_numpy_inputs():
    p = IndexPermutation.from_front_focus(np.int64(3), np.array([2, 0, 1]))
    assert dict(p.work_to_orig) == {0: 2, 1: 0, 2: 1}
    assert IndexPermutation.from_front_focus(
        3, range(3)
    ) == IndexPermutation.from_mapping({0: 0, 1: 1, 2: 2})


@pytest.mark.parametrize(
    ("n", "focus"),
    [
        (4, [1, 1]),
        (4, [4]),
        (4, [-1]),
        (4, [True]),
        (4, [np.bool_(True)]),
        (4, [0, 1.0]),
        (4, ["1"]),
        (4, [None]),
        (4, [0, 1, 2, 3, 0]),  # k > n
        (2, [0, 1, 2]),  # k > n
        (0, []),
        (-3, []),
        (True, []),
        (False, []),
        (2.0, []),
        ("3", []),
        (None, []),
        (np.float64(3), []),
        (np.array(3), []),  # 0-d array n
        (3, 1),  # not a sequence
        (3, None),
        (3, "01"),
        (3, b"\x00"),
        (3, {0, 1}),  # unordered
        (3, {0: 1}),
        (3, np.array(1)),  # 0-d array focus
        (3, np.array([[0, 1]])),  # 2-d array focus
        (3, [[0]]),
        (3, [np.array(0)]),
        (3, [np.array([0])]),
        (3, np.array([True, False])),  # bool array
        (3, np.array([0.0, 1.0])),  # float array
    ],
)
def test_us7_every_fault_is_invalid_permutation(n, focus):
    assert _perm_code(lambda: IndexPermutation.from_front_focus(n, focus)) == (
        "INVALID_PERMUTATION"
    )


def test_us7_deterministic():
    runs = {IndexPermutation.from_front_focus(9, [5, 2, 8]) for _ in range(5)}
    assert len(runs) == 1
    a = IndexPermutation.from_front_focus(9, [5, 2, 8])
    assert dict(a.orig_to_work) == dict(
        IndexPermutation.from_front_focus(9, (5, 2, 8)).orig_to_work
    )


# US8: apply and invert


def test_us8_apply_moves_atoms_and_remaps_everything():
    a = _rich()  # O,H,H; bonds (0,1,1.0) (1,2,0.5); maps [3,0,1]; charge -1, mult 2
    p = IndexPermutation.from_front_focus(3, [2])  # atom 2 -> work 0, then 0, 1
    b = p.apply(a)
    assert b.symbols == ("H", "O", "H")
    assert b.coords == (a.coords[2], a.coords[0], a.coords[1])
    assert b.atom_map_ids == (1, 3, 0)
    assert [(x.i, x.j, x.order) for x in b.bonds] == [(0, 2, 0.5), (1, 2, 1.0)]
    assert (b.charge, b.multiplicity) == (-1, 2)
    assert b.provenance == a.provenance  # unchanged: no permutation stamp (D-8)
    assert p.invert(b) == a


def test_us8_bond_orientation_and_sorting_after_a_reversing_permutation():
    a = ChemicalAsset(**_kw(bonds=[(0, 1, 2.0), (0, 2)]))
    p = IndexPermutation.from_mapping({0: 2, 1: 1, 2: 0})
    b = p.apply(a)
    assert [(x.i, x.j, x.order) for x in b.bonds] == [(0, 2, 1.0), (1, 2, 2.0)]
    assert all(x.i < x.j for x in b.bonds)


def test_us8_none_atom_map_ids_stay_none():
    a = _water()
    assert a.atom_map_ids is None
    assert IndexPermutation.from_front_focus(3, [1]).apply(a).atom_map_ids is None


@pytest.mark.parametrize(
    "asset", [_water(), _rich(), _random_asset()], ids=["water", "rich", "random12"]
)
def test_us8_round_trip_is_bitwise(asset):
    n = asset.n_atoms
    perms = [
        IndexPermutation.from_front_focus(n, [n - 1, 0]),
        IndexPermutation.from_front_focus(n, []),
        _random_perm(n)
        if n == 12
        else IndexPermutation.from_mapping({0: 2, 1: 0, 2: 1}),
    ]
    for p in perms:
        forward = p.apply(asset)
        back = p.invert(forward)
        assert back == asset
        assert back.coords == asset.coords
        assert np.array_equal(back.coords_array(), asset.coords_array())
        assert back.coords_array().tobytes() == asset.coords_array().tobytes()
        assert back.bonds == asset.bonds
        assert back.atom_map_ids == asset.atom_map_ids
        assert back.provenance == asset.provenance
        # the other direction too
        assert p.apply(p.invert(asset)) == asset


def test_us8_apply_preserves_signed_zero_and_extreme_floats():
    coords = (
        (-0.0, 1e-320, 1.7976931348623157e308),
        (0.0, -1e-320, 5e-324),
        (1.0, 2.0, 3.0),
    )
    a = ChemicalAsset(**_kw(coords=coords))
    p = IndexPermutation.from_mapping({0: 1, 1: 2, 2: 0})
    back = p.invert(p.apply(a))
    assert back.coords_array().tobytes() == a.coords_array().tobytes()


def test_us8_random_permutation_changes_the_asset():
    a, p = _random_asset(), _random_perm()
    assert p.apply(a) != a
    assert sorted(p.apply(a).coords) == sorted(a.coords)


def test_us8_atom_count_mismatch_is_invalid_permutation():
    p = IndexPermutation.from_front_focus(4, [1])
    assert _perm_code(lambda: p.apply(_water())) == "INVALID_PERMUTATION"
    assert _perm_code(lambda: p.invert(_water())) == "INVALID_PERMUTATION"


@pytest.mark.parametrize(
    "bad",
    [
        None,
        3,
        "water",
        {"symbols": ["O"]},
        [1, 2, 3],
        np.array(0),
        np.zeros((3, 3)),
        object(),
    ],
)
def test_us8_a_non_asset_is_invalid_permutation_not_a_type_error(bad):
    p = IndexPermutation.from_front_focus(3, [1])
    assert _perm_code(lambda: p.apply(bad)) == "INVALID_PERMUTATION"
    assert _perm_code(lambda: p.invert(bad)) == "INVALID_PERMUTATION"


# ---- slice 05: XYZ input and output -----------------------------------------------------

WATER = "3\ncharge=0 multiplicity=1 title=water\nO 0.0 0.0 0.1\nH 0.7 0.0 -0.4\nH -0.7 0.0 -0.4\n"
METHANE = (
    "5\nmethane\n"
    "C 0.0 0.0 0.0\nH 0.63 0.63 0.63\nH -0.63 -0.63 0.63\n"
    "H -0.63 0.63 -0.63\nH 0.63 -0.63 -0.63\n"
)
TRAJ = "3\nframe one\nO 0 0 0\nH 1 0 0\nH 0 1 0\n\n2\nframe two\nH 0 0 0\nH 0 0 0.74\n"


def _xyz_fault(text, *, trajectory=False):
    reader = read_xyz_trajectory if trajectory else read_xyz
    with pytest.raises(ChemKitError) as ei:
        reader(text)
    return ei.value.payload


def _sub_precision() -> ChemicalAsset:
    return ChemicalAsset.from_symbols(
        ["O", "H", "H", "C", "N"],
        [
            (-0.0, -1e-12, -4e-11),
            (-1e-10, 0.0, 1.5),
            (-2.5, 3.25, -0.0),
            (1e-11, -1e-11, 0.5),
            (123.456789, -0.000000000049, 5e-11),
        ],
        charge=-2,
        multiplicity=3,
        provenance={"title": "sub-precision"},
    )


XYZ_ASSETS = {
    "water": _water,
    "rich": _rich,
    "random12": _random_asset,
    "sub-precision": _sub_precision,
}


# US10: reading


def test_us10_reads_water_with_a_writer_form_comment():
    a = read_xyz(WATER)
    assert a.symbols == ("O", "H", "H")
    assert a.atomic_numbers == (8, 1, 1)
    assert a.coords == ((0.0, 0.0, 0.1), (0.7, 0.0, -0.4), (-0.7, 0.0, -0.4))
    assert (a.charge, a.multiplicity) == (0, 1)
    assert dict(a.provenance) == {"title": "water"}


def test_us10_reads_methane_without_a_writer_form_comment():
    a = read_xyz(METHANE)
    assert a.n_atoms == 5
    assert dict(a.provenance) == {
        "xyz_comment": "methane",
        "xyz_charge_source": "default",
        "xyz_multiplicity_source": "default",
    }
    assert (a.charge, a.multiplicity) == (0, 1)


def test_us10_symbols_in_any_case_or_as_integer_z():
    text = "5\n\no 0 0 0\nCL 1 0 0\nHe 2 0 0\n8 3 0 0\n 17  4 0 0\n"
    assert read_xyz(text).symbols == ("O", "Cl", "He", "O", "Cl")
    assert read_xyz(text).atomic_numbers == (8, 17, 2, 8, 17)


@pytest.mark.parametrize("ending", ["\n", "\r\n", "\r"])
def test_us10_every_line_ending(ending):
    text = WATER.replace("\n", ending)
    assert read_xyz(text) == read_xyz(WATER)


def test_us10_mixed_endings_trailing_whitespace_blank_lines_bom_and_leading_blanks():
    text = "\ufeff3  \r\ncharge=0 multiplicity=1 title=water \t\rO 0.0 0.0 0.1   \nH 0.7 0.0 -0.4\t\r\n"
    text += "H -0.7 0.0 -0.4  \n\n   \n\r\n"
    assert read_xyz(text) == read_xyz(WATER)
    assert read_xyz("\n\n" + WATER) == read_xyz(WATER)


def test_us10_bom_in_a_file(tmp_path):
    f = tmp_path / "w.xyz"
    f.write_bytes(b"\xef\xbb\xbf" + WATER.encode())
    assert read_xyz(f) == read_xyz(WATER)


def test_us10_path_forms_str_and_pathlike(tmp_path):
    f = tmp_path / "w.xyz"
    f.write_text(WATER, encoding="utf-8")
    assert read_xyz(f) == read_xyz(str(f)) == read_xyz(WATER)
    assert read_xyz_trajectory(f) == [read_xyz(WATER)]


def test_us10_trajectory_frames_with_different_counts_and_a_blank_line():
    frames = read_xyz_trajectory(TRAJ)
    assert [f.n_atoms for f in frames] == [3, 2]
    assert [f.symbols for f in frames] == [("O", "H", "H"), ("H", "H")]
    assert frames[1].coords[1] == (0.0, 0.0, 0.74)
    assert read_xyz_trajectory(WATER) == [read_xyz(WATER)]


def test_us10_trajectory_skips_several_blank_lines_between_frames():
    text = "1\n\nH 0 0 0\n\n\n  \n1\n\nHe 0 0 1\n"
    assert [f.symbols for f in read_xyz_trajectory(text)] == [("H",), ("He",)]


def test_us10_number_grammar_accepts_the_r17_forms():
    text = "1\n\nH +1 -2. .5e1\n"
    assert read_xyz(text).coords == ((1.0, -2.0, 5.0),)
    assert read_xyz("1\n\nH 1E2 1.5e-3 -.25\n").coords == ((100.0, 0.0015, -0.25),)


# US10: every fault, its code, the line prefix and the atom index

FAULTS = [
    # (id, text, code, line, atom indices)
    ("count-not-integer", "x\n\nH 0 0 0\n", "XYZ_PARSE_ERROR", 1, ()),
    ("count-float", "1.0\n\nH 0 0 0\n", "XYZ_PARSE_ERROR", 1, ()),
    ("count-negative", "-1\n\nH 0 0 0\n", "XYZ_PARSE_ERROR", 1, ()),
    ("count-zero", "0\n\n", "XYZ_PARSE_ERROR", 1, ()),
    ("count-unicode-digit", "\u0663\n\nH 0 0 0\n", "XYZ_PARSE_ERROR", 1, ()),
    ("count-exceeds-lines", "5\n\nH 0 0 0\nH 0 0 1\n", "XYZ_PARSE_ERROR", 1, ()),
    ("count-no-comment-line", "1\n", "XYZ_PARSE_ERROR", 2, ()),
    ("count-huge", "9" * 5000 + "\n\nH 0 0 0\n", "XYZ_PARSE_ERROR", 1, ()),
    ("too-few-rows", "3\n\nH 0 0 0\nH 0 0 1\n", "XYZ_PARSE_ERROR", 1, ()),
    ("too-many-rows", "1\n\nH 0 0 0\nH 0 0 1\n", "XYZ_PARSE_ERROR", 4, ()),
    ("blank-row-inside", "2\n\nH 0 0 0\n\nH 0 0 1\n", "XYZ_PARSE_ERROR", 4, (1,)),
    ("row-three-fields", "2\n\nH 0 0 0\nH 0 0\n", "XYZ_PARSE_ERROR", 4, (1,)),
    ("row-five-fields", "1\n\nH 0 0 0 0\n", "XYZ_PARSE_ERROR", 3, (0,)),
    ("number-underscore", "1\n\nH 1_0 0 0\n", "XYZ_PARSE_ERROR", 3, (0,)),
    ("number-fortran-d", "1\n\nH 0 1.0D+00 0\n", "XYZ_PARSE_ERROR", 3, (0,)),
    ("number-word", "1\n\nH 0 0 abc\n", "XYZ_PARSE_ERROR", 3, (0,)),
    ("number-hex", "1\n\nH 0x1 0 0\n", "XYZ_PARSE_ERROR", 3, (0,)),
    ("number-bare-dot", "1\n\nH . 0 0\n", "XYZ_PARSE_ERROR", 3, (0,)),
    ("unknown-element", "2\n\nH 0 0 0\nXx 0 0 1\n", "XYZ_PARSE_ERROR", 4, (1,)),
    ("element-z-zero", "1\n\n0 0 0 0\n", "XYZ_PARSE_ERROR", 3, (0,)),
    ("element-z-119", "1\n\n119 0 0 0\n", "XYZ_PARSE_ERROR", 3, (0,)),
    ("element-signed-z", "1\n\n+8 0 0 0\n", "XYZ_PARSE_ERROR", 3, (0,)),
    ("element-huge-z", "1\n\n" + "9" * 5000 + " 0 0 0\n", "XYZ_PARSE_ERROR", 3, (0,)),
    ("nan", "2\n\nH 0 0 0\nH nan 0 0\n", "NON_FINITE_COORDINATE", 4, (1,)),
    ("inf", "1\n\nH 0 inf 0\n", "NON_FINITE_COORDINATE", 3, (0,)),
    ("minus-infinity", "1\n\nH 0 0 -Infinity\n", "NON_FINITE_COORDINATE", 3, (0,)),
    ("plus-INF", "1\n\nH +INF 0 0\n", "NON_FINITE_COORDINATE", 3, (0,)),
    ("double-minus-inf", "1\n\nH --inf 0 0\n", "XYZ_PARSE_ERROR", 3, (0,)),
    ("plus-minus-nan", "1\n\nH 0 +-nan 0\n", "XYZ_PARSE_ERROR", 3, (0,)),
    ("minus-plus-infinity", "1\n\nH 0 0 -+infinity\n", "XYZ_PARSE_ERROR", 3, (0,)),
    ("overflow", "1\n\nH 1e999 0 0\n", "NON_FINITE_COORDINATE", 3, (0,)),
    (
        "overflow-long",
        "1\n\nH " + "9" * 400 + " 0 0\n",
        "NON_FINITE_COORDINATE",
        3,
        (0,),
    ),
    ("charge-duplicate", "1\ncharge=1 charge=2\nH 0 0 0\n", "XYZ_PARSE_ERROR", 2, ()),
    ("charge-float", "1\ncharge=1.5\nH 0 0 0\n", "XYZ_PARSE_ERROR", 2, ()),
    ("charge-empty", "1\ncharge= multiplicity=1\nH 0 0 0\n", "XYZ_PARSE_ERROR", 2, ()),
    (
        "charge-huge",
        "1\ncharge=" + "9" * 5000 + "\nH 0 0 0\n",
        "XYZ_PARSE_ERROR",
        2,
        (),
    ),
    (
        "multiplicity-duplicate",
        "1\nmultiplicity=1 multiplicity=1\nH 0 0 0\n",
        "XYZ_PARSE_ERROR",
        2,
        (),
    ),
    ("multiplicity-word", "1\nmultiplicity=two\nH 0 0 0\n", "XYZ_PARSE_ERROR", 2, ()),
    (
        "multiplicity-zero",
        "1\nmultiplicity=0\nH 0 0 0\n",
        "INVALID_MULTIPLICITY",
        2,
        (),
    ),
    (
        "multiplicity-negative",
        "1\ncharge=0 multiplicity=-3\nH 0 0 0\n",
        "INVALID_MULTIPLICITY",
        2,
        (),
    ),
    ("empty-text", "\n", "XYZ_PARSE_ERROR", 1, ()),
    ("blank-only", "\n  \n\r\n", "XYZ_PARSE_ERROR", 1, ()),
]


@pytest.mark.parametrize(
    ("text", "code", "line", "atoms"),
    [f[1:] for f in FAULTS],
    ids=[f[0] for f in FAULTS],
)
def test_us10_every_fault_has_its_code_line_prefix_and_atom_index(
    text, code, line, atoms
):
    for reader in (read_xyz, read_xyz_trajectory):
        with pytest.raises(ChemKitError) as ei:
            reader(text)
        payload = ei.value.payload
        assert payload.error_code == code
        assert payload.message.startswith(f"line {line}: ")
        assert payload.offending_atom_indices == atoms
        assert str(ei.value).startswith(f"[{code}] line {line}: ")


def test_us10_fault_in_a_later_trajectory_frame_reports_the_file_line_and_frame_atom():
    text = "1\n\nH 0 0 0\n\n2\nok\nH 0 0 0\nH 0 0 nan\n"
    p = _xyz_fault(text, trajectory=True)
    assert p.error_code == "NON_FINITE_COORDINATE"
    assert p.message.startswith("line 8: ")
    assert p.offending_atom_indices == (1,)


def test_us10_read_xyz_rejects_two_frames_and_names_the_trajectory_reader():
    p = _xyz_fault(TRAJ)
    assert p.error_code == "XYZ_PARSE_ERROR"
    assert p.message.startswith("line 7: ")
    assert "read_xyz_trajectory" in p.message
    assert _xyz_fault("1\n\nH 0 0 0\n2\n\nH 0 0 0\nH 0 0 1\n").message.startswith(
        "line 4: "
    )


def test_us10_charge_and_multiplicity_are_read_only_before_the_title():
    a = read_xyz(
        "1\ncharge=1 multiplicity=2 title=x charge=9 multiplicity=0\nH 0 0 0\n"
    )
    assert (a.charge, a.multiplicity) == (1, 2)
    assert dict(a.provenance) == {"title": "x charge=9 multiplicity=0"}
    b = read_xyz("1\ntitle=charge=5 multiplicity=7\nH 0 0 0\n")
    assert (b.charge, b.multiplicity) == (0, 1)
    assert b.provenance["xyz_comment"] == "title=charge=5 multiplicity=7"


def test_us10_comment_tokens_need_a_word_boundary_and_exact_case():
    a = read_xyz("1\nxcharge=5 Multiplicity=4 net charge=2\nH 0 0 0\n")
    assert (a.charge, a.multiplicity) == (2, 1)
    assert a.provenance["xyz_multiplicity_source"] == "default"
    assert "xyz_charge_source" not in a.provenance


def test_us10_provenance_markers_follow_the_missing_tokens():
    only_charge = read_xyz("1\ncharge=2\nH 0 0 0\n")
    assert dict(only_charge.provenance) == {
        "xyz_comment": "charge=2",
        "xyz_multiplicity_source": "default",
    }
    only_mult = read_xyz("1\nmultiplicity=3\nH 0 0 0\n")
    assert (only_mult.charge, only_mult.multiplicity) == (0, 3)
    assert only_mult.provenance["xyz_charge_source"] == "default"
    both = read_xyz(
        "1\nmultiplicity=3 charge=+1\nH 0 0 0\n"
    )  # not the writer's exact form
    assert (both.charge, both.multiplicity) == (1, 3)
    assert dict(both.provenance) == {"xyz_comment": "multiplicity=3 charge=+1"}


@pytest.mark.parametrize(
    "comment",
    [
        "charge=+1 multiplicity=1",
        "charge=01 multiplicity=1",
        "charge=-0 multiplicity=1",
        "charge=0  multiplicity=1",
    ],
)
def test_us10_near_miss_comments_are_not_writer_form(comment):
    a = read_xyz(f"1\n{comment}\nH 0 0 0\n")
    assert a.provenance["xyz_comment"] == comment
    assert "title" not in a.provenance


# R9: nothing bare escapes


def test_r9_text_versus_path_and_no_bare_exceptions(tmp_path):
    with pytest.raises(ChemKitError) as ei:
        read_xyz(str(tmp_path / "missing.xyz"))
    assert ei.value.payload.error_code == "IO_ERROR"
    with pytest.raises(ChemKitError) as ei:
        read_xyz_trajectory(tmp_path / "missing.xyz")
    assert ei.value.payload.error_code == "IO_ERROR"
    with pytest.raises(ChemKitError) as ei:  # a directory
        read_xyz(tmp_path)
    assert ei.value.payload.error_code == "IO_ERROR"
    with pytest.raises(ChemKitError) as ei:  # one line, no newline: a path, never text
        read_xyz("1")
    assert ei.value.payload.error_code == "IO_ERROR"
    with pytest.raises(ChemKitError) as ei:  # NUL in a path
        read_xyz("bad\x00name.xyz")
    assert ei.value.payload.error_code == "IO_ERROR"
    with pytest.raises(ChemKitError) as ei:
        write_xyz(_water(), "bad\x00name.xyz")
    assert ei.value.payload.error_code == "IO_ERROR"


@pytest.mark.parametrize("bad", [None, 3, b"1\n\nH 0 0 0\n", ["1"], 1.5])
def test_r9_non_text_non_path_input_is_io_error(bad):
    assert _xyz_fault(bad).error_code == "IO_ERROR"
    assert _xyz_fault(bad, trajectory=True).error_code == "IO_ERROR"


def test_r9_cr_only_text_is_text_not_a_path():
    assert read_xyz("1\r\rH 0 0 0\r").symbols == ("H",)


def test_r9_invalid_utf8_names_the_byte_offset_and_line(tmp_path):
    f = tmp_path / "bad.xyz"
    f.write_bytes(b"1\ncomment\nH 0 0 \xff\n")
    p = _xyz_fault(f)
    assert p.error_code == "XYZ_PARSE_ERROR"
    assert "byte offset 16" in p.message
    assert p.message.startswith("line 3: ")
    g = tmp_path / "utf16.xyz"
    g.write_bytes(WATER.encode("utf-16"))
    assert _xyz_fault(g).error_code == "XYZ_PARSE_ERROR"


def test_r9_nul_inside_file_content_is_a_parse_error_not_a_crash(tmp_path):
    f = tmp_path / "nul.xyz"
    f.write_bytes(b"1\ncomment\nH 0 0 0\x00\n")
    assert _xyz_fault(f).error_code == "XYZ_PARSE_ERROR"
    assert _xyz_fault("1\ncomment\nH\x00 0 0 0\n").error_code == "XYZ_PARSE_ERROR"


@pytest.mark.parametrize(
    "text",
    ["1\n\nH 0 0 0\n", "2\r\n\r\nH 0 0 0\r\nHe 0 0 1\r\n", "\ufeff1\n\nh 1 2 3\n"],
)
def test_r12_read_does_not_build_before_the_count_check(text):
    assert read_xyz_trajectory(text)[0].n_atoms in (1, 2)
    big = "99999999\n\n" + "H 0 0 0\n" * 3
    assert _xyz_fault(big).message.startswith("line 1: ")


def test_r9_digit_free_paths_and_fuzzed_text_only_raise_chemkiterror():
    rng = np.random.default_rng(11)
    alphabet = list("0123456789 .+-eE\n\r\tHCOnaif=cgmutl")
    for _ in range(600):
        text = "".join(rng.choice(alphabet, size=int(rng.integers(0, 60))).tolist())
        for reader in (read_xyz, read_xyz_trajectory):
            try:
                reader(text if ("\n" in text or "\r" in text) else text + "\n")
            except ChemKitError:
                pass


# US11: writing


def test_us11_exact_form_and_defaults():
    a = ChemicalAsset.from_symbols(
        ["O", "Cl", "H"],
        [(0, 0, 0.1), (1.5, -2, 3), (-0.7, 0.25, 1e-10)],
        charge=-1,
        multiplicity=2,
        provenance={"title": "my title", "k": "v"},
    )
    assert write_xyz(a) == (
        "3\n"
        "charge=-1 multiplicity=2 title=my title\n"
        "O  0.0000000000 0.0000000000 0.1000000000\n"
        "Cl 1.5000000000 -2.0000000000 3.0000000000\n"
        "H  -0.7000000000 0.2500000000 0.0000000001\n"
    )
    assert write_xyz(_water(), decimals=2) == (
        "3\ncharge=0 multiplicity=1\nO  0.00 0.00 0.00\nH  0.96 0.00 0.00\nH  -0.24 0.93 0.00\n"
    )
    assert write_xyz(_water(), decimals=0).splitlines()[2] == "O  0 0 0"


@pytest.mark.parametrize(
    ("value", "text"),
    [
        (-0.0, "0.0000000000"),
        (-1e-12, "0.0000000000"),
        (-4e-11, "0.0000000000"),
        (-5e-11 * 0.99, "0.0000000000"),
        (-1e-10, "-0.0000000001"),
        (-6e-11, "-0.0000000001"),
        (0.0, "0.0000000000"),
        (-1.25, "-1.2500000000"),
    ],
)
def test_us11_sign_of_zero_is_normalised_after_formatting(value, text):
    a = ChemicalAsset.from_symbols(["H"], [(value, value, value)])
    assert write_xyz(a).splitlines()[2] == f"H  {text} {text} {text}"


def test_us11_sign_normalisation_at_every_decimals_setting():
    a = ChemicalAsset.from_symbols(["H"], [(-0.0, -1e-30, -0.4)])
    for d in range(18):
        row = write_xyz(a, decimals=d).splitlines()[2]
        assert "-0" not in row.split(None, 2)[1] and "-0" not in row.split()[2]
    assert write_xyz(a, decimals=0).splitlines()[2] == "H  0 0 0"  # -0.4 rounds to "-0"


def test_us11_deterministic_endings_and_trailing_newline():
    for make in XYZ_ASSETS.values():
        a = make()
        text = write_xyz(a)
        assert text == write_xyz(a) == write_xyz(make())
        assert text.endswith("\n") and not text.endswith("\n\n")
        assert "\r" not in text


@pytest.mark.parametrize("name", XYZ_ASSETS)
def test_us11_write_read_write_is_byte_identical(name):
    a = XYZ_ASSETS[name]()
    first = write_xyz(a)
    second = write_xyz(read_xyz(first))
    assert second == first
    assert write_xyz(read_xyz(second)) == first
    for d in (0, 3, 10, 12, 15):
        assert write_xyz(read_xyz(write_xyz(a, decimals=d)), decimals=d) == write_xyz(
            a, decimals=d
        )


@pytest.mark.parametrize("name", XYZ_ASSETS)
def test_us11_round_trip_recovers_asset_within_half_a_tenth_of_a_picometre(name):
    a = XYZ_ASSETS[name]()
    b = read_xyz(write_xyz(a))
    assert b.symbols == a.symbols and b.atomic_numbers == a.atomic_numbers
    assert (b.charge, b.multiplicity) == (a.charge, a.multiplicity)
    assert b.provenance.get("title") == a.provenance.get("title")
    assert np.max(np.abs(b.coords_array() - a.coords_array())) <= 0.5e-10 + 1e-14
    assert b.bonds == () and b.atom_map_ids is None


def test_us11_round_trip_of_writer_output_keeps_only_the_title():
    b = read_xyz(write_xyz(_rich()))
    assert dict(b.provenance) == {"title": "water"}


@pytest.mark.parametrize(
    "title",
    ["run charge=2", "charge=5 multiplicity=7", "a title=b", "title=", "", "ünï 水 ✓"],
)
def test_us11_awkward_titles_round_trip_unchanged(title):
    a = ChemicalAsset(**_kw(charge=1, multiplicity=2, provenance={"title": title}))
    b = read_xyz(write_xyz(a))
    assert b.provenance["title"] == title
    assert (b.charge, b.multiplicity) == (1, 2)
    assert write_xyz(b) == write_xyz(a)


@pytest.mark.parametrize(
    "title",
    [
        "a\nb",
        "a\rb",
        "a\tb",
        "\x00",
        "x\x1b[0m",
        " lead",
        "trail ",
        "a\u2028b",
        "\u00a0nb",
        "\ud800",
        "\ufeffx",
        "\x85",
    ],
)
def test_us11_unwritable_titles_raise_xyz_write_error(title):
    a = ChemicalAsset(**_kw(provenance={"title": title}))
    with pytest.raises(ChemKitError) as ei:
        write_xyz(a)
    assert ei.value.payload.error_code == "XYZ_WRITE_ERROR"


def test_us11_printable_whitespace_is_only_the_ascii_space():
    # the writer's title rule relies on this: reading trims trailing whitespace of every kind
    offenders = [
        c for c in map(chr, range(0x110000)) if c.isprintable() and c.isspace()
    ]
    assert offenders == [" "]


@pytest.mark.parametrize(
    "decimals", [True, False, -1, 18, 100, 1.5, 10.0, "10", None, (10,)]
)
def test_us11_bad_decimals_raise_xyz_write_error(decimals):
    with pytest.raises(ChemKitError) as ei:
        write_xyz(_water(), decimals=decimals)
    assert ei.value.payload.error_code == "XYZ_WRITE_ERROR"


@pytest.mark.parametrize(
    "bad", [None, "3\n\nH 0 0 0", {"symbols": ["H"]}, np.zeros((1, 3))]
)
def test_us11_a_non_asset_raises_xyz_write_error(bad):
    with pytest.raises(ChemKitError) as ei:
        write_xyz(bad)
    assert ei.value.payload.error_code == "XYZ_WRITE_ERROR"


def test_us11_decimals_range_ends_write_and_read_back():
    for d in (0, 17):
        a = _water()
        assert read_xyz(write_xyz(a, decimals=d)).symbols == a.symbols


def test_us11_writes_a_utf8_file_atomically_and_returns_the_text(tmp_path):
    a = ChemicalAsset(**_kw(provenance={"title": "ünï 水"}))
    f = tmp_path / "out.xyz"
    f.write_text("old content", encoding="utf-8")
    text = write_xyz(a, f)
    assert f.read_bytes() == text.encode("utf-8")
    assert b"\r" not in f.read_bytes()
    assert read_xyz(f) == read_xyz(text)
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "out.xyz"
    ]  # no temp file left
    assert write_xyz(a, str(tmp_path / "second.xyz")) == text
    assert write_xyz(a, decimals=4, path=tmp_path / "third.xyz").startswith("3\n")


def test_us11_a_failed_write_leaves_the_target_and_no_temp_file(tmp_path):
    f = tmp_path / "keep.xyz"
    f.write_text("keep", encoding="utf-8")
    with pytest.raises(ChemKitError) as ei:
        write_xyz(_water(), tmp_path / "no_such_dir" / "x.xyz")
    assert ei.value.payload.error_code == "IO_ERROR"
    bad = ChemicalAsset(**_kw(provenance={"title": "a\nb"}))
    with pytest.raises(ChemKitError):
        write_xyz(bad, f)
    assert f.read_text(encoding="utf-8") == "keep"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["keep.xyz"]
    with pytest.raises(ChemKitError) as ei:  # the target is a directory: replace fails
        write_xyz(_water(), tmp_path)
    assert ei.value.payload.error_code == "IO_ERROR"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["keep.xyz"]


def test_us11_written_file_mode_follows_the_umask(tmp_path):
    f = tmp_path / "m.xyz"
    write_xyz(_water(), f)
    plain = tmp_path / "plain.txt"
    plain.write_text("x")
    assert (f.stat().st_mode & 0o777) == (plain.stat().st_mode & 0o777)


def test_us11_random_assets_and_titles_always_read_back():
    rng = np.random.default_rng(5)
    chars = list("abc XYZ019=_-.,;:()[]{}'\"/\\<>|!?#$%^&*+~`ünï水✓") + [
        "title=",
        " title=",
    ]
    for k in range(200):
        n = int(rng.integers(1, 9))
        coords = rng.normal(0, 10.0 ** int(rng.integers(-12, 3)), size=(n, 3))
        coords[rng.random((n, 3)) < 0.2] *= -1e-3
        title = "".join(
            rng.choice(chars, size=int(rng.integers(0, 14))).tolist()
        ).strip()
        a = ChemicalAsset.from_symbols(
            ["C"] * n,
            coords,
            charge=int(rng.integers(-5, 6)),
            multiplicity=int(rng.integers(1, 8)),
            provenance={"title": title} if k % 3 else {},
        )
        d = int(rng.integers(0, 18))
        text = write_xyz(a, decimals=d)
        b = read_xyz(text)
        assert (b.charge, b.multiplicity, b.symbols) == (
            a.charge,
            a.multiplicity,
            a.symbols,
        )
        assert b.provenance.get("title") == a.provenance.get("title")
        assert write_xyz(b, decimals=d) == text


# Public exports


def test_public_exports_match_on_both_levels():
    import eta_chemkit
    from eta_chemkit import core

    names = {
        "ChemicalAsset",
        "Bond",
        "IndexPermutation",
        "ChemKitError",
        "ErrorPayload",
        "ErrorCode",
        "ERROR_CODES",
        "FrozenMap",
        "covalent_radius",
        "read_xyz",
        "read_xyz_trajectory",
        "write_xyz",
    }
    validators_names = {
        "PROFILES",
        "ValidationReport",
        "preflight",
        "diff_topology",
        "TopologyDiffResult",
        "TIERS",
        "graph_key",
    }
    assert set(core.__all__) == names
    v050_names = {
        "CalculationRecord",
        "append_jsonl",
        "read_jsonl",
        "XtbRunner",
        "PyscfRunner",
    }
    assert set(eta_chemkit.__all__) == names | validators_names | v050_names
    for module in (eta_chemkit, core):
        assert all(hasattr(module, n) for n in names)
    assert eta_chemkit.ChemicalAsset is ChemicalAsset is core.ChemicalAsset
    assert eta_chemkit.read_xyz is read_xyz
    assert eta_chemkit.ERROR_CODES is ERROR_CODES
    assert eta_chemkit.__version__ == "0.5.0"


def test_version_equals_the_installed_metadata_version():
    from importlib.metadata import version

    import eta_chemkit as ck

    assert ck.__version__ == version("eta-chemkit")


def test_public_names_work_from_the_top_level_only():
    import eta_chemkit as ck

    a = ck.read_xyz(ck.write_xyz(ck.ChemicalAsset.from_symbols(["H"], [(0, 0, 1)])))
    assert isinstance(a, ck.ChemicalAsset)
    with pytest.raises(ck.ChemKitError):
        ck.read_xyz("0\n\n")


# R12: informational timings (recorded, never asserted against a budget)


def test_r12_import_time_and_thousand_frame_read_time(record_property, tmp_path):
    out = subprocess.run(
        [sys.executable, "-X", "importtime", "-c", "import eta_chemkit"],
        capture_output=True,
        text=True,
        check=True,
    )
    cumulative = [
        int(line.split("|")[1])
        for line in out.stderr.splitlines()
        if line.endswith("| eta_chemkit")
    ]
    assert cumulative
    record_property("import_eta_chemkit_ms", round(cumulative[-1] / 1000, 1))
    print(
        f"import eta_chemkit: {cumulative[-1] / 1000:.1f} ms (cumulative, incl. pydantic, numpy)"
    )

    rng = np.random.default_rng(1)
    frame = ChemicalAsset.from_symbols(
        ["C"] * 100, rng.uniform(-9, 9, size=(100, 3)), charge=0
    )
    text = write_xyz(frame) * 1000
    start = time.perf_counter()
    frames = read_xyz_trajectory(text)
    elapsed = time.perf_counter() - start
    record_property("read_seconds_1000_frames_100_atoms", round(elapsed, 3))
    print(f"read 1000 frames x 100 atoms: {elapsed:.3f} s")
    assert len(frames) == 1000 and frames[0].n_atoms == 100
    f = tmp_path / "t.xyz"
    f.write_text(text, encoding="utf-8")
    assert len(read_xyz_trajectory(f)) == 1000
