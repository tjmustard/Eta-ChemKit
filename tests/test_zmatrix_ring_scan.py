"""v0.3.0 tests: the Z-matrix round trip, collinearity guard and the project's fixture builders.

This file grows with the mission: slice 02 covers ``geom/zmatrix.py`` and
``tests/_geometry_builders.py``; slice 04 (the sections at the end) covers ``geom/ring_scan.py``.
"""

from __future__ import annotations

import itertools
import math
import time

import numpy as np
import pytest
from _geometry_builders import (
    FIXTURES,
    Fixture,
    bond_targets,
    chain,
    jitter,
    ring_polygon,
)

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.elements import covalent_radius
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.geom import (
    RingClosure,
    ScanFrame,
    ScanZMatrix,
    ZMatrixRow,
    build_double_ended_zmatrix,
    build_focused_zmatrix,
    infer_bonds,
    kabsch_align,
    measure_angle,
    measure_dihedral,
    measure_distance,
    rotate_rodrigues,
    scan_angle,
    scan_bond,
    scan_dihedral,
    xyz_to_zmatrix,
    zmatrix_to_xyz,
)
from eta_chemkit.geom import _graph as graphs
from eta_chemkit.geom import ring_scan as _ring_scan
from eta_chemkit.geom import zmatrix as _zmatrix

pytestmark = pytest.mark.filterwarnings("error")

ZM = ErrorCode.INVALID_ZMATRIX
LINEAR = ("acetylene", "co2", "diacetylene_methyl")
NEAR_LINEAR = ("near_linear_0p3", "near_linear_0p8", "near_linear_0p01")


def asset_is_clean(asset: ChemicalAsset) -> bool:
    return (
        asset.bonds == ()
        and asset.atom_map_ids is None
        and dict(asset.provenance) == {}
    )


def _code(info) -> str:
    return info.value.payload.error_code


def _shuffled(n: int) -> list[int]:
    return sorted(range(n), key=lambda a: ((a * 7919) % n, a))


# ---- builder checks (item 10) ----------------------------------------------------------------


def test_fixture_registry_has_exactly_the_named_fixtures():
    assert set(FIXTURES) == {
        "n_hexane", "dimethylbutane_22", "cyclopentane", "cyclohexane", "crown_12_4",
        "cyclooctadecane", "cyclooctadecane_scrambled", "norbornane", "trans_decalin",
        "dimethylcyclohexane_cis12", "fluoro_methyl_cyclohexane", "nickelacyclopentane",
        "ts_like_diels_alder", "acetylene", "co2", "diacetylene_methyl",
        "near_linear_0p3", "near_linear_0p8", "near_linear_0p01",
    }  # fmt: skip
    assert len(FIXTURES) == 19


def _check_fixture(fx: Fixture, targets: dict[tuple[int, int], float] | None) -> None:
    asset = fx.asset
    inferred = frozenset((b.i, b.j) for b in infer_bonds(asset))
    assert inferred == fx.bonds, (
        sorted(inferred - fx.bonds),
        sorted(fx.bonds - inferred),
    )
    xyz = asset.coords_array()
    if targets is not None:
        assert set(targets) == set(fx.bonds)
        for (i, j), length in targets.items():
            assert abs(float(np.linalg.norm(xyz[i] - xyz[j])) - length) <= 0.05, (i, j)
    heavy = [i for i, s in enumerate(asset.symbols) if s != "H"]
    skip = set(fx.bonds) | set(fx.protected)
    for i, j in itertools.combinations(heavy, 2):
        if (i, j) in skip:
            continue
        limit = 1.2 * (
            covalent_radius(asset.atomic_numbers[i])
            + covalent_radius(asset.atomic_numbers[j])
        )
        assert float(np.linalg.norm(xyz[i] - xyz[j])) >= limit, (i, j)


@pytest.mark.parametrize("name", sorted(FIXTURES))
def test_builder_check(name):
    fx = FIXTURES[name]()
    assert fx.name == name
    _check_fixture(fx, bond_targets(name))
    assert all(a < b for a, b in fx.bonds)
    assert all(
        0 <= a < fx.asset.n_atoms for a in itertools.chain.from_iterable(fx.bonds)
    )
    assert set(fx.ring_atoms) <= set(range(fx.asset.n_atoms))
    assert asset_is_clean(fx.asset)


def test_builders_are_deterministic_and_independent():
    for name, build in FIXTURES.items():
        assert build().asset == build().asset, name
        assert build().asset is not build().asset


def test_jitter_is_applied_except_to_the_linear_sets():
    for name in ("acetylene", "co2"):
        assert np.all(FIXTURES[name]().asset.coords_array()[:, :2] == 0.0)
    assert np.all(FIXTURES["diacetylene_methyl"]().asset.coords_array()[:6, :2] == 0.0)
    for name in NEAR_LINEAR:  # unjittered: the chain stays exactly in the xz plane
        assert np.all(FIXTURES[name]().asset.coords_array()[:4, 1] == 0.0)
    # component m moves by 0.01 * (2 * frac((m + 1) phi) - 1)
    moved = jitter(np.zeros((20, 3)))
    for m, value in enumerate(moved.reshape(-1)):
        t = (m + 1) * 0.6180339887498949
        assert value == pytest.approx(0.01 * (2 * (t - math.floor(t)) - 1), abs=1e-15)
    assert float(np.max(np.abs(moved))) <= 0.01
    # a jittered fixture really differs from its unjittered coordinates
    assert not np.all(FIXTURES["cyclohexane"]().asset.coords_array()[:, 2] == 0.0)


def test_scrambled_cyclooctadecane_is_the_same_molecule_renumbered():
    base, scr = FIXTURES["cyclooctadecane"](), FIXTURES["cyclooctadecane_scrambled"]()
    assert scr.ring_atoms[:4] == (8, 14, 16, 2)
    assert base.asset.n_atoms == scr.asset.n_atoms == 54
    assert sorted(base.asset.symbols) == sorted(scr.asset.symbols)
    ring = scr.ring_atoms
    assert all(
        (min(ring[k], ring[(k + 1) % 18]), max(ring[k], ring[(k + 1) % 18]))
        in scr.bonds
        for k in range(18)
    )
    assert len(scr.bonds) == len(base.bonds)


def test_fixture_shapes():
    assert FIXTURES["fluoro_methyl_cyclohexane"]().asset.symbols[6] == "F"
    fx = FIXTURES["nickelacyclopentane"]()
    assert fx.asset.symbols[0] == "Ni" and fx.ring_atoms == (0, 1, 2, 3, 4)
    assert fx.asset.symbols.count("P") == 2
    ts = FIXTURES["ts_like_diels_alder"]()
    assert ts.protected == ((3, 4), (0, 5)) and not set(ts.protected) & ts.bonds
    xyz = ts.asset.coords_array()
    for i, j in ts.protected:
        assert abs(float(np.linalg.norm(xyz[i] - xyz[j])) - 2.2) <= 0.05
    for n in ("acetylene", "co2", "diacetylene_methyl"):
        assert FIXTURES[n]().ring_atoms == ()


@pytest.mark.parametrize("n", [3, 4, 5, 12, 200])
def test_ring_polygon_and_chain_helpers(n):
    ring = ring_polygon(n)
    assert ring.ring_atoms == tuple(range(n))
    assert ring.bonds == frozenset(
        (min(k, (k + 1) % n), max(k, (k + 1) % n)) for k in range(n)
    )
    _check_fixture(ring, None)
    c = chain(n)
    assert c.bonds == frozenset((k, k + 1) for k in range(n - 1)) and c.ring_atoms == ()
    _check_fixture(c, None)
    assert ring_polygon(n, "Si").asset.symbols == ("Si",) * n


def test_ring_polygon_and_chain_reject_degenerate_sizes():
    with pytest.raises(ValueError):
        ring_polygon(2)
    with pytest.raises(ValueError):
        chain(0)


# ---- the round trip (item 11) ----------------------------------------------------------------

_WORST: dict[str, float] = {}


@pytest.mark.parametrize("name", sorted(FIXTURES))
@pytest.mark.parametrize(
    "shuffled", [False, True], ids=["default-order", "shuffled-order"]
)
def test_round_trip(name, shuffled):
    asset = FIXTURES[name]().asset
    order = _shuffled(asset.n_atoms) if shuffled else None
    rows = xyz_to_zmatrix(asset, order)
    back = zmatrix_to_xyz(rows)
    _, fit = kabsch_align(back, asset)
    worst = max(fit.rmsd, fit.max_deviation)
    key = f"{name} ({'shuffled' if shuffled else 'default'})"
    _WORST[key] = worst
    print(
        f"round-trip worst deviation {key}: rmsd={fit.rmsd:.3e} max={fit.max_deviation:.3e} A"
    )
    assert fit.rmsd < 1e-6 and fit.max_deviation < 1e-6
    assert back.symbols == asset.symbols
    assert back.atomic_numbers == asset.atomic_numbers
    assert [r.atom_idx for r in rows] == (
        list(range(asset.n_atoms)) if order is None else order
    )


def test_round_trip_output_is_a_plain_asset():
    asset = FIXTURES["cyclohexane"]().asset
    back = zmatrix_to_xyz(xyz_to_zmatrix(asset), charge=1, multiplicity=2)
    assert (
        back.bonds == () and back.atom_map_ids is None and dict(back.provenance) == {}
    )
    assert (back.charge, back.multiplicity) == (1, 2)
    with pytest.raises(ChemKitError) as info:
        zmatrix_to_xyz(xyz_to_zmatrix(asset), charge=True)
    assert _code(info) == ErrorCode.INVALID_CHARGE


def test_writer_does_not_mutate_its_input():
    asset = FIXTURES["norbornane"]().asset
    before = asset.model_dump()
    xyz_to_zmatrix(asset, _shuffled(asset.n_atoms))
    assert asset.model_dump() == before


def test_output_coordinates_are_not_a_writable_view():
    rows = xyz_to_zmatrix(FIXTURES["n_hexane"]().asset)
    asset = zmatrix_to_xyz(rows)
    arr = asset.coords_array()
    with pytest.raises(ValueError):
        arr[0, 0] = 1.0


# ---- reference order and placement (items 1, 2, 4) ---------------------------------------------


def test_default_reference_rules_on_a_small_chain():
    asset = ChemicalAsset.from_symbols(
        ["C"] * 4, [(0, 0, 0), (1.5, 0, 0), (2.2, 1.3, 0), (3.7, 1.3, 0.2)]
    )
    rows = xyz_to_zmatrix(asset)
    assert [(r.bond_ref, r.angle_ref, r.dihedral_ref) for r in rows] == [
        (None, None, None), (0, None, None), (1, 0, None), (2, 1, 0),
    ]  # fmt: skip
    assert rows[1].bond_len == pytest.approx(1.5)
    assert rows[2].angle_deg == pytest.approx(
        180.0 - math.degrees(math.atan2(1.3, 0.7)), abs=1e-9
    )


def test_bond_ref_ties_go_to_the_earliest_row():
    asset = ChemicalAsset.from_symbols(["C"] * 3, [(0, 0, 0), (1, 0, 0), (0.5, 1, 0)])
    assert xyz_to_zmatrix(asset)[2].bond_ref == 0  # equidistant from rows 0 and 1


def test_order_changes_the_row_sequence_and_refs():
    asset = FIXTURES["n_hexane"]().asset
    rows = xyz_to_zmatrix(asset, [5, 4, 3, 2, 1, 0] + list(range(6, asset.n_atoms)))
    assert [r.atom_idx for r in rows[:3]] == [5, 4, 3]
    assert rows[1].bond_ref == 5


def test_nerf_sign_convention_is_iupac():
    for phi in (60.0, -60.0, 120.0, -120.0, 170.0, -170.0, 10.0, 180.0):
        rows = [
            ZMatrixRow(atom_idx=0, symbol="C"),
            ZMatrixRow(atom_idx=1, symbol="C", bond_ref=0, bond_len=1.5),
            ZMatrixRow(atom_idx=2, symbol="C", bond_ref=1, bond_len=1.5, angle_ref=0, angle_deg=110.0),
            ZMatrixRow(
                atom_idx=3, symbol="C", bond_ref=2, bond_len=1.5, angle_ref=1, angle_deg=112.0,
                dihedral_ref=0, dihedral_deg=phi,
            ),
        ]  # fmt: skip
        asset = zmatrix_to_xyz(rows)
        measured = measure_dihedral(asset, 0, 1, 2, 3)
        assert abs((measured - phi + 180.0) % 360.0 - 180.0) < 1e-9, (
            phi,
            measured,
        )  # circular


def test_first_rows_are_placed_on_the_axes():
    rows = [
        ZMatrixRow(atom_idx=0, symbol="C"),
        ZMatrixRow(atom_idx=1, symbol="C", bond_ref=0, bond_len=1.5),
        ZMatrixRow(
            atom_idx=2,
            symbol="C",
            bond_ref=1,
            bond_len=1.4,
            angle_ref=0,
            angle_deg=100.0,
        ),
    ]
    xyz = zmatrix_to_xyz(rows).coords_array()
    assert np.allclose(xyz[0], 0.0) and np.allclose(xyz[1], (0, 0, 1.5))
    assert xyz[2][0] > 0 and xyz[2][1] == 0.0
    for angle, z in (
        (0.0, 1.5 - 1.4),
        (180.0, 1.5 + 1.4),
    ):  # 0: toward row 0; 180: away
        rows[2] = ZMatrixRow(
            atom_idx=2,
            symbol="C",
            bond_ref=1,
            bond_len=1.4,
            angle_ref=0,
            angle_deg=angle,
        )
        pos = zmatrix_to_xyz(rows).coords_array()[2]
        assert pos[0] == 0.0 and pos[1] == 0.0 and pos[2] == pytest.approx(z)


def test_rows_may_be_listed_in_any_atom_order():
    asset = FIXTURES["cyclopentane"]().asset
    order = _shuffled(asset.n_atoms)
    back = zmatrix_to_xyz(xyz_to_zmatrix(asset, order))
    assert back.symbols == asset.symbols  # row.atom_idx is the output index
    _, fit = kabsch_align(back, asset)
    assert fit.rmsd < 1e-6


# ---- the collinearity guard (item 12) ----------------------------------------------------------


def test_guard_skips_a_collinear_nearest_candidate():
    asset = ChemicalAsset.from_symbols(
        ["C"] * 5,
        [(1.0, 0.8, -1.2), (0, 0, 0), (0, 0, 1.5), (0, 0, 3.0), (1.3, 0.4, 3.6)],
    )
    rows = xyz_to_zmatrix(asset)
    # atom 3: row 1 is the nearest candidate to atom 2 but atoms 1-2-3 are collinear, so row 0 is used
    assert rows[3].bond_ref == 2 and rows[3].angle_ref == 0
    assert 1.0 <= rows[3].angle_deg <= 179.0
    # atom 4: dihedral candidate 1 (nearest to angle_ref 2) is collinear with 2 and 3, so 0 is used
    assert (rows[4].bond_ref, rows[4].angle_ref, rows[4].dihedral_ref) == (3, 2, 0)
    _, fit = kabsch_align(zmatrix_to_xyz(rows), asset)
    assert fit.rmsd < 1e-6


def test_guard_falls_back_on_acetylene_and_co2():
    rows = xyz_to_zmatrix(FIXTURES["acetylene"]().asset)
    assert [r.angle_deg for r in rows[2:]] == [180.0, 180.0]
    assert (rows[3].bond_ref, rows[3].angle_ref, rows[3].dihedral_ref) == (2, 1, 0)
    assert rows[3].dihedral_deg == 0.0  # the frame is undefined, so 0.0 is stored
    co2 = xyz_to_zmatrix(FIXTURES["co2"]().asset)
    assert (co2[2].bond_ref, co2[2].angle_ref, co2[2].angle_deg) == (1, 0, 180.0)


def test_guard_fallback_prefers_the_candidate_nearest_ninety_degrees():
    # atom 3 sees rows 1 and 0 from atom 2 at 179.5 and about 179.9 degrees: both are outside
    # the window, so the one nearer 90 degrees (row 1) is chosen
    x, y = math.radians(0.5), math.radians(0.2)
    asset = ChemicalAsset.from_symbols(
        ["C"] * 4,
        [
            (-1.5 * math.sin(y), 0, -1.5),
            (0, 0, 0),
            (0, 0, 1.5),
            (1.5 * math.sin(x), 0, 1.5 + 1.5 * math.cos(x)),
        ],
    )
    angles = {p: measure_angle(asset, 3, 2, p) for p in (0, 1)}
    assert all(a > 179.0 for a in angles.values())
    row = xyz_to_zmatrix(asset)[3]
    best = min(angles, key=lambda p: abs(angles[p] - 90.0))
    assert best == 1 and row.angle_ref == best
    assert row.angle_deg == pytest.approx(angles[best], abs=1e-9)


@pytest.mark.parametrize("name", LINEAR + NEAR_LINEAR)
def test_linear_and_near_linear_round_trip(name):
    asset = FIXTURES[name]().asset
    for order in (None, _shuffled(asset.n_atoms)):
        back = zmatrix_to_xyz(xyz_to_zmatrix(asset, order))
        _, fit = kabsch_align(back, asset)
        assert fit.rmsd < 1e-6 and fit.max_deviation < 1e-6


def test_near_linear_0p01_fifth_atom_pin():
    asset = FIXTURES["near_linear_0p01"]().asset
    rows = xyz_to_zmatrix(asset)
    row = rows[4]
    assert (row.bond_ref, row.angle_ref, row.dihedral_ref) == (3, 2, 1)
    xyz = asset.coords_array()
    sine = _zmatrix._bend_sine(
        xyz[row.dihedral_ref], xyz[row.angle_ref], xyz[row.bond_ref]
    )
    assert sine == pytest.approx(math.sin(math.radians(0.01)), rel=1e-6)
    assert 1.6e-4 < sine < 1.8e-4
    assert _zmatrix._frame_defined(xyz[1], xyz[2], xyz[3])
    assert row.dihedral_deg == pytest.approx(60.0, abs=1e-6)
    # the measure used elsewhere refuses this frame (sine below 1e-3); the writer must not
    with pytest.raises(ChemKitError):
        measure_dihedral(asset, 1, 2, 3, 4)


def test_undefined_frame_stores_zero_and_reads_back_the_same_perpendicular_frame():
    rows = xyz_to_zmatrix(FIXTURES["diacetylene_methyl"]().asset)
    for r in rows[3:6]:
        assert r.dihedral_deg == 0.0
    assert (
        _zmatrix._frame_defined(
            np.array([0.0, 0, 0]), np.array([0.0, 0, 1]), np.array([0.0, 1e-3, 2])
        )
        is True
    )
    assert (
        _zmatrix._frame_defined(
            np.array([0.0, 0, 0]), np.array([0.0, 0, 1]), np.array([0.0, 0, 2])
        )
        is False
    )
    assert _zmatrix._bend_sine(np.zeros(3), np.zeros(3), np.ones(3)) == 0.0


def test_perpendicular_frame_switches_axis_near_x():
    near_x = _zmatrix._perpendicular_normal(np.array([1.0, 0.0, 0.0]))  # p = +y
    assert np.allclose(near_x, (0.0, 0.0, -1.0))
    along_z = _zmatrix._perpendicular_normal(np.array([0.0, 0.0, 1.0]))  # p = +x
    assert np.allclose(along_z, (0.0, -1.0, 0.0))
    tilted = np.array([math.cos(math.radians(0.5)), math.sin(math.radians(0.5)), 0.0])
    assert np.allclose(
        _zmatrix._perpendicular_normal(tilted), (0.0, 0.0, -1.0)
    )  # within 1 degree


# ---- faults (items 5-7, 13) --------------------------------------------------------------------

_ROW = {"atom_idx": 5, "symbol": "C"}
_FULL = {
    **_ROW,
    "bond_ref": 0,
    "bond_len": 1.5,
    "angle_ref": 1,
    "angle_deg": 100.0,
    "dihedral_ref": 2,
    "dihedral_deg": 30.0,
}

_ROW_FAULTS: list[tuple[str, dict, str]] = [
    ("unknown-field", {**_ROW, "extra": 1}, "extra"),
    ("missing-atom-idx", {"symbol": "C"}, "atom_idx"),
    ("missing-symbol", {"atom_idx": 5}, "symbol"),
    ("atom-idx-bool", {**_ROW, "atom_idx": True}, "atom_idx"),
    ("atom-idx-float", {**_ROW, "atom_idx": 1.0}, "atom_idx"),
    ("atom-idx-negative", {**_ROW, "atom_idx": -1}, "atom_idx"),
    ("symbol-not-str", {**_ROW, "symbol": 6}, "symbol"),
    ("bond-ref-bool", {**_ROW, "bond_ref": True, "bond_len": 1.5}, "bond_ref"),
    ("bond-ref-float", {**_ROW, "bond_ref": 0.0, "bond_len": 1.5}, "bond_ref"),
    ("bond-ref-negative", {**_ROW, "bond_ref": -1, "bond_len": 1.5}, "bond_ref"),
    ("angle-ref-bool", {**_FULL, "angle_ref": False}, "angle_ref"),
    ("dihedral-ref-negative", {**_FULL, "dihedral_ref": -2}, "dihedral_ref"),
    ("bond-len-bool", {**_ROW, "bond_ref": 0, "bond_len": True}, "bond_len"),
    ("bond-len-string", {**_ROW, "bond_ref": 0, "bond_len": "1.5"}, "bond_len"),
    ("bond-len-nan", {**_ROW, "bond_ref": 0, "bond_len": float("nan")}, "bond_len"),
    ("bond-len-inf", {**_ROW, "bond_ref": 0, "bond_len": float("inf")}, "bond_len"),
    ("bond-len-huge-int", {**_ROW, "bond_ref": 0, "bond_len": 10**400}, "bond_len"),
    ("bond-len-zero", {**_ROW, "bond_ref": 0, "bond_len": 0.0}, "bond_len"),
    ("bond-len-tiny", {**_ROW, "bond_ref": 0, "bond_len": 1e-9}, "bond_len"),
    ("bond-len-negative", {**_ROW, "bond_ref": 0, "bond_len": -1.0}, "bond_len"),
    ("angle-bool", {**_FULL, "angle_deg": True}, "angle_deg"),
    ("angle-nan", {**_FULL, "angle_deg": float("nan")}, "angle_deg"),
    ("angle-negative", {**_FULL, "angle_deg": -0.1}, "angle_deg"),
    ("angle-over-180", {**_FULL, "angle_deg": 180.1}, "angle_deg"),
    ("dihedral-inf", {**_FULL, "dihedral_deg": float("-inf")}, "dihedral_deg"),
    ("dihedral-none-ref-set", {**_FULL, "dihedral_deg": None}, "dihedral_ref"),
    ("bond-ref-without-len", {**_ROW, "bond_ref": 0}, "bond_ref"),
    ("bond-len-without-ref", {**_ROW, "bond_len": 1.5}, "bond_ref"),
    (
        "angle-ref-without-angle",
        {**_ROW, "bond_ref": 0, "bond_len": 1.5, "angle_ref": 1},
        "angle_ref",
    ),
    (
        "angle-without-ref",
        {**_ROW, "bond_ref": 0, "bond_len": 1.5, "angle_deg": 90.0},
        "angle_ref",
    ),
    ("angle-without-bond", {**_ROW, "angle_ref": 1, "angle_deg": 90.0}, "bond_ref"),
    (
        "dihedral-without-angle",
        {
            **_ROW,
            "bond_ref": 0,
            "bond_len": 1.5,
            "dihedral_ref": 2,
            "dihedral_deg": 0.0,
        },
        "bond_ref",
    ),
    (
        "dihedral-without-bond",
        {**_ROW, "dihedral_ref": 2, "dihedral_deg": 0.0},
        "bond_ref",
    ),
    ("refs-repeat", {**_FULL, "angle_ref": 0}, "bond_ref"),
    ("refs-all-equal", {**_FULL, "angle_ref": 0, "dihedral_ref": 0}, "bond_ref"),
    ("ref-is-atom-idx", {**_FULL, "bond_ref": 5}, "bond_ref"),
    ("dihedral-ref-is-atom-idx", {**_FULL, "dihedral_ref": 5}, "bond_ref"),
]


@pytest.mark.parametrize(
    ("data", "field"),
    [(d, f) for _, d, f in _ROW_FAULTS],
    ids=[i for i, _, _ in _ROW_FAULTS],
)
def test_row_faults_raise_invalid_zmatrix_naming_atom_and_field(data, field):
    with pytest.raises(ChemKitError) as info:
        ZMatrixRow(**data)
    assert _code(info) == ZM
    message = info.value.payload.message
    assert "atom_idx=" in message and field in message


def test_row_fault_message_names_the_atom_index_value():
    with pytest.raises(ChemKitError) as info:
        ZMatrixRow(atom_idx=7, symbol="C", bond_ref=0, bond_len=0.0)
    assert "atom_idx=7" in info.value.payload.message
    assert info.value.payload.offending_atom_indices == (7,)


def test_valid_rows_and_numpy_scalars_are_accepted():
    row = ZMatrixRow(
        atom_idx=np.int64(3), symbol="C", bond_ref=np.int32(0), bond_len=np.float64(1.5),
        angle_ref=1, angle_deg=np.float32(100.0), dihedral_ref=2, dihedral_deg=-30,
    )  # fmt: skip
    assert type(row.atom_idx) is int and type(row.dihedral_deg) is float
    assert row.model_copy(update={"bond_len": 1.6}).bond_len == 1.6
    with pytest.raises(ChemKitError) as info:
        row.model_copy(update={"angle_deg": 190.0})
    assert _code(info) == ZM
    assert (
        ZMatrixRow.model_validate(row) is row or ZMatrixRow.model_validate(row) == row
    )
    with pytest.raises(ValueError):  # frozen
        row.bond_len = 1.0  # type: ignore[misc]


def _chain_rows(n: int) -> list[ZMatrixRow]:
    return xyz_to_zmatrix(FIXTURES["n_hexane"]().asset)[:n]


def test_cross_row_faults_empty_and_wrong_items():
    for bad in ([], (), "rows", None, 5):
        with pytest.raises(ChemKitError) as info:
            zmatrix_to_xyz(bad)  # type: ignore[arg-type]
        assert _code(info) == ZM
    rows = _chain_rows(4)
    with pytest.raises(ChemKitError) as info:
        zmatrix_to_xyz([rows[0], {"atom_idx": 1}, rows[2]])  # type: ignore[list-item]
    assert _code(info) == ZM and "row 1" in info.value.payload.message
    with pytest.raises(ChemKitError) as info:
        zmatrix_to_xyz(iter(rows))  # type: ignore[arg-type]
    assert _code(info) == ZM


def test_cross_row_faults_atom_idx_set():
    rows = _chain_rows(4)
    for bad in (
        [rows[0], rows[1], rows[2], rows[2]],  # duplicate
        [rows[0], rows[1], rows[3]],  # missing 2
        [rows[1], rows[2], rows[3]],  # does not start at 0
        [
            rows[0],
            rows[1],
            rows[2],
            ZMatrixRow(
                atom_idx=9,
                symbol="C",
                bond_ref=2,
                bond_len=1.5,
                angle_ref=1,
                angle_deg=100.0,
                dihedral_ref=0,
                dihedral_deg=0.0,
            ),
        ],
    ):
        with pytest.raises(ChemKitError) as info:
            zmatrix_to_xyz(bad)
        assert _code(info) == ZM and "atom_idx" in info.value.payload.message


def test_cross_row_faults_reference_count_and_order():
    rows = _chain_rows(4)
    cases = [
        (
            [ZMatrixRow(atom_idx=0, symbol="C", bond_ref=1, bond_len=1.5), rows[1]],
            "row 0",
        ),
        ([rows[0], ZMatrixRow(atom_idx=1, symbol="C")], "row 1"),
        (
            [
                rows[0],
                rows[1],
                ZMatrixRow(atom_idx=2, symbol="C", bond_ref=1, bond_len=1.5),
            ],
            "row 2",
        ),
        (
            [
                rows[0],
                rows[1],
                rows[2],
                ZMatrixRow(
                    atom_idx=3,
                    symbol="C",
                    bond_ref=2,
                    bond_len=1.5,
                    angle_ref=1,
                    angle_deg=100.0,
                ),
            ],
            "row 3",
        ),
        (  # a reference to a later atom
            [
                rows[0],
                ZMatrixRow(atom_idx=1, symbol="C", bond_ref=2, bond_len=1.5),
                ZMatrixRow(
                    atom_idx=2,
                    symbol="C",
                    bond_ref=0,
                    bond_len=1.5,
                    angle_ref=1,
                    angle_deg=100.0,
                ),
            ],
            "row 1",
        ),
        (  # a fourth reference cannot exist, but a row 4 with too few is a count fault
            [
                *rows,
                ZMatrixRow(
                    atom_idx=4,
                    symbol="C",
                    bond_ref=3,
                    bond_len=1.5,
                    angle_ref=2,
                    angle_deg=100.0,
                ),
            ],
            "row 4",
        ),
    ]
    for bad, where in cases:
        with pytest.raises(ChemKitError) as info:
            zmatrix_to_xyz(bad)
        assert _code(info) == ZM, where
        assert where in info.value.payload.message, (where, info.value.payload.message)


def test_unknown_symbol_is_invalid_element_through_the_asset():
    rows = [ZMatrixRow(atom_idx=0, symbol="Qq")]
    with pytest.raises(ChemKitError) as info:
        zmatrix_to_xyz(rows)
    assert _code(info) == ErrorCode.INVALID_ELEMENT


def test_overflow_in_the_reader_is_invalid_geometry_input():
    rows = [
        ZMatrixRow(atom_idx=0, symbol="C"),
        ZMatrixRow(atom_idx=1, symbol="C", bond_ref=0, bond_len=1.7e308),
        ZMatrixRow(
            atom_idx=2,
            symbol="C",
            bond_ref=1,
            bond_len=1.7e308,
            angle_ref=0,
            angle_deg=180.0,
        ),
    ]
    with pytest.raises(ChemKitError) as info:
        zmatrix_to_xyz(rows)
    assert _code(info) == ErrorCode.INVALID_GEOMETRY_INPUT


def test_writer_faults():
    asset = FIXTURES["n_hexane"]().asset
    n = asset.n_atoms
    for bad in (None, "asset", [(0, 0, 0)]):
        with pytest.raises(ChemKitError) as info:
            xyz_to_zmatrix(bad)  # type: ignore[arg-type]
        assert _code(info) == ErrorCode.INVALID_GEOMETRY_INPUT
    orders = [
        list(range(n - 1)),  # too short
        list(range(n + 1)),  # too long
        [0, *range(n - 1)],  # repeat
        [*range(n - 1), n],  # out of range
        [*range(n - 1), -1],  # negative
        [True, *range(1, n)],  # a bool
        [0.0, *range(1, n)],  # a float
        ["a"] * n,
        [],
        "abc",
        7,
    ]
    for order in orders:
        with pytest.raises(ChemKitError) as info:
            xyz_to_zmatrix(asset, order)  # type: ignore[arg-type]
        assert _code(info) == ErrorCode.INVALID_ATOM_INDEX, order


def test_writer_accepts_a_numpy_order_and_overflow_is_guarded():
    asset = FIXTURES["cyclopentane"]().asset
    rows = xyz_to_zmatrix(asset, np.arange(asset.n_atoms)[::-1])
    assert rows[0].atom_idx == asset.n_atoms - 1
    wide = ChemicalAsset.from_symbols(
        ["C", "C", "C"], [(1e308, 0, 0), (-1e308, 0, 0), (0, 1e308, 0)]
    )
    with pytest.raises(ChemKitError) as info:
        xyz_to_zmatrix(wide)
    assert _code(info) == ErrorCode.INVALID_GEOMETRY_INPUT


def test_coincident_atoms_are_an_invalid_zmatrix_row():
    asset = ChemicalAsset.from_symbols(["C", "C"], [(0, 0, 0), (0, 0, 0)])
    with pytest.raises(ChemKitError) as info:
        xyz_to_zmatrix(asset)
    assert _code(info) == ZM and "atom_idx=1" in info.value.payload.message


def test_every_error_is_a_registered_code():
    import eta_chemkit

    with pytest.raises(ChemKitError) as info:
        zmatrix_to_xyz([])
    assert _code(info) in eta_chemkit.ERROR_CODES


def test_single_and_two_atom_assets():
    one = ChemicalAsset.from_symbols(["He"], [(1, 2, 3)])
    rows = xyz_to_zmatrix(one)
    assert len(rows) == 1 and rows[0].bond_ref is None
    assert zmatrix_to_xyz(rows).coords == ((0.0, 0.0, 0.0),)
    two = ChemicalAsset.from_symbols(["H", "H"], [(0, 0, 0), (0.7, 0, 0)])
    assert zmatrix_to_xyz(xyz_to_zmatrix(two)).coords[1][2] == pytest.approx(0.7)


# ======================================================================================
# v0.3.0 slice 04: builders, scans and frame reports (geom/ring_scan.py)
# ======================================================================================

INDEX = ErrorCode.INVALID_ATOM_INDEX
INPUT = ErrorCode.INVALID_GEOMETRY_INPUT
DEGEN = ErrorCode.DEGENERATE_GEOMETRY
NOCUT = ErrorCode.NO_CUTTABLE_BOND

BUILDER_FIXTURES = (
    "n_hexane", "dimethylbutane_22", "cyclopentane", "cyclohexane", "crown_12_4",
    "cyclooctadecane", "cyclooctadecane_scrambled", "norbornane", "trans_decalin",
    "dimethylcyclohexane_cis12", "fluoro_methyl_cyclohexane", "nickelacyclopentane",
    "ts_like_diels_alder",
)  # fmt: skip
FOCUS = {"n_hexane": (0, 1, 2, 3), "dimethylbutane_22": (0, 3, 4, 5)}

# the scanned atoms of each scan fixture: (bond, angle, dihedral); consecutive bonded atoms
SCAN_CASES = {
    "n_hexane": ((2, 3), (1, 2, 3), (0, 1, 2, 3)),
    "cyclohexane": ((0, 1), (0, 1, 2), (0, 1, 2, 3)),
    "cyclopentane": ((0, 1), (0, 1, 2), (0, 1, 2, 3)),
    "cyclooctadecane": ((0, 1), (0, 1, 2), (0, 1, 2, 3)),
    "crown_12_4": ((0, 1), (0, 1, 2), (0, 1, 2, 3)),
    "norbornane": ((1, 2), (0, 1, 2), (0, 1, 2, 3)),
    "ts_like_diels_alder": ((3, 4), (2, 3, 4), (1, 2, 3, 4)),
}
SCANS = {"bond": scan_bond, "angle": scan_angle, "dihedral": scan_dihedral}


def focus_of(name: str, fx: Fixture) -> tuple[int, ...]:
    return FOCUS.get(name, tuple(fx.ring_atoms[:4]))


def kw(fx: Fixture) -> dict:
    return {"bonds": fx.bonds, "protected_bonds": fx.protected}


def _wrapped_diff(m: float, t: float) -> float:
    return abs(((m - t + 180.0) % 360.0) - 180.0)


def _protected(fx: Fixture, bonds) -> bool:
    prot = {tuple(sorted(p)) for p in fx.protected}
    return not any((b.i, b.j) in prot for b in bonds)


# ---- builders (items 2-4) ---------------------------------------------------------------------


@pytest.mark.parametrize("name", BUILDER_FIXTURES)
def test_focused_round_trip(name):
    fx = FIXTURES[name]()
    focus = focus_of(name, fx)
    res = build_focused_zmatrix(fx.asset, focus, **kw(fx))
    assert isinstance(res, ScanZMatrix) and res.kind == "focused" and res.focus == focus
    assert res.permutation == _perm_front(fx.asset.n_atoms, focus)
    assert [r.atom_idx for r in res.rows[: len(focus)]] == list(range(len(focus)))
    assert sorted(r.atom_idx for r in res.rows) == list(range(fx.asset.n_atoms))
    back = res.permutation.invert(zmatrix_to_xyz(res.rows))
    assert back.symbols == fx.asset.symbols
    _, result = kabsch_align(back, fx.asset)
    assert result.rmsd < 1e-6 and result.max_deviation < 1e-6, (
        name,
        result.max_deviation,
    )
    assert _protected(fx, res.cut_bonds)
    assert list(res.cut_bonds) == sorted(res.cut_bonds, key=lambda b: (b.i, b.j))


def _perm_front(n, focus):
    from eta_chemkit.core.permutations import IndexPermutation

    return IndexPermutation.from_front_focus(n, focus)


@pytest.mark.parametrize("name", BUILDER_FIXTURES)
def test_double_ended_round_trip_and_l_row(name):
    fx = FIXTURES[name]()
    i, j, k, l = focus_of(name, fx)
    res = build_double_ended_zmatrix(fx.asset, (i, j, k, l), **kw(fx))
    assert res.kind == "double_ended" and res.focus == (i, j, k, l)
    assert [res.permutation.orig_to_work[a] for a in (j, k, i, l)] == [0, 1, 2, 3]
    rest = [a for a in range(fx.asset.n_atoms) if a not in (i, j, k, l)]
    assert [res.permutation.orig_to_work[a] for a in rest] == list(
        range(4, 4 + len(rest))
    )
    r0, r1, r2, r3 = res.rows[:4]
    assert (r0.atom_idx, r1.atom_idx, r2.atom_idx, r3.atom_idx) == (0, 1, 2, 3)
    assert (r1.bond_ref,) == (0,) and r1.angle_ref is None
    assert (r2.bond_ref, r2.angle_ref, r2.dihedral_ref) == (0, 1, None)
    assert (r3.bond_ref, r3.angle_ref, r3.dihedral_ref) == (1, 0, 2)
    assert abs(r3.dihedral_deg - measure_dihedral(fx.asset, i, j, k, l)) < 1e-9
    back = res.permutation.invert(zmatrix_to_xyz(res.rows))
    _, result = kabsch_align(back, fx.asset)
    assert result.rmsd < 1e-6 and result.max_deviation < 1e-6, (
        name,
        result.max_deviation,
    )
    assert _protected(fx, res.cut_bonds)


def test_focus_rows_use_the_documented_references():
    fx = FIXTURES["cyclohexane"]()
    res = build_focused_zmatrix(fx.asset, (4, 2, 5, 0), **kw(fx))
    rows = res.rows
    assert [(r.bond_ref, r.angle_ref, r.dihedral_ref) for r in rows[:4]] == [
        (None, None, None), (0, None, None), (1, 0, None), (2, 1, 0),
    ]  # fmt: skip
    # values come from the input geometry
    assert abs(rows[3].dihedral_deg - measure_dihedral(fx.asset, 4, 2, 5, 0)) < 1e-9
    assert abs(rows[2].angle_deg - measure_angle(fx.asset, 5, 2, 4)) < 1e-9
    assert abs(rows[1].bond_len - measure_distance(fx.asset, 4, 2)) < 1e-9


def test_focused_breadth_first_order_and_two_atom_focus():
    fx = FIXTURES["n_hexane"]()
    res = build_focused_zmatrix(fx.asset, (2, 3), **kw(fx))
    w = res.permutation.orig_to_work
    # layer 1 is the neighbours of the focus atoms, ordered by (parent row, original index)
    layer1 = [r.atom_idx for r in res.rows[2 : 2 + 6]]
    originals = [res.permutation.work_to_orig[a] for a in layer1]
    parents0 = sorted(v for v in fx.bonds if 2 in v)
    assert originals[0] == min(
        b if a == 2 else a for a, b in parents0 if {a, b} != {2, 3}
    )
    for row in res.rows:
        if row.bond_ref is not None:
            assert row.bond_ref in {r.atom_idx for r in res.rows[: res.rows.index(row)]}
    assert w[2] == 0 and w[3] == 1
    back = res.permutation.invert(zmatrix_to_xyz(res.rows))
    _, result = kabsch_align(back, fx.asset)
    assert result.max_deviation < 1e-6


def test_focus_may_hold_unbonded_atoms_and_disconnected_components_attach_geometrically():
    # two bonded pairs far apart: the second pair has no focus atom and is attached to the nearest
    asset = ChemicalAsset.from_symbols(
        ["C", "C", "C", "C", "C"],
        [
            (0.0, 0.0, 0.0),
            (1.5, 0.0, 0.0),
            (2.0, 1.4, 0.0),
            (6.0, 1.0, 0.5),
            (7.4, 1.2, 0.2),
        ],
    )
    res = build_focused_zmatrix(asset, (0, 1, 2), bonds=[(0, 1), (1, 2), (3, 4)])
    assert res.cut_bonds == ()
    back = res.permutation.invert(zmatrix_to_xyz(res.rows))
    _, result = kabsch_align(back, asset)
    assert result.max_deviation < 1e-6
    # atom 3 is the nearer one to a placed atom (2); it comes first, with the placed atom as bond_ref
    first = res.rows[3]
    assert res.permutation.work_to_orig[first.atom_idx] == 3
    assert res.permutation.work_to_orig[first.bond_ref] == 2


def test_builders_never_cut_a_protected_bond_in_turn_and_on_the_ts():
    fx = FIXTURES["cyclohexane"]()
    ring = ring_bond_list(fx)
    focus = tuple(fx.ring_atoms[:4])
    for protected_edge in ring:
        for build in (build_focused_zmatrix, build_double_ended_zmatrix):
            res = build(
                fx.asset, focus, bonds=fx.bonds, protected_bonds=[protected_edge]
            )
            assert protected_edge not in {(b.i, b.j) for b in res.cut_bonds}
            assert len(res.cut_bonds) == 1
    ts = FIXTURES["ts_like_diels_alder"]()
    for build in (build_focused_zmatrix, build_double_ended_zmatrix):
        res = build(ts.asset, (0, 1, 2, 3), **kw(ts))
        assert _protected(ts, res.cut_bonds) and len(res.cut_bonds) == 1


def ring_bond_list(fx: Fixture) -> list[tuple[int, int]]:
    ring = set(fx.ring_atoms)
    return sorted(e for e in fx.bonds if e[0] in ring and e[1] in ring)


def test_builders_are_pure_and_deterministic():
    fx = FIXTURES["norbornane"]()
    before = fx.asset.model_dump()
    a = build_focused_zmatrix(fx.asset, (0, 1, 2, 3), bonds=fx.bonds)
    b = build_focused_zmatrix(fx.asset, [0, 1, 2, 3], bonds=sorted(fx.bonds))
    assert a == b
    assert fx.asset.model_dump() == before
    assert build_double_ended_zmatrix(fx.asset, (0, 1, 2, 3), bonds=fx.bonds) == (
        build_double_ended_zmatrix(fx.asset, (0, 1, 2, 3), bonds=fx.bonds)
    )


def test_builder_infers_bonds_when_none_are_given():
    fx = FIXTURES["cyclohexane"]()
    res = build_focused_zmatrix(fx.asset, (0, 1, 2, 3))
    assert len(res.cut_bonds) == 1


def test_degenerate_builder_inputs():
    line = ChemicalAsset.from_symbols(
        ["C", "C", "C", "C"],
        [(0.0, 0.0, 0.0), (0.0, 0.0, 1.5), (0.0, 0.0, 3.0), (0.0, 0.0, 4.5)],
    )
    with pytest.raises(ChemKitError) as info:
        build_focused_zmatrix(line, (0, 1, 2, 3), bonds=[(0, 1), (1, 2), (2, 3)])
    assert info.value.payload.error_code == DEGEN  # the dihedral frame is undefined
    with pytest.raises(ChemKitError) as info:
        build_double_ended_zmatrix(line, (0, 1, 2, 3), bonds=[(0, 1), (1, 2), (2, 3)])
    assert info.value.payload.error_code == DEGEN
    same = ChemicalAsset.from_symbols(
        ["C", "C", "C"], [(0, 0, 0), (0, 0, 0), (1.5, 0, 0)]
    )
    with pytest.raises(ChemKitError) as info:
        build_focused_zmatrix(same, (0, 1), bonds=[(1, 2)])
    assert info.value.payload.error_code == DEGEN


def test_builder_with_every_ring_bond_protected_raises_no_cuttable_bond():
    fx = FIXTURES["cyclohexane"]()
    with pytest.raises(ChemKitError) as info:
        build_focused_zmatrix(
            fx.asset, (0, 1, 2, 3), bonds=fx.bonds, protected_bonds=ring_bond_list(fx)
        )
    assert info.value.payload.error_code == NOCUT


# ---- builders' cut_bonds are the bonds no row holds (slice 06, mission R21) ------------------------


def _unheld(res: ScanZMatrix, graph) -> list[tuple[int, int]]:
    """Edges of ``graph`` (original numbering) that no row holds as ``(atom_idx, bond_ref)``."""
    orig = res.permutation.work_to_orig
    held = {
        (
            min(int(orig[r.atom_idx]), int(orig[r.bond_ref])),
            max(int(orig[r.atom_idx]), int(orig[r.bond_ref])),
        )
        for r in res.rows
        if r.bond_ref is not None
    }
    return sorted(e for e in graph.edges if e not in held)


def _held(res: ScanZMatrix) -> set[tuple[int, int]]:
    orig = res.permutation.work_to_orig
    out = set()
    for r in res.rows:
        if r.bond_ref is not None:
            a, b = int(orig[r.atom_idx]), int(orig[r.bond_ref])
            out.add((min(a, b), max(a, b)))
    return out


def _cut_pairs(res: ScanZMatrix) -> list[tuple[int, int]]:
    return [(b.i, b.j) for b in res.cut_bonds]


def _round_trip(res: ScanZMatrix, asset: ChemicalAsset) -> float:
    back = res.permutation.invert(zmatrix_to_xyz(res.rows))
    _, result = kabsch_align(back, asset)
    return max(result.rmsd, result.max_deviation)


def test_h1_double_ended_and_focused_hold_the_protected_bond_and_report_the_open_one():
    fx = FIXTURES["cyclohexane"]()
    graph = graphs.build_graph(fx.asset, bonds=fx.bonds, protected_bonds=[(4, 5)])
    for build in (build_double_ended_zmatrix, build_focused_zmatrix):
        res = build(fx.asset, (0, 1, 2, 3), bonds=fx.bonds, protected_bonds=[(4, 5)])
        assert _cut_pairs(res) == [(0, 5)]
        assert _cut_pairs(res) == _unheld(res, graph)
        assert (4, 5) in _held(res)


def test_m1_focused_non_adjacent_focus_reports_every_unheld_bond():
    fx = FIXTURES["cyclohexane"]()
    graph = graphs.build_graph(fx.asset, bonds=fx.bonds)
    res = build_focused_zmatrix(fx.asset, (0, 2, 4), bonds=fx.bonds)
    assert _cut_pairs(res) == [(0, 1), (0, 5), (2, 3)]
    assert _cut_pairs(res) == _unheld(res, graph)
    assert _round_trip(res, fx.asset) < 1e-6


def test_non_bonded_centre_pairs_count_as_joined():
    fx = FIXTURES["cyclohexane"]()
    graph = graphs.build_graph(fx.asset, bonds=fx.bonds)
    res = build_double_ended_zmatrix(fx.asset, (0, 2, 3, 5), bonds=fx.bonds)
    assert _cut_pairs(res) == _unheld(res, graph)
    assert len(res.cut_bonds) == 3  # the cycle count of G plus the two virtual pairs
    assert _round_trip(res, fx.asset) < 1e-6


def test_a_protected_bond_the_chain_would_leave_open_raises_no_cuttable_bond():
    asset = ChemicalAsset.from_symbols(
        ["C", "C", "C"], [(0.0, 0.0, 0.0), (1.5, 0.0, 0.0), (2.0, 1.4, 0.0)]
    )
    with pytest.raises(ChemKitError) as info:
        build_focused_zmatrix(
            asset, (0, 2), bonds=[(0, 1), (1, 2)], protected_bonds=[(0, 1), (1, 2)]
        )
    payload = info.value.payload
    assert payload.error_code == NOCUT
    assert "protected bonds: (0, 1), (1, 2)" in payload.suggested_fix
    assert "(adjacent target atoms): (0, 2)" in payload.suggested_fix


def _property_cases():
    cases = []
    for name, build in FIXTURES.items():
        fx = build()
        if not fx.ring_atoms:
            continue
        protections = [[]] + [[e] for e in ring_bond_list(fx)]
        if name == "ts_like_diels_alder":
            protections = [list(fx.protected)]
        cases.append((name, protections))
    return cases


def test_builders_report_exactly_the_unheld_bonds_over_the_ring_fixtures():
    successes: dict[str, int] = {}
    skipped: list[tuple[str, str]] = []
    for name, protections in _property_cases():
        fx = FIXTURES[name]()
        roots = tuple(fx.ring_atoms[:4])
        successes.setdefault(name, 0)
        for protected in protections:
            graph = graphs.build_graph(
                fx.asset, bonds=fx.bonds, protected_bonds=protected
            )
            for build in (build_focused_zmatrix, build_double_ended_zmatrix):
                try:
                    res = build(
                        fx.asset, roots, bonds=fx.bonds, protected_bonds=protected
                    )
                except ChemKitError as exc:
                    code = exc.payload.error_code
                    if code == DEGEN and build is build_double_ended_zmatrix:
                        skipped.append((name, "double_ended"))
                        continue
                    assert code == NOCUT, (name, protected, build.__name__, exc)
                    continue
                successes[name] += 1
                assert _cut_pairs(res) == _unheld(res, graph), (
                    name,
                    protected,
                    build.__name__,
                )
                assert set(_cut_pairs(res)) == {
                    e for e, _ in graphs.forest_cut(graph, roots)
                }, (name, protected, build.__name__)
                assert set(map(tuple, map(sorted, protected))) <= _held(res)
                assert not set(_cut_pairs(res)) & graph.protected
                if not protected:
                    assert _round_trip(res, fx.asset) < 1e-6, (name, build.__name__)
    assert all(count >= 1 for count in successes.values()), successes
    print("successes", successes, "skipped", skipped)


# ---- scans (items 5 and 7) --------------------------------------------------------------------


def current_value(kind, asset, atoms):
    return {
        "bond": measure_distance,
        "angle": measure_angle,
        "dihedral": measure_dihedral,
    }[kind](asset, *atoms)


def targets_for(kind, cur):
    if kind == "bond":
        return [cur - 0.1, cur + 0.05, cur + 0.3]
    if kind == "angle":
        return [cur - 12.0, cur + 7.5, cur + 20.0]
    return [cur + 10.0, cur - 35.0, 180.0, -170.0]


def predicted(asset, sides, kind, atoms, delta, mode):
    """The rigid-motion prediction, from ``ScanSides`` and the library's own rotation (slice 01)."""
    x = asset.coords_array()
    shifts = (-delta / 2.0, delta / 2.0) if mode == "double" else (0.0, delta)
    out = asset
    for side, amount in zip(
        (sorted(sides.side_a), sorted(sides.side_b)), shifts, strict=True
    ):
        if amount == 0.0 or not side:
            continue
        if kind == "bond":
            u = x[atoms[1]] - x[atoms[0]]
            u = u / np.linalg.norm(u)
            moved = np.array(out.coords_array())
            moved[side] = moved[side] + amount * u
            out = out.model_copy(
                update={"coords": tuple(tuple(map(float, r)) for r in moved)}
            )
        else:
            if kind == "angle":
                axis = np.cross(x[atoms[0]] - x[atoms[1]], x[atoms[2]] - x[atoms[1]])
            else:
                axis = x[atoms[2]] - x[atoms[1]]
            out = rotate_rodrigues(out, axis, amount, origin=x[atoms[1]], subset=side)
    return out.coords_array()


def check_frame_identity(frame, asset):
    f = frame.asset
    for field in (
        "symbols",
        "atomic_numbers",
        "bonds",
        "atom_map_ids",
        "charge",
        "multiplicity",
        "provenance",
    ):
        assert getattr(f, field) == getattr(asset, field), field


@pytest.mark.parametrize("mode", ["double", "single"])
@pytest.mark.parametrize("kind", ["bond", "angle", "dihedral"])
@pytest.mark.parametrize("name", sorted(SCAN_CASES))
def test_scans_meet_targets_and_move_rigidly(name, kind, mode):
    fx = FIXTURES[name]()
    atoms = SCAN_CASES[name][("bond", "angle", "dihedral").index(kind)]
    for a, b in itertools.pairwise(atoms):
        assert tuple(sorted((a, b))) in fx.bonds or tuple(sorted((a, b))) in map(
            tuple, map(sorted, fx.protected)
        )
    cur = current_value(kind, fx.asset, atoms)
    targets = targets_for(kind, cur)
    frames = SCANS[kind](fx.asset, atoms, targets, mode=mode, **kw(fx))
    graph = graphs.build_graph(fx.asset, bonds=fx.bonds, protected_bonds=fx.protected)
    sides = graphs.scan_sides(graph, kind, atoms)
    assert len(frames) == len(targets)
    x0 = fx.asset.coords_array()
    prot = {tuple(sorted(p)) for p in fx.protected}
    for target, frame in zip(targets, frames, strict=True):
        assert isinstance(frame, ScanFrame)
        measured = current_value(kind, frame.asset, atoms)
        if kind == "dihedral":
            assert _wrapped_diff(measured, target) < 1e-9, (name, measured, target)
            assert -180.0 < frame.target_value <= 180.0
            assert _wrapped_diff(frame.target_value, target) < 1e-12
        else:
            assert abs(measured - target) < 1e-9, (name, kind, measured, target)
            assert frame.target_value == target
        delta = (
            ((target - cur + 180.0) % 360.0) - 180.0
            if kind == "dihedral"
            else target - cur
        )
        if kind == "dihedral" and delta == -180.0:
            delta = 180.0
        want = predicted(fx.asset, sides, kind, atoms, delta, mode)
        x = frame.asset.coords_array()
        assert np.max(np.abs(x - want)) < 1e-9, (name, kind, mode)
        for group in (sides.side_a, sides.side_b, sides.fixed):
            idx = sorted(group)
            if len(idx) < 2:
                continue
            d0 = np.linalg.norm(x0[idx][:, None] - x0[idx][None], axis=2)
            d1 = np.linalg.norm(x[idx][:, None] - x[idx][None], axis=2)
            assert np.max(np.abs(d0 - d1)) < 1e-9
        if mode == "single":
            assert np.array_equal(x[sorted(sides.side_a)], x0[sorted(sides.side_a)])
        assert np.array_equal(x[sorted(sides.fixed)], x0[sorted(sides.fixed)])
        check_frame_identity(frame, fx.asset)
        assert tuple((b.i, b.j) for b in frame.cut_bonds) == tuple(
            e for e, _ in sides.cuts
        )
        assert not any(
            (b.i, b.j) in prot for b in frame.cut_bonds
        )  # the protected property
        assert tuple(c.bond for c in frame.ring_closures) == frame.cut_bonds


def test_scan_sign_conventions():
    fx = FIXTURES["n_hexane"]()
    up = scan_bond(
        fx.asset, (2, 3), [measure_distance(fx.asset, 2, 3) + 0.2], **kw(fx)
    )[0]
    assert measure_distance(up.asset, 2, 3) > measure_distance(fx.asset, 2, 3) + 0.19
    right = scan_dihedral(fx.asset, (0, 1, 2, 3), [60.0], mode="single", **kw(fx))[0]
    assert abs(measure_dihedral(right.asset, 0, 1, 2, 3) - 60.0) < 1e-9
    assert np.array_equal(right.asset.coords_array()[:2], fx.asset.coords_array()[:2])


def test_scan_inputs_are_not_mutated_and_targets_may_be_numpy():
    fx = FIXTURES["cyclohexane"]()
    before = fx.asset.model_dump()
    frames = scan_dihedral(
        fx.asset, np.array([0, 1, 2, 3]), np.array([10.0, 20.0]), **kw(fx)
    )
    assert len(frames) == 2 and fx.asset.model_dump() == before


def test_a_zero_move_scan_reproduces_the_input():
    fx = FIXTURES["cyclohexane"]()
    cur = measure_dihedral(fx.asset, 0, 1, 2, 3)
    frame = scan_dihedral(fx.asset, (0, 1, 2, 3), [cur], **kw(fx))[0]
    assert np.max(np.abs(frame.asset.coords_array() - fx.asset.coords_array())) < 1e-12
    assert abs(frame.ring_closure_delta) < 1e-12


def test_scan_without_bonds_infers_them_once():
    fx = FIXTURES["cyclohexane"]()
    frames = scan_dihedral(fx.asset, (0, 1, 2, 3), [30.0, 40.0])
    assert all(len(f.cut_bonds) == 1 for f in frames)
    assert frames[0].asset.bonds == ()  # no frame re-infers or stores bonds


# ---- frame reports (items 6 and 8) --------------------------------------------------------------


def test_scrambled_cyclooctadecane_reports_its_closure_on_every_frame():
    fx = FIXTURES["cyclooctadecane_scrambled"]()
    atoms = (8, 14, 16, 2)
    cur = measure_dihedral(fx.asset, *atoms)
    targets = [cur + d for d in (-40.0, -20.0, 10.0, 25.0, 50.0, 75.0, 110.0)]
    frames = scan_dihedral(fx.asset, atoms, targets, **kw(fx))
    assert len(frames) >= 6
    for frame in frames:
        assert frame.asset.symbols == fx.asset.symbols and len(frame.asset.coords) == 54
        assert len(frame.cut_bonds) == 1 and len(frame.ring_closures) == 1
        (closure,) = frame.ring_closures
        assert isinstance(closure, RingClosure) and closure.bond == frame.cut_bonds[0]
        a, b = closure.bond.i, closure.bond.j
        x0, x = fx.asset.coords_array(), frame.asset.coords_array()
        assert abs(closure.distance - np.linalg.norm(x[a] - x[b])) < 1e-12
        assert (
            abs(closure.delta - (closure.distance - np.linalg.norm(x0[a] - x0[b])))
            < 1e-12
        )
        assert frame.ring_closure_distance == closure.distance
        assert frame.ring_closure_delta == closure.delta
        assert [w.error_code for w in frame.warnings] == ["RING_CLOSURE_STRAIN"]
        w = frame.warnings[0]
        assert w.offending_atom_indices == (a, b) and w.measured_value == closure.delta
        assert w.severity == ("WARNING" if abs(closure.delta) > 0.05 else "INFO")
    assert any(f.warnings[0].severity == "WARNING" for f in frames)
    print("max |delta|:", max(abs(f.ring_closure_delta) for f in frames))


def test_acyclic_scan_has_no_closure_and_no_warnings():
    fx = FIXTURES["n_hexane"]()
    frame = scan_dihedral(fx.asset, (0, 1, 2, 3), [90.0], **kw(fx))[0]
    assert frame.ring_closure_distance is None and frame.ring_closure_delta is None
    assert frame.ring_closures == () and frame.cut_bonds == () and frame.warnings == ()


def test_strain_tolerance_turns_a_warning_into_info():
    fx = FIXTURES["cyclooctadecane_scrambled"]()
    atoms = (8, 14, 16, 2)
    cur = measure_dihedral(fx.asset, *atoms)
    tight = scan_dihedral(
        fx.asset, atoms, [cur + 90.0], strain_tolerance=0.0, **kw(fx)
    )[0]
    loose = scan_dihedral(
        fx.asset, atoms, [cur + 90.0], strain_tolerance=1e6, **kw(fx)
    )[0]
    assert (
        tight.warnings[0].severity == "WARNING" and loose.warnings[0].severity == "INFO"
    )
    assert tight.ring_closure_delta == loose.ring_closure_delta


def test_the_largest_closure_leads_and_ties_go_to_the_smallest_pair():
    fx = FIXTURES["norbornane"]()
    frame = scan_dihedral(fx.asset, (0, 1, 2, 3), [40.0], **kw(fx))[0]
    assert len(frame.ring_closures) == 2
    assert [(c.bond.i, c.bond.j) for c in frame.ring_closures] == sorted(
        (c.bond.i, c.bond.j) for c in frame.ring_closures
    )
    lead = max(frame.ring_closures, key=lambda c: abs(c.delta))
    assert (
        frame.ring_closure_delta == lead.delta
        and frame.ring_closure_distance == lead.distance
    )
    assert [w.error_code for w in frame.warnings] == ["RING_CLOSURE_STRAIN"] * 2


def test_stereocentre_fallback_warning_names_the_reason():
    fx = FIXTURES["fluoro_methyl_cyclohexane"]()
    frame = scan_dihedral(fx.asset, (0, 1, 2, 3), [60.0], **kw(fx))[0]
    codes = [w.error_code for w in frame.warnings]
    assert codes[0] == "RING_CLOSURE_STRAIN" and "CUT_BOND_FALLBACK" in codes
    fall = [w for w in frame.warnings if w.error_code == "CUT_BOND_FALLBACK"]
    assert all(w.severity == "WARNING" and "stereocentre" in w.message for w in fall)
    assert all("metal" not in w.message for w in fall)
    cut_pairs = {(b.i, b.j) for b in frame.cut_bonds}
    assert {w.offending_atom_indices for w in fall} <= cut_pairs


def test_metal_fallback_warning_names_the_metal():
    fx = FIXTURES["nickelacyclopentane"]()
    frame = scan_dihedral(fx.asset, (1, 2, 3, 4), [30.0], **kw(fx))[0]
    fall = [w for w in frame.warnings if w.error_code == "CUT_BOND_FALLBACK"]
    assert fall and all("metal" in w.message for w in fall)
    assert codes_in_order(frame.warnings)


def codes_in_order(warnings) -> bool:
    order = {"RING_CLOSURE_STRAIN": 0, "CUT_BOND_FALLBACK": 1, "ISOLATED_ATOM": 2}
    ranks = [order[w.error_code] for w in warnings]
    return ranks == sorted(ranks)


def test_isolated_atom_warning_with_supplied_bonds():
    fx = FIXTURES["n_hexane"]()
    atom = 7  # a hydrogen of carbon 2 or 3; drop every bond of it
    bonds = sorted(e for e in fx.bonds if atom not in e)
    frame = scan_dihedral(fx.asset, (0, 1, 2, 3), [90.0], bonds=bonds)[0]
    iso = [w for w in frame.warnings if w.error_code == "ISOLATED_ATOM"]
    assert len(iso) == 1 and iso[0].severity == "WARNING"
    assert iso[0].offending_atom_indices == (atom,)
    assert frame.warnings[-1] is iso[0] or frame.warnings[-1] == iso[0]
    assert np.array_equal(
        frame.asset.coords_array()[atom], fx.asset.coords_array()[atom]
    )
    assert codes_in_order(frame.warnings)


def test_warning_order_strain_then_fallback_then_isolated():
    fx = FIXTURES["nickelacyclopentane"]()
    n = fx.asset.n_atoms
    bonds = sorted(e for e in fx.bonds if n - 1 not in e)
    frame = scan_dihedral(fx.asset, (1, 2, 3, 4), [30.0], bonds=bonds)[0]
    assert codes_in_order(frame.warnings)
    assert [w.error_code for w in frame.warnings][-1] == "ISOLATED_ATOM"


def test_ts_bond_scan_along_a_protected_pair_cuts_a_covalent_bond_and_reports_it():
    fx = FIXTURES["ts_like_diels_alder"]()
    cur = measure_distance(fx.asset, 3, 4)
    frames = scan_bond(fx.asset, (3, 4), [cur - 0.3, cur - 0.6, cur - 0.9], **kw(fx))
    for frame in frames:
        assert len(frame.cut_bonds) == 1 and _protected(fx, frame.cut_bonds)
        assert frame.ring_closures[0].bond == frame.cut_bonds[0]


# ---- faults (items 1 and 9) ---------------------------------------------------------------------

_FX = FIXTURES["cyclohexane"]()
_BAD_ASSET = "not an asset"


def _each(call_args):
    """Every public function with its own atoms, so one fault list covers all of them."""
    a = _FX.asset
    return {
        "focused": lambda **kws: build_focused_zmatrix(
            kws.pop("asset", a), kws.pop("atoms", (0, 1, 2, 3)), **kws
        ),
        "double_ended": lambda **kws: build_double_ended_zmatrix(
            kws.pop("asset", a), kws.pop("atoms", (0, 1, 2, 3)), **kws
        ),
        "bond": lambda **kws: scan_bond(
            kws.pop("asset", a),
            kws.pop("atoms", (0, 1)),
            kws.pop("targets", [1.6]),
            **kws,
        ),
        "angle": lambda **kws: scan_angle(
            kws.pop("asset", a),
            kws.pop("atoms", (0, 1, 2)),
            kws.pop("targets", [100.0]),
            **kws,
        ),
        "dihedral": lambda **kws: scan_dihedral(
            kws.pop("asset", a),
            kws.pop("atoms", (0, 1, 2, 3)),
            kws.pop("targets", [30.0]),
            **kws,
        ),
    }[call_args]


ALL = ["focused", "double_ended", "bond", "angle", "dihedral"]
SCANNING = ["bond", "angle", "dihedral"]


def code_of(fn, **kws):
    with pytest.raises(ChemKitError) as info:
        fn(**kws)
    return info.value.payload.error_code


@pytest.mark.parametrize("which", ALL)
def test_fault_1_asset(which):
    assert code_of(_each(which), asset=_BAD_ASSET) == INPUT


@pytest.mark.parametrize(
    ("which", "atoms"),
    [
        ("focused", (0,)), ("focused", (0, 1, 2, 3, 4)), ("focused", (0, 0)), ("focused", (0, 99)),
        ("focused", (0.5, 1)), ("focused", (True, 1)), ("focused", "ab"), ("focused", ()),
        ("double_ended", (0, 1, 2)), ("double_ended", (0, 1, 2, 3, 4)), ("double_ended", (0, 1, 1, 2)),
        ("bond", (0,)), ("bond", (0, 0)), ("bond", (0, 1.0)), ("bond", (0, -1)),
        ("angle", (0, 1)), ("angle", (0, 1, 1)), ("angle", (0, 1, 99)),
        ("dihedral", (0, 1, 2)), ("dihedral", (0, 1, 2, 2)), ("dihedral", (0, 1, 2, "3")),
    ],
)  # fmt: skip
def test_fault_2_atom_indices(which, atoms):
    assert code_of(_each(which), atoms=atoms) == INDEX


@pytest.mark.parametrize("which", ALL)
@pytest.mark.parametrize(
    ("kws", "code"),
    [
        ({"bonds": [(0, 0)]}, ErrorCode.INVALID_BOND),
        ({"bonds": [(0, "x")]}, ErrorCode.INVALID_BOND),
        ({"bonds": "ab"}, ErrorCode.INVALID_BOND),
        ({"bonds": [(0, 99)]}, INDEX),
        ({"bonds": []}, INPUT),
        ({"protected_bonds": [(1, 1)]}, ErrorCode.INVALID_BOND),
        ({"protected_bonds": [(0, 99)]}, INDEX),
    ],
)
def test_fault_3_bonds_and_protected_bonds(which, kws, code):
    assert code_of(_each(which), **kws) == code


@pytest.mark.parametrize(
    ("which", "kws"),
    [
        ("bond", {"targets": []}), ("bond", {"targets": [True]}), ("bond", {"targets": [float("nan")]}),
        ("bond", {"targets": [float("inf")]}), ("bond", {"targets": "1.5"}), ("bond", {"targets": 1.5}),
        ("bond", {"targets": [1.5, "x"]}), ("bond", {"targets": [0.0]}), ("bond", {"targets": [-1.0]}),
        ("bond", {"targets": [1e-9]}), ("angle", {"targets": [0.99]}), ("angle", {"targets": [179.01]}),
        ("angle", {"targets": [90, None]}), ("dihedral", {"targets": [None]}),
        ("dihedral", {"targets": [1 + 2j]}), ("dihedral", {"targets": [float("-inf")]}),
        ("bond", {"mode": "triple"}), ("angle", {"mode": None}), ("dihedral", {"mode": ["double"]}),
        ("bond", {"strain_tolerance": -0.1}), ("angle", {"strain_tolerance": float("nan")}),
        ("dihedral", {"strain_tolerance": True}), ("dihedral", {"strain_tolerance": "0.1"}),
    ],
)  # fmt: skip
def test_fault_4_other_arguments(which, kws):
    assert code_of(_each(which), **kws) == INPUT


def test_target_boundaries_are_accepted():
    a = _FX.asset
    assert scan_angle(a, (0, 1, 2), [1.0, 179.0], bonds=_FX.bonds)
    assert scan_bond(a, (0, 1), [1e-8], bonds=_FX.bonds)
    assert scan_dihedral(a, (0, 1, 2, 3), [0, 360, -540, 1e6], bonds=_FX.bonds)


@pytest.mark.parametrize("which", ALL)
def test_fault_5_missing_element_data(which):
    og = ChemicalAsset.from_symbols(
        ["Og", "C", "C", "C", "C"],
        [(0, 0, 0), (1.5, 0, 0), (2.2, 1.2, 0), (3.7, 1.3, 0.4), (4.4, 2.5, 0.2)],
    )
    assert code_of(_each(which), asset=og) == ErrorCode.MISSING_ELEMENT_DATA
    # supplied bonds need no element data
    kws = {"bonds": [(0, 1), (1, 2), (2, 3), (3, 4)]}
    if which in ("focused", "double_ended"):
        assert _each(which)(asset=og, **kws)


def test_fault_6_degeneracy():
    line = ChemicalAsset.from_symbols(
        ["C", "C", "C", "C"],
        [(0.0, 0.0, 0.0), (0.0, 0.0, 1.5), (0.0, 0.0, 3.0), (0.0, 0.0, 4.5)],
    )
    chain_bonds = [(0, 1), (1, 2), (2, 3)]
    assert (
        code_of(_each("angle"), asset=line, bonds=chain_bonds) == DEGEN
    )  # 180 degrees: no axis
    assert code_of(_each("dihedral"), asset=line, bonds=chain_bonds) == DEGEN
    near = ChemicalAsset.from_symbols(
        ["C", "C", "C"], [(0.0, 0.0, 0.0), (1.5, 0.0, 0.0), (3.0, 0.01, 0.0)]
    )
    assert measure_angle(near, 0, 1, 2) > 179.0
    assert (
        code_of(_each("angle"), asset=near, bonds=[(0, 1), (1, 2)], atoms=(0, 1, 2))
        == DEGEN
    )
    same = ChemicalAsset.from_symbols(["C", "C"], [(0, 0, 0), (0, 0, 0)])
    assert code_of(_each("bond"), asset=same, bonds=[(0, 1)], atoms=(0, 1)) == DEGEN


def test_fault_7_no_cuttable_bond_and_8_invalid_scan_definition():
    ring = ring_bond_list(_FX)
    for which in SCANNING:
        assert code_of(_each(which), bonds=_FX.bonds, protected_bonds=ring) == NOCUT
    # atom 0 is bonded to 2, not to 1: it falls on the wrong side
    asset = ChemicalAsset.from_symbols(
        ["C"] * 4, [(0.0, 0.0, 0.0), (1.5, 0.0, 0.0), (1.5, 1.5, 0.3), (3.0, 1.5, 0.2)]
    )
    assert (
        code_of(
            _each("dihedral"),
            asset=asset,
            atoms=(0, 1, 2, 3),
            bonds=[(0, 2), (1, 2), (2, 3)],
        )
        == ErrorCode.INVALID_SCAN_DEFINITION
    )


def test_an_earlier_step_wins_on_a_two_fault_input():
    og = ChemicalAsset.from_symbols(
        ["Og", "C", "C", "C"], [(0, 0, 0), (1.5, 0, 0), (2, 1, 0), (3, 1, 0.5)]
    )
    line = ChemicalAsset.from_symbols(
        ["C"] * 4, [(0.0, 0.0, 0.0), (0.0, 0.0, 1.5), (0.0, 0.0, 3.0), (0.0, 0.0, 4.5)]
    )
    for which in ALL:
        fn = _each(which)
        assert (
            code_of(fn, asset=_BAD_ASSET, atoms=(0,), bonds=[(0, 0)]) == INPUT
        )  # 1 over 2, 3
        assert code_of(fn, atoms=(0,), bonds=[(0, 0)]) == INDEX  # 2 over 3
        assert (
            code_of(fn, protected_bonds=[(0, 0)], bonds=[(0, 99)])
            == ErrorCode.INVALID_BOND
        )
    for which in SCANNING:
        fn = _each(which)
        assert (
            code_of(fn, bonds=[(0, 0)], mode="x") == ErrorCode.INVALID_BOND
        )  # 3 over 4
        assert code_of(fn, asset=og, mode="x") == INPUT  # 4 over 5
        assert (
            code_of(fn, asset=og, atoms=_each_atoms(which))
            == ErrorCode.MISSING_ELEMENT_DATA
        )
    # 5 over 6: missing element data before a degenerate coordinate
    og_line = ChemicalAsset.from_symbols(
        ["Og", "C", "C", "C"],
        [(0.0, 0.0, 0.0), (0.0, 0.0, 1.5), (0.0, 0.0, 3.0), (0.0, 0.0, 4.5)],
    )
    assert code_of(_each("dihedral"), asset=og_line) == ErrorCode.MISSING_ELEMENT_DATA
    # 6 over 7: a collinear chain whose ring is fully protected still reports the degeneracy
    assert (
        code_of(
            _each("dihedral"),
            asset=line,
            bonds=[(0, 1), (1, 2), (2, 3)],
            protected_bonds=[(0, 1)],
        )
        == DEGEN
    )
    assert (
        code_of(
            _each("focused"),
            asset=line,
            bonds=[(0, 1), (1, 2), (2, 3), (0, 3)],
            protected_bonds=[(0, 1), (1, 2), (2, 3), (0, 3)],
        )
        == DEGEN
    )
    # 7 over 8: a cut that does not exist is reported before the side check
    assert (
        code_of(_each("dihedral"), bonds=_FX.bonds, protected_bonds=ring_bond_list(_FX))
        == NOCUT
    )


def _each_atoms(which):
    return {"bond": (0, 1), "angle": (0, 1, 2), "dihedral": (0, 1, 2, 3)}[which]


def test_no_bare_exception_escapes_a_listed_fault():
    for which in ALL:
        for kws in (
            {"asset": None},
            {"atoms": None},
            {"bonds": 5},
            {"protected_bonds": 5},
        ):
            fn = _each(which)
            with pytest.raises(ChemKitError):
                fn(**kws)


# ---- the 2,000-atom ring (R20) ------------------------------------------------------------------


def test_large_unjittered_ring_dihedral_scan_completes_and_meets_its_targets():
    fx = ring_polygon(2000, with_jitter=False)
    # the default is unchanged: the jittered polygon still carries jitter
    assert (
        ring_polygon(6).asset.coords != ring_polygon(6, with_jitter=False).asset.coords
    )
    asset = fx.asset
    for atom in (1, 2):  # the bend sines the dihedral measure needs
        angle = measure_angle(asset, atom - 1, atom, atom + 1)
        assert math.sin(math.radians(angle)) >= 2e-3, (atom, angle)
    targets = [10.0, 20.0, 30.0]
    start = time.perf_counter()
    frames = scan_dihedral(asset, (0, 1, 2, 3), targets, bonds=fx.bonds)
    seconds = time.perf_counter() - start
    print(f"\n[large-n scan] 2000-atom ring, 3 frames: {seconds:.3f} s")
    assert len(frames) == 3
    worst = 0.0
    for target, frame in zip(targets, frames, strict=True):
        worst = max(
            worst, _wrapped_diff(measure_dihedral(frame.asset, 0, 1, 2, 3), target)
        )
        assert (
            len(frame.cut_bonds) == 1
        )  # the pivot opens the ring; one bridge separates the ends
    assert worst < 1e-9, worst


# ---- the public surface (item 10) -------------------------------------------------------------


def test_ring_scan_reexports_the_selector_and_names_are_exported():
    assert _ring_scan.select_ring_cut_bond is graphs.select_ring_cut_bond
    from eta_chemkit import geom

    assert len(geom.__all__) == 26
    for name in (
        "ScanZMatrix", "RingClosure", "ScanFrame", "build_focused_zmatrix",
        "build_double_ended_zmatrix", "select_ring_cut_bond", "scan_bond", "scan_angle", "scan_dihedral",
    ):  # fmt: skip
        assert name in geom.__all__ and hasattr(geom, name)


def test_importing_eta_chemkit_still_imports_no_geom_module():
    import subprocess
    import sys

    code = "import sys, eta_chemkit; print(any(m.startswith('eta_chemkit.geom') for m in sys.modules))"
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert out.stdout.strip() == "False"
