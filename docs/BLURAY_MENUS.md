# Menus Blu-ray interactifs : ce qui est vérifié, ce qui reste à valider

> Rédigé le 2026-12-02. Objet : répondre à la question « comment générer proprement les menus
> interactifs Blu-ray (flux IGS, clip `.m2ts` de menu, `index.bdmv`, `MovieObject.bdmv`) en Python pur
> ou avec des bibliothèques existantes ? », **en séparant ce qui a été lu dans des sources de ce qui
> relève de l'hypothèse**.
>
> **Mise à jour après le spike (même jour)** : un disque complet a été produit et relu par plusieurs
> juges indépendants ; résultats, mesures et limites sont dans [SPIKE_BDMVKIT.md](SPIKE_BDMVKIT.md).
> Les passages concernés ci-dessous sont marqués « **Spike** ».

## 0. Réponse courte

1. **Oui, c'est faisable en Python pur.** Les fichiers de navigation sont petits et leur structure est
   documentée : `index.bdmv` et `MovieObject.bdmv` tiennent en quelques dizaines de lignes, le flux
   IGS (segments `ICS`/`PDS`/`ODS`/`END` + RLE) en quelques centaines. Une bibliothèque pure Python qui
   fait exactement cela **existe** : [`bdmvkit`](https://github.com/kajisho5/bdmvkit) (LGPL-3.0-or-later).
   Elle est **très récente** (premiers commits le 2026-10-11, 25 commits, un mainteneur, 3 étoiles) et
   son contrat déclare ses outils `EXPERIMENTAL`. **Le spike l'a mise à l'épreuve** : un projet BDStyler
   (2 titres, 2 menus, 9 boutons) est devenu un disque complet que libbluray 1.5.1 lit, que mon lecteur
   indépendant juge conforme au projet (109 contrôles) et dont l'ISO est lue par Windows — voir
   [SPIKE_BDMVKIT.md](SPIKE_BDMVKIT.md). **Aucun test sur platine n'a été possible.**
2. **libbluray ne sert pas à écrire** : ses sources n'exposent que des analyseurs, une machine virtuelle
   HDMV et des décodeurs. Elle est précieuse pour **valider** ce qu'on produit.
3. **tsMuxeR ne sait pas faire de menus** (aucun code IG dans ses sources) et son dépôt est **archivé**
   depuis le 2025-04-21. Il reste utile pour muxer les titres.
4. **`genisoimage` / `mkisofs` ne produisent pas d'UDF 2.50** (UDF 1.02 en « pont » avec Joliet). Le
   cahier des charges est donc à corriger sur ce point (§3). Le seul candidat open source trouvé qui
   annonce « UDF 2.50 avec partition de métadonnées » à partir d'un dossier est
   [`udfkit`](https://github.com/kajisho5/udfkit) (Apache-2.0, même auteur, même jeunesse).
   **Spike** : l'annonce est confirmée par une analyse indépendante des structures UDF ; l'image est
   relue à l'identique par le pilote UDF de Windows et par libbluray ; les fichiers de plus de 4 Gio sont
   exacts ; la mémoire reste constante (21 Mio de pic pour une image de 6,4 Go).
5. **Recommandation** (§6), **confirmée par le spike** : isoler tout cela derrière deux interfaces
   (`BdmvWriter`, `IsoBackend`) et partir de `bdmvkit` + `udfkit`. Deux risques matériels ressortent
   néanmoins : les **ATS** écrits par ffmpeg (corrigeables en ~40 lignes de Python, correctif validé) et
   l'**horodatage du flux IG** (pas de DTS : à régler avec un multiplexeur maison ou à éprouver sur
   platine). Tant qu'aucune platine n'a lu un disque, ne rien promettre côté compatibilité matérielle.

## 1. Méthode et niveaux de preuve

| Niveau | Signification |
| --- | --- |
| **A** | Lu dans un **code source** (cdrkit, tsMuxeR, bdmvkit, udfkit) ou une page de manuel officielle. |
| **B** | Lu dans une **documentation tierce** (wiki communautaire, Wikipedia, README). |
| **C** | **Connaissance générale du format**, non confirmée par une lecture ici. |
| **D** | **Exécuté et mesuré** pendant le spike (disque produit, relu par libbluray, par Windows et par des lecteurs indépendants). |

Limites rencontrées :

* Les sources de libbluray sur `code.videolan.org` sont protégées par Anubis (défi anti-bot) : **non
  contourné** (une tentative via le navigateur intégré a d'ailleurs été refusée par le garde-fou de
  l'outil, à juste titre). Elles ont été lues sur le miroir public de Debian (`sources.debian.org`,
  libbluray 1:1.5.0-3) par un agent de consultation, qui a cité les lignes utiles.
* **Qui a lu quoi** : le code de `bdmvkit` (`hdmv.py`, `nav.py`, `igs.py`) et les pages du wiki
  communautaire ont été **relus directement**. Les constats sur cdrkit (`udf.c`), tsMuxeR, `udfkit`, `oscdimg`,
  `pycdlib`, `mkudffs` viennent de **lectures déléguées** à des agents de consultation web, qui ont cité
  les lignes pertinentes ; elles n'ont **pas été relues ligne à ligne** ici. Les versions, dates et nombres
  d'étoiles sont ceux affichés par les pages au 2026-12-02.
* Les §2 à 9 ont été rédigés **avant** le spike ; celui-ci a ensuite produit et relu un disque (niveau
  **D**). **Aucune lecture sur platine** n'a eu lieu : aucune affirmation de compatibilité matérielle
  n'est faite.

## 2. Anatomie d'un disque HDMV interactif

```
BDMV/
├─ index.bdmv            table des « titres » : First Playback, Top Menu, titres 1..N
├─ MovieObject.bdmv      objets film : listes de commandes de navigation (12 octets chacune)
├─ PLAYLIST/00000.mpls   PlayLists : suites de PlayItems + marques de chapitre
├─ CLIPINF/00000.clpi    info de clip : programme, flux, EP_map (points d'accès)
├─ STREAM/00000.m2ts     clips : paquets de transport de 192 octets
├─ AUXDATA/ BDJO/ JAR/ META/   (BD-J, polices, vignettes : non utilisés en HDMV simple)
└─ BACKUP/               copies de index, MovieObject, PLAYLIST, CLIPINF
CERTIFICATE/ (+ BACKUP/)
```

Chaîne de navigation d'un menu :

```
index.bdmv ─ First Playback ─▶ MovieObject n ─ PLAY_PL ─▶ PlayList (clip de menu .m2ts)
                                                              │  contient : vidéo de fond (+ audio)
                                                              │             + flux IG (boutons)
bouton validé ─▶ commandes du bouton (JUMP_TITLE, JUMP_OBJECT, SET_STREAM…) ─▶ autre objet / titre
```

**Patron retenu** (celui de `bdmvkit/nav.py`, niveau A) : *chaque menu est lui-même un « titre » BD
interactif*. Ainsi « aller au menu X » = `JUMP_TITLE` vers ce titre, et le bouton « Menu » de la
télécommande pointe vers l'objet du Top Menu. Les boutons de `bdmvkit` n'exécutent que des sauts et des
réglages (`JUMP_TITLE`, `JUMP_OBJECT`, `SET_STREAM`…) ; la lecture d'une PlayList (`PLAY_PL*`) est
lancée par un **objet film**, qui enchaîne ensuite la suite (retour au menu, titre suivant…) — d'où un
objet dédié par couple (titre, chapitre) au lieu d'un `PLAY_PL_PM` dans le bouton. L'idée que « l'objet
film reprend la main à la fin de la PlayList » relève de la sémantique HDMV telle que je la connais
(niveau **C**) : à confirmer par un test de lecture.

## 3. Vérification des affirmations du cahier des charges

| # | Affirmation | Verdict | Preuve |
| --- | --- | --- | --- |
| 1 | `genisoimage`/`mkisofs` créent de l'UDF 2.50 | ❌ **Infirmé** | `udf.c` de cdrkit 9:1.1.11-5 : révisions min/max lecture/écriture `0x102` (UDF 1.02), suffixe de domaine 2.01, `+NSR02`, « UDF bridge » calqué sur Joliet, pas d'image UDF seule. **A**. (Le `mkisofs` de cdrtools n'a pas été lu.) |
| 2 | tsMuxeR génère `.m2ts`, `.mpls`, `.clpi` | ✅ Vrai | `blurayHelper.cpp` écrit `index.bdmv`, `MovieObject.bdmv`, `CLIPINF/*.clpi`, `PLAYLIST/*.mpls`. **A**. |
| 3 | …et gère les menus | ❌ Non | Aucun lecteur/écrivain IG dans la liste des sources ni dans la doc ; l'`index.bdmv` est un tableau d'octets statique et l'objet 0 contient une commande de lecture de la PlayList principale (lecture automatique : *inférée*, non vérifiée). **A**, mais la liste des sources lue était tronquée : non exhaustif. |
| 4 | tsMuxeR produit une ISO | ✅ mais limité | `.iso` en sortie ⇒ `IsoWriter`, UDF `0x0250`, `NSR03`, partition de métadonnées. Mais l'API n'a **aucune importation de dossier** : l'ISO n'est que la sortie d'un mux, impossible d'y emballer un BDMV déjà fabriqué. **A**. |
| 5 | tsMuxeR convertit SRT → PGS | ✅ Vrai | `S_TEXT/UTF8` + `font-name`, `font-size`, `font-color`, `bottom-offset`, `font-border`… **A/B**. `text-align` **n'est pas documenté** (à retirer de nos gabarits). Polices : seuls les chemins Linux/macOS sont documentés. |
| 6 | tsMuxeR est maintenu | ⚠️ Non | Dépôt `justdan96/tsMuxer` archivé en lecture seule le 2025-04-21 (« PROJECT NO LONGER UNDER DEVELOPMENT »). **A**. |
| 7 | `index.bdmv` / `MovieObject.bdmv` via libbluray | ❌ Mauvais outil | libbluray = lecture (`index_parse.c`, `mobj_parse.c`, `ig_decode.c`…). Utile en **test**. **B/C**. |
| 8 | Un générateur binaire Python est réaliste | ✅ Vrai | `bdmvkit` : `hdmv.py` (commandes, index, MovieObject) et `igs.py` (IGS) sont courts et lisibles. **A**. |
| 9 | Trois états de bouton (normal / sélectionné / activé) | ✅ Vrai | `igs.py` : trois objets par bouton (`normal`, `selected`, `activated`). **A**. |
| 10 | Actions Jump Title / Jump Menu / Play Chapter / Set Audio / Set Subtitle | ✅ Réalisable | `bdmvkit` : `title:n`, `menu:id`, `chapter:n:c`, `audio:n`, `subtitle:n\|off`. **A**. |
| 11 | UDF 2.50 requis par les platines | ✅ Vrai (BD-ROM) | BD-ROM : UDF 2.50 ; BD-R/RE : 2.50 ou 2.60. **B** (Wikipedia). |
| 12 | Détecter 23.976 / 24 / 25 / 29.97 / 50 / 59.94 fps | ⚠️ À nuancer | Les formats **encodables** sont plus restreints (voir §8) ; 25 et 29.97 fps progressifs passent en 1080i. **B/C**. |
| 13 | Le disque produit (`bdmvkit` + `udfkit`) est lisible | ✅ Vrai, en lecture **logicielle** | **Spike, D** : libbluray 1.5.1 (via `ffprobe bluray:`) ouvre le dossier **et** l'ISO et liste les PlayLists ; l'ISO est montée par Windows (SHA-256 identiques) ; 109 contrôles sémantiques passent. **Aucune platine ; la machine virtuelle HDMV n'a été exécutée par aucun outil.** |
| 14 | Les menus se naviguent (boutons → sauts, lecture de chapitres, audio/sous-titres) | ❓ **Non prouvé** | Vérifié **statiquement** seulement (commandes désassemblées, graphe de sauts cohérent avec le plan). À éprouver avec un lecteur qui exécute les menus HDMV. |
| 15 | Numéro du groupe d'instructions « Set » | ✅ **Tranché : 2** | `hdmv_insn.h` de libbluray 1.5.0 : `BRANCH = 0`, `CMP = 1`, `SET = 2` ; le wiki (« 11 ») est erroné sur ce point (§10.3). **A**. |
| 16 | libbluray énumère tous les titres d'un disque | ⚠️ À nuancer | La liste de titres que ffmpeg obtient de libbluray ne retient que les PlayLists d'au moins **180 s** (mesuré par bissection, par 701 mutations d'octets et par balayage de durées : **D**). Les titres de test doivent durer plus de 3 minutes ; `-playlist N` permet de lire n'importe quelle PlayList, menus compris. |

## 4. Les outils, tels que vérifiés

| Outil | Rôle possible | Menus IG | UDF | Remarques |
| --- | --- | --- | --- | --- |
| `ffmpeg` / `ffprobe` | analyse, transcodage, vignettes, mux TS | ❌ (mais accepte un flux « PGS » : voir §5) | — | 9.0.2 « full » présent sur la machine d'essai. **Spike** : cette build inclut `libbluray` (`--enable-libbluray`) : `ffprobe bluray:<dossier ou .iso>` sert d'**oracle libbluray 1.5.1**. |
| tsMuxeR 2.7.0 | mux de titres, SRT → PGS, chapitres (`--custom-chapters`, `--auto-chapters`), numéros (`--mplsOffset`, `--m2tsOffset`), ISO | ❌ | 2.50 (`0x0250`) mais **sortie de mux seulement** | Archivé. Options vérifiées dans `docs/USAGE.md`. |
| `genisoimage -udf` | ISO | — | **1.02**, pont Joliet | Ne convient pas aux BD-ROM. |
| `oscdimg` (ADK Windows) | ISO | — | doc : `-udfver102` seul, `-u2` = UDF seul | 2.50 non documenté. |
| `mkudffs` (udftools) | système UDF sur périphérique/image | — | 2.50 par défaut pour BD, **sans partition de métadonnées** | « Pas de support des BD qui en ont besoin (sauf BD-R) ». Linux. |
| `pycdlib` | ISO en Python | — | **2.60 uniquement** (`new(udf='2.60')`) | UDF seul : non confirmé. |
| `bdmvkit` 0.8.0 | écrit MPLS, CLPI, `index.bdmv`, `MovieObject.bdmv`, IGS, PGS ; encode via ffmpeg/x264 | ✅ | — | LGPL-3.0-or-later, **sans dépendance**, Python ≥ 3.11. Windows non annoncé. **Spike** : fonctionne sous Windows 11 ARM64 / Python 3.15 ; ses outils sont `EXPERIMENTAL` d'après son contrat ; les ATS écrits par ffmpeg sont à corriger (§11). |
| `udfkit` 0.2.1 | image ISO DVD / Blu-ray depuis un dossier | — | **2.50 + partition de métadonnées** (**vérifié**, niveau D) | Apache-2.0, sans dépendance. **Spike** : fichiers > 4 Gio exacts, mémoire constante (21 Mio), sortie reproductible si `date=` est fixée. |
| libbluray | lecture/validation | lecture | lecture (via libudfread) | À utiliser comme **oracle de test**. **Spike** : atteinte via `ffprobe bluray:` ; la liste de titres obtenue par ffmpeg n'énumère que les PlayLists d'au moins **180 s** (seuil mesuré) : prévoir des titres de test de plus de 3 minutes. |

Écosystème : `oncemore` (même auteur, application Mac GPL-3.0) embarque `bdmvkit` et `udfkit` et vérifie
ses images avec libdvdnav/libbluray à chaque changement (annoncé).

## 5. Pipeline de génération d'un menu

| # | Étape | Qui | Remarques |
| --- | --- | --- | --- |
| 1 | **Rasteriser** le fond (PNG) et chaque état de chaque bouton (RGBA) | BDStyler (Qt) | `gui/painting.py` dessine déjà ces états ; un même code pour l'éditeur et la compilation (WYSIWYG). |
| 2 | **Quantifier** en une palette **≤ 255 couleurs + index 0 transparent**, partagée par tous les boutons de la page | BDStyler | Contrainte structurelle d'un flux IG : une palette par page. `bdmvkit.igs.quantize` le fait en Python pur (réduction de bits par canal). |
| 3 | **Coder en RLE** (objets `ODS`), couleurs en **YCrCb + alpha** | BDStyler / bdmvkit | Entrée de palette = (index, Y, Cr, Cb, alpha). |
| 4 | **Assembler les segments** `ICS` (page, boutons, voisins, commandes), `PDS`, `ODS`, `END` | BDStyler / bdmvkit | Détail §10. |
| 5 | **Multiplexer** vidéo de fond (image tenue ou boucle) + audio éventuel + flux IG dans un `.m2ts` | ffmpeg + correction du PMT | Astuce de `bdmvkit` : le flux IG est écrit comme un `.sup` PGS, **muxé par ffmpeg comme un flux PGS** (stream type `0x90`), puis le PMT est corrigé en `0x91` (IG) avec recalcul du CRC. Niveau **A** ; **reproduit par le spike (D)** : PAT/PMT relus avec CRC valides, flux IG sur le PID `0x1400`, type `0x91`. |
| 6 | **Générer le `.clpi`** (programme, EP_map) | BDStyler / bdmvkit | Nécessite de balayer le clip pour trouver les images clés. **Spike (D)** : l'EP_map écrit par `bdmvkit` coïncide avec les vraies images clés du clip. |
| 7 | **Générer la `.mpls`** (PlayItem, still mode, marques de chapitre) | idem | Menu fixe = PlayItem « tenu » ; menu animé = boucle à partir d'un point de boucle (`bdmvkit` : `loop_point`). **Spike (D)** : menu fixe = clip de 1,001 s en `still_mode = 2` (pause infinie). |
| 8 | **Générer `MovieObject.bdmv` et `index.bdmv`** | BDStyler / bdmvkit | Patron du §2. |
| 9 | **Copier vers `BACKUP/`**, créer `CERTIFICATE/` | idem | `bdmvkit` écrit systématiquement les deux copies. |
| 10 | **Empaqueter en ISO UDF 2.50** | `IsoBackend` | §7. |

Points durs, quel que soit le choix d'implémentation (les deux premiers ont été **constatés** par le spike) :

* **Horodatage des segments IG (PTS/DTS)** : `bdmvkit` écrit PTS = DTS = 0 dans l'en-tête `.sup` et s'en
  remet à ffmpeg. Les PES IG relus dans le `.m2ts` ont un **PTS seul, sans DTS** : l'`ICS` porte le PTS de la
  première image vidéo (126 000 ticks de 90 kHz, soit 1,4 s), puis chaque segment suivant (`PDS`, `ODS`…,
  `END`) ajoute **1 tick** — 18 segments pour le menu principal (`ICS`, `PDS`, 15 `ODS`, `END`), 15 pour
  le menu des chapitres. Un multiplexeur de disque pose un DTS sur les segments graphiques d'après leur
  temps de décodage : la conformité au modèle de décodeur n'est **pas démontrée**.
  Remède envisagé : écrire nous-mêmes les PES du flux IG (PTS/DTS calculés), au lieu de laisser ffmpeg le faire.
* **ATS (horodatage d'arrivée des paquets)** : `ffmpeg -mpegts_m2ts_mode 1` écrit dans chaque en-tête de 4
  octets un ATS qui n'a aucun rapport avec le temps (incrément constant de 879 552 550 ticks, modulo 2³⁰, soit
  une « régression » à chaque paquet). Un lecteur logiciel l'ignore ; une platine s'en sert pour cadencer ses
  tampons. Correctif validé : `spikes/bdmvkit/fix_ats.py` (ATS = PCR interpolé par paquet, Python pur) —
  après correction, ΔATS = ΔPCR et plus aucune régression.
* **Limites de débit/mémoire du décodeur graphique**, **boucle de menu sans à-coup** : sujets de **test sur matériel**.

## 6. Options d'implémentation et recommandation

| Option | Description | + | − |
| --- | --- | --- | --- |
| **A. `bdmvkit` en dépendance** | adaptateur qui traduit notre `Project` en appels `Disc.add_title/add_menu` | rapide ; déjà testé contre libbluray ; pas de dépendance transitive | très jeune, un mainteneur ; modèle de menu « images par bouton » (nous rasterisons) ; Windows non testé par l'auteur ; risque chaîne d'approvisionnement à maîtriser |
| **B. Natif complet** | écrire `hdmv`, `index`, `movie_object`, `playlist`, `clipinfo`, `igs`, `m2ts` nous-mêmes | maîtrise totale ; pas de dépendance | volume de travail ; il faut re-découvrir les subtilités (timing, EP_map) |
| **C. tsMuxeR seul** | titres sans menu | simple | pas de menu ; outil archivé |
| **D. Hybride** *(recommandé)* | **interface `BdmvWriter`** + adaptateur `bdmvkit` en premier backend ; commandes HDMV et patron « menu = titre » **définis chez nous** ; réécriture native module par module si l'audit ou les tests l'exigent | on obtient vite un disque lisible, sans s'enfermer | une couche d'abstraction à maintenir |

**Recommandation : D.** Concrètement :

1. Garder nos **modèles** comme unique source de vérité (c'est déjà le cas).
2. Écrire `bdstyler/bdmv/backend.py` : un `DiscPlan` (titres, chapitres en millisecondes, menus déjà
   rasterisés, actions résolues en numéros BD) et l'interface `BdmvWriter.write(plan, out_dir)`.
3. Premier backend : `bdmvkit` (extra optionnel `pip install bdstyler[bdmvkit]`, version **épinglée avec
   hash**). Lire son code avant adoption (le coeur est court) et l'installer dans un **venv isolé**.
4. **Critère de décision** après un spike : le disque produit se lit-il (a) sans erreur dans libbluray
   (`bd_list_titles`, VLC, mpv), (b) avec menu navigable à la souris/clavier, (c) sur au moins une
   platine ? Sinon, basculer vers B pour les modules fautifs.
5. **Ne rien décider sur la compatibilité matérielle avant le point (c).**

**Verdict du spike (2026-12-02) : option D confirmée.** Critère 4 : (a) ✅ libbluray 1.5.1 lit le dossier et
l'ISO ; (b) ❓ la navigation des menus n'a **pas été exécutée** (aucun outil disponible ici n'interprète la
machine virtuelle HDMV) : elle a été vérifiée **statiquement** (commandes désassemblées, graphe de sauts,
109 contrôles contre le plan) ; (c) ❌ aucune platine. On garde donc D, avec trois conditions avant toute
promesse de compatibilité : **corriger les ATS**, **horodater le flux IG avec un DTS**, **lire le disque sur
au moins une platine**. Détails et chiffres : [SPIKE_BDMVKIT.md](SPIKE_BDMVKIT.md).

**Mise en œuvre (2026-12-02)** : la recommandation D est réalisée dans le paquet —
`bdstyler.bdmv.plan` (`DiscPlan`), `bdstyler.bdmv.backend` (`BdmvWriter`), `bdstyler.bdmv.bdmvkit_writer`
(premier backend), `bdstyler.bdmv.ats` (correctif d'ATS intégré, **encore non éprouvé sur platine**) et
`bdstyler.encoders.iso` (`IsoBackend` / `UdfkitBackend`), avec `bdmvkit` et `udfkit` en extras facultatifs
épinglés avec hash. Le critère (a) ci-dessus est vérifié en continu par un test d'intégration
(`pytest --run-slow`) ; (b) et (c) restent ouverts.

## 7. Image ISO : UDF 2.50

| Piste | État vérifié | Verdict |
| --- | --- | --- |
| `genisoimage -udf` | UDF 1.02 « pont » | Dernier recours, **non conforme** BD-ROM ; à signaler à l'utilisateur. |
| tsMuxeR `.iso` | UDF 2.50 réel, mais pas d'import de dossier | Seulement pour un disque **sans menu** produit par tsMuxeR. |
| `oscdimg` | UDF 1.02 documenté ; 2.50 non | Écartée tant que non vérifiée. |
| `mkudffs` | 2.50 sans partition de métadonnées | BD-R uniquement ; Linux ; privilèges. |
| `pycdlib` | 2.60 seulement | Possible pour BD-R/RE ; non conforme BD-ROM stricte. |
| **`udfkit`** | « UDF 2.50 + partition de métadonnées », depuis un dossier, `udfkit verify`, sortie déterministe | **Retenu comme backend par défaut.** Spike (D) : structures conformes, image relue par libbluray et par Windows, fichiers > 4 Gio exacts, mémoire constante (mesures ci-dessous). **Reste à faire : lecture sur platine.** |
| ImgBurn (CLI) | non vérifié ici | Option de secours (gratuit, non libre), à documenter pour l'utilisateur. |

**Mesures du spike sur `udfkit` 0.2.1 (D)** — disque d'essai de 605 491 200 octets (295 650 secteurs de
2 048 o ; 24 fichiers, 15 dossiers), image écrite en 0,74 s :

* **Structures** (analyseur indépendant `spikes/bdmvkit/udfcheck.py`) : séquence de reconnaissance `BEA01` /
  `NSR03` / `TEA01` ; points d'ancrage (AVDP) aux secteurs 256 et 295 649 ; descripteurs PVD, IUVD, PD, LVD,
  USD, TD aux étiquettes et CRC valides ; partition 0 en lecture seule à partir du secteur 257 ; **deux cartes
  de partition, dont une `*UDF Metadata Partition`** ; domaine `*OSTA UDF Compliant`, révision déclarée **2.50
  (`0x0250`)** ; descripteur d'intégrité cohérent (révisions de lecture et d'écriture 2.50, implémentation
  `*udfkit`). Aucune anomalie.
* **Relecture par des tiers** : libbluray 1.5.1 avec libudfread (`ffprobe bluray:disque.iso`) ; pilote UDF de
  Windows (montage de l'ISO : **SHA-256 identique** pour chaque fichier).
* **Fichiers > 4 Gio** : deux fichiers synthétiques de 4 295 090 752 o (juste au-dessus de 2³²) et de
  2 147 484 425 o (juste au-dessus de 2³¹), relus avec des empreintes exactes.
* **Mémoire et durée** : image de 6,4 Go en 56 s à froid et 5,0 s à chaud (CLI) ; **pic de 21 Mio** mesuré
  dans le processus (écriture en flux).
* **Reproductibilité** : `write_image(..., date=None)` prend l'heure courante (UTC, à la seconde) ; avec
  `date=` fixée, la sortie est déterministe.
* **Manifeste** : la CLI (`udfkit bluray SRC IMAGE --label NOM`) écrit `IMAGE.sha256` et `IMAGE.manifest.json`
  (sauf `--no-manifest`) ; l'API `write_image` **n'en écrit pas** (appeler
  `udfkit.manifest.write_manifest(image, stats["extents"])`). `udfkit verify` en a besoin : sur l'ISO du spike,
  « OK, 24 files match the manifest ».
* **Étiquette de volume** : `A-Z`, `0-9`, `_`, de 1 à 32 caractères (contrôlée par `udfkit`) : à normaliser côté
  BDStyler.

Conception : `encoders/iso.py` expose `IsoBackend` (`is_available()`, `build(folder, label, out_iso)`,
`conformance` = « BD-ROM » | « partielle » | « non conforme »). L'interface affiche la conformité du
backend choisi. **La sortie par défaut du compilateur reste le dossier `BDMV/`**, gravable avec n'importe quel logiciel.

## 8. Conformité des médias (implémentée dans `bdmv/compliance.py`)

> Niveau **B/C** : tableau issu du README de `bdmvkit` et de la connaissance du format ; **à confirmer**
> contre la spécification avant d'en faire des règles bloquantes. **Mise en œuvre (2026-12-02)** : ces règles
> ne bloquent rien — un flux non conforme est *converti* — et ajoutent la variante anamorphosée 1440×1080,
> le profil Main/High, le niveau ≤ 4.1, le 4:2:0 8 bits et 40 Mb/s pour la vidéo ; AC-3 à 48 kHz, ≤ 5.1,
> ≤ 640 kb/s, la famille DTS (hors DTS Express) pour l'audio ; PGS pour les sous-titres. TrueHD (sans cœur AC-3),
> E-AC-3 (secondaire) et PCM (à réempaqueter) sont « à convertir ».

| Vidéo H.264 (High, niveau ≤ 4.1) | Cadences |
| --- | --- |
| 1920×1080 progressif | 23.976, 24 |
| 1920×1080 entrelacé | 50i, 59.94i (25p / 29.97p y sont codés en entrelacé) |
| 1280×720 progressif | 23.976, 24, 50, 59.94 |
| SD 720×480 / 720×576 | 59.94i / 50i |

Audio : AC-3, LPCM, DTS, DTS-HD (HR/MA), TrueHD, E-AC3 (secondaire). Sous-titres : **PGS** (graphiques) ;
le texte (SRT) doit être converti (tsMuxeR ou rendu maison).
Réaction à une source non conforme : **remux** si possible, sinon **transcodage** (`-c:v libx264
-profile:v high -level 4.1`, `-x264-params bluray-compat=1…`) ; l'utilisateur décide (`EncodingMode`).

## 9. Plan de validation

1. **Tests unitaires** des écrivains binaires contre un **lecteur indépendant** écrit d'après la
   documentation (pas d'aller-retour avec le code testé).
2. **libbluray** : parser les fichiers produits (outils d'exemple `index_dump`/`mobj_dump`/`mpls_dump`/
   `clpi_dump`, `bd_list_titles`) ; lecture dans VLC / mpv.
3. `udfkit verify`, puis relecture de l'ISO (`isoinfo`/7-Zip) et montage.
4. **Platine** de salon : au minimum une, une portable/PC, une console. C'est le seul vrai critère.
5. Jeux d'essais : menu fixe, menu animé en boucle, 12 boutons, vignettes, `SET_STREAM` audio/sous-titres,
   chapitres, retour au menu en fin de titre, bouton « Menu » de la télécommande.

**État après le spike** : (1) ✅ second lecteur indépendant (`bdparse.py`, `udfcheck.py`) et 109 contrôles
contre le plan (`check_semantics.py`) ; (2) 🟡 libbluray 1.5.1 via `ffprobe bluray:` — ouverture du dossier et de
l'ISO, énumération des PlayLists, lecture des flux ; **pas** d'exécution des menus ; (3) ✅ `udfkit verify`,
relecture par Windows et par libbluray/libudfread ; (4) ❌ aucune platine ; (5) 🟡 essayés : 2 titres, un menu
fixe de 5 boutons, un menu de 4 boutons, chapitres, `SET_STREAM` audio, retour au menu (tous **statiquement**) ;
**non essayés** : menu animé en boucle, 12 boutons, vignettes, sous-titres, bouton « Menu » de la télécommande.

## 10. Annexe : référence binaire relevée

> Les valeurs viennent du code de `bdmvkit` (`hdmv.py`, `igs.py`) — qui affirme concorder avec libbluray —
> recoupé avec le wiki communautaire. **Spike (D)** : elles ont ensuite été **relues sur le disque produit**
> par un second analyseur (`spikes/bdmvkit/bdparse.py`), écrit d'après la documentation sans réutiliser le
> code de `bdmvkit` ; les champs « non relevés » de la première version sont comblés ci-dessous.
> Entiers en **gros-boutiste**.

### 10.1 `index.bdmv`

| Octets | Contenu |
| --- | --- |
| 0 – 3 | `"INDX"` |
| 4 – 7 | version, 4 caractères ASCII : `"0200"` (relevé) |
| 8 – 11 | `indexes_start` = 40 + taille d'`AppInfoBDMV` (= 78) |
| 12 – 15 | `extension_data_start` = 0 (absent) |
| 16 – 39 | réservé (24 octets) |
| 40 – … | **AppInfoBDMV** : longueur `u32` = 34 ; 1 octet d'indicateurs (0 chez `bdmvkit`) ; `video_format << 4 \| frame_rate` (relevé : `0x61` = 1080p, 23,976 i/s) ; 32 octets de données utilisateur |
| 78 – … | **Indexes** : longueur `u32` ; **First Playback** (12 o) ; **Top Menu** (12 o) ; `number_of_titles` `u16` ; **titres** (12 o chacun) |

Entrée d'index (12 octets) : `u32` = `object_type << 30` (1 = HDMV ; la ligne « titre » y ajoute
`access_type << 28`, 0 = accès permis) ; `u16` = `playback_type << 14` (0 film, 1 interactif) ; `u16`
`id_ref` (numéro d'objet film) ; `u32` réservé = 0. **Pas de champ réservé** entre `number_of_titles` et le
premier titre (contrairement à ce qu'on pourrait supposer). **Relevé sur le disque du spike (D)** : 156
octets = 78 + 4 + 12 + 12 + 2 + 4 × 12 ; First Playback → objet 4, Top Menu → objet 5 ; titres 1 et 2 =
films (objets 0 et 1), titres 3 et 4 = menus (objets 2 et 3, `playback_type` interactif) ; champs de longueur
et taille de fichier cohérents.

### 10.2 `MovieObject.bdmv`

`"MOBJ"` + version (4 o, relevée : `"0200"`) + `extension_data_start` `u32` (= 0) + 28 o réservés (en-tête de 40 o) ;
puis longueur `u32` ; réservé `u32` = 0 ; `number_of_mobjs` `u16` ; par objet : **flags `u16`**
(bit 15 = `resume_intention_flag`, seul bit posé par `bdmvkit` : flags relevés = `0x8000` sur les 9 objets du
disque d'essai ; `menu_call_mask` et `title_search_mask` sont les deux bits suivants d'après la structure du
format — niveau **C** — et valent 0 : le bouton « Menu » et la recherche de titre ne sont pas masqués) ;
`number_of_navigation_commands` `u16` ; commandes de 12 octets.

### 10.3 Commande de navigation HDMV (12 octets = `insn` 4 o + `dst` 4 o + `src` 4 o)

```
octet 0 : op_cnt (3 bits) | grp (2) | sub_grp (3)
octet 1 : imm_op1 (1) | imm_op2 (1) | réservé (2) | branch_opt (4)
octet 2 : réservé (4) | cmp_opt (4)
octet 3 : réservé (3) | set_opt (5)
```

| grp | sub_grp | Option | Commandes |
| --- | --- | --- | --- |
| 0 Branch | 0 Goto | `branch_opt` | 0 NOP, 1 GOTO, 2 BREAK |
| 0 Branch | 1 Jump | `branch_opt` | 0 JUMP_OBJECT, 1 JUMP_TITLE, 2 CALL_OBJECT, 3 CALL_TITLE, 4 RESUME |
| 0 Branch | 2 Play | `branch_opt` | 0 PLAY_PL, 1 PLAY_PL_PI, 2 PLAY_PL_PM, 3 TERMINATE_PL, 4 LINK_PI, 5 LINK_MK |
| 1 Compare | — | `cmp_opt` | 1 BC, 2 EQ, 3 NE, 4 GE, 5 GT, 6 LE, 7 LT (la commande **suivante** n'est exécutée que si vrai) |
| **2** Set | 0 Set | `set_opt` | 1 MOVE, 2 SWAP, 3 ADD, 4 SUB, 5 MUL, 6 DIV, 7 MOD, 8 RND, 9 AND, 10 OR, 11 XOR, 12 BITSET, 13 BITCLR, 14 SHL, 15 SHR |
| **2** Set | 1 SetSystem | `set_opt` | 1 SET_STREAM, 2 SET_NV_TIMER, 3 SET_BUTTON_PAGE, 4 ENABLE_BUTTON, 5 DISABLE_BUTTON, 6 SET_SEC_STREAM, 7 POPUP_OFF, 8 STILL_ON, 9 STILL_OFF |

> ✅ **Divergence tranchée** : la page `NavigationCommand` du wiki communautaire donne le groupe Set `11` ;
> `bdmvkit` encode MOVE/ADD/SET_STREAM en `0x50…`/`0x51…`, soit le groupe **2**. Les sources de libbluray
> 1.5.0 (`hdmv_insn.h`, Debian 1:1.5.0-3) définissent `BRANCH = 0`, `CMP = 1`, `SET = 2` : **2 est correct, le
> wiki est erroné sur ce point** (niveau **A**).

Encodages relevés (octets 0-3, puis `dst`, `src`) :

| Commande | Octets 0–3 | dst | src |
| --- | --- | --- | --- |
| `PLAY_PL n` | `22 80 00 00` | n | 0 |
| `PLAY_PL_PM pl, mark` (marque 0-based) | `42 C2 00 00` | pl | mark |
| `JUMP_TITLE n` (0 = Top Menu) | `21 81 00 00` | n | 0 |
| `JUMP_OBJECT n` | `21 80 00 00` | n | 0 |
| `RESUME` | `01 04 00 00` | 0 | 0 |
| `GOTO pc` | `20 81 00 00` | pc | 0 |
| `MOVE reg, valeur` | `50 40 00 01` | reg | valeur |
| `SET_BUTTON_PAGE` (bouton b) | `51 C0 00 03` | `0x80000000 \| b` | 0 |
| `POPUP_OFF` | `11 00 00 07` | 0 | 0 |
| `SET_STREAM` | `51 C0 00 01` | voir ci-dessous | 0 |

`SET_STREAM`, opérande `dst` selon `bdmvkit` (`hdmv.set_streams`) : audio = `0x80000000 | (n << 16)` ;
sous-titres PG = `0xC000 | n` (bit 15 « valide », bit 14 « affiché », n = numéro) ; « sous-titres
désactivés » = **champ PG à 0** (aucun bit posé).

**Sémantique dans libbluray 1.5.0** (fonction `_set_stream` de `hdmv_vm.c`, Debian 1:1.5.0-3 ; niveau **A** —
code lu, **non exécuté**) :

* bit 31 de `dst` : « audio valide » ; numéro = bits 16 à 27 ;
* bit 15 : « PG/TextST valide » ; numéro = bits 0 à 11, écrits dans PSR2 ;
* bit 14 : drapeau d'affichage des sous-titres, recopié dans le bit 31 de PSR2 **sans condition** — que le
  bit 15 soit posé ou non ;
* côté `src` : bit 31 = flux IG (bits 16 à 23), bit 15 = numéro d'angle (bits 0 à 7) ; les flux secondaires ont
  leur propre commande (`SET_SEC_STREAM`).

Conséquences :

1. l'encodage « off » de `bdmvkit` **fonctionne dans libbluray** : le numéro de flux n'est pas modifié, mais le
   drapeau d'affichage passe à 0 ;
2. un `SET_STREAM` **audio seul** (bit 14 absent) **coupe aussi l'affichage des sous-titres** : effet de bord à
   connaître pour l'action « Choisir l'audio » ;
3. une platine peut interpréter ces bits autrement (niveau **C**) : on posera explicitement les bits 15 et 14
   selon l'intention et on validera l'encodage retenu sur matériel.

Règle pour `BdmvWriter` : une action « Choisir l'audio » doit porter **aussi** l'état voulu des
sous-titres (numéro + affichage), jamais un champ à 0 par défaut. **Mise en œuvre (étape 6)** : `bdmvkit` ne
permet pas d'écrire « garder les sous-titres actuels » ; le plan avertit donc (`action.audio_clears_subtitles`)
dès qu'un bouton choisit l'audio sans préciser les sous-titres, sur un disque qui en a.

### 10.4 Flux IG (`igs.py`)

Segments : `ICS` = `0x18`, `PDS` = `0x14`, `ODS` = `0x15`, `END` = `0x80`. En fichier `.sup` chaque segment
est précédé de `"PG"` + PTS (4 o) + DTS (4 o) + type (1 o) + taille (2 o) ; dans le `.m2ts` final ils sont
portés par des PES (stream type `0x91`).

```
ICS : largeur u16 | hauteur u16 | frame_rate<<4 u8 | composition_number u16 | composition_state u8 (0x80 = début d'époque)
      sequence_descriptor u8 (0xC0 = premier+dernier) | longueur u24
      ── composition interactive ──
      u8 : bit 7 stream_model (0 = multiplexé) | bit 6 user_interface_model (1 = pop-up)
      composition_timeout_pts (5 o) | selection_timeout_pts (5 o)   [présents si stream_model = 0]
      user_timeout_duration u24 | number_of_pages u8
      ── page ──
      page_id u8 | page_version u8 | UO_mask_table (8 o)
      effets d'entrée (2 o) | effets de sortie (2 o)
      animation_frame_rate_code u8 | default_selected_button_id_ref u16 (0xFFFF = suit le lecteur)
      default_activated_button_id_ref u16 (0xFFFF = aucun) | palette_id_ref u8 | number_of_BOGs u8
      ── BOG (un par bouton chez bdmvkit) ──
      default_valid_button_id_ref u16 | number_of_buttons u8
      ── bouton ──
      button_id u16 | button_numeric_select_value u16 | auto_action_flag (bit 7 d'un octet) | x u16 | y u16
      voisins : haut u16, bas u16, gauche u16, droite u16
      état normal    : objet début u16, objet fin u16, drapeaux u8        (0xFFFF = pas d'objet)
      état sélectionné: sound_id u8 (0xFF = aucun), objet début u16, objet fin u16, drapeaux u8
      état activé    : sound_id u8 (0xFF = aucun), objet début u16, objet fin u16
      number_of_navigation_commands u16 | commandes (12 o chacune)
PDS : palette_id u8 | version u8 | entrées de 5 o : index, Y, Cr, Cb, alpha  (entrée 0 = 16,128,128 transparent)
ODS : object_id u16 | version u8 | flags u8 (0x80 premier fragment, 0x40 dernier)
      1er fragment : longueur u24 (= taille RLE + 4) | largeur u16 | hauteur u16 | données RLE
END : segment 0x80 de longueur 0
```

Trois objets par bouton (`id = 3 × rang + {0 normal, 1 sélectionné, 2 activé}`), tous dans la **même palette**.
Les objets plus longs qu'un segment sont fragmentés. Les boutons doivent tenir **dans le cadre** et avoir
des identifiants uniques (contrôles de `bdmvkit` ; repris par `models/validation.py`).

**Relevé sur le disque du spike (D)** : flux IG sur le PID `0x1400` (type `0x91` après correction de la PMT) ;
`ICS` de 1920 × 1080, `composition_state` = début d'époque, `stream_model` = multiplexé,
`user_interface_model` = « toujours affiché » (bit 6 à 0), les trois délais (`composition_timeout_pts`,
`selection_timeout_pts`, `user_timeout_duration`) à 0 (pas de fin programmée, d'après la spécification : niveau
**C**) ; une page, `default_selected` = bouton 0, `default_activated` = `0xFFFF` ; **une palette de 226
entrées** (index 0 à 225) par menu ; objets `ODS` de **560 × 100** en un seul fragment (15 pour le menu
principal, 12 pour le menu des chapitres), 65 à 83 couleurs utilisées par objet, décodage RLE exact (nombre de
pixels conforme). Dans les PES : **PTS seul, pas de DTS** ; `ICS` au PTS de la première image vidéo (126 000),
puis +1 tick par segment (`PDS` 126 001, …, `END` 126 017) — voir §5 et §11. Fidélité des images : après
décodage (BT.709) puis comparaison aux PNG sources, erreur maximale de **8/255** par canal
(`ig_reconstruct.py`).

## 11. Risques et points ouverts

**Risques matériels, classés** (aucun n'a pu être levé faute de platine ; le spike les a seulement
caractérisés) :

1. **PES du flux IG sans DTS** — 🔴 non résolu (§5). Remède : écrire nous-mêmes les PES IG (PTS/DTS), puis
   valider sur platine.
2. **ATS inexploitables** — 🟠 correctif écrit et validé (`fix_ats.py`), non éprouvé sur platine : un vrai
   multiplexeur planifie l'ATS paquet par paquet selon le modèle de tampon, alors que l'interpolation entre
   deux PCR (~80 ms) suppose un débit uniforme.
3. **Machine virtuelle HDMV jamais exécutée** — 🟠 la navigation (sauts, `PLAY_PL_PM`, retour au menu en fin de
   titre, bouton « Menu » de la télécommande) n'est vérifiée que statiquement.
4. **`SET_STREAM` audio seul = sous-titres coupés** dans libbluray (§10.3) — 🟡 à traiter dans `BdmvWriter`.
5. **Profil x264** — 🟡 le mode `fast=True` de `bdmvkit.encode` produit du **Constrained Baseline** (non conforme
   BD ; ffprobe l'affiche sur le disque du spike) ; sans `fast`, High@4.1. À **ne jamais** activer pour un vrai
   disque : le spike ne l'emploie que pour aller vite.
6. **Détails de format à qualifier** — 🟡 `aspect` à 0 dans la MPLS ; paquets SDT (PID `0x0011`) ajoutés par
   ffmpeg et quelques paquets nuls (`0x1FFF`) dans les clips ; `ffprobe` affiche un flux fantôme `0x1FFF`
   « hors programme » (non déclaré dans la PMT : artefact de démultiplexage à élucider) ; dossier
   `CERTIFICATE/` réduit à un `BACKUP/` vide (pas d'`id.bdmv`) ; message `no timestamp for SPN 0` de libbluray
   sans effet observé. À ne qualifier de défauts qu'après relecture de la norme (niveau **C**).
7. **Conformité PTS/DTS de la vidéo et des menus au modèle de décodeur** — 🟡 non démontrée (menus : clip de
   1,001 s en pause infinie ; boucles animées non essayées).

**Risques logiciels et d'environnement**

* **Jeunesse des bibliothèques** (`bdmvkit` 0.8.0, `udfkit` 0.2.1, un seul mainteneur ; l'API de `bdmvkit` est
  déclarée `EXPERIMENTAL`) : épingler **avec hash**, auditer, isoler ; prévoir la sortie de secours (option B).
  Le spike ne les a installées que dans un environnement isolé, hors du projet.
* **Aucun test matériel** : tout verdict de compatibilité est prématuré.
* **Windows** : `bdmvkit` n'est pas annoncé pour Windows (intégration continue Ubuntu/macOS d'après sa feuille
  de route) mais fonctionne sous Windows 11 ARM64 / Python 3.15 (spike) ; ffmpeg doit inclure `libx264`.
* **Titres de test** : libbluray ne liste que les PlayLists d'au moins 180 s (§3, ligne 16) — biais de test,
  pas défaut du disque.
* **Environnements à contrôle d'applications** (cas de la machine d'essai : `mypy` compilé y est bloqué) :
  préférer des dépendances **pures Python** — c'est le cas de `bdmvkit` et `udfkit`, pas de Pillow ni de
  pydantic.
* **Licences** : `bdmvkit` LGPL-3.0-or-later (son README autorise l'usage « dans des programmes sous toute
  licence » ; les modifications du code de la bibliothèque restent LGPL) ; `udfkit` Apache-2.0 ;
  tsMuxeR / ffmpeg appelés en **sous-processus** n'imposent rien au code de BDStyler (à vérifier selon la
  build ffmpeg embarquée si on la redistribue).

## 12. Sources

* cdrkit `udf.c` : <https://sources.debian.org/src/cdrkit/9%3A1.1.11-5/genisoimage/udf.c/> — page de
  manuel : <https://manpages.debian.org/trixie/genisoimage/mkisofs.1.en.html>
* tsMuxeR : <https://github.com/justdan96/tsMuxer> (`docs/USAGE.md`, `tsMuxer/iso_writer.cpp`,
  `tsMuxer/blurayHelper.cpp`)
* `mkudffs` : <https://man7.org/linux/man-pages/man8/mkudffs.8.html> — `oscdimg` :
  <https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/oscdimg-command-line-options>
  — `pycdlib` : <https://clalancette.github.io/pycdlib/example-creating-udf-iso.html>
* `bdmvkit` : <https://github.com/kajisho5/bdmvkit> · <https://pypi.org/project/bdmvkit/> — fichiers lus :
  `bdmvkit/hdmv.py`, `bdmvkit/nav.py`, `bdmvkit/igs.py`
* `udfkit` : <https://github.com/kajisho5/udfkit> · <https://pypi.org/project/udfkit/> — `oncemore` :
  <https://github.com/kajisho5/oncemore>
* Wiki communautaire des formats Blu-ray (CC BY-SA 3.0) : <https://github.com/lw/BluRay/wiki>
* UDF : <https://en.wikipedia.org/wiki/Universal_Disk_Format>
* libbluray : <https://code.videolan.org/videolan/libbluray> (défi anti-bot Anubis : **non contourné**) ;
  sources lues sur le miroir Debian, version 1:1.5.0-3 :
  <https://sources.debian.org/src/libbluray/1%3A1.5.0-3/src/libbluray/hdmv/> (`hdmv_insn.h`, `hdmv_vm.c`)
* Spike : [SPIKE_BDMVKIT.md](SPIKE_BDMVKIT.md) et le dossier `spikes/bdmvkit/`
