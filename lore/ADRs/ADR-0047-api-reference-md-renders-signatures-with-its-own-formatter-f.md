Context: str(inspect.signature) and pydantic reprs differ across Python 3.12-3.14 and across the lowest-direct floor, and argparse's command objects are private attributes (RT-11, RT-14).

Decision (mission R11, R14): the generator renders annotations from typing.get_type_hints and defaults through its own formatter, refusing any value it cannot render or any 0x repr; the CLI section comes from main.py's COMMANDS spec, which the parser builder also reads. The project's Python range is CPython 3.12, 3.13 and 3.14; --check runs on all three and on the floor env. requires-python stays >=3.12.

Trade-off: a small formatter to maintain, in exchange for a reference that is byte-stable across interpreters and a Typer swap that is local.
