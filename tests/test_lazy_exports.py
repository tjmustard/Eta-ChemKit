"""OPR.0.4.0.9: the seven validators names are re-exported lazily at the top level (R18)."""

import subprocess
import sys

NAMES = (
    "PROFILES",
    "ValidationReport",
    "preflight",
    "diff_topology",
    "TopologyDiffResult",
    "TIERS",
    "graph_key",
)

SCRIPT = """
import sys
import eta_chemkit

assert "eta_chemkit.geom" not in sys.modules
assert "eta_chemkit.validators" not in sys.modules

for name in @NAMES@:
    assert name in eta_chemkit.__all__, name
    assert name in dir(eta_chemkit), name

import eta_chemkit.validators as v
for name in @NAMES@:
    assert getattr(eta_chemkit, name) is getattr(v, name), name
assert "eta_chemkit.validators" in sys.modules

try:
    eta_chemkit.no_such_name
except AttributeError:
    pass
else:
    raise SystemExit("unknown name did not raise AttributeError")
assert dir(eta_chemkit) == sorted(eta_chemkit.__all__)
print("ok")
""".replace("@NAMES@", repr(NAMES))


def test_top_level_import_is_lazy_and_names_resolve_to_validators():
    done = subprocess.run(
        [sys.executable, "-I", "-c", SCRIPT],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "ok"


def test_first_access_imports_validators():
    code = (
        "import sys, eta_chemkit\n"
        "assert 'eta_chemkit.validators' not in sys.modules\n"
        "eta_chemkit.graph_key\n"
        "assert 'eta_chemkit.validators' in sys.modules\n"
        "print('ok')\n"
    )
    done = subprocess.run(
        [sys.executable, "-I", "-c", code], capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stderr


NEW_NAMES = {
    "CalculationRecord": "eta_chemkit.logging",
    "append_jsonl": "eta_chemkit.logging",
    "read_jsonl": "eta_chemkit.logging",
    "XtbRunner": "eta_chemkit.runners",
    "PyscfRunner": "eta_chemkit.runners",
}


def test_v050_names_are_lazy_and_resolve_to_their_module():
    """OPR.0.5.0.6 (R23): the new names load their package on first access only."""
    code = (
        "import importlib, sys, eta_chemkit\n"
        "assert eta_chemkit.__version__ == '0.6.0', eta_chemkit.__version__\n"
        "for m in ('runners', 'logging', 'validators', 'geom'):\n"
        "    assert 'eta_chemkit.' + m not in sys.modules, m\n"
        f"names = {NEW_NAMES!r}\n"
        "for name, mod in names.items():\n"
        "    assert name in eta_chemkit.__all__, name\n"
        "    assert getattr(eta_chemkit, name) is getattr(importlib.import_module(mod), name), name\n"
        "for name in ('MaceRunner', 'UmaRunner'):\n"
        "    assert name not in eta_chemkit.__all__, name\n"
        "assert 'logging' not in eta_chemkit.__all__\n"
        "assert 'runners' not in eta_chemkit.__all__\n"
        "import logging\n"
        "assert eta_chemkit.logging is not logging\n"
        "assert eta_chemkit.logging.__name__ == 'eta_chemkit.logging'\n"
        "assert dir(eta_chemkit) == sorted(eta_chemkit.__all__)\n"
        "print('ok')\n"
    )
    done = subprocess.run(
        [sys.executable, "-I", "-c", code], capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "ok"
