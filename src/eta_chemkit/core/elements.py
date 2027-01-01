"""Element symbols and atomic numbers for Z = 1-118 (IUPAC 2016 names for 113, 115, 117, 118)."""

from __future__ import annotations

import csv
import functools
import math
from importlib import resources
from typing import NamedTuple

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
                raise _invalid(
                    f"atomic number out of range 1-{len(SYMBOLS)}: {_clip(stripped)}"
                )
            return z_to_symbol(int(digits))
        z = _Z_BY_LOWER.get(stripped.lower())
        if z is not None:
            return SYMBOLS[z - 1]
    raise _invalid(f"unknown element: {text!r}")


# --- Covalent radii (Cordero 2008, Pyykko 2009), read lazily from the packaged CSV -----------

ELEMENT_DATA_SOURCES: dict[str, str] = {
    "cordero2008": (
        "Cordero, B.; Gómez, V.; Platero-Prats, A. E.; Revés, M.; Echeverría, J.; Cremades, E.; "
        "Barragán, F.; Alvarez, S. 'Covalent radii revisited', Dalton Trans. 2008, 2832-2838. "
        "doi:10.1039/b801115j"
    ),
    "pyykko2009": (
        "Pyykkö P., Atsumi M., Chem. Eur. J. 2009, 15, 186-197, doi:10.1002/chem.200800987; "
        "values as transcribed in Eta-TSOpt src/eta_tsopt/coords/constants.py at 56a8b81 (MIT)"
    ),
}  # fmt: skip

_DATA_HEADER = "z,symbol,quantity,source,variant,is_default,value,unit,locator"
_RADIUS_QUANTITY = "covalent_radius"
_DEFAULT_SOURCE = "cordero2008"


class _QuantityRule(NamedTuple):
    """What a row of one ``(quantity, source)`` must satisfy: a closed range, a unit and the Z coverage."""

    range_lo: float
    range_hi: float
    unit: str
    last_z: int  # Z 1 to this value, every element with exactly one default row (R10)


# The rule of every ``(quantity, source)`` the loader accepts (mission R2). A row whose pair has no
# rule is INVALID_ELEMENT_DATA. No vdW pair is registered until TJ names a source (Q-1).
_RULES: dict[tuple[str, str], _QuantityRule] = {
    (_RADIUS_QUANTITY, "cordero2008"): _QuantityRule(0.2, 2.7, "angstrom", 96),
    (_RADIUS_QUANTITY, "pyykko2009"): _QuantityRule(0.2, 2.7, "angstrom", 118),
}
# The quantity each registered source of ``ELEMENT_DATA_SOURCES`` provides.
_SOURCE_QUANTITY: dict[str, str] = {
    "cordero2008": _RADIUS_QUANTITY,
    "pyykko2009": _RADIUS_QUANTITY,
}


class _RadiusTable:
    """Parsed element data: every row by ``(quantity, source, z, variant)``, the default per ``(quantity, source, z)``."""

    __slots__ = ("by_variant", "defaults")

    def __init__(
        self,
        by_variant: dict[tuple[str, str, int, str], float],
        defaults: dict[tuple[str, str, int], float],
    ) -> None:
        self.by_variant = by_variant
        self.defaults = defaults


def _bad_data(line: int, fault: str) -> ChemKitError:
    where = f"line {line}: " if line else ""
    return ChemKitError(
        error_code=ErrorCode.INVALID_ELEMENT_DATA,
        message=f"element_data.csv {where}{fault}",
        suggested_fix="reinstall eta-chemkit; the packaged element data is damaged",
    )


def _parse_table(text: str) -> _RadiusTable:
    """Validate the element-data CSV text against the ``(quantity, source)`` rules and return its rows."""
    lines = text.splitlines()
    if not lines or lines[0] != _DATA_HEADER:
        raise _bad_data(1, "header is not the expected one")
    seen: set[tuple[int, str, str, str]] = set()
    by_variant: dict[tuple[str, str, int, str], float] = {}
    defaults: dict[tuple[str, str, int], list[float]] = {}
    for number, fields in enumerate(csv.reader(lines[1:]), start=2):
        if len(fields) != 9:
            raise _bad_data(number, f"expected 9 fields, found {len(fields)}")
        z_text, symbol, quantity, source, variant, flag, value_text, unit, locator = (
            fields
        )
        if not (z_text.isascii() and z_text.isdigit()) or not 1 <= int(z_text) <= len(
            SYMBOLS
        ):
            raise _bad_data(number, f"z is not an atomic number in 1-{len(SYMBOLS)}")
        z = int(z_text)
        if symbol != SYMBOLS[z - 1]:
            raise _bad_data(number, f"symbol {symbol!r} does not match z={z}")
        rule = _RULES.get((quantity, source))
        if rule is None:
            raise _bad_data(
                number,
                f"unregistered quantity {quantity!r} for source {source!r} (no rule)",
            )
        if flag not in ("true", "false"):
            raise _bad_data(number, "is_default must be 'true' or 'false'")
        try:
            value = float(value_text)
        except ValueError:
            raise _bad_data(number, f"value {value_text!r} is not a number") from None
        if not math.isfinite(value) or not rule.range_lo <= value <= rule.range_hi:
            raise _bad_data(
                number,
                f"value {value_text!r} is outside {rule.range_lo}-{rule.range_hi} "
                f"for {quantity!r} in {source!r}",
            )
        if unit != rule.unit:
            raise _bad_data(
                number, f"unit {unit!r} is not {rule.unit!r} for {quantity!r}"
            )
        if not locator.strip():
            raise _bad_data(number, "locator is empty")
        key = (z, quantity, source, variant)
        if key in seen:
            raise _bad_data(number, f"duplicate row for {key!r}")
        seen.add(key)
        by_variant[(quantity, source, z, variant)] = value
        defaults.setdefault((quantity, source, z), [])
        if flag == "true":
            defaults[(quantity, source, z)].append(value)
    for (quantity, source, z), values in defaults.items():
        if len(values) != 1:
            raise _bad_data(
                0,
                f"quantity {quantity!r} source {source!r} z={z} has {len(values)} default rows, "
                "expected exactly 1",
            )
    for source in ELEMENT_DATA_SOURCES:
        quantity = _SOURCE_QUANTITY.get(source)
        if quantity is None or (quantity, source) not in _RULES:
            raise _bad_data(0, f"source {source!r} is registered with no quantity rule")
    for (quantity, source), rule in _RULES.items():
        for z in range(1, rule.last_z + 1):
            if (quantity, source, z) not in defaults:
                raise _bad_data(
                    0,
                    f"quantity {quantity!r} source {source!r} has no default row for z={z}",
                )
    return _RadiusTable(by_variant, {k: v[0] for k, v in defaults.items()})


def _parse_element_data(text: str) -> dict[int, float]:
    """Validate the CSV text and return ``{z: default Cordero radius in angstrom}`` (Z 1-96)."""
    table = _parse_table(text)
    last = _RULES[(_RADIUS_QUANTITY, _DEFAULT_SOURCE)].last_z
    return {
        z: table.defaults[(_RADIUS_QUANTITY, _DEFAULT_SOURCE, z)]
        for z in range(1, last + 1)
    }


@functools.cache
def _default_radii() -> _RadiusTable:
    """Read, validate and cache the packaged element data on first use."""
    try:
        text = (
            resources.files("eta_chemkit.core") / "data" / "element_data.csv"
        ).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError, ModuleNotFoundError) as exc:
        raise _bad_data(
            0, f"file is absent or unreadable ({type(exc).__name__})"
        ) from None
    return _parse_table(text)


def _missing(message: str) -> ChemKitError:
    return ChemKitError(error_code=ErrorCode.MISSING_ELEMENT_DATA, message=message)


def covalent_radius(
    element: str | int, *, source: str = "cordero2008", variant: str | None = None
) -> float:
    """Covalent radius in angstrom of a canonical symbol or atomic number.

    ``source`` is a registered id of ``ELEMENT_DATA_SOURCES``: ``"cordero2008"`` (Z 1-96, the
    default; carbon is the sp3 value and Mn, Fe and Co the high-spin values) or ``"pyykko2009"``
    (Z 1-118, Eta-TSOpt's transcription of Pyykkö and Atsumi 2009).

    Lookup matrix: an unknown symbol or Z outside 1-118 raises ``INVALID_ELEMENT``. A ``source`` that
    is not a registered id or not a ``str``, or a ``variant`` that is neither ``None`` nor a ``str``,
    raises ``MISSING_ELEMENT_DATA``, as does a Z beyond the source's range. ``variant=None`` returns
    the default row of the element in that source. A named variant returns that row, the default
    row included (``covalent_radius("Fe", variant="h.s.")`` equals ``covalent_radius("Fe")``);
    one with no row (``covalent_radius("Fe", source="pyykko2009", variant="l.s.")``) raises
    ``MISSING_ELEMENT_DATA``. Cordero has ``l.s.`` rows for Mn, Fe and Co.
    """
    z = symbol_to_z(element) if isinstance(element, str) else _checked_z(element)
    if not isinstance(source, str) or source not in ELEMENT_DATA_SOURCES:
        raise _missing(
            f"unknown element data source {source!r}; registered: {sorted(ELEMENT_DATA_SOURCES)}"
        )
    if variant is not None and not isinstance(variant, str):
        raise _missing(f"variant must be None or a str, not {type(variant).__name__}")
    last = _RULES[(_RADIUS_QUANTITY, source)].last_z
    name = SYMBOLS[z - 1]
    if z > last:
        raise _missing(
            f"no covalent radius is held for {name} (Z={z}) in {source}; data covers Z 1-{last}"
        )
    table = _default_radii()
    if variant is None:
        return table.defaults[(_RADIUS_QUANTITY, source, z)]
    found = (
        table.by_variant.get((_RADIUS_QUANTITY, source, z, variant))
        if variant
        else None
    )
    if found is None:
        raise _missing(
            f"no covalent radius is held for {name} in {source} with variant {variant!r}"
        )
    return found


def _checked_z(z: object) -> int:
    if isinstance(z, bool) or not isinstance(z, int):
        raise _invalid(
            f"element must be a symbol or an integer Z, not {type(z).__name__}"
        )
    z_to_symbol(z)
    return z
