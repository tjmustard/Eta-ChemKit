"""Geometry tests: ``_checks`` (01), transforms (02), alignment and mapping (03), bonds (05)."""

from __future__ import annotations

import pickle
from decimal import Decimal

import numpy as np
import pytest

import eta_chemkit
from eta_chemkit import geom as _geom
from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.geom import (
    AlignmentResult,
    MappingResult,
    ZMatrixRow,
    _checks,
    kabsch_align,
    map_conserved_core,
    xyz_to_zmatrix,
    zmatrix_to_xyz,
)
from eta_chemkit.geom import alignment as _alignment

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
            "kabsch_align",
            "infer_bonds",
            "BondRule",
            "BOND_RULES",
            "map_conserved_core",
            "AlignmentResult",
            "MappingResult",
            "ZMatrixRow",
            "xyz_to_zmatrix",
            "zmatrix_to_xyz",
            "ScanZMatrix",
            "RingClosure",
            "ScanFrame",
            "build_focused_zmatrix",
            "build_double_ended_zmatrix",
            "select_ring_cut_bond",
            "scan_bond",
            "scan_angle",
            "scan_dihedral",
        ]
    )
    assert len(geom.__all__) == 26
    assert geom.__doc__
    code = "import sys, eta_chemkit; print('eta_chemkit.geom' in sys.modules)"
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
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
    ids=[
        "bool",
        "complex",
        "object",
        "decimal-list",
        "string",
        "shape",
        "shape2",
        "nan",
        "inf",
    ],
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
    "bad",
    [True, np.bool_(True), np.nan, np.inf, -np.inf, "1", None, 1 + 0j, Decimal(1)],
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
    assert np.allclose(
        centroid(np.array([[1, 2, 3], [3, 2, 1]], dtype=np.int64)), [2, 2, 2]
    )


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
    a = _asset(
        [(0, 0, 0), (1, 0, 0)], charge=-1, atom_map_ids=(1, 2), provenance={"a": "b"}
    )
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
    [
        (0, 0, 0),
        (np.inf, 0, 1),
        (np.nan, 0, 1),
        (True, False, True),
        (1j, 0, 1),
        (1, 0),
        "xyz",
    ],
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


@pytest.mark.parametrize(
    "bad", [(0, 0), (np.inf, 0, 0), (True, False, True), (1j, 0, 0), "abc"]
)
def test_rotate_origin_faults(bad):
    for fn, arg in (
        (rotate_rodrigues, ((0, 0, 1), 10)),
        (rotate_quaternion, ((1, 0, 0, 0),)),
    ):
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
    assert measure_angle(
        _asset([(0, 0, 0), (1, 0, 0), (1, 1, 0)]), 0, 1, 2
    ) == pytest.approx(90.0, abs=1e-12)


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
    assert (
        _dihedral((-1, -1e-14, 1)) < -179.0
    )  # a real, tiny negative twist stays negative


def test_dihedral_degeneracy_thresholds():
    def chain(angle_deg):
        t = math.radians(angle_deg)
        return _frame(
            (1, 0, 0), (0, 0, 0), (math.cos(t), math.sin(t), 0), (0.5, 1.0, 1.0)
        )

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


# ---- alignment and conserved-core overlay (slice 03) -----------------------------------

CHFClBr_SYMBOLS = ["C", "H", "F", "Cl", "Br"]
CHFClBr_COORDS = [
    (0.0, 0.0, 0.0),
    (0.63, 0.63, 0.63),
    (-0.78, -0.78, 0.78),
    (-1.02, 1.02, -1.02),
    (1.12, -1.12, -1.12),
]


def _chfclbr(coords=CHFClBr_COORDS, **kw):
    return ChemicalAsset.from_symbols(CHFClBr_SYMBOLS, coords, **kw)


def _horn_rmsd(p, q):
    """Independent oracle: Horn (1987) unit-quaternion absolute orientation, RMSD only."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    pc, qc = p - p.mean(axis=0), q - q.mean(axis=0)
    s = pc.T @ qc
    sxx, sxy, sxz = s[0]
    syx, syy, syz = s[1]
    szx, szy, szz = s[2]
    n = np.array(
        [
            [sxx + syy + szz, syz - szy, szx - sxz, sxy - syx],
            [syz - szy, sxx - syy - szz, sxy + syx, szx + sxz],
            [szx - sxz, sxy + syx, -sxx + syy - szz, syz + szy],
            [sxy - syx, szx + sxz, syz + szy, -sxx - syy + szz],
        ]
    )
    vals, vecs = np.linalg.eigh(n)
    w, x, y, z = vecs[:, np.argmax(vals)]
    rot = np.array(
        [
            [w * w + x * x - y * y - z * z, 2 * (x * y - w * z), 2 * (x * z + w * y)],
            [2 * (x * y + w * z), w * w - x * x + y * y - z * z, 2 * (y * z - w * x)],
            [2 * (x * z - w * y), 2 * (y * z + w * x), w * w - x * x - y * y + z * z],
        ]
    )
    moved = pc @ rot.T
    return float(np.sqrt(np.mean(np.sum((moved - qc) ** 2, axis=1))))


def _moved(asset, axis=(1.0, 2.0, 3.0), angle=71.0, shift=(4.0, -5.0, 6.0)):
    return translate(rotate_rodrigues(asset, axis, angle, origin=(0, 0, 0)), shift)


def test_pinned_asset_is_not_planar_or_reflection_degenerate():
    x = np.array(CHFClBr_COORDS)
    sv = np.linalg.svd(x - x.mean(axis=0), compute_uv=False)
    assert np.all(sv > 0.1)
    assert abs(sv[0] - sv[1]) > 0.05 and abs(sv[1] - sv[2]) > 0.05


def test_alignment_constants_and_value_models():
    assert _alignment.KABSCH_RANK_TOL == 1e-6
    ref = _chfclbr()
    _, res = kabsch_align(_moved(ref), ref)
    assert isinstance(res, AlignmentResult)
    assert pickle.loads(pickle.dumps(res)) == res
    assert hash(res) == hash(pickle.loads(pickle.dumps(res)))
    _, again = kabsch_align(_moved(ref), ref)
    assert again == res
    rot, trans = res.rotation_array(), res.translation_array()
    assert rot.shape == (3, 3) and rot.dtype == np.float64 and not rot.flags.writeable
    assert (
        trans.shape == (3,) and trans.dtype == np.float64 and not trans.flags.writeable
    )
    assert not np.shares_memory(rot, res.rotation_array())


def test_synthetic_rigid_motion_is_recovered():
    ref = _chfclbr()
    mobile = _moved(ref)
    aligned, res = kabsch_align(mobile, ref)
    assert res.rmsd < 1e-10
    assert res.max_deviation < 1e-10
    assert res.n_pairs == 5 and res.degenerate is False
    assert np.allclose(_arr(aligned), _arr(ref), atol=1e-10)
    assert abs(np.linalg.det(res.rotation_array()) - 1.0) <= 1e-12
    print("recovered rmsd", res.rmsd)


def test_aligned_asset_keeps_every_other_field_and_inputs_are_unchanged():
    ref = _chfclbr()
    mobile = _chfclbr(
        _moved(ref).coords,
        charge=1,
        multiplicity=2,
        bonds=({"i": 0, "j": 1, "order": 1.0},),
        atom_map_ids=(1, 2, 3, 4, 5),
        provenance={"src": "test"},
    )
    snap_m, snap_r = mobile.model_dump(), ref.model_dump()
    aligned, _ = kabsch_align(mobile, ref)
    assert mobile.model_dump() == snap_m and ref.model_dump() == snap_r
    for field in (
        "symbols",
        "atomic_numbers",
        "charge",
        "multiplicity",
        "bonds",
        "atom_map_ids",
    ):
        assert getattr(aligned, field) == getattr(mobile, field)
    assert aligned.provenance == mobile.provenance


def test_subset_pairs_move_the_whole_mobile_asset():
    ref = _chfclbr()
    mobile = _moved(ref)
    aligned, res = kabsch_align(mobile, ref, [0, 1, 2, 3], [0, 1, 2, 3])
    assert res.n_pairs == 4 and res.rmsd < 1e-10
    assert np.allclose(
        _arr(aligned), _arr(ref), atol=1e-10
    )  # the unpaired atom moved too
    # reordered pairing
    aligned, res = kabsch_align(mobile, ref, [3, 2, 1, 0], [3, 2, 1, 0])
    assert res.rmsd < 1e-10


def test_mirror_image_gets_a_proper_rotation_and_matches_the_horn_oracle():
    ref = _chfclbr()
    mirror = _chfclbr([(-x, y, z) for x, y, z in CHFClBr_COORDS])
    _, res = kabsch_align(mirror, ref)
    rot = res.rotation_array()
    assert abs(np.linalg.det(rot) - 1.0) <= 1e-12
    assert np.allclose(rot.T @ rot, np.eye(3), atol=1e-12)
    assert res.rmsd > 0.1
    oracle = _horn_rmsd(_arr(mirror), _arr(ref))
    assert abs(res.rmsd - oracle) <= 1e-9
    assert res.degenerate is False
    print("mirror det", np.linalg.det(rot), "rmsd", res.rmsd, "oracle", oracle)


def test_random_clouds_match_the_oracle():
    rng = np.random.default_rng(7)
    for _ in range(25):
        p = rng.uniform(-5, 5, (7, 3))
        q = rng.uniform(-5, 5, (7, 3))
        _, res = kabsch_align(_asset(p.tolist()), _asset(q.tolist()))
        assert abs(res.rmsd - _horn_rmsd(p, q)) <= 1e-9
        assert abs(np.linalg.det(res.rotation_array()) - 1.0) <= 1e-12
        assert res.max_deviation >= res.rmsd


@pytest.mark.parametrize(
    "points",
    [
        [(0, 0, 0), (1, 0, 0), (3, 0, 0)],
        [(1, 1, 1), (1, 1, 1), (1, 1, 1)],
        [(0, 0, 0), (1, 1, 1), (-2, -2, -2), (5, 5, 5)],
    ],
    ids=["collinear", "coincident", "collinear-4"],
)
def test_degenerate_sets_are_flagged_and_still_proper_and_optimal(points):
    p = np.array(points, float)
    q = np.array(
        [(0.2, 0, 0), (0, 2, 0), (0, 0, 1)][: len(p)] + [(3, 1, 0)] * (len(p) - 3),
        float,
    )
    _, res = kabsch_align(_asset(p.tolist()), _asset(q.tolist()))
    rot = res.rotation_array()
    assert res.degenerate is True
    assert abs(np.linalg.det(rot) - 1.0) <= 1e-12
    assert np.allclose(rot.T @ rot, np.eye(3), atol=1e-12)
    assert abs(res.rmsd - _horn_rmsd(p, q)) <= 1e-9


def test_coincident_pairs_on_both_sides_are_degenerate_with_zero_rmsd():
    a = _asset([(1, 1, 1)] * 3)
    _, res = kabsch_align(a, a)
    assert res.degenerate is True and res.rmsd == 0.0


def test_planar_sets_with_a_flipped_fit_are_not_degenerate_when_spread():
    ref = _asset([(0, 0, 0), (2, 0, 0), (0, 3, 0), (1, 1, 0)])
    _, res = kabsch_align(ref, ref)
    assert res.degenerate is False and res.rmsd < 1e-10


def test_alignment_error_order_and_codes():
    a, b = _asset([(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)]), _asset([(0, 0, 0)] * 3)
    cases = [
        (lambda: kabsch_align("x", a), INPUT),
        (lambda: kabsch_align(a, None), INPUT),
        (lambda: kabsch_align(a, b), ErrorCode.LENGTH_MISMATCH),  # both None, 4 vs 3
        (lambda: kabsch_align(a, a, [0, 1, 2], [0, 1]), ErrorCode.LENGTH_MISMATCH),
        (lambda: kabsch_align(a, a, [0, 1, 2], None), ErrorCode.LENGTH_MISMATCH),
        (lambda: kabsch_align(a, a, None, [0, 1, 2]), ErrorCode.LENGTH_MISMATCH),
        (lambda: kabsch_align(a, a, [0, 1], [0, 1]), ErrorCode.DEGENERATE_GEOMETRY),
        (lambda: kabsch_align(a, a, [0, 1, 2], [0, 1, 4]), INDEX),
        (lambda: kabsch_align(a, a, [0, 1, 1], [0, 1, 2]), INDEX),
        (lambda: kabsch_align(a, a, [-1, 0, 1], [0, 1, 2]), INDEX),
        (lambda: kabsch_align(a, a, [True, 0, 1], [0, 1, 2]), INDEX),
        (lambda: kabsch_align(a, a, [], [0, 1, 2]), INDEX),
        # index faults come before length faults
        (lambda: kabsch_align(a, a, [0, 9], [0, 1, 2]), INDEX),
    ]
    for call, code in cases:
        with pytest.raises(ChemKitError) as info:
            call()
        assert _code(info) == code


def test_alignment_extremes_never_leak_bare_exceptions_or_warnings():
    ref = _chfclbr()
    for h in (1e150, 1e200, 1e308):
        big = _chfclbr([(h * x, h * y, h * z) for x, y, z in CHFClBr_COORDS])
        try:
            kabsch_align(big, ref)
            kabsch_align(ref, big)
        except ChemKitError as exc:
            assert exc.payload.error_code == INPUT
    for tiny in (1e-160, 1e-300):
        small = _chfclbr([(tiny * x, tiny * y, tiny * z) for x, y, z in CHFClBr_COORDS])
        try:
            kabsch_align(small, small)
        except ChemKitError as exc:
            assert exc.payload.error_code in (INPUT, ErrorCode.DEGENERATE_GEOMETRY)


def test_linalg_error_becomes_invalid_geometry_input(monkeypatch):
    def boom(_):
        raise np.linalg.LinAlgError("no convergence")

    monkeypatch.setattr(_alignment.np.linalg, "svd", boom)
    with pytest.raises(ChemKitError) as info:
        kabsch_align(_chfclbr(), _chfclbr())
    assert _code(info) == INPUT


def test_map_conserved_core_invariants():
    target = _chfclbr()
    source = _moved(target)
    res = map_conserved_core(source, target, [0, 1, 2, 3], [0, 1, 2, 3])
    assert isinstance(res, MappingResult)
    assert res.core_rmsd < 1e-10
    assert res.core_pairs == ((0, 0), (1, 1), (2, 2), (3, 3))
    assert res.core_rmsd == res.alignment.rmsd
    assert max(res.deviations) == res.alignment.max_deviation
    d = np.array(res.deviations)
    assert res.core_rmsd == pytest.approx(float(np.sqrt(np.mean(d**2))), rel=1e-15)
    assert np.allclose(_arr(res.aligned), _arr(target), atol=1e-10)
    assert pickle.loads(pickle.dumps(res)) == res
    assert hash(res) == hash(pickle.loads(pickle.dumps(res)))


def test_map_conserved_core_invariants_with_nonzero_deviation():
    rng = np.random.default_rng(3)
    p, q = rng.uniform(-3, 3, (6, 3)), rng.uniform(-3, 3, (6, 3))
    src, tgt = _asset(p.tolist()), _asset(q.tolist())
    res = map_conserved_core(src, tgt, [0, 1, 2, 4, 5], [5, 4, 3, 1, 0])
    d = np.array(res.deviations)
    assert res.core_rmsd == res.alignment.rmsd
    assert max(res.deviations) == res.alignment.max_deviation
    assert res.core_rmsd == pytest.approx(float(np.sqrt(np.mean(d**2))), rel=1e-15)
    assert res.core_pairs == ((0, 5), (1, 4), (2, 3), (4, 1), (5, 0))


def test_map_conserved_core_errors_and_order():
    t = _chfclbr()
    s = _chfclbr()
    cases = [
        (lambda: map_conserved_core(None, t, [0, 1, 2], [0, 1, 2]), INPUT),
        (lambda: map_conserved_core(s, "t", [0, 1, 2], [0, 1, 2]), INPUT),
        (lambda: map_conserved_core(s, t, None, [0, 1, 2]), INDEX),
        (lambda: map_conserved_core(s, t, [0, 1, 2], []), INDEX),
        (lambda: map_conserved_core(s, t, [0, 0, 2], [0, 1, 2]), INDEX),
        (lambda: map_conserved_core(s, t, [0, 1, 7], [0, 1, 2]), INDEX),
        (
            lambda: map_conserved_core(s, t, [0, 1, 2], [0, 1]),
            ErrorCode.LENGTH_MISMATCH,
        ),
        (
            lambda: map_conserved_core(s, t, [0, 1], [0, 1]),
            ErrorCode.DEGENERATE_GEOMETRY,
        ),
        (
            lambda: map_conserved_core(s, t, [0, 1, 2], [0, 1, 3]),
            ErrorCode.CORE_MISMATCH,
        ),
    ]
    for call, code in cases:
        with pytest.raises(ChemKitError) as info:
            call()
        assert _code(info) == code
    with pytest.raises(ChemKitError) as info:
        map_conserved_core(s, t, [0, 1, 2], [0, 1, 3])
    assert info.value.payload.offending_atom_indices == (2,)


def test_map_conserved_core_does_not_mutate_inputs():
    t = _chfclbr()
    s = _moved(t)
    snaps = (s.model_dump(), t.model_dump())
    map_conserved_core(s, t, [0, 1, 2], [0, 1, 2])
    assert (s.model_dump(), t.model_dump()) == snaps


# ======================================================================================
# Slice 05: bond inference, exports, import isolation and the fault sweep
# ======================================================================================

import os
import time
import tracemalloc

from eta_chemkit import covalent_radius
from eta_chemkit.geom import infer_bonds
from eta_chemkit.geom import mapping as _mapping

MISSING = ErrorCode.MISSING_ELEMENT_DATA


def _pairs(asset, **kw):
    return [(b.i, b.j) for b in infer_bonds(asset, **kw)]


def _water():
    r, half = 0.9572, math.radians(104.52 / 2)  # O-H length (angstrom) and H-O-H angle
    return ChemicalAsset.from_symbols(
        ["O", "H", "H"],
        [
            (0, 0, 0),
            (r * math.sin(half), r * math.cos(half), 0),
            (-r * math.sin(half), r * math.cos(half), 0),
        ],
    )


def _ethane():
    cc, ch, theta = 1.54, 1.09, math.radians(109.4712)  # C-C, C-H and the H-C-C angle
    coords, symbols = [(0, 0, 0), (0, 0, cc)], ["C", "C"]
    for k in range(3):
        a = math.radians(120 * k)  # staggered: the far carbon's H are 60 degrees round
        coords.append(
            (
                ch * math.sin(theta) * math.cos(a),
                ch * math.sin(theta) * math.sin(a),
                ch * math.cos(theta),
            )
        )
        b = a + math.radians(60)
        coords.append(
            (
                ch * math.sin(theta) * math.cos(b),
                ch * math.sin(theta) * math.sin(b),
                cc - ch * math.cos(theta),
            )
        )
        symbols += ["H", "H"]
    return ChemicalAsset.from_symbols(symbols, coords)


def _benzene():
    cc, ch = 1.397, 1.087  # C-C and C-H lengths; a regular hexagon
    coords, symbols = [], []
    for k in range(6):
        a = math.radians(60 * k)
        coords.append((cc * math.cos(a), cc * math.sin(a), 0.0))
        coords.append(((cc + ch) * math.cos(a), (cc + ch) * math.sin(a), 0.0))
        symbols += ["C", "H"]
    return ChemicalAsset.from_symbols(symbols, coords)


def test_infer_bonds_pinned_graphs():
    assert _pairs(_water()) == [(0, 1), (0, 2)]
    assert len(infer_bonds(_ethane())) == 7
    assert _pairs(_ethane())[0] == (0, 1)
    assert len(infer_bonds(_benzene())) == 12
    assert infer_bonds(ChemicalAsset.from_symbols(["He"], [(0, 0, 0)])) == ()


def test_infer_bonds_result_shape():
    bonds = infer_bonds(_benzene())
    assert isinstance(bonds, tuple) and all(b.order == 1.0 and b.i < b.j for b in bonds)
    assert [(b.i, b.j) for b in bonds] == sorted((b.i, b.j) for b in bonds)
    assert infer_bonds(_benzene()) == bonds


def test_infer_bonds_ignores_existing_bonds():
    water = _water()
    declared = water.model_copy(update={"bonds": ({"i": 1, "j": 2, "order": 2.0},)})
    assert infer_bonds(declared) == infer_bonds(water)


def test_infer_bonds_h2_threshold_is_inclusive_and_exact_to_a_micro_angstrom():
    def h2(d):
        return ChemicalAsset.from_symbols(["H", "H"], [(0, 0, 0), (0, 0, d)])

    assert _pairs(h2(0.741)) == [(0, 1)]
    threshold = 1.20 * 2 * covalent_radius("H")
    assert _pairs(h2(threshold - 1e-6)) == [(0, 1)]
    assert _pairs(h2(threshold + 1e-6)) == []
    assert _pairs(h2(1.5), scale=2.5) == [(0, 1)]  # scale widens the rule
    assert _pairs(h2(0.741), scale=0.5) == []


def test_infer_bonds_blocked_equals_direct(monkeypatch):
    assert _mapping._BOND_BLOCK_ROWS == 256
    rng = np.random.default_rng(20261231)
    coords = rng.uniform(-50, 50, size=(300, 3))
    z = rng.integers(1, 37, size=300)
    asset = ChemicalAsset.from_symbols(
        [eta_chemkit.core.elements.z_to_symbol(int(k)) for k in z], coords.tolist()
    )
    radii = np.array([covalent_radius(int(k)) for k in z])
    monkeypatch.setattr(_mapping, "_BOND_BLOCK_ROWS", 7)
    for scale in (1.20, 12.0):
        dist = np.linalg.norm(coords[:, None, :] - coords[None, :, :], axis=-1)
        near = dist <= scale * (radii[:, None] + radii[None, :])
        expected = [(i, j) for i in range(300) for j in range(i + 1, 300) if near[i, j]]
        assert _pairs(asset, scale=scale) == expected
        assert expected or scale == 1.20
    assert len(expected) > 100  # the wide scale really exercises the blocks


def test_infer_bonds_missing_element_data_names_every_atom_before_any_distance():
    asset = ChemicalAsset.from_symbols(
        ["C", "Bk", "H", "Og", "Bk"],
        [(0, 0, 0), (1, 0, 0), (2, 0, 0), (3, 0, 0), (4, 0, 0)],
    )
    with pytest.raises(ChemKitError) as info:
        infer_bonds(asset)
    assert _code(info) == MISSING
    assert info.value.payload.offending_atom_indices == (1, 3, 4)
    # element data is checked before any distance: a coordinate overflow does not pre-empt it
    huge = ChemicalAsset.from_symbols(["Bk", "H"], [(1e308, 0, 0), (-1e308, 0, 0)])
    with pytest.raises(ChemKitError) as info:
        infer_bonds(huge)
    assert _code(info) == MISSING


@pytest.mark.parametrize(
    "bad",
    [
        True,
        False,
        0,
        0.0,
        -1.0,
        float("nan"),
        float("inf"),
        "1.2",
        10**400,
        np.longdouble("1e400"),
        1e308,
    ],
)
def test_infer_bonds_scale_faults(bad):
    with pytest.raises(ChemKitError) as info:
        infer_bonds(_water(), scale=bad)
    assert _code(info) == INPUT


def test_infer_bonds_validation_order_asset_then_scale_then_elements():
    bk = ChemicalAsset.from_symbols(["Bk"], [(0, 0, 0)])
    with pytest.raises(ChemKitError) as info:
        infer_bonds("water", scale=-1)
    assert _code(info) == INPUT and "asset" in info.value.payload.message
    with pytest.raises(ChemKitError) as info:
        infer_bonds(bk, scale=-1)
    assert _code(info) == INPUT and "scale" in info.value.payload.message


def test_infer_bonds_numeric_extremes_are_input_errors():
    wide = ChemicalAsset.from_symbols(["H", "H"], [(1e308, 0, 0), (-1e308, 0, 0)])
    with pytest.raises(ChemKitError) as info:
        infer_bonds(wide)
    assert _code(info) == INPUT


def test_infer_bonds_does_not_mutate_the_asset():
    water = _water()
    snapshot = water.model_dump()
    infer_bonds(water)
    assert water.model_dump() == snapshot


def test_infer_bonds_propagates_invalid_element_data(monkeypatch):
    def broken(z):
        raise ChemKitError(error_code=ErrorCode.INVALID_ELEMENT_DATA, message="damaged")

    monkeypatch.setattr(_mapping, "covalent_radius", broken)
    with pytest.raises(ChemKitError) as info:
        infer_bonds(_water())
    assert _code(info) == ErrorCode.INVALID_ELEMENT_DATA


@pytest.mark.skipif(
    not os.environ.get("ETA_CHEMKIT_BENCH"), reason="informational 1e4-atom run"
)
def test_infer_bonds_ten_thousand_atoms_informational():
    rng = np.random.default_rng(20261230)
    n = 10_000
    z = rng.integers(1, 37, size=n)
    symbols = [eta_chemkit.core.elements.z_to_symbol(int(k)) for k in z]
    asset = ChemicalAsset.from_symbols(
        symbols, rng.uniform(-50, 50, size=(n, 3)).tolist()
    )
    tracemalloc.start()
    t0 = time.perf_counter()
    bonds = infer_bonds(asset)
    wall = time.perf_counter() - t0
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    print(
        f"BENCH n={n} bonds={len(bonds)} wall_s={wall:.2f} tracemalloc_peak_mb={peak / 1e6:.1f}"
    )


# ---- the fault sweep: every public function, one fault each ------------------------------

_A = ChemicalAsset.from_symbols(
    ["C", "C", "C", "C"], [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)]
)
_N = ChemicalAsset.from_symbols(
    ["C", "C", "N", "C"], [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)]
)
_THREE = ChemicalAsset.from_symbols(["C", "C", "C"], [(0, 0, 0), (1, 0, 0), (0, 1, 0)])
_COINCIDENT = ChemicalAsset.from_symbols(
    ["C"] * 4, [(0, 0, 0), (0, 0, 0), (1, 0, 0), (0, 1, 0)]
)
_BENT = ChemicalAsset.from_symbols(
    ["C"] * 4, [(0, 1e-6, 0), (1, 0, 0), (2, 0, 0), (2, 1, 0)]
)
_WIDE = ChemicalAsset.from_symbols(
    ["C", "C", "C", "C"], [(1e308, 0, 0), (-1e308, 0, 0), (0, 1e308, 0), (0, 0, 1e308)]
)
_OG = ChemicalAsset.from_symbols(
    ["Og", "C", "C", "C"], [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)]
)
_NAN = float("nan")
_Z = (0, 0, 1)
_DEGEN = ErrorCode.DEGENERATE_GEOMETRY
_LEN = ErrorCode.LENGTH_MISMATCH
_BADEL = ErrorCode.INVALID_ELEMENT
_MISSING = ErrorCode.MISSING_ELEMENT_DATA
_DAMAGED = ErrorCode.INVALID_ELEMENT_DATA


def _damaged_radii_loader(mp):
    from eta_chemkit.core import elements

    def broken():
        raise ChemKitError(error_code=_DAMAGED, message="damaged")

    mp.setattr(elements, "_default_radii", broken)
    return covalent_radius(6)


def _infer_with_damaged_radii(mp):
    def broken(z):
        raise ChemKitError(error_code=_DAMAGED, message="damaged")

    mp.setattr(_mapping, "covalent_radius", broken)
    return infer_bonds(_A)


# Each entry is (expected code, case); a case takes pytest's monkeypatch.
_SWEEP = {
    "centroid": [
        (INPUT, lambda mp: centroid(None)),
        (INPUT, lambda mp: centroid([[_NAN, 0, 0]])),
        (INPUT, lambda mp: centroid([[1, 2]])),
        (INPUT, lambda mp: centroid([[1e308, 0, 0], [1e308, 0, 0]])),
        (INDEX, lambda mp: centroid(_A, [9])),
        (INDEX, lambda mp: centroid(_A, [])),
        (INDEX, lambda mp: centroid(_A, [True])),
        (INDEX, lambda mp: centroid(_A, [0, 0])),
    ],
    "translate": [
        (INPUT, lambda mp: translate("x", (0, 0, 0))),
        (INPUT, lambda mp: translate(_A, (1, 2))),
        (INPUT, lambda mp: translate(_A, (_NAN, 0, 0))),
        (INPUT, lambda mp: translate(_A, np.array([True, True, True]))),
        (INPUT, lambda mp: translate(_WIDE, (1e308, 0, 0))),
    ],
    "rotate_rodrigues": [
        (INPUT, lambda mp: rotate_rodrigues(None, _Z, 10)),
        (INPUT, lambda mp: rotate_rodrigues(_A, (0, 0, 0), 10)),
        (INPUT, lambda mp: rotate_rodrigues(_A, _Z, True)),
        (INPUT, lambda mp: rotate_rodrigues(_A, _Z, _NAN)),
        (INPUT, lambda mp: rotate_rodrigues(_A, _Z, 10, origin=(_NAN, 0, 0))),
        (INPUT, lambda mp: rotate_rodrigues(_A, _Z, 10, origin=np.array([True, True, True]))),
        (INPUT, lambda mp: rotate_rodrigues(_WIDE, _Z, 10, origin=(-1e308, 0, 0))),
        (INDEX, lambda mp: rotate_rodrigues(_A, _Z, 10, subset=[0, 0])),
        (INDEX, lambda mp: rotate_rodrigues(_A, _Z, 10, subset=[True])),
        (INDEX, lambda mp: rotate_rodrigues(_A, _Z, 10, subset=[9])),
    ],
    "rotate_quaternion": [
        (INPUT, lambda mp: rotate_quaternion(None, (1, 0, 0, 0))),
        (INPUT, lambda mp: rotate_quaternion(_A, (0, 0, 0, 0))),
        (INPUT, lambda mp: rotate_quaternion(_A, (1, 0, 0))),
        (INPUT, lambda mp: rotate_quaternion(_A, (_NAN, 0, 0, 0))),
        (INPUT, lambda mp: rotate_quaternion(_A, (1, 0, 0, 0), origin=(_NAN, 0, 0))),
        (INPUT, lambda mp: rotate_quaternion(_A, (1, 0, 0, 0), origin=np.array([True, True, True]))),
        (INPUT, lambda mp: rotate_quaternion(_WIDE, (0, 0, 0, 1), origin=(-1e308, 0, 0))),
        (INDEX, lambda mp: rotate_quaternion(_A, (1, 0, 0, 0), subset=[-1])),
        (INDEX, lambda mp: rotate_quaternion(_A, (1, 0, 0, 0), subset=[True])),
        (INDEX, lambda mp: rotate_quaternion(_A, (1, 0, 0, 0), subset=[1, 1])),
    ],
    "measure_distance": [
        (INPUT, lambda mp: measure_distance(None, 0, 1)),
        (INDEX, lambda mp: measure_distance(_A, 0, 9)),
        (INDEX, lambda mp: measure_distance(_A, 1, 1)),
        (INDEX, lambda mp: measure_distance(_A, True, 1)),
        (INDEX, lambda mp: measure_distance(_A, 0, 1.0)),
        (INPUT, lambda mp: measure_distance(_WIDE, 0, 1)),
    ],
    "measure_angle": [
        (INPUT, lambda mp: measure_angle(None, 0, 1, 2)),
        (INDEX, lambda mp: measure_angle(_A, 0, 1, 1)),
        (INDEX, lambda mp: measure_angle(_A, 0, 1, 9)),
        (INDEX, lambda mp: measure_angle(_A, 0.0, 1, 2)),
        (INDEX, lambda mp: measure_angle(_A, 0, True, 2)),
        (_DEGEN, lambda mp: measure_angle(_COINCIDENT, 0, 1, 2)),
        (INPUT, lambda mp: measure_angle(_WIDE, 0, 1, 2)),
    ],
    "measure_dihedral": [
        (INPUT, lambda mp: measure_dihedral(None, 0, 1, 2, 3)),
        (INDEX, lambda mp: measure_dihedral(_A, 0, 1, 2, 2)),
        (INDEX, lambda mp: measure_dihedral(_A, 0, 1, 2, 9)),
        (INDEX, lambda mp: measure_dihedral(_A, True, 1, 2, 3)),
        (_DEGEN, lambda mp: measure_dihedral(_COINCIDENT, 0, 1, 2, 3)),
        (_DEGEN, lambda mp: measure_dihedral(_BENT, 0, 1, 2, 3)),
        (INPUT, lambda mp: measure_dihedral(_WIDE, 0, 1, 2, 3)),
    ],
    "kabsch_align": [
        (INPUT, lambda mp: kabsch_align(None, _A)),
        (INPUT, lambda mp: kabsch_align(_A, None)),
        (_LEN, lambda mp: kabsch_align(_A, _A, [0, 1], [0, 1, 2])),
        (_LEN, lambda mp: kabsch_align(_A, _THREE)),
        (INDEX, lambda mp: kabsch_align(_A, _A, [0, 9, 2], [0, 1, 2])),
        (INDEX, lambda mp: kabsch_align(_A, _A, [True, 1, 2], [0, 1, 2])),
        (INDEX, lambda mp: kabsch_align(_A, _A, [0, 1, 2], [0, 0, 2])),
        (INPUT, lambda mp: kabsch_align(_WIDE, _WIDE)),
    ],
    "infer_bonds": [
        (INPUT, lambda mp: infer_bonds(None)),
        (INPUT, lambda mp: infer_bonds(_A, scale=0)),
        (INPUT, lambda mp: infer_bonds(_A, scale=True)),
        (INPUT, lambda mp: infer_bonds(_A, scale=_NAN)),
        (_MISSING, lambda mp: infer_bonds(ChemicalAsset.from_symbols(["Bk"], [(0, 0, 0)]))),
        (_DAMAGED, _infer_with_damaged_radii),
        (INPUT, lambda mp: infer_bonds(ChemicalAsset.from_symbols(["H", "H"], [(1e308, 0, 0), (-1e308, 0, 0)]))),
    ],
    "map_conserved_core": [
        (INPUT, lambda mp: map_conserved_core(_A, None, [0, 1, 2], [0, 1, 2])),
        (INPUT, lambda mp: map_conserved_core(None, _A, [0, 1, 2], [0, 1, 2])),
        (_LEN, lambda mp: map_conserved_core(_A, _A, [0, 1, 2], [0, 1])),
        (_DEGEN, lambda mp: map_conserved_core(_A, _A, [0, 1], [0, 1])),
        (ErrorCode.CORE_MISMATCH, lambda mp: map_conserved_core(_A, _N, [0, 1, 2], [0, 1, 2])),
        (INDEX, lambda mp: map_conserved_core(_A, _A, [0, 1, 2], [0, 1, 9])),
        (INDEX, lambda mp: map_conserved_core(_A, _A, [True, 1, 2], [0, 1, 2])),
        (INDEX, lambda mp: map_conserved_core(_A, _A, [0, 1, 2], [0, 1, True])),
        (INPUT, lambda mp: map_conserved_core(_WIDE, _WIDE, [0, 1, 2], [0, 1, 2])),
    ],
    "xyz_to_zmatrix": [
        (INPUT, lambda mp: xyz_to_zmatrix(None)),
        (INDEX, lambda mp: xyz_to_zmatrix(_A, [0, 1])),
        (INDEX, lambda mp: xyz_to_zmatrix(_A, [0, 0, 1, 2])),
        (INDEX, lambda mp: xyz_to_zmatrix(_A, [True, 1, 2, 3])),
        (INPUT, lambda mp: xyz_to_zmatrix(_WIDE)),
        (ErrorCode.INVALID_ZMATRIX, lambda mp: xyz_to_zmatrix(_COINCIDENT)),
    ],
    "zmatrix_to_xyz": [
        (ErrorCode.INVALID_ZMATRIX, lambda mp: zmatrix_to_xyz([])),
        (ErrorCode.INVALID_ZMATRIX, lambda mp: zmatrix_to_xyz([None])),
        (ErrorCode.INVALID_ZMATRIX, lambda mp: zmatrix_to_xyz([ZMatrixRow(atom_idx=1, symbol="C")])),
        (ErrorCode.INVALID_ZMATRIX, lambda mp: ZMatrixRow(atom_idx=0, symbol="C", bond_ref=0)),
        (_BADEL, lambda mp: zmatrix_to_xyz([ZMatrixRow(atom_idx=0, symbol="Qq")])),
        (
            INPUT,
            lambda mp: zmatrix_to_xyz(
                [
                    ZMatrixRow(atom_idx=0, symbol="C"),
                    ZMatrixRow(atom_idx=1, symbol="C", bond_ref=0, bond_len=1.7e308),
                    ZMatrixRow(
                        atom_idx=2, symbol="C", bond_ref=1, bond_len=1.7e308, angle_ref=0, angle_deg=180.0
                    ),
                ]
            ),
        ),
    ],
    "build_focused_zmatrix": [
        (INPUT, lambda mp: _geom.build_focused_zmatrix(None, [0, 1])),
        (INDEX, lambda mp: _geom.build_focused_zmatrix(_A, [0])),
        (INDEX, lambda mp: _geom.build_focused_zmatrix(_A, [0, 0])),
        (ErrorCode.INVALID_BOND, lambda mp: _geom.build_focused_zmatrix(_A, [0, 1], bonds=[(1, 1)])),
        (_MISSING, lambda mp: _geom.build_focused_zmatrix(_OG, [0, 1])),
        (_DEGEN, lambda mp: _geom.build_focused_zmatrix(_COINCIDENT, [0, 1])),
    ],
    "build_double_ended_zmatrix": [
        (INPUT, lambda mp: _geom.build_double_ended_zmatrix(None, [0, 1, 2, 3])),
        (INDEX, lambda mp: _geom.build_double_ended_zmatrix(_A, [0, 1, 2])),
        (ErrorCode.INVALID_BOND, lambda mp: _geom.build_double_ended_zmatrix(_A, [0, 1, 2, 3], bonds=[(1, 1)])),
        (_MISSING, lambda mp: _geom.build_double_ended_zmatrix(_OG, [0, 1, 2, 3])),
        (_DEGEN, lambda mp: _geom.build_double_ended_zmatrix(_COINCIDENT, [0, 1, 2, 3])),
    ],
    "select_ring_cut_bond": [
        (INPUT, lambda mp: _geom.select_ring_cut_bond(None, [0, 1])),
        (INDEX, lambda mp: _geom.select_ring_cut_bond(_A, [0, 9])),
        (ErrorCode.INVALID_BOND, lambda mp: _geom.select_ring_cut_bond(_A, [0, 1], bonds=[(2, 2)])),
        (ErrorCode.NO_CUTTABLE_BOND, lambda mp: _geom.select_ring_cut_bond(_A, [0, 1], bonds=[(0, 1), (1, 2)])),
    ],
    "scan_bond": [
        (INPUT, lambda mp: _geom.scan_bond(None, (0, 1), [1.0])),
        (INDEX, lambda mp: _geom.scan_bond(_A, (0, 0), [1.0])),
        (ErrorCode.INVALID_BOND, lambda mp: _geom.scan_bond(_A, (0, 1), [1.0], bonds=[(1, 1)])),
        (INPUT, lambda mp: _geom.scan_bond(_A, (0, 1), [])),
        (INPUT, lambda mp: _geom.scan_bond(_A, (0, 1), [1.0], mode="triple")),
        (_MISSING, lambda mp: _geom.scan_bond(_OG, (0, 1), [1.0])),
        (_DEGEN, lambda mp: _geom.scan_bond(_COINCIDENT, (0, 1), [1.0], bonds=[(0, 1)])),
    ],
    "scan_angle": [
        (INPUT, lambda mp: _geom.scan_angle(None, (0, 1, 2), [90.0])),
        (INDEX, lambda mp: _geom.scan_angle(_A, (0, 1), [90.0])),
        (INPUT, lambda mp: _geom.scan_angle(_A, (0, 1, 2), [0.5], bonds=[(0, 1), (1, 2)])),
        (_MISSING, lambda mp: _geom.scan_angle(_OG, (0, 1, 2), [90.0])),
    ],
    "scan_dihedral": [
        (INPUT, lambda mp: _geom.scan_dihedral(None, (0, 1, 2, 3), [10.0])),
        (INDEX, lambda mp: _geom.scan_dihedral(_A, (0, 1, 2, 9), [10.0])),
        (INPUT, lambda mp: _geom.scan_dihedral(_A, (0, 1, 2, 3), [_NAN], bonds=[(0, 1)])),
        (_MISSING, lambda mp: _geom.scan_dihedral(_OG, (0, 1, 2, 3), [10.0])),
    ],
    "covalent_radius": [
        (_BADEL, lambda mp: covalent_radius("Xx")),
        (_BADEL, lambda mp: covalent_radius(True)),
        (_BADEL, lambda mp: covalent_radius(0)),
        (_BADEL, lambda mp: covalent_radius(119)),
        (_BADEL, lambda mp: covalent_radius(6.0)),
        (_MISSING, lambda mp: covalent_radius(97)),
        (_DAMAGED, _damaged_radii_loader),
    ],
}  # fmt: skip


@pytest.mark.parametrize("name", sorted(_SWEEP))
def test_fault_sweep_every_public_function_raises_a_registered_chemkit_error(name):
    from eta_chemkit.core import elements

    for expected, call in _SWEEP[name]:
        try:
            with (
                pytest.MonkeyPatch.context() as mp,
                pytest.raises(ChemKitError) as info,
            ):
                call(mp)
        finally:
            elements._default_radii.cache_clear()
        code = info.value.payload.error_code
        assert code in eta_chemkit.ERROR_CODES
        assert code == expected, (name, code, expected)


def test_fault_sweep_covers_every_public_function():
    from eta_chemkit import geom

    public = {
        n for n in geom.__all__ if callable(getattr(geom, n)) and not n[0].isupper()
    }
    assert public | {"covalent_radius"} == set(_SWEEP)


# ======================================================================================
# v0.3.0 slice 01: underflow-safe numeric guard and scaled norms (C-3)
# ======================================================================================

_TINY = 1e-160


def _tiny_asset():
    return _asset([(0, 0, 0), (_TINY, 0, 0), (0, _TINY, 0), (_TINY, _TINY, 0)])


def test_v030_error_codes_are_appended_in_order():
    names = [m.name for m in ErrorCode]
    assert names[22:28] == [
        "INVALID_ZMATRIX",
        "NO_CUTTABLE_BOND",
        "INVALID_SCAN_DEFINITION",
        "RING_CLOSURE_STRAIN",
        "CUT_BOND_FALLBACK",
        "ISOLATED_ATOM",
    ]
    assert len(ErrorCode) == 52


def test_underflowing_angle_arm_is_degenerate_not_an_error_or_warning(recwarn):
    with pytest.raises(ChemKitError) as info:
        measure_angle(_tiny_asset(), 1, 0, 2)
    assert _code(info) == ErrorCode.DEGENERATE_GEOMETRY
    assert not recwarn.list


def test_underflowing_dihedral_arm_is_degenerate_not_an_error_or_warning(recwarn):
    with pytest.raises(ChemKitError) as info:
        measure_dihedral(_tiny_asset(), 1, 0, 2, 3)
    assert _code(info) == ErrorCode.DEGENERATE_GEOMETRY
    assert not recwarn.list


def test_tiny_distance_is_returned_without_error_or_warning(recwarn):
    d = measure_distance(_tiny_asset(), 0, 1)
    assert d == pytest.approx(_TINY, rel=1e-12)
    assert not recwarn.list


def test_scaled_norm_zero_and_extremes():
    assert T._scaled_norm(np.zeros(3)) == 0.0
    assert T._scaled_norm(np.array([3e-200, 4e-200, 0.0])) == pytest.approx(
        5e-200, rel=1e-12
    )
    assert T._scaled_norm(np.array([3e300, 4e300, 0.0])) == pytest.approx(
        5e300, rel=1e-12
    )


def test_underflow_is_not_a_fault_but_overflow_still_is():
    with _checks.numeric_guard():
        assert np.float64(1e-200) * np.float64(1e-200) == 0.0
    with pytest.raises(ChemKitError) as info:
        T.translate(_asset([(1e308, 0, 0)]), (1e308, 0, 0))
    assert _code(info) == INPUT
