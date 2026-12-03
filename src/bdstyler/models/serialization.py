"""Sérialisation JSON générique des modèles (dataclasses), sans dépendance externe.

* :func:`to_jsonable` convertit un objet du modèle en structures JSON (dict, list, str…).
* :func:`from_jsonable` fait l'inverse en s'appuyant sur les annotations de type, et
  signale toute incohérence avec le chemin exact du champ fautif
  (``menus[0].elements[2].rect.width : entier attendu…``).

Types pris en charge : ``bool``, ``int``, ``float``, ``str``, ``Path``, ``Enum``,
dataclasses imbriquées, ``list[X]``, ``tuple[X, ...]``, ``dict[str, X]``, ``X | None`` et unions de
dataclasses *discriminées* par un attribut de classe ``KIND`` (écrit dans le champ
JSON ``kind``) — c'est ainsi que ``Menu.elements`` mélange texte, image, forme et bouton.

Choix de conception : champs inconnus ignorés à la lecture (compatibilité ascendante
légère), champs absents remplacés par leur valeur par défaut.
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
_UNION_ORIGINS: tuple[Any, ...] = (Union, types.UnionType)


class SerializationError(ValueError):
    """Données JSON incompatibles avec le modèle ; ``path`` localise le champ fautif."""

    def __init__(self, message: str, path: str = "") -> None:
        super().__init__(
            tr("{path} : {message}").format(path=path, message=message) if path else message
        )
        self.path = path
        self.reason = message


#: Annotations résolues de chaque classe de données, calculées une seule fois.
_TYPE_HINTS: dict[type[Any], dict[str, Any]] = {}


def _type_hints(cls: type[Any]) -> dict[str, Any]:
    hints = _TYPE_HINTS.get(cls)
    if hints is None:
        hints = _TYPE_HINTS[cls] = get_type_hints(cls)
    return hints


# --------------------------------------------------------------------------- #
# Objet → JSON
# --------------------------------------------------------------------------- #
def to_jsonable(obj: Any) -> Any:
    """Convertit ``obj`` en structures JSON ; ``TypeError`` si le type n'est pas géré."""
    if isinstance(obj, Enum):  # avant ``str`` : StrEnum est aussi une str
        return to_jsonable(obj.value)
    if obj is None or isinstance(obj, (bool, int, float, str)):
        return obj
    if isinstance(obj, PurePath):
        return obj.as_posix()  # « / » partout : lisible et portable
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
    raise TypeError(f"Type non sérialisable : {type(obj).__name__}")


# --------------------------------------------------------------------------- #
# JSON → objet
# --------------------------------------------------------------------------- #
def from_jsonable(tp: Any, data: Any, path: str = "") -> Any:
    """Reconstruit une valeur de type ``tp`` à partir de ``data`` (JSON déjà décodé)."""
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
        if (
            len(args) != 2 or args[1] is not Ellipsis
        ):  # seuls les tuples homogènes ``tuple[X, ...]``
            raise TypeError(f"Annotation non gérée : {tp!r}")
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
    raise TypeError(f"Annotation non gérée : {tp!r}")  # erreur de programmation, pas de données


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
            return int(data)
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
    raise TypeError(f"Annotation non gérée : {tp!r}")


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
    except (ValueError, TypeError) as exc:  # validations des __post_init__
        raise SerializationError(str(exc), path) from exc


def _load_union(tp: Any, data: Any, path: str) -> Any:
    args = get_args(tp)
    members = [arg for arg in args if arg is not _NONE_TYPE]
    if data is None:
        if len(members) != len(args):  # « X | None »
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
