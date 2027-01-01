"""The project's own analytic test geometries (v0.3.0 slice 02, mission R9 and R15).

Every structure here is built from formulas written in this module: zig-zag chains, puckered
rings solved from their edge lengths, diamond-lattice fragments, and hydrogens placed on local
bisector frames (C-H 1.09 angstrom). No coordinate comes from a database, a paper or another
project, and no random number generator is used.

``FIXTURES`` maps each name to a builder returning a :class:`Fixture`. Every fixture except the
linear and near-linear sets, ``ring_polygon`` and ``chain`` included, carries the deterministic
jitter of item 9: a golden-ratio sequence of at most 0.01 angstrom per coordinate component.
``ring_atoms`` lists the ring in ring order from atom 0; for the bicyclic ``norbornane`` and
``trans_decalin`` it is the ring system's carbons (norbornane in index order, decalin around the
periphery). The asset itself carries no bonds: ``bonds`` is the expected ``infer_bonds`` graph.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np

from eta_chemkit.core.asset import ChemicalAsset

__all__ = ["FIXTURES", "Fixture", "bond_targets", "chain", "jitter", "ring_polygon"]

CH = 1.09  # angstrom
CC = 1.54
TETRA_COS = -1.0 / 3.0  # the tetrahedral angle, 109.4712 degrees
TETRA_SIN = math.sqrt(1.0 - TETRA_COS**2)
HALF_TETRA = math.radians(109.4712206 / 2.0)


@dataclass(frozen=True)
class Fixture:
    """A named structure with its expected bond graph, ring and protected contacts."""

    name: str
    asset: ChemicalAsset
    bonds: frozenset[tuple[int, int]]
    ring_atoms: tuple[int, ...]
    protected: tuple[tuple[int, int], ...] = ()


_TARGETS: dict[str, dict[tuple[int, int], float]] = {}


def jitter(xyz: np.ndarray) -> np.ndarray:
    """Item 9: component ``m`` (flattened, 0-based) moves by ``0.01 * (2 * frac((m+1) phi) - 1)``."""
    m = np.arange(xyz.size, dtype=np.float64)
    t = (m + 1.0) * 0.6180339887498949
    shift = 0.01 * (2.0 * (t - np.floor(t)) - 1.0)
    return xyz + shift.reshape(xyz.shape)


def _unit(v: np.ndarray) -> np.ndarray:
    return v / np.linalg.norm(v)


class _Mol:
    """Atoms, bonds and the nominal length of each bond, built up before jitter."""

    def __init__(self) -> None:
        self.sym: list[str] = []
        self.xyz: list[np.ndarray] = []
        self.bonds: dict[tuple[int, int], float] = {}

    def add(self, symbol: str, xyz: Sequence[float]) -> int:
        self.sym.append(symbol)
        self.xyz.append(np.array(xyz, dtype=np.float64))
        return len(self.sym) - 1

    def bond(self, i: int, j: int, length: float) -> None:
        self.bonds[(min(i, j), max(i, j))] = length

    def nbrs(self, i: int) -> list[int]:
        return sorted(b if a == i else a for a, b in self.bonds if i in (a, b))

    def dirs(
        self,
        i: int,
        count: int,
        kind: str = "sp3",
        order: Sequence[int] | None = None,
        normal: Sequence[float] | None = None,
    ) -> list[np.ndarray]:
        """Unit directions for ``count`` new substituents on atom ``i`` from its present bonds."""
        nb = list(order) if order is not None else self.nbrs(i)
        e = [_unit(self.xyz[j] - self.xyz[i]) for j in nb]
        k = len(e)
        if kind == "sp3" and (k, count) == (1, 3):
            return self._methyl(i, nb[0], e[0])
        if kind == "sp3" and (k, count) == (2, 2):
            u = -_unit(e[0] + e[1])
            w = _unit(np.cross(e[0], e[1]))
            return [
                math.cos(HALF_TETRA) * u + s * math.sin(HALF_TETRA) * w
                for s in (1.0, -1.0)
            ]
        if kind == "sp3" and (k, count) == (3, 1):
            return [-_unit(e[0] + e[1] + e[2])]
        if kind == "sp2" and (k, count) == (2, 1):
            return [-_unit(e[0] + e[1])]
        if kind == "sp2" and (k, count) == (1, 2) and normal is not None:
            q = _unit(np.cross(np.array(normal, dtype=np.float64), e[0]))
            c, s = math.cos(math.radians(120.0)), math.sin(math.radians(120.0))
            return [c * e[0] + s * q, c * e[0] - s * q]
        raise ValueError(f"no hydrogen rule for {k} bonds, {count} new, {kind}")

    def _methyl(self, i: int, nb: int, e1: np.ndarray) -> list[np.ndarray]:
        """Three staggered substituents; the first lies anti to the neighbour's first other bond."""
        others = [j for j in self.nbrs(nb) if j != i]
        p = np.zeros(3)
        if others:
            v = _unit(self.xyz[others[0]] - self.xyz[nb])
            p = -(v - float(v @ e1) * e1)
        if np.linalg.norm(p) < 1e-6:
            ref = (
                np.array([1.0, 0.0, 0.0])
                if abs(e1[0]) < 0.9
                else np.array([0.0, 1.0, 0.0])
            )
            p = ref - float(ref @ e1) * e1
        p = _unit(p)
        q = np.cross(e1, p)
        out = []
        for deg in (0.0, 120.0, 240.0):
            phi = math.radians(deg)
            out.append(
                TETRA_COS * e1 + TETRA_SIN * (math.cos(phi) * p + math.sin(phi) * q)
            )
        return out

    def hydrogens(self, i: int, count: int, length: float = CH, **kw) -> list[int]:
        out = []
        for d in self.dirs(i, count, **kw):
            h = self.add("H", self.xyz[i] + length * d)
            self.bond(i, h, length)
            out.append(h)
        return out

    def array(self) -> np.ndarray:
        return np.array(self.xyz)


def _finish(
    name: str,
    mol: _Mol,
    ring: Sequence[int] = (),
    protected: Sequence[tuple[int, int]] = (),
    *,
    with_jitter: bool = True,
) -> Fixture:
    xyz = jitter(mol.array()) if with_jitter else mol.array()
    asset = ChemicalAsset.from_symbols(
        mol.sym, [tuple(float(c) for c in r) for r in xyz]
    )
    _TARGETS[name] = dict(mol.bonds)
    return Fixture(
        name=name,
        asset=asset,
        bonds=frozenset(mol.bonds),
        ring_atoms=tuple(ring),
        protected=tuple(protected),
    )


def bond_targets(name: str) -> dict[tuple[int, int], float]:
    """The nominal bond lengths (angstrom) of fixture ``name``, before jitter."""
    FIXTURES[name]()
    return dict(_TARGETS[name])


# ---- shared constructions ----------------------------------------------------------------


def _zigzag(n: int, length: float = CC, angle_deg: float = 112.0) -> np.ndarray:
    """An all-trans chain in the xz plane with the given bond angle."""
    half = math.radians(angle_deg / 2.0)
    return np.array(
        [
            [i * length * math.sin(half), 0.0, (i % 2) * length * math.cos(half)]
            for i in range(n)
        ]
    )


def _ring(lengths: Sequence[float], z: Sequence[float]) -> np.ndarray:
    """A closed ring of atoms on a circle, solved so edge ``i`` (atom ``i`` to ``i+1``) is exact.

    ``z`` is each atom's height. The in-plane chord is ``sqrt(length**2 - dz**2)`` and the circle's
    radius is found by bisection on the total subtended angle, which falls as the radius grows.
    """
    n = len(lengths)
    chords = [
        math.sqrt(lengths[i] ** 2 - (z[(i + 1) % n] - z[i]) ** 2) for i in range(n)
    ]

    def turn(radius: float) -> float:
        return sum(2.0 * math.asin(min(1.0, c / (2.0 * radius))) for c in chords)

    lo, hi = max(chords) / 2.0, 1e4
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if turn(mid) > 2.0 * math.pi:
            lo = mid
        else:
            hi = mid
    radius = 0.5 * (lo + hi)
    out, theta = [], 0.0
    for i in range(n):
        out.append([radius * math.cos(theta), radius * math.sin(theta), z[i]])
        theta += 2.0 * math.asin(min(1.0, chords[i] / (2.0 * radius)))
    return np.array(out)


def _ring_orders(n: int) -> list[list[int]]:
    """For each ring position its neighbours in ring order (previous, next)."""
    return [[(k - 1) % n, (k + 1) % n] for k in range(n)]


def _carbocycle(name: str, n: int, z: Sequence[float]) -> tuple[_Mol, list[int]]:
    mol = _Mol()
    for row in _ring([CC] * n, z):
        mol.add("C", row)
    for i in range(n):
        mol.bond(i, (i + 1) % n, CC)
    return mol, list(range(n))


def _fill_ring_hydrogens(
    mol: _Mol, ring: Sequence[int], skip: dict[int, int] | None = None
) -> None:
    """Two hydrogens per ring carbon (one where a substituent already took a direction)."""
    n = len(ring)
    for k, atom in enumerate(ring):
        order = [ring[(k - 1) % n], ring[(k + 1) % n]]
        dirs = mol.dirs(atom, 2, order=order)
        taken = (skip or {}).get(atom)
        for idx, d in enumerate(dirs):
            if taken is not None and idx == taken:
                continue
            h = mol.add("H", mol.xyz[atom] + CH * d)
            mol.bond(atom, h, CH)


# ---- the fixtures ------------------------------------------------------------------------


def _chain_with_hydrogens(name: str, n: int) -> Fixture:
    mol = _Mol()
    for row in _zigzag(n):
        mol.add("C", row)
    for i in range(n - 1):
        mol.bond(i, i + 1, CC)
    for i in range(n):
        mol.hydrogens(i, 3 if i in (0, n - 1) else 2)
    return _finish(name, mol)


def _n_hexane() -> Fixture:
    return _chain_with_hydrogens("n_hexane", 6)


def _dimethylbutane_22() -> Fixture:
    t = [
        _unit(np.array(v, dtype=np.float64))
        for v in ((1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1))
    ]
    mol = _Mol()
    methyls = [mol.add("C", CC * t[k]) for k in (1, 2, 3)]  # atoms 0, 1, 2
    quat = mol.add("C", (0.0, 0.0, 0.0))  # atom 3
    ch2 = mol.add("C", CC * t[0])  # atom 4
    away = t[1] - float(t[1] @ t[0]) * t[0]
    q = -_unit(away)
    sin112, cos112 = math.sin(math.radians(112.0)), math.cos(math.radians(112.0))
    tail = mol.add("C", mol.xyz[ch2] + CC * (cos112 * -t[0] + sin112 * q))  # atom 5
    for m in methyls:
        mol.bond(m, quat, CC)
    mol.bond(quat, ch2, CC)
    mol.bond(ch2, tail, CC)
    for atom in (*methyls, ch2, tail):
        mol.hydrogens(atom, 2 if atom == ch2 else 3)
    return _finish("dimethylbutane_22", mol)


def _cyclopentane() -> Fixture:
    z = [0.25 * math.cos(4.0 * math.pi * i / 5.0) for i in range(5)]
    mol, ring = _carbocycle("cyclopentane", 5, z)
    _fill_ring_hydrogens(mol, ring)
    return _finish("cyclopentane", mol, ring)


def _chair(n_sites: int = 6) -> list[float]:
    return [0.25 * (-1.0) ** i for i in range(n_sites)]


def _cyclohexane() -> Fixture:
    mol, ring = _carbocycle("cyclohexane", 6, _chair())
    _fill_ring_hydrogens(mol, ring)
    return _finish("cyclohexane", mol, ring)


def _crown_12_4() -> Fixture:
    n = 12
    kinds = ["O" if i % 3 == 2 else "C" for i in range(n)]
    lengths = [
        1.43 if "O" in (kinds[i], kinds[(i + 1) % n]) else 1.52 for i in range(n)
    ]
    mol = _Mol()
    for sym, row in zip(
        kinds, _ring(lengths, [0.3 * (-1.0) ** i for i in range(n)]), strict=True
    ):
        mol.add(sym, row)
    for i in range(n):
        mol.bond(i, (i + 1) % n, lengths[i])
    for k, atom in enumerate(range(n)):
        if kinds[atom] == "C":
            mol.hydrogens(atom, 2, order=[(k - 1) % n, (k + 1) % n])
    return _finish("crown_12_4", mol, range(n))


def _cyclooctadecane() -> Fixture:
    mol, ring = _carbocycle("cyclooctadecane", 18, _chair(18))
    _fill_ring_hydrogens(mol, ring)
    return _finish("cyclooctadecane", mol, ring)


# A literal permutation of 0..53 (cyclooctadecane has 18 C + 36 H): old index -> new index.
# Ring atoms 0, 1, 2, 3 land at 8, 14, 16, 2, four consecutive ring atoms far apart in the file.
_SCRAMBLE = (
    8, 14, 16, 2, 0, 41, 28, 15, 43, 30, 17, 4, 45, 32, 19, 6, 47, 34, 21, 49, 36, 23, 10, 51,
    38, 25, 12, 53, 40, 27, 1, 42, 29, 3, 44, 31, 18, 5, 46, 33, 20, 7, 48, 35, 22, 9, 50, 37,
    24, 11, 52, 39, 26, 13,
)  # fmt: skip


def _cyclooctadecane_scrambled() -> Fixture:
    base = _cyclooctadecane()
    n = base.asset.n_atoms
    assert sorted(_SCRAMBLE) == list(range(n))
    symbols = [""] * n
    coords: list[tuple[float, float, float]] = [(0.0, 0.0, 0.0)] * n
    for old, new in enumerate(_SCRAMBLE):
        symbols[new] = base.asset.symbols[old]
        coords[new] = base.asset.coords[old]
    name = "cyclooctadecane_scrambled"
    targets = {
        (min(_SCRAMBLE[a], _SCRAMBLE[b]), max(_SCRAMBLE[a], _SCRAMBLE[b])): length
        for (a, b), length in _TARGETS["cyclooctadecane"].items()
    }
    _TARGETS[name] = targets
    return Fixture(
        name=name,
        asset=ChemicalAsset.from_symbols(symbols, coords),
        bonds=frozenset(targets),
        ring_atoms=tuple(_SCRAMBLE[i] for i in base.ring_atoms),
    )


def _norbornane() -> Fixture:
    mol = _Mol()
    h7 = math.sqrt(CC**2 - 1.12**2)
    z2 = -math.sqrt(CC**2 - 0.34**2 - 1.2**2)
    for sym, row in (
        ("C", (-1.12, 0.0, 0.0)),  # C1 bridgehead
        ("C", (-0.78, 1.2, z2)),  # C2
        ("C", (0.78, 1.2, z2)),  # C3
        ("C", (1.12, 0.0, 0.0)),  # C4 bridgehead
        ("C", (0.78, -1.2, z2)),  # C5
        ("C", (-0.78, -1.2, z2)),  # C6
        ("C", (0.0, 0.0, h7)),  # C7 bridge
    ):
        mol.add(sym, row)
    for a, b, length in (
        (0, 1, CC), (1, 2, 1.56), (2, 3, CC), (3, 4, CC), (4, 5, 1.56), (5, 0, CC),
        (0, 6, CC), (3, 6, CC),
    ):  # fmt: skip
        mol.bond(a, b, length)
    for atom in range(7):
        mol.hydrogens(atom, 1 if atom in (0, 3) else 2)
    return _finish("norbornane", mol, range(7))


# trans-decalin: diamond-lattice sites in units of s = CC / sqrt(3). The periphery, from the
# first fusion carbon: C8a, C1-C4, C4a, C5-C8. Both ring bonds at each fusion carbon are
# equatorial to the other ring (dihedral C4-C4a-C8a-C8 = 180), which is the trans fusion.
_DECALIN_SITES = (
    (0, 2, 2), (1, 1, 1), (0, 0, 0), (-1, 1, -1), (-2, 2, 0),
    (-1, 3, 1), (-2, 4, 2), (-1, 5, 3), (0, 4, 4), (1, 3, 3),
)  # fmt: skip


def _trans_decalin() -> Fixture:
    mol = _Mol()
    s = CC / math.sqrt(3.0)
    for site in _DECALIN_SITES:
        mol.add("C", s * np.array(site, dtype=np.float64))
    for i in range(10):
        mol.bond(i, (i + 1) % 10, CC)
    mol.bond(0, 5, CC)  # the fusion bond
    for atom in range(10):
        mol.hydrogens(atom, 1 if atom in (0, 5) else 2)
    return _finish("trans_decalin", mol, range(10))


def _substituted_cyclohexane(name: str, subs: dict[int, tuple[str, float]]) -> Fixture:
    """A chair ring with one substituent (symbol, bond length) on the ring atoms in ``subs``."""
    mol, ring = _carbocycle(name, 6, _chair())
    n = 6
    taken: dict[int, int] = {}
    placed: list[tuple[int, int, str]] = []
    for atom, (sym, length) in subs.items():
        order = [ring[(atom - 1) % n], ring[(atom + 1) % n]]
        d = mol.dirs(atom, 2, order=order)[0]
        sub = mol.add(sym, mol.xyz[atom] + length * d)
        mol.bond(atom, sub, length)
        taken[atom] = 0
        placed.append((sub, atom, sym))
    _fill_ring_hydrogens(mol, ring, taken)
    for sub, _, sym in placed:
        if sym == "C":
            mol.hydrogens(sub, 3)
    return _finish(name, mol, ring)


def _dimethylcyclohexane_cis12() -> Fixture:
    return _substituted_cyclohexane(
        "dimethylcyclohexane_cis12", {0: ("C", CC), 1: ("C", CC)}
    )


def _fluoro_methyl_cyclohexane() -> Fixture:
    return _substituted_cyclohexane(
        "fluoro_methyl_cyclohexane", {2: ("F", 1.39), 4: ("C", CC)}
    )


def _nickelacyclopentane() -> Fixture:
    lengths = [1.95, CC, CC, CC, 1.95]  # Ni-C1, C1-C2, C2-C3, C3-C4, C4-Ni
    mol = _Mol()
    mol.add("Ni", (0.0, 0.0, 0.0))
    coords = _ring(lengths, [0.0, 0.2, -0.25, 0.25, -0.2])
    mol.xyz[0] = coords[0]
    for row in coords[1:]:
        mol.add("C", row)
    for i in range(5):
        mol.bond(i, (i + 1) % 5, lengths[i])
    e1, e2 = (_unit(mol.xyz[j] - mol.xyz[0]) for j in (1, 4))
    b, p = _unit(e1 + e2), _unit(e1 - e2)
    phosphines = []
    for sign in (1.0, -1.0):
        d = -math.cos(math.radians(45.0)) * b + sign * math.sin(math.radians(45.0)) * p
        phosphines.append(mol.add("P", mol.xyz[0] + 2.20 * d))
        mol.bond(0, phosphines[-1], 2.20)
    for k in range(1, 5):
        mol.hydrogens(k, 2, order=[k - 1, (k + 1) % 5])
    for ph in phosphines:
        mol.hydrogens(ph, 3, length=1.42)
    return _finish("nickelacyclopentane", mol, range(5))


def _ts_like_diels_alder() -> Fixture:
    mol = _Mol()
    c = math.cos(math.radians(124.0)) * 1.34
    s = math.sin(math.radians(124.0)) * 1.34
    dx = (0.73 - c) - 0.69  # butadiene terminal x minus ethylene carbon x
    z_eth = -math.sqrt(2.2**2 - dx**2)
    for row in (
        (-0.73 + c, s, 0.0),  # C0 terminal
        (-0.73, 0.0, 0.0),  # C1
        (0.73, 0.0, 0.0),  # C2
        (0.73 - c, s, 0.0),  # C3 terminal
        (0.69, s, z_eth),  # C4 ethylene, under C3
        (-0.69, s, z_eth),  # C5 ethylene, under C0
    ):
        mol.add("C", row)
    for a, b, length in ((0, 1, 1.34), (1, 2, 1.46), (2, 3, 1.34), (4, 5, 1.38)):
        mol.bond(a, b, length)
    normal = (0.0, 0.0, 1.0)
    for atom, count in ((0, 2), (1, 1), (2, 1), (3, 2), (4, 2), (5, 2)):
        mol.hydrogens(atom, count, kind="sp2", normal=normal)
    return _finish("ts_like_diels_alder", mol, range(6), protected=((3, 4), (0, 5)))


def _linear(
    name: str, symbols: Sequence[str], zs: Sequence[float], lengths: Sequence[float]
) -> _Mol:
    mol = _Mol()
    for sym, z in zip(symbols, zs, strict=True):
        mol.add(sym, (0.0, 0.0, z))
    for i, length in enumerate(lengths):
        mol.bond(i, i + 1, length)
    return mol


def _acetylene() -> Fixture:
    mol = _linear("acetylene", "HCCH", (0.0, 1.06, 2.26, 3.32), (1.06, 1.20, 1.06))
    return _finish("acetylene", mol, with_jitter=False)


def _co2() -> Fixture:
    mol = _linear("co2", "OCO", (0.0, 1.16, 2.32), (1.16, 1.16))
    return _finish("co2", mol, with_jitter=False)


def _diacetylene_methyl() -> Fixture:
    lengths = (1.06, 1.20, 1.37, 1.20, 1.46)
    zs = [0.0]
    for length in lengths:
        zs.append(zs[-1] + length)
    mol = _linear("diacetylene_methyl", "HCCCCC", zs, lengths)
    mol.hydrogens(5, 3)
    return _finish("diacetylene_methyl", mol, with_jitter=False)


def _near_linear(name: str, bend_deg: float) -> Fixture:
    """C0-C1-C2-C3 with each of the first three atoms bent ``bend_deg`` from linear, then C4.

    C1 sits at the origin and C2 on +z; C0 and C3 lie in the xz plane on opposite sides, so the
    bend at C1 (C0-C1-C2) and at C2 (C1-C2-C3) are each ``180 - bend_deg`` degrees. C4 is bonded to
    C3 at 112 degrees (C4-C3-C2) with the dihedral C1-C2-C3-C4 equal to +60 degrees (IUPAC).
    """
    x = math.radians(bend_deg)
    mol = _Mol()
    c1 = np.array([0.0, 0.0, 0.0])
    c2 = np.array([0.0, 0.0, CC])
    c0 = c1 + CC * np.array([-math.sin(x), 0.0, -math.cos(x)])
    c3 = c2 + CC * np.array([math.sin(x), 0.0, math.cos(x)])
    # C4: unit axis c2 -> c3, a plane normal from C1-C2-C3, and the in-plane perpendicular.
    axis = _unit(c3 - c2)
    normal = _unit(np.cross(c2 - c1, axis))
    perp = np.cross(normal, axis)
    theta, phi = math.radians(112.0), math.radians(60.0)
    c4 = c3 + CC * (
        -math.cos(theta) * axis
        + math.sin(theta) * (math.cos(phi) * perp + math.sin(phi) * normal)
    )
    for row in (c0, c1, c2, c3, c4):
        mol.add("C", row)
    for i in range(4):
        mol.bond(i, i + 1, CC)
    return _finish(name, mol, with_jitter=False)


FIXTURES: dict[str, Callable[[], Fixture]] = {
    "n_hexane": _n_hexane,
    "dimethylbutane_22": _dimethylbutane_22,
    "cyclopentane": _cyclopentane,
    "cyclohexane": _cyclohexane,
    "crown_12_4": _crown_12_4,
    "cyclooctadecane": _cyclooctadecane,
    "cyclooctadecane_scrambled": _cyclooctadecane_scrambled,
    "norbornane": _norbornane,
    "trans_decalin": _trans_decalin,
    "dimethylcyclohexane_cis12": _dimethylcyclohexane_cis12,
    "fluoro_methyl_cyclohexane": _fluoro_methyl_cyclohexane,
    "nickelacyclopentane": _nickelacyclopentane,
    "ts_like_diels_alder": _ts_like_diels_alder,
    "acetylene": _acetylene,
    "co2": _co2,
    "diacetylene_methyl": _diacetylene_methyl,
    "near_linear_0p3": lambda: _near_linear("near_linear_0p3", 0.3),
    "near_linear_0p8": lambda: _near_linear("near_linear_0p8", 0.8),
    "near_linear_0p01": lambda: _near_linear("near_linear_0p01", 0.01),
}


def ring_polygon(n: int, symbol: str = "C", with_jitter: bool = True) -> Fixture:
    """A planar regular ``n``-gon of ``symbol`` atoms (heavy atoms only), ring order ``0..n-1``.

    ``with_jitter=False`` leaves the ring exactly planar (mission R20), for the large-n dihedral check.
    """
    if n < 3:
        raise ValueError("a ring needs at least 3 atoms")
    radius = CC / (2.0 * math.sin(math.pi / n))
    mol = _Mol()
    for k in range(n):
        angle = 2.0 * math.pi * k / n
        mol.add(symbol, (radius * math.cos(angle), radius * math.sin(angle), 0.0))
    for k in range(n):
        mol.bond(k, (k + 1) % n, CC)
    return _finish(f"ring_polygon_{n}_{symbol}", mol, range(n), with_jitter=with_jitter)


def chain(n: int, symbol: str = "C") -> Fixture:
    """An all-trans zig-zag chain of ``n`` ``symbol`` atoms (heavy atoms only)."""
    if n < 1:
        raise ValueError("a chain needs at least 1 atom")
    mol = _Mol()
    for row in _zigzag(n):
        mol.add(symbol, row)
    for k in range(n - 1):
        mol.bond(k, k + 1, CC)
    return _finish(f"chain_{n}_{symbol}", mol)
