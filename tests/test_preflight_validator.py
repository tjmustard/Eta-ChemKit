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

VALIDATORS_DIR = (
    Path(__file__).resolve().parents[1] / "src" / "eta_chemkit" / "validators"
)


def _codes(payloads):
    return [p.error_code for p in payloads]


def _raises(code, **kwargs):
    with pytest.raises(ChemKitError) as info:
        preflight(**kwargs)
    assert info.value.payload.error_code == code
    return info.value


# ---- M3 --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad", ["a message", {"error_code": "EMPTY_ASSET", "message": "m"}, 3]
)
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
    assert len(ErrorCode) == 56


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
        ValidationReport(
            passed=True, errors=(), warnings=(err,), **base
        )  # ERROR in warnings
    with pytest.raises(ValidationError):
        ValidationReport(
            passed=False, errors=(warn,), warnings=(), **base
        )  # INFO in errors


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
        preflight(
            {"symbols": ["H"], "atomic_numbers": [1], "coords": [(0, 0, 0)], "extra": 1}
        )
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
        ErrorCode.INVALID_ATOM_INDEX,
        asset=fx.h2o(),
        profile="ts_guess",
        active_bonds=[(-1, 1)],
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
    assert [p.offending_atom_indices for p in report.errors] == [
        (2 * m, 2 * m + 1) for m in range(50)
    ]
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
    assert [p.offending_atom_indices for p in report.errors[:3]] == [
        (0, 1),
        (0, 2),
        (0, 3),
    ]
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
    m = {
        "symbols": ["H"],
        "atomic_numbers": [1],
        "coords": [(0.0, 0.0, 0.0)],
        "multiplicity": 4,
    }
    (bad,) = _parity(
        preflight(m)
    )  # n_e = 1, mult - 1 = 3 > 1 (and the difference is even)
    assert bad.measured_value == 1.0
    m["charge"], m["multiplicity"] = 2, 1  # n_e = -1
    (bad,) = _parity(preflight(m))
    assert bad.measured_value == -1.0


def test_parity_is_one_payload_even_when_several_conditions_hold():
    m = {
        "symbols": ["H"],
        "atomic_numbers": [1],
        "coords": [(0.0, 0.0, 0.0)],
        "charge": 3,
    }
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
                    assert len(parts) < 2 or parts[1] in {
                        "core",
                        "geom",
                        "validators",
                    }, name


def _is_type_checking_guard(node: ast.stmt) -> bool:
    """An exact `if TYPE_CHECKING:` or `if typing.TYPE_CHECKING:` with no else branch."""
    if not isinstance(node, ast.If) or node.orelse:
        return False
    test = node.test
    if isinstance(test, ast.Name):
        return test.id == "TYPE_CHECKING"
    return (
        isinstance(test, ast.Attribute)
        and test.attr == "TYPE_CHECKING"
        and isinstance(test.value, ast.Name)
        and test.value.id == "typing"
    )


def test_core_geom_and_top_level_do_not_import_validators():
    root = VALIDATORS_DIR.parent
    for sub in ("core", "geom"):
        for path in (root / sub).glob("*.py"):
            assert "validators" not in path.read_text(), path.name
    # The top level re-exports the validators names lazily (R18): a module-level import would
    # load `geom`, so only an import inside `__getattr__` may name `validators`.
    # OPR.0.7.0.4: the one exception is an exact module-level `if TYPE_CHECKING:` with no `else`;
    # that guard never runs, so it loads nothing. An import in an `else` branch still fails.
    tree = ast.parse((root / "__init__.py").read_text())
    for node in tree.body:
        if _is_type_checking_guard(node):
            continue
        for sub in ast.walk(node):
            if isinstance(sub, ast.ImportFrom | ast.Import) and not isinstance(
                node, ast.FunctionDef
            ):
                assert "validators" not in ast.dump(sub), ast.dump(sub)


# ---- slice 02: graph source, profiles, haptic sites, the ts_guess window -----------------


def _bonded(mapping, pairs):
    return {**mapping, "bonds": [{"i": i, "j": j} for i, j in pairs]}


def test_r8_asset_bonds_with_no_bonds_raises():
    err = _raises(ErrorCode.INVALID_VALIDATION_INPUT, asset=fx.h2o(), bonds="asset")
    assert "no bonds" in err.payload.message


def test_r8_single_atom_without_bonds_is_valid():
    one = {"symbols": ["He"], "atomic_numbers": [2], "coords": [(0.0, 0.0, 0.0)]}
    report = preflight(one, bonds="asset")
    assert (
        report.passed and report.bond_source == "asset" and report.tiers_run == (1, 2)
    )


def test_r8_comes_after_construction_and_index_checks():
    assert (
        preflight({"symbols": [], "atomic_numbers": [], "coords": []}, bonds="asset")
        .errors[0]
        .error_code
        == "EMPTY_ASSET"
    )
    _raises(
        ErrorCode.INVALID_ATOM_INDEX, asset=fx.h2o(), profile="ts_guess", active_bonds=[(0, 9)],
        bonds="asset",
    )  # fmt: skip


def test_bond_source_for_each_bonds_value():
    assert preflight(fx.h2o()).bond_source == "cordero_scaled"
    assert preflight(fx.h2o(), rule="pyykko_scaled").bond_source == "pyykko_scaled"
    assert (
        preflight(fx.h2o(), rule="rdkit_connectivity").bond_source
        == "rdkit_connectivity"
    )
    assert (
        preflight(_bonded(fx.h2o(), [(0, 1), (0, 2)]), bonds="asset").bond_source
        == "asset"
    )


def test_scale_with_an_additive_rule_raises_invalid_validation_input():
    err = _raises(
        ErrorCode.INVALID_VALIDATION_INPUT,
        asset=fx.h2o(),
        rule="rdkit_connectivity",
        scale=1.2,
    )
    assert "scale" in err.payload.message


def test_inference_failure_is_reported_not_raised_and_stops_tier_2():
    m = {
        "symbols": ["Bk", "Fe"], "atomic_numbers": [97, 26],
        "coords": [(0.0, 0.0, 0.0), (0.0, 0.0, 3.0)], "multiplicity": 2,
    }  # fmt: skip
    report = preflight(m, "organic")
    assert _codes(report.errors) == ["MISSING_ELEMENT_DATA"]
    assert report.errors[0].offending_atom_indices == (0,)
    assert (
        report.warnings == ()
    )  # no METAL_IN_ORGANIC_PROFILE: Tier 2 stopped at the graph
    assert report.tiers_run == (1, 2) and report.bond_source == "cordero_scaled"
    assert report.passed is False


def test_a_graph_failure_does_not_fall_back_to_another_rule():
    m = {
        "symbols": ["Bk"], "atomic_numbers": [97], "coords": [(0.0, 0.0, 0.0)], "multiplicity": 2,
    }  # fmt: skip
    assert _codes(preflight(m, rule="cordero_scaled").errors) == [
        "MISSING_ELEMENT_DATA"
    ]
    assert preflight(m, bonds="asset").errors == ()  # asset bonds need no radius


def test_scale_reaches_inference():
    m = fx.metal_with_sites(
        13
    )  # Fe-H 2.0 A: inside 1.2 * 1.83 = 2.2, outside 0.5 * 1.83
    assert _codes(preflight(m, "organometallic").warnings) == [
        "COORDINATION_IMPLAUSIBLE"
    ]
    assert preflight(m, "organometallic", scale=0.5).warnings == ()


# US5: the metal warning


def test_us5_metal_warning_is_one_payload_listing_every_metal():
    m = fx.ferrocene()
    report = preflight(m, "organic")
    assert _codes(report.warnings) == ["METAL_IN_ORGANIC_PROFILE"]
    assert report.warnings[0].severity == "WARNING"
    assert report.warnings[0].offending_atom_indices == (0,)
    two = {
        "symbols": ["Fe", "Co"], "atomic_numbers": [26, 27],
        "coords": [(0.0, 0.0, 0.0), (0.0, 0.0, 2.5)], "multiplicity": 2,
    }  # fmt: skip
    report = preflight(two, "organic")
    assert _codes(report.warnings) == ["METAL_IN_ORGANIC_PROFILE"]
    assert report.warnings[0].offending_atom_indices == (0, 1)
    assert report.passed is True


def test_no_metal_warning_outside_organic_or_without_a_metal():
    assert preflight(fx.ferrocene(), "organometallic").warnings == ()
    assert preflight(fx.h2o(), "organic").warnings == ()


# US6: haptic sites


def _sites(mapping, **kw):
    asset = fx.to_asset(mapping)
    from eta_chemkit.geom.mapping import infer_bonds
    from eta_chemkit.validators.preflight import _haptic_sites

    edges = {(b.i, b.j) for b in infer_bonds(asset, **kw)}
    from eta_chemkit.geom._graph import METAL_Z

    metals = frozenset(i for i, z in enumerate(asset.atomic_numbers) if z in METAL_Z)
    return {m: _haptic_sites(edges, m, metals) for m in sorted(metals)}


def test_us6_ferrocene_has_two_sites_and_passes_organometallic():
    assert _sites(fx.ferrocene()) == {0: 2}
    report = preflight(fx.ferrocene(), "organometallic")
    assert report.passed and report.errors == () and report.warnings == ()
    assert report.tiers_run == (1, 2)


def test_us6_the_cr_complex_has_four_sites_and_passes_organometallic():
    assert _sites(fx.cr_benzene_tricarbonyl()) == {0: 4}
    report = preflight(fx.cr_benzene_tricarbonyl(), "organometallic")
    assert report.passed and report.errors == () and report.warnings == ()


def test_the_organometallic_fixtures_infer_no_cross_ring_bonds():
    from eta_chemkit.geom.mapping import infer_bonds

    fe = {(b.i, b.j) for b in infer_bonds(fx.to_asset(fx.ferrocene()))}
    assert {(0, k) for k in (1, 2, 3, 4, 5, 11, 12, 13, 14, 15)} <= fe
    assert not any(i in range(1, 11) and j in range(11, 21) for i, j in fe)
    cr = {(b.i, b.j) for b in infer_bonds(fx.to_asset(fx.cr_benzene_tricarbonyl()))}
    assert {(0, k) for k in (1, 2, 3, 4, 5, 6, 13, 15, 17)} <= cr
    assert not any(i == 0 and j in (7, 8, 9, 10, 11, 12, 14, 16, 18) for i, j in cr)


def test_a_metal_metal_bond_is_one_site_per_partner():
    from eta_chemkit.validators.preflight import _haptic_sites

    edges = {(0, 1), (0, 2), (2, 3)}
    assert (
        _haptic_sites(edges, 0, frozenset({0, 1})) == 2
    )  # partner metal 1 + contact 2
    assert _haptic_sites({(0, 2), (0, 3)}, 0, frozenset({0})) == 2  # unbonded donors
    assert (
        _haptic_sites({(0, 2), (0, 3), (2, 3)}, 0, frozenset({0})) == 1
    )  # one ring-like set


def test_coordination_12_sites_is_quiet_and_13_warns_under_every_profile():
    assert preflight(fx.metal_with_sites(12), "organometallic").warnings == ()
    for profile in ("organic", "organometallic"):
        report = preflight(fx.metal_with_sites(13), profile)
        codes = _codes(report.warnings)
        assert "COORDINATION_IMPLAUSIBLE" in codes
        w = next(
            p for p in report.warnings if p.error_code == "COORDINATION_IMPLAUSIBLE"
        )
        assert w.severity == "WARNING" and w.measured_value == 13.0
        assert w.offending_atom_indices == (0,)
        assert report.passed is True
    ts = preflight(fx.metal_with_sites(13), "ts_guess", active_bonds=[(0, 1)])
    assert ts.warnings == ()  # the active pair left the graph: 12 sites remain


def test_organic_metal_warning_precedes_coordination_warning():
    report = preflight(fx.metal_with_sites(13), "organic")
    assert _codes(report.warnings) == [
        "METAL_IN_ORGANIC_PROFILE",
        "COORDINATION_IMPLAUSIBLE",
    ]


# US7: the active-bond window


def test_us7_sn2_like_ts_passes():
    report = preflight(fx.sn2_ts(), "ts_guess", active_bonds=[(0, 4), (0, 5)])
    assert report.passed and report.errors == () and report.warnings == ()


def test_us7_diels_alder_like_ts_passes():
    report = preflight(fx.diels_alder_ts(), "ts_guess", active_bonds=[(0, 4), (3, 5)])
    assert report.passed and report.errors == () and report.warnings == ()


def test_us7_h_transfer_ts_needs_the_caller_range():
    pairs = [(0, 1), (1, 2)]
    default = preflight(fx.h_transfer_ts(), "ts_guess", active_bonds=pairs)
    assert default.passed is False
    assert _codes(default.errors) == ["ACTIVE_BOND_OUT_OF_RANGE"] * 2
    wide = preflight(
        fx.h_transfer_ts(),
        "ts_guess",
        active_bonds=pairs,
        active_bond_range=(1.10, 2.60),
    )
    assert wide.passed and wide.errors == () and wide.warnings == ()


def test_us7_out_of_range_payload_and_sorting():
    report = preflight(fx.h_transfer_ts(), "ts_guess", active_bonds=[(2, 1), (1, 0)])
    assert [p.offending_atom_indices for p in report.errors] == [(0, 1), (1, 2)]
    p = report.errors[0]
    assert p.measured_value == pytest.approx(1.25)
    assert p.expected_range == "[1.4, 2.6] A"
    assert p.severity == "ERROR"


def test_us7_window_is_inclusive_at_both_ends():
    m = fx.h_transfer_ts()
    assert preflight(
        m, "ts_guess", active_bonds=[(0, 1)], active_bond_range=(1.25, 1.25)
    ).passed
    assert preflight(
        m, "ts_guess", active_bonds=[(0, 1)], active_bond_range=(0.5, 1.25)
    ).passed
    assert not preflight(
        m, "ts_guess", active_bonds=[(0, 1)], active_bond_range=(1.26, 2.0)
    ).passed


def test_an_inferred_bond_on_an_active_pair_is_dropped():
    # Fe-H(1) is inferred (2.0 A); declaring it active removes it, so 12 sites remain, not 13.
    m = fx.metal_with_sites(13)
    assert _codes(preflight(m, "organometallic").warnings) == [
        "COORDINATION_IMPLAUSIBLE"
    ]
    assert preflight(m, "ts_guess", active_bonds=[(0, 1)]).warnings == ()


def test_an_active_pair_is_not_added_to_the_graph():
    # 13 H at 2.0 A plus an active pair to an H that is NOT inferred would not add a site
    m = fx.metal_with_sites(12)
    m["symbols"].append("H")
    m["atomic_numbers"].append(1)
    m["coords"].append(
        (0.0, 0.0, 2.4)
    )  # 2.4 A from Fe: out of the H window, in the active range
    m["multiplicity"] = 2
    report = preflight(m, "ts_guess", active_bonds=[(0, 13)])
    assert report.warnings == ()


def test_active_bond_cap_and_truncation():
    n = 51
    m = fx.clash_pairs(
        n, separation=3.0
    )  # 51 isolated pairs 3.0 A apart: out of [1.4, 2.6]
    report = preflight(
        m, "ts_guess", active_bonds=[(2 * k, 2 * k + 1) for k in range(n)]
    )
    codes = _codes(report.errors)
    assert codes.count("ACTIVE_BOND_OUT_OF_RANGE") == 50
    assert _codes(report.warnings) == ["REPORT_TRUNCATED"]
    assert report.errors[0].offending_atom_indices == (0, 1)
