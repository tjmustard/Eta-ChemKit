---
id: OPR.0.3.0.3
slice: 03-graph-and-cut-selection
mission: release-0.3.0
status: active
stage: wip
verified: "2026-12-30 against scaffold (hyper_scope slice create)"
created: "2026-12-30"
intent: "Build the private geom/_graph.py (graph construction, iterative bridges and blocks, metal set, minimal stereocentre, shared cut ranking, select_ring_cut_bond, the builders' forest cut and the scans' minimal cut loop) so that no protected bond is ever cut."
depends_on: [OPR.0.3.0.1, OPR.0.3.0.2]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: graph
parent: geom
hacf_touches: [src/eta_chemkit/geom/_graph.py, tests/test_geom_graph.py]
hacf_oracle: [[uv, run, pytest, tests/test_geom_graph.py, "-q"]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Bond graph, ring blocks, cut ranking and the ring-cut selector

## Intent

Build the private `geom/_graph.py`: bond-graph construction and normalisation, iterative bridges and blocks, graph distance, the metal set, the minimal stereocentre, the shared cut ranking, the public `select_ring_cut_bond`, the builders' forest cut and the scans' cut loop, so that no protected bond is ever cut and fused rings get only the cuts they need.

## Covers

US6

## 1. The Confidence Mandate

**Score: 9/10.** Every rule is fixed below from mission D-5, D-6 and R2, R3, R5-R7, R10, R12, R13, R17, with pinned picks. The graph algorithms are textbook (iterative DFS for bridges and biconnected components, BFS); the only judgement left to the builder is choosing and pinning the 12-crown-4, nickelacyclopentane, norbornane and decalin results, each checked against the stated key by the test.

## Mini-requirements

Private API (exact names; slice 04 calls them). Indices 0-based; an edge is a sorted pair `(i, j)`, `i < j`.

```python
METAL_Z: frozenset[int]
@dataclass(frozen=True)
class BondGraph:
    n: int
    edges: frozenset[tuple[int, int]]        # G: covalent ∪ protected
    protected: frozenset[tuple[int, int]]
    supplied: bool                            # True when from `bonds` or `asset.bonds`
    isolated: tuple[int, ...]                 # degree-0 atoms when supplied and n >= 2, else ()
def normalise_pairs(pairs, n: int, *, name: str) -> tuple[tuple[int, int], ...]
def build_graph(asset, bonds=None, protected_bonds=()) -> BondGraph
def bridges(n: int, edges) -> frozenset[tuple[int, int]]
def blocks(n: int, edges) -> tuple[frozenset[tuple[int, int]], ...]   # every biconnected component, bridges included as one-edge blocks
def hop_distance(n: int, edges, sources) -> list[int]                  # multi-source BFS; unreachable = n
def stereocentres(graph: BondGraph, atomic_numbers) -> frozenset[int]
def select_ring_cut_bond(asset, target_atoms, protected_bonds=(), *, bonds=None, pivot=None) -> Bond
def forest_cut(graph: BondGraph, roots: Sequence[int]) -> tuple[tuple[tuple[int, int], int], ...]   # (edge, tier) in cutting order
@dataclass(frozen=True)
class ScanSides:
    cuts: tuple[tuple[tuple[int, int], int], ...]   # (edge, tier), sorted by edge
    side_a: frozenset[int]; side_b: frozenset[int]; fixed: frozenset[int]
def scan_sides(graph: BondGraph, kind: Literal["bond", "angle", "dihedral"], atoms: Sequence[int]) -> ScanSides
```

1. **Normalisation** (mission R17): each item of `pairs` is a `Bond` or a length-2 sequence of `int` (not `bool`, numpy integers allowed); it becomes `(min, max)`. `i == j` or a malformed item → `INVALID_BOND`; an index outside `0..n−1` → `INVALID_ATOM_INDEX`; `Bond.order` is ignored; duplicates collapse.
2. **G** (`build_graph`, mission R6, R17): covalent edges = `normalise_pairs(bonds)` if `bonds is not None`, else `asset.bonds` if not empty, else `infer_bonds(asset)` (its `MISSING_ELEMENT_DATA` passes through). An explicitly empty `bonds` (`len(bonds) == 0`) raises `INVALID_GEOMETRY_INPUT` with `suggested_fix` "pass None to use asset.bonds or inference". `edges` = covalent ∪ protected; a protected pair already covalent is one edge, protected. `supplied` and `isolated` as in the dataclass comment.
3. **Bridges, blocks, distances** (mission R10): iterative only (an explicit stack; no recursion anywhere in the module). A ring bond is an edge that is not a bridge; a ring block is a block with at least two edges.
4. **Metal set** (D-6), pinned literally in a test: groups 1-2 except H (Li 3, Be 4, Na 11, Mg 12, K 19, Ca 20, Rb 37, Sr 38, Cs 55, Ba 56, Fr 87, Ra 88); Z 21-30, 39-48, 72-80, 104-112; Z 57-71, 89-103; and Al 13, Ga 31, In 49, Sn 50, Tl 81, Pb 82, Bi 83, Po 84, Nh 113, Fl 114, Mc 115, Lv 116. Metalloids B, Si, Ge, As, Sb, Te are not metals.
5. **Stereocentre** (D-7 as amended by mission R7): computed on the covalent graph (G minus protected edges). Seed colour = rank of the atom's atomic number among the distinct atomic numbers present; each round, signature = `(colour, tuple(sorted(neighbour colours)))`, new colour = rank of the signature among the sorted distinct signatures; stop when the number of colours does not grow (at most `n` rounds). A stereocentre is a non-metal with exactly four covalent neighbours whose final colours are pairwise distinct. Docstring: a cut preference only; 1-WL can miss real centres (equal colours need not mean equivalent neighbours); no CIP, pseudo-asymmetry, cis/trans, E/Z or 3-coordinate N/P/S.
6. **Ranking key** (mission R12), smallest first, used by items 7-9: `(touches_target, tier, −distance, i, j)`. `touches_target` = 1 if `i` or `j` is a target atom; `tier` = `2·(i or j is a metal) + (i or j is a stereocentre)` (0 none, 1 stereocentre, 2 metal, 3 both); `distance` = `min(hop[i], hop[j])` where `hop` is `hop_distance` from the target atoms over G plus the virtual pivot edge, when there is one.
7. **`select_ring_cut_bond`** (US6): validates in the fault order asset, `target_atoms` (index rule of v0.2.0, distinct, non-empty), `protected_bonds` and `bonds` (items 1-2), `pivot` (a pair, normalised like item 1). Candidates: with `pivot`, the first cut item 9's loop would make for ends = the pivot's atoms, with the pivot edge removed (added virtually first if absent); without, the edges of every ring block holding at least two target atoms. Excluded: protected edges, and edges joining two atoms adjacent in `target_atoms`. Returns `Bond(i, j)` of the best candidate by item 6. Errors (both `NO_CUTTABLE_BOND`, texts pinned): no ring block holds the targets / the pivot ends are not on a ring → `expected_range="target atoms on a ring"`, `suggested_fix` "no cut is needed"; candidates exist but all are excluded → `suggested_fix` naming the protected and excluded bonds.
8. **`forest_cut`** (mission R2): on a working copy of G, while some edge is not a bridge: candidates = non-bridge edges that are not protected and do not join two atoms adjacent in `roots`; none → `NO_CUTTABLE_BOND` naming the protected/excluded edges of the remaining cycle; else cut the best by item 6 (targets = `roots`), recompute bridges; at most `|E|` rounds. The result is the cut edges with their tiers in cutting order; G minus those edges is a forest that contains every protected edge.
9. **`scan_sides`** (mission R3): ends and pivot: `bond (i,j)` → ends `i, j`, remove edge `i-j`; `angle (i,j,k)` → ends `i, k`, remove vertex `j` (all its edges); `dihedral (i,j,k,l)` → ends `j, k`, remove edge `j-k`. A pivot edge not in G counts only for distances. Loop on the current graph `H`: if the ends are disconnected, stop; recompute the blocks of `H` and the block-cut-tree path between the ends; candidates = edges of the blocks on that path that are not protected, not already cut, and do not join two atoms adjacent in `atoms`; none → `NO_CUTTABLE_BOND`; cut the best by item 6 (targets = `atoms`); at most `|E(G)|` rounds. **Minimality pass:** for each cut in reverse cutting order, restore it if the ends stay disconnected without it. `side_a` = component of the first end, `side_b` = of the second, `fixed` = everything else (an angle scan's `j` and atoms reachable only through it are fixed). **Side check** → `INVALID_SCAN_DEFINITION` naming the misplaced atom: bond needs `i ∈ A, j ∈ B`; angle `i ∈ A, k ∈ B`; dihedral `i, j ∈ A` and `k, l ∈ B`.
10. **Tests** in `tests/test_geom_graph.py` (`pytestmark = pytest.mark.filterwarnings("error")`), using `tests/_geometry_builders.py`:
    - Normalisation and `build_graph`: `(5, 2)` and `Bond(2, 5)` are one edge; `(3, 3)`, `(1,)`, `(True, 2)` → `INVALID_BOND`; `(0, 99)` → `INVALID_ATOM_INDEX`; `bonds=()` → `INVALID_GEOMETRY_INPUT`; `isolated` reported for a supplied graph missing an atom's bonds, empty for an inferred graph.
    - Bridges and blocks on hand graphs (two rings joined by a bridge; two rings sharing one atom; a theta graph), pinned exactly.
    - Large n: `ring_polygon(5000)` and `chain(5000)` through `bonds=`: `bridges`, `blocks`, `select_ring_cut_bond`, `forest_cut` and `scan_sides` run without `RecursionError`; times printed for the proof.
    - Metal set pinned (item 4). Stereocentres: CHFClBr and butan-2-ol C2 (graph-only assets through `bonds=`) flagged; `dimethylcyclohexane_cis12` flags ring atoms 0 and 1 (its two substituted carbons); `fluoro_methyl_cyclohexane` flags exactly ring atoms 2 and 4 among ring atoms; `norbornane` bridgeheads and `dimethylbutane_22`'s quaternary carbon not flagged; a graph-only case shows a protected edge does not create a stereocentre.
    - `select_ring_cut_bond`: `cyclohexane` targets `(0,1,2,3)` → `(4,5)`, with and without `pivot=(1,2)`; `fluoro_methyl_cyclohexane` `(0,1,2,3)` → `(4,5)` (tier 1); `crown_12_4` targets = its first four ring atoms, pick pinned literally; `nickelacyclopentane` targets `(2,3)` → `(0,1)` (every candidate not touching a target has the Ni end, so tier 2, and the tie at equal distance goes to the smaller pair); a graph-only tier-3 case; targets in no ring and an all-protected ring each raise `NO_CUTTABLE_BOND` with their pinned texts.
    - **Protected property:** for every fixture with `ring_atoms`, for each ring bond in turn as `protected_bonds`, with targets = the first four ring atoms: `select_ring_cut_bond`, `forest_cut` (roots = those atoms) and `scan_sides` (dihedral on them) never return or cut the protected bond (or raise `NO_CUTTABLE_BOND`). Same on `ts_like_diels_alder` with its two protected pairs, including `scan_sides("bond", one protected pair)`: no protected edge cut, the other protected pair kept.
    - `forest_cut`: `cyclohexane` roots `(0,1,2,3)` → `[(4,5)]`; `norbornane` two cuts pinned; an all-protected triangle → `NO_CUTTABLE_BOND`.
    - `scan_sides`: `norbornane` dihedral needing two cuts, pinned; `trans_decalin` with the dihedral pivot in ring A: every cut is a ring-A bond and the cut set equals a pinned set; for every scan in these tests, no cut has both ends on one side (minimality); `cyclohexane` angle `(0,1,2)`: one cut, `1` fixed; `n_hexane` dihedral: no cuts; a dihedral whose `i` is bonded to `k`, not `j` → `INVALID_SCAN_DEFINITION`.

## 3. Implementation Plan (Task List)

- [x] Write `src/eta_chemkit/geom/_graph.py` with the API above (no recursion).
- [x] Write `tests/test_geom_graph.py` per item 10.
- [x] Record the ledger node `graph` (Atomic, `--parent geom`) with edges `graph → mapping, asset, errors` and its `files`; run `hypergraph_updater.py`.
- [x] Run the oracle and the whole suite through the host lane; write the proof with the large-n times.

## 4. The Negative Space (Constraints)

- **DO NOT** return or cut a protected edge anywhere in this module.
- **DO NOT** use recursion, networkx, SciPy, RDKit or any new dependency.
- **DO NOT** make metal or stereocentre ends absolute exclusions; they are tiers only (P-1 "A").
- **DO NOT** export anything from `eta_chemkit.geom` in this slice (slice 04 exports `select_ring_cut_bond`).
- **DO NOT** mutate an input; **DO NOT** touch `pyproject.toml`, `uv.lock`, `docs/handoff/`, `tests/fixtures/` or `tests/candidate_outputs/`; do not push.
- **DO NOT** run tests outside the host heavy-job lane.

## Proof contract

- [ ] `uv run pytest tests/test_geom_graph.py -q` and `uv run pytest -q` exit 0 through the host lane; counts recorded.
- [ ] The protected property holds with zero violations over every ring fixture and the TS-like fixture, for the selector, `forest_cut` and `scan_sides`.
- [ ] The pinned picks (cyclohexane, fluoro-methyl-cyclohexane, 12-crown-4, nickelacyclopentane) and cut sets (norbornane, trans-decalin) hold, and minimality holds on every scan tested.
- [ ] Tiers 0-3 are each hit by a test; both `NO_CUTTABLE_BOND` texts and `INVALID_SCAN_DEFINITION` are pinned.
- [ ] The 5,000-atom ring and chain run; times recorded.
- [ ] `hyper_ledger.py show` lists `graph`.

## Source material

- `missions/release-0.3.0/SPEC.md` §5.1 D-5, D-6 (in the draft, restated here), R2, R3, R5-R7, R10, R12, R13, R17; US6.
- `src/eta_chemkit/geom/mapping.py` (`infer_bonds`), `geom/_checks.py` (index rule), `core/asset.py` (`Bond`).
- `tests/_geometry_builders.py` (slice 02).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.3.0.1 (codes), OPR.0.3.0.2 (fixture builders).
