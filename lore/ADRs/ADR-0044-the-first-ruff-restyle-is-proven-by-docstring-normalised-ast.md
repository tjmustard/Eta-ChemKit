Context: ruff format changes docstring constants, so plain ast.dump equality cannot pass; a least-churn rule set would make 'ruff check exit 0' true by construction; safe fixes in __init__ files could drop re-exports (RT-04).

Decision (mission R4): the compare normalises each docstring by collapsing whitespace, so any non-whitespace change fails; the lint set is ruff's default E4, E7, E9, F, fixed in the spec, with F401 unfixable; residual findings get per-file, per-code ignores listed with reasons, never manual edits; a snapshot of every public module's __all__, dir() and signatures must be identical; the restyle is its own slice and commit, named in .git-blame-ignore-revs, audited node by node.

Trade-off: a narrow rule set now, widened later only by a listed decision.
