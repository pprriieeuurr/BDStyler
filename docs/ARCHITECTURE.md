# Architecture de BDStyler

> Statut : **pré-alpha (0.1.0)**. Légende : ✅ implémenté et testé · 🔜 prévu (non écrit).
> Ce document décrit l'architecture visée et l'état exact du code. Pour la partie Blu-ray (menus IGS,
> `index.bdmv`, UDF) voir [BLURAY_MENUS.md](BLURAY_MENUS.md) ; le spike `bdmvkit` + `udfkit` (disque produit
> et relu) est rapporté dans [SPIKE_BDMVKIT.md](SPIKE_BDMVKIT.md).

## 1. Ce que fait le code aujourd'hui

* Modèles de données `Project`, `Title`, `Menu`, `Button` (+ texte, image, forme) : typés, validables,
  sérialisés en JSON (`.bdstyler`), sans aucune dépendance à Qt.
* Éditeur WYSIWYG de menu (PySide6, `QGraphicsScene` / `QGraphicsView`) en 1920×1080 ou 1280×720 :
  ajout, déplacement, redimensionnement par poignées, magnétisme, zoom, empilement, duplication, annuler/rétablir
  illimité, aperçu des **trois états** de bouton, **navigation directionnelle** (manuelle ou calculée),
  **actions** de bouton, **mode simulation** à la télécommande, repères (grille, zones de sécurité, flèches
  de navigation, pastilles numérotées).
* Enregistrement / ouverture atomiques des projets ; **projets récents** (Fichier → Projets récents, dix au
  plus ; un projet disparu est retiré de la liste quand on le choisit).
* **Projets déplaçables** (`core/locations.py`, schéma 2 du fichier projet) : un fichier rangé dans le dossier
  du projet y est noté relativement ; les autres gardent leur chemin complet, retrouvé à l'ouverture s'il a
  suivi le projet (même vers un autre disque ou un autre système). Ce qui reste introuvable est annoncé à
  l'ouverture, avec la possibilité de le **chercher dans un dossier** (par le nom, en préférant les mêmes
  dossiers parents) ; la boîte « Compiler » refuse une vidéo introuvable *avant* tout encodage et annonce les
  images de menu manquantes.
* **Préférences** (`core/settings.py`, `gui/preferences_dialog.py`, Édition → Préférences) : dossier de ffmpeg
  et ffprobe, vérifié en les lançant (version, encodeur libx264) et trouvé dans le sous-dossier `bin` d'une
  archive ; fichier `settings.json` dans le dossier de configuration de l'utilisateur (`BDSTYLER_CONFIG_DIR`
  le remplace), et langue de l'interface. **Icône** de l'application dessinée par Qt à chaque taille
  (`gui/icon.py`).
* **Interface en français et en anglais** (`i18n.py`, `locale/`) : textes du code en français, langue
  source, marqués `tr()` / `trn()` (pluriels) / `trc()` (contexte) ; catalogues gettext `.po` lus au
  démarrage, sans compilation ; langue choisie dans les Préférences, sinon la première du système qui a un
  catalogue, sinon l'anglais. Boutons et boîtes standard de Qt dans la même langue (traductions de
  PySide6). `tools/i18n.py` extrait les textes (`bdstyler.pot`), met à jour et contrôle les catalogues.
* **Application autonome** (`tools/build_app.py`, extra `package`) : PyInstaller fabrique `dist/BDStyler/`
  (`BDStyler.exe` fenêtré avec icône et ressource de version, `_internal/`, `licences/`), puis le script
  vérifie les fichiers attendus et lance l'application avec `--self-test` (`gui/self_test.py` : rapport JSON,
  rien d'affiché). Fabriquée et vérifiée sur la machine d'essai (Windows ARM64, 105 Mo, ≈ 1 min) et par
  l'intégration continue (Windows x64, 130 Mo) ; ffmpeg n'est pas embarqué. L'exécutable n'est pas signé : Smart App Control en a laissé s'exécuter deux
  fabrications, puis a refusé la suivante (même code à une ligne près), déclarée « fabriquée, mais non
  vérifiée ».
* **Du projet au disque** : `bdmv.compile_project` traduit un projet en `DiscPlan` (numéros de films, de
  menus et de chapitres, destinations des boutons, avertissements) ; `gui.menu_raster` rasterise le fond et
  les trois états de chaque bouton en PNG ; `BdmvkitWriter` encode les films (ffmpeg + x264, **notre propre
  appel** : progression réelle, arrêt immédiat), écrit le dossier `BDMV/` avec `bdmvkit` puis **corrige les
  ATS** ; `UdfkitBackend` en fait une image ISO UDF 2.50 avec partition de métadonnées, relue et vérifiée.
  `bdmvkit` et `udfkit` sont des **extras facultatifs, épinglés avec hash** (`pip install -e ".[dev,disc]"`) ;
  sans eux, tout le reste fonctionne et la boîte de compilation dit ce qui manque.
* **Compilation depuis l'interface** (Fichier → « Compiler le disque… », `Ctrl+Maj+B`, et la barre d'outils) :
  dossier du disque et image ISO proposés à côté du projet (noms libres trouvés d'office), vérifications avant
  de commencer (projet gravable, outils présents, dégradations annoncées), mode brouillon signalé « NON
  conforme ». La compilation tourne dans un **fil de travail** (`QThread`) : barre de progression au dixième de
  pour cent — chaque film y pèse selon sa durée —, étape en cours, temps écoulé et restant estimé, journal.
  **Annuler** arrête ffmpeg sur-le-champ ; Échap ou la croix demandent confirmation ; quitter BDStyler est
  refusé tant qu'une compilation tourne. Rien ne reste d'une écriture échouée ou annulée, un dossier complet
  est conservé si seule l'image échoue, et aucun fichier qui ne vient pas de BDStyler n'est jamais supprimé.
* **Import réel des vidéos** : chaque fichier ajouté est analysé par `ffprobe` (`encoders/ffprobe.py`) ; le titre
  reçoit le média, toutes ses pistes audio, ses sous-titres (cochés s'ils sont gravables) et les chapitres du
  fichier. `bdmv/compliance.py` juge chaque flux selon les règles du BD-ROM (vidéo, audio, sous-titres) ; l'arbre
  du projet affiche l'état de chaque titre (✓ conforme, ↻ à convertir, ✗ inutilisable, ? non analysé), son
  rapport en info-bulle et dans « Rapport d'analyse… », et permet de relancer l'analyse. Le plan s'en sert :
  l'**AC-3 conforme est copié** tel quel, le reste est encodé en AC-3 (5.1 ou stéréo), et il avertit des
  conversions de cadence, des sources entrelacées, des pertes (TrueHD, DTS-HD MA, PCM → AC-3) et des vidéos
  conformes ré-encodées.

* **Panneau « Titre »** (onglet à côté de « Propriétés », ouvert en sélectionnant un titre dans l'arbre) :
  nom, fichier et analyse ; fin de lecture (menu principal, un menu, un autre titre, arrêt) et traitement de la
  vidéo ; **éditeur de chapitres** (saisie `HH:MM:SS.mmm` dans le tableau ou au clavier, ajout après le dernier,
  suppression, **chapitrage automatique** toutes les N minutes, reprise des chapitres du fichier) ; **pistes
  audio** (cocher, ordonner, code de langue) avec, pour chacune, son numéro sur le disque et ce qu'elle devient
  (copiée ou AC-3) ; **sous-titres** (voir ci-dessous). Chaque modification est une étape d'annulation ; les
  refus (doublon, instant hors de la vidéo, dernière piste décochée, langue invalide) s'affichent dans le panneau.
* **Sous-titres** : pistes de la vidéo (texte SRT/ASS/WebVTT/mov_text, ou PGS) et **fichiers SRT** ajoutés au
  titre (langue devinée d'après le nom : `film.fr.srt` → `fre`), cochés, ordonnés (= numéros du disque, visés par
  « Choisir les sous-titres n ») et, au choix, une piste **affichée au lancement** du titre. À la compilation, le
  texte est lu (SRT tolérant : encodages, blocs mal séparés, italique, gras, `{\an8}`), les chevauchements sont
  fusionnés en écrans, chaque écran est **dessiné par Qt dans le fil de travail** puis encodé en flux **PGS** par
  notre propre encodeur (`bdmv/pgs.py`) ; les pistes PGS de la vidéo sont recopiées. Le plan prévient de ce qui
  n'est pas gravé (images DVD/DVB, PGS d'une autre taille d'image) et des pièges de navigation : un choix de
  sous-titres fait dans un menu sans lancer de titre ne tient pas ; un « Choisir l'audio » sans sous-titres les
  coupe dans libbluray.

**Pas encore** : remux de la vidéo, copie des pistes DTS, sous-titres image (DVD/DVB), couleurs et polices ASS,
style des sous-titres réglable, sous-titres « forcés », fonds vidéo, désentrelacement, vignettes vidéo. L'écriture du dossier par `bdmvkit` (encodage des menus, lecture des clips) reste un appel bloquant : une
annulation demandée pendant cette étape prend effet à sa fin.
Limites de `bdmvkit` 0.8.0, signalées avant toute écriture par `BdmvkitWriter.unsupported` : disque 1080 seulement
(cadences 23.976, 25, 29.97 ; menus 1920×1080).

**Validé sans platine** : la chaîne du paquet reproduit le disque du spike — mêmes 109 contrôles contre le plan,
UDF 2.50 relu par un analyseur indépendant, dossier et image ouverts par libbluray
(`spikes/bdmvkit/validate_pipeline.py`, [SPIKE_BDMVKIT.md](SPIKE_BDMVKIT.md) §12). **Aucune platine** n'a lu
un disque BDStyler.

## 2. Arborescence

Le dépôt utilise une disposition **`src/`** avec un paquet `bdstyler` (et non `src/gui/` à la racine) : les
imports se font toujours par `bdstyler.…`, ce qui évite les collisions de noms et permet `pip install -e .`.

```text
BDStyler/
├─ .github/workflows/ci.yml          intégration continue (Windows) : lint, catalogues, tests, application
├─ pyproject.toml                    métadonnées, dépendances, extras facultatifs (disc, package), réglages
├─ requirements-disc.txt             extras du disque épinglés avec empreintes SHA-256 (--require-hashes)
├─ requirements-package.txt          PyInstaller et ses dépendances, épinglés avec empreintes (fabrication)
├─ README.md
├─ docs/
│  ├─ ARCHITECTURE.md                (ce fichier)
│  ├─ BLURAY_MENUS.md                vérification : IGS, index/MovieObject, outils, UDF
│  ├─ QUALIFICATION.md               disque de qualification : fabrication, gravure, grille d'essai sur platine
│  ├─ SPIKE_BDMVKIT.md               rapport du spike : disque produit avec bdmvkit + udfkit, relu, risques
│  └─ images/                        capture de la fenêtre principale (README)
├─ tools/make_qualification_disc.py  disque de qualification : médias d'essai, compilation, contrôles, fiche
├─ tools/build_app.py                application autonome (PyInstaller) : icône, licences, contrôles, auto-test
├─ tools/i18n.py                     traductions : extraction des textes (modèle .pot), mise à jour, contrôle
├─ spikes/bdmvkit/                   scripts du spike — HORS paquet, contrôlés par ruff seulement
│  ├─ README.md · requirements-spike.txt   (dépendances épinglées avec hash, pour un venv ISOLÉ)
│  ├─ make_source_media.py · make_plan.py · build_disc.py · fix_ats.py      (spike d'origine)
│  ├─ bdparse.py · check_semantics.py · udfcheck.py · ig_reconstruct.py     (juges indépendants)
│  ├─ big_file_test.py · measure_inproc.py
│  └─ validate_pipeline.py           chaîne DU PAQUET → disque → juges (à relancer après tout changement)
├─ src/bdstyler/
│  ├─ __init__.py                    ✅ __version__
│  ├─ __main__.py                    ✅ python -m bdstyler
│  ├─ tasks.py                       ✅ contrat des tâches longues : progression, annulation, erreurs d'outil
│  ├─ subtitles.py                   ✅ sous-titres texte : lecture SRT tolérante, styles, écrans sans chevauchement
│  ├─ i18n.py                        ✅ tr/trn/trc/tr_noop, lecture des .po, choix de la langue, nombres et tailles
│  ├─ locale/                        ✅ bdstyler.pot (modèle, généré) · en.po (anglais) — le français est dans le code
│  │
│  ├─ models/                        ✅ données pures — AUCUN import Qt
│  │  ├─ base.py                       new_id()
│  │  ├─ enums.py                      ButtonState, Direction, MenuResolution, FitMode, …
│  │  ├─ geometry.py                   Rect (entier, immuable)
│  │  ├─ color.py                      RGBA, couleurs « #RRGGBBAA »
│  │  ├─ action.py                     Action / ActionKind (JUMP_TITLE, JUMP_MENU, PLAY_CHAPTER, SET_AUDIO, SET_SUBTITLE)
│  │  ├─ media.py                      FrameRate (fraction exacte), MediaInfo, flux vidéo/audio/sous-titres
│  │  ├─ title.py                      Title, Chapter, TrackSelection
│  │  ├─ elements.py                   ElementBase, TextElement, ImageElement, ShapeElement, FontStyle
│  │  ├─ button.py                     Button, ButtonStyle (3 états), Navigation
│  │  ├─ menu.py                       Menu, Background, MenuElement
│  │  ├─ project.py                    Project, DiscSettings
│  │  ├─ validation.py                 validate_project() → [Issue]
│  │  └─ serialization.py              to_jsonable / from_jsonable génériques (dataclasses, unions discriminées)
│  │
│  ├─ core/                          logique métier, sans interface
│  │  ├─ project_io.py               ✅ .bdstyler : enveloppe versionnée, écriture atomique, migrations
│  │  ├─ locations.py                ✅ chemins relatifs au projet, projet déplacé, fichiers retrouvés
│  │  ├─ chapters.py                 ✅ timecodes HH:MM:SS.mmm, chapitrage automatique, édition d'une liste
│  │  ├─ tracks.py                   ✅ pistes audio et sous-titres : cocher, ordonner (= numéros), langue, SRT
│  │  ├─ languages.py                ✅ codes ISO 639-2/B ; langue devinée d'après un nom de fichier
│  │  ├─ navigation.py               ✅ voisins directionnels automatiques
│  │  ├─ media_import.py             ✅ analyse ffprobe → titre (pistes, chapitres), état, rapport d'analyse
│  │  ├─ qualification.py            ✅ projet du disque de qualification (contenu qui se décrit lui-même)
│  │  ├─ pipeline.py                 ✅ compilation : vérifier, préparer (Qt), exécuter (fil de travail), nettoyer
│  │  └─ settings.py                 ✅ préférences (JSON) : dossier de ffmpeg, projets récents
│  │
│  ├─ encoders/                      enveloppes autour des outils externes (importés à la demande)
│  │  ├─ iso.py                      ✅ IsoBackend + UdfkitBackend : UDF 2.50 + métadonnées, manifeste SHA-256, relecture
│  │  ├─ runner.py                   ✅ processus annulable : sortie ligne à ligne, fin des erreurs, terminate/kill
│  │  ├─ ffprobe.py                  ✅ analyse → MediaInfo (commande pure, réponse JSON tolérante, délai)
│  │  ├─ ffmpeg.py                   ✅ lancement suivi par -progress (fraction, échec expliqué, annulation)
│  │  ├─ tools.py                    ✅ où sont ffmpeg et ffprobe : dossier en tête du PATH, version, libx264
│  │  └─ tsmuxer.py                  🔜 fichier .meta + exécution (titres sans menu)
│  │
│  ├─ bdmv/                          format disque derrière l'interface BdmvWriter — AUCUN import Qt
│  │  ├─ plan.py                     ✅ DiscPlan + compile_project : la frontière « plan neutre » (JSON)
│  │  ├─ compliance.py               ✅ conformité BD-ROM d'un MediaInfo : verdict et raisons par flux
│  │  ├─ backend.py                  ✅ BdmvWriter (Protocol), WriteOptions, WriteResult
│  │  ├─ bdmvkit_writer.py           ✅ BdmvkitWriter : adaptateur de la bibliothèque facultative
│  │  ├─ ats.py                      ✅ réécriture des ATS d'après les PCR (en flux, idempotente)
│  │  ├─ pgs.py                      ✅ flux de sous-titres PGS (.sup) à partir d'images : palette, RLE, compositions, DTS
│  │  ├─ pes_check.py                ✅ juges : PES non bornés hors vidéo (C9 sur platine), PTS/DTS d'un flux
│  │  └─ hdmv.py · index.py · movie_object.py · playlist.py · clipinfo.py · igs.py · m2ts.py
│  │                                 🔜 écrivain natif, seulement si l'audit ou les tests l'exigent
│  │
│  └─ gui/                           PySide6 — seul paquet qui importe Qt
│     ├─ app.py                      ✅ QApplication, style Fusion, icône, préférences, projet en argument
│     ├─ self_test.py                ✅ --self-test : modules à la demande, greffons Qt, catalogues, traductions Qt, fenêtre
│     ├─ icon.py                     ✅ icône dessinée par Qt (16 à 256 px) et fichier .ico de l'exécutable
│     ├─ preferences_dialog.py       ✅ « Préférences » : dossier de ffmpeg, état des outils trouvés, langue
│     ├─ main_window.py              ✅ onglets de menus, docks, 42 actions, barre d'état, glisser-déposer
│     ├─ document.py                 ✅ ProjectDocument : modèle + QUndoStack + signaux
│     ├─ commands.py                 ✅ QUndoCommand (SetField fusionnable, Add/Remove/Reorder…)
│     ├─ operations.py               ✅ opérations d'édition de haut niveau (testables sans widget)
│     ├─ painting.py                 ✅ peintres des éléments (partagés éditeur / rasterisation)
│     ├─ menu_raster.py              ✅ rasterisation : fond + 3 états par bouton → PNG (lit un DiscPlan)
│     ├─ subtitle_raster.py          ✅ rendu des sous-titres en images (QImage : utilisable dans un fil de travail)
│     ├─ properties_panel.py         ✅ inspecteur : menu, texte, image, forme, bouton, éditeur d'actions
│     ├─ project_tree.py             ✅ arbre titres / menus
│     ├─ descriptions.py · qt_utils.py   ✅
│     ├─ menu_editor/
│     │  ├─ scene.py                 ✅ MenuScene : modèle → items, sélection, aimantation, simulation
│     │  ├─ view.py                  ✅ MenuView : zoom, panoramique, ajustement, dépôt d'images
│     │  ├─ items.py                 ✅ Text/Image/Shape/ButtonItem + poignées
│     │  └─ geometry.py              ✅ calcul de redimensionnement (pur)
│     ├─ title_panel.py              ✅ panneau « Titre » : identité, fin de lecture, vidéo, pistes audio
│     ├─ chapter_editor.py           ✅ éditeur de chapitres (saisie, ajout, suppression, automatique)
│     ├─ media_browser.py            🔜 explorateur / timeline des médias (aperçu, vignettes)
│     └─ compile_dialog.py           ✅ « Compiler le disque » : sorties, vérifications, QThread, progression, annulation
└─ tests/                            sans écran (Qt « offscreen ») ; voir §7 pour les effectifs
   ├─ conftest.py                      projet d'exemple, QApplication de session, option --run-slow
   ├─ models/ · core/ · test_tasks.py  logique pure
   ├─ bdmv/                            plan, ATS (flux synthétiques), adaptateur bdmvkit simulé, extras
   ├─ encoders/                        image ISO avec le vrai udfkit (Python pur, rapide)
   ├─ gui/                             document, commandes, scène (vrais événements souris), fenêtre, rasterisation
   └─ integration/                     chaîne complète avec ffmpeg, bdmvkit et udfkit réels (libbluray : --run-slow)
```

### Règles de dépendance

```text
gui ─────▶ core ─────▶ models          models ne connaît personne
 │          │
 │          └─▶ encoders, bdmv         (via core.pipeline uniquement — la gui ne les appelle pas directement)
 └────────────────────▶ models
                       bdmv ─▶ encoders (ffprobe, ffmpeg, runner)    encoders ne connaît pas bdmv

tasks.py, subtitles.py, i18n.py (feuilles, sans dépendance) ◀── models, core, encoders, bdmv, gui
gui/menu_raster ─▶ bdmv.plan (types seulement)        gui/subtitle_raster ─▶ subtitles (types seulement)
```

* `models/`, `core/`, `encoders/`, `bdmv/` **ne doivent jamais importer PySide6** : la compilation tournera
  dans un thread/processus de travail et doit rester testable sans écran. Un test lance un interpréteur neuf
  et vérifie que l'import du paquet ne charge ni Qt, ni `bdmvkit`, ni `udfkit` (`tests/bdmv/test_packaging.py`).
* `i18n.py` ne dépend que de la bibliothèque standard (gettext) : les messages de `models/`, `core/`,
  `encoders/` et `bdmv/` sont traduits sans Qt, dans le fil de travail comme dans l'interface.
* Les bibliothèques facultatives (`bdmvkit`, `udfkit`) ne sont importées qu'**à l'écriture**, via
  `importlib` ; `missing_requirements()` dit ce qui manque sans rien lancer.
* Les seules exceptions à « la gui n'appelle pas `bdmv` » sont des lectures **pures** : les types du plan par
  `gui/menu_raster.py` (qui rasterise exactement ce que le plan nomme), et les verdicts de conformité, que
  l'arbre affiche via `core/media_import.py`. La boîte de compilation ne connaît que `core/pipeline.py`, qui
  réexporte les interfaces `BdmvWriter` / `IsoBackend` dont elle a besoin.
* `bdmv` peut employer `encoders` (l'écrivain analyse ses sources avec `ffprobe` et lance ffmpeg par
  `encoders/ffmpeg.py`) ; l'inverse est interdit : un encodeur ne sait rien du format disque.
* La conformité vit dans `bdmv/compliance.py` et non dans `core/` (comme prévu au départ) : le plan en a
  besoin, et `bdmv` ne doit pas dépendre de `core` (c'est `core` qui dépend de `bdmv`).
* Les programmes externes sont **toujours** appelés via `subprocess` (jamais via `shell=True`), avec une
  liste d'arguments ; les chemins viennent des réglages, jamais d'une chaîne concaténée.

## 3. Décisions de conception

| Décision | Pourquoi |
| --- | --- |
| **Dataclasses + sérialiseur maison** (`models/serialization.py`) plutôt que pydantic | Zéro dépendance supplémentaire, donc zéro extension native à installer (la machine d'essai bloque les DLL non signées : `mypy` compilé y est refusé). Le sérialiseur localise l'erreur (`menus[0].elements[2].rect.width : entier attendu`), gère les unions d'éléments via un champ `kind`, ignore les champs inconnus. |
| **Références par identifiant** (`uuid`), numéros BD calculés à la compilation | Les liens (cible d'action, voisin, bouton par défaut) survivent aux insertions/suppressions/réordonnancements. Les numéros imposés par le format (titre, `button_id` 16 bits, PlayList) ne sont jamais stockés. |
| **Un seul `QUndoStack` par projet**, toute modification via `QUndoCommand` | Annuler/rétablir cohérent entre menus, titres et structure ; l'indicateur « modifié » vient gratuitement de `isClean()`. Les modifications répétées d'un même champ (frappe, flèches) **fusionnent** en une étape. |
| **Document = seul à muter le modèle**, il émet des signaux ; scène et panneaux écoutent | Pas d'état dupliqué : un item graphique reflète l'élément, il ne le possède pas. Glisser ou redimensionner n'écrit dans le modèle (commande annulable) qu'au **relâchement** de la souris. |
| **`gui/painting.py` partagé** | Le rendu d'un bouton dans un état est une fonction pure d'un `QPainter` : l'éditeur et la rasterisation (`gui/menu_raster.py` : un PNG par état → objets `ODS`) l'utilisent à l'identique — ce qu'on voit est ce qu'on grave. |
| **Combos à valeurs Python** (`ValueCombo`) | `QComboBox.itemData` convertit un `StrEnum` en `str` via `QVariant` : le type énuméré serait perdu en silence. |
| **Connexions par méthodes liées + garde `isValid`** | Qt détruit les widgets enfants *avant* de couper les connexions de la fenêtre ; des lambdas/`partial` appelleraient des objets supprimés (erreurs `already deleted` constatées puis corrigées). |
| **Fichier projet JSON versionné, écriture atomique** | Lisible en diff, migrable (`_MIGRATIONS`), jamais de projet à moitié écrit. |
| **Chemins stockés en `/`, relatifs au dossier du projet quand ils y sont** (`core/locations.py`) | Portabilité Windows / Linux, et un projet qui se déplace avec ses vidéos. Les autres fichiers gardent leur chemin complet (un projet déplacé seul les retrouve) ; le dossier d'enregistrement (`saved_in`) permet de retrouver ceux qui ont suivi le projet (`../vidéos`, autre disque, autre système). En mémoire, tous les chemins sont complets ; un parcours générique des dataclasses (`map_paths`) traite tout champ `Path`, présent ou à venir. |
| **Dossier de ffmpeg placé en tête du PATH du processus** (`encoders/tools.py`) | `bdmvkit` cherche ffmpeg et ffprobe lui-même (`shutil.which`, et une substitution de nom fragile) : passer un chemin à nos seuls appels ne suffirait pas. Le dossier choisi est donc mis en tête du PATH — nos appels, ceux de la bibliothèque et les programmes lancés emploient le même exécutable — puis retiré ou remplacé proprement (repère `BDSTYLER_TOOLS_DIR`). |
| **Préférences en JSON hors de Qt** (`core/settings.py`) | Lisibles sans l'interface (outils en ligne de commande, essais), installation portable par `BDSTYLER_CONFIG_DIR` ; un fichier illisible ne bloque jamais le démarrage. La géométrie des fenêtres reste dans `QSettings`, propre à Qt. |
| **Interfaces `BdmvWriter` / `IsoBackend` / (futur) `Muxer`** | Les outils Blu-ray sont jeunes ou archivés (voir BLURAY_MENUS) : on doit pouvoir en changer sans toucher à l'application. *Confirmé par le spike* (option D). |
| **Frontière « plan neutre » (`DiscPlan`)** entre l'application et les bibliothèques de disque | Le spike l'a déjà pratiquée (`plan.json` + PNG) : la moitié BDStyler (modèles, rasterisation Qt) ne connaît pas `bdmvkit`, la moitié bibliothèque ne connaît pas Qt. Le plan porte des numéros BD, des actions résolues et des images — rien d'autre. |
| **`bdmvkit` / `udfkit` en extras optionnels, épinglés avec hash** | Bibliothèques jeunes (un mainteneur, API `bdmvkit` déclarée expérimentale) : le cœur reste « Qt seulement » et le remplacement d'un backend ne touche qu'un adaptateur. Pur Python, sans dépendance : import direct possible. |
| **Application autonome par PyInstaller, en dossier** (`tools/build_app.py`) | Un `BDStyler.exe` qui démarre sans Python installé. Un dossier plutôt qu'un fichier unique : démarrage immédiat (rien à décompresser) et bibliothèques Qt laissées en fichiers distincts, remplaçables par l'utilisateur. PyInstaller est un outil de fabrication seulement (extra `package`, épinglé avec empreintes, jamais importé par BDStyler). `bdmvkit` et `udfkit` sont chargés par `importlib` au moment de compiler : PyInstaller ne les voit pas seul, d'où `--collect-submodules` et `--copy-metadata` (un test vérifie que la liste `DISC_MODULES` couvre chaque appel). **ffmpeg n'est pas embarqué** : la licence d'une build avec libx264 est la GPL, et celle de BDStyler n'est pas choisie ; l'utilisateur l'installe et le désigne dans les Préférences. |
| **Auto-test intégré à l'application** (`BDStyler --self-test rapport.json`, `gui/self_test.py`) | Une fabrication peut réussir alors qu'il manque un module chargé à la demande, un greffon Qt (images JPEG, WebP, TIFF) ou une traduction : seule l'application lancée pour de bon peut le dire. L'auto-test n'affiche rien, n'écrit que son rapport JSON, et `build_app.py` le juge (application autonome, versions embarquées, plate-forme Qt native). Si Windows refuse de lancer l'exécutable non signé, l'application est déclarée « fabriquée, mais non vérifiée » : on ne contourne jamais Smart App Control. |
| **Traductions gettext lues en Python** (`i18n.py`, catalogues `.po`) plutôt que `QTranslator` / Qt Linguist | Les messages naissent aussi hors de Qt (`models/`, `core/`, `bdmv/`, `encoders/`, fil de travail) : un mécanisme de la bibliothèque standard les traduit partout. Les `.po` sont lus au démarrage et compilés en mémoire au format `.mo` pour `gettext.GNUTranslations` : ni Babel, ni `msgfmt`, ni fichier binaire versionné ; Poedit et les outils gettext les éditent. Le français reste dans le code (les tests le lisent), l'anglais est un catalogue. Règles : des champs nommés (`{count}`) que le traducteur peut déplacer, `trn()` pour tout pluriel (règle du catalogue, `Plural-Forms`), des phrases entières (jamais « texte » + variable : l'ordre des mots change d'une langue à l'autre), et le code ne compare jamais un texte traduit (le résumé d'import compte par symbole, les barres d'outils gardent un identifiant fixe). Un test exige des catalogues à jour et complets, un autre parcourt l'interface en anglais à la recherche d'un reste de français ; il a trouvé trois compositions qui avaient échappé à l'extraction. Le nom d'un projet neuf, du menu principal ou d'un chapitre créé est pris dans la langue de l'interface *au moment de la création* : ce sont ensuite des données. Changer de langue prend effet au démarrage suivant (pas de retraduction à chaud des fenêtres ouvertes). |
| **Installation vérifiée avant de fabriquer** (fichiers du `RECORD`) | Sur la machine d'essai, deux fichiers de PyInstaller ont disparu après une installation vérifiée par empreintes (cause non identifiée, ni Defender ni Smart App Control), et PyInstaller a échoué sur une assertion obscure. `importlib.metadata` ne le montre pas (`Distribution.files` omet les fichiers absents) : `build_app.py` relit le `RECORD` de PyInstaller, `bdmvkit` et `udfkit` et demande une réinstallation si un fichier manque. |
| **Post-traitement des ATS maison** (`bdmv/ats.py`) | ffmpeg écrit des ATS sans rapport avec le temps (constaté, mesuré). Le correctif du spike (ATS = PCR interpolé) est intégré : **en flux** (deux passes, mémoire constante : un clip de plusieurs dizaines de Gio ne se charge jamais), **idempotent** (relancer répare une écriture interrompue), bits de copie conservés. Reste à l'éprouver sur platine. |
| **Progression et annulation par rappels Python** (`tasks.TaskContext`) | Les écrivains ne connaissent ni Qt ni les signaux : ils reçoivent `progress(message, fraction)` et `cancel()` ; chaque rapport est aussi un point d'annulation. `gui/compile_dialog.py` traduit ces rappels en signaux (débit limité à 10 par seconde, sans perdre un changement d'étape) ; l'annulation est un `threading.Event`. |
| **Encodage des films par notre propre appel à ffmpeg**, commande identique à celle de `bdmvkit.encode.encode_clip` | `encode_clip` est un `subprocess.run` bloquant : ni progression, ni arrêt avant la fin d'un encodage de plusieurs heures. `BdmvkitWriter` construit la même commande à partir des fonctions de `bdmvkit.encode` (`video_args`, `audio_args`, `fit_filter`) et des PID de `bdmvkit.formats`, puis la lance par `encoders/ffmpeg.py` (`-progress pipe:1`). Un test exécute le vrai `encode_clip` de la version épinglée, `subprocess.run` simulé, et compare les deux commandes : une mise à jour de `bdmvkit` qui changerait ses réglages le fera échouer. Seul écart voulu : les flux désignés par leur index absolu (`0:2`), ce qui écarte les images de couverture. |
| **Processus lancés par `encoders/runner.py`** | Liste d'arguments, aucune entrée standard, pas de console sous Windows ; sortie lue ligne à ligne dans un fil, erreurs vidées par un autre (un tube plein ne bloque jamais l'outil) ; `cancel` consulté toutes les 0,1 s ; `terminate` puis `kill` ; une exception du rappel arrête aussi le programme. Mesuré : un encodage 1080p d'une heure s'arrête en moins d'une seconde. |
| **Nettoyage limité à ce que la compilation a créé** (`core/pipeline.py`) | En cas d'échec ou d'annulation, on retire `BDMV/`, `CERTIFICATE/` et le dossier de travail — seulement si la sortie était vide ou absente au départ —, le dossier s'il a été créé, l'image et ses compagnons (`.sha256`, `.manifest.json`) qui n'existaient pas avant. Jamais rien d'autre. Si seule l'image ISO échoue, le dossier complet reste : des heures d'encodage ne se jettent pas pour un disque plein. |
| **Préparation dans le fil de l'interface, exécution dans un `QThread`** | Les peintres (`QPixmap`) imposent de rasteriser les menus dans le fil de l'interface ; `prepare` le fait (quelques dixièmes de seconde) et rend un `CompileJob` de données immuables : le projet peut changer ensuite sans effet. `CompileWorker` est un `QThread` dont `run` exécute `execute` — rien n'est déplacé d'un fil à l'autre — et ses signaux arrivent dans le fil de l'interface par file d'attente. |
| **La boîte de compilation ne se ferme pas pendant le travail** | Échap ou la croix demandent s'il faut interrompre : des heures d'encodage ne se perdent pas sur une touche. La fenêtre principale refuse de quitter tant qu'une compilation tourne. |
| **Notre propre encodeur PGS** (`bdmv/pgs.py`) plutôt que `bdmvkit.pgs` | L'API de `bdmvkit` reste confinée à l'écrivain, et l'écrivain natif à venir en aura besoin. Il est jugé par **deux décodeurs indépendants** : `bdmvkit.pgs.decode` (tests unitaires) et celui de ffmpeg, qui affiche nos sous-titres au bon instant sur le clip gravé (tests d'intégration) ; libbluray liste la piste. Choix notables : une composition vide à 0 s ouvre le flux (ffmpeg ramène chaque entrée à 0 : sans elle, tout serait décalé), 0,2 s au moins entre deux compositions, objet recadré d'au moins 8 × 8, segments d'au plus 0xFFEF octets (chaque PES reste borné : un segment plus long a fait perdre ses sous-titres à une platine, QUALIFICATION §5), horodatage PTS/DTS du modèle de décodeur comme tsMuxeR — décodage commencé le temps d'effacer le plan (64,8 ms) et de transférer la fenêtre avant l'affichage ; sans DTS, une platine n'a montré qu'un éclair des sous-titres à gros objet et des suivants (QUALIFICATION §5). |
| **Sous-titres dessinés par Qt dans le fil de travail** | `QImage` + `QPainter` + `QFont` sont permis hors du fil de l'interface (un test compare octet pour octet un rendu fait dans un fil) : 1 500 sous-titres se rendent pendant la compilation, avec progression et annulation, sans geler l'interface. Le contour vient du texte noir **décalé dans seize directions** (≈ 3 ms par écran, contre ≈ 26 ms pour un vrai tracé de contour). Une plateforme sans police (« offscreen ») est refusée explicitement : jamais de sous-titres vides en silence. |
| **Sous-titres qui se chevauchent fusionnés en écrans** (`subtitles.screens`) | Un flux PGS n'affiche qu'une composition à la fois : pendant un chevauchement, les deux textes sont dessinés ensemble (le plus récent au-dessus, comme libass) ; les écrans de moins de 0,2 s sont écartés, sans clignotement. |
| **Pistes de sous-titres désignées par leur rang** | Un fichier SRT n'a pas de flux dans la source : les opérations (cocher, ordonner, langue, au lancement) visent un rang ; la règle « ce que devient la piste » (`plan.subtitle_source_for`) est la même pour le panneau et pour le plan (un test le vérifie). |
| **Pièges de navigation signalés, pas cachés** | Avec `bdmvkit`, un titre démarre avec *sa* piste « au lancement » sauf si le bouton qui le lance a choisi les pistes, et un « Choisir l'audio » sans sous-titres les coupe dans libbluray : le plan l'annonce bouton par bouton (`action.subtitle_choice_reset`, `action.audio_clears_subtitles`) plutôt que de promettre ce que le disque ne fera pas. |
| **Sortie vide obligatoire ; dossier de travail caché *dans* la sortie** | On n'écrit jamais dans un dossier qui contient déjà quelque chose. Les clips encodés sont créés sur le même volume que le disque (déplacement instantané vers `BDMV/STREAM`, pas de doublon de dizaines de Gio) et le dossier de travail est supprimé à la fin, sauf s'il a été fourni par l'appelant. |
| **Un élément décoché « Visible » n'est ni dessiné ni gravé** | Un bouton masqué est écarté du plan (ni image, ni sélectionnable) et les voisins qui le visaient deviennent « ne bouge pas » ; un avertissement le signale. |
| **Mode « brouillon » explicite** (`WriteOptions.draft`) | L'encodage rapide produit du H.264 Baseline, non conforme : réservé aux essais, jamais par défaut, et le résultat porte un avertissement. |
| **L'ordre des pistes audio cochées fait leur numéro sur le disque** ; pas de case « par défaut » | Les actions « Choisir la piste audio n » visent ce numéro. `bdmvkit` ne connaît qu'*une* piste par défaut pour tout le disque (la première marquée, appliquée au lancement) : une case par titre aurait promis ce qu'il ne fait pas. La première piste est celle par laquelle un lecteur commence en général. |
| **Au moins une piste audio cochée** | Sans piste cochée, le plan reprendrait d'office la première du fichier : on refuse plutôt de décocher la dernière, avec un message. |
| **Tableaux relus après leur signal, jamais pendant** (`QTimer.singleShot(0, …)`) | Reconstruire un `QTableWidget` dans son propre `itemChanged` détruit l'élément encore en cours d'édition : la relecture du modèle est différée d'un tour de boucle. |

## 4. Flux d'une modification

```text
souris / panneau ─▶ operations.* ─▶ undo_stack.push(Command)
                                      └▶ Command.redo()
                                           └▶ ProjectDocument.apply_*()   ← seule mutation du modèle
                                                └▶ signal (elementChanged, menuChanged…)
                                                     ├▶ MenuScene   : item.sync_from_model()
                                                     ├▶ Properties  : refresh() sans reconstruction
                                                     └▶ ProjectTree : reconstruction (légère)
```

Ce qui se passe quand on supprime un bouton (`RemoveElementsCommand`) : les voisins de navigation qui le
visaient sont effacés, le bouton par défaut est réinitialisé ; `undo` restaure tout à l'identique.

## 5. Compilation (✅ chaîne de bout en bout, depuis l'interface, sous-titres compris · 🔜 remux)

```text
Project ─▶ validate_project ─▶ compile_project ─▶ DiscPlan (numéros BD, destinations)          ✅
   ├─ analyse     : ffprobe → MediaInfo → bdmv.compliance (verdict par flux)                ✅
   │                (AC-3 conforme copié ; vidéo toujours ré-encodée : le remux est 🔜)
   ├─ menus       : gui.menu_raster (fond + 3 états/bouton → PNG)                           ✅
   │                (la palette ≤ 255 couleurs et le flux IG sont faits par bdmvkit)
   ├─ titres      : ffmpeg → H.264 High@4.1 + AC-3 → .m2ts (+ chapitres)                    ✅ commande de bdmvkit,
   │                (encoders/ffmpeg.py : -progress, arrêt immédiat ; part ∝ durée)            lancée par nous
   ├─ sous-titres : SRT / texte de la vidéo → écrans → images (Qt) → PGS (bdmv/pgs.py)       ✅
   │                (PGS de la vidéo recopiés ; produits avant l'écriture, dans le fil de travail)
   └─ BdmvWriter  : index.bdmv · MovieObject.bdmv · MPLS · CLPI · BACKUP/ · CERTIFICATE/    ✅ bdmvkit
                       ├─▶ bdmv/ats.py : réécriture des ATS d'après les PCR (chaque .m2ts)  ✅
                       └─▶ IsoBackend  : image UDF 2.50 + manifeste + relecture             ✅ udfkit
```

`core/pipeline.py` orchestre le tout ; c'est ce qu'emploie la boîte « Compiler le disque » :

```python
writer, iso = default_writer(), default_iso_backend()
assessment = assess(project, writer=writer, iso_backend=iso)     # gravable ? que manque-t-il ? (instantané)
settings = CompileSettings(disc_dir, iso_path, draft=False)      # check_outputs(settings) : sorties libres ?
job = prepare(project, settings, render_assets=render_menu_assets,
              writer=writer, iso_backend=iso)                    # fil de l'interface : plan + images (Qt)
report = execute(job, progress=..., cancel=...)                  # fil de travail : disque, ATS, ISO
report.outcome, report.message, report.disc_dir, report.iso      # SUCCEEDED / CANCELLED / FAILED
```

Progression globale : 90 % pour le dossier (dont 80 % d'encodage des films, au prorata de leurs durées, puis
l'écriture par `bdmvkit` et la correction des ATS), 10 % pour l'image ISO. La chaîne du paquet a été validée de
bout en bout avec des juges logiciels indépendants (SPIKE_BDMVKIT §12) ; restent à prouver, **sur platine**, la
navigation des menus et l'horodatage du flux IG (SPIKE_BDMVKIT §7).

## 6. Écarts avec le cahier des charges (détail dans BLURAY_MENUS §3)

| Cahier des charges | Constat | Conséquence |
| --- | --- | --- |
| `genisoimage` / `mkisofs` → **UDF 2.50** | `genisoimage` écrit de l'UDF **1.02** en pont Joliet | Interface `IsoBackend` ; **`udfkit` retenu** (spike : UDF 2.50 + métadonnées, relu par libbluray et Windows) ; `genisoimage` = repli signalé « non conforme » |
| tsMuxeR → `.m2ts`, `.mpls`, `.clpi` | Vrai, **sans menus** ; dépôt **archivé** | Réservé aux titres ; ne pas en faire une dépendance structurante |
| `index.bdmv` / `MovieObject.bdmv` via « libbluray » | libbluray **lit**, elle n'écrit pas | Écriture native ou `bdmvkit` ; libbluray sert d'oracle de test |
| Meta tsMuxeR avec `text-align` | Non documenté | Retiré des gabarits prévus |
| Cadences 25 / 29.97 « conformes » | En BD, elles se codent en 1080i (25p / 29.97p non natifs) | Traité par `bdmv/compliance.py` (25p et 29.97p en 1080 : « à convertir ») |
| Arborescence `src/gui/`… | `src/bdstyler/gui/`… | Voir §2 |

## 7. Qualité et tests

* `pytest` : **983 tests** sans écran, dont **6 lents** (`--run-slow`) — modèles, sérialisation (erreurs
  localisées, tuples), E/S projet, navigation automatique, commandes d'annulation, scène, **vraies
  interactions souris** (déplacement et redimensionnement par poignée via `QTest`), simulation, fenêtre
  principale pilotée de bout en bout, et pour le disque : plan (numérotation, chapitres décalés, boutons
  masqués, avertissements, JSON), ATS (flux synthétiques, bouclage modulo 2³⁰, annulation puis reprise),
  adaptateur `bdmvkit` *simulé* (ce qu'il demande à la bibliothèque, erreurs, annulation, nettoyage), image
  ISO avec le vrai `udfkit`, rasterisation, cohérence des extras (`pyproject.toml` ↔ `requirements-disc.txt`) ;
  pour l'analyse : traduction de réponses ffprobe enregistrées (champs « N/A », niveaux, image de couverture),
  erreurs et délais de ffprobe, règles de conformité (une par cas), import et nouvelle analyse dans l'interface
  (une seule étape d'annulation), et un vrai MKV fabriqué par ffmpeg puis analysé.
  Pour la compilation : le lanceur de processus avec de **vrais processus** (ordre des lignes, UTF-8, tube
  d'erreurs saturé, aucun shell, arrêt à l'annulation même sans sortie, `kill` après le délai de grâce), la
  lecture de `-progress` et de vrais encodages ffmpeg (un encodage 1080p d'une heure arrêté en moins d'une
  seconde), la commande d'encodage de l'écrivain — **comparée à celle du vrai `encode_clip`** —, l'orchestration
  (enchaînement, parts de progression, nettoyage qui ne touche jamais à un fichier étranger) et la boîte
  « Compiler » avec un vrai `QThread` (réglages, vérifications, annulation, Échap, défaut du programme, refus
  de quitter).
  Pour les sous-titres : lecture SRT (variantes de minutage, encodages, styles, `{\anN}`, blocs ignorés),
  fusion des chevauchements, langues devinées, plan (sources, numérotation, piste au lancement, pièges des
  boutons, règle commune avec le panneau), encodeur PGS relu par `bdmvkit.pgs` (palette, recadrage, plages,
  compositions, segments découpés), rendu Qt (placement, styles, coupure des lignes, **fil de travail
  identique octet pour octet**), production dans la compilation (une extraction par fichier, annulation,
  rendu en panne refusé), commande de l'écrivain **comparée à `encode_clip(sups=…)`**, extraction réelle d'une
  piste SRT et d'une piste ASS par ffmpeg, panneau « Titre ». La plateforme « offscreen » n'ayant aucune police,
  `tests/conftest.py` en charge une vraie (Arial, DejaVu Sans…).
  Pour les finitions : préférences (emplacement par système, lecture tolérante, écriture atomique, échec
  d'écriture), dossier de ffmpeg dans le PATH (placé, remplacé, retiré sans toucher au PATH de l'utilisateur),
  outils (sous-dossier `bin`, version et libx264, programme qui ne se lance pas, vrai ffmpeg), projets
  déplaçables (projet déplacé seul, avec ses vidéos, avec un dossier voisin, venu d'un autre système, ancien
  schéma ; recherche par nom qui préfère les mêmes dossiers parents), vidéo introuvable refusée avant
  l'encodage, boîte « Préférences », projets récents, fichiers retrouvés à l'ouverture, icône, boutons de Qt
  en français. Les essais qui compilent le projet d'exemple lui fournissent de vrais fichiers
  (`sample_media`).
  Pour l'application autonome : extra `package` ↔ `requirements-package.txt` (empreintes, marqueurs de
  plate-forme, **dépendances déclarées toutes présentes** puisque l'installation se fait en `--no-deps`),
  fichier `.ico` relu par Qt, auto-test (installation complète, module manquant nommé, traductions, icône ou
  format d'image absents, fenêtre en panne, aiguillage de `--self-test`, et liste `DISC_MODULES` comparée aux
  `import_module` de `src/`), arguments de PyInstaller, ressource de version **relue par PyInstaller**,
  licences recopiées et manques signalés, contrôles du dossier, lancement de l'auto-test (le vrai
  `python -m bdstyler --self-test`, programme absent, refusé par Windows, muet, sans rapport), installation
  abîmée repérée avant de fabriquer, catalogues embarqués et langues annoncées par l'auto-test, dossiers
  « lecture seule » d'une fabrication précédente effacés.
  Pour les traductions : lecture des `.po` (erreurs situées à la ligne), catalogue compilé relu par
  `gettext`, pluriels (règle anglaise du catalogue, règle française de la source), entrées floues, vides ou
  obsolètes ignorées, choix de la langue, extraction (appels non littéraux signalés) et fusion, catalogues
  du dépôt **à jour et complets**, et l'interface **parcourue en anglais** (fenêtre, formulaires de chaque
  élément, panneau « Titre », Préférences, « Compiler ») : aucun reste de français.
* **Tests d'intégration** (`tests/integration/`, marqueur `integration`) : la chaîne complète avec les vrais
  ffmpeg, `bdmvkit` et `udfkit` (≈ 10 s, ignorés si l'un manque), dont la compilation par `core.pipeline` avec
  sa progression réelle et une **annulation réelle** en cours d'encodage (rien ne reste), et un film portant
  une piste SRT et une piste PGS, plus un fichier SRT : les trois flux PGS sont dans le clip (PID 0x1200 à
  0x1202) et **le décodeur de ffmpeg affiche chaque piste à son instant, et seulement alors**. Avec `--run-slow`
  (ou `BDSTYLER_RUN_SLOW=1`), des films de 3 min 05 sont encodés pour que **libbluray** (via `ffprobe bluray:`)
  liste et ouvre le dossier et l'image, et voie la piste de sous-titres : sa liste de titres ignore les
  PlayLists de moins de 180 s.
* `ruff` (lint + format, 100 colonnes) : sans erreur sur `src`, `tests`, `spikes` et `tools` (les scripts du spike
  bénéficient d'une tolérance `E501` / `RUF059` dans `pyproject.toml`).
* **`mypy` (strict, configuration dans `pyproject.toml`)** : aucune erreur sur les 68 fichiers de
  `src/bdstyler`, vérifié par l'intégration continue depuis le 2026-12-03. Le premier passage a relevé 33
  erreurs, corrigées sans changement de comportement (dont une méthode `actions()` qui masquait celle de
  `QWidget`). Les stubs de PySide6 6.12 demandent le format de `QImage.save` en octets, que Qt refuse à
  l'exécution : deux `type: ignore[call-overload]` commentés. La machine d'essai ne peut toujours pas lancer
  mypy : une stratégie de contrôle d'application Windows refuse ses bibliothèques compilées.
* **Intégration continue** (`.github/workflows/ci.yml`, GitHub Actions, Windows x64) : à chaque push sur
  `main` et à chaque pull request, ruff, `tools/i18n.py check` et pytest sous Python 3.11 et 3.15 (sans
  ffmpeg : tests d'intégration ignorés), mypy strict (mypy 2.4.1 épinglé), puis `tools/build_app.py`
  (application fabriquée et vérifiée par son auto-test, jamais mise en ligne).
* Aucune compatibilité matérielle n'est affirmée : le disque du spike n'a été lu que par des logiciels (libbluray,
  Windows, analyseurs écrits pour l'occasion) — voir SPIKE_BDMVKIT §2.

Lancer les contrôles :

```powershell
.\.venv\Scripts\python -m pip install -e ".[dev,disc]"          # ou : pip install --require-hashes --no-deps -r requirements-disc.txt
.\.venv\Scripts\python -m pytest                                # --run-slow : ajoute la lecture par libbluray
.\.venv\Scripts\ruff check src tests spikes tools
.\.venv\Scripts\ruff format --check src tests spikes tools
.\.venv\Scripts\python -m mypy        # sur une machine qui l'autorise ; la CI le lance à chaque push
```

## 8. Licence (décision ouverte)

Aucune licence n'est posée dans le dépôt, publié sur GitHub le 2026-12-03 sans licence : le droit d'auteur
s'applique par défaut (lire le code, oui ; le réutiliser, le modifier ou le redistribuer, non). **Le choix
revient au mainteneur** ; sans licence, « open source » n'est pas acquis. Éléments pour décider :

* PySide6 : LGPL ; ffmpeg, tsMuxeR : appelés en **sous-processus**, ce qui n'impose rien au code de BDStyler
  (à revoir si on redistribue un binaire ffmpeg : sa licence dépend de la build) ;
* `bdmvkit` : LGPL-3.0-or-later (usage « dans des programmes sous toute licence », modifications de la
  bibliothèque restant LGPL) ; `udfkit` : Apache-2.0. Ils sont désormais **importés dans le processus** de
  BDStyler, mais seulement s'ils sont installés (extras facultatifs, bibliothèques remplaçables par une simple
  installation `pip`) : conséquences à faire valider par le mainteneur avant publication ;
* DVDStyler (dont BDStyler s'inspire) est sous GPL ; rien n'oblige à la même licence tant qu'on ne reprend pas son code.
* **Application autonome** (`tools/build_app.py`) : elle embarque Python (PSF-2.0), PySide6/Qt et shiboken6,
  `bdmvkit`, `udfkit` et le chargeur de PyInstaller (GPL avec exception : sans obligation pour
  l'application), mais pas ffmpeg. Le script recopie les textes de licence livrés dans `licences/`, avec un
  inventaire. **Manque** : les paquets PySide6 et shiboken6 déclarent « LGPL-3.0-only OR GPL-2.0-only OR
  GPL-3.0-only » mais ne livrent que le renvoi à la licence commerciale de Qt — joindre le texte de la licence
  retenue avant toute diffusion. Les bibliothèques Qt restent des fichiers distincts (`_internal/PySide6`),
  remplaçables par l'utilisateur.

## 9. Feuille de route proposée

1. ✅ **Spike disque jouable** (2026-12-02) : `bdmvkit` + `udfkit` dans un venv isolé ; un projet de 2 titres,
   2 menus et 9 boutons → dossier `BDMV/` + ISO, relus par libbluray 1.5.1, Windows et des analyseurs
   indépendants (109 contrôles). **Option D confirmée** ; trois conditions avant toute promesse de
   compatibilité : ATS (correctif prêt), DTS du flux IG (non résolu), lecture sur platine. Voir SPIKE_BDMVKIT.md.
2. ✅ **Du projet au disque, dans le paquet** (2026-12-02) : `bdmv/plan.py` (`DiscPlan`, `compile_project`),
   `gui/menu_raster.py` (rasterisation promue du spike), `bdmv/backend.py` (`BdmvWriter`) et
   `bdmv/bdmvkit_writer.py` (`BdmvkitWriter`), `bdmv/ats.py`, `encoders/iso.py` (`IsoBackend`,
   `UdfkitBackend`), `tasks.py`, extras `bdmvkit` / `udfkit` / `disc` épinglés avec hash — 156 tests de plus,
   et un disque identique à celui du spike (`validate_pipeline.py` : 109 / 109, libbluray). Branché à
   l'interface à l'étape 5.
3. ✅ **Analyse des vidéos** (2026-12-02) : `encoders/ffprobe.py`, `bdmv/compliance.py` (règles BD-ROM de
   niveau B/C, BLURAY_MENUS §8), `core/media_import.py` ; import, nouvelle analyse et rapport dans l'arbre du
   projet ; AC-3 conforme copié ; avertissements de conversion. **Reste** : remux vidéo (encodeur maison
   avec `-c:v copy`, voir SPIKE §12), copie DTS (type de flux à vérifier), désentrelacement.
4. ✅ **Panneau « Titre »** (2026-12-02) : éditeur de chapitres (saisie, automatique, reprise du fichier),
   choix et ordre des pistes audio, langue, fin de lecture, traitement de la vidéo — `gui/title_panel.py`,
   `gui/chapter_editor.py`, `core/tracks.py`, opérations annulables dans `gui/operations.py`.
5. ✅ **Compilation depuis l'interface** (2026-12-02) : `encoders/runner.py` (processus annulable),
   `encoders/ffmpeg.py` (`-progress`), encodage des films par notre propre appel à ffmpeg (commande de
   `bdmvkit` vérifiée par un test), `core/pipeline.py` (vérifier, préparer, exécuter, nettoyer),
   `gui/compile_dialog.py` (`QThread`, progression, temps restant, journal, annulation) et l'action
   « Compiler le disque… ». **Reste** : vignettes vidéo, annulation pendant l'écriture du dossier par
   `bdmvkit` (bloquante). (Dossier de ffmpeg : fait à l'étape 8.)
6. ✅ **Sous-titres** (2026-12-02) : `subtitles.py` (SRT), `gui/subtitle_raster.py` (rendu Qt hors du fil de
   l'interface), `bdmv/pgs.py` (encodeur PGS, jugé par `bdmvkit.pgs` et par le décodeur de ffmpeg),
   extraction des pistes texte de la vidéo (`encoders/ffmpeg.py`), pistes PGS recopiées, piste au lancement,
   panneau « Titre » ; le plan signale les choix de sous-titres qui ne tiennent pas et le `SET_STREAM` audio
   seul. **Reste** : sous-titres image DVD/DVB, styles ASS, style réglable, drapeau « forcé ».
7. 🟡 **Qualification matérielle** — *disque prêt* (2026-12-02) : `tools/make_qualification_disc.py` fabrique un
   disque qui se décrit lui-même (titre, chapitre et temps incrustés, une tonalité par piste audio, sous-titres
   qui annoncent leur heure), le contrôle par logiciel et produit une fiche de test ; la grille à dérouler
   devant la platine est dans [QUALIFICATION.md](QUALIFICATION.md). **Reste** : la séance sur platine, puis selon
   ses résultats : PES IG / PG écrits par nous (DTS), exécution des menus
   HDMV par un lecteur complet ; résultats à consigner dans `docs/`.
8. 🟡 **Finitions** — *en cours* (2026-12-03) : ✅ projets déplaçables (chemins relatifs, fichiers retrouvés,
   vidéos introuvables refusées avant l'encodage), ✅ projets récents, ✅ préférences (dossier de ffmpeg),
   ✅ icône, ✅ boutons standard de Qt en français, ✅ **application autonome** (PyInstaller 6.22.3, accepté
   le 2026-12-03 : `tools/build_app.py`, auto-test `--self-test`, fabriquée et vérifiée sous Windows ARM64),
   ✅ **traductions** (2026-12-03) : interface en français et en anglais, langue au choix dans les
   Préférences (`i18n.py`, `locale/en.po`, `tools/i18n.py`), catalogues embarqués dans l'application,
   ✅ **publication** (2026-12-03) : dépôt public sur GitHub, version 0.1.0, intégration continue (tests sous
   Python 3.11 et 3.15, typage strict par mypy, application Windows x64 fabriquée et vérifiée par son
   auto-test).
   **Reste**, avant de diffuser l'application : licence, texte LGPL/GPL de Qt, signature de code,
   installateur, et des fabrications macOS et Linux (jamais essayées) ; sous Windows x64, l'application n'a
   connu que son auto-test. La traduction anglaise est relue par son seul auteur : une relecture par un
   anglophone reste à faire.
