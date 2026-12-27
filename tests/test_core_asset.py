"""Core asset tests. Section: slice 02 primitives (frozen, errors, elements)."""

from __future__ import annotations

import copy
import json
import pickle
from collections.abc import Mapping
from types import MappingProxyType

import pytest
from pydantic import ValidationError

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
