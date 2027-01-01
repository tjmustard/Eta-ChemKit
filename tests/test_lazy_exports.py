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
        "assert eta_chemkit.__version__ == '0.7.0', eta_chemkit.__version__\n"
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


# ---- OPR.0.7.0.4 (Q-2 A, R9): the twelve core names are lazy too ---------------------------

CORE_NAMES = {
    "ERROR_CODES": "errors",
    "Bond": "asset",
    "ChemKitError": "errors",
    "ChemicalAsset": "asset",
    "ErrorCode": "errors",
    "ErrorPayload": "errors",
    "FrozenMap": "frozen",
    "IndexPermutation": "permutations",
    "covalent_radius": "elements",
    "read_xyz": "io_xyz",
    "read_xyz_trajectory": "io_xyz",
    "write_xyz": "io_xyz",
}


def _run(code: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", "-c", code], capture_output=True, text=True, check=False
    )


def test_bare_import_loads_no_numpy_pydantic_or_core():
    code = (
        "import sys, eta_chemkit\n"
        "for m in ('numpy', 'pydantic', 'eta_chemkit.core'):\n"
        "    assert m not in sys.modules, m\n"
        "print('ok')\n"
    )
    done = _run(code)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "ok"


def test_core_names_are_the_identical_objects():
    code = (
        "import importlib, eta_chemkit\n"
        f"names = {CORE_NAMES!r}\n"
        "for name, mod in names.items():\n"
        "    assert name in eta_chemkit.__all__, name\n"
        "    m = importlib.import_module('eta_chemkit.core.' + mod)\n"
        "    assert getattr(eta_chemkit, name) is getattr(m, name), name\n"
        "    assert getattr(eta_chemkit, name) is getattr(eta_chemkit.core, name), name\n"
        "print('ok')\n"
    )
    done = _run(code)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "ok"


def test_core_is_reachable_as_an_attribute_after_bare_import():
    code = (
        "import sys, eta_chemkit\n"
        "assert 'eta_chemkit.core' not in sys.modules\n"
        "core = eta_chemkit.core\n"
        "assert core is sys.modules['eta_chemkit.core']\n"
        "assert core.__name__ == 'eta_chemkit.core'\n"
        "print('ok')\n"
    )
    done = _run(code)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "ok"


def test_first_access_caches_the_name_in_module_globals():
    code = (
        "import eta_chemkit\n"
        "for name in ('core', 'covalent_radius', 'graph_key'):\n"
        "    assert name not in vars(eta_chemkit), name\n"
        "    value = getattr(eta_chemkit, name)\n"
        "    assert vars(eta_chemkit)[name] is value, name\n"
        "assert dir(eta_chemkit) == sorted(eta_chemkit.__all__)\n"
        "print('ok')\n"
    )
    done = _run(code)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "ok"


def test_pickle_and_isinstance_hold_across_both_spellings():
    code = (
        "import pickle, eta_chemkit\n"
        "asset = eta_chemkit.read_xyz('2\\n\\nH 0 0 0\\nH 0 0 0.74\\n')\n"
        "back = pickle.loads(pickle.dumps(asset))\n"
        "assert back == asset\n"
        "assert isinstance(asset, eta_chemkit.ChemicalAsset)\n"
        "assert isinstance(asset, eta_chemkit.core.asset.ChemicalAsset)\n"
        "assert eta_chemkit.ChemicalAsset is eta_chemkit.core.asset.ChemicalAsset\n"
        "print('ok')\n"
    )
    done = _run(code)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "ok"


def test_unknown_name_still_raises_attribute_error():
    done = _run(
        "import eta_chemkit\n"
        "try:\n"
        "    eta_chemkit.no_such_name\n"
        "except AttributeError:\n"
        "    print('ok')\n"
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "ok"
