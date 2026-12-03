# Spike `bdmvkit` + `udfkit`

Expérience jetable du 2026-12-02 : fabriquer un disque Blu-ray interactif à partir d'un projet BDStyler avec
[`bdmvkit`](https://github.com/kajisho5/bdmvkit) (dossier `BDMV/`) et
[`udfkit`](https://github.com/kajisho5/udfkit) (image ISO UDF 2.50), puis le faire relire par des juges
indépendants.

**Résultats, mesures et décisions : [docs/SPIKE_BDMVKIT.md](../../docs/SPIKE_BDMVKIT.md).**

Ces scripts **ne font pas partie du paquet `bdstyler`** : ils ne sont ni installés ni exécutés par `pytest`.
Ils sont seulement contrôlés par `ruff` (règles `E501` et `RUF059` assouplies pour `spikes/**`).

## Trois environnements, trois rôles

| Environnement | Contient | Scripts qui s'y exécutent |
| --- | --- | --- |
| **venv du projet** (`.venv`) | PySide6 + `bdstyler` | `make_plan.py` (rasterisation Qt des menus) |
| **venv isolé du spike** | **uniquement** `bdmvkit` + `udfkit` (+ pip), voir [`requirements-spike.txt`](requirements-spike.txt) | `build_disc.py`, `measure_inproc.py`, `python -m udfkit …` |
| **n'importe quel Python ≥ 3.11** (`python -I`) | rien (bibliothèque standard) | `bdparse.py`, `check_semantics.py`, `udfcheck.py`, `fix_ats.py`, `big_file_test.py` |

`ffmpeg` (avec `libx264`) et `ffprobe` doivent être dans le `PATH` ; `ig_reconstruct.py` et
`make_source_media.py` s'en servent aussi. La build utilisée ici (9.0.2, gyan.dev « full ») inclut
`libbluray`, ce qui permet d'ouvrir le disque produit avec `ffprobe bluray:<dossier ou .iso>`.

## Les scripts

| Script | Rôle | Dépend de |
| --- | --- | --- |
| `make_source_media.py` | fabrique deux sources vidéo de test (1080p 23,976 i/s, deux pistes audio) | ffmpeg |
| `make_plan.py` | **moitié « BDStyler »** : projet → rasterisation Qt → `plan.json` + PNG (fond, 3 états par bouton) | venv du projet |
| `build_disc.py` | **moitié « bibliothèques »** : `plan.json` → `BDMV/` (bdmvkit) → ISO (udfkit) | venv isolé, ffmpeg |
| `fix_ats.py` | réécrit les ATS d'un `.m2ts` à partir de ses PCR (voir le rapport) | stdlib |
| `bdparse.py` | **juge n° 1** : second lecteur de `index.bdmv`, `MovieObject.bdmv`, MPLS, CLPI, M2TS, IG | stdlib |
| `check_semantics.py` | **juge n° 2** : le disque relu fait-il ce que le plan demande ? (109 contrôles) | stdlib + `bdparse.py` |
| `udfcheck.py` | **juge n° 3** : analyse indépendante des structures UDF d'une image | stdlib |
| `ig_reconstruct.py` | **juge n° 4** : décode les boutons du flux IG et les compare aux PNG sources | stdlib + ffmpeg |
| `big_file_test.py` | `udfkit` face aux fichiers de plus de 2 Gio / 4 Gio (Windows) | venv isolé (`build`) |
| `measure_inproc.py` | pic de mémoire d'`udfkit`, mesuré **dans** le processus (Windows) | venv isolé |
| `validate_pipeline.py` | **chaîne du paquet** (`compile_project` → `BdmvkitWriter` → `UdfkitBackend`) relue par `check_semantics`, `udfcheck` et libbluray | venv du projet avec `.[dev,disc]` |

Depuis l'intégration dans le paquet (`src/bdstyler/bdmv/`, `src/bdstyler/encoders/iso.py`), `make_plan.py`,
`build_disc.py` et `fix_ats.py` sont des **traces du spike d'origine** : le code de production est ailleurs.
Pour revalider après un changement (nouvelle version de `bdmvkit`, modification de l'écrivain…), lancer
`validate_pipeline.py`.

## Reproduire le disque d'essai

PowerShell, depuis la racine du dépôt ; `<tmp>` est un dossier de travail vide hors du dépôt.

```powershell
# 0. Médias de test (au moins 180 s : libbluray ne liste pas les PlayLists plus courtes)
python -I spikes\bdmvkit\make_source_media.py <tmp>\media 200 185

# 1. Plan neutre (venv du projet) : projet d'exemple -> plan.json + PNG
.venv\Scripts\python spikes\bdmvkit\make_plan.py --media <tmp>\media --out <tmp>\plan

# 2. Venv isolé, avec les deux seuls paquets épinglés
python -m venv <tmp>\venv
<tmp>\venv\Scripts\python -m pip install --require-hashes --no-deps -r spikes\bdmvkit\requirements-spike.txt

# 3. Dossier BDMV (--fast : encodage rapide, NON conforme BD ; ne jamais l'utiliser pour un vrai disque)
<tmp>\venv\Scripts\python -I spikes\bdmvkit\build_disc.py <tmp>\plan\plan.json <tmp>\disc --fast --no-iso

# 4. Correction des ATS de chaque clip
foreach ($f in Get-ChildItem <tmp>\disc\BDMV\STREAM\*.m2ts) { python -I spikes\bdmvkit\fix_ats.py $f.FullName }

# 5. Image ISO (la CLI écrit aussi le manifeste SHA-256 que `udfkit verify` exige)
<tmp>\venv\Scripts\python -I -m udfkit bluray <tmp>\disc <tmp>\disc.iso --label BDSTYLER_SPIKE
<tmp>\venv\Scripts\python -I -m udfkit verify <tmp>\disc.iso
```

La même chose avec **le code du paquet** (une commande, venv du projet ; `--draft` = encodage rapide non
conforme, retirer l'option pour un vrai H.264 High @ 4.1) :

```powershell
.venv\Scripts\python spikes\bdmvkit\validate_pipeline.py --media <tmp>\media --out <tmp>\paquet --draft --analyze
```

`--analyze` passe d'abord les sources par l'analyse ffprobe, comme l'import de l'interface (rapport de
conformité affiché, AC-3 conforme copié).

Puis les juges, un par un :

```powershell
python -I spikes\bdmvkit\bdparse.py <tmp>\disc                                   # rapport détaillé
python -I spikes\bdmvkit\check_semantics.py <tmp>\plan\plan.json <tmp>\disc      # 109 vérifications
python -I spikes\bdmvkit\udfcheck.py <tmp>\disc.iso                              # structures UDF
python -I spikes\bdmvkit\ig_reconstruct.py <tmp>\disc\BDMV\STREAM\00003.m2ts <tmp>\plan\plan.json 0 <tmp>\ig.png
ffprobe -hide_banner "bluray:<tmp>\disc"                                         # libbluray : dossier
ffprobe -hide_banner -playlist 3 "bluray:<tmp>\disc.iso"                         # libbluray : ISO, menu principal
```

Les chemins contenant des espaces doivent être entre guillemets. Le disque d'essai complet (médias, clips,
BDMV et ISO de 605 Mo) pèse ≈ 2,5 Go : à effacer après usage.
