"""Spike: does the produced disc do what the BDStyler project asked for? (plan.json  vs  disc read by bdparse)

    python -I check_semantics.py <plan.json> <disc_root>

Checks (each one is a named assertion):
* index structure: movie titles then interactive menu titles; First Playback and Top Menu;
* end of each title (return to the requested menu);
* each menu: PlayList -> clip that carries an IG stream, held picture (infinite still);
* each button: destination (title / menu / chapter / audio setting), neighbors, position, size of the objects,
  default button;
* chapters: number of marks; EP table of the CLPI == keyframes really present in the .m2ts;
* identical BACKUP copies.
Output: list of the checks and return code 0 if all pass.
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
    }  # menu id -> BD title number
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
        f"index: {len(titles)} titles = {n_titles} movies + {len(plan['menus'])} menus",
    )
    for n in range(1, n_titles + 1):
        check(
            titles[n - 1]["playback"] == "movie",
            f"title {n} ({plan['titles'][n - 1]['name']}): 'movie' playback",
        )
    for menu in plan["menus"]:
        check(
            titles[menu_title[menu["id"]] - 1]["playback"] == "interactive",
            f"title {menu_title[menu['id']]} (menu {menu['name']}): 'interactive'",
        )
    first = jump_title(asm_of(index["first_playback"]["movie_object"]))
    check(
        first == expected_title(plan["first_play"]),
        f"First Playback -> title {first} (expected {expected_title(plan['first_play'])})",
    )
    top = jump_title(asm_of(index["top_menu"]["movie_object"]))
    check(
        top == expected_title(plan["title_key"]),
        f"Top Menu -> title {top} (expected {expected_title(plan['title_key'])})",
    )

    # --- 2) titles: PlayList played and end action
    playlist_of_title: dict[int, int] = {}
    for n in range(1, len(titles) + 1):
        obj = titles[n - 1]["movie_object"]
        pl = play_pl(asm_of(obj))
        playlist_of_title[n] = pl
        check(pl is not None, f"title {n}: object {obj} plays a PlayList ({pl})")
    for n, t in enumerate(plan["titles"], 1):
        end = jump_title(asm_of(titles[n - 1]["movie_object"]))
        check(
            end == expected_title(t["end"]),
            f"title {n}: end -> title {end} (expected {expected_title(t['end'])})",
        )
        mpls = disc["playlists"][f"{playlist_of_title[n]:05d}"]
        check(
            len(mpls["marks"]) == len(t["chapters"]),
            f"title {n}: {len(mpls['marks'])} chapter marks (expected {len(t['chapters'])})",
        )
        check(
            len(mpls["items"][0]["streams"]) == 1 + len(t["audio"]),
            f"title {n}: {len(t['audio'])} audio track(s) declared in the MPLS",
        )

    # --- 3) menus and buttons
    for menu in plan["menus"]:
        n = menu_title[menu["id"]]
        pl = playlist_of_title[n]
        mpls = disc["playlists"][f"{pl:05d}"]
        clip = mpls["items"][0]["clip"]
        stream = disc["streams"][clip]
        check(
            mpls["items"][0]["still_mode"] == 2,
            f"menu {menu['name']}: picture held forever (still_mode=2)",
        )
        check(
            stream.get("ig_pid") == "0x1400" and "ig" in stream,
            f"menu {menu['name']}: clip {clip} carries an IG stream",
        )
        ics = stream["ig"]["ics"]
        page = ics["pages"][0]
        buttons = [b for bog in page["bogs"] for b in bog["buttons"]]
        check(
            len(buttons) == len(menu["buttons"]),
            f"menu {menu['name']}: {len(buttons)} buttons (expected {len(menu['buttons'])})",
        )
        check(
            ics["width"] == 1920 and ics["height"] == 1080,
            f"menu {menu['name']} : plan graphique {ics['width']}x{ics['height']}",
        )
        ids = [b["id"] for b in menu["buttons"]]
        default_idx = ids.index(menu["default"]) if menu["default"] in ids else 0
        check(
            page["default_selected"] == default_idx,
            f"menu {menu['name']}: default button {page['default_selected']} (expected {default_idx})",
        )
        for k, (pb, db) in enumerate(zip(menu["buttons"], buttons, strict=True)):
            tag = f"menu {menu['name']} / '{pb['label']}'"
            check(
                (db["x"], db["y"]) == (pb["x"], pb["y"]), f"{tag} : position {(db['x'], db['y'])}"
            )
            for state, slot in (("normal", 0), ("selected", 1), ("activated", 2)):
                obj = stream["ig"]["objects"][3 * k + slot]
                check(
                    (obj["w"], obj["h"]) == (pb["w"], pb["h"]) and obj["rle"]["ok"],
                    f"{tag}: object {state} {obj['w']}x{obj['h']} decodable",
                )
            expected_nav = {d: ids.index(pb["nav"][d]) for d in ("up", "down", "left", "right")}
            check(db["neighbors"] == expected_nav, f"{tag} : voisins {db['neighbors']}")
            # destination: the button's commands are replayed statically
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
            check(audio == want_audio, f"{tag}: audio setting {audio} (expected {want_audio})")
            if kind == "chapter":
                title, chap = (int(x) for x in rest.split(":"))
                if chap == 1:
                    check(jump == title, f"{tag}: chapter 1 -> start of title {title}")
                else:
                    check(
                        chapter == (playlist_of_title[title], chap),
                        f"{tag}: chapter {chap} of title {title} -> PLAY_PL_PM {chapter}",
                    )
            elif kind in ("title", "menu"):
                check(
                    jump == expected_title(action),
                    f"{tag}: jump to title {jump} (expected {expected_title(action)})",
                )
            else:
                check(jump is None and chapter is None, f"{tag}: stays in the menu")

    # --- 4) clips: EP table == real keyframes
    for name, clpi in disc["clips"].items():
        stream = disc["streams"][name]
        ep = clpi["ep_map"][0]
        found = sorted((spn, (pts >> 9) & 0x7FF) for pts, spn in stream["keyframes"])
        listed = sorted((v & 0x1FFFF, (v >> 17) & 0x7FF) for v in ep["fine"])
        # SPNs > 2^17 are folded by the "coarse" table; the 17 low bits and the fine PTS are compared
        found_low = sorted((spn & 0x1FFFF, pts_fine) for spn, pts_fine in found)
        check(
            found_low == listed,
            f"clip {name}: EP table ({len(listed)} entries) == real keyframes ({len(found_low)})",
        )
        check(
            clpi["clip_info"]["source_packets"] == stream["source_packets"],
            f"clip {name}: {stream['source_packets']} source packets declared in the CLPI",
        )
        check(
            stream["sync_errors"] == 0 and stream["aligned"],
            f"clip {name}: stream aligned on 192 bytes, without loss of sync",
        )
        check(
            stream["pat_crc_ok"] and stream["pmt"]["crc_ok"],
            f"clip {name}: valid CRCs of the PAT and the PMT",
        )
    # --- 5) backup copies
    bdmv = root / "BDMV"
    for sub, pattern in (("PLAYLIST", "*.mpls"), ("CLIPINF", "*.clpi")):
        same = all(
            (bdmv / "BACKUP" / sub / p.name).read_bytes() == p.read_bytes()
            for p in (bdmv / sub).glob(pattern)
        )
        check(same, f"BACKUP/{sub} identical to {sub}")
    check(
        all(disc["backup_identical"].values()), "BACKUP/index.bdmv and MovieObject.bdmv identical"
    )

    passed = sum(ok for ok, _ in results)
    for ok, text in results:
        if not ok or "--all" in sys.argv:
            print(("  ✓ " if ok else "  ✗ ") + text)
    print(f"{passed} checks passed out of {len(results)}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
