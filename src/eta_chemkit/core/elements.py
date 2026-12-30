"""Element symbols and atomic numbers for Z = 1-118 (IUPAC 2016 names for 113, 115, 117, 118)."""

from __future__ import annotations

import csv
import functools
import math
from importlib import resources

from eta_chemkit.core.errors import ChemKitError, ErrorCode

SYMBOLS: tuple[str, ...] = (
    "H", "He",
    "Li", "Be", "B", "C", "N", "O", "F", "Ne",
    "Na", "Mg", "Al", "Si", "P", "S", "Cl", "Ar",
    "K", "Ca", "Sc", "Ti", "V", "Cr", "Mn", "Fe", "Co", "Ni", "Cu", "Zn",
    "Ga", "Ge", "As", "Se", "Br", "Kr",
    "Rb", "Sr", "Y", "Zr", "Nb", "Mo", "Tc", "Ru", "Rh", "Pd", "Ag", "Cd",
    "In", "Sn", "Sb", "Te", "I", "Xe",
    "Cs", "Ba", "La", "Ce", "Pr", "Nd", "Pm", "Sm", "Eu", "Gd", "Tb", "Dy",
    "Ho", "Er", "Tm", "Yb", "Lu",
    "Hf", "Ta", "W", "Re", "Os", "Ir", "Pt", "Au", "Hg",
    "Tl", "Pb", "Bi", "Po", "At", "Rn",
    "Fr", "Ra", "Ac", "Th", "Pa", "U", "Np", "Pu", "Am", "Cm", "Bk", "Cf",
    "Es", "Fm", "Md", "No", "Lr",
    "Rf", "Db", "Sg", "Bh", "Hs", "Mt", "Ds", "Rg", "Cn",
    "Nh", "Fl", "Mc", "Lv", "Ts", "Og",
)  # fmt: skip

_Z_BY_SYMBOL: dict[str, int] = {symbol: z for z, symbol in enumerate(SYMBOLS, start=1)}
_Z_BY_LOWER: dict[str, int] = {symbol.lower(): z for symbol, z in _Z_BY_SYMBOL.items()}


def _invalid(message: str) -> ChemKitError:
    return ChemKitError(
        error_code=ErrorCode.INVALID_ELEMENT,
        message=message,
        expected_range="element symbol, or atomic number 1-118",
    )


def _clip(text: str, limit: int = 40) -> str:
    return text if len(text) <= limit else text[:limit] + "..."


def symbol_to_z(symbol: str) -> int:
    """Atomic number of a canonical-case symbol (``"Cl"``, not ``"CL"``)."""
    if isinstance(symbol, str) and symbol in _Z_BY_SYMBOL:
        return _Z_BY_SYMBOL[symbol]
    raise _invalid(f"unknown element symbol: {symbol!r}")


def z_to_symbol(z: int) -> str:
    """Canonical symbol of an atomic number in 1-118; ``bool`` is rejected."""
    if isinstance(z, bool) or not isinstance(z, int) or not 1 <= z <= len(SYMBOLS):
        raise _invalid(f"atomic number out of range 1-{len(SYMBOLS)}: {z!r}")
    return SYMBOLS[z - 1]


def normalise_symbol(text: str) -> str:
    """Canonical symbol from a symbol in any case, or an integer ``Z`` written as text."""
    if isinstance(text, str):
        stripped = text.strip()
        if stripped.isascii() and stripped.isdigit():
            # C-1: bound the digit run before int(), so a huge run never reaches it.
            digits = stripped.lstrip("0") or "0"
            if len(digits) > 3:
                raise _invalid(f"atomic number out of range 1-{len(SYMBOLS)}: {_clip(stripped)}")
            return z_to_symbol(int(digits))
        z = _Z_BY_LOWER.get(stripped.lower())
        if z is not None:
            return SYMBOLS[z - 1]
    raise _invalid(f"unknown element: {text!r}")


# --- Covalent radii (Cordero 2008), read lazily from the packaged CSV -------------------------

ELEMENT_DATA_SOURCES: dict[str, str] = {
    "cordero2008": (
        "Cordero, B.; Gómez, V.; Platero-Prats, A. E.; Revés, M.; Echeverría, J.; Cremades, E.; "
        "Barragán, F.; Alvarez, S. 'Covalent radii revisited', Dalton Trans. 2008, 2832-2838. "
        "doi:10.1039/b801115j"
    ),
}  # fmt: skip

_DATA_HEADER = "z,symbol,quantity,source,variant,is_default,value,unit,locator"
_RADIUS_QUANTITY = "covalent_radius"
_RADIUS_SOURCE = "cordero2008"
_RADIUS_RANGE = (0.2, 2.7)  # angstrom, inclusive
_LAST_TYPED_Z = 96


def _bad_data(line: int, fault: str) -> ChemKitError:
    where = f"line {line}: " if line else ""
    return ChemKitError(
        error_code=ErrorCode.INVALID_ELEMENT_DATA,
        message=f"element_data.csv {where}{fault}",
        suggested_fix="reinstall eta-chemkit; the packaged element data is damaged",
    )


def _parse_element_data(text: str) -> dict[int, float]:
    """Validate the element-data CSV text and return ``{z: default covalent radius in angstrom}``."""
    lines = text.splitlines()
    if not lines or lines[0] != _DATA_HEADER:
        raise _bad_data(1, "header is not the expected one")
    seen: set[tuple[int, str, str, str]] = set()
    defaults: dict[tuple[int, str, str], list[float]] = {}
    for number, fields in enumerate(csv.reader(lines[1:]), start=2):
        if len(fields) != 9:
            raise _bad_data(number, f"expected 9 fields, found {len(fields)}")
        z_text, symbol, quantity, source, variant, flag, value_text, unit, locator = fields
        if not (z_text.isascii() and z_text.isdigit()) or not 1 <= int(z_text) <= len(SYMBOLS):
            raise _bad_data(number, f"z is not an atomic number in 1-{len(SYMBOLS)}")
        z = int(z_text)
        if symbol != SYMBOLS[z - 1]:
            raise _bad_data(number, f"symbol {symbol!r} does not match z={z}")
        if source not in ELEMENT_DATA_SOURCES:
            raise _bad_data(number, f"unregistered source {source!r}")
        if flag not in ("true", "false"):
            raise _bad_data(number, "is_default must be 'true' or 'false'")
        try:
            value = float(value_text)
        except ValueError:
            raise _bad_data(number, f"value {value_text!r} is not a number") from None
        if not math.isfinite(value) or not _RADIUS_RANGE[0] <= value <= _RADIUS_RANGE[1]:
            raise _bad_data(
                number, f"value {value_text!r} is outside {_RADIUS_RANGE[0]}-{_RADIUS_RANGE[1]}"
            )
        if unit != "angstrom":
            raise _bad_data(number, f"unit {unit!r} is not 'angstrom'")
        if not locator.strip():
            raise _bad_data(number, "locator is empty")
        key = (z, quantity, source, variant)
        if key in seen:
            raise _bad_data(number, f"duplicate row for {key!r}")
        seen.add(key)
        defaults.setdefault((z, quantity, source), [])
        if flag == "true":
            defaults[(z, quantity, source)].append(value)
    for group, values in defaults.items():
        if len(values) != 1:
            raise _bad_data(0, f"{group!r} has {len(values)} default rows, expected exactly 1")
    radii: dict[int, float] = {}
    for z in range(1, _LAST_TYPED_Z + 1):
        found = defaults.get((z, _RADIUS_QUANTITY, _RADIUS_SOURCE))
        if not found:
            raise _bad_data(0, f"no default {_RADIUS_QUANTITY} row for z={z}")
        radii[z] = found[0]
    return radii


@functools.cache
def _default_radii() -> dict[int, float]:
    """Read, validate and cache the packaged covalent radii on first use."""
    try:
        text = (resources.files("eta_chemkit.core") / "data" / "element_data.csv").read_text(
            encoding="utf-8"
        )
    except (OSError, UnicodeDecodeError, ModuleNotFoundError) as exc:
        raise _bad_data(0, f"file is absent or unreadable ({type(exc).__name__})") from None
    return _parse_element_data(text)


def covalent_radius(element: str | int) -> float:
    """Cordero 2008 covalent radius in angstrom of a canonical symbol or atomic number.

    Carbon is the sp3 value and Mn, Fe and Co the high-spin values (one row per element).
    Z 97-118 raise ``MISSING_ELEMENT_DATA``; an unknown symbol or Z outside 1-118 raises
    ``INVALID_ELEMENT``.
    """
    z = symbol_to_z(element) if isinstance(element, str) else _checked_z(element)
    if z > _LAST_TYPED_Z:
        raise ChemKitError(
            error_code=ErrorCode.MISSING_ELEMENT_DATA,
            message=f"no covalent radius is held for {SYMBOLS[z - 1]} (Z={z}); data covers Z 1-{_LAST_TYPED_Z}",
        )
    return _default_radii()[z]


def _checked_z(z: object) -> int:
    if isinstance(z, bool) or not isinstance(z, int):
        raise _invalid(f"element must be a symbol or an integer Z, not {type(z).__name__}")
    z_to_symbol(z)
    return z
