"""OPR.0.4.0.7: stereo inversion in ``diff_topology`` (mission release-0.4.0, R3, R16, US13)."""

from __future__ import annotations

import time

import _validator_fixtures as fx
import pytest

import eta_chemkit.validators.topology_diff as td
from eta_chemkit.core.errors import ChemKitError
from eta_chemkit.validators import diff_topology


def _codes(result):
    return [p.error_code for p in result.issues]


def _v(asset, centre, neighbours):
    return td._signed_volume(asset.coords, centre, neighbours)


# ---- the volume -------------------------------------------------------------------------------


def test_volume_of_an_ideal_tetrahedron_is_about_0_77_and_the_threshold_is_0_2():
    r = fx.chfclbr()
    assert abs(_v(r, 0, [1, 2, 3])) == pytest.approx(4.0 / (3.0 * 3.0**0.5), abs=1e-9)
    assert abs(_v(r, 0, [1, 2, 3])) == pytest.approx(0.77, abs=0.01)
    assert td._STEREO_MIN_VOLUME == 0.2
    # the mirror image has the opposite sign, the flattened centre is far below the threshold
    assert _v(fx.mirrored(r), 0, [1, 2, 3]) == pytest.approx(-_v(r, 0, [1, 2, 3]))
    assert abs(_v(fx.flattened_chfclbr(), 0, [1, 2, 3])) < 0.2


# ---- enantiomers (US13) -----------------------------------------------------------------------


def test_enantiomers_are_chemically_changed_with_one_stereo_inverted_on_the_centre():
    r_, s_ = fx.chfclbr(), fx.mirrored(fx.chfclbr())
    r = diff_topology(r_, s_)
    assert (r.tier, r.severity, r.permutation_map) == (
        "CHEMICALLY_CHANGED",
        "ERROR",
        None,
    )
    assert _codes(r) == ["STEREO_INVERTED"]
    assert r.issues[0].offending_atom_indices == (0,) and r.offending_atom_indices == (
        0,
    )
    assert r.stereo_unjudged == () and r.graph_compared is True
    assert r.broken_bonds == r.formed_bonds == ()


def test_an_unchanged_chiral_molecule_is_identical_indexed():
    r = diff_topology(fx.chfclbr(), fx.chfclbr())
    assert (r.tier, r.issues, r.stereo_unjudged) == ("IDENTICAL_INDEXED", (), ())


def test_a_pure_reorder_of_a_chiral_molecule_keeps_equivalent_relabeled():
    base = fx.chfclbr()
    for k in range(4):
        order = fx.relabel_order(5, k)
        after = fx.reordered(base, order)
        r = diff_topology(base, after)
        if tuple(after.atomic_numbers) == tuple(base.atomic_numbers):
            assert r.tier == "IDENTICAL_INDEXED"
            continue
        assert (r.tier, _codes(r)) == ("EQUIVALENT_RELABELED", ["ATOMS_RELABELED"]), k
        assert r.permutation_map is not None and "STEREO_INVERTED" not in _codes(r)
    # the same reorder of the mirror image against the original is still an inversion
    order = fx.relabel_order(5, 0)
    r = diff_topology(base, fx.reordered(fx.mirrored(base), order))
    assert r.tier == "CHEMICALLY_CHANGED" and "STEREO_INVERTED" in _codes(r)
    assert r.permutation_map is None and r.offending_atom_indices == (0,)


# ---- meso and C2: stereo is judged up to an unpinned automorphism (R3 (a)-(d)) ----------------


def test_the_meso_construction_under_its_mirror_relabel_is_identical_indexed():
    meso = fx.meso_dichlorodifluoroethane()
    # the construction is really meso: its two centres have opposite volumes
    assert _v(meso, 0, [1, 2, 4]) == pytest.approx(-_v(meso, 1, [0, 3, 5]))
    assert diff_topology(meso, meso).tier == "IDENTICAL_INDEXED"
    after = fx.reordered(meso, fx.MESO_MIRROR)
    assert tuple(after.atomic_numbers) == tuple(meso.atomic_numbers)
    r = diff_topology(meso, after)
    assert (r.tier, r.severity, r.issues, r.permutation_map) == (
        "IDENTICAL_INDEXED",
        "INFO",
        (),
        None,
    )
    assert r.offending_atom_indices == () and r.stereo_unjudged == ()


def test_the_meso_construction_under_mirror_plus_reorder_is_equivalent_relabeled():
    meso = fx.meso_dichlorodifluoroethane()
    mirror = fx.reordered(meso, fx.MESO_MIRROR)
    seen = 0
    for k in range(6):
        order = fx.relabel_order(8, k)
        after = fx.reordered(mirror, order)
        if tuple(after.atomic_numbers) == tuple(meso.atomic_numbers):
            continue
        seen += 1
        r = diff_topology(meso, after)
        assert r.tier == "EQUIVALENT_RELABELED", (k, r.tier, _codes(r))
        assert "STEREO_INVERTED" not in _codes(r) and r.permutation_map is not None
    assert seen >= 2


def test_a_real_inversion_of_one_meso_centre_is_still_found():
    """Reflecting the substituents of one carbon gives the (R,R) diastereomer: no automorphism repairs it."""
    meso = fx.meso_dichlorodifluoroethane()
    coords = [tuple(c) for c in meso.coords]
    for a in (
        3,
        5,
        7,
    ):  # the substituents of C 1, reflected through y = 0 (C 1 lies on it)
        x, y, z = coords[a]
        coords[a] = (x, -y, z)
    other = fx.to_asset(
        fx._mapping(list(meso.symbols), list(meso.atomic_numbers), coords)
    )
    r = diff_topology(meso, other)
    assert r.tier == "CHEMICALLY_CHANGED" and _codes(r) == ["STEREO_INVERTED"]
    assert r.permutation_map is None and r.offending_atom_indices == (1,)


# ---- flat centres -----------------------------------------------------------------------------


def test_a_flattened_centre_is_unjudged_and_not_inverted():
    flat = fx.flattened_chfclbr()
    r = diff_topology(flat, flat)
    assert (r.tier, r.stereo_unjudged, r.issues) == ("IDENTICAL_INDEXED", (0,), ())
    r = diff_topology(flat, fx.mirrored(flat))
    assert (
        r.tier == "IDENTICAL_INDEXED" and r.stereo_unjudged == (0,) and r.issues == ()
    )


# ---- the hook's contract ----------------------------------------------------------------------


def test_the_search_limit_propagates_from_the_sigma_search(monkeypatch):
    meso = fx.meso_dichlorodifluoroethane()
    after = fx.reordered(meso, fx.MESO_MIRROR)
    with pytest.raises(ChemKitError) as info:
        diff_topology(meso, after, search_budget=1)
    assert info.value.payload.error_code == "TOPOLOGY_SEARCH_LIMIT"


def test_the_hook_is_empty_without_atoms_and_sees_no_centres_in_ethane():
    assert td._stereo_findings(None, None, None, {}, None) == ((), ())
    r = diff_topology(fx.ethane_geometry(), fx.ethane_methyl_exchange())
    assert r.stereo_unjudged == () and r.tier == "EQUIVALENT_RELABELED"


# ---- timing (informational) --------------------------------------------------------------------


def test_timing_1000_atom_relabel_and_c60_identity_with_stereo_on():
    alkane = fx.alkane(333)
    after = fx.relabel(alkane, 1)
    t0 = time.perf_counter()
    r = diff_topology(alkane, after, bonds="asset")
    wall = time.perf_counter() - t0
    print(f"1,001-atom relabel with stereo on: {wall:.3f} s ({r.tier})")
    assert r.tier == "EQUIVALENT_RELABELED" and wall < 10.0
    c60 = fx.c60()
    t0 = time.perf_counter()
    r = diff_topology(c60, c60, bonds="asset")
    wall = time.perf_counter() - t0
    print(f"C60 identity diff with stereo on: {wall:.3f} s ({r.tier})")
    assert r.tier == "IDENTICAL_INDEXED" and wall < 10.0
