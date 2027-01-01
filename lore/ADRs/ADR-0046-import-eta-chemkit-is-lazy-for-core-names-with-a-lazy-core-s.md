Context: Q-2 A makes the 12 core names lazy so eta-chem --help loads no numpy or pydantic; done naively it unbinds the eta_chemkit.core attribute, blinds type checkers and re-imports on each access (RT-09, ADR-0040).

Decision (mission R9): 'core' is a lazy submodule entry; resolved names are cached in globals(); an if TYPE_CHECKING block imports every lazy name. Tests cover identity, the core attribute, caching, pickling and isinstance. py.typed is not added this release.

Trade-off: an import fault in core surfaces at first attribute access, not at import; the CHANGELOG says so.
