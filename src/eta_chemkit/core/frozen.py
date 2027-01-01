"""Value-semantics base classes: an immutable mapping and a frozen, strict Pydantic model."""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping
from typing import Any, Self, TypeVar

from pydantic import BaseModel, ConfigDict, GetCoreSchemaHandler
from pydantic_core import core_schema

K = TypeVar("K")
V = TypeVar("V")


class FrozenMap(Mapping[K, V]):
    """An immutable ``Mapping`` that copies its input.

    Equal to any ``Mapping`` with the same items, hashable (hash of the sorted items),
    picklable and deep-copyable, and serialised by Pydantic as a plain JSON object.
    """

    __slots__ = ("_data", "_hash")

    def __init__(self, data: Mapping[K, V] | None = None, /) -> None:
        object.__setattr__(self, "_data", dict(data) if data is not None else {})
        object.__setattr__(self, "_hash", None)

    def __getitem__(self, key: K) -> V:
        return self._data[key]

    def __iter__(self) -> Iterator[K]:
        return iter(self._data)

    def __len__(self) -> int:
        return len(self._data)

    def __setattr__(self, name: str, value: Any) -> None:
        raise TypeError("FrozenMap is immutable")

    def __delattr__(self, name: str) -> None:
        raise TypeError("FrozenMap is immutable")

    def __setitem__(self, key: K, value: V) -> None:
        raise TypeError("FrozenMap does not support item assignment")

    def __delitem__(self, key: K) -> None:
        raise TypeError("FrozenMap does not support item deletion")

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Mapping):
            return NotImplemented
        return dict(self._data) == dict(other)

    def __hash__(self) -> int:
        cached = self._hash
        if cached is None:
            cached = hash(tuple(sorted(self._data.items())))
            object.__setattr__(self, "_hash", cached)
        return cached

    def __repr__(self) -> str:
        return f"FrozenMap({self._data!r})"

    def __reduce__(self) -> tuple[Any, ...]:
        return (FrozenMap, (dict(self._data),))

    def __copy__(self) -> Self:
        return self

    def __deepcopy__(self, memo: dict[int, Any]) -> Self:
        from copy import deepcopy

        return type(self)(deepcopy(self._data, memo))

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source_type: Any, handler: GetCoreSchemaHandler
    ) -> core_schema.CoreSchema:
        args = getattr(source_type, "__args__", None)
        if args and len(args) == 2 and args[0] is int:
            # JSON object keys are always strings: on JSON input an int key takes a canonical
            # decimal string only; python input and serialisation are unchanged.
            dict_schema = core_schema.dict_schema(
                keys_schema=core_schema.json_or_python_schema(
                    json_schema=core_schema.no_info_before_validator_function(
                        _canonical_int_key, core_schema.int_schema(strict=True)
                    ),
                    python_schema=core_schema.int_schema(strict=True),
                ),
                values_schema=handler.generate_schema(args[1]),
            )
        elif args and len(args) == 2:
            dict_schema = handler.generate_schema(dict[args[0], args[1]])  # type: ignore[valid-type]
        else:
            dict_schema = handler.generate_schema(dict[Any, Any])
        # Validate from any Mapping (the dict schema is lax-mode only on a non-dict,
        # so convert first) and serialise as a plain dict.
        return core_schema.no_info_before_validator_function(
            _as_dict,
            core_schema.no_info_after_validator_function(cls._from_dict, dict_schema),
            serialization=core_schema.plain_serializer_function_ser_schema(
                dict, return_schema=dict_schema
            ),
        )

    @classmethod
    def _from_dict(cls, value: dict[Any, Any]) -> FrozenMap[Any, Any]:
        return cls(value)


_CANONICAL_INT = re.compile(r"0|-?[1-9][0-9]*")


def _canonical_int_key(value: Any) -> Any:
    """A JSON object key for an int: ``"0"``, ``"7"``, ``"-3"``; never ``"01"``, ``"+1"``, ``" 1"``."""
    if isinstance(value, str):
        if not _CANONICAL_INT.fullmatch(value):
            raise ValueError(f"not a canonical decimal integer key: {value!r}")
        return int(value)
    return value


def _as_dict(value: Any) -> Any:
    if isinstance(value, Mapping):
        return dict(value)
    return value


class FrozenModel(BaseModel):
    """Base for every value type: frozen, no extra keys, strict field types.

    ``model_copy(update=...)`` and ``model_construct(...)`` re-validate (R7), so no public
    method yields an invalid model.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    def model_copy(
        self, *, update: Mapping[str, Any] | None = None, deep: bool = False
    ) -> Self:
        if not update:
            return super().model_copy(deep=deep)
        return type(self).model_validate({**dict(self), **update})

    @classmethod
    def model_construct(
        cls, _fields_set: set[str] | None = None, **values: Any
    ) -> Self:
        return cls.model_validate(values)
