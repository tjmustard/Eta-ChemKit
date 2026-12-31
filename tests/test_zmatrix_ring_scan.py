"""v0.3.0 tests: the Z-matrix round trip, collinearity guard and the project's fixture builders.

This file grows with the mission: slice 02 (this section) covers ``geom/zmatrix.py`` and
``tests/_geometry_builders.py``; later slices add the graph, cut selection and ring scan.
"""

from __future__ import annotations

import itertools
import math

import numpy as np
import pytest
from _geometry_builders import FIXTURES, Fixture, bond_targets, chain, jitter, ring_polygon

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.elements import covalent_radius
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.geom import (
    ZMatrixRow,
    infer_bonds,
    kabsch_align,
    measure_angle,
    measure_dihedral,
    xyz_to_zmatrix,
    zmatrix_to_xyz,
)
from eta_chemkit.geom import zmatrix as _zmatrix

pytestmark = pytest.mark.filterwarnings("error")

ZM = ErrorCode.INVALID_ZMATRIX
LINEAR = ("acetylene", "co2", "diacetylene_methyl")
NEAR_LINEAR = ("near_linear_0p3", "near_linear_0p8", "near_linear_0p01")


def asset_is_clean(asset: ChemicalAsset) -> bool:
    return asset.bonds == () and asset.atom_map_ids is None and dict(asset.provenance) == {}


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
    assert inferred == fx.bonds, (sorted(inferred - fx.bonds), sorted(fx.bonds - inferred))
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
        limit = 1.2 * (covalent_radius(asset.atomic_numbers[i]) + covalent_radius(asset.atomic_numbers[j]))
        assert float(np.linalg.norm(xyz[i] - xyz[j])) >= limit, (i, j)


@pytest.mark.parametrize("name", sorted(FIXTURES))
def test_builder_check(name):
    fx = FIXTURES[name]()
    assert fx.name == name
    _check_fixture(fx, bond_targets(name))
    assert all(a < b for a, b in fx.bonds)
    assert all(0 <= a < fx.asset.n_atoms for a in itertools.chain.from_iterable(fx.bonds))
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
    assert all((min(ring[k], ring[(k + 1) % 18]), max(ring[k], ring[(k + 1) % 18])) in scr.bonds for k in range(18))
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
    assert ring.bonds == frozenset((min(k, (k + 1) % n), max(k, (k + 1) % n)) for k in range(n))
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
@pytest.mark.parametrize("shuffled", [False, True], ids=["default-order", "shuffled-order"])
def test_round_trip(name, shuffled):
    asset = FIXTURES[name]().asset
    order = _shuffled(asset.n_atoms) if shuffled else None
    rows = xyz_to_zmatrix(asset, order)
    back = zmatrix_to_xyz(rows)
    _, fit = kabsch_align(back, asset)
    worst = max(fit.rmsd, fit.max_deviation)
    key = f"{name} ({'shuffled' if shuffled else 'default'})"
    _WORST[key] = worst
    print(f"round-trip worst deviation {key}: rmsd={fit.rmsd:.3e} max={fit.max_deviation:.3e} A")
    assert fit.rmsd < 1e-6 and fit.max_deviation < 1e-6
    assert back.symbols == asset.symbols
    assert back.atomic_numbers == asset.atomic_numbers
    assert [r.atom_idx for r in rows] == (list(range(asset.n_atoms)) if order is None else order)


def test_round_trip_output_is_a_plain_asset():
    asset = FIXTURES["cyclohexane"]().asset
    back = zmatrix_to_xyz(xyz_to_zmatrix(asset), charge=1, multiplicity=2)
    assert back.bonds == () and back.atom_map_ids is None and dict(back.provenance) == {}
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
    assert rows[2].angle_deg == pytest.approx(180.0 - math.degrees(math.atan2(1.3, 0.7)), abs=1e-9)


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
        assert abs((measured - phi + 180.0) % 360.0 - 180.0) < 1e-9, (phi, measured)  # circular


def test_first_rows_are_placed_on_the_axes():
    rows = [
        ZMatrixRow(atom_idx=0, symbol="C"),
        ZMatrixRow(atom_idx=1, symbol="C", bond_ref=0, bond_len=1.5),
        ZMatrixRow(atom_idx=2, symbol="C", bond_ref=1, bond_len=1.4, angle_ref=0, angle_deg=100.0),
    ]
    xyz = zmatrix_to_xyz(rows).coords_array()
    assert np.allclose(xyz[0], 0.0) and np.allclose(xyz[1], (0, 0, 1.5))
    assert xyz[2][0] > 0 and xyz[2][1] == 0.0
    for angle, z in ((0.0, 1.5 - 1.4), (180.0, 1.5 + 1.4)):  # 0: toward row 0; 180: away
        rows[2] = ZMatrixRow(atom_idx=2, symbol="C", bond_ref=1, bond_len=1.4, angle_ref=0, angle_deg=angle)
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
        [(-1.5 * math.sin(y), 0, -1.5), (0, 0, 0), (0, 0, 1.5), (1.5 * math.sin(x), 0, 1.5 + 1.5 * math.cos(x))],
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
    sine = _zmatrix._bend_sine(xyz[row.dihedral_ref], xyz[row.angle_ref], xyz[row.bond_ref])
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
    assert _zmatrix._frame_defined(np.array([0.0, 0, 0]), np.array([0.0, 0, 1]), np.array([0.0, 1e-3, 2])) is True
    assert _zmatrix._frame_defined(np.array([0.0, 0, 0]), np.array([0.0, 0, 1]), np.array([0.0, 0, 2])) is False
    assert _zmatrix._bend_sine(np.zeros(3), np.zeros(3), np.ones(3)) == 0.0


def test_perpendicular_frame_switches_axis_near_x():
    near_x = _zmatrix._perpendicular_normal(np.array([1.0, 0.0, 0.0]))  # p = +y
    assert np.allclose(near_x, (0.0, 0.0, -1.0))
    along_z = _zmatrix._perpendicular_normal(np.array([0.0, 0.0, 1.0]))  # p = +x
    assert np.allclose(along_z, (0.0, -1.0, 0.0))
    tilted = np.array([math.cos(math.radians(0.5)), math.sin(math.radians(0.5)), 0.0])
    assert np.allclose(_zmatrix._perpendicular_normal(tilted), (0.0, 0.0, -1.0))  # within 1 degree


# ---- faults (items 5-7, 13) --------------------------------------------------------------------

_ROW = {"atom_idx": 5, "symbol": "C"}
_FULL = {**_ROW, "bond_ref": 0, "bond_len": 1.5, "angle_ref": 1, "angle_deg": 100.0, "dihedral_ref": 2, "dihedral_deg": 30.0}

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
    ("angle-ref-without-angle", {**_ROW, "bond_ref": 0, "bond_len": 1.5, "angle_ref": 1}, "angle_ref"),
    ("angle-without-ref", {**_ROW, "bond_ref": 0, "bond_len": 1.5, "angle_deg": 90.0}, "angle_ref"),
    ("angle-without-bond", {**_ROW, "angle_ref": 1, "angle_deg": 90.0}, "bond_ref"),
    ("dihedral-without-angle", {**_ROW, "bond_ref": 0, "bond_len": 1.5, "dihedral_ref": 2, "dihedral_deg": 0.0}, "bond_ref"),
    ("dihedral-without-bond", {**_ROW, "dihedral_ref": 2, "dihedral_deg": 0.0}, "bond_ref"),
    ("refs-repeat", {**_FULL, "angle_ref": 0}, "bond_ref"),
    ("refs-all-equal", {**_FULL, "angle_ref": 0, "dihedral_ref": 0}, "bond_ref"),
    ("ref-is-atom-idx", {**_FULL, "bond_ref": 5}, "bond_ref"),
    ("dihedral-ref-is-atom-idx", {**_FULL, "dihedral_ref": 5}, "bond_ref"),
]


@pytest.mark.parametrize(("data", "field"), [(d, f) for _, d, f in _ROW_FAULTS], ids=[i for i, _, _ in _ROW_FAULTS])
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
    assert ZMatrixRow.model_validate(row) is row or ZMatrixRow.model_validate(row) == row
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
        [rows[0], rows[1], rows[2], ZMatrixRow(atom_idx=9, symbol="C", bond_ref=2, bond_len=1.5, angle_ref=1, angle_deg=100.0, dihedral_ref=0, dihedral_deg=0.0)],
    ):
        with pytest.raises(ChemKitError) as info:
            zmatrix_to_xyz(bad)
        assert _code(info) == ZM and "atom_idx" in info.value.payload.message


def test_cross_row_faults_reference_count_and_order():
    rows = _chain_rows(4)
    cases = [
        ([ZMatrixRow(atom_idx=0, symbol="C", bond_ref=1, bond_len=1.5), rows[1]], "row 0"),
        ([rows[0], ZMatrixRow(atom_idx=1, symbol="C")], "row 1"),
        ([rows[0], rows[1], ZMatrixRow(atom_idx=2, symbol="C", bond_ref=1, bond_len=1.5)], "row 2"),
        (
            [rows[0], rows[1], rows[2], ZMatrixRow(atom_idx=3, symbol="C", bond_ref=2, bond_len=1.5, angle_ref=1, angle_deg=100.0)],
            "row 3",
        ),
        (  # a reference to a later atom
            [rows[0], ZMatrixRow(atom_idx=1, symbol="C", bond_ref=2, bond_len=1.5), ZMatrixRow(atom_idx=2, symbol="C", bond_ref=0, bond_len=1.5, angle_ref=1, angle_deg=100.0)],
            "row 1",
        ),
        (  # a fourth reference cannot exist, but a row 4 with too few is a count fault
            [*rows, ZMatrixRow(atom_idx=4, symbol="C", bond_ref=3, bond_len=1.5, angle_ref=2, angle_deg=100.0)],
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
        ZMatrixRow(atom_idx=2, symbol="C", bond_ref=1, bond_len=1.7e308, angle_ref=0, angle_deg=180.0),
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
    wide = ChemicalAsset.from_symbols(["C", "C", "C"], [(1e308, 0, 0), (-1e308, 0, 0), (0, 1e308, 0)])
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
