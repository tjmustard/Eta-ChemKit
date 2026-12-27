---
id: OPR.0.1.0
mission: release-0.1.0
stage: wip
verified: "2026-12-27 against scaffold (hyper_scope mission create)"
created: "2026-12-27"
intent: "Scaffold the eta_chemkit package (MIT, hatchling, pydantic and numpy only) with an immutable ChemicalAsset, a reversible IndexPermutation, deterministic XYZ I/O and a machine-actionable ChemKitError taxonomy."
depends_on: []
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: compiled
node_id: null
lore_refs: []
hacf_source: {draft: spec/active/Draft_PRD.md}
---

# SuperPRD: v0.1.0 Core Foundation & Canonical Data Schema

## Intent

Scaffold the `eta_chemkit` package (MIT, hatchling, `pydantic` and `numpy` only) with an immutable, value-like `ChemicalAsset`, a reversible `IndexPermutation`, deterministic XYZ I/O and a machine-actionable `ChemKitError` taxonomy, as the base every later ChemKit milestone and both downstream Eta repos build on.

## 1. Introduction & Goals

**Problem.** Eta-RxnCat and Eta-TSOpt each keep their own molecule containers (`Molecule(symbols, coordinates, charge, spin_multiplicity)` in both, plus Eta-RxnCat's `casestudy.models.read_xyz` and Eta-TSOpt's `library.miner.read_xyz_triplets`). Each later ChemKit milestone (geometry v0.2.0, Z-matrix and ring scans v0.3.0, validators v0.4.0, runners v0.5.0) needs one canonical structure, one way to reorder atoms and undo it, one XYZ reader and writer, and one error shape an agent can act on. None of that exists yet: the repository holds only the HACF toolchain and TJ's handoff (base `e372b06`).

**Solution overview.** Create the `eta_chemkit` package in its own clean room:
- `ChemicalAsset`: a frozen Pydantic v2 model that cannot hold an invalid structure through any validating path, and behaves as a value (equal, hashable, picklable, deep-copyable).
- `IndexPermutation`: a bijective atom reordering whose `invert(apply(x)) == x` holds bitwise.
- `io_xyz`: single-frame and multi-frame XYZ reading, and deterministic writing whose output always reads back.
- `ChemKitError` and `ErrorPayload`: one structured, picklable error carrying a registered `error_code`.
- A licence gate over the locked and installed environment, and a minimal README for the first public push.

**Audience.**
- Later ChemKit milestones, which build on these types.
- Agents writing CodeMode scripts against the SDK (they reach for `pickle`, `copy.deepcopy`, `hash`, `model_copy` by habit; all must be safe).
- Eta-RxnCat and Eta-TSOpt at v0.9.1 and v0.9.2. ChemKit writes one migration note per project and never writes in those repos (TJ, Q1 "A").

**Inputs (read-only):** `docs/handoff/v0.1.0.md` (the milestone), `docs/handoff/Eta-ChemKit_Master_Handoff.md` (constraints, tree, roadmap), `docs/Living_Master_Plan.md` (the working plan). TJ's decisions: Q1 "A", Q2 "A", Q3 "A" (operator row `qitem-20261227200014-f95ed6643e59dfc7`).

## 2. Confidence Mandate

**Score: 9/10.** The milestone fixes fields, methods and acceptance criteria. The red team's 22 findings (RT-01..RT-22) each have a recorded resolution in §5.1 (R1..R19); the seven HIGH findings change the contracts in §5.4 and §5.5 and are built in the slices, not left to the builder. One item remains with the person and caps nothing in planning, but gates the build:

- **OPEN-1 (pending TJ, row `qitem-20261227195737-cf84f1c376b28b70`; not asked again).** `pydantic>=2` requires `typing-extensions` (PSF-2.0), outside the project's list (MIT, Apache-2.0, BSD-2/3-Clause; Master Handoff §2 rule 2). numpy's declared licence expression may also name identifiers outside that list (RT-12). **OPEN-1 blocks the whole build, not one slice (RT-13):** every slice imports pydantic or numpy and needs the environment slice 01 creates. Slice 01 states the verdict as an explicit precondition; slices 02-05 depend on slice 01. Planning is complete without it.
- **OPEN-2 (for v0.2.0).** Element masses and covalent/vdW radii need a data source whose licence is TJ's decision. v0.1.0 ships symbols and atomic numbers only, which are facts.

Points marked **(verify at build)** rest on library behaviour nobody has run yet (no environment exists). Each has a pinned test, and a failure of one is a stop-and-report, not a silent workaround.

**No novel outputs.** Every v0.1.0 output is deterministic and unit-testable. Nothing goes to `tests/candidate_outputs/`.

## 3. Scope

### In scope
- `LICENSE` (MIT, "Copyright (c) 2026 Thomas J. L. Mustard Ph.D.").
- `README.md`, minimal (the lead's decision on RT-17): what the package is, install, licence, status "pre-1.0". The scribe's docs pass may extend it later.
- `pyproject.toml`: hatchling backend (`hatchling>=1.27`, verify the floor at build); project name `eta-chemkit`; import package `eta_chemkit` under `src/`; dynamic version read from `src/eta_chemkit/__init__.py`; `license = "MIT"`; `license-files = ["LICENSE"]`; `requires-python = ">=3.12"`; dependencies `pydantic>=2.6`, `numpy>=1.26` (floors verified by a lowest-direct run, R13); extras `[cli]`, `[oin]`, `[rdkit]` declared empty; a `dev` dependency group with `pytest`; the licence-gate configuration table; `uv.lock` committed.
- `src/eta_chemkit/__init__.py` (`__version__`, public exports) and `src/eta_chemkit/core/__init__.py`.
- `src/eta_chemkit/core/frozen.py` (the read-only mapping and the validating frozen base model), `errors.py`, `elements.py`, `asset.py`, `permutations.py`, `io_xyz.py`.
- `tests/test_core_asset.py`, the milestone's acceptance suite, covering every US3-US13 criterion; `tests/test_licence_gate.py`.
- `tools/licence_gate.py`, adapted from Eta-RxnCat with attribution.

### Out of scope (v0.1.0)
- `SystemState` (no milestone up to v0.5.0 defines its fields; it waits for the milestone that needs it).
- Element masses and radii (OPEN-2); isotopes (`D`, `T`); dummy or ghost atoms (`X`, `Bq`; risk R-4).
- Charge/multiplicity parity and any physical sanity check (v0.4.0's validator).
- Bond inference (v0.2.0); extended XYZ; SDF, MOL2 and other bond-carrying formats. The lossless format in v0.1.0 is Pydantic's JSON (`model_dump_json` / `model_validate_json`) of `ChemicalAsset`.
- A JSON form of `IndexPermutation` (pickle, deep copy and hash are in contract; JSON is not).
- `write_xyz_trajectory` and a streaming `iter_xyz_trajectory` (the escape hatch for large trajectories, a later milestone).
- `skills/`, the CLI, adapters, runners and CI (v0.7.0, v0.6.0, v0.5.0, v0.9.0).
- The privacy scan: it is the pre-push gate's job, not a slice's.
- Any write in Eta-RxnCat, Eta-TSOpt or OIN-SMILES; any read of OIN-SMILES.

## 4. User Stories (Atomic)

- **US1 (P0).** As the maintainer, I want an MIT-licensed, hatchling-built package that installs with only permissive core dependencies, so that every Eta repo can depend on it. *Acceptance:* `uv sync` then `uv build` succeed from a clean clone on Linux; the wheel holds `eta_chemkit/` and `LICENSE`; `pyproject.toml` names no ASE and no copyleft package; the wheel `METADATA` lists `Provides-Extra: cli`, `oin` and `rdkit`; `eta_chemkit.__version__ == importlib.metadata.version("eta-chemkit") == "0.1.0"`; `README.md` exists with the four required parts.
- **US2 (P0).** As the release gate, I want an exact licence gate over the locked and installed environment, so that "zero copyleft in `uv pip list`" is checked by a tool and not by reading. *Acceptance:* `uv run python -I tools/licence_gate.py` exits 0 on the locked environment. It exits 1, naming the package, when an installed distribution's licence resolves outside the allow-list (synthetic tests: an LGPL `License-Expression`, an `UNKNOWN` field, the substring trap "PERMITTED", `A OR B` passing when either side is allowed, `A AND B` failing unless both are). `ase` under any licence fails. A `uv.lock` package that is neither installed nor recorded in the gate's lock-only table fails.
- **US3 (P0).** As an SDK user, I want `ChemicalAsset` to reject any structure that is not internally consistent, with a deterministic error code. *Acceptance:* construction raises `ChemKitError` with the §5.4 code for each of: `nan`, `+inf`, `-inf` in any coordinate; unequal lengths of `symbols`, `atomic_numbers`, `coords`, `atom_map_ids`; zero atoms; `multiplicity < 1`; an unknown symbol, a non-canonical case (`"CL"`), a `Z` outside 1-118; a symbol disagreeing with its `Z`; a bond with `i >= j`, `i < 0`, `j >= n`, a duplicate pair, a non-finite or non-positive order; `bool` passed for any integer field (`charge`, `multiplicity`, `atomic_numbers`, bond `i`/`j`, `atom_map_ids`). One input carrying several faults at once raises the code of the earliest step in §5.4's order. A misspelt keyword (`multiplicty=3`) raises.
- **US4 (P0).** As an SDK user, I want `ChemicalAsset` to be deeply immutable and to behave as a value, so that sharing one across code paths and processes is safe. *Acceptance:* assigning any field raises; `asset.provenance["k"] = "v"` raises `TypeError`; mutating the dict passed in afterwards does not change the asset; `asset.coords_array()` returns a new `float64` `(n, 3)` array with `writeable == False`; `pickle.loads(pickle.dumps(a)) == a`; `copy.deepcopy(a) == a`; `hash(a) == hash(copy)` and `{a, copy}` has one element; `a.model_copy(update={"multiplicity": 0})` raises `INVALID_MULTIPLICITY`; `ChemicalAsset.model_construct(...)` with invalid data raises (R7).
- **US5 (P1).** As an SDK user, I want convenient construction from numpy and from symbols alone. *Acceptance:* `coords` accepts an `(n, 3)` numpy array (`float64`, `float32`, `int64`) or nested sequences of real numbers and stores Python-float triples; `ChemicalAsset.from_symbols(symbols, coords, **kw)` fills `atomic_numbers`; an `(n, 2)`, `(n, 4)` or ragged input raises `LENGTH_MISMATCH`; a string coordinate (`"1.0"`) is rejected.
- **US6 (P0).** As an SDK user, I want bonds stored in one canonical order. *Acceptance:* bonds given in any order are stored sorted by `(i, j)`; two assets differing only in input bond order compare equal and hash equal.
- **US7 (P0).** As a scan builder (v0.3.0), I want `IndexPermutation.from_front_focus(n, focus)` to move the focus atoms to positions `0, 1, 2, …` in the order given. *Acceptance:* focus atoms land at `0..k-1` in input order; the others keep their relative order after them; an empty focus gives the identity; a duplicate or out-of-range focus index, `k > n`, `n < 1`, or a `bool` index raises `INVALID_PERMUTATION`; the same input always gives the same mapping.
- **US8 (P0).** As a scan builder, I want `apply` and `invert` to be exact inverses. *Acceptance:* for each test asset, including one with bonds, `atom_map_ids` and provenance: `perm.invert(perm.apply(a)) == a` with bitwise-equal coordinates, identical bonds and identical `atom_map_ids`; `apply` on an asset whose atom count differs from the permutation's raises `INVALID_PERMUTATION`.
- **US9 (P0).** As a consumer, I want `IndexPermutation` to refuse anything that is not a bijection on `0..n-1`, and to behave as a value. *Acceptance:* maps that are not mutual inverses, not total over `0..n-1`, not injective, or hold `bool` keys or values raise `INVALID_PERMUTATION`; both maps are read-only; pickle, deep copy and hash work as in US4; a misspelt keyword raises.
- **US10 (P0).** As an SDK user, I want `read_xyz` and `read_xyz_trajectory` to parse XYZ strictly, so that a malformed file fails loudly with its line number in a fixed, parsable place. *Acceptance:* per §5.5: count, comment and atom rows; any letter case for symbols (normalised) and an integer `Z` in the symbol column; `\n`, `\r\n` and `\r`-only line endings, trailing whitespace and trailing blank lines; the comment grammar (R5); every listed fault raises its code with the message prefix `line <N>: ` and, for an atom-row fault, the 0-based atom index in `offending_atom_indices`; no bare `ValueError` or `OSError` escapes (R9).
- **US11 (P0).** As an SDK user, I want `write_xyz` to be deterministic and always readable. *Acceptance:* output is byte-identical across runs; `\n` endings with a trailing newline; `decimals=10` by default; write → read → write is byte-identical for every test asset, including coordinates `-0.0`, `-1e-12` and `-4e-11`; asset → text → asset recovers coordinates within `0.5e-10` Å and recovers `charge`, `multiplicity` and `provenance["title"]`; a title that cannot round-trip raises `XYZ_WRITE_ERROR`; with `path` given, the file is written as UTF-8 atomically and the text is also returned.
- **US12 (P0).** As an agent, I want every ChemKit failure to carry a registered machine-readable payload. *Acceptance:* `ChemKitError.payload` is an `ErrorPayload` with the milestone's seven fields; `ErrorPayload` rejects an `error_code` outside the registry and a misspelt keyword; every `ErrorCode` member's value equals its name; the sorted code list is pinned by a test; `err.payload.model_dump_json()` is JSON with all fields; `str(err)` starts with `[<error_code>]`; `pickle.loads(pickle.dumps(err)).payload == err.payload`.
- **US13 (P1).** As an SDK user, I want a lossless JSON round trip of `ChemicalAsset`. *Acceptance:* `ChemicalAsset.model_validate_json(a.model_dump_json()) == a` for an asset with bonds, map ids and provenance; `provenance` serialises as a JSON object.

## 5. Technical Specifications

### 5.1 Architecture and trade-offs

The architect's decisions D-1..D-14 stand as drafted (`hacf_source.draft`) except where a resolution below changes them. Resolutions, one per red-team finding or group:

| ID | Finding | Resolution |
|---|---|---|
| R1 | RT-01, RT-02 (HIGH) | **One `model_validator(mode="before")` runs every domain check on the raw input, in the fixed §5.4 order, and normalises** (numpy arrays to Python float triples, numpy integer scalars to `int`, raw bonds to sorted `Bond`s, provenance to `FrozenMap`). The fields are then strict (`strict=True`); after the normaliser they only see well-typed values. `Bond`'s own validator still enforces `i < j`, `i >= 0`, finite `order > 0` for standalone `Bond(...)`, but the asset's normaliser checks raw bonds first, so field order never decides the code. `bool` is rejected in every integer field with that field's domain code (not coerced, not a `ValidationError`). Coordinates accept real numbers (Python or numpy `bool`-free numeric kinds `i`, `u`, `f`); a string or other non-numeric kind is a step-0 type error (`ValidationError`). An `(n, 2)`, `(n, 4)` or ragged coordinate input is `LENGTH_MISMATCH`. |
| R2 | RT-03 (HIGH) | Replace `MappingProxyType` with `FrozenMap` (`core/frozen.py`): an immutable `Mapping` that is picklable (`__reduce__` to a plain `dict`), deep-copyable, hashable (hash of its sorted items), equal to any `Mapping` with the same items, and serialised by Pydantic as a plain JSON object. `ChemicalAsset.provenance` and both `IndexPermutation` maps use it. Value semantics (pickle, deep copy, hash, set membership) are tested on `ChemicalAsset`, `IndexPermutation`, `Bond` and `ErrorPayload`. |
| R3 | RT-04 (HIGH) | `extra="forbid"` on `ChemicalAsset`, `Bond`, `IndexPermutation`, `ErrorPayload`, via one base class `FrozenModel` in `core/frozen.py` (`frozen=True, extra="forbid", strict=True`). The before-validator checks unknown keys as step 0, so a misspelt keyword raises before any domain check. |
| R4 | RT-05 (HIGH) | Sign-of-zero normalisation happens **after** formatting: if a formatted coordinate is `-` followed by only `0` and `.` characters, the `-` is dropped. Tested with `-0.0`, `-1e-12`, `-4e-11` and a negative value that must keep its sign (`-1e-10` at 10 places is `-0.0000000001`). |
| R5 | RT-06 (HIGH), RT-10 | Exact comment grammar (§5.5). The writer rejects, with `XYZ_WRITE_ERROR` (a new code), a `provenance["title"]` holding any non-printable character (`str.isprintable()` false: covers `\n`, `\r`, `\t`, controls) or leading or trailing whitespace. The reader takes `charge=`/`multiplicity=` only from the text **before** the first ` title=` (or a leading `title=`), so a title containing `charge=2` is harmless. A duplicate key or non-integer value is `XYZ_PARSE_ERROR` on line 2; a valid integer that is physically invalid (`multiplicity=0`) raises the model's code. A writer-form comment restores `provenance["title"]`. Invariant: `write_xyz` never emits text that `read_xyz` rejects or reads differently in charge, multiplicity, symbols or title. |
| R6 | RT-11 | When a comment has no `charge=` token, the reader sets `provenance["xyz_charge_source"] = "default"`; with no `multiplicity=` token, `provenance["xyz_multiplicity_source"] = "default"`. v0.4.0's validator can then tell "nobody said" from "the file said singlet". The writer does not write them (provenance other than `title` is not representable in XYZ). |
| R7 | RT-07 (HIGH) | `FrozenModel` overrides `model_copy` so that `update=` re-validates through the full validator (`type(self).model_validate({**self.model_dump(), **update})`); without `update`, it returns an equal instance. `FrozenModel.model_construct` is overridden to validate too, so no public method yields an invalid model. **(verify at build)** If overriding `model_construct` breaks any Pydantic path the suite exercises, the builder keeps Pydantic's version, documents it in the class docstring as the unchecked trusted-data constructor, and records that in the proof; the `model_copy` override is not optional. |
| R8 | RT-08 | `ChemKitError.__init__` calls `super().__init__(payload)`, so `args == (payload,)` and unpickling reconstructs it; `__str__` returns `f"[{code}] {message}"`. Pinned by a pickle test. |
| R9 | RT-09 | A `str` holding `\n` or `\r` is XYZ text; any other `str` and every `os.PathLike` is a path. File reads map `OSError` and `open()`'s `ValueError` (embedded NUL) to `IO_ERROR`, and `UnicodeDecodeError` to `XYZ_PARSE_ERROR` naming the byte offset. A test per case asserts no bare `ValueError`/`OSError` escapes. |
| R10 | RT-12, RT-13 | OPEN-1 blocks the whole build; slice 01 carries the verdict as a precondition and every later slice depends on it. The allow-list starts as D-12's; `PSF-2.0`, and any identifier in numpy's declared expression outside the list, are added **only** on TJ's word in OPEN-1's answer, never by the builder. The gate also reads `uv.lock`: every locked package must be installed (and judged from its metadata) or listed in the gate's `lock-only` table with a licence read from its index metadata and recorded in the proof. The proof's dependency table is derived from `uv.lock`, not from §5.6's expected list. |
| R11 | RT-14 | Every reader error message starts with `line <N>: ` (1-based); an atom-row error also sets `offending_atom_indices` to the 0-based atom index within its frame. The seven-field payload stays as the milestone fixes it; a dedicated `location` field is a note for the v1.0.0 schema freeze (to the lead). |
| R12 | RT-15 | Supported range for v0.1.0: up to 10⁴ atoms per asset; trajectories that fit in memory. The reader checks the count against the lines remaining before it builds anything. The proof records, informationally, construction time of a 10⁴-atom asset and read time of a 1000-frame, 100-atom trajectory. |
| R13 | RT-16 | Slice 05 runs the suite once more in a scratch virtual environment outside the repository, resolved with `--resolution lowest-direct`, and runs the licence gate there too. If a floor fails, the builder raises it to the lowest version that passes and records both. |
| R14 | RT-17 | The lead decided: a minimal `README.md` ships in v0.1.0 (slice 01). The privacy scan is the pre-push gate's job and is in no slice. |
| R15 | RT-18 | `ErrorCode` values are written as literal strings equal to the member name; a test asserts `member.value == member.name` for every member. |
| R16 | RT-19 | `[build-system] requires = ["hatchling>=1.27"]` (verify the floor at build). Slice 01 reads the built wheel's `METADATA`; if an empty extra is not emitted as `Provides-Extra`, the builder stops and reports for a replan of D-11. |
| R17 | RT-20 | Count `0` is `XYZ_PARSE_ERROR`. In a trajectory, blank lines where a count line is expected are skipped. Numbers must match `[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?`; `nan`, `inf`, `infinity` (any case, optional sign), and a numeral that overflows to infinity, are `NON_FINITE_COORDINATE`; anything else (`1_0`, `1.0D+00`) is `XYZ_PARSE_ERROR`. `decimals` must be an `int` in `0..17`, else `XYZ_WRITE_ERROR`. Writing to `path` opens with `encoding="utf-8", newline="\n"` into a temporary file in the same directory, then `os.replace`. |
| R18 | RT-21 | The 0-based reading of the handoff's "`i,j,k,l -> 1,2,3,4`" (D-6) is proposed as lore for TJ's approval. The `SystemState` deferral goes to the lead for the Living Master Plan (no slice writes that file). |
| R19 | RT-22 | `__version__ = "0.1.0"` lives in `src/eta_chemkit/__init__.py` and is the single source: hatch reads it (`[tool.hatch.version] path = …`, `dynamic = ["version"]`). A test asserts it equals `importlib.metadata.version("eta-chemkit")`. |

D-3, D-5 and R-6 are superseded by R1, R2 and R7 where they conflict.

### 5.2 Blast radius

Greenfield: `spec/compiled/architecture.yml` does not exist and there is no source code; nothing existing is touched. New ledger nodes, recorded by `hyper_ledger.py` during build and audit:
- `eta_chemkit` (System)
- `licence_gate` (Module, tooling), member of `eta_chemkit`
- `core` (Module), member of `eta_chemkit`: `frozen`, `errors`, `elements`, `asset`, `permutations`, `io_xyz` (Atomic each)

Dependency edges: `errors → frozen`; `elements → errors`; `asset → frozen, elements, errors`; `permutations → frozen, asset, errors`; `io_xyz → asset, elements, errors`.

### 5.3 Execution checklist (slice order)

1. `01-scaffold-licence-gate`: `LICENSE`, `README.md`, `pyproject.toml`, `uv.lock`, package skeleton, `tools/licence_gate.py` and its test. **Precondition: TJ's OPEN-1 verdict.**
2. `02-core-primitives`: `frozen.py`, `errors.py`, `elements.py`.
3. `03-chemical-asset`: `Bond` and `ChemicalAsset`.
4. `04-index-permutation`: `IndexPermutation`.
5. `05-xyz-io-and-acceptance`: `io_xyz.py`, public exports, the full acceptance run, the lowest-direct run.

Strictly sequential; each slice depends on the one before.

### 5.4 Contracts

**`frozen.py`**
```python
class FrozenMap(Mapping[K, V]):           # immutable; __reduce__ -> (FrozenMap, (dict(self),))
    def __hash__(self) -> int: ...        # hash(tuple(sorted(self.items())))
    def __eq__(self, other) -> bool: ...  # equal to any Mapping with the same items
    # Pydantic: validates from any Mapping (copying it), serialises as a plain dict / JSON object

class FrozenModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    def model_copy(self, *, update=None, deep=False): ...   # update re-validates (R7)
    @classmethod
    def model_construct(cls, _fields_set=None, **values): ...  # validates (R7, verify at build)
```

**`errors.py`**
```python
class ErrorCode(StrEnum):
    # v0.1.0
    INVALID_ELEMENT = "INVALID_ELEMENT"
    SYMBOL_NUMBER_MISMATCH = "SYMBOL_NUMBER_MISMATCH"
    LENGTH_MISMATCH = "LENGTH_MISMATCH"
    EMPTY_ASSET = "EMPTY_ASSET"
    NON_FINITE_COORDINATE = "NON_FINITE_COORDINATE"
    INVALID_MULTIPLICITY = "INVALID_MULTIPLICITY"
    INVALID_CHARGE = "INVALID_CHARGE"
    INVALID_BOND = "INVALID_BOND"
    INVALID_ATOM_MAP = "INVALID_ATOM_MAP"
    INVALID_PERMUTATION = "INVALID_PERMUTATION"
    XYZ_PARSE_ERROR = "XYZ_PARSE_ERROR"
    XYZ_WRITE_ERROR = "XYZ_WRITE_ERROR"
    IO_ERROR = "IO_ERROR"
    # reserved by the Master Handoff §2 rule 5 for v0.5.0
    MISSING_OPTIONAL_BACKEND = "MISSING_OPTIONAL_BACKEND"
    SCF_FAILED = "SCF_FAILED"
    TIMEOUT = "TIMEOUT"
ERROR_CODES: frozenset[str]               # the member values

class ErrorPayload(FrozenModel):
    error_code: str                       # must be in ERROR_CODES; accepts an ErrorCode
    severity: Literal["ERROR", "WARNING", "INFO"] = "ERROR"
    message: str
    offending_atom_indices: tuple[int, ...] = ()
    measured_value: float | None = None
    expected_range: str | None = None
    suggested_fix: str | None = None

class ChemKitError(Exception):            # subclasses Exception, not ValueError (D-2)
    payload: ErrorPayload
    def __init__(self, payload: ErrorPayload | None = None, /, **fields): ...
    # super().__init__(payload); str(err) == f"[{code}] {message}"
```

**`elements.py`:** symbols and Z for 1-118 (IUPAC 2016 names for 113, 115, 117, 118); `symbol_to_z(symbol) -> int` (canonical case only), `z_to_symbol(z) -> str`, `normalise_symbol(text) -> str` (any case, or an integer `Z` as text, to the canonical symbol). Unknowns raise `INVALID_ELEMENT`; a `bool` `Z` raises `INVALID_ELEMENT`.

**`asset.py`**
```python
class Bond(FrozenModel):
    i: int; j: int; order: float = 1.0    # 0 <= i < j, order finite and > 0, no bool

class ChemicalAsset(FrozenModel):
    symbols: tuple[str, ...]
    atomic_numbers: tuple[int, ...]
    coords: tuple[tuple[float, float, float], ...]
    charge: int = 0
    multiplicity: int = 1
    bonds: tuple[Bond, ...] = ()          # sorted by (i, j)
    atom_map_ids: tuple[int, ...] | None = None   # >= 0; non-zero values unique; 0 = unmapped
    provenance: FrozenMap[str, str] = FrozenMap()
    @property
    def n_atoms(self) -> int: ...
    def coords_array(self) -> np.ndarray: ...   # (n, 3) float64, read-only copy
    @classmethod
    def from_symbols(cls, symbols, coords, **kw) -> "ChemicalAsset": ...
```
Validation order (R1), all in one `mode="before"` validator on the raw input, first failure wins:
0. types: unknown keys, a non-mapping input, a non-sequence `symbols`, a non-numeric coordinate kind, non-`str` provenance keys or values → Pydantic `ValidationError`;
1. `EMPTY_ASSET` (no symbols or no coordinate rows);
2. `LENGTH_MISMATCH` (coordinate shape not `(n, 3)` or ragged; lengths of `symbols`, `atomic_numbers`, `coords`, `atom_map_ids` disagree);
3. `INVALID_ELEMENT` (unknown or non-canonical symbol; `Z` outside 1-118 or `bool`);
4. `SYMBOL_NUMBER_MISMATCH`;
5. `NON_FINITE_COORDINATE`, with `offending_atom_indices`;
6. `INVALID_CHARGE` (`bool` or not an integer);
7. `INVALID_MULTIPLICITY` (`bool`, not an integer, or `< 1`), with `measured_value`;
8. `INVALID_BOND` (`bool` index, `i >= j`, `i < 0`, `j >= n`, duplicate pair, `order` `bool`, non-finite or `<= 0`);
9. `INVALID_ATOM_MAP` (`bool`, negative, repeated non-zero).

`from_symbols` derives `atomic_numbers` and then goes through the same validator.

**`permutations.py`**
```python
class IndexPermutation(FrozenModel):
    orig_to_work: FrozenMap[int, int]
    work_to_orig: FrozenMap[int, int]     # validated as the exact inverse; no bool keys or values
    @property
    def n_atoms(self) -> int: ...         # >= 1
    @classmethod
    def from_mapping(cls, orig_to_work: Mapping[int, int]) -> "IndexPermutation": ...
    @classmethod
    def from_front_focus(cls, n_atoms: int, focus_indices: Sequence[int]) -> "IndexPermutation": ...
    def apply(self, asset: ChemicalAsset) -> ChemicalAsset: ...   # D-8
    def invert(self, asset: ChemicalAsset) -> ChemicalAsset: ...  # D-8 with the maps swapped
```

**`io_xyz.py`**
```python
def read_xyz(path_or_str: str | os.PathLike[str]) -> ChemicalAsset: ...
def read_xyz_trajectory(path_or_str: str | os.PathLike[str]) -> list[ChemicalAsset]: ...
def write_xyz(asset: ChemicalAsset, path: str | os.PathLike[str] | None = None, *, decimals: int = 10) -> str: ...
```

### 5.5 XYZ format (exact)

- **Atom row (writer):** `f"{symbol:<2} {x} {y} {z}"`, each coordinate formatted `f"{v:.{d}f}"`, then sign-normalised after formatting (R4). Single spaces between fields.
- **Count line:** the integer only. Reading accepts surrounding whitespace; it must match `\d+` and be `>= 1`, and not exceed the lines remaining (R12, R17).
- **Comment (writer):** `charge=<int> multiplicity=<int>`, then ` title=<text>` when `provenance` has a `title` key. Other provenance keys, bonds and `atom_map_ids` are not written (the docstring names JSON as the lossless form).
- **Comment (reader):** split at the first ` title=` (or a leading `title=`); in the part before it, match `(?:^|\s)(charge|multiplicity)=(\S*)` case-sensitively; a duplicate key or a value not matching `[+-]?\d+` is `XYZ_PARSE_ERROR` on line 2; absent keys default to 0 and 1 with the R6 markers. When the comment equals the writer's form exactly, `title` (to end of line) is restored and nothing else is kept; otherwise the raw comment is kept in `provenance["xyz_comment"]` and no title is restored.
- **Lines:** text is split on `\r\n`, `\r` or `\n`; trailing whitespace on a line is ignored; trailing blank lines are ignored; a UTF-8 BOM on the first line is tolerated. Reading splits atom rows on any whitespace and needs at least 4 fields (extra fields are an error: exactly 4).
- **Trajectories:** frames may differ in atom count; blank lines where a count line is expected are skipped. `read_xyz` on two or more frames raises `XYZ_PARSE_ERROR` ("use read_xyz_trajectory").
- **Errors:** message prefix `line <N>: `; atom-row errors set `offending_atom_indices` (R11).

### 5.6 Dependencies and licence checks to record in the slice proof

Each is read from the package's licence field and LICENSE file only, before any code is read; the authoritative list is every package in `uv.lock` (R10). Expected, to be confirmed at build: pydantic, pydantic-core, annotated-types, typing-inspection (MIT); typing-extensions (**PSF-2.0, OPEN-1**); numpy (declared expression **to be read**, RT-12; bundled-licence list recorded, R-2); pytest, iniconfig, pluggy (MIT); pygments (BSD-2-Clause, if pytest requires it); packaging (`Apache-2.0 OR BSD-2-Clause`); platform-marked lock-only packages such as colorama (BSD-3-Clause); hatchling and its build tree (`pathspec`, `pluggy`, `trove-classifiers`), checked once and recorded.

## 6. Negative Constraints

- **DO NOT** inspect, list, search or derive anything from any `Eta_Scripts` folder, or run a search rooted at `~` that could reach one.
- **DO NOT** read OIN-SMILES or any `oin-*` path; the `[oin]` extra stays empty.
- **DO NOT** add ASE or any GPL, LGPL, AGPL, MPL or unlicensed package, nor any package whose licence has not been read and recorded first.
- **DO NOT** widen the licence allow-list (PSF-2.0, numpy's compound identifiers, ISC) without TJ's word in OPEN-1's answer.
- **DO NOT** run `uv sync` or install anything before OPEN-1 is answered.
- **DO NOT** add a runtime dependency beyond `pydantic` and `numpy`.
- **DO NOT** write, branch, commit, run tests or sync environments in Eta-RxnCat or Eta-TSOpt; read them with `git -C <repo> show|log|ls-files` only.
- **DO NOT** let any domain failure escape as a bare `ValueError`, `AssertionError` or `OSError`; it is a `ChemKitError` with a registered code.
- **DO NOT** coerce `bool` to `int` in any integer field, accept string coordinates, or silently drop non-finite coordinates.
- **DO NOT** let `write_xyz` output depend on platform, locale or the sign of zero, or produce text that `read_xyz` rejects or reads differently.
- **DO NOT** put home paths, hostnames or machine-specific setup in tracked files.
- **DO NOT** promote anything into `tests/fixtures/`.
- **DO NOT** push; release goes through TJ's Q3 rule after the gate passes.
- **DO NOT** edit `docs/handoff/`.

## 7. Risks & Mitigation

| ID | Risk | Mitigation |
|---|---|---|
| R-1 | OPEN-1: TJ rejects PSF-2.0, so pydantic cannot be installed. | The build stops at slice 01. A stdlib-dataclass fallback contradicts the milestone's "Pydantic v2", so it is TJ's call. |
| R-2 | numpy wheels bundle third-party runtime libraries (OpenBLAS; libgfortran under GPL-3.0 with the GCC Runtime Library Exception). | The gate judges numpy by its declared expression; the proof records the bundled list; the lead notes it for TJ at the v0.9.0 licence audit. |
| R-3 | Pydantic changes how non-`ValueError` exceptions propagate. | A pinned test asserts `ChemicalAsset(... nan ...)` raises `ChemKitError`, run on the locked and the lowest-direct versions (R13). |
| R-4 | v0.3.0's Z-matrix needs dummy atoms. | Deferred; v0.3.0 adds an explicit marker. |
| R-5 | `\r`-free, `\n`-free text treated as a path (RT-09). | R9: `\r` also marks text; a one-line XYZ is never valid, and a missing path raises `IO_ERROR`, not a bare `OSError`. |
| R-6 | `FrozenMap` or the `FrozenModel` overrides misbehave in Pydantic serialisation or copying. | Pickle, deep-copy, hash, JSON and `model_copy` tests on every model (US4, US9, US12, US13). |
| R-7 | `uv.lock` resolves differently on macOS. | The lock is universal; lock-only packages are licence-recorded (R10); v0.1.0 verifies on Linux and records macOS as `unknown`. |
| R-8 | Write → read → write drifts in bytes (RT-05). | R4 and its tests with sub-precision negatives. |
| R-9 | numpy's declared expression fails the allow-list (RT-12). | The builder stops and reports; the lead folds it into OPEN-1. No per-package exception without TJ. |
| R-10 | Overriding `model_construct` breaks a Pydantic internal path. | R7's recorded fallback; the `model_copy` override stays. |

## 8. Success Metrics

- `uv run pytest tests/test_core_asset.py` exits 0 with every US3-US13 case present (count recorded in the proof); `uv run pytest` (whole suite, including `tests/test_licence_gate.py`) exits 0.
- `uv run python -I tools/licence_gate.py` exits 0; the full table, derived from `uv.lock`, is recorded in the slice proof.
- `invert(apply(a)) == a` holds bitwise for every asset in the suite.
- Writer output for each test asset is byte-identical across two runs and across write → read → write.
- The suite and the gate pass in a lowest-direct environment, or the floors are raised to what passed (R13).
- `uv build` produces a wheel with `LICENSE` and the three `Provides-Extra` lines.
- Import time of `import eta_chemkit`, 10⁴-atom construction time and 1000-frame read time are recorded (informational).

## Slices

<!-- BEGIN HACF GENERATED: slices -->
| id | slice | intent |
|---|---|---|
| OPR.0.1.0.1 | slices/01-scaffold-licence-gate | Create the installable, MIT-licensed eta-chemkit package skeleton with its locked environment, a minimal README and an exact licence gate over every locked and installed distribution. |
| OPR.0.1.0.2 | slices/02-core-primitives | Build the value-semantics base (FrozenMap, FrozenModel), the registered error taxonomy and the element table that every later core module imports. |
| OPR.0.1.0.3 | slices/03-chemical-asset | Build Bond and ChemicalAsset so that no validating path can produce an inconsistent structure, every domain fault raises a deterministic ChemKitError code, and an asset behaves as an immutable value. |
| OPR.0.1.0.4 | slices/04-index-permutation | Build IndexPermutation, a validated bijection on 0..n-1 with deterministic front-focus construction and apply/invert that round-trip any ChemicalAsset bitwise. |
| OPR.0.1.0.5 | slices/05-xyz-io-and-acceptance | Build strict XYZ reading and deterministic, always-readable XYZ writing, export the public API, and run the full acceptance including the lowest-direct dependency check. |
<!-- END HACF GENERATED: slices -->

## Status

- compiled
