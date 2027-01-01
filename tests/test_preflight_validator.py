"""Pre-flight validator, slice 01: input contract, Tier 1, the cap and the tier gate (R7, R11)."""

from __future__ import annotations

import ast
import copy
import math
import pickle
import time
import tracemalloc
from pathlib import Path

import _validator_fixtures as fx
import pytest
from pydantic import ValidationError

from eta_chemkit.core.asset import Bond, ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode, ErrorPayload
from eta_chemkit.validators import PROFILES, ValidationReport, preflight

VALIDATORS_DIR = Path(__file__).resolve().parents[1] / "src" / "eta_chemkit" / "validators"


def _codes(payloads):
    return [p.error_code for p in payloads]


def _raises(code, **kwargs):
    with pytest.raises(ChemKitError) as info:
        preflight(**kwargs)
    assert info.value.payload.error_code == code
    return info.value


# ---- M3 --------------------------------------------------------------------------------


@pytest.mark.parametrize("bad", ["a message", {"error_code": "EMPTY_ASSET", "message": "m"}, 3])
def test_m3_non_payload_positional_raises_type_error(bad):
    with pytest.raises(TypeError, match="ErrorPayload"):
        ChemKitError(bad)


def test_m3_none_with_keywords_is_unchanged():
    err = ChemKitError(None, error_code=ErrorCode.EMPTY_ASSET, message="m")
    assert err.payload.error_code == "EMPTY_ASSET"
    payload = ErrorPayload(error_code="EMPTY_ASSET", message="m")
    assert ChemKitError(payload).payload == payload
    with pytest.raises(TypeError):
        ChemKitError(payload, message="x")
    with pytest.raises(ValidationError):
        ChemKitError()


def test_the_19_new_codes_are_registered():
    new = {
        "INVALID_VALIDATION_INPUT", "NUCLEAR_CLASH", "CHARGE_MULTIPLICITY_MISMATCH",
        "REPORT_TRUNCATED", "VALENCE_EXCEEDED", "VDW_CLASH", "METAL_IN_ORGANIC_PROFILE",
        "COORDINATION_IMPLAUSIBLE", "ACTIVE_BOND_OUT_OF_RANGE", "ATOMS_RELABELED", "BOND_BROKEN",
        "BOND_FORMED", "BOND_ORDER_CHANGED", "TOPOLOGY_CHANGED", "COMPOSITION_CHANGED",
        "CHARGE_STATE_CHANGED", "FRAGMENT_COUNT_CHANGED", "STEREO_INVERTED",
        "TOPOLOGY_SEARCH_LIMIT",
    }  # fmt: skip
    assert len(new) == 19
    assert {m.value for m in ErrorCode} >= new
    assert len(ErrorCode) == 47


# ---- the report -------------------------------------------------------------------------


def test_profiles_constant():
    assert PROFILES == ("organic", "organometallic", "ts_guess")


def test_report_enforces_its_invariants():
    err = ErrorPayload(error_code="NUCLEAR_CLASH", message="m")
    warn = ErrorPayload(error_code="REPORT_TRUNCATED", severity="INFO", message="m")
    base = {"profile": "organic", "tiers_run": (1,), "bond_source": None}
    ok = ValidationReport(passed=False, errors=(err,), warnings=(warn,), **base)
    assert ok.passed is False
    with pytest.raises(ValidationError):
        ValidationReport(passed=True, errors=(err,), warnings=(), **base)
    with pytest.raises(ValidationError):
        ValidationReport(passed=False, errors=(), warnings=(), **base)
    with pytest.raises(ValidationError):
        ValidationReport(passed=True, errors=(), warnings=(err,), **base)  # ERROR in warnings
    with pytest.raises(ValidationError):
        ValidationReport(passed=False, errors=(warn,), warnings=(), **base)  # INFO in errors


def test_report_is_immutable_and_pickles():
    report = preflight(fx.h_h_clash())
    with pytest.raises(ValidationError):
        report.passed = True  # type: ignore[misc]
    with pytest.raises(AttributeError):
        report.errors.append(1)  # type: ignore[attr-defined]
    again = pickle.loads(pickle.dumps(report))
    assert again == report
    assert copy.deepcopy(report) == report
    assert isinstance(report.errors, tuple) and isinstance(report.warnings, tuple)


# ---- R7 step 1: argument raises ----------------------------------------------------------


@pytest.mark.parametrize(
    ("kwargs", "name"),
    [
        ({"profile": "inorganic"}, "profile"),
        ({"profile": None}, "profile"),
        ({"bonds": "both"}, "bonds"),
        ({"rule": "no_such_rule"}, "rule"),
        ({"scale": 0.0}, "scale"),
        ({"scale": -1.0}, "scale"),
        ({"scale": math.nan}, "scale"),
        ({"scale": math.inf}, "scale"),
        ({"scale": True}, "scale"),
        ({"scale": "1.2"}, "scale"),
        ({"active_bond_range": (0.0, 2.0)}, "active_bond_range"),
        ({"active_bond_range": (2.0, 1.0)}, "active_bond_range"),
        ({"active_bond_range": (1.0, math.inf)}, "active_bond_range"),
        ({"active_bond_range": (1.0, math.nan)}, "active_bond_range"),
        ({"active_bond_range": (1.0,)}, "active_bond_range"),
        ({"active_bond_range": 1.5}, "active_bond_range"),
        ({"active_bond_range": (True, 2.0)}, "active_bond_range"),
        ({"active_bonds": 5}, "active_bonds"),
        ({"active_bonds": "01"}, "active_bonds"),
        ({"active_bonds": [(0, 1, 2)]}, "active_bonds"),
        ({"active_bonds": [(0, 1.0)]}, "active_bonds"),
        ({"active_bonds": [(True, 1)]}, "active_bonds"),
        ({"active_bonds": [(1, 1)]}, "active_bonds"),
        ({"active_bonds": [(0, 1), (1, 0)]}, "active_bonds"),
        ({"active_bonds": [(0, 1), (0, 1)]}, "active_bonds"),
        ({"active_bonds": [(0, 1)]}, "active_bonds"),  # non-empty under organic
        ({"profile": "ts_guess"}, "active_bonds"),  # empty under ts_guess
    ],
)
def test_argument_faults_raise_and_name_the_argument(kwargs, name):
    err = _raises(ErrorCode.INVALID_VALIDATION_INPUT, asset=fx.h2o(), **kwargs)
    assert name in err.payload.message


@pytest.mark.parametrize("bad", [42, None, "H2O", [1, 2, 3]])
def test_asset_of_wrong_type_raises(bad):
    err = _raises(ErrorCode.INVALID_VALIDATION_INPUT, asset=bad)
    assert "asset" in err.payload.message


def test_argument_faults_come_before_construction():
    # a broken mapping plus a broken argument: the argument raises, nothing is reported
    _raises(ErrorCode.INVALID_VALIDATION_INPUT, asset={"symbols": []}, profile="nope")


def test_valid_arguments_are_accepted():
    report = preflight(
        fx.h2o(),
        "ts_guess",
        active_bonds=[(0, 1)],
        active_bond_range=(1.1, 2.6),
        rule="pyykko_scaled",
        scale=1.25,
    )
    assert report.profile == "ts_guess"
    assert preflight(fx.h2o(), "organometallic").profile == "organometallic"


# ---- R7 step 2: construction faults are reported -----------------------------------------


def _bad(**over):
    m = fx.h2o()
    m.update(over)
    return m


@pytest.mark.parametrize(
    ("mapping", "code"),
    [
        (_bad(symbols=[], atomic_numbers=[], coords=[]), "EMPTY_ASSET"),
        (_bad(coords=[(0.0, 0.0, 0.0), (math.nan, 0.0, 0.0), (1.0, 0.0, 0.0)]), "NON_FINITE_COORDINATE"),
        (_bad(atomic_numbers=[8, 1]), "LENGTH_MISMATCH"),
        (_bad(atomic_numbers=[8, 1, 2]), "SYMBOL_NUMBER_MISMATCH"),
        (_bad(symbols=["O", "H", "Xx"], atomic_numbers=[8, 1, 0]), "INVALID_ELEMENT"),
        (_bad(charge=1.5), "INVALID_CHARGE"),
        (_bad(multiplicity=0), "INVALID_MULTIPLICITY"),
        (_bad(bonds=[(0, 7)]), "INVALID_BOND"),
        (_bad(atom_map_ids=[1, 1, 2]), "INVALID_ATOM_MAP"),  # repeated id
        (_bad(atom_map_ids=[1, -1, 2]), "INVALID_ATOM_MAP"),  # negative id
    ],
)  # fmt: skip
def test_construction_faults_are_the_only_error(mapping, code):
    report = preflight(mapping)
    assert report.passed is False
    assert _codes(report.errors) == [code]
    assert report.warnings == ()
    assert report.tiers_run == (1,)
    assert report.bond_source is None
    assert report.profile == "organic"


def test_type_fault_raises_invalid_input_chained():
    with pytest.raises(ChemKitError) as info:
        preflight({"symbols": ["H"], "atomic_numbers": [1], "coords": [(0, 0, 0)], "extra": 1})
    assert info.value.payload.error_code == "INVALID_VALIDATION_INPUT"
    assert isinstance(info.value.__cause__, ValidationError)
    with pytest.raises(ChemKitError) as info:
        preflight({"symbols": ["H"]})  # a required field is missing
    assert info.value.payload.error_code == "INVALID_VALIDATION_INPUT"
    assert isinstance(info.value.__cause__, ValidationError)


def test_asset_instance_and_mapping_agree():
    m = fx.h2o()
    assert preflight(m) == preflight(fx.to_asset(m))


# ---- R7 step 3: active_bonds indices -------------------------------------------------------


def test_active_bond_index_outside_the_asset_raises():
    err = _raises(
        ErrorCode.INVALID_ATOM_INDEX,
        asset=fx.h2o(),
        profile="ts_guess",
        active_bonds=[(0, 1), (2, 5)],
    )
    assert 5 in err.payload.offending_atom_indices
    err = _raises(
        ErrorCode.INVALID_ATOM_INDEX, asset=fx.h2o(), profile="ts_guess", active_bonds=[(-1, 1)]
    )
    assert -1 in err.payload.offending_atom_indices


def test_construction_fault_wins_over_a_bad_active_bond_index():
    report = preflight(_bad(multiplicity=0), "ts_guess", active_bonds=[(0, 99)])
    assert _codes(report.errors) == ["INVALID_MULTIPLICITY"]
    assert report.tiers_run == (1,)


# ---- US3 / R11: NUCLEAR_CLASH -------------------------------------------------------------


def test_us3_a_035_pair_fails_with_the_fixed_payload():
    report = preflight(fx.h_h_clash(0.35))
    assert report.passed is False
    (clash,) = report.errors
    assert clash.error_code == "NUCLEAR_CLASH"
    assert clash.severity == "ERROR"
    assert clash.offending_atom_indices == (0, 1)
    assert clash.measured_value == pytest.approx(0.35)
    assert isinstance(clash.measured_value, float)
    assert clash.expected_range == ">= 0.50 A"
    assert report.tiers_run == (1,)
    assert report.bond_source is None


def test_clash_threshold_is_strict():
    assert preflight(fx.h_h_clash(0.49)).passed is False
    assert preflight(fx.h_h_clash(0.51)).passed is True
    assert preflight(fx.h_h_clash(0.5)).passed is True  # d < 0.50 only


def test_clashes_are_sorted_by_indices():
    # atoms 0, 2, 1 are mutual clashes (0.30, 0.30, 0.42); atom 3 is far away
    m = {
        "symbols": ["H"] * 4,
        "atomic_numbers": [1] * 4,
        "coords": [(0.0, 0.0, 0.0), (0.3, 0.0, 0.0), (0.0, 0.3, 0.0), (9.0, 0.0, 0.0)],
    }
    report = preflight(m)
    pairs = [p.offending_atom_indices for p in report.errors]
    assert pairs == [(0, 1), (0, 2), (1, 2)]
    assert [p.error_code for p in report.errors] == ["NUCLEAR_CLASH"] * 3
    assert report.warnings == ()


def test_cap_at_50_pairs_is_not_truncated():
    report = preflight(fx.clash_pairs(50))
    assert len(report.errors) == 50
    assert report.warnings == ()


def test_cap_at_51_pairs_keeps_50_and_reports_truncation():
    report = preflight(fx.clash_pairs(51))
    assert report.passed is False
    assert len(report.errors) == 50
    assert [p.offending_atom_indices for p in report.errors] == [(2 * m, 2 * m + 1) for m in range(50)]
    (trunc,) = report.warnings
    assert trunc.error_code == "REPORT_TRUNCATED"
    assert trunc.severity == "INFO"
    assert trunc.measured_value == 1.0
    assert "NUCLEAR_CLASH" in trunc.message


def test_collapsed_10k_atoms_is_bounded_in_time_and_memory():
    mapping = fx.collapsed(10_000)
    asset = fx.to_asset(mapping)  # built outside the measured region
    tracemalloc.start()
    t0 = time.perf_counter()
    report = preflight(asset)
    wall = time.perf_counter() - t0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert report.passed is False
    assert len(report.errors) == 50
    assert all(p.error_code == "NUCLEAR_CLASH" for p in report.errors)
    assert [p.offending_atom_indices for p in report.errors[:3]] == [(0, 1), (0, 2), (0, 3)]
    (trunc,) = report.warnings
    assert trunc.error_code == "REPORT_TRUNCATED"
    assert trunc.measured_value == 49_994_950.0
    assert wall < 60.0
    assert peak < 300 * 1024 * 1024


# ---- US4: parity ------------------------------------------------------------------------


def _parity(report):
    return [p for p in report.errors if p.error_code == "CHARGE_MULTIPLICITY_MISMATCH"]


def test_us4_examples():
    assert _parity(preflight(fx.h2o(1))) == []
    (bad,) = _parity(preflight(fx.h2o(2)))
    assert bad.severity == "ERROR"
    assert bad.measured_value == 10.0
    assert "charge" in bad.message and "multiplicity" in bad.message
    assert preflight(fx.ch3(2)).passed is True
    assert preflight(fx.o2_triplet(3)).passed is True
    assert preflight(fx.o2_triplet(1)).passed is True  # 16 electrons, singlet: even
    assert _parity(preflight(fx.o2_triplet(2)))  # odd difference


@pytest.mark.parametrize(
    ("charge", "mult", "bad"),
    [
        (0, 1, False),
        (2, 1, False),  # n_e = 8
        (10, 1, False),  # n_e = 0, singlet
        (11, 1, True),  # n_e = -1
        (0, 11, False),  # n_e = 10, mult - 1 = 10: allowed
        (0, 12, True),  # mult - 1 = 11 > n_e (and odd)
        (1, 2, False),  # n_e = 9, 9 - 1 even
        (1, 1, True),  # n_e = 9, odd
    ],
)
def test_parity_boundaries(charge, mult, bad):
    m = fx.h2o()
    m.update(charge=charge, multiplicity=mult)
    assert bool(_parity(preflight(m))) is bad


def test_parity_multiplicity_above_electron_count():
    m = {"symbols": ["H"], "atomic_numbers": [1], "coords": [(0.0, 0.0, 0.0)], "multiplicity": 4}
    (bad,) = _parity(preflight(m))  # n_e = 1, mult - 1 = 3 > 1 (and the difference is even)
    assert bad.measured_value == 1.0
    m["charge"], m["multiplicity"] = 2, 1  # n_e = -1
    (bad,) = _parity(preflight(m))
    assert bad.measured_value == -1.0


def test_parity_is_one_payload_even_when_several_conditions_hold():
    m = {"symbols": ["H"], "atomic_numbers": [1], "coords": [(0.0, 0.0, 0.0)], "charge": 3}
    assert len(_parity(preflight(m))) == 1


# ---- R7 step 5 / RT-17: the tier gate ------------------------------------------------------


def test_tier_2_runs_after_a_parity_only_failure():
    report = preflight(fx.h2o(2))
    assert report.passed is False
    assert report.tiers_run == (1, 2)
    assert report.bond_source == "cordero_scaled"


def test_tier_2_does_not_run_after_a_clash_even_with_parity_failure():
    m = fx.h_h_clash()
    m["multiplicity"] = 2  # parity fails too; both are reported
    report = preflight(m)
    assert _codes(report.errors) == ["NUCLEAR_CLASH", "CHARGE_MULTIPLICITY_MISMATCH"]
    assert report.tiers_run == (1,)
    assert report.bond_source is None


def test_a_sound_asset_passes_with_tier_2_recorded():
    report = preflight(fx.h2o(), rule="pyykko_scaled")
    assert report.passed is True
    assert report.errors == () and report.warnings == ()
    assert report.tiers_run == (1, 2)
    assert report.bond_source == "pyykko_scaled"


def test_bond_source_is_asset_when_the_asset_supplies_its_bonds():
    m = fx.h2o()
    m["bonds"] = [(0, 1), (0, 2)]
    assert preflight(m, bonds="asset").bond_source == "asset"
    assert ChemicalAsset.model_validate(m).bonds[0] == Bond(i=0, j=1, order=1.0)


# ---- layering ---------------------------------------------------------------------------


def test_validators_import_no_rdkit_or_networkx_and_only_core_and_geom():
    files = sorted(VALIDATORS_DIR.glob("*.py"))
    assert files, "no validators module found"
    for path in files:
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""] if node.level == 0 else ["." * node.level]
            for name in names:
                root = name.split(".")[0]
                assert root not in {"rdkit", "networkx"}, f"{path.name} imports {name}"
                if root == "eta_chemkit":
                    parts = name.split(".")
                    assert len(parts) < 2 or parts[1] in {"core", "geom", "validators"}, name


def test_core_geom_and_top_level_do_not_import_validators():
    root = VALIDATORS_DIR.parent
    for sub in ("core", "geom"):
        for path in (root / sub).glob("*.py"):
            assert "validators" not in path.read_text(), path.name
    assert "validators" not in (root / "__init__.py").read_text()
