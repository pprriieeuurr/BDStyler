"""Generic JSON serialization of the models (dataclasses), without external dependency.

* :func:`to_jsonable` converts an object of the model into JSON structures (dict, list, str…).
* :func:`from_jsonable` does the reverse, relying on the type annotations, and reports any
  inconsistency with the exact path of the faulty field
  (``menus[0].elements[2].rect.width: integer expected…``).

Supported types: ``bool``, ``int``, ``float``, ``str``, ``Path``, ``Enum``, nested
dataclasses, ``list[X]``, ``tuple[X, ...]``, ``dict[str, X]``, ``X | None`` and unions of
dataclasses *discriminated* by a ``KIND`` class attribute (written in the JSON ``kind``
field) — this is how ``Menu.elements`` mixes text, image, shape and button.

Design choices: unknown fields ignored when reading (light forward compatibility), missing
fields replaced by their default value.
"""

from __future__ import annotations

import dataclasses
import types
from enum import Enum
from pathlib import PurePath
from typing import Any, Union, get_args, get_origin, get_type_hints

from bdstyler.i18n import tr

__all__ = ["SerializationError", "from_jsonable", "to_jsonable"]

_NONE_TYPE = type(None)
#: Largest integer a project holds: no size, duration or rate comes near 2**53 (the largest
#: integer that JSON readers keep exact), and what would use a larger one (Qt, a 64-bit field
#: of the disc) would overflow rather than refuse it.
_INTEGER_LIMIT = 2**53
_UNION_ORIGINS: tuple[Any, ...] = (Union, types.UnionType)


class SerializationError(ValueError):
    """JSON data incompatible with the model; ``path`` locates the faulty field."""

    def __init__(self, message: str, path: str = "") -> None:
        super().__init__(
            tr("{path} : {message}").format(path=path, message=message) if path else message
        )
        self.path = path
        self.reason = message


#: Resolved annotations of each data class, computed only once.
_TYPE_HINTS: dict[type[Any], dict[str, Any]] = {}


def _type_hints(cls: type[Any]) -> dict[str, Any]:
    hints = _TYPE_HINTS.get(cls)
    if hints is None:
        hints = _TYPE_HINTS[cls] = get_type_hints(cls)
    return hints


# --------------------------------------------------------------------------- #
# Object → JSON
# --------------------------------------------------------------------------- #
def to_jsonable(obj: Any) -> Any:
    """Converts ``obj`` into JSON structures; ``TypeError`` if the type is not handled."""
    if isinstance(obj, Enum):  # before ``str``: StrEnum is also a str
        return to_jsonable(obj.value)
    if obj is None or isinstance(obj, (bool, int, float, str)):
        return obj
    if isinstance(obj, PurePath):
        return obj.as_posix()  # "/" everywhere: readable and portable
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        data: dict[str, Any] = {}
        kind = getattr(type(obj), "KIND", None)
        if kind is not None:
            data["kind"] = to_jsonable(kind)
        for field in dataclasses.fields(obj):
            data[field.name] = to_jsonable(getattr(obj, field.name))
        return data
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(item) for item in obj]
    if isinstance(obj, dict):
        return {str(key): to_jsonable(value) for key, value in obj.items()}
    raise TypeError(f"Non-serializable type: {type(obj).__name__}")


# --------------------------------------------------------------------------- #
# JSON → object
# --------------------------------------------------------------------------- #
def from_jsonable(tp: Any, data: Any, path: str = "") -> Any:
    """Rebuilds a value of type ``tp`` from ``data`` (JSON already decoded)."""
    if tp is Any:
        return data
    origin = get_origin(tp)
    if origin in _UNION_ORIGINS:
        return _load_union(tp, data, path)
    if origin is list:
        (item_type,) = get_args(tp)
        if not isinstance(data, list):
            raise SerializationError(
                tr("liste attendue, reçu {name}").format(name=_name(data)), path
            )
        return [from_jsonable(item_type, item, f"{path}[{i}]") for i, item in enumerate(data)]
    if origin is tuple:
        args = get_args(tp)
        if len(args) != 2 or args[1] is not Ellipsis:  # only homogeneous tuples ``tuple[X, ...]``
            raise TypeError(f"Unsupported annotation: {tp!r}")
        if not isinstance(data, list):
            raise SerializationError(
                tr("liste attendue, reçu {name}").format(name=_name(data)), path
            )
        return tuple(from_jsonable(args[0], item, f"{path}[{i}]") for i, item in enumerate(data))
    if origin is dict:
        _, value_type = get_args(tp)
        if not isinstance(data, dict):
            raise SerializationError(
                tr("objet attendu, reçu {name}").format(name=_name(data)), path
            )
        return {
            str(key): from_jsonable(value_type, value, f"{path}.{key}" if path else str(key))
            for key, value in data.items()
        }
    if isinstance(tp, type):
        return _load_class(tp, data, path)
    raise TypeError(f"Unsupported annotation: {tp!r}")  # programming error, not data


def _load_class(tp: type[Any], data: Any, path: str) -> Any:
    if issubclass(tp, Enum):
        try:
            return tp(data)
        except ValueError as exc:
            allowed = ", ".join(repr(member.value) for member in tp)
            raise SerializationError(
                tr("valeur {data!r} invalide (attendu : {allowed})").format(
                    data=data, allowed=allowed
                ),
                path,
            ) from exc
    if dataclasses.is_dataclass(tp):
        return _load_dataclass(tp, data, path)
    if tp is bool:
        if isinstance(data, bool):
            return data
        raise SerializationError(tr("booléen attendu, reçu {name}").format(name=_name(data)), path)
    if tp is int:
        if isinstance(data, bool) or not isinstance(data, (int, float)):
            raise SerializationError(
                tr("entier attendu, reçu {name}").format(name=_name(data)), path
            )
        if isinstance(data, float):
            if not data.is_integer():
                raise SerializationError(
                    tr("entier attendu, reçu {data!r}").format(data=data), path
                )
            data = int(data)
        if abs(data) > _INTEGER_LIMIT:
            raise SerializationError(tr("nombre démesuré : {data!r}").format(data=data), path)
        return data
    if tp is float:
        if isinstance(data, bool) or not isinstance(data, (int, float)):
            raise SerializationError(
                tr("nombre attendu, reçu {name}").format(name=_name(data)), path
            )
        return float(data)
    if tp is str:
        if isinstance(data, str):
            return data
        raise SerializationError(tr("texte attendu, reçu {name}").format(name=_name(data)), path)
    if issubclass(tp, PurePath):
        if isinstance(data, str):
            return tp(data)
        raise SerializationError(
            tr("chemin (texte) attendu, reçu {name}").format(name=_name(data)), path
        )
    raise TypeError(f"Unsupported annotation: {tp!r}")


def _load_dataclass(tp: type[Any], data: Any, path: str) -> Any:
    if not isinstance(data, dict):
        raise SerializationError(tr("objet attendu, reçu {name}").format(name=_name(data)), path)
    hints = _type_hints(tp)
    kwargs: dict[str, Any] = {}
    for field in dataclasses.fields(tp):
        if not field.init:
            continue
        sub_path = f"{path}.{field.name}" if path else field.name
        if field.name in data:
            kwargs[field.name] = from_jsonable(hints[field.name], data[field.name], sub_path)
        elif field.default is dataclasses.MISSING and field.default_factory is dataclasses.MISSING:
            raise SerializationError(tr("champ obligatoire manquant"), sub_path)
    try:
        return tp(**kwargs)
    except (ValueError, TypeError) as exc:  # validations of the __post_init__
        raise SerializationError(str(exc), path) from exc


def _load_union(tp: Any, data: Any, path: str) -> Any:
    args = get_args(tp)
    members = [arg for arg in args if arg is not _NONE_TYPE]
    if data is None:
        if len(members) != len(args):  # "X | None"
            return None
        raise SerializationError(tr("valeur nulle interdite"), path)
    if len(members) == 1:
        return from_jsonable(members[0], data, path)
    if isinstance(data, dict) and "kind" in data:
        for member in members:
            kind = getattr(member, "KIND", None)
            if kind is not None and to_jsonable(kind) == data["kind"]:
                return from_jsonable(member, data, path)
        raise SerializationError(
            tr("type d'élément inconnu : {kind!r}").format(kind=data["kind"]), path
        )
    raise SerializationError(tr("union ambiguë : champ « kind » requis"), path)


def _name(value: Any) -> str:
    return "null" if value is None else type(value).__name__
