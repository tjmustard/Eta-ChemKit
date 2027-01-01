"""OPR.0.4.0.4: the element-data parser checks each row against its (quantity, source) rule."""

from __future__ import annotations

import hashlib

import pytest

from eta_chemkit.core import elements
from eta_chemkit.core.errors import ChemKitError, ErrorCode

pytestmark = pytest.mark.filterwarnings("error")

HEADER = elements._DATA_HEADER
VDW_KEY = ("vdw_radius", "test_src")

# Pinned at test-writing time from the v0.3.1 parse (c42d96b): every covalent (source, z, variant)
# value and every default, as sorted ``repr`` lines, hashed. The packaged data are unchanged.
COVALENT_SHA256 = "8462da814e7ea0d0a79fb05348492de81b60601b3649c01ce6034f04d9f34e91"


def _row(z, quantity, source, variant="", default="true", value="3.4"):
    return f'{z},{elements.SYMBOLS[z - 1]},{quantity},{source},{variant},{default},{value},angstrom,"loc"'


def _text(*rows):
    return HEADER + "\n" + "\n".join(rows) + "\n"


@pytest.fixture
def vdw_rule(monkeypatch):
    """A test-only vdW rule and source, Z 1-2; the packaged data never carry one."""
    rule = elements._QuantityRule(1.0, 4.0, "angstrom", 2)
    monkeypatch.setitem(elements._RULES, VDW_KEY, rule)
    return rule


@pytest.fixture
def only_test_rules(monkeypatch, vdw_rule):
    """Drop the packaged rules so a synthetic CSV need only cover the test source."""
    for key in [k for k in elements._RULES if k != VDW_KEY]:
        monkeypatch.delitem(elements._RULES, key)
    monkeypatch.setattr(elements, "ELEMENT_DATA_SOURCES", {})


def _fault(text):
    with pytest.raises(ChemKitError) as info:
        elements._parse_table(text)
    assert info.value.payload.error_code == ErrorCode.INVALID_ELEMENT_DATA
    return info.value.payload.message


def test_a_vdw_row_at_3_4_angstrom_loads_under_its_rule(only_test_rules):
    table = elements._parse_table(_text(_row(1, *VDW_KEY), _row(2, *VDW_KEY)))
    assert table.defaults[("vdw_radius", "test_src", 1)] == 3.4
    assert table.by_variant[("vdw_radius", "test_src", 2, "")] == 3.4


def test_a_covalent_row_at_3_4_angstrom_fails_with_its_line():
    rows = [
        _row(z, "covalent_radius", "cordero2008", value="1.0") for z in range(1, 97)
    ]
    rows[0] = _row(1, "covalent_radius", "cordero2008", value="3.4")
    rows += [
        _row(z, "covalent_radius", "pyykko2009", value="1.0") for z in range(1, 119)
    ]
    message = _fault(_text(*rows))
    assert "line 2" in message and "3.4" in message


def test_a_second_default_vdw_row_fails_naming_the_key(only_test_rules):
    message = _fault(
        _text(_row(1, *VDW_KEY), _row(1, *VDW_KEY, variant="alt"), _row(2, *VDW_KEY))
    )
    assert "vdw_radius" in message and "test_src" in message and "z=1" in message
    assert "2 default" in message


def test_a_missing_z2_vdw_row_fails_naming_the_key(only_test_rules):
    message = _fault(_text(_row(1, *VDW_KEY)))
    assert "vdw_radius" in message and "test_src" in message and "z=2" in message


def test_a_vdw_row_with_no_default_fails_naming_the_key(only_test_rules):
    message = _fault(_text(_row(1, *VDW_KEY, default="false"), _row(2, *VDW_KEY)))
    assert "vdw_radius" in message and "z=1" in message and "0 default" in message


def test_an_unregistered_quantity_source_fails_with_its_line(only_test_rules):
    message = _fault(_text(_row(1, *VDW_KEY), _row(2, "vdw_radius", "other_src")))
    assert "line 3" in message and "vdw_radius" in message and "other_src" in message


def test_a_covalent_row_under_a_vdw_source_is_unregistered(only_test_rules):
    message = _fault(_text(_row(1, "covalent_radius", "test_src")))
    assert "line 2" in message and "test_src" in message


def test_the_rule_unit_and_range_are_per_quantity_and_source(only_test_rules):
    too_small = _row(1, *VDW_KEY, value="0.9")
    assert "line 2" in _fault(_text(too_small, _row(2, *VDW_KEY)))
    wrong_unit = _row(1, *VDW_KEY).replace("angstrom", "pm")
    assert "line 2" in _fault(_text(wrong_unit, _row(2, *VDW_KEY)))


def test_packaged_covalent_values_are_unchanged_from_v031():
    table = elements._default_radii()
    by_variant = sorted(
        (s, z, v, val)
        for (q, s, z, v), val in table.by_variant.items()
        if q == "covalent_radius"
    )
    defaults = sorted(
        (s, z, val)
        for (q, s, z), val in table.defaults.items()
        if q == "covalent_radius"
    )
    text = "\n".join(f"{s}|{z}|{v}|{val!r}" for s, z, v, val in by_variant)
    text += "\n--\n" + "\n".join(f"{s}|{z}|{val!r}" for s, z, val in defaults)
    assert len(by_variant) == 217 and len(defaults) == 214
    assert hashlib.sha256(text.encode()).hexdigest() == COVALENT_SHA256
