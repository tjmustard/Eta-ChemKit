"""The ``eta-chem`` command line: a thin layer over the public API (release 0.7.0).

Importing this package loads nothing scientific. The three CLI output models live in
``eta_chemkit.cli.models`` (slice 06) and load on first access, like the top-level names.
"""

__all__ = ["AlignOutput", "ScanOutput", "ZMatrixOutput"]

_LAZY = {
    "AlignOutput": "eta_chemkit.cli.models",
    "ScanOutput": "eta_chemkit.cli.models",
    "ZMatrixOutput": "eta_chemkit.cli.models",
}


def __getattr__(name: str) -> object:
    module = _LAZY.get(name)
    if module is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    import importlib

    value = getattr(importlib.import_module(module), name)
    globals()[name] = value  # cache: later access is a plain global lookup
    return value


def __dir__() -> list[str]:
    return sorted(__all__)
