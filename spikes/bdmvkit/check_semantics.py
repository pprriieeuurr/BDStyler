"""Spike : le disque produit fait-il ce que le projet BDStyler a demandé ? (plan.json  vs  disque lu par bdparse)

    python -I check_semantics.py <plan.json> <racine_du_disque>

Contrôles (chacun est une assertion nommée) :
* structure d'index : titres films puis titres-menus interactifs ; First Playback et Top Menu ;
* fin de chaque titre (retour au menu demandé) ;
* chaque menu : PlayList -> clip qui porte un flux IG, image tenue (still infini) ;
* chaque bouton : destination (titre / menu / chapitre / réglage audio), voisins, position, taille des objets,
  bouton par défaut ;
* chapitres : nombre de marques ; table EP du CLPI == images clés réellement présentes dans le .m2ts ;
* copies BACKUP identiques.
Sortie : liste des vérifications et code retour 0 si tout passe.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import bdparse


def main(plan_path: Path, root: Path) -> int:
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    disc = bdparse.read_disc(root)
    index, objects = disc["index"], disc["mobj"]["objects"]
    n_titles = len(plan["titles"])
    menu_title = {
        m["id"]: n_titles + i for i, m in enumerate(plan["menus"], 1)
    }  # id de menu -> n° de titre BD
    results: list[tuple[bool, str]] = []

    def check(ok: bool, text: str) -> None:
        results.append((bool(ok), text))

    def asm_of(obj: int) -> list[str]:
        return objects[obj]["asm"]

    def jump_title(commands: list[str]) -> int | None:
        for line in commands:
            m = re.match(r"JUMP_TITLE #(\d+)", line)
            if m:
                return int(m.group(1))
        return None

    def play_pl(commands: list[str]) -> int | None:
        for line in commands:
            m = re.match(r"PLAY_PL #(\d+)", line)
            if m:
                return int(m.group(1))
        return None

    def expected_title(action: str | None) -> int | None:
        if action is None:
            return None
        kind, _, rest = action.partition(":")
        if kind == "title":
            return int(rest)
        if kind == "menu":
            return menu_title[rest.split(":")[0]]
        if kind == "chapter":
            title, chapter = rest.split(":")
            return int(title) if int(chapter) == 1 else None
        return None

    # --- 1) index
    titles = index["titles"]
    check(
        len(titles) == n_titles + len(plan["menus"]),
        f"index : {len(titles)} titres = {n_titles} films + {len(plan['menus'])} menus",
    )
    for n in range(1, n_titles + 1):
        check(
            titles[n - 1]["playback"] == "movie",
            f"titre {n} ({plan['titles'][n - 1]['name']}) : lecture « film »",
        )
    for menu in plan["menus"]:
        check(
            titles[menu_title[menu["id"]] - 1]["playback"] == "interactive",
            f"titre {menu_title[menu['id']]} (menu {menu['name']}) : « interactif »",
        )
    first = jump_title(asm_of(index["first_playback"]["movie_object"]))
    check(
        first == expected_title(plan["first_play"]),
        f"First Playback -> titre {first} (attendu {expected_title(plan['first_play'])})",
    )
    top = jump_title(asm_of(index["top_menu"]["movie_object"]))
    check(
        top == expected_title(plan["title_key"]),
        f"Top Menu -> titre {top} (attendu {expected_title(plan['title_key'])})",
    )

    # --- 2) titres : PlayList jouée et action de fin
    playlist_of_title: dict[int, int] = {}
    for n in range(1, len(titles) + 1):
        obj = titles[n - 1]["movie_object"]
        pl = play_pl(asm_of(obj))
        playlist_of_title[n] = pl
        check(pl is not None, f"titre {n} : l'objet {obj} joue une PlayList ({pl})")
    for n, t in enumerate(plan["titles"], 1):
        end = jump_title(asm_of(titles[n - 1]["movie_object"]))
        check(
            end == expected_title(t["end"]),
            f"titre {n} : fin -> titre {end} (attendu {expected_title(t['end'])})",
        )
        mpls = disc["playlists"][f"{playlist_of_title[n]:05d}"]
        check(
            len(mpls["marks"]) == len(t["chapters"]),
            f"titre {n} : {len(mpls['marks'])} marques de chapitre (attendu {len(t['chapters'])})",
        )
        check(
            len(mpls["items"][0]["streams"]) == 1 + len(t["audio"]),
            f"titre {n} : {len(t['audio'])} piste(s) audio déclarée(s) dans le MPLS",
        )

    # --- 3) menus et boutons
    for menu in plan["menus"]:
        n = menu_title[menu["id"]]
        pl = playlist_of_title[n]
        mpls = disc["playlists"][f"{pl:05d}"]
        clip = mpls["items"][0]["clip"]
        stream = disc["streams"][clip]
        check(
            mpls["items"][0]["still_mode"] == 2,
            f"menu {menu['name']} : image tenue à l'infini (still_mode=2)",
        )
        check(
            stream.get("ig_pid") == "0x1400" and "ig" in stream,
            f"menu {menu['name']} : le clip {clip} porte un flux IG",
        )
        ics = stream["ig"]["ics"]
        page = ics["pages"][0]
        buttons = [b for bog in page["bogs"] for b in bog["buttons"]]
        check(
            len(buttons) == len(menu["buttons"]),
            f"menu {menu['name']} : {len(buttons)} boutons (attendu {len(menu['buttons'])})",
        )
        check(
            ics["width"] == 1920 and ics["height"] == 1080,
            f"menu {menu['name']} : plan graphique {ics['width']}x{ics['height']}",
        )
        ids = [b["id"] for b in menu["buttons"]]
        default_idx = ids.index(menu["default"]) if menu["default"] in ids else 0
        check(
            page["default_selected"] == default_idx,
            f"menu {menu['name']} : bouton par défaut {page['default_selected']} (attendu {default_idx})",
        )
        for k, (pb, db) in enumerate(zip(menu["buttons"], buttons, strict=True)):
            tag = f"menu {menu['name']} / « {pb['label']} »"
            check(
                (db["x"], db["y"]) == (pb["x"], pb["y"]), f"{tag} : position {(db['x'], db['y'])}"
            )
            for state, slot in (("normal", 0), ("selected", 1), ("activated", 2)):
                obj = stream["ig"]["objects"][3 * k + slot]
                check(
                    (obj["w"], obj["h"]) == (pb["w"], pb["h"]) and obj["rle"]["ok"],
                    f"{tag} : objet {state} {obj['w']}x{obj['h']} décodable",
                )
            expected_nav = {d: ids.index(pb["nav"][d]) for d in ("up", "down", "left", "right")}
            check(db["neighbors"] == expected_nav, f"{tag} : voisins {db['neighbors']}")
            # destination : on rejoue statiquement les commandes du bouton
            audio = None
            jump = None
            chapter = None
            for line in db["asm"]:
                m = re.search(r"SET_STREAM audio=(\d+)", line)
                if m:
                    audio = int(m.group(1))
                m = re.match(r"JUMP_TITLE #(\d+)", line)
                if m:
                    jump = int(m.group(1))
                m = re.match(r"JUMP_OBJECT #(\d+)", line)
                if m:
                    target = asm_of(int(m.group(1)))
                    for tl in target:
                        mm = re.match(r"PLAY_PL_PM #(\d+), #(\d+)", tl)
                        if mm:
                            chapter = (int(mm.group(1)), int(mm.group(2)) + 1)
            action = pb["action"] or ""
            kind, _, rest = action.partition(":")
            want_audio = (
                pb["audio"] if pb["audio"] is not None else (int(rest) if kind == "audio" else None)
            )
            check(audio == want_audio, f"{tag} : réglage audio {audio} (attendu {want_audio})")
            if kind == "chapter":
                title, chap = (int(x) for x in rest.split(":"))
                if chap == 1:
                    check(jump == title, f"{tag} : chapitre 1 -> début du titre {title}")
                else:
                    check(
                        chapter == (playlist_of_title[title], chap),
                        f"{tag} : chapitre {chap} du titre {title} -> PLAY_PL_PM {chapter}",
                    )
            elif kind in ("title", "menu"):
                check(
                    jump == expected_title(action),
                    f"{tag} : saut vers le titre {jump} (attendu {expected_title(action)})",
                )
            else:
                check(jump is None and chapter is None, f"{tag} : reste dans le menu")

    # --- 4) clips : table EP == images clés réelles
    for name, clpi in disc["clips"].items():
        stream = disc["streams"][name]
        ep = clpi["ep_map"][0]
        found = sorted((spn, (pts >> 9) & 0x7FF) for pts, spn in stream["keyframes"])
        listed = sorted((v & 0x1FFFF, (v >> 17) & 0x7FF) for v in ep["fine"])
        # les SPN > 2^17 sont repliés par la table « coarse » ; on compare les 17 bits bas et le PTS fin
        found_low = sorted((spn & 0x1FFFF, pts_fine) for spn, pts_fine in found)
        check(
            found_low == listed,
            f"clip {name} : table EP ({len(listed)} entrées) == images clés réelles ({len(found_low)})",
        )
        check(
            clpi["clip_info"]["source_packets"] == stream["source_packets"],
            f"clip {name} : {stream['source_packets']} paquets source déclarés dans le CLPI",
        )
        check(
            stream["sync_errors"] == 0 and stream["aligned"],
            f"clip {name} : flux aligné sur 192 octets, sans perte de synchronisation",
        )
        check(
            stream["pat_crc_ok"] and stream["pmt"]["crc_ok"],
            f"clip {name} : CRC de la PAT et de la PMT valides",
        )
    # --- 5) copies de secours
    bdmv = root / "BDMV"
    for sub, pattern in (("PLAYLIST", "*.mpls"), ("CLIPINF", "*.clpi")):
        same = all(
            (bdmv / "BACKUP" / sub / p.name).read_bytes() == p.read_bytes()
            for p in (bdmv / sub).glob(pattern)
        )
        check(same, f"BACKUP/{sub} identique à {sub}")
    check(
        all(disc["backup_identical"].values()), "BACKUP/index.bdmv et MovieObject.bdmv identiques"
    )

    passed = sum(ok for ok, _ in results)
    for ok, text in results:
        if not ok or "--all" in sys.argv:
            print(("  ✓ " if ok else "  ✗ ") + text)
    print(f"{passed} vérifications réussies sur {len(results)}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
