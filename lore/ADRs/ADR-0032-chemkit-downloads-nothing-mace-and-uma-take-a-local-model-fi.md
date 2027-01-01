**Context.** MACE and fairchem load a model by name and may download it at run time, while ChemKit's rule is that it downloads nothing (red team RT-05; lead default A, which TJ may override).

**Decision.** `MaceRunner` and `UmaRunner` take `model` as an existing local file, with no default, checked before anything starts. The child runs with `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1` and the engines' documented offline switches, CPU forced. The record keeps the model file's basename and sha256, not its path. Model checkpoint licences are the user's concern and are kept apart from the packages' licence records.

**Trade-off.** Users must fetch a model themselves before the first run, in exchange for reproducible provenance and no network access started by ChemKit.

**Source.** missions/release-0.5.0/SPEC.md §5.1 R5, R24.
