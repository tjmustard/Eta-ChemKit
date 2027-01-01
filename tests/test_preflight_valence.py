"""Pre-flight validator, slice 03: the valence table and VALENCE_EXCEEDED (release-0.4.0, R5)."""

from __future__ import annotations

import _validator_fixtures as fx
import pytest

from eta_chemkit.core.errors import ErrorCode
from eta_chemkit.validators import _valence
from eta_chemkit.validators.preflight import _MAX_PER_CODE, preflight

R5_TABLE = {
    1: (1, 1), 5: (3, 4), 6: (4, 4), 7: (3, 4), 8: (2, 3), 9: (1, 1),
    14: (4, 4), 15: (5, 6), 16: (6, 6), 17: (1, 4), 35: (1, 5), 53: (1, 7),
}  # fmt: skip


def _val(report):
    return [
        p
        for p in (*report.errors, *report.warnings)
        if p.error_code == "VALENCE_EXCEEDED"
    ]


def _by_atom(report):
    return {p.offending_atom_indices[0]: p for p in _val(report)}


def test_table_pin_and_provenance():
    assert dict(_valence.VALENCE) == R5_TABLE
    assert (
        _valence.PROVENANCE
        == "ChemKit's own table, textbook valences, no dataset copied"
    )
    assert _valence.PROVENANCE in _valence.__doc__
    with pytest.raises(TypeError):
        _valence.VALENCE[92] = (6, 6)  # type: ignore[index]


def test_b2h6_inferred_gives_warnings_only():
    r = preflight(fx.b2h6())
    assert r.passed and not r.errors
    found = _by_atom(r)
    assert sorted(found) == [0, 1, 2, 3]
    for b in (0, 1):
        assert found[b].severity == "WARNING" and found[b].measured_value == 5.0
        assert "multicentre" in found[b].message
    for h in (2, 3):  # bridging H: an inferred H is never an ERROR
        assert found[h].severity == "WARNING" and found[h].measured_value == 2.0
    assert found[0].expected_range == "<= 3 (<= 4 if charged)"


def test_b2h6_with_explicit_bonds_is_an_error():
    r = preflight(fx.b2h6_explicit_bonds(), bonds="asset")
    assert not r.passed
    errs = {
        p.offending_atom_indices[0]: p
        for p in r.errors
        if p.error_code == "VALENCE_EXCEEDED"
    }
    assert errs[0].measured_value == 5.0 and errs[1].measured_value == 5.0


def test_glycine_neutral_clean_and_zwitterion_warns():
    assert _val(preflight(fx.glycine())) == []
    r = preflight(fx.glycine(True))
    assert r.passed
    (p,) = _val(r)
    assert (
        p.offending_atom_indices == (0,)
        and p.severity == "WARNING"
        and p.measured_value == 4.0
    )


def test_nh4_plus_one_warning_no_error():
    r = preflight(fx.nh4_plus())
    assert r.passed and not r.errors
    (p,) = _val(r)
    assert (
        p.severity == "WARNING"
        and p.offending_atom_indices == (0,)
        and p.measured_value == 4.0
    )


def test_congested_contact_is_a_heavy_atom_error():
    r = preflight(fx.congested_carbons())
    found = _by_atom(r)
    assert list(found) == [0]
    assert (
        found[0].severity == "ERROR" and found[0].measured_value == 5.0 and not r.passed
    )


def test_pentavalent_carbon_by_profile():
    organic = preflight(fx.pentavalent_carbon())
    (p,) = _val(organic)
    assert p.severity == "ERROR" and p.measured_value == 5.0 and not organic.passed
    ts = preflight(fx.pentavalent_carbon(), "ts_guess", active_bonds=[(1, 2)])
    (q,) = _val(ts)
    assert q.severity == "WARNING" and ts.passed


def test_ferrocene_has_no_valence_payload_under_organometallic():
    assert _val(preflight(fx.ferrocene(), "organometallic")) == []


def test_metal_contacts_excluded_organometallic_counted_organic():
    assert _val(preflight(fx.fe_on_methane(), "organometallic")) == []
    found = _by_atom(preflight(fx.fe_on_methane(), "organic"))
    assert found[0].severity == "ERROR" and found[0].measured_value == 5.0
    assert 5 not in found  # the metal itself is never checked


def test_nitro_drawn_pentavalent_is_an_error_with_asset_bonds():
    r = preflight(fx.nitro_asset(), bonds="asset")
    (p,) = _val(r)
    assert (
        p.severity == "ERROR"
        and p.offending_atom_indices == (1,)
        and p.measured_value == 5.0
    )


def test_asset_bonds_sum_float_orders():
    m = fx.nitro_asset()
    m["bonds"] = [{**b, "order": 1.75} if b["order"] == 2.0 else b for b in m["bonds"]]
    (p,) = _val(preflight(m, bonds="asset"))
    assert p.measured_value == 4.5 and p.severity == "ERROR"


def test_inferred_h_is_never_an_error():
    # H with two neighbours (B2H6's bridge) is a WARNING under inference; explicit bonds make it an ERROR.
    inferred = _by_atom(preflight(fx.b2h6()))
    assert inferred[2].severity == "WARNING" and inferred[3].severity == "WARNING"
    assert (
        _by_atom(preflight(fx.b2h6_explicit_bonds(), bonds="asset"))[2].severity
        == "ERROR"
    )


def test_elements_outside_the_table_get_no_payload():
    r = preflight(fx.metal_with_sites(4), "organometallic")
    assert _val(r) == []


def test_findings_sorted_and_capped():
    n = _MAX_PER_CODE + 5
    m = fx.pentavalent_carbon()
    coords, symbols, zs = [], [], []
    for k in range(n):
        coords += [(x + 6.0 * k, y, z) for x, y, z in m["coords"]]
        symbols += m["symbols"]
        zs += m["atomic_numbers"]
    r = preflight(
        {
            "symbols": symbols,
            "atomic_numbers": zs,
            "coords": coords,
            "multiplicity": 2 if n % 2 else 1,
        }
    )
    found = [p for p in r.errors if p.error_code == "VALENCE_EXCEEDED"]
    assert len(found) == _MAX_PER_CODE
    assert [p.offending_atom_indices[0] for p in found] == [
        6 * k for k in range(_MAX_PER_CODE)
    ]
    (trunc,) = [p for p in r.warnings if p.error_code == ErrorCode.REPORT_TRUNCATED]
    assert trunc.measured_value == 5.0
