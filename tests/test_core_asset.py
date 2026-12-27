"""Core asset tests. Sections: slice 02 primitives (frozen, errors, elements); slice 03 asset."""

from __future__ import annotations

import copy
import json
import math
import pickle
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
    ]
)


def test_error_code_list_is_pinned_and_value_equals_name():
    assert len(ErrorCode) == 16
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
    p = ErrorPayload(error_code="EMPTY_ASSET", message="m", offending_atom_indices=(1, 2))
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
    err = ChemKitError(error_code="INVALID_ELEMENT", message="bad Xx", measured_value=1.5)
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
        ({"coords": ((NAN, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0))}, "NON_FINITE_COORDINATE"),
        ({"coords": ((0.0, 0.0, 0.0), (INF, 0.0, 0.0), (1.0, 1.0, 1.0))}, "NON_FINITE_COORDINATE"),
        ({"coords": ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, -INF, 1.0))}, "NON_FINITE_COORDINATE"),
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
        coords=((NAN, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),  # NON_FINITE_COORDINATE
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
    assert _code(symbols=(), atomic_numbers=(8,), coords=((0.0, 0.0, 0.0),)) == "EMPTY_ASSET"
    # LENGTH_MISMATCH (shape) precedes INVALID_ELEMENT.
    assert _code(symbols=("Xx", "H", "H"), coords=((0.0, 0.0),) * 3) == "LENGTH_MISMATCH"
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
    for name, value in [("charge", 5), ("symbols", ("H",)), ("provenance", {}), ("bonds", ())]:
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


@pytest.mark.parametrize("dtype", [np.float64, np.float32, np.int64, np.int32, np.uint8])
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
    a = ChemicalAsset.from_symbols(["O", "H", "H"], np.zeros((3, 3)), charge=1, multiplicity=2)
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
