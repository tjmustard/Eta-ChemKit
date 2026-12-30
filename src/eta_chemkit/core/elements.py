"""Element symbols and atomic numbers for Z = 1-118 (IUPAC 2016 names for 113, 115, 117, 118)."""

from __future__ import annotations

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
