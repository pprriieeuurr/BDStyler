"""BDStyler translation catalogs: extraction of the marked texts, update, check.

    .venv/Scripts/python tools/i18n.py update   # rewrites bdstyler.pot and each <language>.po
    .venv/Scripts/python tools/i18n.py check    # return code 1 if a catalog is out of date

The texts are the literal arguments of the ``tr()``, ``trn()``, ``trc()`` and ``tr_noop()``
calls in the code (:mod:`bdstyler.i18n`). ``update`` keeps the existing translations, adds the
new texts without translation and moves to the end, commented out (``#~``), the translations
of the texts that have disappeared. ``check`` reports a template out of date with the code,
an untranslated or fuzzy text, and a translation whose ``{…}`` fields differ from those of
the text (``format()`` would fail).

New language: copy ``src/bdstyler/locale/bdstyler.pot`` to ``<code>.po`` next to it, fill in
``Language`` and ``Plural-Forms`` in the header, translate (Poedit, Lokalize… or a text
editor), then add the name of the language to ``_AUTONYMS`` in ``src/bdstyler/i18n.py`` and
the language to the installers (``packaging/``): the tests name what is still missing.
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
WIDTH = 79  # width of the written lines, like msgcat

POT_COMMENTS = [
    "BDStyler interface texts, in French (the source language): template of the catalogs.",
    "Made by 'tools/i18n.py update' from the code: do not edit by hand.",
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
    """Texts found in the code, in order of first appearance, and faulty calls."""

    messages: list[Message] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- extraction
def _literal(node: ast.expr) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def extract(src: Path = SRC) -> Extraction:
    """The marked texts of ``src/bdstyler`` (files sorted, then code order)."""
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
                        f"{where}: tr() of a computed text (f-string, +, if): it will never "
                        f"be translated — format after the translation"
                    )
                continue  # tr(CONSTANT): text marked elsewhere by tr_noop()
            if call.keywords or len(values) != len(roles) or None in values:
                result.problems.append(f"{where}: {name}() expects {len(roles)} literal text(s)")
                continue
            fields = dict(zip(roles, values, strict=True))
            msgid = fields["msgid"] or ""
            if not msgid.strip():
                result.problems.append(f"{where}: {name}() of an empty text")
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
                result.problems.append(f"{where}: '{msgid}' has two different plurals")
            if reference not in message.references:
                message.references.append(reference)
    return result


# --------------------------------------------------------------------------- writing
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
    """``piece`` as escaped strings that fit on a line, split after a space."""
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
    """The lines of a catalog entry."""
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
    """The text of a catalog (header first, obsolete entries at the end)."""
    ordered = sorted(messages, key=lambda m: (not m.is_header, m.obsolete))
    return "\n".join("\n".join(format_message(message)) + "\n" for message in ordered)


def template(extraction: Extraction) -> list[Message]:
    header = Message(msgid="", translations=[POT_HEADER], comments=list(POT_COMMENTS))
    return [header, *extraction.messages]


# --------------------------------------------------------------------------- merge
def plural_count(messages: Iterable[Message]) -> int:
    """Number of plural forms declared by the header (2 by default)."""
    match = _PLURAL_COUNT.search(header_fields(messages).get("Plural-Forms", ""))
    return int(match.group(1)) if match else 2


def merge(pot: Sequence[Message], existing: Sequence[Message]) -> list[Message]:
    """The ``existing`` catalog updated from the ``pot`` template.

    Header and translator comments kept; references and format flags taken from the template;
    translations kept for an unchanged text; those of the texts that disappeared moved to the
    end as comments (``#~``).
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
                    flags.insert(0, "fuzzy")  # source plural changed: to be reviewed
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


# --------------------------------------------------------------------------- check
def catalog_problems(
    language: str, messages: Sequence[Message], pot: Sequence[Message]
) -> list[str]:
    """What is missing or wrong in the catalog of a language, compared with the template."""
    problems: list[str] = []
    fields = header_fields(messages)
    if fields.get("Language") != language:
        problems.append(f"{language}: header 'Language: {fields.get('Language', '')}'")
    if not _PLURAL_COUNT.search(fields.get("Plural-Forms", "")):
        problems.append(f"{language}: header without 'Plural-Forms'")
    entries = {m.key: m for m in messages if not m.is_header and not m.obsolete}
    forms = plural_count(messages)
    for model in pot:
        if model.is_header:
            continue
        label = f"{language}: '{model.msgid[:60]}'"
        entry = entries.get(model.key)
        if entry is None:
            problems.append(f"{label} missing (tools/i18n.py update)")
            continue
        if entry.fuzzy:
            problems.append(f"{label}: fuzzy translation, to be reviewed")
        if not all(entry.translations):
            problems.append(f"{label}: not translated")
            continue
        if entry.msgid_plural is not None and len(entry.translations) != forms:
            problems.append(f"{label}: {len(entry.translations)} forms instead of {forms}")
        # Same fields as the source text (singular or plural): format() must lose nothing
        # nor ask for anything unknown.
        sources = [placeholders(entry.msgid), placeholders(entry.msgid_plural or entry.msgid)]
        for translation in entry.translations:
            if placeholders(translation) not in sources:
                problems.append(f"{label}: fields {placeholders(translation)} ≠ {sources[0]}")
                break
    return problems


def check(src: Path = SRC, locale: Path = LOCALE) -> list[str]:
    """What keeps the catalogs from being up to date and complete (empty if all is well)."""
    extraction = extract(src)
    problems = list(extraction.problems)
    pot = template(extraction)
    pot_path = locale / TEMPLATE
    if not pot_path.is_file() or pot_path.read_text(encoding="utf-8") != format_po(pot):
        problems.append(f"{TEMPLATE} out of date with the code (tools/i18n.py update)")
    for path in sorted(locale.glob("*.po")):
        try:
            messages = parse_po(path.read_text(encoding="utf-8"), source=str(path))
        except (OSError, UnicodeDecodeError, PoError) as exc:
            problems.append(f"{path.name} unreadable: {exc}")
            continue
        problems += catalog_problems(path.stem, messages, pot)
    return problems


def statistics(messages: Sequence[Message]) -> str:
    entries = [m for m in messages if not m.is_header and not m.obsolete]
    done = sum(m.translated for m in entries)
    fuzzy = sum(m.fuzzy for m in entries)
    obsolete = sum(m.obsolete for m in messages)
    return f"{done}/{len(entries)} translated, {fuzzy} fuzzy, {obsolete} obsolete"


# --------------------------------------------------------------------------- program
def update(src: Path = SRC, locale: Path = LOCALE) -> list[str]:
    """Rewrites the template and each catalog; returns the extraction problems."""
    extraction = extract(src)
    pot = template(extraction)
    locale.mkdir(parents=True, exist_ok=True)
    (locale / TEMPLATE).write_text(format_po(pot), encoding="utf-8", newline="\n")
    print(f"{TEMPLATE}: {len(extraction.messages)} texts")
    for path in sorted(locale.glob("*.po")):
        existing = parse_po(path.read_text(encoding="utf-8"), source=str(path))
        merged = merge(pot, existing)
        path.write_text(format_po(merged), encoding="utf-8", newline="\n")
        print(f"{path.name}: {statistics(merged)}")
    return extraction.problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("command", choices=["update", "check"])
    args = parser.parse_args(argv)
    problems = update() if args.command == "update" else check()
    for problem in problems:
        print(f"✗ {problem}")
    if args.command == "check" and not problems:
        print("Catalogs up to date and complete.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
