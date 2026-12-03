"""Catalogues de traduction de BDStyler : extraction des textes marqués, mise à jour, contrôle.

    .venv/Scripts/python tools/i18n.py update   # refait bdstyler.pot et chaque <langue>.po
    .venv/Scripts/python tools/i18n.py check    # code de retour 1 si un catalogue est en retard

Les textes sont les arguments littéraux des appels ``tr()``, ``trn()``, ``trc()`` et ``tr_noop()``
du code (:mod:`bdstyler.i18n`). ``update`` garde les traductions existantes, ajoute les nouveaux
textes sans traduction et range à la fin, en commentaire (``#~``), les traductions des textes qui
ont disparu. ``check`` signale un modèle en retard sur le code, un texte non traduit ou flou, et
une traduction dont les champs ``{…}`` diffèrent de ceux du texte (``format()`` échouerait).

Nouvelle langue : copier ``src/bdstyler/locale/bdstyler.pot`` en ``<code>.po`` à côté, remplir
``Language`` et ``Plural-Forms`` dans l'en-tête, traduire (Poedit, Lokalize… ou un éditeur de
texte), puis ajouter le nom de la langue à ``_AUTONYMS`` dans ``src/bdstyler/i18n.py``.
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from bdstyler.i18n import MARKERS, Message, PoError, header_fields, parse_po, placeholders

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
LOCALE = SRC / "bdstyler" / "locale"
TEMPLATE = "bdstyler.pot"
WIDTH = 79  # largeur des lignes écrites, comme msgcat

POT_COMMENTS = [
    "Textes de l'interface de BDStyler, en français (langue source) : modèle des catalogues.",
    "Fabriqué par « tools/i18n.py update » à partir du code : ne pas modifier à la main.",
]
POT_HEADER = (
    "Project-Id-Version: BDStyler\n"
    "Language: \n"
    "MIME-Version: 1.0\n"
    "Content-Type: text/plain; charset=UTF-8\n"
    "Content-Transfer-Encoding: 8bit\n"
    "Plural-Forms: nplurals=INTEGER; plural=EXPRESSION;\n"
    "X-Source-Language: fr\n"
)
_PLURAL_COUNT = re.compile(r"nplurals\s*=\s*(\d+)")


@dataclass
class Extraction:
    """Textes trouvés dans le code, dans l'ordre de leur première apparition, et appels fautifs."""

    messages: list[Message] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- extraction
def _literal(node: ast.expr) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def extract(src: Path = SRC) -> Extraction:
    """Les textes marqués de ``src/bdstyler`` (fichiers triés, puis ordre du code)."""
    result = Extraction()
    by_key: dict[tuple[str | None, str], Message] = {}
    for path in sorted((src / "bdstyler").rglob("*.py")):
        reference = path.relative_to(src).as_posix()
        calls = [
            node
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), str(path)))
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in MARKERS
        ]
        for call in sorted(calls, key=lambda node: (node.lineno, node.col_offset)):
            assert isinstance(call.func, ast.Name)
            name = call.func.id
            where = f"{reference}:{call.lineno}"
            roles = MARKERS[name]
            values = [_literal(argument) for argument in call.args[: len(roles)]]
            if name == "tr" and len(call.args) == 1 and values[0] is None:
                if isinstance(call.args[0], ast.JoinedStr | ast.BinOp | ast.IfExp):
                    result.problems.append(
                        f"{where} : tr() d'un texte calculé (f-string, +, if) : il ne sera "
                        f"jamais traduit — formater après la traduction"
                    )
                continue  # tr(CONSTANTE) : texte marqué ailleurs par tr_noop()
            if call.keywords or len(values) != len(roles) or None in values:
                result.problems.append(f"{where} : {name}() attend {len(roles)} texte(s) littéraux")
                continue
            fields = dict(zip(roles, values, strict=True))
            msgid = fields["msgid"] or ""
            if not msgid.strip():
                result.problems.append(f"{where} : {name}() d'un texte vide")
                continue
            key = (fields.get("msgctxt"), msgid)
            message = by_key.get(key)
            if message is None:
                plural = fields.get("msgid_plural")
                message = Message(
                    msgid=msgid,
                    translations=["", ""] if plural is not None else [""],
                    msgctxt=fields.get("msgctxt"),
                    msgid_plural=plural,
                )
                if placeholders(msgid) or placeholders(plural or ""):
                    message.flags.append("python-brace-format")
                by_key[key] = message
                result.messages.append(message)
            elif message.msgid_plural != fields.get("msgid_plural"):
                result.problems.append(f"{where} : « {msgid} » a deux pluriels différents")
            if reference not in message.references:
                message.references.append(reference)
    return result


# --------------------------------------------------------------------------- écriture
def _quote(text: str) -> str:
    escaped = (
        text.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\t", "\\t")
        .replace("\r", "\\r")
    )
    return f'"{escaped}"'


def _wrap(piece: str) -> list[str]:
    """``piece`` en chaînes protégées qui tiennent sur une ligne, coupées après une espace."""
    lines: list[str] = []
    current = ""
    for word in re.split(r"(?<= )", piece):
        if current and len(_quote(current + word)) > WIDTH:
            lines.append(_quote(current))
            current = ""
        current += word
    if current:
        lines.append(_quote(current))
    return lines


def _field(keyword: str, text: str) -> list[str]:
    pieces = [piece for piece in re.split(r"(?<=\n)", text) if piece]
    single = f"{keyword} {_quote(text)}"
    if len(pieces) <= 1 and len(single) <= WIDTH:
        return [single]
    lines = [f'{keyword} ""']
    for piece in pieces:
        lines.extend(_wrap(piece))
    return lines


def _comment(prefix: str, words: Sequence[str]) -> list[str]:
    lines: list[str] = []
    current = prefix
    for word in words:
        if current != prefix and len(current) + 1 + len(word) > WIDTH:
            lines.append(current)
            current = prefix
        current += " " + word
    if current != prefix:
        lines.append(current)
    return lines


def format_message(message: Message) -> list[str]:
    """Les lignes d'une entrée de catalogue."""
    lines = [f"# {comment}".rstrip() for comment in message.comments]
    lines += _comment("#:", message.references)
    if message.flags:
        lines.append("#, " + ", ".join(message.flags))
    body: list[str] = []
    if message.msgctxt is not None:
        body += _field("msgctxt", message.msgctxt)
    body += _field("msgid", message.msgid)
    if message.msgid_plural is None:
        body += _field("msgstr", message.translations[0])
    else:
        body += _field("msgid_plural", message.msgid_plural)
        for index, translation in enumerate(message.translations):
            body += _field(f"msgstr[{index}]", translation)
    if message.obsolete:
        body = [f"#~ {line}" for line in body]
    return lines + body


def format_po(messages: Iterable[Message]) -> str:
    """Le texte d'un catalogue (en-tête d'abord, entrées obsolètes à la fin)."""
    ordered = sorted(messages, key=lambda m: (not m.is_header, m.obsolete))
    return "\n".join("\n".join(format_message(message)) + "\n" for message in ordered)


def template(extraction: Extraction) -> list[Message]:
    header = Message(msgid="", translations=[POT_HEADER], comments=list(POT_COMMENTS))
    return [header, *extraction.messages]


# --------------------------------------------------------------------------- fusion
def plural_count(messages: Iterable[Message]) -> int:
    """Nombre de formes du pluriel déclaré par l'en-tête (2 à défaut)."""
    match = _PLURAL_COUNT.search(header_fields(messages).get("Plural-Forms", ""))
    return int(match.group(1)) if match else 2


def merge(pot: Sequence[Message], existing: Sequence[Message]) -> list[Message]:
    """Le catalogue ``existing`` remis à jour d'après le modèle ``pot``.

    En-tête et commentaires du traducteur gardés ; références et indicateurs de format repris du
    modèle ; traductions gardées pour un texte inchangé ; celles des textes disparus mises à la fin
    en commentaire (``#~``).
    """
    forms = plural_count(existing)
    old = {message.key: message for message in existing if not message.is_header}
    merged = [message for message in existing if message.is_header][:1]
    used: set[tuple[str | None, str]] = set()
    for model in pot:
        if model.is_header:
            continue
        previous = old.get(model.key)
        translations = [""] * (forms if model.msgid_plural is not None else 1)
        comments: list[str] = []
        flags = [flag for flag in model.flags if flag != "fuzzy"]
        if previous is not None:
            used.add(model.key)
            comments = list(previous.comments)
            same_shape = (previous.msgid_plural is None) == (model.msgid_plural is None)
            if same_shape and len(previous.translations) == len(translations):
                translations = list(previous.translations)
                if previous.fuzzy or previous.msgid_plural != model.msgid_plural:
                    flags.insert(0, "fuzzy")  # pluriel source changé : à revoir
        merged.append(
            Message(
                msgid=model.msgid,
                translations=translations,
                msgctxt=model.msgctxt,
                msgid_plural=model.msgid_plural,
                flags=flags,
                references=list(model.references),
                comments=comments,
            )
        )
    for key, message in old.items():
        if key not in used and any(message.translations):
            message.obsolete, message.references = True, []
            merged.append(message)
    return merged


# --------------------------------------------------------------------------- contrôle
def catalog_problems(
    language: str, messages: Sequence[Message], pot: Sequence[Message]
) -> list[str]:
    """Ce qui manque ou cloche dans le catalogue d'une langue, au regard du modèle."""
    problems: list[str] = []
    fields = header_fields(messages)
    if fields.get("Language") != language:
        problems.append(f"{language} : en-tête « Language: {fields.get('Language', '')} »")
    if not _PLURAL_COUNT.search(fields.get("Plural-Forms", "")):
        problems.append(f"{language} : en-tête sans « Plural-Forms »")
    entries = {m.key: m for m in messages if not m.is_header and not m.obsolete}
    forms = plural_count(messages)
    for model in pot:
        if model.is_header:
            continue
        label = f"{language} : « {model.msgid[:60]} »"
        entry = entries.get(model.key)
        if entry is None:
            problems.append(f"{label} absent (tools/i18n.py update)")
            continue
        if entry.fuzzy:
            problems.append(f"{label} : traduction floue, à revoir")
        if not all(entry.translations):
            problems.append(f"{label} : non traduit")
            continue
        if entry.msgid_plural is not None and len(entry.translations) != forms:
            problems.append(f"{label} : {len(entry.translations)} formes au lieu de {forms}")
        # Mêmes champs que le texte source (singulier ou pluriel) : format() ne doit rien perdre
        # ni réclamer d'inconnu.
        sources = [placeholders(entry.msgid), placeholders(entry.msgid_plural or entry.msgid)]
        for translation in entry.translations:
            if placeholders(translation) not in sources:
                problems.append(f"{label} : champs {placeholders(translation)} ≠ {sources[0]}")
                break
    return problems


def check(src: Path = SRC, locale: Path = LOCALE) -> list[str]:
    """Tout ce qui empêche les catalogues d'être à jour et complets (vide si tout va bien)."""
    extraction = extract(src)
    problems = list(extraction.problems)
    pot = template(extraction)
    pot_path = locale / TEMPLATE
    if not pot_path.is_file() or pot_path.read_text(encoding="utf-8") != format_po(pot):
        problems.append(f"{TEMPLATE} en retard sur le code (tools/i18n.py update)")
    for path in sorted(locale.glob("*.po")):
        try:
            messages = parse_po(path.read_text(encoding="utf-8"), source=str(path))
        except (OSError, UnicodeDecodeError, PoError) as exc:
            problems.append(f"{path.name} illisible : {exc}")
            continue
        problems += catalog_problems(path.stem, messages, pot)
    return problems


def statistics(messages: Sequence[Message]) -> str:
    entries = [m for m in messages if not m.is_header and not m.obsolete]
    done = sum(m.translated for m in entries)
    fuzzy = sum(m.fuzzy for m in entries)
    obsolete = sum(m.obsolete for m in messages)
    return f"{done}/{len(entries)} traduits, {fuzzy} flous, {obsolete} obsolètes"


# --------------------------------------------------------------------------- programme
def update(src: Path = SRC, locale: Path = LOCALE) -> list[str]:
    """Réécrit le modèle et chaque catalogue ; rend les problèmes d'extraction."""
    extraction = extract(src)
    pot = template(extraction)
    locale.mkdir(parents=True, exist_ok=True)
    (locale / TEMPLATE).write_text(format_po(pot), encoding="utf-8", newline="\n")
    print(f"{TEMPLATE} : {len(extraction.messages)} textes")
    for path in sorted(locale.glob("*.po")):
        existing = parse_po(path.read_text(encoding="utf-8"), source=str(path))
        merged = merge(pot, existing)
        path.write_text(format_po(merged), encoding="utf-8", newline="\n")
        print(f"{path.name} : {statistics(merged)}")
    return extraction.problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("command", choices=["update", "check"])
    args = parser.parse_args(argv)
    problems = update() if args.command == "update" else check()
    for problem in problems:
        print(f"✗ {problem}")
    if args.command == "check" and not problems:
        print("Catalogues à jour et complets.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
