"""Geometry tests. Section: the shared ``_checks`` helpers (slice 01); later slices add more."""

from __future__ import annotations

from decimal import Decimal

import numpy as np
import pytest

import eta_chemkit
from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.geom import _checks

pytestmark = pytest.mark.filterwarnings("error")

INDEX = ErrorCode.INVALID_ATOM_INDEX
INPUT = ErrorCode.INVALID_GEOMETRY_INPUT


def _code(exc_info) -> str:
    return exc_info.value.payload.error_code


# ---- package shape ---------------------------------------------------------------------


def test_geom_package_is_empty_and_not_imported_by_the_top_level():
    import subprocess
    import sys

    from eta_chemkit import geom

    assert geom.__all__ == []
    assert geom.__doc__
    code = "import sys, eta_chemkit; print('eta_chemkit.geom' in sys.modules)"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"
    assert not hasattr(eta_chemkit, "geom") or "geom" not in eta_chemkit.__all__


# ---- index rule ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad",
    [[True], [np.bool_(True)], [1.0], [-1], [3], [0, 1, 1], []],
    ids=["bool", "numpy-bool", "float", "negative", "n", "repeat", "empty"],
)
def test_check_indices_rejects_each_fault(bad):
    with pytest.raises(ChemKitError) as info:
        _checks.check_indices(bad, 3, name="atoms")
    assert _code(info) == INDEX


def test_check_indices_reports_offending_values_and_order():
    with pytest.raises(ChemKitError) as info:
        _checks.check_indices([0, 3, 1, 1], 3, name="atoms")
    assert info.value.payload.offending_atom_indices == (3,)  # range before repeats
    with pytest.raises(ChemKitError) as info:
        _checks.check_indices([0, 1, 1], 3, name="atoms")
    assert info.value.payload.offending_atom_indices == (1,)
    with pytest.raises(ChemKitError) as info:
        _checks.check_indices([-1], 3, name="atoms")
    assert info.value.payload.offending_atom_indices == (-1,)
    with pytest.raises(ChemKitError) as info:  # type before range
        _checks.check_indices([True, 9], 3, name="atoms")
    assert "integers" in info.value.payload.message


def test_check_indices_accepts_ints_numpy_ints_and_none():
    assert _checks.check_indices(None, 3, name="atoms") is None
    assert _checks.check_indices([2, np.int64(0)], 3, name="atoms") == (2, 0)
    assert _checks.check_indices(np.array([1, 2]), 3, name="atoms") == (1, 2)
    with pytest.raises(ChemKitError) as info:
        _checks.check_indices(None, 3, name="atoms", allow_none=False)
    assert _code(info) == INDEX
    with pytest.raises(ChemKitError) as info:
        _checks.check_indices("012", 3, name="atoms")
    assert _code(info) == INDEX


def test_check_index_and_check_distinct():
    assert _checks.check_index(np.int32(2), 3, name="i") == 2
    for bad in (True, np.bool_(False), 1.0, -1, 3, None):
        with pytest.raises(ChemKitError) as info:
            _checks.check_index(bad, 3, name="i")
        assert _code(info) == INDEX
    _checks.check_distinct(0, 1, 2)
    with pytest.raises(ChemKitError) as info:
        _checks.check_distinct(0, 1, 0)
    assert _code(info) == INDEX
    assert info.value.payload.offending_atom_indices == (0,)


# ---- input rule ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad",
    [
        np.array([True, False, True]),
        np.array([1 + 0j, 0, 0]),
        np.array([Decimal(1), 0, 0], dtype=object),
        [Decimal(1), 0, 0],
        np.array(["a", "b", "c"]),
        [1.0, 2.0],
        np.zeros((3, 1)),
        [np.nan, 0.0, 0.0],
        [np.inf, 0.0, 0.0],
    ],
    ids=["bool", "complex", "object", "decimal-list", "string", "shape", "shape2", "nan", "inf"],
)
def test_as_real_array_rejects_each_fault(bad):
    with pytest.raises(ChemKitError) as info:
        _checks.as_real_array(bad, (3,), name="v")
    assert _code(info) == INPUT
    assert "v" in info.value.payload.message


def test_as_real_array_any_n_rejects_empty_and_accepts_rows():
    with pytest.raises(ChemKitError) as info:
        _checks.as_real_array(np.zeros((0, 3)), (-1, 3), name="coords")
    assert _code(info) == INPUT
    out = _checks.as_real_array([[1, 2, 3]], (-1, 3), name="coords")
    assert out.shape == (1, 3)
    assert out.dtype == np.float64


def test_as_real_array_returns_a_copy_not_a_view():
    src = np.array([1.0, 2.0, 3.0])
    out = _checks.as_real_array(src, (3,), name="v")
    assert not np.shares_memory(out, src)
    out[0] = 99.0
    assert src[0] == 1.0
    ints = np.array([1, 2, 3], dtype=np.int64)
    assert _checks.as_real_array(ints, (3,), name="v").dtype == np.float64


@pytest.mark.parametrize("scale", [1e-200, 1e200, 1.0, 1e-300])
def test_as_nonzero_direction_normalises_tiny_and_huge(scale):
    unit = _checks.as_nonzero_direction([scale, 0, 0, 0], 4, name="d")
    assert abs(np.linalg.norm(unit) - 1.0) < 1e-15
    assert np.array_equal(unit, [1.0, 0.0, 0.0, 0.0])
    unit = _checks.as_nonzero_direction([scale, scale, 0], 3, name="d")
    assert abs(np.linalg.norm(unit) - 1.0) < 1e-15


@pytest.mark.parametrize("bad", [[0, 0, 0], [0.0, -0.0, 0.0], [1, 2], [np.nan, 1, 1]])
def test_as_nonzero_direction_rejects(bad):
    with pytest.raises(ChemKitError) as info:
        _checks.as_nonzero_direction(bad, 3, name="d")
    assert _code(info) == INPUT


@pytest.mark.parametrize(
    "bad", [True, np.bool_(True), np.nan, np.inf, -np.inf, "1", None, 1 + 0j, Decimal(1)]
)
def test_as_real_scalar_rejects(bad):
    with pytest.raises(ChemKitError) as info:
        _checks.as_real_scalar(bad, name="s")
    assert _code(info) == INPUT


@pytest.mark.parametrize("bad", [10**400, -(10**400)])
def test_as_real_scalar_rejects_an_int_too_large_for_a_float(bad):
    with pytest.raises(ChemKitError) as info:
        _checks.as_real_scalar(bad, name="s")
    assert _code(info) == INPUT


def test_as_real_array_rejects_a_cast_overflow_without_a_warning():
    big = np.array([np.longdouble("1e400"), 0, 0])
    with pytest.raises(ChemKitError) as info:
        _checks.as_real_array(big, (3,), name="x")
    assert _code(info) == INPUT


def test_as_real_scalar_positive_and_accepts():
    for ok in (1, 2.5, np.int8(3), np.float32(0.5), 0, -4.0):
        assert _checks.as_real_scalar(ok, name="s") == float(ok)
    for bad in (0, -1.0, np.float64(0.0)):
        with pytest.raises(ChemKitError) as info:
            _checks.as_real_scalar(bad, name="s", positive=True)
        assert _code(info) == INPUT
    assert _checks.as_real_scalar(2, name="s", positive=True) == 2.0


def test_as_asset():
    asset = ChemicalAsset(symbols=["H"], atomic_numbers=[1], coords=[(0.0, 0.0, 0.0)])
    assert _checks.as_asset(asset, name="a") is asset
    for bad in (None, "H", {"symbols": ["H"]}, np.zeros((1, 3))):
        with pytest.raises(ChemKitError) as info:
            _checks.as_asset(bad, name="a")
        assert _code(info) == INPUT


# ---- numeric guard ---------------------------------------------------------------------


def test_numeric_guard_converts_overflow_without_a_warning():
    with pytest.raises(ChemKitError) as info, _checks.numeric_guard():
        np.float64(1e308) * 10
    assert _code(info) == INPUT
    assert info.value.payload.error_code != ErrorCode.NON_FINITE_COORDINATE
    with pytest.raises(ChemKitError) as info, _checks.numeric_guard():
        np.sqrt(np.array([-1.0]))
    assert _code(info) == INPUT


def test_numeric_guard_is_transparent_otherwise():
    with _checks.numeric_guard():
        assert np.float64(2.0) * 3 == 6.0
    with pytest.raises(ZeroDivisionError), _checks.numeric_guard():
        _ = 1 / 0


def test_require_finite():
    _checks.require_finite(np.array([1.0, 2.0]), name="r")
    for bad in (np.array([np.nan]), np.array([1.0, np.inf])):
        with pytest.raises(ChemKitError) as info:
            _checks.require_finite(bad, name="r")
        assert _code(info) == INPUT
