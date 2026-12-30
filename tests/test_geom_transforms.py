"""Geometry tests: the shared ``_checks`` helpers (slice 01) and the transforms (slice 02)."""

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


def test_geom_package_exports_and_is_not_imported_by_the_top_level():
    import subprocess
    import sys

    from eta_chemkit import geom

    assert sorted(geom.__all__) == sorted(
        [
            "centroid",
            "translate",
            "rotate_rodrigues",
            "rotate_quaternion",
            "measure_distance",
            "measure_angle",
            "measure_dihedral",
        ]
    )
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


# ======================================================================================
# Slice 02: rigid transforms and internal-coordinate measures
# ======================================================================================

import math

from eta_chemkit.geom import (
    centroid,
    measure_angle,
    measure_dihedral,
    measure_distance,
    rotate_quaternion,
    rotate_rodrigues,
    translate,
)
from eta_chemkit.geom import transforms as T

DEGENERATE = ErrorCode.DEGENERATE_GEOMETRY
S3 = math.sqrt(3.0) / 2.0


def _asset(coords, **kw):
    n = len(coords)
    return ChemicalAsset.from_symbols(["C"] * n, coords, **kw)


def _frame(i, j, k, l_):
    return _asset([i, j, k, l_])


def _dihedral(l_):
    return measure_dihedral(_frame((1, 0, 0), (0, 0, 0), (0, 0, 1), l_), 0, 1, 2, 3)


def _arr(a):
    return np.array(a.coords)


RNG = np.random.default_rng(20261230)


def _random_asset(n=8, **kw):
    return _asset(RNG.uniform(-50, 50, size=(n, 3)).tolist(), **kw)


def _pairwise(x):
    return np.linalg.norm(x[:, None, :] - x[None, :, :], axis=-1)


# ---- constants and exports -------------------------------------------------------------


def test_constants_live_in_transforms():
    assert T.MIN_ARM_LENGTH == 1e-8
    assert T.DIHEDRAL_MIN_SIN == 1e-3


# ---- centroid --------------------------------------------------------------------------


def test_centroid_of_asset_array_and_subset():
    a = _asset([(0, 0, 0), (2, 0, 0), (0, 4, 6)])
    assert np.allclose(centroid(a), [2 / 3, 4 / 3, 2])
    assert np.allclose(centroid(a, [0, 1]), [1, 0, 0])
    c = centroid([[1, 2, 3]])
    assert c.shape == (3,) and c.dtype == np.float64
    assert np.allclose(centroid(np.array([[1, 2, 3], [3, 2, 1]], dtype=np.int64)), [2, 2, 2])


def test_centroid_returns_new_array_and_leaves_input_alone():
    x = np.array([[1.0, 2.0, 3.0]])
    before = x.copy()
    out = centroid(x)
    out[0] = 99.0
    assert np.array_equal(x, before)
    assert not np.shares_memory(out, x)


@pytest.mark.parametrize(
    "bad",
    [[], [0, 0], [5], [-1], [True], [1.0]],
    ids=["empty", "repeat", "range", "negative", "bool", "float"],
)
def test_centroid_index_faults(bad):
    with pytest.raises(ChemKitError) as info:
        centroid(_asset([(0, 0, 0), (1, 1, 1)]), bad)
    assert _code(info) == INDEX


@pytest.mark.parametrize(
    "bad",
    [
        np.zeros((0, 3)),
        np.zeros((2, 2)),
        np.zeros(3),
        [[True, False, True]],
        [[1j, 0, 0]],
        [[np.nan, 0, 0]],
        [["a", "b", "c"]],
    ],
    ids=["no-rows", "cols", "1d", "bool", "complex", "nan", "str"],
)
def test_centroid_input_faults(bad):
    with pytest.raises(ChemKitError) as info:
        centroid(bad)
    assert _code(info) == INPUT


def test_centroid_overflow_is_an_input_error():
    with pytest.raises(ChemKitError) as info:
        centroid([[1e308, 0, 0], [1e308, 0, 0]])
    assert _code(info) == INPUT


# ---- translate -------------------------------------------------------------------------


def test_translate_moves_coordinates_and_keeps_every_other_field():
    a = ChemicalAsset(
        symbols=("C", "O"),
        atomic_numbers=(6, 8),
        coords=((0, 0, 0), (1.2, 0, 0)),
        charge=1,
        multiplicity=2,
        bonds=({"i": 0, "j": 1, "order": 2.0},),
        atom_map_ids=(3, 0),
        provenance={"src": "test"},
    )
    b = translate(a, (1, 2, 3))
    assert b is not a
    assert np.allclose(_arr(b), [[1, 2, 3], [2.2, 2, 3]])
    for field in (
        "symbols",
        "atomic_numbers",
        "charge",
        "multiplicity",
        "bonds",
        "atom_map_ids",
        "provenance",
    ):
        assert getattr(b, field) == getattr(a, field)
    assert a.coords == ((0, 0, 0), (1.2, 0, 0))


@pytest.mark.parametrize(
    "bad",
    [
        (1, 2),
        (1, 2, 3, 4),
        (np.inf, 0, 0),
        (np.nan, 0, 0),
        (True, False, True),
        (1j, 0, 0),
        ("a", "b", "c"),
        [[1, 2, 3]],
    ],
    ids=["short", "long", "inf", "nan", "bool", "complex", "str", "2d"],
)
def test_translate_vector_faults(bad):
    with pytest.raises(ChemKitError) as info:
        translate(_asset([(0, 0, 0)]), bad)
    assert _code(info) == INPUT


def test_translate_non_asset_and_overflow():
    with pytest.raises(ChemKitError) as info:
        translate([[0, 0, 0]], (1, 0, 0))
    assert _code(info) == INPUT
    with pytest.raises(ChemKitError) as info:
        translate(_asset([(1e308, 0, 0)]), (1e308, 0, 0))
    assert _code(info) == INPUT


# ---- rotations -------------------------------------------------------------------------


def test_rotation_handedness_pin_about_plus_z():
    a = _asset([(1, 0, 0)])
    for out in (
        rotate_rodrigues(a, (0, 0, 1), 90, origin=(0, 0, 0)),
        rotate_quaternion(
            a, (math.cos(math.pi / 4), 0, 0, math.sin(math.pi / 4)), origin=(0, 0, 0)
        ),
    ):
        assert np.allclose(_arr(out), [[0, 1, 0]], atol=1e-12, rtol=0)


@pytest.mark.parametrize("angle", [0.0, 37.5, 90.0, 180.0, -123.4, 360.0, 725.0])
def test_rotations_preserve_distances_and_agree(angle):
    a = _random_asset()
    axis = RNG.normal(size=3)
    k = axis / np.linalg.norm(axis)
    origin = RNG.uniform(-50, 50, 3)
    r1 = rotate_rodrigues(a, axis, angle, origin=origin)
    half = math.radians(angle) / 2
    quat = (math.cos(half), *(math.sin(half) * k))
    r2 = rotate_quaternion(a, quat, origin=origin)
    r3 = rotate_quaternion(a, tuple(-c for c in quat), origin=origin)
    assert np.abs(_pairwise(_arr(r1)) - _pairwise(_arr(a))).max() <= 1e-12
    assert np.abs(_arr(r1) - _arr(r2)).max() <= 1e-12
    assert np.abs(_arr(r2) - _arr(r3)).max() <= 1e-12


def test_default_origin_is_centroid_of_rotated_atoms_and_subset_leaves_others_bitwise():
    a = _asset([(0, 0, 0), (2, 0, 0), (5, 5, 5), (7, 1, 3)])
    r = rotate_rodrigues(a, (0, 0, 1), 90.0)
    assert np.allclose(centroid(r), centroid(a), atol=1e-12)
    sub = rotate_rodrigues(a, (0, 0, 1), 90.0, subset=[0, 1])
    assert np.allclose(centroid(sub, [0, 1]), centroid(a, [0, 1]), atol=1e-12)
    assert sub.coords[2] == a.coords[2] and sub.coords[3] == a.coords[3]
    assert np.allclose(_arr(sub)[:2], [[1, -1, 0], [1, 1, 0]], atol=1e-12)
    q = rotate_quaternion(a, (1, 0, 0, 0), subset=[3])
    assert q.coords == a.coords  # identity: one atom about its own centroid


def test_rotation_keeps_other_fields_and_does_not_mutate():
    a = _asset([(0, 0, 0), (1, 0, 0)], charge=-1, atom_map_ids=(1, 2), provenance={"a": "b"})
    before = a.coords
    b = rotate_rodrigues(a, (0, 1, 0), 33)
    assert a.coords == before
    assert (b.charge, b.atom_map_ids, b.provenance, b.symbols) == (
        -1,
        (1, 2),
        {"a": "b"},
        a.symbols,
    )
    axis = np.array([0.0, 0.0, 2.0])
    origin = np.array([1.0, 1.0, 1.0])
    ax0, or0 = axis.copy(), origin.copy()
    rotate_rodrigues(a, axis, 10, origin=origin)
    assert np.array_equal(axis, ax0) and np.array_equal(origin, or0)


@pytest.mark.parametrize(
    "bad",
    [(0, 0, 0), (np.inf, 0, 1), (np.nan, 0, 1), (True, False, True), (1j, 0, 1), (1, 0), "xyz"],
    ids=["zero", "inf", "nan", "bool", "complex", "shape", "str"],
)
def test_rodrigues_axis_faults(bad):
    with pytest.raises(ChemKitError) as info:
        rotate_rodrigues(_asset([(0, 0, 0), (1, 0, 0)]), bad, 10)
    assert _code(info) == INPUT


@pytest.mark.parametrize(
    "bad",
    [
        (0, 0, 0, 0),
        (np.inf, 0, 0, 1),
        (np.nan, 0, 0, 1),
        (True, False, True, False),
        (1j, 0, 0, 1),
        (1, 0, 0),
        "wxyz",
    ],
    ids=["zero", "inf", "nan", "bool", "complex", "shape", "str"],
)
def test_quaternion_faults(bad):
    with pytest.raises(ChemKitError) as info:
        rotate_quaternion(_asset([(0, 0, 0), (1, 0, 0)]), bad)
    assert _code(info) == INPUT


@pytest.mark.parametrize(
    "bad",
    [True, np.nan, np.inf, "90", 1j, None, 10**400],
    ids=["bool", "nan", "inf", "str", "complex", "none", "huge"],
)
def test_rotate_angle_faults(bad):
    with pytest.raises(ChemKitError) as info:
        rotate_rodrigues(_asset([(0, 0, 0)]), (0, 0, 1), bad)
    assert _code(info) == INPUT


@pytest.mark.parametrize("bad", [(0, 0), (np.inf, 0, 0), (True, False, True), (1j, 0, 0), "abc"])
def test_rotate_origin_faults(bad):
    for fn, arg in ((rotate_rodrigues, ((0, 0, 1), 10)), (rotate_quaternion, ((1, 0, 0, 0),))):
        with pytest.raises(ChemKitError) as info:
            fn(_asset([(0, 0, 0)]), *arg, origin=bad)
        assert _code(info) == INPUT


@pytest.mark.parametrize("subset", [[], [0, 0], [9], [-1], [True], [0.5]])
def test_rotate_subset_faults(subset):
    with pytest.raises(ChemKitError) as info:
        rotate_rodrigues(_asset([(0, 0, 0), (1, 0, 0)]), (0, 0, 1), 10, subset=subset)
    assert _code(info) == INDEX


def test_rotate_check_order_index_before_direction_before_origin():
    a = _asset([(0, 0, 0), (1, 0, 0)])
    with pytest.raises(ChemKitError) as info:
        rotate_rodrigues(a, (0, 0, 0), True, origin="x", subset=[7])
    assert _code(info) == INDEX
    with pytest.raises(ChemKitError) as info:
        rotate_rodrigues(a, (0, 0, 1), True, origin="x")
    assert "angle_deg" in info.value.payload.message


def test_rotation_rejects_non_asset_and_overflow():
    with pytest.raises(ChemKitError) as info:
        rotate_rodrigues([[0, 0, 0]], (0, 0, 1), 10)
    assert _code(info) == INPUT
    big = _asset([(1e308, 0, 0), (-1e308, 0, 0)])
    with pytest.raises(ChemKitError) as info:
        rotate_rodrigues(big, (0, 0, 1), 10, origin=(-1e308, 0, 0))
    assert _code(info) == INPUT
    with pytest.raises(ChemKitError) as info:
        rotate_quaternion(big, (1, 0, 0, 0), origin=(-1e308, 0, 0))
    assert _code(info) == INPUT


def test_quaternion_scale_does_not_matter():
    a = _random_asset(4)
    r1 = rotate_quaternion(a, (1, 2, 3, 4), origin=(0, 0, 0))
    r2 = rotate_quaternion(a, (1e-5, 2e-5, 3e-5, 4e-5), origin=(0, 0, 0))
    assert np.abs(_arr(r1) - _arr(r2)).max() <= 1e-12


# ---- distance --------------------------------------------------------------------------


def test_measure_distance_and_index_faults():
    a = _asset([(0, 0, 0), (3, 4, 0), (0, 0, 1)])
    assert measure_distance(a, 0, 1) == 5.0
    assert isinstance(measure_distance(a, 0, 1), float)
    for args in ((0, 0), (0, 3), (-1, 1), (True, 1), (0, 1.0)):
        with pytest.raises(ChemKitError) as info:
            measure_distance(a, *args)
        assert _code(info) == INDEX
    with pytest.raises(ChemKitError) as info:
        measure_distance("x", 0, 1)
    assert _code(info) == INPUT
    with pytest.raises(ChemKitError) as info:
        measure_distance(_asset([(1e308, 0, 0), (-1e308, 0, 0)]), 0, 1)
    assert _code(info) == INPUT


def test_measure_indices_must_be_distinct():
    a = _asset([(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)])
    for call in (
        lambda: measure_angle(a, 0, 1, 0),
        lambda: measure_dihedral(a, 0, 1, 2, 0),
        lambda: measure_dihedral(a, 0, 1, 1, 2),
    ):
        with pytest.raises(ChemKitError) as info:
            call()
        assert _code(info) == INDEX


# ---- angle -----------------------------------------------------------------------------


def test_linear_angles_are_exact_not_errors():
    assert measure_angle(_asset([(0, 0, 0), (1, 0, 0), (2, 0, 0)]), 0, 1, 2) == 180.0
    assert measure_angle(_asset([(2, 0, 0), (0, 0, 0), (1, 0, 0)]), 0, 1, 2) == 0.0
    assert measure_angle(_asset([(0, 0, 0), (1, 0, 0), (1, 1, 0)]), 0, 1, 2) == pytest.approx(
        90.0, abs=1e-12
    )


def test_h2o_angle_from_stated_bond_length_and_angle():
    r, ang = 0.9572, 104.52
    t = math.radians(ang)
    a = ChemicalAsset.from_symbols(
        ["O", "H", "H"], [(0, 0, 0), (r, 0, 0), (r * math.cos(t), r * math.sin(t), 0)]
    )
    assert measure_angle(a, 1, 0, 2) == pytest.approx(ang, abs=1e-10)
    assert measure_distance(a, 0, 1) == pytest.approx(r, abs=1e-12)


def test_angle_degenerate_arms():
    a = _asset([(0, 0, 0), (1e-9, 0, 0), (1, 0, 0)])
    for args in ((0, 1, 2), (1, 0, 2), (2, 0, 1)):
        with pytest.raises(ChemKitError) as info:
            measure_angle(a, *args)
        assert _code(info) == DEGENERATE
    ok = _asset([(0, 0, 0), (2e-8, 0, 0), (0, 1, 0)])
    assert measure_angle(ok, 0, 1, 2) == pytest.approx(90.0, abs=1e-5)


# ---- dihedral --------------------------------------------------------------------------


def test_dihedral_pinned_values():
    assert _dihedral((0.5, S3, 1)) == pytest.approx(60.0, abs=1e-12)
    assert _dihedral((0.5, -S3, 1)) == pytest.approx(-60.0, abs=1e-12)
    assert _dihedral((1, 0, 1)) == pytest.approx(0.0, abs=1e-12)
    trans = _dihedral((-1, 0, 1))
    assert trans == pytest.approx(180.0, abs=1e-12) and trans > 0


def test_dihedral_never_returns_minus_180():
    for sign in (1.0, -1.0, 0.0):
        v = _dihedral((-1, sign * 0.0, 1))
        assert v == 180.0
    assert _dihedral((-1, 1e-14, 1)) > 179.0  # just inside the positive side
    assert _dihedral((-1, -1e-14, 1)) < -179.0  # a real, tiny negative twist stays negative


def test_dihedral_degeneracy_thresholds():
    def chain(angle_deg):
        t = math.radians(angle_deg)
        return _frame((1, 0, 0), (0, 0, 0), (math.cos(t), math.sin(t), 0), (0.5, 1.0, 1.0))

    for ang in (180.0, 0.0, 179.99):
        with pytest.raises(ChemKitError) as info:
            measure_dihedral(chain(ang), 0, 1, 2, 3)
        assert _code(info) == DEGENERATE
        assert "sine" in info.value.payload.message
    assert math.isfinite(measure_dihedral(chain(179.9), 0, 1, 2, 3))
    assert math.isfinite(measure_dihedral(chain(0.2), 0, 1, 2, 3))


def test_dihedral_second_pair_degeneracy_and_arm_length():
    lin = _frame((0, 1, 0), (0, 0, 0), (1, 0, 0), (2, 0, 0))
    with pytest.raises(ChemKitError) as info:
        measure_dihedral(lin, 0, 1, 2, 3)
    assert _code(info) == DEGENERATE
    short = _frame((1, 0, 0), (0, 0, 0), (0, 0, 1), (0, 1e-9, 1))
    with pytest.raises(ChemKitError) as info:
        measure_dihedral(short, 0, 1, 2, 3)
    assert _code(info) == DEGENERATE
    assert "arm length" in info.value.payload.message


def test_dihedral_sign_is_invariant_to_rotation_and_flips_under_mirror():
    a = _frame((1, 0, 0), (0, 0, 0), (0, 0, 1), (0.5, S3, 1))
    r = rotate_rodrigues(a, (1, 2, 3), 71.0, origin=(1, 1, 1))
    assert measure_dihedral(r, 0, 1, 2, 3) == pytest.approx(60.0, abs=1e-10)
    m = _asset([(x, -y, z) for x, y, z in a.coords])
    assert measure_dihedral(m, 0, 1, 2, 3) == pytest.approx(-60.0, abs=1e-10)


def test_measures_overflow_is_an_input_error():
    big = _frame((1e308, 0, 0), (-1e308, 0, 0), (0, 1e308, 0), (0, 0, 1e308))
    for call in (
        lambda: measure_angle(big, 0, 1, 2),
        lambda: measure_dihedral(big, 0, 1, 2, 3),
    ):
        with pytest.raises(ChemKitError) as info:
            call()
        assert _code(info) == INPUT


# ---- no escapes, no mutation -----------------------------------------------------------


def test_extremes_never_leak_bare_exceptions_or_warnings():
    huge = [10**400, -(10**400), np.longdouble("1e400"), 1e308, np.inf, np.nan]
    a = _asset([(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)])
    calls = []
    for h in huge:
        calls += [
            lambda h=h: translate(a, (h, 0, 0)),
            lambda h=h: centroid([[h, 0, 0]]),
            lambda h=h: rotate_rodrigues(a, (h, 0, 1), 10),
            lambda h=h: rotate_rodrigues(a, (0, 0, 1), h),
            lambda h=h: rotate_rodrigues(a, (0, 0, 1), 10, origin=(h, 0, 0)),
            lambda h=h: rotate_quaternion(a, (h, 0, 0, 1)),
            lambda h=h: rotate_quaternion(a, (1, 0, 0, 0), origin=(h, 0, 0)),
        ]
    for call in calls:
        try:
            call()
        except ChemKitError as exc:
            assert exc.payload.error_code == INPUT
        # 1e308 may legitimately succeed (centroid of one atom); anything else is a ChemKitError


def test_inputs_unchanged_and_results_are_not_views():
    a = _random_asset(5)
    snapshot = a.model_dump()
    for out in (
        translate(a, (1, 1, 1)),
        rotate_rodrigues(a, (1, 0, 0), 20),
        rotate_quaternion(a, (1, 1, 0, 0)),
    ):
        assert out is not a
    measure_distance(a, 0, 1)
    measure_angle(a, 0, 1, 2)
    measure_dihedral(a, 0, 1, 2, 3)
    assert a.model_dump() == snapshot
    c = centroid(a)
    assert c.flags.writeable and not np.shares_memory(c, a.coords_array())
