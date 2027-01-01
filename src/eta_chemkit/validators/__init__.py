"""Pre-flight validation for Eta-ChemKit: ``preflight`` and its ``ValidationReport``.

This package imports ``core`` and ``geom`` only. ``eta_chemkit`` itself does not import it.
"""

from eta_chemkit.validators.preflight import PROFILES, ValidationReport, preflight

__all__ = ["PROFILES", "ValidationReport", "preflight"]
