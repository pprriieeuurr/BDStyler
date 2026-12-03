"""Spike : fabrique deux petites vidéos sources de test avec ffmpeg (aucune dépendance Python).

    python make_source_media.py <dossier_de_sortie>

* ``feature_src.mkv`` : 200 s (défaut), 1920×1080 à 24000/1001 i/s, mire ``testsrc2``, 2 pistes audio (440 / 880 Hz).
* ``bonus_src.mkv``   : 185 s (défaut), même format, 2 pistes audio (330 / 660 Hz).

    python make_source_media.py <dossier> [secondes_film] [secondes_bonus]

Les sons sont des sinusoïdes de fréquences différentes : à l'écoute, on sait quelle piste est active.
"""

import shutil
import subprocess
import sys
from pathlib import Path


def make(out: Path, seconds: int, tones: tuple[int, int]) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SystemExit("ffmpeg introuvable dans le PATH")
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-nostdin",
        "-v",
        "error",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"testsrc2=size=1920x1080:rate=24000/1001:duration={seconds}",
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency={tones[0]}:sample_rate=48000:duration={seconds}",
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency={tones[1]}:sample_rate=48000:duration={seconds}",
        "-map",
        "0:v",
        "-map",
        "1:a",
        "-map",
        "2:a",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "96k",
        "-ac",
        "2",
        str(out),
    ]
    subprocess.run(cmd, check=True)
    print(f"{out}  ({out.stat().st_size:,} octets)")


if __name__ == "__main__":
    # Durées par défaut ≥ 180 s : libbluray (vue par ffmpeg) ne liste comme « utilisables » que les
    # PlayLists d'au moins 3 minutes — des clips plus courts rendraient l'oracle muet (voir le rapport).
    target = Path(sys.argv[1])
    feature_s = int(sys.argv[2]) if len(sys.argv) > 2 else 200
    bonus_s = int(sys.argv[3]) if len(sys.argv) > 3 else 185
    target.mkdir(parents=True, exist_ok=True)
    make(target / "feature_src.mkv", feature_s, (440, 880))
    make(target / "bonus_src.mkv", bonus_s, (330, 660))
