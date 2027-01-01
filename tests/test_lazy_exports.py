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
