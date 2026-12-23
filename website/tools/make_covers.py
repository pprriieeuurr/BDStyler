"""Makes the cases, the discs, the spines and the sharing picture of the site, in every language.

They are drawn in HTML and photographed by Chrome (or Edge), then written in
``website/static/img/<language>/`` as WebP pictures. To be run by hand when a cover changes:

    python website/tools/make_covers.py                    every language
    python website/tools/make_covers.py --languages en fr

It needs PySide6 (which BDStyler uses) to cut the pictures, Chrome, and a network: the letters of
the covers come from Google Fonts while they are drawn. The pictures are kept in the repository:
building the site does not run this program.
"""

from __future__ import annotations

import argparse
import html
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
ART = TOOLS / "art"
IMAGES = TOOLS.parent / "static" / "img"
LANGUAGES = ("en", "fr", "de", "es", "it")

BROWSERS = (
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "google-chrome",
    "chromium",
)
FONTS = (
    "https://fonts.googleapis.com/css2?family=Josefin+Sans:wght@300;400;600;700"
    "&family=Sofia+Sans+Extra+Condensed:ital,wght@0,400;0,600;0,800;0,900;1,900"
    "&family=Sofia+Sans:wght@500;800&family=Gabarito:wght@500;700;900"
    "&family=Bodoni+Moda:ital,opsz,wght@0,6..96,400;1,6..96,400&family=Italiana"
    "&family=Young+Serif&family=Figtree:wght@400;600;800&display=block"
)
#: The texts whose width depends on the language shrink until they fit (``data-fit``, in pixels).
FIT = """<script>document.fonts.ready.then(() => { for (const e of document.querySelectorAll('[data-fit]')) {
 const room = +e.dataset.fit; let size = parseFloat(getComputedStyle(e).fontSize);
 e.style.whiteSpace = 'nowrap'; const box = document.createElement('span'); box.style.display = 'inline-block';
 box.append(...e.childNodes); e.append(box);
 while (box.offsetWidth > room && size > 8) { size -= 1; e.style.fontSize = size + 'px'; } } });</script>"""


@dataclass(frozen=True)
class Work:
    """A film that does not exist: the art of its cover, its words, the colours of its spine."""

    art: str
    words: Callable[[dict[str, str]], str]
    disc: Callable[[dict[str, str]], str]
    spine: tuple[str, str, str]  # the background, the colour and the letters


def at(style: str, text: str, fit: int = 0) -> str:
    more = f' data-fit="{fit}"' if fit else ""
    return f'<div{more} style="position:absolute;{style}">{text}</div>'


def svg(content: str) -> str:
    return (
        '<svg viewBox="0 0 1290 1480" style="position:absolute;inset:0;width:100%;height:100%">'
        f"{content}</svg>"
    )


def confetti(count: int, seed: int, colours: tuple[str, ...]) -> str:
    out = []
    state = seed

    def random() -> float:
        nonlocal state
        state = (state * 9301 + 49297) % 233280
        return state / 233280

    for _ in range(count):
        x, y, turn = random() * 1290, random() * 1480, random() * 360
        colour, kind = colours[int(random() * len(colours))], random()
        if kind < 0.45:
            out.append(
                f'<rect x="{x}" y="{y}" width="26" height="12" rx="3" fill="{colour}" '
                f'transform="rotate({turn} {x} {y})"/>'
            )
        elif kind < 0.75:
            out.append(f'<circle cx="{x}" cy="{y}" r="9" fill="{colour}"/>')
        else:
            out.append(
                f'<path d="M{x} {y}q14 -22 28 0t28 0" fill="none" stroke="{colour}" '
                f'stroke-width="7" stroke-linecap="round" transform="rotate({turn} {x} {y})"/>'
            )
    return "".join(out)


def balloon(x: int, y: int, size: float, colour: str) -> str:
    return (
        f'<g transform="translate({x} {y}) scale({size})"><path d="M0 128q-26 90 10 170t-14 170" '
        f'fill="none" stroke="#d9a77a" stroke-width="5"/><ellipse rx="100" ry="122" fill="{colour}"/>'
        f'<path d="M-16 118l32 0l-6 20l-20 0z" fill="{colour}"/><ellipse cx="-36" cy="-46" rx="20" '
        'ry="34" fill="#fff" opacity=".45" transform="rotate(24 -36 -46)"/></g>'
    )


def pin(x: int, y: int, colour: str) -> str:
    return (
        f'<g transform="translate({x} {y})"><path d="M0 0C-52 -74 -78 -104 -78 -150a78 78 0 0 1 '
        f'156 0C78 -104 52 -74 0 0z" fill="{colour}"/><circle cy="-150" r="32" fill="#fff8ea"/></g>'
    )


def curtain(x: int, way: int) -> str:
    return "".join(
        f'<rect x="{x + way * fold * 46 - (46 if way < 0 else 0)}" width="46" height="1480" '
        'fill="url(#fold)"/>'
        for fold in range(6)
    )


def photo(name: str) -> str:
    return (ART / f"{name}.webp").as_uri()


CENTRE = "left:0;right:0;text-align:center;"
WORKS = {
    "movie": Work(
        art=at(f"inset:0;background:url({photo('sunset')}) 58% 50%/auto 100%", "")
        + at(
            "inset:0;background:linear-gradient(180deg,rgba(38,14,58,.35),rgba(38,14,58,0) 45%,"
            "rgba(24,8,36,.75))",
            "",
        ),
        words=lambda t: (
            at("inset:56px;border:3px solid rgba(255,217,150,.75)", "")
            + at(
                f"{CENTRE}top:215px;color:#fff1da;font:600 178px/.98 'Josefin Sans';letter-spacing:2px",
                f"{t['movie1']}<br>{t['movie2']}",
                1080,
            )
            + at(
                f"{CENTRE}top:600px;color:#ffdba6;font:400 54px 'Josefin Sans';letter-spacing:1px",
                t["movie_text"],
            )
            + at(
                f"{CENTRE}bottom:110px;color:#ffe6c8;font:400 47px/1.15 'Sofia Sans Extra Condensed';"
                "letter-spacing:2px",
                t["movie_foot"],
            )
        ),
        disc=lambda t: at(
            f"{CENTRE}top:150px;color:#fff1da;font:600 92px/1 'Josefin Sans';letter-spacing:1px",
            f"{t['movie1']}<br>{t['movie2']}",
            640,
        ),
        spine=("#4a1846", "#ffe9c9", "600 44px 'Josefin Sans'"),
    ),
    "travel": Work(
        art=at("inset:0;background:#f3e2c2", "")
        + svg(
            '<circle cx="985" cy="560" r="150" fill="#f6b04a"/><path d="M0 900Q240 720 480 850T960 '
            '800T1290 880V1480H0z" fill="#8fb7a4"/><path d="M0 1040Q300 880 640 1010T1290 980V1480H0z" '
            'fill="#3f8278"/><path d="M0 1200Q380 1070 760 1190T1290 1150V1480H0z" fill="#1f5a5b"/>'
            '<path d="M190 1330C330 1010 520 1240 640 1010S900 820 1010 1010" fill="none" '
            'stroke="#fff4dc" stroke-width="13" stroke-dasharray="2 34" stroke-linecap="round"/>'
            + pin(190, 1330, "#c2512b")
            + pin(640, 1010, "#f6b04a")
            + pin(1010, 1010, "#c2512b")
        ),
        words=lambda t: (
            at(
                "left:96px;top:104px;color:#3b2a1e;font:400 188px/.94 'Young Serif';letter-spacing:-4px",
                f"{t['travel1']}<br>{t['travel2']}",
                1090,
            )
            + at("left:104px;top:500px;color:#7a4a2c;font:600 52px 'Figtree'", t["travel_text"])
        ),
        disc=lambda t: at(
            f"{CENTRE}top:140px;color:#3b2a1e;font:400 104px/1 'Young Serif'",
            f"{t['travel1']}<br>{t['travel2']}",
            620,
        ),
        spine=("#c2512b", "#fff4dc", "400 44px 'Young Serif'"),
    ),
    "wedding": Work(
        art=at("inset:0;background:radial-gradient(circle at 50% 42%,#fbfaf4,#e6e9dc)", "")
        + at(f"{CENTRE}top:150px;color:#c3cdb4;font:italic 400 1180px/1 'Bodoni Moda'", "&amp;"),
        words=lambda t: (
            at("inset:58px;border:2px solid #9aa78a", "")
            + at(
                f"{CENTRE}top:560px;color:#3f3d32;font:400 196px/1 'Italiana'",
                f"{t['wedding1']}<br>{t['wedding2']}",
                1060,
            )
            + at(
                f"{CENTRE}bottom:150px;color:#5d6350;font:400 50px 'Josefin Sans';letter-spacing:1px",
                t["wedding_text"],
                1080,
            )
        ),
        disc=lambda t: at(
            f"{CENTRE}top:150px;color:#3f3d32;font:400 112px/1 'Italiana'",
            f"{t['wedding1']}<br>{t['wedding2']}",
            640,
        ),
        spine=("#eef0e7", "#4c4a3e", "400 44px 'Italiana'"),
    ),
    "birthday": Work(
        art=at("inset:0;background:#fff3cf", "")
        + svg(
            confetti(74, 7, ("#ff4f86", "#ffb703", "#22b8cf", "#5f3dc4"))
            + balloon(180, 330, 1.35, "#ff4f86")
            + balloon(1110, 260, 1.15, "#22b8cf")
            + balloon(1010, 560, 0.85, "#ffb703")
        ),
        words=lambda t: (
            at(
                f"{CENTRE}top:420px;color:#3a1d6e;font:900 640px/.82 'Gabarito';letter-spacing:-34px",
                "10",
            )
            + at(
                f"{CENTRE}top:985px;color:#3a1d6e;font:900 200px/1 'Gabarito';letter-spacing:-5px",
                t["birthday_word"],
                1100,
            )
            + at(
                "left:50%;top:1240px;transform:translateX(-50%) rotate(-3deg);background:#ff4f86;"
                "color:#fff;padding:20px 48px 24px;border-radius:60px;font:700 58px 'Gabarito'",
                t["birthday_text"],
                1010,
            )
        ),
        disc=lambda t: at(f"{CENTRE}top:92px;color:#3a1d6e;font:900 300px/.9 'Gabarito'", "10"),
        spine=("#ff4f86", "#ffffff", "900 44px 'Gabarito'"),
    ),
    "concert": Work(
        art=at(
            f"inset:0;background:url({photo('lights')}) 70% 50%/auto 100%;"
            "filter:hue-rotate(250deg) saturate(1.5) brightness(.95)",
            "",
        )
        + at(
            "inset:0;background:linear-gradient(180deg,rgba(16,5,34,.25),rgba(16,5,34,.1) 40%,"
            "rgba(12,3,28,.9))",
            "",
        ),
        words=lambda t: (
            at(
                "left:78px;bottom:250px;color:#fff;font:900 505px/.78 'Sofia Sans Extra Condensed';"
                "letter-spacing:-8px",
                f"{t['concert1']}<br>{t['concert2']}",
                1130,
            )
            + at(
                "left:92px;bottom:120px;color:#ff8be6;font:600 60px 'Sofia Sans Extra Condensed';"
                "letter-spacing:2px",
                t["concert_text"],
            )
        ),
        disc=lambda t: at(
            f"{CENTRE}top:140px;color:#fff;font:900 190px/.82 'Sofia Sans Extra Condensed'",
            f"{t['concert1']}<br>{t['concert2'].replace('<br>', '')}",
            640,
        ),
        spine=("#190b2e", "#ff4fd8", "900 48px 'Sofia Sans Extra Condensed'"),
    ),
    "sport": Work(
        art=at(
            "inset:0;background:repeating-linear-gradient(98deg,#14592c 0 160px,#176633 160px 320px)",
            "",
        )
        + svg(
            '<g fill="none" stroke="#fff" stroke-opacity=".8" stroke-width="10"><circle cx="645" '
            'cy="1060" r="330"/><path d="M0 1060H1290"/></g><circle cx="645" cy="1060" r="18" '
            'fill="#fff"/><path d="M-60 210L520 110L500 205L-80 305z" fill="#c6ff3d"/><path d="M-60 '
            '345L330 278L318 325L-72 392z" fill="#fff"/>'
        )
        + at(
            "inset:0;background:radial-gradient(circle at 50% 45%,rgba(0,0,0,0),rgba(0,20,8,.55))",
            "",
        ),
        words=lambda t: (
            at(
                "left:70px;top:400px;color:#fff;font:italic 900 400px/.78 'Sofia Sans Extra Condensed';"
                "letter-spacing:-6px",
                f"{t['sport1']}<br>{t['sport2']}<br>{t['sport3']}",
                1120,
            )
            + at(
                "left:84px;bottom:96px;color:#c6ff3d;font:600 62px 'Sofia Sans Extra Condensed';"
                "letter-spacing:1px",
                t["sport_text"],
                1120,
            )
        ),
        disc=lambda t: at(
            f"{CENTRE}top:120px;color:#fff;font:italic 900 170px/.82 'Sofia Sans Extra Condensed'",
            f"{t['sport1']} {t['sport2']}<br>{t['sport3']}",
            660,
        ),
        spine=("#0c3a1d", "#c6ff3d", "italic 900 48px 'Sofia Sans Extra Condensed'"),
    ),
    "show": Work(
        art=at("inset:0;background:radial-gradient(circle at 50% 62%,#5a1a1f,#1b0709 70%)", "")
        + svg(
            '<defs><linearGradient id="fold"><stop offset="0" stop-color="#7d101b"/><stop offset=".45" '
            'stop-color="#cf2636"/><stop offset="1" stop-color="#6a0c16"/></linearGradient></defs>'
            + curtain(0, 1)
            + curtain(1290, -1)
            + "".join(
                f'<path d="M{fold * 258} 0h258v150a129 110 0 0 1 -258 0z" fill="#c42232" '
                'stroke="#f0be4a" stroke-width="10"/>'
                for fold in range(5)
            )
            + '<path d="M330 1480Q645 1300 960 1480z" fill="#f6cf6a" opacity=".18"/>'
            '<ellipse cx="645" cy="1300" rx="330" ry="60" fill="#ffe6a8" opacity=".22"/>'
        ),
        words=lambda t: (
            at(
                f"{CENTRE}top:520px;color:#f9d77e;font:400 176px/1 'Young Serif';letter-spacing:-3px",
                f"{t['show1']}<br>{t['show2']}",
                760,
            )
            + at(
                f"{CENTRE}top:960px;color:#ffe9c4;font:400 52px 'Young Serif'", t["show_text"], 740
            )
        ),
        disc=lambda t: at(
            f"{CENTRE}top:220px;color:#f9d77e;font:400 100px/1 'Young Serif'",
            f"{t['show1']} {t['show2']}",
            700,
        ),
        spine=("#8c1420", "#f6cf6a", "400 42px 'Young Serif'"),
    ),
    "series": Work(
        art=at("inset:0;background:#0b1d30", "")
        + svg(
            '<circle cx="910" cy="470" r="470" fill="#11504f"/><circle cx="910" cy="470" r="330" '
            'fill="#14766e"/><circle cx="910" cy="470" r="190" fill="#3fd6b8"/><circle cx="400" '
            'cy="900" r="250" fill="none" stroke="#5ff0d0" stroke-width="8"/>'
        ),
        words=lambda t: (
            at(
                "left:92px;bottom:300px;color:#fff;font:900 270px/.86 'Gabarito';letter-spacing:-9px",
                f"{t['series1']}<br>{t['series2']}",
                1100,
            )
            + at(
                "left:104px;bottom:170px;color:#8ff5df;font:500 62px 'Gabarito'",
                t["series_text"],
                1090,
            )
        ),
        disc=lambda t: at(
            f"{CENTRE}top:170px;color:#fff;font:900 130px/1 'Gabarito'", t["series_spine"], 640
        ),
        spine=("#0e2236", "#5ff0d0", "900 44px 'Gabarito'"),
    ),
    "memories": Work(
        art=at("inset:0;background:#f8e9df", "")
        + svg(
            '<circle cx="190" cy="230" r="330" fill="#f2b8a3"/><circle cx="1120" cy="1250" r="380" '
            'fill="#b9d8c8"/><circle cx="1080" cy="240" r="120" fill="#f5c86b"/>'
        ),
        words=lambda t: (
            "".join(
                at(
                    f"left:{x}px;top:{y}px;width:450px;padding:22px 22px 70px;background:#fff;"
                    f"box-shadow:0 18px 40px rgba(80,30,20,.28);transform:rotate({turn}deg)",
                    f'<div style="height:300px;background:url({photo(f"photo-{number}")}) center/cover"></div>',
                )
                for x, y, turn, number in (
                    (150, 640, -7, 2),
                    (650, 590, 5, 3),
                    (260, 1010, 4, 1),
                    (720, 960, -5, 4),
                )
            )
            + at(
                "left:96px;top:150px;color:#4a2130;font:800 172px/.95 'Figtree';letter-spacing:-7px",
                f"{t['memories1']}<br>{t['memories2']}",
                1100,
            )
        ),
        disc=lambda t: at(
            f"{CENTRE}top:170px;color:#4a2130;font:800 104px/1 'Figtree';letter-spacing:-3px",
            f"{t['memories1']}<br>{t['memories2']}",
            640,
        ),
        spine=("#e8745a", "#fff7ef", "800 42px 'Figtree'"),
    ),
}

#: The words of the covers, in each language.
WORDS: dict[str, dict[str, str]] = {
    "en": {
        "movie1": "SUMMER IN",
        "movie2": "BRITTANY",
        "movie_text": "The holiday film",
        "movie_foot": "A FAMILY FILM<br>4 CHAPTERS · 2 EXTRAS",
        "movie_spine": "SUMMER IN BRITTANY",
        "travel1": "Our",
        "travel2": "trip",
        "travel_text": "In four stages",
        "travel_spine": "Our trip",
        "wedding1": "Our",
        "wedding2": "wedding",
        "wedding_spine": "Our wedding",
        "wedding_text": "The ceremony, the dinner, the party",
        "birthday_word": "today!",
        "birthday_text": "The party, the cake, the presents",
        "birthday_spine": "Ten today!",
        "concert1": "IN",
        "concert2": "CON<br>CERT",
        "concert_text": "TEN SONGS, ONE EVENING",
        "concert_spine": "IN CONCERT",
        "sport1": "THE",
        "sport2": "BIG",
        "sport3": "MATCH",
        "sport_text": "THE MATCH, 6 HIGHLIGHTS, THE INTERVIEWS",
        "sport_spine": "THE BIG MATCH",
        "show1": "The",
        "show2": "show",
        "show_text": "Four acts<br>and the backstage",
        "show_spine": "The show",
        "series1": "Season",
        "series2": "one",
        "series_text": "Six episodes, in a row or one by one",
        "series_spine": "Season 1",
        "memories1": "Our",
        "memories2": "memories",
        "memories_spine": "Our memories",
        "card": "Your film,<br>on a real<br>Blu-ray.",
        "card_text": "Real interactive menus. Free and open source.",
    },
    "fr": {
        "movie1": "ÉTÉ EN",
        "movie2": "BRETAGNE",
        "movie_text": "Le film des vacances",
        "movie_foot": "UN FILM DE FAMILLE<br>4 CHAPITRES · 2 BONUS",
        "movie_spine": "ÉTÉ EN BRETAGNE",
        "travel1": "Notre",
        "travel2": "voyage",
        "travel_text": "En quatre étapes",
        "travel_spine": "Notre voyage",
        "wedding1": "Notre",
        "wedding2": "mariage",
        "wedding_spine": "Notre mariage",
        "wedding_text": "La cérémonie, le repas, la soirée",
        "birthday_word": "ans !",
        "birthday_text": "La fête, le gâteau, les cadeaux",
        "birthday_spine": "Dix ans !",
        "concert1": "EN",
        "concert2": "CONCERT",  # in one piece: cut, it says something else in French
        "concert_text": "DIX MORCEAUX, UNE SEULE SOIRÉE",
        "concert_spine": "EN CONCERT",
        "sport1": "LE",
        "sport2": "GRAND",
        "sport3": "MATCH",
        "sport_text": "LE MATCH, 6 TEMPS FORTS, LES INTERVIEWS",
        "sport_spine": "LE GRAND MATCH",
        "show1": "Le",
        "show2": "spectacle",
        "show_text": "Quatre actes<br>et les coulisses",
        "show_spine": "Le spectacle",
        "series1": "Saison",
        "series2": "un",
        "series_text": "Six épisodes, d'affilée ou au choix",
        "series_spine": "Saison 1",
        "memories1": "Nos",
        "memories2": "souvenirs",
        "memories_spine": "Nos souvenirs",
        "card": "Votre film,<br>dans<br>la boîte.",
        "card_text": "De vrais menus interactifs. Gratuit et libre.",
    },
    "de": {
        "movie1": "SOMMER IN",
        "movie2": "DER BRETAGNE",
        "movie_text": "Der Urlaubsfilm",
        "movie_foot": "EIN FAMILIENFILM<br>4 KAPITEL · 2 EXTRAS",
        "movie_spine": "SOMMER IN DER BRETAGNE",
        "travel1": "Unsere",
        "travel2": "Reise",
        "travel_text": "In vier Etappen",
        "travel_spine": "Unsere Reise",
        "wedding1": "Unsere",
        "wedding2": "Hochzeit",
        "wedding_spine": "Unsere Hochzeit",
        "wedding_text": "Die Trauung, das Essen, die Feier",
        "birthday_word": "Jahre!",
        "birthday_text": "Die Feier, die Torte, die Geschenke",
        "birthday_spine": "Zehn Jahre!",
        "concert1": "IM",
        "concert2": "KON<br>ZERT",
        "concert_text": "ZEHN STÜCKE, EIN ABEND",
        "concert_spine": "IM KONZERT",
        "sport1": "DAS",
        "sport2": "GROSSE",
        "sport3": "SPIEL",
        "sport_text": "DAS SPIEL, 6 HÖHEPUNKTE, DIE INTERVIEWS",
        "sport_spine": "DAS GROSSE SPIEL",
        "show1": "Die",
        "show2": "Aufführung",
        "show_text": "Vier Akte und ein Blick<br>hinter die Kulissen",
        "show_spine": "Die Aufführung",
        "series1": "Staffel",
        "series2": "eins",
        "series_text": "Sechs Folgen, am Stück oder einzeln",
        "series_spine": "Staffel 1",
        "memories1": "Unsere",
        "memories2": "Erinnerungen",
        "memories_spine": "Unsere Erinnerungen",
        "card": "Ihr Film<br>auf echter<br>Blu-ray.",
        "card_text": "Echte interaktive Menüs. Kostenlos und quelloffen.",
    },
    "es": {
        "movie1": "VERANO EN",
        "movie2": "BRETAÑA",
        "movie_text": "La película de las vacaciones",
        "movie_foot": "UNA PELÍCULA FAMILIAR<br>4 CAPÍTULOS · 2 EXTRAS",
        "movie_spine": "VERANO EN BRETAÑA",
        "travel1": "Nuestro",
        "travel2": "viaje",
        "travel_text": "En cuatro etapas",
        "travel_spine": "Nuestro viaje",
        "wedding1": "Nuestra",
        "wedding2": "boda",
        "wedding_spine": "Nuestra boda",
        "wedding_text": "La ceremonia, el banquete, la fiesta",
        "birthday_word": "años",
        "birthday_text": "La fiesta, la tarta, los regalos",
        "birthday_spine": "¡Diez años!",
        "concert1": "EN",
        "concert2": "CON<br>CIERTO",
        "concert_text": "DIEZ TEMAS, UNA SOLA NOCHE",
        "concert_spine": "EN CONCIERTO",
        "sport1": "EL",
        "sport2": "GRAN",
        "sport3": "PARTIDO",
        "sport_text": "EL PARTIDO, 6 JUGADAS, LAS ENTREVISTAS",
        "sport_spine": "EL GRAN PARTIDO",
        "show1": "La",
        "show2": "función",
        "show_text": "Cuatro actos<br>y los bastidores",
        "show_spine": "La función",
        "series1": "Temporada",
        "series2": "uno",
        "series_text": "Seis episodios, seguidos o a elegir",
        "series_spine": "Temporada 1",
        "memories1": "Nuestros",
        "memories2": "recuerdos",
        "memories_spine": "Nuestros recuerdos",
        "card": "Tus vídeos:<br>un Blu-ray<br>de película",
        "card_text": "Menús interactivos de verdad. Gratis y de código abierto.",
    },
    "it": {
        "movie1": "ESTATE IN",
        "movie2": "BRETAGNA",
        "movie_text": "Il film delle vacanze",
        "movie_foot": "UN FILM DI FAMIGLIA<br>4 CAPITOLI · 2 EXTRA",
        "movie_spine": "ESTATE IN BRETAGNA",
        "travel1": "Il nostro",
        "travel2": "viaggio",
        "travel_text": "In quattro tappe",
        "travel_spine": "Il nostro viaggio",
        "wedding1": "Il nostro",
        "wedding2": "matrimonio",
        "wedding_spine": "Il nostro matrimonio",
        "wedding_text": "La cerimonia, il pranzo, la festa",
        "birthday_word": "anni!",
        "birthday_text": "La festa, la torta, i regali",
        "birthday_spine": "Dieci anni!",
        "concert1": "IN",
        "concert2": "CON<br>CERTO",
        "concert_text": "DIECI BRANI, UNA SOLA SERA",
        "concert_spine": "IN CONCERTO",
        "sport1": "LA",
        "sport2": "GRANDE",
        "sport3": "PARTITA",
        "sport_text": "LA PARTITA, 6 AZIONI, LE INTERVISTE",
        "sport_spine": "LA GRANDE PARTITA",
        "show1": "Lo",
        "show2": "spettacolo",
        "show_text": "Quattro atti<br>e il dietro le quinte",
        "show_spine": "Lo spettacolo",
        "series1": "Stagione",
        "series2": "uno",
        "series_text": "Sei episodi, di fila o a scelta",
        "series_spine": "Stagione 1",
        "memories1": "I nostri",
        "memories2": "ricordi",
        "memories_spine": "I nostri ricordi",
        "card": "Il tuo film<br>su un vero<br>Blu-ray.",
        "card_text": "Veri menu interattivi. Gratuito e open source.",
    },
}

# ------------------------------------------------------------------ the objects
CASE_WIDTH, CASE_HEIGHT, DEPTH = 675, 855, 66  # 5 pixels a millimetre
PLASTIC = "linear-gradient(100deg,#1c69e0,#2f86f5 22%,#1a63d8 55%,#1452bd)"
HOLE = "mask:radial-gradient(circle at center,transparent 0 74.5px,#000 75.5px)"
HUB = (
    '<div style="position:absolute;left:50%;top:50%;width:236px;height:236px;margin:-118px;'
    "border-radius:50%;background:radial-gradient(circle,transparent 74px,rgba(255,255,255,.85) 75px,"
    "rgba(226,234,246,.8) 88px,rgba(255,255,255,.9) 92px,rgba(214,225,240,.82) 112px,"
    'rgba(120,140,170,.7) 117px,transparent 118px)"></div>'
)
SHEEN = at(
    "inset:0;border-radius:50%;background:conic-gradient(from 20deg,rgba(255,255,255,0) 0 6%,"
    "rgba(255,255,255,.42) 11%,rgba(190,225,255,.12) 15%,rgba(255,255,255,0) 22% 48%,"
    "rgba(255,255,255,.34) 58%,rgba(255,210,245,.12) 63%,rgba(255,255,255,0) 72% 100%)",
    "",
)


def scaled(content: str, size: float, top: int = 0) -> str:
    return at(
        f"left:0;top:{top}px;width:1290px;height:1480px;transform:scale({size});transform-origin:0 0",
        content,
    )


def front(work: Work, words: dict[str, str]) -> str:
    cover = at("inset:0;overflow:hidden", work.art + work.words(words))
    return (
        f'<div style="position:absolute;left:0;top:0;width:{CASE_WIDTH}px;height:{CASE_HEIGHT}px;'
        f"border-radius:5px 12px 12px 5px;background:{PLASTIC};overflow:hidden;"
        'box-shadow:inset 0 0 0 1.5px rgba(255,255,255,.35)">'
        + at(
            "left:0;right:0;top:0;height:64px;background:linear-gradient(180deg,rgba(255,255,255,.38),"
            "rgba(255,255,255,.05) 55%,rgba(6,30,90,.25))",
            "",
        )
        + at(
            "left:10px;top:66px;width:645px;height:740px;overflow:hidden;box-shadow:0 0 0 1px rgba(4,20,60,.5)",
            scaled(cover, 0.5),
        )
        + at(
            "inset:0;background:linear-gradient(112deg,rgba(255,255,255,.26) 0,rgba(255,255,255,.07) 24%,"
            "rgba(255,255,255,0) 25%,rgba(255,255,255,0) 70%,rgba(255,255,255,.1) 71%,rgba(255,255,255,0) 90%)",
            "",
        )
        + "</div>"
    )


def spine(work: Work, text: str) -> str:
    background, colour, font = work.spine
    return (
        f'<div style="position:absolute;left:0;top:0;width:{DEPTH}px;height:{CASE_HEIGHT}px;'
        "border-radius:5px 3px 3px 5px;background:linear-gradient(90deg,#0f48ab,#1f6fe6 60%,#0f4ab0);"
        'overflow:hidden">'
        + at(f"left:4px;right:4px;top:66px;height:740px;background:{background}", "")
        + at(
            f"left:50%;top:436px;width:700px;margin-left:-350px;height:{DEPTH}px;margin-top:-{DEPTH // 2}px;"
            f"transform:rotate(90deg);color:{colour};font:{font};line-height:{DEPTH + 4}px;"
            "white-space:nowrap;padding-left:34px;box-sizing:border-box",
            text,
        )
        + at(
            "inset:0;background:linear-gradient(90deg,rgba(0,8,30,.42),rgba(0,8,30,.08) 55%,"
            "rgba(255,255,255,.2))",
            "",
        )
        + "</div>"
    )


def case(name: str, words: dict[str, str]) -> str:
    """The closed case, seen from its front and its spine, 900 x 1000."""
    work = WORKS[name]
    half = DEPTH // 2
    inside = (
        f'<div style="position:absolute;left:0;top:0;transform:translateZ({half}px)">{front(work, words)}</div>'
        + at(
            f"left:{-half}px;top:0;width:{DEPTH}px;height:{CASE_HEIGHT}px;transform:rotateY(-90deg)",
            spine(work, words[f"{name}_spine"]),
        )
        + at(
            f"left:{CASE_WIDTH - half}px;top:0;width:{DEPTH}px;height:{CASE_HEIGHT}px;"
            "transform:rotateY(90deg);background:linear-gradient(90deg,#1a5cc9,#0d3f9b)",
            "",
        )
        + at(
            f"left:0;top:{-half}px;width:{CASE_WIDTH}px;height:{DEPTH}px;transform:rotateX(90deg);"
            "background:linear-gradient(180deg,#0f48ab,#3f93ff)",
            "",
        )
    )
    return (
        '<div style="position:absolute;inset:0;perspective:2600px;'
        'filter:drop-shadow(0 26px 26px rgba(4,16,48,.34))">'
        f'<div style="position:absolute;left:50%;top:50%;width:{CASE_WIDTH}px;height:{CASE_HEIGHT}px;'
        f"margin:-{CASE_HEIGHT / 2}px 0 0 -{CASE_WIDTH / 2}px;transform-style:preserve-3d;"
        f'transform:rotateX(3deg) rotateY(33deg)">{inside}</div></div>'
    )


def disc(name: str, words: dict[str, str]) -> str:
    """The printed side of a disc, 1200 x 1200."""
    work = WORKS[name]
    return (
        f'<div style="position:absolute;inset:0;border-radius:50%;{HOLE}">'
        + at(
            "inset:0;border-radius:50%;overflow:hidden",
            scaled(work.art, 0.931, -60) + work.disc(words),
        )
        + SHEEN
        + at(
            "inset:0;border-radius:50%;box-shadow:inset 0 0 0 5px rgba(255,255,255,.55),"
            "inset 0 0 0 9px rgba(20,30,60,.28)",
            "",
        )
        + HUB
        + "</div>"
    )


def recorded_disc() -> str:
    """The recorded side of a disc, 1200 x 1200."""
    return (
        f'<div style="position:absolute;inset:0;border-radius:50%;{HOLE}">'
        + at(
            "inset:0;border-radius:50%;background:radial-gradient(circle,#2a2f6b 0 20%,#1b1f52 60%,#141743)",
            "",
        )
        + at(
            "inset:0;border-radius:50%;background:conic-gradient(from 10deg,#1b1f58 0,#2b49c9 6%,#7fd3ff 9.5%,"
            "#e9f6ff 11%,#a78bfa 13.5%,#3a2f97 19%,#171a4c 27%,#1a2468 36%,#2c6be0 43%,#8ee6ff 47%,#f3f0ff 49%,"
            "#c08bfa 52%,#4b2f9b 58%,#181b50 66%,#161a4d 76%,#2d3fae 84%,#6aa8ff 88%,#c9c4ff 90%,#5a3fb0 94%,"
            "#1b1f58 100%);opacity:.86",
            "",
        )
        + at(
            "inset:0;border-radius:50%;background:repeating-radial-gradient(circle,rgba(255,255,255,.045) 0 1px,"
            "rgba(0,0,0,.05) 2px 4px)",
            "",
        )
        + at(
            "inset:0;border-radius:50%;background:radial-gradient(circle,rgba(12,14,46,0) 19%,"
            "rgba(12,14,46,.55) 20%,rgba(12,14,46,0) 24%,rgba(12,14,46,0) 93%,rgba(255,255,255,.35) 97.6%,"
            "rgba(90,110,190,.4) 100%)",
            "",
        )
        + HUB
        + "</div>"
    )


def card(words: dict[str, str]) -> str:
    """The picture that a link to the site shows where it is shared, 1200 x 630."""
    logo = (IMAGES / "all" / "icon-touch.png").as_uri()

    def thing(content: str, side: int, left: int, top: int, size: float, turn: int) -> str:
        return at(
            f"left:{left}px;top:{top}px;width:{side}px;height:{side}px;"
            f"transform:scale({size}) rotate({turn}deg);transform-origin:0 0",
            content,
        )

    return (
        '<div style="position:absolute;inset:0;overflow:hidden;background:linear-gradient(180deg,#8fc0ff 0,'
        '#4f9bfa 5px,#2f86f5 12px,#1463e0 13px)">'
        + thing(disc("movie", words), 1200, 560, 420, 0.32, -16)
        + at(
            "left:700px;top:-8px;width:900px;height:1000px;transform:scale(.62);transform-origin:0 0",
            case("movie", words),
        )
        + at(
            "left:56px;top:54px;color:#fff;display:flex;align-items:center;gap:14px;font:800 34px 'Sofia Sans'",
            f'<img src="{logo}" width="56" height="56" alt=""><span>BDStyler</span>',
        )
        + at(
            "left:54px;top:152px;color:#fff;font:900 132px/.84 'Sofia Sans Extra Condensed';"
            "text-transform:uppercase",
            words["card"],
            600,
        )
        + at("left:58px;bottom:48px;color:#fff;font:500 27px 'Sofia Sans'", words["card_text"], 520)
        + "</div>"
    )


# ------------------------------------------------------------------ the photographs
def browser() -> str:
    for name in BROWSERS:
        found = name if Path(name).is_file() else shutil.which(name)
        if found:
            return found
    raise SystemExit("Chrome was not found: give its path with --browser")


def photograph(
    chrome: str,
    objects: list[str],
    width: int,
    height: int,
    columns: int,
    scale: float,
    folder: Path,
) -> Path:
    """One transparent picture with all the objects, on a grid."""
    cells = "".join(
        f'<div style="position:absolute;left:{index % columns * width}px;top:{index // columns * height}px;'
        f'width:{width}px;height:{height}px;overflow:hidden">{content}</div>'
        for index, content in enumerate(objects)
    )
    page = folder / "page.html"
    page.write_text(
        f'<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="{html.escape(FONTS)}">'
        f"<style>body{{margin:0;background:transparent}}</style>{cells}{FIT}",
        encoding="utf-8",
    )
    rows = -(-len(objects) // columns)
    shot = folder / "shot.png"
    shot.unlink(missing_ok=True)
    subprocess.run(
        [
            chrome,
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            "--no-first-run",
            f"--user-data-dir={folder / 'profile'}",
            "--allow-file-access-from-files",
            "--default-background-color=00000000",
            f"--force-device-scale-factor={scale}",
            f"--window-size={width * columns},{height * rows}",
            "--virtual-time-budget=15000",
            f"--screenshot={shot}",
            page.as_uri(),
        ],
        check=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=180,
    )
    return shot


def touch_icon(out: Path) -> None:
    """The icon of an iPhone or an iPad: opaque, since they put black behind what is not, and with a
    margin, since they round its corners."""
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QColor, QImage, QPainter

    icon = QImage(180, 180, QImage.Format.Format_RGB32)
    icon.fill(QColor("#e6f0ff"))
    painter = QPainter(icon)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    painter.drawImage(QRectF(22, 22, 136, 136), QImage(str(out / "icon-touch.png")))
    painter.end()
    icon.save(str(out / "icon-apple.png"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--languages", nargs="+", choices=LANGUAGES, default=list(LANGUAGES))
    parser.add_argument("--browser", help="the path of Chrome")
    arguments = parser.parse_args()
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QRect, Qt
    from PySide6.QtGui import QGuiApplication, QImage, QImageWriter

    application = QGuiApplication([])
    chrome = arguments.browser or browser()

    def cut(
        shot: Path,
        names: list[tuple[str, ...]],
        columns: int,
        sizes: list[tuple[int, ...]],
        out: Path,
    ) -> None:
        """Cuts the picture of the grid; each object may be written in several widths."""
        picture = QImage(str(shot))
        rows = -(-len(names) // columns)
        width, height = picture.width() // columns, picture.height() // rows
        out.mkdir(parents=True, exist_ok=True)
        for index, (files, widths) in enumerate(zip(names, sizes, strict=True)):
            area = QRect(index % columns * width, index // columns * height, width, height)
            piece = picture.copy(area)
            for name, wanted in zip(files, widths, strict=True):
                image = piece.scaledToWidth(wanted, Qt.TransformationMode.SmoothTransformation)
                path = out / f"{name}.webp"
                writer = QImageWriter(str(path))
                writer.setQuality(82)
                if not writer.write(image):
                    raise SystemExit(f"{path}: {writer.errorString()}")
                print(
                    f"{path.relative_to(IMAGES).as_posix():34} {image.width()}x{image.height()} {path.stat().st_size // 1024} KB"
                )

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        shot = photograph(chrome, [recorded_disc()], 1200, 1200, 1, 1, folder)
        cut(shot, [("disc-data",)], 1, [(1200,)], IMAGES / "all")
        # The part of the sunset that stands behind the three states of a button.
        sunset = folder / "sunset.png"
        QImage(str(ART / "sunset.webp")).copy(QRect(769, 542, 718, 464)).save(str(sunset))
        cut(sunset, [("screen",)], 1, [(560,)], IMAGES / "all")
        touch_icon(IMAGES / "all")
        for language in arguments.languages:
            words = WORDS[language]
            out = IMAGES / language
            shot = photograph(chrome, [case("movie", words)], 900, 1000, 1, 1.5, folder)
            cut(shot, [("case-movie-large", "case-movie")], 1, [(1200, 500)], out)
            others = [name for name in WORKS if name != "movie"]
            shot = photograph(
                chrome, [case(name, words) for name in others], 900, 1000, 4, 1, folder
            )
            large = {"wedding", "concert", "memories"}
            files = [
                (f"case-{name}", f"case-{name}-large") if name in large else (f"case-{name}",)
                for name in others
            ]
            widths = [(500, 780) if name in large else (500,) for name in others]
            cut(shot, files, 4, widths, out)
            shot = photograph(
                chrome, [disc("movie", words), disc("memories", words)], 1200, 1200, 2, 1, folder
            )
            cut(shot, [("disc-summer",), ("disc-memories",)], 2, [(960,), (1000,)], out)
            spines = [spine(work, words[f"{name}_spine"]) for name, work in WORKS.items()]
            shot = photograph(chrome, spines, DEPTH, CASE_HEIGHT, len(spines), 2, folder)
            cut(
                shot,
                [(f"spine-{name}",) for name in WORKS],
                len(spines),
                [(100,)] * len(spines),
                out,
            )
            shot = photograph(chrome, [card(words)], 1200, 630, 1, 1, folder)
            image = QImage(str(shot)).convertToFormat(QImage.Format.Format_RGB32)
            image.save(str(out / "card.jpg"), quality=86)
            print(
                f"{language}/card.jpg {image.width()}x{image.height()} {(out / 'card.jpg').stat().st_size // 1024} KB"
            )
    del application
    return 0


if __name__ == "__main__":
    sys.exit(main())
