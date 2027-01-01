"""The ``eta-chem`` parser, its framework-neutral command spec and the exit mapping.

``COMMANDS`` says what each command takes, in plain frozen dataclasses with no argparse in them
(mission release-0.7.0 R14): ``build_parser`` reads it, and so will the API-reference generator.
Swapping the front end for another framework means replacing ``build_parser`` only.

This module imports the standard library and ``eta_chemkit.cli._io`` at module level, nothing else:
``--help`` and ``--version`` load no numpy, pydantic or ``eta_chemkit`` subpackage (R10). The
commands load lazily from ``eta_chemkit.cli._commands`` once the arguments have parsed.

Exit codes (section 5.3): 0 and 1 carry the command's model; 2 is a usage error (argv shape
only, R6); 3 a ``ChemKitError`` or an input or environment fault (R3); 4 a requested write failed
after the result existed (R1 (d)); 70 an unexpected exception; 129, 130 and 143 SIGHUP, SIGINT and
SIGTERM (R2); 141 stdout closed.
"""

from __future__ import annotations

import argparse
import importlib
import signal
import sys
import traceback
from dataclasses import dataclass

from eta_chemkit import __version__
from eta_chemkit.cli import _io

PROG = "eta-chem"

# Literal choices (R10): never derived from the API at import time. A test compares them to it.
PROFILE_CHOICES = ("organic", "organometallic", "ts_guess")
ENGINE_CHOICES = ("xtb", "pyscf", "mace", "uma")
MODE_CHOICES = ("double", "single")

EXIT_OK = 0
EXIT_NO = 1
EXIT_USAGE = 2
EXIT_ERROR = 3
EXIT_WRITE = 4
EXIT_BUG = 70
EXIT_SIGINT = 130
EXIT_PIPE = 141


class _Terminated(BaseException):
    """SIGTERM or SIGHUP, raised in ``main``'s thread so the runner's ``finally`` kills the engine's
    process group and removes its scratch before ``main`` returns ``128 + signum`` (R2). A
    ``BaseException``, like ``KeyboardInterrupt``: no ``except Exception`` can swallow it."""

    def __init__(self, signum: int) -> None:
        super().__init__(signum)
        self.signum = signum


def _raise_terminated(signum: int, frame: object) -> None:
    raise _Terminated(signum)


_TERMINATING = (signal.SIGTERM, signal.SIGHUP)


@dataclass(frozen=True)
class Arg:
    """A positional argument. ``type`` is one of str, int, float, int_pair, int_quad."""

    name: str
    metavar: str
    help: str
    type: str = "str"
    choices: tuple[str, ...] | None = None


@dataclass(frozen=True)
class Opt:
    """An option. ``kind`` is ``value``, ``flag`` (a boolean) or ``append`` (repeatable).

    ``exclusive`` names the mutually exclusive groups the option belongs to (at most one option of
    a group may be given); ``engines`` lists the engines an option applies to (empty: all).
    """

    flag: str
    help: str
    kind: str = "value"
    type: str = "str"
    default: object = None
    choices: tuple[str, ...] | None = None
    required: bool = False
    exclusive: tuple[str, ...] = ()
    engines: tuple[str, ...] = ()
    metavar: str | None = None

    @property
    def dest(self) -> str:
        return self.flag.lstrip("-").replace("-", "_")


@dataclass(frozen=True)
class Command:
    path: tuple[str, ...]
    summary: str
    args: tuple[Arg, ...] = ()
    options: tuple[Opt, ...] = ()

    @property
    def handler(self) -> str:
        """The name of the function in ``eta_chemkit.cli._commands``."""
        return "_".join(self.path)


_JSON = Opt("--json", "Write exactly one JSON document to stdout (exit 2 writes none).", "flag")
_FORCE = Opt("--force", "Replace an existing output file.", "flag")

COMMANDS: tuple[Command, ...] = (
    Command(
        ("validate",),
        "Check one structure with the pre-flight validator; exit 0 if it passed, 1 if not.",
        args=(Arg("input", "IN", "XYZ file to check."),),
        options=(
            Opt(
                "--profile",
                "Validation profile (default: organic).",
                default="organic",
                choices=PROFILE_CHOICES,
            ),
            Opt(
                "--active-bond",
                "Atom pair I,J (0-based) that is forming or breaking; repeatable.",
                "append",
                "int_pair",
                metavar="I,J",
            ),
            _JSON,
        ),
    ),
    Command(
        ("diff",),
        "Compare the bonding of two structures; exit 1 if the chemistry changed, else 0.",
        args=(
            Arg("before", "BEFORE", "XYZ file before the change."),
            Arg("after", "AFTER", "XYZ file after the change."),
        ),
        options=(_JSON,),
    ),
    Command(
        ("align",),
        "Superimpose one structure on another (Kabsch) and report the result.",
        args=(
            Arg("mobile", "MOBILE", "XYZ file to move."),
            Arg("reference", "REFERENCE", "XYZ file to move onto."),
        ),
        options=(
            Opt("--out", "Write the aligned structure to this XYZ file.", metavar="F"),
            _FORCE,
            _JSON,
        ),
    ),
    Command(
        ("scan", "dihedral"),
        "Rotate one dihedral through a range of targets and report every frame.",
        args=(Arg("input", "IN", "XYZ file to scan."),),
        options=(
            Opt(
                "--atoms",
                "The four atoms I,J,K,L (0-based) that define the dihedral.",
                type="int_quad",
                required=True,
                metavar="I,J,K,L",
            ),
            Opt("--start", "First target, degrees.", type="float", required=True, metavar="S"),
            Opt("--end", "Last target, degrees.", type="float", required=True, metavar="E"),
            Opt("--step", "Step between targets, degrees.", type="float", required=True, metavar="D"),
            Opt(
                "--mode",
                "How the rotation is shared (default: double). "
                "`double`: side A (atoms on i's side) rotates by -\u0394/2 and side B by "
                "+\u0394/2; `single`: only side B rotates by \u0394. This is the SDK's `mode`, "
                "not the double-ended Z-matrix builder.",
                default="double",
                choices=MODE_CHOICES,
            ),
            Opt("--out-dir", "Write frame_0000.xyz, ... into this directory.", metavar="DIR"),
            _FORCE,
            _JSON,
        ),
    ),
    Command(
        ("zmat", "convert"),
        "Convert an XYZ file to a Z-matrix (JSON), or a Z-matrix JSON file back to XYZ.",
        args=(Arg("input", "IN", "XYZ file, or with --to-xyz the ZMatrixOutput JSON file."),),
        options=(
            Opt("--to-zmat", "XYZ to Z-matrix (the default).", "flag", exclusive=("direction",)),
            Opt(
                "--to-xyz",
                "Z-matrix JSON (a ZMatrixOutput file) to XYZ.",
                "flag",
                exclusive=("direction",),
            ),
            _JSON,
        ),
    ),
    Command(
        ("run",),
        "Run an external engine on one structure and report the record; exit 0 only if CONVERGED.",
        args=(
            Arg("engine", "ENGINE", "Engine to run.", choices=ENGINE_CHOICES),
            Arg("input", "IN", "XYZ file to run."),
        ),
        options=(
            Opt("--task", "Task (default: opt for xtb, energy for pyscf).", metavar="T"),
            Opt("--executable", "Path to the xtb executable.", engines=("xtb",), metavar="P"),
            Opt("--python", "Path to the Python that has PySCF.", engines=("pyscf",), metavar="P"),
            Opt(
                "--profile",
                "Pre-flight profile (default: organic).",
                choices=PROFILE_CHOICES,
                exclusive=("preflight",),
            ),
            Opt(
                "--no-preflight",
                "Skip the pre-flight check.",
                "flag",
                exclusive=("preflight", "bonds"),
            ),
            Opt(
                "--active-bond",
                "Atom pair I,J (0-based) that is forming or breaking; repeatable.",
                "append",
                "int_pair",
                exclusive=("bonds",),
                metavar="I,J",
            ),
            Opt("--timeout", "Wall-clock limit, seconds.", type="float", metavar="S"),
            Opt("--threads", "CPU threads for the engine.", type="int", metavar="N"),
            Opt("--gfn", "xtb GFN level.", type="int", engines=("xtb",), metavar="N"),
            Opt("--opt-level", "xtb optimisation level.", engines=("xtb",), metavar="L"),
            Opt("--method", "PySCF method.", engines=("pyscf",), metavar="M"),
            Opt("--basis", "PySCF basis set.", engines=("pyscf",), metavar="B"),
            Opt("--xc", "PySCF exchange-correlation functional.", engines=("pyscf",), metavar="X"),
            Opt("--record", "Append the record to this JSON Lines file.", metavar="LOG.jsonl"),
            Opt("--out", "Write the output structure to this XYZ file.", metavar="F"),
            _FORCE,
            _JSON,
        ),
    ),
)

GROUP_HELP = {
    "scan": "Scan a coordinate of one structure.",
    "zmat": "Z-matrix conversion.",
}


def _int_pair(text: str) -> tuple[int, int]:
    parts = text.split(",")
    try:
        if len(parts) == 2:
            return int(parts[0]), int(parts[1])
    except ValueError:
        pass
    raise argparse.ArgumentTypeError(f"expected two integers I,J, got {text!r}")


def _int_quad(text: str) -> tuple[int, int, int, int]:
    parts = text.split(",")
    try:
        if len(parts) == 4:
            return int(parts[0]), int(parts[1]), int(parts[2]), int(parts[3])
    except ValueError:
        pass
    raise argparse.ArgumentTypeError(f"expected four integers I,J,K,L, got {text!r}")


_CONVERTERS = {
    "str": str,
    "int": int,
    "float": float,
    "int_pair": _int_pair,
    "int_quad": _int_quad,
}


def _join_negative_numbers(argv: list[str]) -> list[str]:
    """Write ``--start -1e1`` as ``--start=-1e1``, for the options that take numbers.

    argparse reads ``-1e1``, ``-inf`` and ``-1,0,1,3`` as options (only plain ``-5`` or ``-.5``
    count as a number to it), so a negative value given as a separate argument would be a usage
    error instead of the API's own code (R6). A float option takes one number, a pair or quad
    option a comma list of integers; anything else is left for argparse to refuse. Joining the
    two uses argparse's own documented ``--flag=value`` form; a value that is not a number, and
    everything after ``--``, is left as it is.
    """
    flags = {
        opt.flag
        for spec in COMMANDS
        for opt in spec.options
        if opt.type in ("float", "int_pair", "int_quad")
    }
    floats = {opt.flag for spec in COMMANDS for opt in spec.options if opt.type == "float"}
    joined: list[str] = []
    k = 0
    while k < len(argv):
        token = argv[k]
        if token == "--":
            joined.extend(argv[k:])
            break
        nxt = argv[k + 1] if k + 1 < len(argv) else None
        if token in flags and nxt is not None and nxt.startswith("-") and nxt != "--":
            try:
                for part in nxt.split(","):  # a number, or a comma list of integers (I,J or I,J,K,L)
                    (float if token in floats else int)(part)
            except ValueError:
                pass
            else:
                joined.append(f"{token}={nxt}")
                k += 2
                continue
        joined.append(token)
        k += 1
    return joined


def _new_parser(*args: object, **kwargs: object) -> argparse.ArgumentParser:
    return argparse.ArgumentParser(*args, allow_abbrev=False, **kwargs)  # type: ignore[arg-type]


def build_parser() -> tuple[argparse.ArgumentParser, dict[tuple[str, ...], argparse.ArgumentParser]]:
    """The argparse parser for ``COMMANDS``, and each command's own parser by path."""
    parser = _new_parser(prog=PROG, description="Deterministic ChemKit commands over XYZ files.")
    parser.add_argument("--version", action="version", version=__version__)
    top = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    groups: dict[str, argparse._SubParsersAction] = {}
    leaves: dict[tuple[str, ...], argparse.ArgumentParser] = {}
    for spec in COMMANDS:
        host = top
        if len(spec.path) == 2:
            group = spec.path[0]
            if group not in groups:
                holder = top.add_parser(
                    group,
                    help=GROUP_HELP[group],
                    description=GROUP_HELP[group],
                    allow_abbrev=False,
                )
                groups[group] = holder.add_subparsers(
                    dest=f"{group}_command", required=True, metavar="COMMAND"
                )
            host = groups[group]
        leaf = host.add_parser(
            spec.path[-1], help=spec.summary, description=spec.summary, allow_abbrev=False
        )
        leaf.set_defaults(_path=spec.path)
        for arg in spec.args:
            leaf.add_argument(
                arg.name,
                metavar=arg.metavar,
                help=arg.help,
                type=_CONVERTERS[arg.type],
                choices=arg.choices,
            )
        for opt in spec.options:
            if opt.kind == "flag":
                leaf.add_argument(opt.flag, action="store_true", help=opt.help)
                continue
            leaf.add_argument(
                opt.flag,
                dest=opt.dest,
                action="append" if opt.kind == "append" else "store",
                type=_CONVERTERS[opt.type],
                default=opt.default,
                choices=opt.choices,
                required=opt.required,
                metavar=opt.metavar,
                help=opt.help,
            )
        leaves[spec.path] = leaf
    return parser, leaves


def _given(opt: Opt, ns: argparse.Namespace) -> bool:
    value = getattr(ns, opt.dest)
    return bool(value) if opt.kind == "flag" else value is not None


def _check_shape(spec: Command, leaf: argparse.ArgumentParser, ns: argparse.Namespace) -> None:
    """The argv-shape rules argparse cannot state: exclusive groups and engine-only options (R6)."""
    groups: dict[str, list[Opt]] = {}
    for opt in spec.options:
        for name in opt.exclusive:
            groups.setdefault(name, []).append(opt)
    for members in groups.values():
        given = [opt for opt in members if _given(opt, ns)]
        if len(given) > 1:
            leaf.error(f"argument {given[1].flag}: not allowed with argument {given[0].flag}")
    engine = getattr(ns, "engine", None)
    for opt in spec.options:
        if opt.engines and _given(opt, ns) and engine not in opt.engines:
            leaf.error(f"argument {opt.flag}: only for {' or '.join(opt.engines)}, not {engine}")


def _exit_status(code: object) -> int:
    if code is None:
        return EXIT_OK
    if isinstance(code, int):
        return code
    print(code, file=sys.stderr)
    return EXIT_NO


def _report_error(err: BaseException, as_json: bool) -> int:
    """Exit 3: the ``ErrorPayload`` on stdout under ``--json``, else ``[CODE] message`` on stderr."""
    if as_json:
        payload = err.payload  # type: ignore[attr-defined]
        safe = _io.clean(payload.message)
        if safe != payload.message:
            payload = payload.model_copy(update={"message": safe})
        return EXIT_ERROR if _io.emit(payload) else EXIT_PIPE
    print(_io.clean(str(err)), file=sys.stderr)
    return EXIT_ERROR


def _perform_writes(result: _io.CommandResult) -> tuple[list[str], list[str]]:
    """Run the pending writes; return the labels done and the stderr line of each failure (R1 (d))."""
    done: list[str] = []
    failed: list[str] = []
    for label, write in result.writes:
        try:
            write()
        except OSError as exc:
            failed.append(
                _io.clean(f"[IO_ERROR] cannot write {label}: {exc.strerror or type(exc).__name__}")
            )
        except Exception as exc:
            err = _io.as_chemkit_error(exc)
            if err is None:
                raise
            failed.append(_io.clean(str(err)))
        else:
            done.append(label)
    return done, failed


def _finish(result: _io.CommandResult, as_json: bool) -> int:
    done, failed = _perform_writes(result)
    for line in failed:
        print(line, file=sys.stderr)
    if failed and done:
        print(_io.clean("already written: " + ", ".join(done)), file=sys.stderr)
    if as_json:
        if result.model is None:
            raise RuntimeError("the command returned no model under --json")
        ok = _io.emit(result.model)
    else:
        text = result.text
        if text is None:
            text = result.model.model_dump_json(indent=2) + "\n" if result.model is not None else ""
        ok = _io.emit(text) if text else True
    if not ok:
        return EXIT_PIPE
    return EXIT_WRITE if failed else result.exit_code


def _dispatch(spec: Command, ns: argparse.Namespace) -> int:
    as_json = bool(getattr(ns, "json", False))
    try:
        commands = importlib.import_module("eta_chemkit.cli._commands")
        result = getattr(commands, spec.handler)(ns)
        return _finish(result, as_json)
    except MemoryError:
        return _report_error(_io.chemkit_error("RUNTIME_ERROR", "out of memory"), as_json)
    except Exception as exc:
        err = _io.as_chemkit_error(exc)
        if err is not None:
            return _report_error(err, as_json)
        traceback.print_exc()
        return EXIT_BUG


def _flushed(status: int) -> int:
    """Flush what argparse wrote through ``sys.stdout`` (help, version) while a closed pipe can still
    be reported: left to interpreter shutdown it would exit 120 (R3 (7))."""
    try:
        sys.stdout.flush()
    except BrokenPipeError:
        _io.silence_stdout()
        return EXIT_PIPE
    return status


def main(argv: list[str] | None = None) -> int:
    """Run one ``eta-chem`` command and return its exit status (never raises ``SystemExit``).

    SIGTERM and SIGHUP are handled only while this function runs; the handlers in place before are
    restored on every way out (R2).
    """
    _io.setup_streams()
    previous: dict[int, object] = {}
    try:
        for signum in _TERMINATING:
            try:
                previous[signum] = signal.signal(signum, _raise_terminated)
            except ValueError:  # not the main thread: nothing to install
                break
        return _main(argv)
    except _Terminated as exc:
        print(f"terminated by {signal.Signals(exc.signum).name}", file=sys.stderr)
        return 128 + exc.signum
    except KeyboardInterrupt:
        return EXIT_SIGINT
    finally:
        for signum, handler in previous.items():
            signal.signal(signum, handler)  # type: ignore[arg-type]


def _main(argv: list[str] | None) -> int:
    try:
        parser, leaves = build_parser()
        try:
            ns = parser.parse_args(_join_negative_numbers(list(sys.argv[1:] if argv is None else argv)))
            spec = next(c for c in COMMANDS if c.path == ns._path)
            _check_shape(spec, leaves[spec.path], ns)
        except SystemExit as exc:
            return _flushed(_exit_status(exc.code))
        return _flushed(_dispatch(spec, ns))
    except BrokenPipeError:
        _io.silence_stdout()
        return EXIT_PIPE
