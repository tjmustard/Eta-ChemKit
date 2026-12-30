"""Element-symbol tests: C-1 (a digit run is bounded before ``int()``) and its v0.1.0 cases."""

from __future__ import annotations

import csv
import io
import shutil
import subprocess
import sys
import zipfile
from importlib import resources

import pytest

from eta_chemkit.core import elements
from eta_chemkit.core.elements import SYMBOLS, covalent_radius, normalise_symbol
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


# --- Cordero 2008 covalent radii (OPR.0.2.0.4) -------------------------------------------------

HEADER = "z,symbol,quantity,source,variant,is_default,value,unit,locator"


def _csv_text() -> str:
    return (resources.files("eta_chemkit.core") / "data" / "element_data.csv").read_text(
        encoding="utf-8"
    )


def _rows() -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(_csv_text())))


def test_csv_has_exact_header_and_96_rows_in_z_order():
    text = _csv_text()
    assert text.splitlines()[0] == HEADER
    assert text.endswith("\n") and "\r" not in text
    rows = _rows()
    assert [int(r["z"]) for r in rows] == list(range(1, 97))
    assert all(r["symbol"] == SYMBOLS[int(r["z"]) - 1] for r in rows)


@pytest.mark.parametrize("row", _rows(), ids=lambda r: f"Z{r['z']}")
def test_covalent_radius_matches_its_csv_row(row):
    value = covalent_radius(int(row["z"]))
    assert isinstance(value, float)
    assert value == float(row["value"])
    assert 0.2 <= value <= 2.7
    assert covalent_radius(row["symbol"]) == value
    assert row["quantity"] == "covalent_radius" and row["source"] == "cordero2008"
    assert row["is_default"] == "true" and row["unit"] == "angstrom" and row["locator"]


def test_variant_labels_are_exactly_the_agreed_rows():
    variants = {r["symbol"]: r["variant"] for r in _rows() if r["variant"]}
    assert variants == {"C": "Csp3", "Mn": "h.s.", "Fe": "h.s.", "Co": "h.s."}


@pytest.mark.parametrize("z", [97, 118])
def test_z_97_to_118_is_missing_element_data(z):
    with pytest.raises(ChemKitError) as info:
        covalent_radius(z)
    assert info.value.payload.error_code == ErrorCode.MISSING_ELEMENT_DATA
    with pytest.raises(ChemKitError) as info:
        covalent_radius(SYMBOLS[z - 1])
    assert info.value.payload.error_code == ErrorCode.MISSING_ELEMENT_DATA


@pytest.mark.parametrize("bad", [True, False, "Xx", "cl", 0, 119, -1, 6.0, None, b"C"])
def test_covalent_radius_rejects_bad_elements(bad):
    with pytest.raises(ChemKitError) as info:
        covalent_radius(bad)
    assert info.value.payload.error_code == ErrorCode.INVALID_ELEMENT


def _good_rows() -> list[list[str]]:
    return [list(r.values()) for r in _rows()]


def _text(rows: list[list[str]], header: str = HEADER) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    for row in rows:
        writer.writerow(row)
    return header + "\n" + out.getvalue()


def _mutated(index: int, column: int, value: str) -> str:
    rows = _good_rows()
    rows[index][column] = value
    return _text(rows)


def _dup_rows() -> str:
    rows = _good_rows()
    rows.append(list(rows[0]))
    rows[-1][5] = "false"
    return _text(rows)


def _two_defaults() -> str:
    rows = _good_rows()
    rows.append(list(rows[0]))
    rows[-1][4] = "alt"
    return _text(rows)


def _no_default() -> str:
    rows = _good_rows()
    rows[0][5] = "false"
    return _text(rows)


MALFORMED = {
    "empty": "",
    "header": _text(_good_rows(), header=HEADER + ",extra"),
    "field_count": _text([r[:-1] for r in _good_rows()]),
    "duplicate_key": _dup_rows(),
    "two_defaults": _two_defaults(),
    "no_default": _no_default(),
    "is_default_value": _mutated(0, 5, "yes"),
    "symbol_mismatch": _mutated(0, 1, "He"),
    "z_not_number": _mutated(0, 0, "one"),
    "z_out_of_range": _mutated(0, 0, "119"),
    "value_nan": _mutated(0, 6, "nan"),
    "value_inf": _mutated(0, 6, "inf"),
    "value_text": _mutated(0, 6, "abc"),
    "value_low": _mutated(0, 6, "0.19"),
    "value_high": _mutated(0, 6, "2.71"),
    "unit": _mutated(0, 7, "pm"),
    "empty_locator": _mutated(0, 8, ""),
    "unknown_source": _mutated(0, 3, "nobody2000"),
    "missing_z": _text(_good_rows()[:-1]),
}


@pytest.mark.parametrize("name", sorted(MALFORMED))
def test_malformed_data_is_invalid_element_data(name):
    with pytest.raises(ChemKitError) as info:
        elements._parse_element_data(MALFORMED[name])
    assert info.value.payload.error_code == ErrorCode.INVALID_ELEMENT_DATA


def test_good_text_parses_and_names_the_line():
    assert len(elements._parse_element_data(_text(_good_rows()))) == 96
    with pytest.raises(ChemKitError) as info:
        elements._parse_element_data(MALFORMED["unit"])
    assert "line 2" in info.value.payload.message


def test_absent_resource_is_invalid_element_data(monkeypatch):
    class Gone:
        def __truediv__(self, _name):
            return self

        def read_text(self, **_kw):
            raise FileNotFoundError("gone")

    monkeypatch.setattr(elements.resources, "files", lambda _pkg: Gone())
    elements._default_radii.cache_clear()
    try:
        with pytest.raises(ChemKitError) as info:
            covalent_radius(6)
        assert info.value.payload.error_code == ErrorCode.INVALID_ELEMENT_DATA
    finally:
        monkeypatch.undo()
        elements._default_radii.cache_clear()


def test_import_does_not_read_the_data_file():
    code = (
        "import eta_chemkit, eta_chemkit.core.elements as e;"
        "assert e._default_radii.cache_info().currsize == 0;"
        "e.covalent_radius(6);"
        "assert e._default_radii.cache_info().currsize == 1"
    )
    subprocess.run([sys.executable, "-I", "-c", code], check=True)


def test_core_exports_covalent_radius():
    from eta_chemkit import core

    assert core.covalent_radius is covalent_radius
    assert "covalent_radius" in core.__all__


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv is not on PATH")
def test_wheel_carries_the_data_file(tmp_path):
    subprocess.run(
        ["uv", "build", "--wheel", "--offline", "--out-dir", str(tmp_path)],
        check=True,
        capture_output=True,
    )
    wheels = list(tmp_path.glob("*.whl"))
    assert len(wheels) == 1
    with zipfile.ZipFile(wheels[0]) as zf:
        assert "eta_chemkit/core/data/element_data.csv" in zf.namelist()
    code = (
        "import sys; sys.path.insert(0, sys.argv[1]);"
        "import eta_chemkit.core.elements as e;"
        "assert e.__file__.startswith(sys.argv[1]), e.__file__;"
        "assert e.covalent_radius(6) == float(sys.argv[2])"
    )
    carbon = next(r["value"] for r in _rows() if r["z"] == "6")
    subprocess.run([sys.executable, "-I", "-c", code, str(wheels[0]), carbon], check=True)
