"""OPR.0.6.0.2: ``ChemicalAsset.formal_charges`` and ``ck-record/2`` (mission R4-R8, R24; US10, US11).

Nothing here needs an engine or RDKit. The two v0.5.0 JSON literals below were captured from the
code before ``formal_charges`` existed, so a change to a v0.5.0 byte fails here.
"""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.errors import ChemKitError
from eta_chemkit.core.permutations import IndexPermutation
from eta_chemkit.logging import CalculationRecord, append_jsonl, read_jsonl
from eta_chemkit.logging import records as records_module
from eta_chemkit.validators import diff_topology, graph_key

# Captured from the code at the v0.5.0 state (before this slice), not from `tests/fixtures/`.
V050_ASSET_JSON = (
    '{"symbols":["O","H","H"],"atomic_numbers":[8,1,1],'
    '"coords":[[0.0,0.0,0.0],[0.75,0.5,0.0],[-0.75,0.5,0.0]],"charge":0,"multiplicity":1,'
    '"bonds":[{"i":0,"j":1,"order":1.0},{"i":0,"j":2,"order":1.0}],'
    '"atom_map_ids":[1,2,3],"provenance":{"source":"hand"}}'
)
V050_RECORD_JSON = (
    '{"run_id":"run-1","engine":"xtb","engine_version":"6.7.1",'
    '"executable_path":"/opt/engines/xtb","command":["/opt/engines/xtb","input.xyz","--sp"],'
    '"wall_time_s":1.5,"status":"CONVERGED","energy_hartree":-76.3,"max_grad":null,'
    '"n_imag_freqs":null,"input_asset":' + V050_ASSET_JSON + ',"output_asset":null,'
    '"topology_diff":null,"errors":[],"record_schema":"ck-record/1","task":"energy",'
    '"settings":{"gfn":2,"threshold":10.0,"location_source":"argument"},'
    '"started_at":"2027-01-01T06:30:00Z","exit_code":0,"stdout_tail":"","stderr_tail":"",'
    '"scratch_dir":null,"script_sha256":null,"preflight_profile":"organic",'
    '"chemkit_version":"0.5.0"}'
)

BASE = dict(
    symbols=("O", "H", "H"),
    atomic_numbers=(8, 1, 1),
    coords=((0.0, 0.0, 0.0), (0.75, 0.5, 0.0), (-0.75, 0.5, 0.0)),
    bonds=((0, 1, 1.0), (0, 2, 1.0)),
    atom_map_ids=(1, 2, 3),
    provenance={"source": "hand"},
)


def asset(**over) -> ChemicalAsset:
    return ChemicalAsset(**{**BASE, **over})


def code_of(**over) -> str:
    with pytest.raises(ChemKitError) as info:
        asset(**over)
    return info.value.payload.error_code


def record_fields(input_asset, **over):
    base = dict(
        run_id="run-1",
        engine="xtb",
        engine_version="6.7.1",
        executable_path="/opt/engines/xtb",
        command=("/opt/engines/xtb", "input.xyz", "--sp"),
        wall_time_s=1.5,
        status="CONVERGED",
        energy_hartree=-76.3,
        max_grad=None,
        n_imag_freqs=None,
        input_asset=input_asset,
        output_asset=None,
        topology_diff=None,
        errors=(),
        task="energy",
        settings={"gfn": 2, "threshold": 10.0, "location_source": "argument"},
        started_at="2027-01-01T06:30:00Z",
        exit_code=0,
        stdout_tail="",
        stderr_tail="",
        scratch_dir=None,
        script_sha256=None,
        preflight_profile="organic",
        chemkit_version="0.5.0",
    )
    base.update(over)
    return base


def make_record(input_asset, **over) -> CalculationRecord:
    return CalculationRecord.model_validate(record_fields(input_asset, **over))


# ---- the field and its R7 faults ----------------------------------------------------------


def test_formal_charges_default_is_none_and_omitted_from_dumps():
    a = asset()
    assert a.formal_charges is None
    assert "formal_charges" not in a.model_dump()
    assert "formal_charges" not in json.loads(a.model_dump_json())


def test_valid_formal_charges_are_stored_as_a_tuple_and_dumped():
    a = asset(charge=1, formal_charges=[1, 0, 0])
    assert a.formal_charges == (1, 0, 0)
    assert a.model_dump()["formal_charges"] == (1, 0, 0)
    assert json.loads(a.model_dump_json())["formal_charges"] == [1, 0, 0]


def test_none_and_zeros_are_distinct_and_zeros_are_dumped():
    zeros = asset(formal_charges=(0, 0, 0))
    assert zeros.formal_charges == (0, 0, 0)
    assert zeros != asset()
    assert json.loads(zeros.model_dump_json())["formal_charges"] == [0, 0, 0]
    assert "formal_charges" not in json.loads(asset().model_dump_json())


def test_atom_map_ids_null_is_still_written():
    dumped = json.loads(asset(atom_map_ids=None).model_dump_json())
    assert dumped["atom_map_ids"] is None
    assert "formal_charges" not in dumped


def test_json_without_the_key_reads_as_none():
    a = ChemicalAsset.model_validate_json(V050_ASSET_JSON)
    assert a.formal_charges is None


def test_json_round_trip_with_charges():
    a = asset(charge=-1, formal_charges=(0, -1, 0))
    assert ChemicalAsset.model_validate_json(a.model_dump_json()) == a


@pytest.mark.parametrize("bad", ["abc", 3, 1.5, {0: 1}])
def test_a_non_sequence_is_a_step_0_validation_error(bad):
    with pytest.raises(ValidationError):
        asset(formal_charges=bad)


@pytest.mark.parametrize("bad", [(True, 0, 0), (0.0, 0, 0), ("0", 0, 0), (None, 0, 0)])
def test_a_non_int_element_is_a_step_0_validation_error(bad):
    with pytest.raises(ValidationError):
        asset(formal_charges=bad)


def test_wrong_length_is_length_mismatch():
    assert code_of(formal_charges=(0, 0)) == "LENGTH_MISMATCH"
    assert code_of(formal_charges=(0, 0, 0, 0)) == "LENGTH_MISMATCH"


def test_a_sum_that_differs_from_charge_is_invalid_charge_naming_both():
    with pytest.raises(ChemKitError) as info:
        asset(charge=0, formal_charges=(1, 0, 0))
    payload = info.value.payload
    assert payload.error_code == "INVALID_CHARGE"
    assert "1" in payload.message
    assert "0" in payload.message


def test_invalid_charge_step_10_runs_after_the_older_steps():
    # A step 9 fault (repeated atom map) still wins over a step 10 fault.
    assert (
        code_of(atom_map_ids=(1, 1, 2), charge=0, formal_charges=(1, 0, 0))
        == "INVALID_ATOM_MAP"
    )
    # A step 2 fault wins over step 10.
    assert code_of(charge=0, formal_charges=(1, 0)) == "LENGTH_MISMATCH"


def test_v050_faults_keep_their_old_codes():
    assert code_of(symbols=()) == "EMPTY_ASSET"
    assert code_of(atomic_numbers=(8, 1)) == "LENGTH_MISMATCH"
    assert code_of(symbols=("O", "H", "Xx")) == "INVALID_ELEMENT"
    assert code_of(atomic_numbers=(8, 1, 2)) == "SYMBOL_NUMBER_MISMATCH"
    assert code_of(charge=True) == "INVALID_CHARGE"
    assert code_of(multiplicity=0) == "INVALID_MULTIPLICITY"
    assert code_of(bonds=((0, 5, 1.0),)) == "INVALID_BOND"
    assert code_of(atom_map_ids=(1, -1, 2)) == "INVALID_ATOM_MAP"


def test_model_copy_charge_change_is_revalidated_against_the_charges():
    a = asset(charge=0, formal_charges=(0, 0, 0))
    with pytest.raises(ChemKitError) as info:
        a.model_copy(update={"charge": 1})
    assert info.value.payload.error_code == "INVALID_CHARGE"
    assert asset().model_copy(update={"charge": 1}).charge == 1  # no charges: unchanged


def test_model_copy_carries_the_charges():
    a = asset(charge=1, formal_charges=(1, 0, 0))
    assert a.model_copy(update={"provenance": {"k": "v"}}).formal_charges == (1, 0, 0)


# ---- v0.5.0 bytes (R8) --------------------------------------------------------------------


def test_the_v050_asset_literal_is_reproduced_byte_for_byte():
    a = ChemicalAsset(**BASE)
    assert a.model_dump_json() == V050_ASSET_JSON
    assert ChemicalAsset.model_validate_json(V050_ASSET_JSON).model_dump_json() == (
        V050_ASSET_JSON
    )


def test_the_v050_record_literal_is_reproduced_byte_for_byte():
    rec = make_record(ChemicalAsset(**BASE))
    assert rec.record_schema == "ck-record/1"
    assert rec.model_dump_json() == V050_RECORD_JSON
    assert CalculationRecord.model_validate_json(V050_RECORD_JSON).model_dump_json() == (
        V050_RECORD_JSON
    )


def test_a_nested_asset_without_charges_has_no_key():
    dumped = make_record(asset()).model_dump()
    assert "formal_charges" not in dumped["input_asset"]


def test_a_nested_asset_with_charges_dumps_the_key():
    rec = make_record(asset(charge=1, formal_charges=(1, 0, 0)))
    assert rec.model_dump()["input_asset"]["formal_charges"] == (1, 0, 0)
    assert json.loads(rec.model_dump_json())["input_asset"]["formal_charges"] == [1, 0, 0]


# ---- permutations (R6) --------------------------------------------------------------------


def test_apply_permutes_the_charges_and_invert_restores_them():
    a = asset(charge=1, formal_charges=(1, 0, 0), atom_map_ids=(1, 2, 3))
    perm = IndexPermutation.from_front_focus(3, [2])
    moved = perm.apply(a)
    assert moved.formal_charges == (0, 1, 0)  # atom 2 (charge 0) first; the +1 atom moves to 1
    assert moved.atom_map_ids == (3, 1, 2)
    assert perm.invert(moved) == a


def test_apply_keeps_none_as_none():
    perm = IndexPermutation.from_front_focus(3, [2])
    assert perm.apply(asset()).formal_charges is None


def test_apply_keeps_zeros_as_zeros():
    perm = IndexPermutation.from_front_focus(3, [2])
    assert perm.apply(asset(formal_charges=(0, 0, 0))).formal_charges == (0, 0, 0)


# ---- graph key and topology diff ignore the charges (R24) ---------------------------------


def test_graph_key_is_the_same_with_and_without_formal_charges():
    plain = asset(charge=1)
    charged = asset(charge=1, formal_charges=(1, 0, 0))
    for bonds in ("infer", "asset"):
        assert graph_key(plain, bonds=bonds) == graph_key(charged, bonds=bonds)
    assert graph_key(plain).startswith("ck1")


def test_diff_topology_is_the_same_with_and_without_formal_charges():
    plain = asset(charge=1)
    charged = asset(charge=1, formal_charges=(1, 0, 0))
    other = asset(charge=1, coords=((0.0, 0.0, 0.0), (0.8, 0.5, 0.0), (-0.8, 0.5, 0.0)))
    assert diff_topology(plain, other) == diff_topology(charged, other)
    assert diff_topology(charged, plain) == diff_topology(plain, plain)


# ---- ck-record/2 (R4) ---------------------------------------------------------------------


def test_the_record_schema_constants():
    assert records_module.RECORD_SCHEMA == "ck-record/1"
    assert records_module.RECORD_SCHEMAS == ("ck-record/1", "ck-record/2")


def test_a_record_with_charges_on_the_input_is_schema_2():
    rec = make_record(asset(charge=1, formal_charges=(1, 0, 0)))
    assert rec.record_schema == "ck-record/2"


def test_a_record_with_charges_only_on_the_output_is_schema_2():
    charged = asset(charge=1, formal_charges=(1, 0, 0))
    plain = asset(charge=1)
    rec = make_record(plain, task="opt", output_asset=charged)
    assert rec.record_schema == "ck-record/2"


def test_a_record_without_charges_is_schema_1_even_with_zeros_absent():
    assert make_record(asset()).record_schema == "ck-record/1"


def test_zeros_count_as_carrying_charges():
    assert make_record(asset(formal_charges=(0, 0, 0))).record_schema == "ck-record/2"


def test_a_stated_schema_1_with_charges_raises():
    with pytest.raises(ValueError):
        make_record(asset(charge=1, formal_charges=(1, 0, 0)), record_schema="ck-record/1")


def test_a_stated_schema_2_without_charges_raises():
    with pytest.raises(ValueError):
        make_record(asset(), record_schema="ck-record/2")


def test_a_stated_matching_schema_is_accepted():
    a = asset(charge=1, formal_charges=(1, 0, 0))
    assert make_record(a, record_schema="ck-record/2").record_schema == "ck-record/2"
    assert make_record(asset(), record_schema="ck-record/1").record_schema == "ck-record/1"


def test_a_schema_2_record_round_trips_through_the_log(tmp_path):
    rec = make_record(asset(charge=1, formal_charges=(1, 0, 0)))
    path = tmp_path / "log.jsonl"
    append_jsonl(rec, path)
    append_jsonl(make_record(asset(), run_id="run-2"), path)
    first, second = read_jsonl(path)
    assert first == rec
    assert first.input_asset.formal_charges == (1, 0, 0)
    assert first.record_schema == "ck-record/2"
    assert second.record_schema == "ck-record/1"


def test_the_v050_record_literal_reads_back_from_a_log(tmp_path):
    path = tmp_path / "log.jsonl"
    path.write_bytes(V050_RECORD_JSON.encode() + b"\n")
    (rec,) = read_jsonl(path)
    assert rec.record_schema == "ck-record/1"
    assert rec.input_asset.formal_charges is None


def _invalid(path) -> ChemKitError:
    with pytest.raises(ChemKitError) as info:
        read_jsonl(path)
    assert info.value.payload.error_code == "INVALID_RECORD"
    return info.value


def test_a_schema_3_line_is_refused_as_unknown_naming_its_line(tmp_path):
    future = json.loads(V050_RECORD_JSON)
    future["record_schema"] = "ck-record/3"
    path = tmp_path / "log.jsonl"
    path.write_bytes(
        V050_RECORD_JSON.encode() + b"\n" + json.dumps(future).encode() + b"\n"
    )
    err = _invalid(path)
    assert "line 2" in err.payload.message
    assert "ck-record/3" in err.payload.message


def test_a_schema_2_line_without_charges_is_refused_naming_the_schema(tmp_path):
    bad = json.loads(V050_RECORD_JSON)
    bad["record_schema"] = "ck-record/2"
    path = tmp_path / "log.jsonl"
    path.write_bytes(json.dumps(bad).encode() + b"\n")
    err = _invalid(path)
    assert "line 1" in err.payload.message
    assert "ck-record/2" in err.payload.message


def test_a_schema_2_line_with_an_unknown_field_names_the_schema(tmp_path):
    rec = make_record(asset(charge=1, formal_charges=(1, 0, 0)))
    bad = json.loads(rec.model_dump_json())
    bad["a_future_field"] = 1
    path = tmp_path / "log.jsonl"
    path.write_bytes(json.dumps(bad).encode() + b"\n")
    err = _invalid(path)
    assert "ck-record/2" in err.payload.message


def test_a_non_string_schema_is_still_refused_before_validation(tmp_path):
    bad = json.loads(V050_RECORD_JSON)
    bad["record_schema"] = 2
    path = tmp_path / "log.jsonl"
    path.write_bytes(json.dumps(bad).encode() + b"\n")
    assert "line 1" in _invalid(path).payload.message
