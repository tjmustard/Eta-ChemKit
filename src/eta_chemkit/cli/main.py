"""The ``eta-chem`` front end, its framework-neutral command spec and the exit mapping.

``COMMANDS`` says what each command takes, in plain frozen dataclasses with no framework in them
(mission release-0.7.0 R14): ``build_app`` reads it to build the Typer app, and so will the
API-reference generator. The front end is Typer, behind the optional ``[cli]`` extra (TJ Q-1 A,
R23); without it ``main`` reports ``MISSING_OPTIONAL_BACKEND`` (exit 3). Typer runs in
non-standalone mode and only parses: ``main`` owns every exit.

This module imports the standard library and ``eta_chemkit.cli._io`` at module level, nothing else
(typer is imported inside ``main``): ``--help`` and ``--version`` load no numpy, pydantic or
``eta_chemkit`` subpackage (R10). The commands load lazily from ``eta_chemkit.cli._commands``
once the arguments have parsed.

Exit codes (section 5.3): 0 and 1 carry the command's model; 2 is a usage error (argv shape
only, R6); 3 a ``ChemKitError`` or an input or environment fault (R3); 4 a requested write failed
after the result existed (R1 (d)); 70 an unexpected exception; 129, 130 and 143 SIGHUP, SIGINT and
SIGTERM (R2); 141 stdout closed.
"""

from __future__ import annotations

import importlib
import signal
import sys
import traceback
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Annotated, Any, Literal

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
            Opt(
                "--step", "Step between targets, degrees.", type="float", required=True, metavar="D"
            ),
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
    raise ValueError(f"expected two integers I,J, got {text!r}")


def _int_quad(text: str) -> tuple[int, int, int, int]:
    parts = text.split(",")
    try:
        if len(parts) == 4:
            return int(parts[0]), int(parts[1]), int(parts[2]), int(parts[3])
    except ValueError:
        pass
    raise ValueError(f"expected four integers I,J,K,L, got {text!r}")


# type name -> (annotation, parser); a parser is used only where Typer has no type of its own
_TYPES: dict[str, tuple[Any, Any]] = {
    "str": (str, None),
    "int": (int, None),
    "float": (float, None),
    "int_pair": (str, _int_pair),
    "int_quad": (str, _int_quad),
}


def _annotation(type_name: str, choices: tuple[str, ...] | None) -> tuple[Any, Any]:
    if choices:
        return Literal[choices], None  # type: ignore[valid-type]
    return _TYPES[type_name]


def _version_callback(value: bool) -> None:
    import typer

    if value:
        typer.echo(__version__)
        raise typer.Exit()


def build_app(sink: dict[str, Any] | None = None) -> Any:
    """The Typer app for ``COMMANDS`` (Typer's public API only; ``typer`` imported here).

    Running a command's function only records ``path`` and ``values`` in ``sink`` after the shape
    rules (R6) pass; ``main`` dispatches once Typer has returned, so the command never runs inside
    the framework and no framework exit or interrupt handling touches it.
    """
    import inspect

    import typer

    if sink is None:
        sink = {}
    app = typer.Typer(
        name=PROG,
        add_completion=False,
        rich_markup_mode=None,
        pretty_exceptions_enable=False,
        no_args_is_help=False,
        help="Deterministic ChemKit commands over XYZ files.",
    )

    def _root(version: bool = False) -> None:
        return None

    # Real annotation objects, not the strings ``from __future__ import annotations`` leaves.
    _root.__annotations__ = {
        "version": Annotated[
            bool,
            typer.Option(
                "--version",
                callback=_version_callback,
                is_eager=True,
                help="Show the version and exit.",
            ),
        ],
        "return": None,
    }
    app.callback()(_root)

    groups: dict[str, Any] = {}
    for spec in COMMANDS:
        host = app
        if len(spec.path) == 2:
            group = spec.path[0]
            if group not in groups:
                groups[group] = typer.Typer(
                    name=group,
                    add_completion=False,
                    rich_markup_mode=None,
                    pretty_exceptions_enable=False,
                    no_args_is_help=False,
                    help=GROUP_HELP[group],
                )
                app.add_typer(groups[group], name=group, help=GROUP_HELP[group])
            host = groups[group]
        host.command(name=spec.path[-1], help=spec.summary)(_leaf(spec, sink, inspect, typer))
    return app


def _leaf(spec: Command, sink: dict[str, Any], inspect: Any, typer: Any) -> Any:
    """One command's function, its signature and annotations built from ``spec``."""
    params = [
        inspect.Parameter("ctx", inspect.Parameter.POSITIONAL_OR_KEYWORD, annotation=typer.Context)
    ]
    for arg in spec.args:
        kind, parser = _annotation(arg.type, arg.choices)
        params.append(
            inspect.Parameter(
                arg.name,
                inspect.Parameter.KEYWORD_ONLY,
                annotation=Annotated[
                    kind, typer.Argument(metavar=arg.metavar, help=arg.help, parser=parser)
                ],
            )
        )
    for opt in spec.options:
        if opt.kind == "flag":
            annotation: Any = Annotated[bool, typer.Option(opt.flag, help=opt.help)]
            default: Any = False
        else:
            kind, parser = _annotation(opt.type, opt.choices)
            if opt.kind == "append":
                kind = list[kind]  # type: ignore[valid-type]
            annotation = Annotated[
                kind,
                typer.Option(opt.flag, metavar=opt.metavar, help=opt.help, parser=parser),
            ]
            default = inspect.Parameter.empty if opt.required else opt.default
        params.append(
            inspect.Parameter(
                opt.dest, inspect.Parameter.KEYWORD_ONLY, default=default, annotation=annotation
            )
        )

    def leaf(ctx: Any, **values: Any) -> None:  # annotations replaced below
        for opt in spec.options:
            if opt.kind == "append":
                values[opt.dest] = list(values[opt.dest]) if values[opt.dest] else None
        _check_shape(spec, ctx, values)
        sink["path"] = spec.path
        sink["values"] = values

    leaf.__signature__ = inspect.Signature(params)  # type: ignore[attr-defined]
    leaf.__annotations__ = {p.name: p.annotation for p in params}
    leaf.__name__ = "_".join(spec.path)
    return leaf


def _given(opt: Opt, values: dict[str, Any]) -> bool:
    value = values[opt.dest]
    return bool(value) if opt.kind == "flag" else value is not None


def _check_shape(spec: Command, ctx: Any, values: dict[str, Any]) -> None:
    """The argv-shape rules a framework cannot state: exclusive groups and engine-only options (R6)."""
    groups: dict[str, list[Opt]] = {}
    for opt in spec.options:
        for name in opt.exclusive:
            groups.setdefault(name, []).append(opt)
    for members in groups.values():
        given = [opt for opt in members if _given(opt, values)]
        if len(given) > 1:
            ctx.fail(f"argument {given[1].flag}: not allowed with argument {given[0].flag}")
    engine = values.get("engine")
    for opt in spec.options:
        if opt.engines and _given(opt, values) and engine not in opt.engines:
            ctx.fail(f"argument {opt.flag}: only for {' or '.join(opt.engines)}, not {engine}")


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


def _dispatch(spec: Command, values: dict[str, Any]) -> int:
    as_json = bool(values.get("json", False))
    try:
        commands = importlib.import_module("eta_chemkit.cli._commands")
        result = getattr(commands, spec.handler)(SimpleNamespace(**values))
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
    """Flush what the framework wrote through ``sys.stdout`` (help, version) while a closed pipe can
    still be reported: left to interpreter shutdown it would exit 120 (R3 (7))."""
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


def _missing_backend(exc: Exception, argv: list[str]) -> int:
    """No Typer (absent, or its import raised anything): one error, exit 3 (R23, US16).

    The message names the exception type only, never its text or a path.
    """
    err = _io.chemkit_error(
        "MISSING_OPTIONAL_BACKEND",
        f"typer is not available ({type(exc).__name__}): install the optional extra, "
        "pip install 'eta-chemkit[cli]'",
        suggested_fix="pip install 'eta-chemkit[cli]'",
    )
    return _report_error(err, "--json" in argv)


class _PipeClosed(BaseException):
    """The reader of stdout went away while the framework was writing (help, version)."""


class _GuardedStdout:
    """A stand-in for ``sys.stdout`` while the framework runs: a closed pipe surfaces as
    ``_PipeClosed``, which the framework's own ``OSError`` handling (it would exit 1) cannot catch."""

    def __init__(self, real: Any) -> None:
        self._real = real

    def write(self, text: str) -> int:
        try:
            return self._real.write(text)
        except BrokenPipeError:
            raise _PipeClosed from None

    def flush(self) -> None:
        try:
            self._real.flush()
        except BrokenPipeError:
            raise _PipeClosed from None

    def __getattr__(self, name: str) -> Any:
        return getattr(self._real, name)


def _value_ok(type_name: str, choices: tuple[str, ...] | None, text: str) -> bool:
    """Whether ``text`` is a value ``COMMANDS`` accepts: its own converter and its literal choices.

    A negative number is a value (``-inf``, ``-1,0,1,3``); whether the API accepts it is judged later.
    """
    if choices is not None and text not in choices:
        return False
    try:
        converter = {"int": int, "float": float, "int_pair": _int_pair, "int_quad": _int_quad}
        if type_name in converter:
            converter[type_name](text)
    except ValueError:
        return False
    return True


class _BadValue(list):
    """``argv`` without its ``--help``, for a request whose option value or positional ``COMMANDS``
    refuses: click would end at the eager ``--help`` before converting any value, so the framework
    parses the rest instead and reports the value as the usage error it is."""


def _help_text(command: Any, argv: list[str]) -> str | list[str] | None:
    """The framework's help for the command ``argv`` names, when ``argv`` asks for ``--help`` and
    everything before it is valid; otherwise ``None`` and the framework parses ``argv`` itself.

    Typer 0.35 imports pydantic the first time it processes any command parameter (its coercion
    layer), which would put pydantic in the process for ``<command> --help`` (R10). Reading the
    help from the command object processes none, so the import budget holds. The first ``--help``
    wins, as it did under argparse, but only after a walk of the tokens before it, stdlib only:

    - each must be a known command of the node reached so far, or an option of that node (a flag,
      ``--opt=value``, or an option with its value token, which must come before ``--help``);
    - each option value and each positional is checked with ``COMMANDS``' own converter and literal
      choices (``_value_ok``), the ones the parse uses, so a bad value is a usage error;
    - an unknown command, or an unknown or dangling option, returns ``None`` (the framework's own
      parse reports it before its eager ``--help``); a bad value returns ``_BadValue`` (see there);
    - ``--version`` before ``--help`` returns ``None`` too, so the framework prints the version.

    Not checked (argparse did not either, ``--help`` ends the parse first): required options and
    arguments, the exclusive groups and engine-only rules of R6 (``_check_shape``), and extra
    positionals.
    """
    import typer

    tokens = argv[: argv.index("--")] if "--" in argv else argv
    if "--help" not in tokens:
        return None
    end = tokens.index("--help")
    ctx = typer.Context(command, info_name=PROG)
    node = command
    path: list[str] = []
    spec: Command | None = None
    positional = 0
    k = 0
    while k < end:
        token = tokens[k]
        k += 1
        if token.startswith("-") and token != "-":
            flag, joined, value = token.partition("=")
            if flag == "--version" and spec is None:
                return None
            param = next(
                (
                    p
                    for p in getattr(node, "params", ())
                    if getattr(p, "param_type_name", "") == "option"
                    and flag in (*p.opts, *p.secondary_opts)
                    and flag != "--help"
                ),
                None,
            )
            if param is None:  # unknown here
                return None
            if getattr(param, "is_flag", False):
                if joined:
                    return None
                continue
            if not joined:  # the value is the next token, and it must come before --help
                if k >= end:
                    return None
                value = tokens[k]
                k += 1
            opt = next((o for o in spec.options if o.flag == flag), None) if spec else None
            if opt is None:
                return None
            if not _value_ok(opt.type, opt.choices, value):
                return _BadValue(tokens[:end] + argv[end + 1 :])
            continue
        children = getattr(node, "commands", None)
        if children is not None:
            child = children.get(token)
            if child is None:
                return None
            node = child
            path.append(token)
            ctx = typer.Context(node, info_name=token, parent=ctx)
            spec = next((c for c in COMMANDS if c.path == tuple(path)), None)
            continue
        if spec is not None and positional < len(spec.args):  # a leaf's positional
            arg = spec.args[positional]
            if not _value_ok(arg.type, arg.choices, token):
                return _BadValue(tokens[:end] + argv[end + 1 :])
        positional += 1
    return node.get_help(ctx) + "\n"


def _parse(argv: list[str]) -> tuple[int, dict[str, Any]]:
    """Run the Typer app over ``argv`` in non-standalone mode; return its status and what it parsed."""
    import typer
    import typer.main

    sink: dict[str, Any] = {}
    command = typer.main.get_command(build_app(sink))
    real = sys.stdout
    sys.stdout = _GuardedStdout(real)  # type: ignore[assignment]
    try:
        text = _help_text(command, argv)
        if isinstance(text, str):
            typer.echo(text, nl=False)
            return EXIT_OK, {}
        rejected = isinstance(text, _BadValue)
        status = command.main(
            args=list(text) if rejected else argv, prog_name=PROG, standalone_mode=False
        )
        if rejected:  # the framework accepted what COMMANDS refused: still a usage error
            typer.echo("Usage: eta-chem ...\nError: invalid value before --help.", err=True)
            return EXIT_USAGE, {}
    except typer.Abort:
        return EXIT_SIGINT, {}
    except (typer.Exit, SystemExit) as exc:
        return int(getattr(exc, "exit_code", getattr(exc, "code", 0)) or 0), {}
    except Exception as exc:
        if callable(getattr(exc, "show", None)) and hasattr(exc, "exit_code"):
            exc.show()  # a usage error: usage and the reason on stderr, nothing on stdout
            return int(exc.exit_code), {}  # type: ignore[attr-defined]
        raise
    finally:
        sys.stdout = real
    return (status if isinstance(status, int) else EXIT_OK), sink


def _main(argv: list[str] | None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        import typer  # noqa: F401
        import typer.main  # noqa: F401
    except Exception as exc:  # absent, or anything its import raises (US16)
        return _missing_backend(exc, args)
    try:
        try:
            status, parsed = _parse(args)
        except _PipeClosed:
            _io.silence_stdout()
            return EXIT_PIPE
        if not parsed:  # help, version or a usage error: the framework has said it
            return _flushed(status)
        spec = next(c for c in COMMANDS if c.path == parsed["path"])
        return _flushed(_dispatch(spec, parsed["values"]))
    except BrokenPipeError:
        _io.silence_stdout()
        return EXIT_PIPE
