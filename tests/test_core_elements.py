"""Element-symbol tests: C-1 (a digit run is bounded before ``int()``) and its v0.1.0 cases."""

from __future__ import annotations

import pytest

from eta_chemkit.core.elements import normalise_symbol
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.core.io_xyz import read_xyz

pytestmark = pytest.mark.filterwarnings("error")


@pytest.mark.parametrize("text", ["1" * 5000, "0" * 5000 + "1" * 5000, "1000", "0119", "119"])
def test_c1_long_or_large_digit_runs_are_invalid_element(text):
    with pytest.raises(ChemKitError) as info:
        normalise_symbol(text)
    assert info.value.payload.error_code == ErrorCode.INVALID_ELEMENT


@pytest.mark.parametrize("text", ["0", "000", "0" * 5000])
def test_c1_zero_is_invalid_element(text):
    with pytest.raises(ChemKitError) as info:
        normalise_symbol(text)
    assert info.value.payload.error_code == ErrorCode.INVALID_ELEMENT


@pytest.mark.parametrize(
    ("text", "symbol"),
    [("6", "C"), ("0006", "C"), ("  06 ", "C"), ("118", "Og"), ("0118", "Og"), ("cl", "Cl")],
)
def test_c1_accepted_forms_are_unchanged(text, symbol):
    assert normalise_symbol(text) == symbol


def test_c1_read_xyz_accepts_leading_zero_z():
    asset = read_xyz("1\ncomment\n0006 0.0 0.0 0.0\n")
    assert asset.symbols == ("C",)


def test_c1_read_xyz_rejects_a_huge_digit_run_as_a_parse_error():
    with pytest.raises(ChemKitError) as info:
        read_xyz("1\ncomment\n" + "1" * 5000 + " 0.0 0.0 0.0\n")
    assert info.value.payload.error_code == ErrorCode.XYZ_PARSE_ERROR
