# BDStyler

[![CI](https://github.com/pprriieeuurr/BDStyler/actions/workflows/ci.yml/badge.svg)](https://github.com/pprriieeuurr/BDStyler/actions/workflows/ci.yml)

**Créer des Blu-ray avec de vrais menus interactifs**, comme DVDStyler le fait pour les DVD : importer ses
vidéos, dessiner les menus à la souris, régler chapitres, pistes audio et sous-titres, puis compiler un
dossier `BDMV/` et une image ISO à graver.

*Blu-ray authoring tool with interactive HDMV menus, inspired by DVDStyler. The interface is available in
French and English; the documentation is in French.*

![Fenêtre principale de BDStyler : arbre du projet, éditeur du menu principal et propriétés du bouton « Lecture » sélectionné](docs/images/fenetre-principale.png)

> [!WARNING]
> **Version 0.1.0, pré-alpha.** La chaîne complète fonctionne et a été relue par des logiciels indépendants
> (libbluray, VLC), mais une seule platine de salon l'a essayée : menus, lecture, son, chapitres et la
> plupart des sous-titres y fonctionnent ; trois défauts relevés sont en cours de correction
> ([QUALIFICATION §5](docs/QUALIFICATION.md)). **Aucune compatibilité n'est promise** avec d'autres
> lecteurs : ne gravez rien en comptant dessus.

## Sommaire

* [Fonctionnalités](#fonctionnalités)
* [Installation](#installation)
* [Utilisation](#utilisation)
* [Application autonome (Windows)](#application-autonome-windows)
* [Développement](#développement)
* [Documentation](#documentation)
* [Licence](#licence)

## Fonctionnalités

* **Éditeur de menus WYSIWYG** (1920×1080 ou 1280×720) : textes, images, formes et boutons, déplacement,
  redimensionnement, magnétisme, zoom, annuler/rétablir. Chaque bouton a ses trois états (normal,
  sélectionné, activé), sa navigation à la télécommande (manuelle ou automatique) et ses actions : lire un
  titre ou un chapitre, aller à un menu, choisir la piste audio ou les sous-titres. Un **mode simulation**
  permet d'essayer le menu comme avec une télécommande.
* **Titres** : import et analyse des vidéos (`ffprobe`), conformité Blu-ray de chaque flux (✓ conforme,
  ↻ à convertir), chapitres (saisis, automatiques toutes les N minutes ou repris du fichier), choix, ordre
  et langue des pistes audio.
* **Sous-titres** : pistes de la vidéo (texte ou PGS) et fichiers SRT. Le texte est dessiné en images et
  gravé au format du Blu-ray (PGS), italique, gras et position haute compris.
* **Compilation depuis l'interface** (`Ctrl+Maj+B`) : vérifications préalables, encodage (ffmpeg / x264),
  dossier `BDMV/` (`bdmvkit`), image ISO UDF 2.50 relue et vérifiée (`udfkit`). Barre de progression, temps
  restant estimé, journal et annulation immédiate. Un mode brouillon encode vite pour les essais (disque
  **non conforme**).
* **Projets** `.bdstyler` (JSON) qui se déplacent avec leurs vidéos, projets récents.
* **Interface en français et en anglais**, au choix dans les Préférences.
* **Application autonome pour Windows**, fabriquée avec PyInstaller, qui se vérifie elle-même.

## Installation

Prérequis :

* **Python 3.11 ou plus récent** ;
* **ffmpeg et ffprobe**, compilés avec `libx264`, pour l'analyse et la compilation : dans le `PATH`, ou dans
  un dossier indiqué ensuite par **Édition → Préférences**.

```powershell
git clone https://github.com/pprriieeuurr/BDStyler.git
cd BDStyler
python -m venv .venv
.\.venv\Scripts\python -m pip install -e .
.\.venv\Scripts\python -m pip install --require-hashes --no-deps -r requirements-disc.txt
.\.venv\Scripts\python -m bdstyler
```

La deuxième installation ajoute `bdmvkit` et `udfkit`, les deux bibliothèques qui écrivent le disque et
l'image ISO. Sans elles, on peut concevoir les menus, mais pas compiler. Elles sont épinglées à une version
exacte et vérifiées par empreintes SHA-256.

BDStyler est développé et essayé sous **Windows**. Sous Linux ou macOS, les mêmes commandes s'écrivent avec
`.venv/bin/python`, mais rien n'y a encore été essayé.

## Utilisation

1. **Fichier → Nouveau projet**, puis **Titres → Ajouter des vidéos…** : chaque vidéo devient un titre,
   analysé aussitôt (pistes, chapitres, conformité).
2. Sélectionner un titre dans l'arbre du projet : le panneau **Titre** règle ses chapitres, ses pistes
   audio et ses sous-titres.
3. Composer le menu principal : **Menu → Ajouter** (texte, image, forme, bouton) et **Menu → Arrière-plan**,
   puis, dans le panneau **Propriétés**, l'apparence, la navigation et l'action de chaque bouton. Le **mode
   simulation** (menu **Affichage**) fait essayer le menu à la télécommande.
4. **Fichier → Compiler le disque…** : le dossier du disque et l'image ISO sont proposés à côté du projet.
   L'image se grave sur un BD-R avec le logiciel de gravure de votre choix.

## Application autonome (Windows)

`tools/build_app.py` fabrique avec PyInstaller un dossier `dist/BDStyler/`, avec `BDStyler.exe` et ses
bibliothèques, qui démarre sans Python installé. Il le vérifie ensuite : fichiers attendus, puis application
lancée pour de bon avec `--self-test` (modules, greffons d'image, catalogues de traduction, fenêtre
principale, versions embarquées).

```powershell
.\.venv\Scripts\python -m pip install --require-hashes --no-deps -r requirements-disc.txt -r requirements-package.txt
.\.venv\Scripts\python tools\build_app.py
```

* **ffmpeg n'est pas inclus** : l'installer à part, puis l'indiquer dans Édition → Préférences.
* L'application ne démarre que sur le système et l'architecture qui l'ont fabriquée.
* Elle n'est **pas signée**. Sur la machine d'essai, Smart App Control a laissé s'exécuter deux
  fabrications, puis a refusé la suivante (même code à une ligne près) : rien ne garantit qu'elle démarre,
  même là. SmartScreen avertit en général pour un programme téléchargé non signé.
* **Aucun exécutable n'est diffusé** : il faut d'abord une licence pour BDStyler et le texte de licence de Qt
  (voir [Licence](#licence)). `licences/` rassemble les textes livrés par les composants embarqués et
  signale ce qui manque.

## Développement

```powershell
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python -m pytest                              # tests, sans fenêtre (Qt « offscreen »)
.\.venv\Scripts\python -m pytest --run-slow                   # + les tests qui encodent plusieurs minutes
.\.venv\Scripts\ruff check src tests spikes tools             # lint
.\.venv\Scripts\ruff format --check src tests spikes tools    # mise en forme
.\.venv\Scripts\python -m mypy                                # typage strict (réglages de pyproject.toml)
```

Les tests d'intégration lancent les vrais ffmpeg, `bdmvkit` et `udfkit`, et sont ignorés s'ils manquent.

**Intégration continue.** À chaque push sur `main` et à chaque pull request, GitHub Actions
([`ci.yml`](.github/workflows/ci.yml)) lance sous Windows le lint, le typage strict (mypy), le contrôle des
catalogues et les tests (Python 3.11 et 3.15), puis fabrique l'application autonome et la vérifie par son
auto-test. L'exécutable fabriqué n'est pas mis en ligne.

**Traductions.** Les textes de l'interface sont écrits en français dans le code et passent par `tr()`
(`trn()` pour un pluriel) de `bdstyler.i18n`. Chaque langue est un catalogue gettext
`src/bdstyler/locale/<langue>.po`, lu au démarrage et éditable avec Poedit :

```powershell
.\.venv\Scripts\python tools\i18n.py update   # refait le modèle bdstyler.pot et met à jour chaque .po
.\.venv\Scripts\python tools\i18n.py check    # textes non traduits, flous, champs {…} différents
```

Nouvelle langue : copier `bdstyler.pot` en `<code>.po` (par exemple `de.po`), renseigner `Language` et
`Plural-Forms`, puis traduire. La suite de tests échoue tant qu'un catalogue est incomplet ou en retard sur
le code ; un test parcourt aussi l'interface en anglais à la recherche d'un texte resté en français.

## Documentation

| Document | Contenu |
| --- | --- |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Arborescence, rôle des modules, choix de conception, tests, feuille de route |
| [docs/BLURAY_MENUS.md](docs/BLURAY_MENUS.md) | Comment produire des menus Blu-ray interactifs : ce qui est vérifié, outils, recommandation |
| [docs/SPIKE_BDMVKIT.md](docs/SPIKE_BDMVKIT.md) | Essai de `bdmvkit` + `udfkit` : disque produit et relu, mesures, risques matériels |
| [docs/QUALIFICATION.md](docs/QUALIFICATION.md) | Disque de qualification : le fabriquer, le graver, la grille à dérouler sur une platine |
| [spikes/bdmvkit/README.md](spikes/bdmvkit/README.md) | Scripts de l'essai et façon de le reproduire |

## Licence

**Aucune licence n'a encore été choisie.** En attendant, le droit d'auteur s'applique par défaut : vous
pouvez lire ce code, mais pas le réutiliser, le modifier ni le redistribuer. Les éléments du choix sont dans
la section « Licence » de [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

BDStyler s'appuie sur PySide6 (Qt ; LGPL-3.0, GPL-2.0 ou GPL-3.0), `bdmvkit` (LGPL-3.0 ou plus récente)
et `udfkit` (Apache-2.0), installés par `pip`, et appelle ffmpeg, qui n'est pas fourni.
