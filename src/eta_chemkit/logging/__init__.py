"""Calculation records for Eta-ChemKit: ``CalculationRecord`` and its strict JSONL log.

This package is ``eta_chemkit.logging``, not the standard library's ``logging``. It uses
absolute imports only and never imports ``runners``.
"""

from eta_chemkit.logging.records import (
    STATUSES,
    CalculationRecord,
    append_jsonl,
    read_jsonl,
)

__all__ = ["CalculationRecord", "STATUSES", "append_jsonl", "read_jsonl"]
