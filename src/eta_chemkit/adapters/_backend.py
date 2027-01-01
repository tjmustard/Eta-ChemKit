"""Backend-neutral import of an optional third-party package (release 0.6.0, R14b)."""

from __future__ import annotations

import importlib
from types import ModuleType

from eta_chemkit.core.errors import ChemKitError, ErrorCode


def require(name: str) -> ModuleType:
    """Import ``name`` (a package or a submodule such as ``rdkit.Chem``) or raise ``ChemKitError``.

    Nothing is cached. ``ImportError`` gives ``MISSING_OPTIONAL_BACKEND`` "not installed"; any other
    ``Exception`` gives it with "import raised <type>". Both drop the original exception (``from None``)
    and put no path or exception text in the message. ``BaseException`` subclasses propagate.
    """
    try:
        return importlib.import_module(name)
    except ImportError:
        reason = "is not installed"
    except Exception as exc:
        reason = f"import raised {type(exc).__name__}"
    package = name.split(".", 1)[0]
    raise ChemKitError(
        error_code=ErrorCode.MISSING_OPTIONAL_BACKEND,
        message=f"the optional backend {name!r} {reason}",
        suggested_fix=(
            f"install {package} into the same Python environment as eta_chemkit, "
            f"then import {name} there to check it loads"
        ),
    ) from None
