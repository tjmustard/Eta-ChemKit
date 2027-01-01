"""External-engine runners for Eta-ChemKit: ``RunnerContract`` and ``TASKS``.

Every engine is a program the user installed; ChemKit ships no engine code and downloads nothing.
Absolute imports only.
"""

from eta_chemkit.runners.contract import TASKS, RunnerContract

__all__ = ["RunnerContract", "TASKS"]
