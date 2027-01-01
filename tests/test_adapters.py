"""OPR.0.6.0.1: the adapter seam, proven with no rdkit installed (mission release-0.6.0 §5.2-§5.6).

Covers US1 (nothing imports rdkit or oin_smiles eagerly), US2 (each function names a missing or broken
backend and chains nothing), US9 (no OIN module; the deferral is stated), the four codes (R1, §5.2) and
R22. Absence is forced in a fresh interpreter with ``sys.modules["rdkit"] = None``; the raising cases put
fake packages on ``sys.path`` (R21). No test here imports rdkit.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from eta_chemkit.core.errors import ErrorCode
from eta_chemkit.logging.records import _ALLOWED_ERROR_CODES

NEW_CODES = ["INVALID_ADAPTER_INPUT", "INVALID_SMILES", "EMBED_FAILED", "UNSUPPORTED_STRUCTURE"]
FUNCTIONS = ["from_smiles", "from_rdkit_mol", "to_rdkit_mol"]
SECRET = "FAKE-SECRET-TEXT-7731"

ASSET = (
    "ChemicalAsset(symbols=('O','H','H'), atomic_numbers=(8,1,1),"
    " coords=[[0,0,0],[0.96,0,0],[-0.24,0.93,0]], charge=0, multiplicity=1)"
)

# The call each function makes in the failure-mode tests (every argument check passes first).
CALLS = {
    "from_smiles": "adapters.from_smiles('CC')",
    "from_rdkit_mol": "adapters.from_rdkit_mol(object())",
    "to_rdkit_mol": f"adapters.to_rdkit_mol({ASSET})",
}

PRELUDE = """
import json, sys
from eta_chemkit import ChemicalAsset, ChemKitError
from eta_chemkit import adapters
"""

REPORT = """
def report(call):
    try:
        call()
    except ChemKitError as err:
        p = err.payload
        return {"code": p.error_code, "message": p.message, "fix": p.suggested_fix,
                "cause": repr(err.__cause__), "suppress": err.__suppress_context__,
                "context": repr(err.__context__)}
    return {"code": None}
"""


def run(code: str, *, fake: Path | None = None) -> subprocess.CompletedProcess[str]:
    """Run ``code`` in a fresh isolated interpreter, with ``fake`` first on ``sys.path`` if given."""
    head = f"import sys; sys.path.insert(0, {str(fake)!r})\n" if fake else ""
    return subprocess.run(
        [sys.executable, "-I", "-c", head + textwrap.dedent(code)],
        capture_output=True,
        text=True,
        check=False,
    )


def run_json(code: str, *, fake: Path | None = None) -> object:
    done = run(code, fake=fake)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


def make_fake(root: Path, name: str, body: str) -> Path:
    pkg = root / name
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text(body)
    return root


# ---- the codes (§5.2, R1, R22) ---------------------------------------------------------


def test_four_codes_are_appended_in_order_after_invalid_record():
    names = [m.name for m in ErrorCode]
    assert names[51] == "INVALID_RECORD"
    assert names[52:] == NEW_CODES
    assert all(m.value == m.name for m in ErrorCode)
    assert len(ErrorCode) == 56


def test_the_four_codes_are_allowed_on_a_preflight_failed_record():
    assert set(NEW_CODES) <= _ALLOWED_ERROR_CODES["PREFLIGHT_FAILED"]


# ---- US1: nothing imports rdkit or oin_smiles eagerly (R21) ----------------------------


def test_imports_never_touch_rdkit_or_oin_smiles(tmp_path):
    root = tmp_path / "fakes"
    raising = f"raise RuntimeError({SECRET!r})\n"
    make_fake(root, "rdkit", raising)
    make_fake(root, "oin_smiles", raising)
    out = run_json(
        """
        import sys
        import eta_chemkit
        import eta_chemkit.adapters
        import eta_chemkit.adapters.rdkit_adapter
        import eta_chemkit.adapters._backend
        eta_chemkit.adapters.from_smiles
        eta_chemkit.adapters.to_rdkit_mol
        eta_chemkit.adapters.from_rdkit_mol
        import json
        print(json.dumps([n for n in sys.modules
                          if n.split('.')[0] in ('rdkit', 'oin_smiles')]))
        """,
        fake=root,
    )
    assert out == []


def test_top_level_import_loads_no_adapters():
    out = run_json(
        """
        import sys, json, eta_chemkit
        print(json.dumps([n for n in sys.modules if n.startswith('eta_chemkit.adapters')]))
        """
    )
    assert out == []
    assert "adapters" not in __import__("eta_chemkit").__all__


# ---- US2: a missing or broken backend (R14b, R21) --------------------------------------


def _assert_backend_failure(rep: dict, expect: str, root: Path) -> None:
    assert rep["code"] == "MISSING_OPTIONAL_BACKEND", rep
    assert expect in rep["message"], rep
    assert "rdkit" in rep["fix"] and "install" in rep["fix"], rep
    assert SECRET not in rep["message"] and SECRET not in rep["fix"]
    assert str(root) not in rep["message"] and str(root) not in rep["fix"]
    assert rep["cause"] == "None" and rep["suppress"] is True, rep


@pytest.mark.parametrize("function", FUNCTIONS)
def test_absent_rdkit_names_the_missing_backend(function):
    rep = run_json(
        PRELUDE
        + REPORT
        + f"""
sys.modules["rdkit"] = None
print(json.dumps(report(lambda: {CALLS[function]})))
"""
    )
    assert rep["code"] == "MISSING_OPTIONAL_BACKEND", rep
    assert "not installed" in rep["message"]
    assert "rdkit" in rep["fix"] and "install" in rep["fix"]
    assert rep["cause"] == "None" and rep["suppress"] is True


@pytest.mark.parametrize("function", FUNCTIONS)
def test_import_error_fake_is_reported_as_not_installed(function, tmp_path):
    root = make_fake(tmp_path / "fakes", "rdkit", f"raise ImportError({SECRET!r})\n")
    rep = run_json(
        PRELUDE + REPORT + f"print(json.dumps(report(lambda: {CALLS[function]})))\n",
        fake=root,
    )
    _assert_backend_failure(rep, "not installed", root)


@pytest.mark.parametrize("function", FUNCTIONS)
def test_non_import_error_fake_names_the_exception_type(function, tmp_path):
    root = make_fake(tmp_path / "fakes", "rdkit", f"raise RuntimeError({SECRET!r})\n")
    rep = run_json(
        PRELUDE + REPORT + f"print(json.dumps(report(lambda: {CALLS[function]})))\n",
        fake=root,
    )
    _assert_backend_failure(rep, "import raised RuntimeError", root)


def test_base_exception_from_the_import_propagates(tmp_path):
    root = make_fake(tmp_path / "fakes", "rdkit", "raise KeyboardInterrupt\n")
    done = run(PRELUDE + "adapters.from_smiles('CC')\n", fake=root)
    assert done.returncode != 0
    assert "KeyboardInterrupt" in done.stderr
    assert "ChemKitError" not in done.stderr.splitlines()[-1]


def test_require_takes_a_backend_name_and_a_submodule(tmp_path):
    root = make_fake(tmp_path / "fakes", "oin_smiles", f"raise RuntimeError({SECRET!r})\n")
    rep = run_json(
        PRELUDE
        + REPORT
        + """
from eta_chemkit.adapters._backend import require
print(json.dumps([report(lambda: require("oin_smiles")),
                  report(lambda: require("rdkit.Chem"))]))
""",
        fake=root,
    )
    assert rep[0]["code"] == "MISSING_OPTIONAL_BACKEND"
    assert "import raised RuntimeError" in rep[0]["message"] and "oin_smiles" in rep[0]["fix"]
    assert rep[1]["code"] == "MISSING_OPTIONAL_BACKEND" and "not installed" in rep[1]["message"]
    assert "rdkit" in rep[1]["fix"]


def test_require_returns_the_module_and_caches_nothing(tmp_path):
    root = tmp_path / "fakes"
    make_fake(root, "rdkit", "X = 1\n")
    out = run_json(
        """
        import json, sys
        from eta_chemkit.adapters._backend import require
        first = require("rdkit")
        del sys.modules["rdkit"]
        second = require("rdkit")
        print(json.dumps([first.X, first is second]))
        """,
        fake=root,
    )
    assert out == [1, False]


# ---- the argument checks run before any import (§5.3) ----------------------------------

CHECKS = [
    ("from_smiles", "adapters.from_smiles(5)", "INVALID_ADAPTER_INPUT"),
    ("from_smiles", "adapters.from_smiles('C', embed_3d='yes')", "INVALID_ADAPTER_INPUT"),
    ("from_smiles", "adapters.from_smiles('C', embed_3d=1)", "INVALID_ADAPTER_INPUT"),
    ("from_smiles", "adapters.from_smiles('C', seed='1')", "INVALID_ADAPTER_INPUT"),
    ("from_smiles", "adapters.from_smiles('C', seed=True)", "INVALID_ADAPTER_INPUT"),
    ("from_smiles", "adapters.from_smiles('C', seed=-1)", "INVALID_ADAPTER_INPUT"),
    ("from_smiles", "adapters.from_smiles('C', seed=2**31)", "INVALID_ADAPTER_INPUT"),
    ("from_smiles", "adapters.from_smiles('C', seed=2**31 - 1)", "MISSING_OPTIONAL_BACKEND"),
    ("from_smiles", "adapters.from_smiles('C', seed=0)", "MISSING_OPTIONAL_BACKEND"),
    ("from_smiles", "adapters.from_smiles('')", "INVALID_SMILES"),
    ("from_smiles", "adapters.from_smiles('C' * 100001)", "INVALID_SMILES"),
    ("from_smiles", "adapters.from_smiles('C' * 100000)", "MISSING_OPTIONAL_BACKEND"),
    ("from_smiles", "adapters.from_smiles('C>C')", "INVALID_SMILES"),
    ("from_smiles", "adapters.from_smiles('', embed_3d='x')", "INVALID_ADAPTER_INPUT"),
    ("from_rdkit_mol", "adapters.from_rdkit_mol(object(), conf_id='0')", "INVALID_ADAPTER_INPUT"),
    ("from_rdkit_mol", "adapters.from_rdkit_mol(object(), conf_id=True)", "INVALID_ADAPTER_INPUT"),
    ("from_rdkit_mol", "adapters.from_rdkit_mol(object(), conf_id=-1)", "MISSING_OPTIONAL_BACKEND"),
    ("to_rdkit_mol", "adapters.to_rdkit_mol('not an asset')", "INVALID_ADAPTER_INPUT"),
    ("to_rdkit_mol", "adapters.to_rdkit_mol(None)", "INVALID_ADAPTER_INPUT"),
]


def test_argument_checks_run_before_the_backend_is_required():
    rows = json.dumps([[f, c, want] for f, c, want in CHECKS])
    out = run_json(
        PRELUDE
        + REPORT
        + f"""
sys.modules["rdkit"] = None
rows = json.loads({rows!r})
print(json.dumps([[c, want, report(lambda c=c: eval(c))["code"]] for f, c, want in rows]))
"""
    )
    bad = [row for row in out if row[1] != row[2]]
    assert not bad, bad


def test_a_long_smiles_is_capped_in_the_message():
    rep = run_json(
        PRELUDE
        + REPORT
        + """
long = "C" * 100001 + ">"
r = report(lambda: adapters.from_smiles(long))
print(json.dumps(r))
"""
    )
    assert rep["code"] == "INVALID_SMILES"
    assert "100002" in rep["message"]
    assert len(rep["message"]) < 1000


def test_a_smiles_with_a_gt_sign_is_capped_and_its_length_is_given():
    rep = run_json(
        PRELUDE
        + REPORT
        + "print(json.dumps(report(lambda: adapters.from_smiles('C>' + 'C' * 500))))\n"
    )
    assert rep["code"] == "INVALID_SMILES"
    assert "502" in rep["message"]
    assert "C" * 201 not in rep["message"]


# ---- past the checks: a benign fake rdkit without the submodules the conversion needs ------


def test_with_a_benign_backend_the_conversions_name_the_missing_submodule_and_to_rdkit_mol_checks_its_type_first(
    tmp_path,
):
    """OPR.0.6.0.3: from_* go on to need rdkit.Chem.rdCIPLabeler and friends; a fake without them fails closed.

    ``to_rdkit_mol`` (built in OPR.0.6.0.4) checks its argument's type before it imports anything, so a
    non-asset is ``INVALID_ADAPTER_INPUT`` even here; nothing in this test needs rdkit.
    """
    root = make_fake(tmp_path / "fakes", "rdkit", "")
    (root / "rdkit" / "Chem.py").write_text("class Mol:\n    pass\n")
    rep = run_json(
        PRELUDE
        + REPORT
        + """
from rdkit.Chem import Mol
print(json.dumps([
    report(lambda: adapters.from_smiles("CC")),
    report(lambda: adapters.from_rdkit_mol(Mol())),
    report(lambda: adapters.to_rdkit_mol('not an asset')),
    report(lambda: adapters.from_rdkit_mol(object())),
]))
""",
        fake=root,
    )
    assert [r["code"] for r in rep] == [
        "MISSING_OPTIONAL_BACKEND",
        "MISSING_OPTIONAL_BACKEND",
        "INVALID_ADAPTER_INPUT",
        "INVALID_ADAPTER_INPUT",
    ]
    assert all("rdkit.Chem.rdCIPLabeler" in r["message"] for r in rep[:2])
    assert "ChemicalAsset" in rep[2]["message"]
    assert all(r["cause"] == "None" for r in rep)


# ---- the package surface and US9 -------------------------------------------------------


def test_all_dir_and_unknown_names():
    out = run_json(
        """
        import json
        from eta_chemkit import adapters
        try:
            adapters.nope
        except AttributeError:
            missing = True
        print(json.dumps([adapters.__all__, dir(adapters), missing]))
        """
    )
    assert out[0] == ["from_rdkit_mol", "from_smiles", "to_rdkit_mol"]
    assert out[1] == sorted(out[0])
    assert out[2] is True


def test_oin_is_deferred_and_the_package_says_so():
    assert importlib.util.find_spec("eta_chemkit.adapters") is not None
    assert importlib.util.find_spec("eta_chemkit.adapters.oin_adapter") is None
    base = Path(importlib.util.find_spec("eta_chemkit.adapters").origin).parent
    assert not list(base.glob("oin*"))
    doc = (base / "__init__.py").read_text().split('"""')[1]
    assert "OIN-SMILES" in doc and "deferred" in doc
