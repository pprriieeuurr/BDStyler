# Spike `bdmvkit` + `udfkit` : rapport

> Réalisé le 2026-12-02 · Windows 11 ARM64 · Python 3.15 (ARM64) · ffmpeg 9.0.2 « full » (gyan.dev, avec
> `libx264` et `libbluray`).
> Question posée : *peut-on fabriquer un vrai disque Blu-ray interactif (dossier `BDMV/` + ISO UDF 2.50) à
> partir d'un projet BDStyler avec ces deux bibliothèques, et que reste-t-il à prouver ?*
> Niveaux de preuve **A à D** : voir [BLURAY_MENUS.md](BLURAY_MENUS.md) §1 — **D = exécuté et mesuré ici**.
> Scripts et mode d'emploi : [`spikes/bdmvkit/`](../spikes/bdmvkit/README.md).

## 1. Verdict

**Option D confirmée** : interface `BdmvWriter` + premier adaptateur `bdmvkit`, `udfkit` pour l'ISO.

* ✅ Un projet BDStyler (2 titres, 2 menus, 9 boutons) est devenu un dossier `BDMV/` complet, puis une ISO de
  605 Mo, en une quarantaine de secondes de calcul.
* ✅ libbluray 1.5.1 ouvre le dossier **et** l'ISO ; un second lecteur, écrit d'après la documentation, valide
  109 contrôles ; Windows monte l'ISO et chaque fichier a le même SHA-256 que la source.
* ❌ **Aucune platine et aucun lecteur de menus** n'ont lu ce disque : la navigation n'est vérifiée que
  *statiquement*. **Aucune affirmation de compatibilité matérielle n'est faite.**

**Trois conditions avant toute promesse de compatibilité :**

1. **ATS** — ffmpeg écrit des horodatages d'arrivée sans rapport avec le temps. Un correctif en Python pur est
   écrit et validé ([`fix_ats.py`](../spikes/bdmvkit/fix_ats.py)) ; reste à l'intégrer et à l'éprouver sur platine.
2. **DTS du flux IG** — les PES du menu n'ont qu'un PTS. **Non résolu** : il faudra écrire nous-mêmes ces PES.
3. **Lecture réelle** — au moins une platine de salon, et un lecteur qui exécute les menus HDMV.

## 2. Démontré / non démontré

| Affirmation | Statut | Preuve |
| --- | --- | --- |
| Un projet BDStyler se compile en dossier BDMV complet | ✅ **D** | `make_plan.py` → `build_disc.py` : 2 titres, 2 menus, 9 boutons, 4 clips, 4 PlayLists, 4 CLPI |
| libbluray 1.5.1 lit le dossier | ✅ **D** | `ffprobe bluray:<dossier>` : « 2 usable playlists » (`00001.mpls` 0:03:20, `00002.mpls` 0:03:05) |
| libbluray lit l'ISO (via libudfread) | ✅ **D** | `ffprobe bluray:<iso>` |
| Les fichiers de navigation respectent la structure du format | ✅ **D** | second lecteur `bdparse.py` : longueurs et tailles cohérentes, CRC PAT/PMT valides, 0 erreur de synchronisation, RLE exact |
| Le disque fait ce que le projet demande | ✅ **D** (statique) | `check_semantics.py` : **109 / 109** |
| Les images de boutons du flux IG sont fidèles aux PNG sources | ✅ **D** | `ig_reconstruct.py` : erreur maximale 8/255 par canal |
| L'ISO est de l'UDF 2.50 avec partition de métadonnées | ✅ **D** | `udfcheck.py` + `udfkit verify` |
| Windows relit l'ISO à l'identique, fichiers > 4 Gio compris | ✅ **D** | SHA-256 de chaque fichier |
| La navigation des menus fonctionne | ❓ **non prouvé** | aucun outil disponible n'exécute la machine virtuelle HDMV |
| Le disque se lit sur une platine | ❌ **non testé** | — |
| Les horodatages respectent le modèle de décodeur | ⚠️ **défauts constatés** | ATS faux (corrigeable), PES IG sans DTS (non résolu) |

## 3. Cadre et garde-fous

* **Autorisation** : l'installation de deux paquets PyPI récents dans un venv isolé a été proposée, puis acceptée
  (« Oui, lance le spike ») avant tout essai. Rien d'autre n'a été installé.
* **Isolation** : le venv du spike est **hors du dépôt** (dossier temporaire de la session) et ne contient que
  `bdmvkit 0.8.0`, `udfkit 0.2.1` et `pip`. Le venv du projet n'a reçu aucun de ces paquets ; la liste de
  dépendances de `pyproject.toml` est inchangée (seule une règle `ruff` pour `spikes/**` a été ajoutée).
* **Épinglage** : roues `py3-none-any` (pur Python, **aucune dépendance**), empreintes SHA-256 dans
  [`requirements-spike.txt`](../spikes/bdmvkit/requirements-spike.txt) (`pip install --require-hashes --no-deps`).
* **Audit minimal** — recherche de motifs dans les deux paquets installés, **pas une revue de sécurité** :
  seul `bdmvkit/encode.py` lance des processus (`ffmpeg`/`ffprobe`, listes d'arguments, jamais `shell=True`) ;
  aucune occurrence de `socket`, `urllib`, `http.client`, `requests`, `eval(`, `exec(`, `os.system`,
  `__import__`, `ctypes`, `pickle`, `marshal`, `base64`, `importlib`, `webbrowser` ; les seules suppressions de
  fichiers sont celle d'un fichier temporaire (`encode.py`) et celle de l'image partielle en cas d'échec
  (`udfkit`). Le code de `hdmv.py`, `nav.py` et `igs.py` avait en outre été lu directement (BLURAY_MENUS §1).
* **Médias** : sources synthétiques fabriquées par ffmpeg (`lavfi`) — aucun média tiers.
* **Nettoyage** : environ 21 Go de fichiers temporaires supprimés ; seuls les artefacts du §12 sont conservés.

## 4. Chaîne expérimentale

```
projet BDStyler (modèles)
   │  make_plan.py        venv du projet (PySide6 + bdstyler) : rasterisation Qt avec le MÊME code que l'éditeur
   ▼
plan.json + png/          ← frontière « plan neutre » : numéros de titres, actions résolues, 1 fond + 3 images / bouton
   │  build_disc.py       venv ISOLÉ (bdmvkit + udfkit) : encodage ffmpeg/x264, MPLS, CLPI, index, MovieObject, IG
   ▼
disque/BDMV  ──fix_ats.py──▶  disque corrigé  ──python -m udfkit bluray──▶  disque.iso (+ manifeste SHA-256)
   │
   └─ juges : bdparse · check_semantics · udfcheck · ig_reconstruct · ffprobe bluray: (libbluray)
              · montage Windows + SHA-256 · udfkit verify
```

La frontière « plan neutre » est le point d'architecture à retenir : la moitié BDStyler ne connaît pas
`bdmvkit`, la moitié bibliothèque ne connaît pas Qt. C'est exactement l'interface `BdmvWriter` prévue.

## 5. Résultats

### 5.1 Disque produit

| Élément | Taille | Contenu |
| --- | --- | --- |
| `STREAM/00001.m2ts` | 314 019 840 o | film, 200 s, H.264 1080p 23,976 i/s, 2 × AC-3 |
| `STREAM/00002.m2ts` | 290 310 144 o | bonus, 185 s |
| `STREAM/00003.m2ts` | 147 456 o | menu principal : image tenue de 1,001 s + flux IG |
| `STREAM/00004.m2ts` | 86 016 o | menu des chapitres |
| `PLAYLIST/0000{1..4}.mpls` | 214 / 186 / 170 / 170 o | une PlayList par clip |
| `CLIPINF/0000{1..4}.clpi` | 1 516 / 1 424 / 352 / 352 o | un CLPI par clip (EP_map) |
| `index.bdmv`, `MovieObject.bdmv` | 156 et 338 o | + copies dans `BACKUP/` |
| Dossiers vides | — | `AUXDATA`, `BDJO`, `JAR`, `META`, `CERTIFICATE/BACKUP` |
| **Image ISO** | **605 491 200 o** | 295 650 secteurs de 2 048 o, 24 fichiers, 15 dossiers |

### 5.2 Programme HDMV relu sur le disque

First Playback → objet 4, Top Menu → objet 5, quatre titres : 1 = film (objet 0), 2 = bonus (objet 1),
3 = menu principal (objet 2, interactif), 4 = menu des chapitres (objet 3, interactif). D'après `bdparse.py`,
aucun des neuf objets ne masque le bouton « Menu » ni la recherche de titre.

| Objet | Rôle | Commandes désassemblées |
| --- | --- | --- |
| 0 | titre 1, le film | `MOVE GPR[5],#0` · `PLAY_PL #1` · `JUMP_TITLE #3` |
| 1 | titre 2, le bonus | `MOVE GPR[5],#0` · `PLAY_PL #2` · `JUMP_TITLE #3` |
| 2 | titre 3, menu principal | `MOVE GPR[1],#3` · `PLAY_PL #3` |
| 3 | titre 4, menu des chapitres | `MOVE GPR[1],#4` · `PLAY_PL #4` |
| 4 | First Playback | `JUMP_TITLE #3` |
| 5 | Top Menu (touche « Menu ») | `JUMP_TITLE #3` |
| 6 – 8 | chapitres 1 à 3 du film | `MOVE GPR[5],#0` · `PLAY_PL_PM #1,#k` (k = 0, 1, 2) · `JUMP_TITLE #3` |

Registres utilisés par `bdmvkit` (code de `nav.py`) : GPR 1 = numéro du dernier menu affiché, GPR 2 = bouton à
sélectionner à l'ouverture d'un menu, GPR 4 = remplacement de l'action de fin de titre, GPR 5 = « le lien a
choisi les flux, le titre les garde ». Le retour au menu en fin de titre est donc un `JUMP_TITLE` qui suit le
`PLAY_PL` dans l'objet film : c'est **à vérifier à l'exécution** (BLURAY_MENUS §2, niveau C).

### 5.3 Juges

| Juge | Il vérifie | Indépendance | Résultat |
| --- | --- | --- | --- |
| libbluray 1.5.1 — `ffprobe bluray:<dossier>` | ouverture, PlayLists utilisables, flux du titre 1 | implémentation de référence | ✅ 2 PlayLists utilisables ; H.264 1920 × 1080, 23,976 i/s ; 2 × AC-3 |
| libbluray 1.5.1 — `ffprobe bluray:<iso>` | idem, via libudfread ; clip de menu (`-playlist 3`) | idem | ✅ clip de 1,001 s ; flux IG (PID `0x1400`, type `0x91`) reconnu mais non décodé par ffmpeg (normal) |
| `bdparse.py` | structure binaire de `index`, `MovieObject`, MPLS, CLPI, M2TS, IG | écrit d'après la documentation, sans réutiliser `bdmvkit` | ✅ longueurs et tailles cohérentes ; CRC PAT/PMT valides ; 0 erreur de synchronisation ; RLE exact |
| `check_semantics.py` | le disque fait-il ce que le plan demande (index, fins de titre, boutons, voisins, chapitres, EP_map = vraies images clés, copies `BACKUP`) | compare le plan JSON au disque relu par `bdparse` | ✅ **109 / 109** |
| `udfcheck.py` | structures UDF de l'image | analyseur indépendant | ✅ aucune anomalie ; UDF 2.50 + partition de métadonnées |
| montage Windows | lisibilité par un pilote UDF tiers | pilote Microsoft | ✅ SHA-256 identiques ; fichiers > 4 Gio exacts |
| `udfkit verify` | image ↔ manifeste | même auteur que l'écrivain | ✅ « 24 files match the manifest » |
| `ig_reconstruct.py` | boutons relus dans le flux IG ↔ PNG sources | décodeur RLE / YCrCb (BT.709) maison | ✅ erreur maximale 8/255 par canal |
| machine virtuelle HDMV | navigation réelle | — | ❌ aucun outil disponible |
| platine ; VLC | lecture réelle | — | ❌ non essayés |

Structures UDF relevées par `udfcheck.py` : séquence `BEA01` / `NSR03` / `TEA01` ; ancres (AVDP) aux secteurs
256 et 295 649 ; PVD, IUVD, PD, LVD, USD, TD aux étiquettes et CRC valides ; partition 0 en lecture seule à
partir du secteur 257 (295 392 secteurs) ; deux cartes de partition dont `*UDF Metadata Partition` ; domaine
`*OSTA UDF Compliant`, révision déclarée 2.50 (`0x0250`) ; descripteur d'intégrité cohérent (24 fichiers,
15 dossiers, implémentation `*udfkit`).

### 5.4 Mesures

| Mesure | Valeur |
| --- | --- |
| Encodage du film de 200 s (`--fast`) | 15,8 s |
| Écriture du dossier BDMV (menus compris) | 5,7 s |
| Image ISO de 605 Mo | 0,74 s |
| Chaîne complète sur le disque d'essai | ≈ 45 s |
| Image ISO de 6,4 Go (CLI `udfkit`) | 56 s à froid · 5,0 s à chaud |
| Pic de mémoire d'`udfkit` | **21 Mio**, mesuré dans le processus |
| Fichiers de 4 295 090 752 o (2³² + 123 456) et 2 147 484 425 o (2³¹ + 777) | relus avec empreinte exacte |

Piège de mesure : sous Windows, `venv\Scripts\python.exe` est un *lanceur* qui démarre l'interpréteur réel en
processus fils ; mesurer le pid du lanceur donne une mémoire fausse (6 Mio) — d'où
[`measure_inproc.py`](../spikes/bdmvkit/measure_inproc.py).

### 5.5 Correctif des ATS

`ffmpeg -f mpegts -mpegts_m2ts_mode 1` écrit dans l'en-tête de 4 octets de chaque paquet un ATS qui vaut
`(position × constante) mod 2³⁰` : incrément **constant de 879 552 550** ticks d'une horloge de 27 MHz, c'est-à-dire
une « régression » à chaque paquet une fois ramené modulo 2³⁰. Un lecteur logiciel l'ignore ; une platine
s'en sert pour cadencer ses tampons.

[`fix_ats.py`](../spikes/bdmvkit/fix_ats.py) pose ATS = PCR sur les paquets qui portent un PCR et interpole
linéairement entre deux PCR (extrapolation aux extrémités). Après correction, sur les quatre clips : ΔATS = ΔPCR
(p. ex. 2 252 400 ticks entre deux PCR, soit environ 3 627 ticks par paquet), **0 régression**, et le script est
idempotent. Limite assumée : l'interpolation suppose un débit uniforme sur ~80 ms ; un vrai multiplexeur planifie
l'ATS paquet par paquet d'après le modèle de tampon.

### 5.6 Flux IG (menus)

Voir le détail en [BLURAY_MENUS.md](BLURAY_MENUS.md) §10.4. En résumé : PID `0x1400`, type `0x91` après correction de
la PMT ; `ICS` 1920 × 1080 ; une palette de 226 entrées par menu ; objets `ODS` de 560 × 100 (15 pour le menu
principal, 12 pour celui des chapitres) ; **PTS seul, pas de DTS**, `ICS` au PTS de la première image vidéo
(126 000 ticks de 90 kHz) puis +1 tick par segment.

## 6. Ce que le modèle BDStyler peut exprimer avec `bdmvkit`

| Modèle BDStyler | `bdmvkit` | Remarques et limites |
| --- | --- | --- |
| `Title` + `Chapter` + pistes audio | `encode_clip` puis `Disc.add_title(clip, fps, chapters, audio, end)` | chapitres en secondes ; le spike force **AC-3 stéréo** pour toutes les pistes (aucune analyse de la source) ; pas de sous-titres essayés |
| `Title.end_action` | argument `end` : `title:n`, `menu:id` ou `stop` | retour au menu = `JUMP_TITLE` après `PLAY_PL` (à vérifier à l'exécution) |
| `Menu` (fond, éléments non-bouton) | `Disc.add_menu(id, fond.png, boutons, fps, default)` | fond **aplati** en un PNG opaque ; menu fixe (clip de 1,001 s en pause infinie) ; menus animés ou en boucle **non essayés** |
| `Button` à 3 états | `MenuButton(x, y, selected, activated=, normal=)` : 3 PNG RGBA de la taille du bouton | quantifiés ensemble en **≤ 255 couleurs + transparent** par page (226 ici) : budget à surveiller avec des vignettes |
| `Navigation` (4 directions) | `nav={haut, bas, gauche, droite}` | `None` → le bouton lui-même (« ne bouge pas ») |
| `JUMP_TITLE` / `JUMP_MENU` | `title:n` / `menu:id` | sans cible, `JUMP_MENU` ouvre le menu principal |
| `PLAY_CHAPTER` | `chapter:n:c` | objet film dédié : `PLAY_PL_PM` puis retour au menu |
| `SET_AUDIO` / `SET_SUBTITLE` | `audio:n`, `subtitle:n\|off`, ou champs `audio=` / `subtitle=` exécutés **avant** le saut | un `SET_AUDIO` seul coupe l'affichage des sous-titres dans libbluray (BLURAY_MENUS §10.3) ; au lancement d'un titre, `bdmvkit` impose sa piste par défaut, sauf si le bouton qui le lance a lui-même choisi les pistes — le plan signale les deux cas (étape 6) |
| `Project.first_play` | `Disc(first_play=…)` | objet 4 |
| Touche « Menu » | `Disc(title_key="menu:m1")` | objet 5 |

Conséquences à traiter dans BDStyler :

* **Un seul saut par bouton** : `bdmvkit` exécute *un* saut, précédé d'un réglage audio/sous-titres. Les sauts
  supplémentaires sont ignorés avec un avertissement dans le spike ; `models/validation.py` devra le signaler et
  l'éditeur d'actions devra présenter « réglages, puis un saut ».
* **Pistes audio** : il faut une analyse de conformité (`core/compliance.py`) avant de choisir le codec et le
  nombre de canaux ; le spike n'en fait aucune.
* **Budget de couleurs** : une page de menu ne dispose que de 255 couleurs pour *tous* les états de *tous* ses
  boutons ; la rasterisation devra prévenir (ou réduire) au-delà.
* **Registre GPR 5 / SET_STREAM** : l'action « Choisir l'audio » doit toujours porter l'état voulu des
  sous-titres (BLURAY_MENUS §10.3).

## 7. Risques matériels classés

| # | Risque | Gravité | Ce que le spike a établi | Remède proposé |
| --- | --- | --- | --- | --- |
| 1 | **PES du flux IG sans DTS** | 🔴 non résolu | ffmpeg ne pose qu'un PTS ; segments à +1 tick | écrire nous-mêmes les PES IG (PTS/DTS calculés d'après le temps de décodage), valider sur platine |
| 2 | **ATS inexploitables** | 🟠 correctif prêt, non éprouvé | constaté ; `fix_ats.py` donne ΔATS = ΔPCR | intégrer en post-traitement (tests sur flux synthétique) ; à terme, ATS planifiés par un vrai multiplexeur |
| 3 | **Machine virtuelle HDMV jamais exécutée** | 🟠 | navigation vérifiée statiquement seulement | lecteur capable d'exécuter les menus (logiciel avec libbluray, ou platine) |
| 4 | **`SET_STREAM` audio seul = sous-titres coupés** (libbluray) | 🟡 | `_set_stream` écrit le drapeau d'affichage sans condition | `BdmvWriter` : toujours encoder l'état des sous-titres ; valider sur matériel |
| 5 | **`fast=True` → Constrained Baseline** | 🟡 | `-profile:v high` n'est qu'un plafond : avec le preset `ultrafast`, x264 n'emploie que des outils Baseline (ffprobe l'affiche sur le disque du spike) | ne **jamais** passer `fast` pour un vrai disque ; sans lui : High @ 4.1 |
| 6 | **Détails de format à qualifier** | 🟡 | `aspect` à 0 dans la MPLS ; SDT (PID `0x0011`) et paquets nuls ajoutés par ffmpeg ; `CERTIFICATE/` sans `id.bdmv` ; flux fantôme `0x1FFF` affiché par ffprobe | relire la norme avant de les qualifier de défauts ; post-traiter si besoin |
| 7 | **Conformité PTS/DTS vidéo et menus** | 🟡 | non démontrée ; menus en image tenue seulement | tests sur matériel ; vérificateur de tampon à envisager |

## 8. À retenir (pièges rencontrés)

* **libbluray ne liste que les PlayLists d'au moins 180 s.** « 0 usable playlists » n'était pas un défaut du
  disque : diagnostiqué par bissection des fichiers, par 701 mutations d'octets et par balayage de durées.
  `-playlist N` permet ensuite de lire n'importe quelle PlayList, menus compris.
* **Le wiki communautaire se trompe sur le groupe « Set »** : c'est 2 (libbluray `hdmv_insn.h` : `BRANCH = 0`,
  `CMP = 1`, `SET = 2`).
* **`SET_STREAM`** : le bit 14 de `dst` (affichage des sous-titres) est recopié dans PSR2 sans condition ; l'encodage
  « off » de `bdmvkit` (champ PG à 0) fonctionne **à cause de cela** (BLURAY_MENUS §10.3).
* **`udfkit.bluray.write_image`** n'écrit pas de manifeste (la CLI le fait) ; sans `date=`, l'horodatage est
  l'heure courante ; l'étiquette de volume est limitée à `A-Z`, `0-9`, `_`, de 1 à 32 caractères.
* **Rasterisation sous Windows** : la plateforme Qt `offscreen` n'a pas de polices ; `make_plan.py` utilise
  `windows` et ne montre jamais de fenêtre.
* **Mémoire** : mesurer dans le processus, pas le pid du lanceur de venv (§5.4).
* **Typage** : `mypy` n'a pas pu être exécuté sur cette machine (contrôle d'applications) ; le contournement n'a
  pas été tenté. Le typage n'est donc vérifié que par `ruff` et les tests.

## 9. Décisions proposées et suite

**Décisions** — 1 à 4 **appliquées le 2026-12-02** après accord de l'utilisateur (§12) ; 5 reste ouverte :

1. ✅ Option **D** : `bdmvkit` et `udfkit` derrière `BdmvWriter` / `IsoBackend`, en **extras optionnels**
   (`bdmvkit`, `udfkit`, `disc`), **épinglés à la version exacte** dans `pyproject.toml` et **avec hash** dans
   `requirements-disc.txt` ; le cœur reste « Qt seulement ».
2. ✅ **Import direct** plutôt que sous-processus : `bdmvkit` est du Python pur sans dépendance (le venv isolé
   n'était qu'une précaution d'évaluation).
3. ✅ **Correctif ATS maison** (`bdmv/ats.py`), appliqué après `Disc.write` sur chaque `.m2ts`.
4. ✅ **Pas de `fast`** hors tests : il s'appelle désormais `WriteOptions.draft`, n'est jamais activé par défaut
   et le résultat porte un avertissement « NON conforme ».
5. ⏳ **Licence** : toujours non choisie ; `bdmvkit` est LGPL-3.0-or-later et `udfkit` Apache-2.0
   (BLURAY_MENUS §11) — à trancher avant la première publication.

**Étapes suivantes, dans l'ordre :**

1. ✅ `bdstyler/bdmv/plan.py` : `DiscPlan` (dataclasses neutres, sérialisables en JSON) et
   `compile_project(project) → DiscPlan` (numérotation, actions résolues, avertissements codés).
2. ✅ Rasterisation promue de `make_plan.py` vers `bdstyler/gui/menu_raster.py` (Qt, thread de l'interface).
3. ✅ `bdstyler/bdmv/backend.py` : `BdmvWriter` (Protocol) ; `bdmv/bdmvkit_writer.py` : `BdmvkitWriter`. Pas de
   `FakeWriter` dans `src/` : les tests simulent directement la bibliothèque `bdmvkit` (ce qui vérifie aussi ce
   que l'adaptateur lui demande).
4. ✅ `bdstyler/bdmv/ats.py` (d'après `fix_ats.py`, mais **en flux** : le spike chargeait tout le clip en mémoire).
   Ajouts : `encoders/iso.py` (`IsoBackend`, `UdfkitBackend`) et `tasks.py` (progression, annulation, erreurs).
5. ✅ Analyse `ffprobe` (`encoders/ffprobe.py`) et conformité (`bdmv/compliance.py` plutôt que `core/` : le plan
   s'en sert) ; import réel des vidéos dans l'interface ; AC-3 conforme copié. Remux vidéo et copie DTS : 🔜.
6. ✅ Éditeur de chapitres et choix des pistes (panneau « Titre » de l'interface).
7. Pipeline de compilation avec progression et annulation, branché à l'interface.
8. PES IG maison (DTS), puis **séance de tests sur platine** à consigner dans `docs/`.

## 10. Limites de ce spike

* **Un seul disque** : 1080p 23,976 i/s, AC-3 stéréo, 2 titres, menus fixes. Non essayés : menus animés ou en
  boucle, 12 boutons, vignettes, sous-titres PGS, DTS-HD / TrueHD, 1080i / 720p / PAL, BD-J.
* **Un seul environnement** : Windows 11 ARM64, Python 3.15, une build de ffmpeg. À refaire sous x64 et avec
  Python 3.11 – 3.13 (versions visées par `pyproject.toml`).
* **Lectures de sources déléguées** : cdrkit, tsMuxeR, `udfkit`, `oscdimg`, `pycdlib`, `mkudffs` ont été lus par des
  agents de consultation qui ont cité les lignes ; elles n'ont pas été relues ligne à ligne ici
  (BLURAY_MENUS §1). Le code de libbluray a été lu sur le miroir Debian, version **1.5.0**, alors que le binaire de
  ffmpeg embarque la **1.5.1**. Les sources officielles (`code.videolan.org`, défi anti-bot) n'ont **pas** été
  contournées.
* **Pas de revue de sécurité** des deux paquets (§3).
* **`bdmvkit` est déclaré `EXPERIMENTAL`** par son auteur ; `plan.py` et `program.py` (son modèle interne de
  programme) n'ont pas été évalués.
* **Aucune platine, aucun VLC, aucune exécution de la VM HDMV.**

## 11. Artefacts

Dans le dépôt : [`spikes/bdmvkit/`](../spikes/bdmvkit/README.md) (scripts, README, `requirements-spike.txt`), ce
rapport et, depuis §12, le code de production (`src/bdstyler/bdmv/`, `encoders/iso.py`, `gui/menu_raster.py`,
`tasks.py`, `requirements-disc.txt`).

Hors dépôt, non publiés : les fichiers produits sur la machine d'essai, dans un dossier temporaire noté
`<temp>` ci-dessous (les empreintes permettent de reconnaître une copie) :

* `<temp>\spike\work\disc2_ats.iso`
  — 605 491 200 o, SHA-256 `17052dbc53147322bc343524d23974ed53b3a1e4104e7073c8a791efca83ee6d`
  (+ `.sha256` et `.manifest.json`) ;
* le dossier du disque `…\spike\work\disc2_ats\` (604 Mo), le plan `…\spike\work\plan2\` et les médias
  `…\spike\work\media2\` (743 Mo) ;
* `…\spike\work\ig_compare.png` (boutons d'origine / reconstruits) et `…\spike\work\menu_frame.png` ;
* le disque produit par **le code du paquet en mode réel** (H.264 High @ 4.1, §12) :
  `<temp>\validate\real\disc.iso`
  — 432 541 696 o, SHA-256 `89ac566f69fda8830622c0652e0e939494c8e6cc7b4f197f4c5e01e828c9e460` (dossier
  `…\validate\real\disc\`, journal `…\validate\real.log`). C'est l'image à graver, **à vos risques**, pour la
  première séance de test sur platine ; son contenu est synthétique (mire et sinusoïdes) ;
* le venv isolé `…\spike\venv\` et les roues `…\spike\dl\` :

| Roue | Taille | SHA-256 |
| --- | --- | --- |
| `bdmvkit-0.8.0-py3-none-any.whl` | 69 102 o | `ebb63a4bbb1df31cc0b299b994cc3246f4ae3cfae952697476d336b170fb22fb` |
| `udfkit-0.2.1-py3-none-any.whl` | 35 226 o | `9e607df782da5db7ef110b87434fb08ed78e1e7ef373436c6c240a97de46f205` |

## 12. Du spike au paquet : la chaîne de production, validée (2026-12-02)

Les étapes 1 à 4 du §9 ont été réalisées après accord de l'utilisateur. Le code du spike est devenu :

| Spike | Paquet | Ce qui change |
| --- | --- | --- |
| `make_plan.py` (`resolve_actions`, `build_plan`) | `bdmv/plan.py` : `compile_project` → `DiscPlan` | destinations **typées** (plus de chaînes `"title:1"`), avertissements **codés** (`Issue`), erreurs bloquantes (`PlanError`), numéros de chapitre **décalés** si aucun chapitre ne commence à 0 s, boutons masqués écartés, nom de volume normalisé, JSON aller-retour |
| `make_plan.py` (`render_*`) | `gui/menu_raster.py` | refuse un plan périmé (menu ou bouton modifié depuis la compilation) ; erreurs explicites au lieu d'`assert` |
| `build_disc.py` | `bdmv/bdmvkit_writer.py` : `BdmvkitWriter` | **rang de piste audio** retrouvé par `ffprobe` (le spike supposait que la *n*-ième piste cochée était le *n*-ième flux audio) ; clips **déplacés** (`move=True`, pas de doublon de dizaines de Gio) ; sortie vide exigée ; progression et annulation ; erreurs typées ; `unsupported()` annonce cadence et taille de menu non gérées avant tout encodage |
| `fix_ats.py` | `bdmv/ats.py` | **en flux** (le spike chargeait le clip entier en mémoire), mémoire constante, annulable, idempotent, avec `ats_regressions` pour contrôler |
| `build_disc.py` (ISO) | `encoders/iso.py` : `UdfkitBackend` | manifeste SHA-256 écrit **et relu** (`verify`), refus d'écraser une image existante, progression/annulation, date fixable (image reproductible) |
| — | `tasks.py` | contrat commun : `ProgressCallback`, `CancelCheck`, `TaskContext`, `OperationCancelled`, `ToolError` |

`bdmvkit` et `udfkit` sont des **extras facultatifs** épinglés (`pyproject.toml`) et vérifiables par empreintes
(`requirements-disc.txt`) ; `tests/bdmv/test_packaging.py` garde les deux d'accord et vérifie qu'importer le paquet
ne charge ni Qt ni ces bibliothèques. Les tests sont passés de 193 à **349** (dont 3 lents, `--run-slow`).

**Validation par les juges du spike** — [`validate_pipeline.py`](../spikes/bdmvkit/validate_pipeline.py) rejoue le
projet d'exemple sur les mêmes médias (200 s et 185 s) avec **uniquement le code du paquet**, traduit le plan
pour `check_semantics.py` par un code indépendant de l'adaptateur, puis lance `udfcheck.py` et libbluray :

| | brouillon (`--draft`) | réel (par défaut) |
| --- | --- | --- |
| Durée de la chaîne complète | 41,6 s | 164,8 s |
| `check_semantics` (plan ↔ disque) | **109 / 109** | **109 / 109** |
| `udfcheck` (structures UDF) | 2.50 + métadonnées, aucune anomalie | idem |
| libbluray, dossier **et** ISO | 2 PlayLists (0:03:20, 0:03:05) | idem |
| Régressions d'ATS (4 clips) | 0, 0, 0, 0 | 0, 0, 0, 0 |
| Profil vidéo | Constrained Baseline @ 4.1 (non conforme) | **High @ 4.1**, 1920×1080, 23,976 i/s |
| Taille de l'image ISO | 605 491 200 o | 432 541 696 o |

Le disque produit par le paquet est donc, sur tous les critères mesurés, celui du spike — et le mode par défaut
donne bien du H.264 High @ 4.1.

**Après l'étape 5** (films encodés par notre propre appel à ffmpeg, avec `-progress`, au lieu de
`encode_clip`), la validation réelle a été rejouée sur les mêmes médias : 109 / 109, UDF 2.50 sans anomalie,
libbluray ouvre dossier et image, et **les 24 fichiers du disque sont identiques octet pour octet** à ceux de la
mesure ci-dessus (empreintes SHA-256 du manifeste, clips de 224 et 207 Mo compris). Seule l'image diffère dans
son ensemble : le script la date de l'instant présent.

**Limites découvertes en intégrant** (à traiter dans la suite) :

* `bdmvkit` encode les clips de menu en appelant `ffmpeg` *depuis le PATH* (aucun paramètre de chemin) : un
  réglage « chemin de ffmpeg » devra ajuster le `PATH` du processus.
* `encode_clip` est un appel bloquant, sans progression ni annulation fines : la barre avance par film, et
  l'annulation n'est prise en compte qu'entre deux étapes. **Réglé à l'étape 5** : `BdmvkitWriter` construit la
  même commande avec `bdmvkit.encode.video_args`, `audio_args` et `fit_filter` et la lance par
  `encoders/ffmpeg.py` (`-progress`, arrêt immédiat) ; un test compare cette commande à celle du vrai
  `encode_clip` de la version épinglée. Reste bloquante l'écriture du dossier (`Disc.write`), qui encode les
  menus et relit chaque clip en entier, paquet par paquet, en Python (`scan_m2ts`) : quelques secondes sur
  les médias de test, sans doute plusieurs minutes pour un long film (non mesuré) ; une annulation demandée
  pendant cette étape prend effet à sa fin.
* Les peintres de `gui/painting.py` emploient `QPixmap` : la rasterisation reste dans le thread de l'interface
  (ou devra être portée sur `QImage` avant d'aller dans un thread de travail).
* La liste de titres de libbluray ignore les PlayLists de moins de 180 s : les tests de lecture par libbluray
  encodent un film de 3 min 05 (`--run-slow`).

**Ce qui n'a pas changé** : tous les risques du §7 demeurent. Le correctif d'ATS est désormais intégré mais n'a
toujours **pas été éprouvé sur platine**, les PES du flux IG n'ont toujours **pas de DTS**, et la machine
virtuelle HDMV n'a toujours été exécutée par aucun outil.

**Sous-titres (étape 6)** : nos flux PGS (`bdmv/pgs.py`) sont multiplexés par ffmpeg comme ceux de `bdmvkit` :
leurs PES n'ont **pas de DTS non plus** (même risque matériel que le flux IG). Ils sont relus par
`bdmvkit.pgs.decode`, affichés au bon instant par le décodeur de ffmpeg sur le clip gravé, et libbluray liste
la piste dans la PlayList ; **aucune platine** ne les a encore affichés. Après cette étape, la validation de
référence (`validate_pipeline.py`, disque sans sous-titres) passe toujours (109 / 109, UDF, libbluray) avec
les mêmes 24 fichiers, octet pour octet.

**Première séance sur platine (essais rapportés le 03/12/2026)** — détails dans
[QUALIFICATION.md](QUALIFICATION.md) §5. Sur cette platine-là : les menus IG s'affichent et se parcourent
malgré leurs PES sans DTS (risque 1), la lecture est fluide avec les ATS corrigés (risque 2), et la machine
virtuelle HDMV a enfin été exécutée (risque 3) : sauts de titre, fin de titre, Top Menu fonctionnent ; le
réglage de pistes depuis un menu (D1) et le lancement des chapitres 3 et 4 depuis le menu Chapitres (D2)
échouent. Défaut nouveau, absent du §7 : un segment PGS de plus de 65 519 octets donnait un PES de longueur 0
(« non borné », réservé à la vidéo) — ffmpeg l'écrit sans prévenir et le relit sans broncher ; la platine
a perdu les sous-titres (C9). Corrigé dans `bdmv/pgs.py` ; juge `bdmv/pes_check.py`. Sur le disque n° 2,
ces sous-titres (le n° 4 et les suivants) n'ont plus paru qu'un éclair : cause présumée, l'absence de DTS.
Depuis le disque n° 3, les flux PG rendus par BDStyler portent les PTS/DTS du modèle de décodeur (comme
tsMuxeR) ; les PES du flux IG n'en ont toujours pas (les menus s'affichent).
