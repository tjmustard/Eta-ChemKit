"""Generate ``skills/eta-chemkit/API_REFERENCE.md`` from the live API and the CLI command spec.

Run from the project root::

    uv run python -I tools/gen_api_reference.py             # write the reference
    uv run python -I tools/gen_api_reference.py --check     # exit 0 if the file is current, else 1
    uv run python -I tools/gen_api_reference.py --output F  # write or check F instead

Standard library plus ``eta_chemkit``; the output is deterministic (no timestamps, no paths, no
addresses) and does not depend on the interpreter or on a dependency's own repr (release-0.7.0 R11):
signatures come from ``inspect.signature`` (names, kinds, defaults) and annotations from
``typing.get_type_hints(include_extras=True)``, both rendered by the formatters below. A default or
annotation the formatters do not know, or any rendering containing ``0x``, is refused with exit 2
naming the object. The CLI section is rendered from ``eta_chemkit.cli.main.COMMANDS``, never from a
CLI framework's objects.

Exit status: 0 success (or ``--check`` current), 1 ``--check`` found a difference, 2 the API could
not be rendered.
"""

from __future__ import annotations

import argparse
import collections.abc
import enum
import importlib
import inspect
import sys
import types
import typing
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = ROOT / "skills" / "eta-chemkit" / "API_REFERENCE.md"

MODULES = (
    "eta_chemkit",
    "eta_chemkit.geom",
    "eta_chemkit.validators",
    "eta_chemkit.runners",
    "eta_chemkit.logging",
    "eta_chemkit.adapters",
    "eta_chemkit.cli",
)


class RenderError(Exception):
    """Something the formatters refuse to render; ``main`` reports it and exits 2."""


# --- formatters ----------------------------------------------------------------------------------


def _guard(text: str, where: str) -> str:
    if "0x" in text:
        raise RenderError(f"{where}: rendering {text!r} contains '0x' (an address or hex value)")
    return text


def format_default(value: object, where: str) -> str:
    """A default value as text: None, bool, int, float, str, tuples of those, enums."""
    if isinstance(value, enum.Enum):
        text = f"{type(value).__qualname__}.{value.name}"
    elif value is None or isinstance(value, bool):
        text = repr(value)
    elif isinstance(value, (int, float, str)) and type(value) in (int, float, str):
        text = repr(value)
    elif type(value) is tuple:
        inner = [format_default(item, where) for item in value]
        text = "(" + ", ".join(inner) + ("," if len(inner) == 1 else "") + ")"
    elif type(value).__qualname__ == "FrozenMap" and len(value) == 0:  # type: ignore[arg-type]
        text = "FrozenMap()"  # the one empty mapping a model field defaults to (ChemicalAsset.provenance)
    else:
        raise RenderError(f"{where}: cannot render a default of type {type(value).__qualname__}")
    return _guard(text, where)


def format_type(tp: object, where: str) -> str:
    """An annotation as text: builtins and typing constructs by name, classes by ``__qualname__``."""
    if tp is None or tp is type(None):
        return "None"
    if tp is Ellipsis:
        return "..."
    if tp is typing.Any:
        return "Any"
    if isinstance(tp, list):
        return "[" + ", ".join(format_type(item, where) for item in tp) + "]"
    if isinstance(tp, (typing.TypeVar, typing.ParamSpec)):
        return tp.__name__
    if isinstance(tp, typing.TypeAliasType):  # ``type X = ...``: shown by its name
        return _guard(tp.__name__, where)
    origin = typing.get_origin(tp)
    args = typing.get_args(tp)
    if origin is typing.Union or origin is types.UnionType:
        members = [format_type(a, where) for a in args if a is not type(None)]
        if any(a is type(None) for a in args):
            members.append("None")
        return _guard(" | ".join(members), where)
    if origin is typing.Literal:
        return _guard("Literal[" + ", ".join(format_default(a, where) for a in args) + "]", where)
    if origin is typing.Annotated:
        # The constraint objects of ``Annotated`` have no stable text; only the base type is shown.
        return format_type(args[0], where)
    if origin is not None:
        name = getattr(origin, "__qualname__", None) or getattr(origin, "_name", None)
        if not name:
            raise RenderError(f"{where}: cannot render annotation {tp!r}")
        if not args:
            return _guard(str(name), where)
        return _guard(f"{name}[" + ", ".join(format_type(a, where) for a in args) + "]", where)
    if isinstance(tp, type):
        return _guard(tp.__qualname__, where)
    name = getattr(tp, "_name", None)
    if isinstance(name, str) and name:
        return _guard(name, where)
    raise RenderError(f"{where}: cannot render annotation of type {type(tp).__qualname__}")


# --- signatures -------------------------------------------------------------------------------------


def _hints(func: object, where: str) -> dict[str, object]:
    try:
        return typing.get_type_hints(func, include_extras=True)
    except Exception as exc:  # a NameError from an annotation that cannot be resolved, and the like
        raise RenderError(
            f"{where}: annotations cannot be resolved ({type(exc).__name__}: {exc})"
        ) from exc


def render_signature(func: object, where: str, drop_first: bool = False) -> str:
    """``(a: int, /, b: str = 'x', *args, c: float = 1.0, **kw) -> R`` for a function."""
    try:
        signature = inspect.signature(func)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise RenderError(f"{where}: no signature ({exc})") from exc
    hints = _hints(func, where)
    params = list(signature.parameters.values())
    if drop_first and params:
        params = params[1:]
    parts: list[str] = []
    seen_keyword_only = False
    previous_positional_only = False
    for param in params:
        here = f"{where} parameter {param.name}"
        if previous_positional_only and param.kind is not inspect.Parameter.POSITIONAL_ONLY:
            parts.append("/")
            previous_positional_only = False
        text = param.name
        if param.kind is inspect.Parameter.VAR_POSITIONAL:
            text = "*" + text
            seen_keyword_only = True
        elif param.kind is inspect.Parameter.VAR_KEYWORD:
            text = "**" + text
        elif param.kind is inspect.Parameter.KEYWORD_ONLY and not seen_keyword_only:
            parts.append("*")
            seen_keyword_only = True
        if param.kind is inspect.Parameter.POSITIONAL_ONLY:
            previous_positional_only = True
        annotated = param.name in hints
        if annotated:
            text += ": " + format_type(hints[param.name], here)
        if param.default is not inspect.Parameter.empty:
            text += (" = " if annotated else "=") + format_default(param.default, here)
        parts.append(text)
    if previous_positional_only:
        parts.append("/")
    rendered = "(" + ", ".join(parts) + ")"
    if "return" in hints:
        rendered += " -> " + format_type(hints["return"], f"{where} return")
    return rendered


def first_doc_line(obj: object) -> str:
    doc = obj.__dict__.get("__doc__") if isinstance(obj, type) else getattr(obj, "__doc__", None)
    if not isinstance(doc, str):
        return ""
    lines = inspect.cleandoc(doc).splitlines()
    return lines[0].strip() if lines else ""


# --- classes ----------------------------------------------------------------------------------------


def _own_members(cls: type) -> list[tuple[str, object]]:
    """Public methods and properties defined by eta_chemkit classes in ``cls``'s MRO, by name."""
    found: dict[str, object] = {}
    for klass in cls.__mro__:
        if not klass.__module__.startswith("eta_chemkit"):
            continue
        for name, member in vars(klass).items():
            if name.startswith("_") or name in found:
                continue
            if name.startswith("model_") and hasattr(cls, "model_fields"):
                continue  # pydantic's own surface, overridden by FrozenModel but not ChemKit's API
            if isinstance(member, (types.FunctionType, staticmethod, classmethod, property)):
                found[name] = member
    return sorted(found.items())


def render_class(name: str, cls: type, where: str) -> list[str]:
    out = [f"### class `{name}`", ""]
    doc = first_doc_line(cls)
    if doc:
        out += [doc, ""]
    bases = [b.__qualname__ for b in cls.__bases__ if b is not object]
    if bases:
        out += [f"Bases: {', '.join(f'`{b}`' for b in bases)}", ""]
    if issubclass(cls, enum.Enum):
        members = list(cls)
        if all(m.value == m.name for m in members):
            out += [
                "Members (each value equals its name): "
                + ", ".join(f"`{m.name}`" for m in members),
                "",
            ]
        else:
            out += ["Members:", ""]
            out += [
                f"- `{m.name}` = {format_default(m.value, f'{where}.{m.name}')}" for m in members
            ]
            out.append("")
        return out
    fields = getattr(cls, "model_fields", None)
    if fields is not None:
        out += ["Fields:", ""]
        for fname, info in fields.items():
            here = f"{where} field {fname}"
            text = f"- `{fname}`: `{format_type(info.annotation, here)}`"
            if info.is_required():
                text += " (required)"
            elif info.default_factory is not None:
                factory = getattr(info.default_factory, "__qualname__", None)
                if not factory:
                    raise RenderError(f"{here}: cannot name the default factory")
                text += f" = `{factory}()`"
            else:
                text += f" = `{format_default(info.default, here)}`"
            out.append(text)
        out.append("")
    else:
        init = cls.__dict__.get("__init__")
        if init is None:
            for klass in cls.__mro__[1:]:
                if klass.__module__.startswith("eta_chemkit") and "__init__" in vars(klass):
                    init = vars(klass)["__init__"]
                    break
        if isinstance(init, types.FunctionType):
            out += [f"`{name}{render_signature(init, where, drop_first=True)}`", ""]
    members = _own_members(cls)
    if members:
        out += ["Methods:", ""]
        for mname, member in members:
            here = f"{where}.{mname}"
            if isinstance(member, property):
                if member.fget is None:
                    continue
                hints = _hints(member.fget, here)
                ret = f": `{format_type(hints['return'], here)}`" if "return" in hints else ""
                line = f"- `{mname}` (property){ret}"
                func: object = member.fget
            else:
                func = (
                    member.__func__ if isinstance(member, (staticmethod, classmethod)) else member
                )
                drop = not isinstance(member, staticmethod)
                line = f"- `{mname}{render_signature(func, here, drop_first=drop)}`"
            summary = first_doc_line(func)
            out.append(line + (f" {summary}" if summary else ""))
        out.append("")
    return out


def render_function(name: str, func: object, where: str) -> list[str]:
    out = [f"### `{name}{render_signature(func, where)}`", ""]
    doc = first_doc_line(func)
    if doc:
        out += [doc, ""]
    return out


def render_constant(name: str, value: object, where: str) -> list[str]:
    if isinstance(value, (frozenset, set)):
        items = sorted(format_default(v, where) for v in value)
        text = "{" + ", ".join(items) + "}"
    elif type(value) is tuple:
        text = format_default(value, where)
    elif isinstance(value, collections.abc.Mapping):
        text = "keys: " + ", ".join(format_default(k, where) for k in sorted(value))
    else:
        raise RenderError(f"{where}: cannot render a constant of type {type(value).__qualname__}")
    return [f"### constant `{name}`", "", text, ""]


# --- sections ---------------------------------------------------------------------------------------


def render_module(module_name: str) -> list[str]:
    module = importlib.import_module(module_name)
    names = getattr(module, "__all__", None)
    if names is None:
        raise RenderError(f"{module_name}: no __all__")
    out = [f"## `{module_name}`", ""]
    doc = first_doc_line(module)
    if doc:
        out += [doc, ""]
    for name in sorted(names):
        where = f"{module_name}.{name}"
        if name == "ERROR_CODES":
            out += [f"### constant `{name}`", "", "See Error codes below.", ""]
            continue
        try:
            obj = getattr(module, name)
        except AttributeError as exc:
            raise RenderError(f"{where}: listed in __all__ but not found") from exc
        if inspect.isclass(obj):
            out += render_class(name, obj, where)
        elif callable(obj):
            out += render_function(name, obj, where)
        else:
            out += render_constant(name, obj, where)
    return out


def render_error_codes() -> list[str]:
    core = importlib.import_module("eta_chemkit.core")
    codes = sorted(core.ERROR_CODES)
    out = [
        "## Error codes",
        "",
        "`ChemKitError.payload` is an `ErrorPayload` whose `error_code` is one of:",
        "",
    ]
    out += [f"- `{code}`" for code in codes]
    out.append("")
    return out


def _arg_text(arg: object) -> str:
    name, metavar, help_, type_, choices = arg.name, arg.metavar, arg.help, arg.type, arg.choices  # type: ignore[attr-defined]
    text = f"- `{name}` ({metavar}, {type_}"
    if choices:
        text += ", one of " + ", ".join(f"`{c}`" for c in choices)
    return text + f"): {help_}"


def _opt_text(opt: object, where: str) -> str:
    flag = opt.flag  # type: ignore[attr-defined]
    here = f"{where} option {flag}"
    bits = [opt.kind] if opt.kind == "flag" else [opt.kind, opt.type]  # type: ignore[attr-defined]
    if opt.metavar:  # type: ignore[attr-defined]
        bits.append(f"metavar {opt.metavar}")  # type: ignore[attr-defined]
    if opt.default is not None:  # type: ignore[attr-defined]
        bits.append(f"default {format_default(opt.default, here)}")  # type: ignore[attr-defined]
    if opt.choices:  # type: ignore[attr-defined]
        bits.append("one of " + ", ".join(f"`{c}`" for c in opt.choices))  # type: ignore[attr-defined]
    if opt.required:  # type: ignore[attr-defined]
        bits.append("required")
    if opt.exclusive:  # type: ignore[attr-defined]
        bits.append("exclusive group " + ", ".join(opt.exclusive))  # type: ignore[attr-defined]
    if opt.engines:  # type: ignore[attr-defined]
        bits.append("engines " + ", ".join(opt.engines))  # type: ignore[attr-defined]
    return _guard(f"- `{flag}` ({'; '.join(bits)}): {opt.help}", here)  # type: ignore[attr-defined]


def render_cli() -> list[str]:
    main = importlib.import_module("eta_chemkit.cli.main")
    prog = main.PROG
    out = [
        f"## CLI: `{prog}`",
        "",
        f"Install with `pip install 'eta-chemkit[cli]'`; without it `{prog}` exits 3 with "
        "`MISSING_OPTIONAL_BACKEND`. Commands and options below come from the command spec.",
        "",
    ]
    for command in main.COMMANDS:
        where = f"{prog} {' '.join(command.path)}"
        out += [f"### `{where}`", "", command.summary, ""]
        if command.args:
            out += ["Arguments:", ""]
            out += [_arg_text(arg) for arg in command.args]
            out.append("")
        if command.options:
            out += ["Options:", ""]
            out += [_opt_text(opt, where) for opt in command.options]
            out.append("")
    exits = sorted(
        (value, name)
        for name, value in vars(main).items()
        if name.startswith("EXIT_") and type(value) is int
    )
    out += ["### Exit codes", ""]
    out += [f"- {value}: `{name}`" for value, name in exits]
    out.append("")
    return out


def render() -> str:
    """The whole reference as text; reads the live API every time it is called."""
    out = [
        "<!-- Generated by tools/gen_api_reference.py. Do not edit by hand. -->",
        "",
        "# Eta-ChemKit API reference",
        "",
        "Indices are 0-based. Names below are importable from the module shown.",
        "",
    ]
    for module_name in MODULES:
        out += render_module(module_name)
    out += render_error_codes()
    out += render_cli()
    return "\n".join(out).rstrip("\n") + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="gen_api_reference", description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check", action="store_true", help="exit 0 if the file is current, else 1"
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="the reference file")
    args = parser.parse_args(argv)
    try:
        text = render()
    except RenderError as exc:
        print(f"gen_api_reference: {exc}", file=sys.stderr)
        return 2
    data = text.encode("utf-8")
    if args.check:
        try:
            current = args.output.read_bytes()
        except OSError:
            print(
                f"gen_api_reference: {args.output.name} is missing; regenerate it", file=sys.stderr
            )
            return 1
        if current != data:
            print(
                f"gen_api_reference: {args.output.name} differs from the live API; regenerate it",
                file=sys.stderr,
            )
            return 1
        return 0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
