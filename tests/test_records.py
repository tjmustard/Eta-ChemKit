"""OPR.0.5.0.1: the five new error codes, CalculationRecord, and the strict JSONL log (R1, R2, R13).

Nothing here needs an engine. Every record is built from the project's own water fixture.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import _validator_fixtures as fx
import pytest
from pydantic import ValidationError

from eta_chemkit.core.errors import ChemKitError, ErrorCode, ErrorPayload
from eta_chemkit.logging import (
    STATUSES,
    CalculationRecord,
    append_jsonl,
    read_jsonl,
)
from eta_chemkit.logging import records as records_module
from eta_chemkit.validators import diff_topology

WATER = fx.to_asset(fx.h2o())
STARTED = "2027-01-01T06:30:00Z"

# Every code a runner outcome can own (R1). PREFLIGHT_FAILED carries none of them.
RUNNER_OUTCOME_CODES = {
    "MISSING_OPTIONAL_BACKEND",
    "SCF_FAILED",
    "TIMEOUT",
    "MAX_STEPS",
    "RUNTIME_ERROR",
    "ENGINE_OUTPUT_UNPARSEABLE",
    "INVALID_RUNNER_INPUT",
}

# R1's table: status -> the ERROR codes it may carry (PREFLIGHT_FAILED handled separately).
ALLOWED = {
    "SCF_FAILED": {"SCF_FAILED"},
    "MAX_STEPS": {"MAX_STEPS"},
    "TIMEOUT": {"TIMEOUT"},
    "MISSING_OPTIONAL_BACKEND": {"MISSING_OPTIONAL_BACKEND"},
    "RUNTIME_ERROR": {"RUNTIME_ERROR", "ENGINE_OUTPUT_UNPARSEABLE"},
    "PREFLIGHT_FAILED": {c.value for c in ErrorCode} - RUNNER_OUTCOME_CODES,
}


def _payload(code, severity="ERROR"):
    return ErrorPayload(error_code=code, severity=severity, message=f"{code} happened")


def _fields(**over):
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
        input_asset=WATER,
        output_asset=None,
        topology_diff=None,
        errors=(),
        task="energy",
        settings={"gfn": 2, "threshold": 10.0, "location_source": "argument"},
        started_at=STARTED,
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


def make(**over):
    return CalculationRecord.model_validate(_fields(**over))


def failing(status, *codes, **over):
    fields = dict(
        status=status,
        energy_hartree=None,
        exit_code=1,
        errors=tuple(_payload(c) for c in codes),
    )
    fields.update(over)
    return make(**fields)


def opt_pair():
    out = WATER
    return out, diff_topology(WATER, out, search_budget=1000)


# ---- the five codes and their pins (R2) ------------------------------------------------


def test_five_new_codes_are_appended_in_order_and_the_count_is_52():
    names = [m.name for m in ErrorCode]
    assert names[46:52] == [
        "TOPOLOGY_SEARCH_LIMIT",
        "MAX_STEPS",
        "RUNTIME_ERROR",
        "ENGINE_OUTPUT_UNPARSEABLE",
        "INVALID_RUNNER_INPUT",
        "INVALID_RECORD",
    ]
    assert all(m.value == m.name for m in ErrorCode)
    assert len(ErrorCode) == 56
    assert "PREFLIGHT_FAILED" not in {m.name for m in ErrorCode}


# ---- US1: every status round-trips; R1's table ----------------------------------------


def _one_of_each_status():
    out, diff = opt_pair()
    return [
        make(),
        failing("SCF_FAILED", "SCF_FAILED"),
        failing("MAX_STEPS", "MAX_STEPS", task="opt", output_asset=out, topology_diff=diff),
        failing("TIMEOUT", "TIMEOUT"),
        failing("MISSING_OPTIONAL_BACKEND", "MISSING_OPTIONAL_BACKEND", exit_code=None),
        failing("RUNTIME_ERROR", "RUNTIME_ERROR"),
        failing("PREFLIGHT_FAILED", "NUCLEAR_CLASH", exit_code=None),
    ]


def test_statuses_tuple_is_pinned():
    assert STATUSES == (
        "CONVERGED",
        "SCF_FAILED",
        "MAX_STEPS",
        "TIMEOUT",
        "MISSING_OPTIONAL_BACKEND",
        "RUNTIME_ERROR",
        "PREFLIGHT_FAILED",
    )


def test_a_record_of_every_status_round_trips_through_json():
    records = _one_of_each_status()
    assert [r.status for r in records] == list(STATUSES)
    for r in records:
        again = CalculationRecord.model_validate_json(r.model_dump_json())
        assert again == r
        assert again.status == r.status


def test_opt_converged_round_trips_with_output_and_diff():
    out, diff = opt_pair()
    r = make(task="opt", output_asset=out, topology_diff=diff)
    assert CalculationRecord.model_validate_json(r.model_dump_json()) == r


def test_package_all_is_pinned():
    import eta_chemkit.logging as pkg

    assert pkg.__all__ == ["CalculationRecord", "STATUSES", "append_jsonl", "read_jsonl"]


@pytest.mark.parametrize("status", sorted(ALLOWED))
def test_r1_every_allowed_code_constructs_and_every_other_is_rejected(status):
    for code in (m.value for m in ErrorCode):
        over = {"task": "opt"} if status == "MAX_STEPS" else {}
        if code in ALLOWED[status]:
            failing(status, code, **over)
        else:
            with pytest.raises(ValueError):
                failing(status, code, **over)


def test_r1_preflight_failed_accepts_preflights_own_codes_but_not_the_seven_runner_codes():
    for code in ("NUCLEAR_CLASH", "CHARGE_MULTIPLICITY_MISMATCH", "REPORT_TRUNCATED", "IO_ERROR"):
        failing("PREFLIGHT_FAILED", code)
    with pytest.raises(ValueError):
        failing("PREFLIGHT_FAILED", "TIMEOUT")  # the named example from the SPEC
    for code in RUNNER_OUTCOME_CODES:
        with pytest.raises(ValueError):
            failing("PREFLIGHT_FAILED", code)


def test_r1_runtime_error_record_with_unparseable_only_is_valid():
    r = failing("RUNTIME_ERROR", "ENGINE_OUTPUT_UNPARSEABLE")
    assert r.status == "RUNTIME_ERROR"


def test_r1_converged_with_two_warnings_is_valid():
    r = make(
        errors=(
            _payload("TOPOLOGY_SEARCH_LIMIT", "WARNING"),
            _payload("IO_ERROR", "WARNING"),
        )
    )
    assert r.status == "CONVERGED"


def test_r1_converged_rejects_any_error_payload_and_needs_an_energy():
    for code in ("SCF_FAILED", "TIMEOUT", "NUCLEAR_CLASH", "IO_ERROR"):
        with pytest.raises(ValueError):
            make(errors=(_payload(code),))
    with pytest.raises(ValueError):
        make(energy_hartree=None)


@pytest.mark.parametrize("status", sorted(ALLOWED))
def test_r1_every_non_converged_status_needs_an_error_payload(status):
    over = {"task": "opt"} if status == "MAX_STEPS" else {}
    with pytest.raises(ValueError):
        failing(status, **over)
    with pytest.raises(ValueError):  # a WARNING or an INFO alone is not enough
        make(
            status=status,
            energy_hartree=None,
            errors=(_payload("TOPOLOGY_SEARCH_LIMIT", "WARNING"), _payload("IO_ERROR", "INFO")),
            **over,
        )


def test_r1_warnings_and_infos_are_allowed_under_every_status():
    for status, codes in ALLOWED.items():
        code = sorted(codes)[0]
        over = {"task": "opt"} if status == "MAX_STEPS" else {}
        r = make(
            status=status,
            energy_hartree=None,
            errors=(
                _payload(code),
                _payload("TOPOLOGY_SEARCH_LIMIT", "WARNING"),
                _payload("IO_ERROR", "INFO"),
            ),
            **over,
        )
        assert r.status == status


# ---- the other invariants --------------------------------------------------------------


def test_opt_converged_needs_an_output_asset_with_the_same_symbols_in_order():
    out, diff = opt_pair()
    with pytest.raises(ValueError):
        make(task="opt")  # no output_asset
    other = fx.to_asset(fx._mapping(["H", "O", "H"], [1, 8, 1], fx.h2o()["coords"]))
    with pytest.raises(ValueError):
        make(task="opt", output_asset=other, topology_diff=diff)
    fewer = fx.to_asset(fx.ch3())
    with pytest.raises(ValueError):
        make(task="opt", output_asset=fewer)
    assert make(task="opt", output_asset=out).output_asset == out


def test_output_asset_only_for_opt():
    out, _ = opt_pair()
    for task in ("energy", "gradient", "hess"):
        with pytest.raises(ValueError):
            make(task=task, output_asset=out)


def test_topology_diff_only_with_output_asset():
    _, diff = opt_pair()
    with pytest.raises(ValueError):
        make(task="opt", topology_diff=diff)  # neither an output asset nor a valid opt
    with pytest.raises(ValueError):
        failing("SCF_FAILED", "SCF_FAILED", topology_diff=diff)


def test_n_imag_freqs_only_for_hess():
    assert make(task="hess", n_imag_freqs=0).n_imag_freqs == 0
    assert make(task="hess", n_imag_freqs=2).n_imag_freqs == 2
    for task in ("energy", "gradient"):
        with pytest.raises(ValueError):
            make(task=task, n_imag_freqs=0)
    with pytest.raises(ValueError):
        make(task="hess", n_imag_freqs=-1)


def test_errors_must_be_ordered_error_warning_info():
    e, w, i = (
        _payload("NUCLEAR_CLASH"),
        _payload("IO_ERROR", "WARNING"),
        _payload("IO_ERROR", "INFO"),
    )
    base = dict(status="PREFLIGHT_FAILED", energy_hartree=None)
    make(errors=(e, w, i), **base)
    make(errors=(e, e, w, w, i), **base)
    for bad in ((w, e), (i, e), (i, w, e), (e, i, w)):
        with pytest.raises(ValueError):
            make(errors=bad, **base)


@pytest.mark.parametrize(
    "field, value",
    [
        ("wall_time_s", -0.1),
        ("wall_time_s", float("nan")),
        ("wall_time_s", float("inf")),
        ("energy_hartree", float("nan")),
        ("energy_hartree", float("inf")),
        ("max_grad", -1.0),
        ("max_grad", float("nan")),
        ("max_grad", float("inf")),
        ("run_id", ""),
        ("run_id", "x" * 65),
        ("run_id", "has space"),
        ("run_id", "a/b"),
        ("started_at", "2027-01-01T06:30:00"),
        ("started_at", "2027-01-01 06:30:00Z"),
        ("started_at", "2027-01-01T06:30:00.5Z"),
        ("started_at", "2027-13-01T06:30:00Z"),
        ("record_schema", "ck-record/2"),
        ("chemkit_version", 5),
        ("engine", "orca"),
        ("task", "ts"),
        ("status", "DONE"),
    ],
)
def test_per_field_rules(field, value):
    with pytest.raises(ValueError):
        make(**{field: value})


def test_per_field_rules_accept_the_edges():
    assert make(wall_time_s=0.0).wall_time_s == 0.0
    assert make(run_id="a" * 64).run_id == "a" * 64
    assert make(run_id="A.b_c-9").run_id == "A.b_c-9"
    assert make(max_grad=0.0, task="gradient").max_grad == 0.0
    assert make().record_schema == "ck-record/1"


def test_non_finite_setting_float_is_rejected():
    with pytest.raises(ValueError):
        make(settings={"x": float("nan")})
    with pytest.raises(ValueError):
        make(settings={"x": float("inf")})


def test_record_is_immutable_and_forbids_extra_fields():
    r = make()
    with pytest.raises(ValidationError):
        r.status = "TIMEOUT"
    with pytest.raises(ValidationError):
        CalculationRecord.model_validate(_fields(surprise=1))
    with pytest.raises(TypeError):
        r.settings["gfn"] = 1
    assert hash(r.settings) == hash(make().settings)


def test_settings_int_float_and_bool_types_survive_a_round_trip():
    r = make(settings={"n": 2, "x": 1.0, "flag": True, "name": "organic"})
    again = CalculationRecord.model_validate_json(r.model_dump_json())
    assert again == r
    for key, kind in (("n", int), ("x", float), ("flag", bool), ("name", str)):
        assert type(again.settings[key]) is kind


# ---- v0.7.1: settings keep their runtime types through JSON, python mode and the JSONL log ----

_MIXED = {"n": 2, "x": 1.0, "flag": True, "off": False, "name": "organic"}

_TYPE_MAPS = [
    {"t": True},
    {"f": False},
    {"z": 0, "o": 1, "x": 1.0, "b": True},
    {"nz": -0.0},
    {"big": 1e16},
    {"tiny": 5e-324},
    {"imax": 2**63 - 1, "imin": -(2**63)},
    {"s1": "1", "st": "true"},
    _MIXED,
]


def _assert_same_types(got, want):
    assert list(got) == list(want)
    for key, value in want.items():
        assert type(got[key]) is type(value), key
        assert repr(got[key]) == repr(value), key


def _json_literals(text):
    """The ``settings`` object of a dumped record, each number kept as its literal text."""
    return json.loads(
        text,
        parse_int=lambda lit: ("int", lit),
        parse_float=lambda lit: ("float", lit),
    )["settings"]


@pytest.mark.parametrize("settings", _TYPE_MAPS)
def test_settings_json_literals_and_read_back_types(settings):
    r = make(settings=settings)
    dumped = r.model_dump_json()
    literals = _json_literals(dumped)
    assert list(literals) == list(settings)
    for key, value in settings.items():
        lit = literals[key]
        if isinstance(value, bool):
            assert lit is value, key  # the JSON literal true or false, never 1.0 or 0.0
        elif isinstance(value, int):
            assert lit == ("int", str(value)), key  # no decimal point, no exponent
        elif isinstance(value, float):
            kind, text = lit
            assert kind == "float", key  # a float literal has a point or an exponent
            assert repr(float(text)) == repr(value), key
        else:
            assert lit == value, key
    again = CalculationRecord.model_validate_json(dumped)
    assert again == r
    _assert_same_types(again.settings, settings)


def test_settings_python_mode_keeps_each_type():
    r = make(settings=_MIXED)
    dumped = r.model_dump()["settings"]
    assert isinstance(dumped, dict)
    _assert_same_types(dumped, _MIXED)


def test_settings_keep_their_types_through_the_jsonl_log(tmp_path):
    path = tmp_path / "log.jsonl"
    r = make(settings=_MIXED)
    append_jsonl(r, path)
    line = path.read_text(encoding="utf-8")
    assert '"settings":{"n":2,"x":1.0,"flag":true,"off":false,"name":"organic"}' in line
    (again,) = read_jsonl(path)
    assert again == r
    _assert_same_types(again.settings, _MIXED)


def test_an_old_floor_line_with_a_bool_written_as_1_0_reads_back_as_a_float(tmp_path):
    # Lines written on Pydantic 2.6.0 before v0.7.1 hold "flag":1.0 for a bool (R8).
    path = tmp_path / "log.jsonl"
    append_jsonl(make(settings={"flag": True}), path)
    line = path.read_text(encoding="utf-8")
    old = line.replace('"flag":true', '"flag":1.0')
    assert old != line
    path.write_text(old, encoding="utf-8")
    (again,) = read_jsonl(path)
    assert type(again.settings["flag"]) is float
    assert again.settings["flag"] == 1.0


def test_enum_members_in_settings_are_accepted_and_stored_as_their_plain_type():
    # Measured on Pydantic 2.6.0 (floor) and 2.14.4 (locked): strict validation accepts an
    # IntEnum and a StrEnum member and stores the plain int and str; both envs agree.
    import enum

    class Level(enum.IntEnum):
        THREE = 3

    class Tag(enum.StrEnum):
        ALPHA = "alpha"

    r = make(settings={"level": Level.THREE, "tag": Tag.ALPHA})
    assert type(r.settings["level"]) is int and type(r.settings["tag"]) is str
    dumped = r.model_dump_json()
    assert '"settings":{"level":3,"tag":"alpha"}' in dumped
    again = CalculationRecord.model_validate_json(dumped)
    assert type(again.settings["level"]) is int and type(again.settings["tag"]) is str
    assert again == r


# ---- US2: append_jsonl and read_jsonl (R13) -------------------------------------------


def test_append_creates_the_file_and_writes_exactly_one_terminated_line(tmp_path):
    path = tmp_path / "log.jsonl"
    r = make()
    append_jsonl(r, path)
    data = path.read_bytes()
    assert data.endswith(b"\n") and data.count(b"\n") == 1
    assert json.loads(data)["run_id"] == "run-1"
    mask = os.umask(0)
    os.umask(mask)
    assert path.stat().st_mode & 0o777 == 0o644 & ~mask
    assert read_jsonl(path) == (r,)


def test_two_records_read_back_in_order(tmp_path):
    path = tmp_path / "log.jsonl"
    a, b = make(run_id="first"), make(run_id="second", wall_time_s=9.0)
    append_jsonl(a, str(path))
    append_jsonl(b, path)
    got = read_jsonl(path)
    assert isinstance(got, tuple)
    assert got == (a, b)


def test_an_empty_file_reads_as_an_empty_tuple(tmp_path):
    path = tmp_path / "empty.jsonl"
    path.write_bytes(b"")
    assert read_jsonl(path) == ()


@pytest.mark.parametrize("bad", [None, {"run_id": "x"}, "text", 3, make().model_dump_json()])
def test_append_refuses_anything_but_a_calculation_record(tmp_path, bad):
    path = tmp_path / "log.jsonl"
    with pytest.raises(ChemKitError) as info:
        append_jsonl(bad, path)
    assert info.value.payload.error_code == "INVALID_RECORD"
    assert not path.exists()


_APPENDER = """
import sys
from eta_chemkit.logging import CalculationRecord, append_jsonl
tag, path, template = sys.argv[1], sys.argv[2], sys.argv[3]
base = CalculationRecord.model_validate_json(open(template).read())
for i in range(50):
    append_jsonl(base.model_copy(update={"run_id": f"{tag}-{i}"}), path)
"""


def test_two_processes_appending_fifty_each_give_one_hundred_parseable_lines(tmp_path):
    template = tmp_path / "template.json"
    template.write_text(make().model_dump_json())
    log = tmp_path / "shared.jsonl"
    procs = [
        subprocess.Popen(
            [sys.executable, "-I", "-c", _APPENDER, tag, str(log), str(template)],
            stderr=subprocess.PIPE,
            text=True,
        )
        for tag in ("a", "b")
    ]
    for p in procs:
        _, err = p.communicate(timeout=60)
        assert p.returncode == 0, err
    records = read_jsonl(log)
    assert len(records) == 100
    ids = [r.run_id for r in records]
    for tag in ("a", "b"):
        assert [i for i in ids if i.startswith(tag)] == [f"{tag}-{n}" for n in range(50)]


def _invalid(path):
    with pytest.raises(ChemKitError) as info:
        read_jsonl(path)
    assert info.value.payload.error_code == "INVALID_RECORD"
    return info.value


def _write(path, *lines, end=b"\n"):
    path.write_bytes(b"\n".join(lines) + end)
    return path


GOOD = make().model_dump_json().encode()


def test_malformed_json_names_its_line(tmp_path):
    err = _invalid(_write(tmp_path / "x.jsonl", GOOD, GOOD, b"{not json"))
    assert "line 3" in err.payload.message


def test_a_validation_failure_names_its_line(tmp_path):
    bad = json.loads(GOOD)
    bad["wall_time_s"] = -1.0
    err = _invalid(_write(tmp_path / "x.jsonl", GOOD, json.dumps(bad).encode()))
    assert "line 2" in err.payload.message


def test_an_unknown_record_schema_is_refused_with_its_line(tmp_path):
    future = json.loads(GOOD)
    future["record_schema"] = "ck-record/2"
    future["a_future_field"] = 1
    err = _invalid(_write(tmp_path / "x.jsonl", json.dumps(future).encode()))
    assert "line 1" in err.payload.message
    assert "ck-record/2" in err.payload.message


def test_a_record_with_a_missing_schema_is_refused(tmp_path):
    bad = json.loads(GOOD)
    del bad["record_schema"]
    del bad["chemkit_version"]
    err = _invalid(_write(tmp_path / "x.jsonl", json.dumps(bad).encode()))
    assert "line 1" in err.payload.message


def test_an_empty_line_is_an_error(tmp_path):
    err = _invalid(_write(tmp_path / "x.jsonl", GOOD, b"", GOOD))
    assert "line 2" in err.payload.message
    err = _invalid(_write(tmp_path / "y.jsonl", GOOD, GOOD, b"", end=b"\n"))
    assert "line 3" in err.payload.message


def test_a_line_that_is_not_an_object_or_not_utf8_is_an_error(tmp_path):
    assert "line 1" in _invalid(_write(tmp_path / "a.jsonl", b"[1, 2]")).payload.message
    assert "line 2" in _invalid(_write(tmp_path / "b.jsonl", GOOD, b"\xff\xfe")).payload.message


def test_a_torn_final_line_names_its_line_and_suggests_a_fix(tmp_path):
    path = _write(tmp_path / "x.jsonl", GOOD, GOOD, GOOD[:40], end=b"")
    err = _invalid(path)
    assert "line 3" in err.payload.message
    assert err.payload.suggested_fix and "truncate" in err.payload.suggested_fix.lower()
    # A complete record that only lacks its newline is just as torn.
    err = _invalid(_write(tmp_path / "y.jsonl", GOOD, GOOD, end=b""))
    assert "line 2" in err.payload.message
    assert err.payload.suggested_fix


def test_an_unreadable_path_raises_io_error_naming_only_the_basename(tmp_path):
    missing = tmp_path / "private-dir-name" / "nope.jsonl"
    with pytest.raises(ChemKitError) as info:
        read_jsonl(missing)
    assert info.value.payload.error_code == "IO_ERROR"
    assert "nope.jsonl" in info.value.payload.message
    assert "private-dir-name" not in info.value.payload.message
    with pytest.raises(ChemKitError) as info:
        append_jsonl(make(), missing)
    assert info.value.payload.error_code == "IO_ERROR"
    assert "private-dir-name" not in info.value.payload.message
    with pytest.raises(ChemKitError) as info:
        read_jsonl(tmp_path)  # a directory
    assert info.value.payload.error_code == "IO_ERROR"


# ---- D-1: the package is not the stdlib module ----------------------------------------


def test_eta_chemkit_logging_is_not_the_stdlib_logging():
    import importlib
    import logging

    import eta_chemkit.logging as ours

    assert ours is not logging
    assert sys.modules["logging"] is logging
    assert sys.modules["logging"] is not ours
    assert sys.modules["eta_chemkit.logging"] is ours
    assert importlib.import_module("logging") is logging
    assert hasattr(logging, "getLogger") and not hasattr(ours, "getLogger")


def test_records_module_imports_no_runners_and_uses_absolute_imports():
    import ast

    src = Path(records_module.__file__).read_text()
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert node.level == 0, "relative import"
            assert "runners" not in (node.module or "")
        if isinstance(node, ast.Import):
            assert all("runners" not in a.name for a in node.names)
    init = (Path(records_module.__file__).parent / "__init__.py").read_text()
    for node in ast.walk(ast.parse(init)):
        if isinstance(node, ast.ImportFrom):
            assert node.level == 0
            assert "runners" not in (node.module or "")
