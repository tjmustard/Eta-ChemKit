# Eta-ChemKit

Eta-ChemKit is a small, permissively licensed Python toolkit that gives the Eta chemistry
projects one shared, validated representation of a molecular structure and its exchange formats.

## Install

```sh
uv sync
```

or, from a built wheel, `pip install eta_chemkit-0.1.0-py3-none-any.whl`. Python 3.12 or newer.

## Use

```python
from eta_chemkit import ChemicalAsset, IndexPermutation, read_xyz, write_xyz

water = ChemicalAsset.from_symbols(
    ["O", "H", "H"],
    [[0.0, 0.0, 0.1173], [0.0, 0.7572, -0.4692], [0.0, -0.7572, -0.4692]],
    provenance={"title": "water"},
)
text = write_xyz(water)          # deterministic XYZ text
assert read_xyz(text) == water   # always reads back

perm = IndexPermutation.from_front_focus(3, [2])   # focus atom 2 moves to position 0
moved = perm.apply(water)
assert perm.invert(moved) == water
```

The public names are `ChemicalAsset`, `Bond`, `IndexPermutation`, `FrozenMap`, `ChemKitError`,
`ErrorPayload`, `ErrorCode`, `ERROR_CODES`, `read_xyz`, `read_xyz_trajectory` and `write_xyz`.

> **Note:** XYZ carries only symbols, coordinates, charge, multiplicity and the `title`. Bonds,
> `atom_map_ids` and other provenance are not written to XYZ. `ChemicalAsset.model_dump_json()`
> and `ChemicalAsset.model_validate_json()` are the lossless form.

> **Note:** A malformed XYZ file raises `ChemKitError`. Its message starts with `line <N>: `, and
> an atom-row fault also names the 0-based atom index in `payload.offending_atom_indices`.

## Licence

MIT. See `LICENSE`. The core dependencies are limited to permissive licences, and
`tools/licence_gate.py` checks the locked and installed environment against that rule.
The numpy floor is `>=2.4.1`: earlier numpy releases declare only an ambiguous licence
classifier, which the gate does not accept.

## Status

Pre-1.0: the public API may change between minor versions.

v0.1.0 covers the immutable structure model, the index permutation, XYZ I/O and the error
taxonomy. It is tested on Linux with Python 3.12 (the locked environment and a lowest-direct
environment). Python 3.13 and macOS have not been run. Not yet included: `SystemState`, element
masses and radii, bond inference, and the extended XYZ and trajectory writers.
