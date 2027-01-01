Decision (lead ruling Q-A = A under TJ's standing rule of 12-31; resolve R1, release-0.7.1): `CalculationRecord.settings` serialises its values by runtime type through a private `@field_serializer("settings")` (`_settings_by_runtime_type`) in `logging/records.py` that returns `dict(value)` annotated `dict[str, Any]`. The `pydantic>=2.6` floor stays.

Why: on pydantic 2.6.0 / pydantic-core 2.16.1 the `str | int | float | bool` union serialiser writes `True` as `1.0`. Raising the floor (Q-A B) would change what users install with, need a bisect that explains nothing, and leave type choice to the union serialiser on future Pydantic. Fixing `FrozenMap` in `core` would reach 20 nodes.

Rules: no change to the annotation, the union order, validation or `core/`; no Pydantic version branch in src or tests; a return annotation naming the union is a defect. Lines the bug already wrote keep `1.0` (not migrated).
