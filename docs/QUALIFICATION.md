# Qualification sur platine

Deux disques d'essai ont été lus par une platine Panasonic assez ancienne (essais rapportés le
03/12/2026) : la plupart des tests passent, trois échouent — résultats, causes et correctifs au §5. Un
troisième disque attend ses essais sur cette platine (il faut de nouveaux BD-R) ; VLC et VideoByte le lisent
sans défaut, comme les précédents. Les disques sont relus par des logiciels —
libbluray, ffmpeg, Windows, des analyseurs écrits pour l'occasion — mais les risques qui restent sont
**matériels** ([SPIKE_BDMVKIT.md](SPIKE_BDMVKIT.md) §7) : horodatage des paquets (ATS), paquets des menus
(IG) et des sous-titres (PG) sans DTS, exécution des commandes de navigation (HDMV), reconnaissance du
système de fichiers (UDF 2.50). Le **disque de qualification** les met tous à l'épreuve, et ce document dit
quoi faire et quoi constater, test par test.

Le disque se décrit lui-même : l'image porte le titre, le chapitre en cours avec son début attendu et le
temps écoulé ; chaque piste audio a sa tonalité ; chaque sous-titre annonce l'heure à laquelle il doit
apparaître. Il suffit d'une télécommande et d'yeux.

## 1. Fabriquer le disque

```powershell
.\.venv\Scripts\python tools\make_qualification_disc.py
```

Il faut l'environnement de développement avec les extras du disque (`pip install -e ".[dev,disc]"`) et
`ffmpeg` / `ffprobe` (avec `libx264`) dans le `PATH`. Compter quelques minutes : 7 min 05 de vidéo 1080p sont
encodées pour de vrai (H.264 High 4.1). Dans `out\qualification\` (dossier ignoré par git) :

| Fichier | Contenu |
| --- | --- |
| `BDSTYLER_ESSAI.iso` | l'image à graver (UDF 2.50, relue et vérifiée) |
| `BDSTYLER_ESSAI\` | le même disque en dossier (`BDMV\`, `CERTIFICATE\`) |
| `fiche-de-test.md` | identité du disque (SHA-256), contrôles logiciels, **grille à remplir** |
| `essai.bdstyler` | le projet, à ouvrir dans BDStyler pour voir comment le disque est fait |
| `medias\` | les vidéos et sous-titres d'essai |

L'outil refuse un dossier de sortie non vide (`--out` pour en choisir un autre, par exemple
`--out out\qualification-3` pour un troisième disque) et finit par des **contrôles logiciels** : flux de
chaque clip, ATS, paquets PES bornés hors vidéo, horodatage (DTS) des sous-titres rendus par BDStyler,
sous-titres affichés par le décodeur de ffmpeg à leur instant, langues déclarées par les listes de
lecture, libbluray sur le dossier et sur l'image. Ne gravez
que si la ligne finale dit « tout passe ». La date de fabrication est écrite en bas à droite du menu
principal : elle distingue deux disques d'essai devant la platine.

libbluray écrit, pour ce disque comme pour tous ceux de BDStyler (disque de référence du spike compris),
`00001.m2ts: no timestamp for SPN 0`. Lu dans ses sources (1.5.0) : c'est un message de **débogage** de la
fonction qui met à jour le temps écoulé, quand la carte des points d'entrée ne donne pas d'heure pour le
paquet lu ; elle rend alors 0 et la lecture continue. Que ce paquet soit le tout premier du clip, placé
avant le premier point d'entrée, est une déduction non vérifiée. À garder en tête pour C1 et C2 (début de
lecture, temps affiché par la platine).
`--draft` (encodage rapide, **non conforme**) et `--quick` (titres courts) ne servent qu'à vérifier l'outil :
**ne gravez jamais ces versions-là**.

## 2. Graver

* Un **BD-RE** (réinscriptible) de préférence : il resservira pour les essais suivants. Vitesse lente
  (2× ou 4×) : moins d'erreurs de gravure, qui fausseraient le diagnostic.
* Windows : clic droit sur `BDSTYLER_ESSAI.iso` → « Graver l'image disque », en cochant « Vérifier le
  disque après la gravure ». ImgBurn convient aussi (« Écrire un fichier image sur un disque », avec
  vérification).
* Facultatif, avant de graver : VLC lit le dossier `BDSTYLER_ESSAI\` avec ses menus. Ce n'est **pas** une
  qualification (VLC emploie libbluray, déjà utilisée par les contrôles), seulement un dernier coup d'œil.

## 3. Dérouler la grille

Ouvrez `out\qualification\fiche-de-test.md` (elle contient la grille ci-dessous et l'identité du disque
gravé), remplissez « Platine, disque et gravure », puis chaque test : **OK**, **KO** ou **?** avec une
note. Une photo de l'écran vaut mieux qu'une longue description. Un test en échec n'empêche pas de
continuer : passez au suivant.

Rapportez ensuite la fiche : chaque **KO** se rattache, dans la colonne « Met à l'épreuve », à une partie
précise de la chaîne (et donc à un correctif).

<!-- grille -->
## Grille de vérification

### Repères : ce que contient le disque

**Titre 1 « Film d'essai »** — 4 min, chapitres à 0:00, 1:00, 2:00, 3:00. Image : mire animée, « TITRE 1 ·
FILM D'ESSAI » en haut à gauche, « Temps hh:mm:ss » en haut à droite, « CHAPITRE n / 4 — Début attendu
m:ss » au centre.

| Piste | Langue | Ce qu'on entend ou voit | Chemin dans BDStyler |
| --- | --- | --- | --- |
| Audio 1 | fre | 440 Hz continu, stéréo | AC-3 2.0 de la source, **recopiée** |
| Audio 2 | eng | 880 Hz avec des bips, dans l'enceinte **centrale** (en stéréo : les deux) | AAC 5.1 **converti** en AC-3 5.1 |
| Sous-titres 1 | fre | « FR n° k — prévu à m:ss » toutes les 10 s dès 0:05, 4 s chacun | fichier SRT, **rendu** en images PGS |
| Sous-titres 2 | eng | « EN #k — due at m:ss » | piste texte de la vidéo, **extraite et rendue** |
| Sous-titres 3 | ger | « DE Nr. k — erwartet um m:ss » | piste PGS de la vidéo, **recopiée** |

Cas particuliers des sous-titres français : n° 2 (0:15) en italique ; n° 3 (0:25) **en haut** de l'image ;
n° 4 (0:35) ligne trop longue, coupée en deux lignes centrées ; n° 5 (0:45) puis « FR n° 5 bis —
chevauchement », en gras, **au-dessus**, de 0:46,5 à 0:48,5 ; n° 6 (0:55) accents et guillemets
(« Été, à côté, œuvre »). Le film démarre **sans** sous-titres ; à la fin, retour au menu principal.

**Titre 2 « Bonus »** — 3 min 05, chapitres à 0:00 et 2:50. Barres de couleur, « TITRE 2 · BONUS ». Audio
« fre » AC-3 2.0 à 660 Hz. Deux pistes de sous-titres, 1 « fre » et 2 « eng » ; l'**anglaise** (piste 2)
est **affichée dès le lancement** (« Bonus — English subtitles (track 2) shown from the start » de 0:01 à
0:06, puis « Bonus EN #k — due at m:ss » toutes les 20 s). À la fin, menu « Chapitres ».

**Menus** — principal : « Lire le film », « Film en VO sous-titrée », « Chapitres » (colonne de gauche),
« Bonus », « Bonus sans sous-titres », « Langues (essais) » (colonne de droite). Chapitres : un bouton par
chapitre et « Retour au menu ». Langues (essais) : « Sous-titres FR, puis menu », « Sous-titres coupés,
puis menu », « Film, audio 2 seul », « Retour au menu ». Bouton choisi : fond bleu, cadre jaune ; activé :
orange.

### A. Reconnaissance et lancement

| N° | Faire | Résultat attendu | Met à l'épreuve | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| A1 | Insérer le disque | Reconnu comme Blu-ray vidéo, sans message d'erreur | système de fichiers UDF 2.50, `index.bdmv` | | |
| A2 | Attendre | Le menu principal s'affiche seul : titre, aide, 6 boutons ; « Lire le film » choisi | lancement (First Play), objets de navigation, flux IG des menus | | |
| A3 | Regarder le menu 10 s | Image stable : ni clignotement, ni bouton manquant ou déformé, couleurs justes | flux IG (horodatage, palette) | | |

### B. Navigation dans le menu principal

| N° | Faire | Résultat attendu | Met à l'épreuve | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| B1 | ↓ puis ↓ | « Film en VO sous-titrée », puis « Chapitres » | voisins haut / bas | | |
| B2 | → | « Langues (essais) » (colonne de droite, même hauteur) | voisins gauche / droite | | |
| B3 | ↑ ↑ puis ← | « Bonus sans sous-titres », « Bonus », puis « Lire le film » | voisins | | |
| B4 | OK sur « Lire le film » | Le bouton passe un instant à l'orange, puis le film démarre : « TITRE 1 », « CHAPITRE 1 / 4 », temps qui part de 00:00:00 | état « activé », saut vers un titre | | |

### C. Lecture du film

| N° | Faire | Résultat attendu | Met à l'épreuve | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| C1 | Regarder 30 s | Image fluide, sans saccade, arrêt sur image ni blocs ; 440 Hz continu, sans coupure | **ATS** (rythme d'arrivée des paquets), H.264 High 4.1, AC-3 recopiée | | |
| C2 | Afficher les informations de la platine | Titre 1, chapitre 1, durée ≈ 4:00 | liste de lecture (MPLS), infos du clip (CLPI) | | |
| C3 | ⏭ (chapitre suivant) | « CHAPITRE 2 / 4 », temps ≈ 00:01:00 (à une seconde près) | marques de chapitre, carte des points d'entrée | | |
| C4 | ⏭ ⏭ puis ⏮ | Chapitre 4 (≈ 3:00), puis début du chapitre 4 ou chapitre 3 selon la platine | idem | | |
| C5 | Avance et retour rapides | Fonctionnent ; l'image reprend correctement | carte des points d'entrée | | |
| C6 | Touche Audio | Piste 2 « anglais » : 880 Hz avec bips (enceinte centrale en 5.1) | table des flux, AC-3 5.1 convertie | | |
| C7 | Touche Audio | Retour à la piste 1, 440 Hz continu | idem | | |
| C8 | Touche Sous-titres → piste 1 « français » ; ⏮ jusqu'au début du chapitre | Chaque « FR n° k — prévu à m:ss » paraît quand le temps incrusté indique m:ss (± ½ s) et disparaît 4 s après | **flux PG** rendus par BDStyler, horodatage | | |
| C9 | Laisser défiler de 0:15 à 1:20 | n° 2 en italique ; n° 3 en haut ; n° 4 sur deux lignes centrées ; n° 5 puis « 5 bis » en gras au-dessus ; n° 6 « Été, à côté, œuvre » sans caractère faux ; n° 7 et 8 simples. Chacun reste 4 s. En cas d'écart, notez pour chaque numéro le temps incrusté à son apparition et à sa disparition | rendu, palette, positions, horodatage (DTS) | | |
| C10 | Sous-titres → piste 2 « anglais » | « EN #k — due at m:ss » à l'heure | piste texte extraite puis rendue | | |
| C11 | Sous-titres → piste 3 « allemand » | « DE Nr. k — erwartet um m:ss » à l'heure | piste PGS recopiée telle quelle | | |
| C12 | Sous-titres → désactivés | Plus rien ne s'affiche | | | |
| C13 | Touche Top Menu (ou Menu) | Retour au menu principal | touche « Menu » du disque | | |
| C14 | « Lire le film », ⏭ jusqu'au chapitre 4, laisser finir | À 4:00, retour au menu principal | fin de titre → menu principal | | |

### D. Réglages avant lecture, chapitres, bonus

| N° | Faire | Résultat attendu | Met à l'épreuve | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| D1 | « Film en VO sous-titrée » | Film depuis le début, audio 880 Hz avec bips, sous-titres anglais dès 0:05. En cas d'écart, notez le son entendu (440 ou 880 Hz) **et** la langue des sous-titres | réglages audio + sous-titres juste avant un saut | | |
| D2 | Éjecter et réinsérer le disque ; au menu principal, « Chapitres » → « Chapitre 3 · 2:00 » | Le film démarre à ≈ 2:00 (temps incrusté) | lecture depuis une marque, sans essai avant | | |
| D2b | Top Menu, « Chapitres » → « Chapitre 4 · 3:00 » ; de même « Chapitre 2 · 1:00 », puis « Chapitre 1 · 0:00 » ; enfin « Chapitres » → « Retour au menu » | ≈ 3:00, puis 1:00, puis 0:00 ; « Retour au menu » ramène au menu principal | la même chose après un Top Menu pendant une lecture lancée depuis ce menu | | |
| D2c | Top Menu, « Chapitres » → « Chapitre 2 · 1:00 », Top Menu, puis de nouveau « Chapitres » → « Chapitre 2 · 1:00 » | ≈ 1:00 les deux fois | le même bouton deux fois de suite | | |
| D3 | « Bonus » | « TITRE 2 · BONUS », 660 Hz, sous-titres **anglais** (« English subtitles (track 2) ») **dès 0:01**, sans rien toucher. En cas d'écart, notez la langue affichée | piste « au lancement » qui n'est pas la première, choisie par l'objet du titre juste avant la lecture (piste de correctif pour D1) | | |
| D4 | Pendant le bonus : ⏭ (chapitre 2, 2:50), laisser finir | À 3:05, le menu « Chapitres » s'affiche | fin de titre → autre menu | | |
| D5 | Menu principal → « Bonus sans sous-titres » | Bonus **sans** sous-titres : le choix du bouton l'emporte sur la piste « au lancement » | réglage juste avant un saut | | |

En cas d'écran noir (D2 à D2c) : notez ce qu'affiche la platine (titre, chapitre, temps), si l'image finit
par venir, et si Top Menu ramène le menu.

### E. Comportements à observer

Ces trois essais ne sont pas des promesses : ils mesurent ce que *votre* platine fait de commandes dont
libbluray donne une lecture connue (BLURAY_MENUS §10.3) et que le plan de BDStyler signale. Notez
simplement ce que vous voyez.

| N° | Faire | Avec libbluray | Ce que fait la platine |
| --- | --- | --- | --- |
| E1 | « Langues (essais) » → « Sous-titres FR, puis menu », puis « Lire le film » | **Pas** de sous-titres : le film démarre avec les siens (aucun) | |
| E2 | « Langues (essais) » → « Sous-titres coupés, puis menu », puis « Bonus » | Sous-titres anglais affichés quand même (piste « au lancement » du bonus) | |
| E3 | « Film en VO sous-titrée » (sous-titres anglais), Top Menu, « Langues (essais) » → « Film, audio 2 seul » | Audio 2, et sous-titres **coupés** par le choix d'audio seul | |

### F. Pour finir

| N° | Faire | Résultat attendu | OK / KO | Notes |
| --- | --- | --- | --- | --- |
| F1 | Éjecter puis réinsérer le disque | Le menu principal revient | | |
| F2 | (Facultatif) Essayer un autre lecteur : console, autre platine, lecteur de PC | Mêmes résultats ; notez les différences | | |
<!-- /grille -->

## 4. Après les essais

* **Tout est OK** : premier disque BDStyler lu par une platine — à consigner ici (modèle, micrologiciel,
  disque) avant toute promesse de compatibilité, qui ne vaudra que pour les platines essayées.
* **A2, A3 en échec** (menu absent ou instable) : premier suspect, l'horodatage des paquets du flux IG
  (pas de DTS) — correctif envisagé : écrire ces paquets nous-mêmes au lieu de laisser ffmpeg le faire
  (SPIKE §7) ; **C8 à C11** (sous-titres) : l'horodatage des flux PG (DTS du modèle de décodeur depuis le
  disque n° 3) et la longueur de leurs paquets PES (cause de C9 sur le disque n° 1, §5).
* **C1** (saccades, arrêts) : correction des ATS (`bdmv/ats.py`).
* **B1 à B4, C13, C14, D1 à D5** : commandes de navigation (objets HDMV écrits par `bdmvkit`).
* **A1** : système de fichiers (`udfkit`) ou gravure — refaire la gravure en vérifiant avant de conclure.

## 5. Résultats

### Disque n° 1 — fabriqué le 02/12/2026, image `60032098…4a32`

Essais rapportés le 03/12/2026. Platine, disque et gravure : pas encore notés.

| Tests | Résultat |
| --- | --- |
| A1 à A3, B1 à B4 | OK |
| C1 à C8, C10 à C14 | OK |
| **C9** | **KO** — sous-titres français jusqu'au n° 3 seulement |
| **D1** | **KO** — sous-titres **français** au lieu d'anglais |
| **D2** | **KO** — « Chapitre 3 » et « Chapitre 4 » : écran noir, pas de lecture ; « Chapitre 2 » lu |
| D3 à F2 | pas encore faits |

Ce que ces OK établissent, **pour cette platine seulement** : système de fichiers UDF 2.50 et lancement ;
menus IG affichés et navigables (voisins, état « activé ») malgré des PES sans DTS ; sauts vers un titre ;
lecture fluide (ATS corrigés) ; H.264 High 4.1 ; AC-3 recopiée et AC-3 5.1 convertie ; pistes PGS rendues,
extraites et recopiées, affichées à l'heure (C8, C10, C11) ; marques de chapitre et carte des points d'entrée
(⏭, ⏮, avance rapide) ; touche Top Menu ; fin de titre vers un menu.

#### C9 — cause trouvée, corrigée sur le disque n° 2

Le FR n° 4 (0:35) est la ligne trop longue coupée en deux : un objet de 1 691 × 188 pixels, 72 Kio une fois
codé, donc découpé en deux segments. Le premier portait 65 535 octets, le maximum du champ de longueur *du
segment* ; mais le paquet PES qui le transporte doit en compter 65 546 après son propre champ de longueur,
qui n'a que 16 bits. ffmpeg y a écrit **0** — « longueur non bornée », valeur que la norme MPEG-2 réserve à
la vidéo. C'est le seul paquet de ce genre du disque (relevé sur ses cinq clips). Un lecteur logiciel peut
délimiter un paquet par le début du suivant : ffmpeg affiche ce sous-titre et les suivants sur le disque
n° 1 (vérifié après coup) ; la platine a perdu celui-ci et, d'après le rapport, les suivants.

* **Correctif** : `bdmv/pgs.py` limite chaque segment à 0xFFEF octets de charge — la limite de BDSup2Sub,
  par le même calcul (65 535 − 3 octets d'en-tête − 10 de PTS et DTS − 3 d'en-tête de segment) : tout PES
  reste borné.
* **Juge** : `bdmv/pes_check.py`, contrôle « paquets PES bornés hors vidéo » de l'outil ;
  `tests/integration/test_pgs_mux.py` fige le comportement de ffmpeg (un segment trop long → longueur 0).
* **Limite connue** : une piste PGS **recopiée** d'une vidéo passe telle quelle. ffmpeg range chaque paquet
  de la source dans un PES, et en Matroska un paquet est un ensemble d'affichage entier (cas de la piste
  allemande, lue sans souci en C11) : un ensemble de plus de 64 Kio y donnerait le même paquet non borné.
  Pas encore corrigé.

#### D1 — hypothèse, à confirmer

Le bouton (commandes écrites par `bdmvkit`) exécute *Set Stream* — audio 2, sous-titres 2 affichés — **dans
le menu**, puis lance le film. libbluray écrit ces valeurs telles quelles dans ses registres : d'où le OK des
contrôles logiciels. La norme, elle, fait valider une demande de changement de piste d'après la table des
flux de l'élément de lecture **en cours** ; dans le menu, c'est celle du menu, qui n'a ni audio 2 ni
sous-titres. Le numéro serait refusé et l'indicateur « affiché » appliqué : la piste d'avant (français)
apparaît. C'est cohérent avec ce qui a été vu, pas prouvé. Pour trancher : le son entendu en D1 (440 Hz :
refus pour l'audio aussi ; 880 Hz : pour les sous-titres seulement) et le résultat de E3.

Pas de correctif possible dans BDStyler seul : ces commandes sont celles de `bdmvkit` 0.8.0, version
épinglée. Pistes, à choisir une fois l'hypothèse confirmée : régler les pistes dans l'objet du titre, juste
avant la lecture, d'après un registre posé par le bouton (changement dans `bdmvkit`) ; ou proposer ces choix
pendant le film, dans un menu contextuel (pop-up, que `bdmvkit` sait écrire).

#### D2 — pas de cause trouvée dans le disque

Vérifié : les boutons des chapitres 2 à 4 exécutent les mêmes commandes au numéro de marque près (« lire la
liste 1 depuis la marque 1, 2 ou 3 ») ; les marques tombent à 1:00, 2:00 et 3:00 du film, sur des images
clés ; la carte des points d'entrée est cohérente (240 entrées relues une à une, chacune sur le bon paquet).
Et la platine sait lire ces marques : ⏭ mène aux chapitres 3 et 4 (C3, C4, C14).

Reste l'enchaînement des essais. Ces boutons passent par un *Jump Object*, qui ne change pas le numéro de
titre : pendant la lecture, la platine se croit toujours dans le titre « menu Chapitres ». Et chaque objet
demande la reprise (*resume*) si l'on presse Top Menu. Si le chapitre 2 a été essayé en premier, les
chapitres 3 et 4 l'ont été après un Top Menu pendant une telle lecture. Les essais D2, D2b et D2c de la
grille départagent : chapitre 3 juste après l'insertion du disque, puis après un Top Menu, puis le même
bouton deux fois de suite.

### Disque n° 2 — fabriqué le 03/12/2026 à 10:35, image `5e1702f1…f019`

Dans `out\qualification-2\` ; repère « fabriqué le 03/12/2026 à 10:35 » en bas à droite du menu principal.
Un seul changement de fond : le découpage des segments de sous-titres (C9) — le FR n° 4 tient désormais en
deux segments de 65 522 et 5 526 octets, et le nouveau contrôle ne trouve aucun paquet non borné sur les
cinq clips. Navigation inchangée, octet pour octet (`index.bdmv`, `MovieObject.bdmv`, listes de lecture) :
D1 et D2 devraient s'y comporter comme sur le n° 1 ; D2 à D2c peuvent se faire sur l'un ou l'autre.

À refaire sur ce disque : C8 à C12, puis D1 en notant le son entendu ; D2 à D2c ; enfin D3 à F2.

Essais rapportés le 03/12/2026 :

| Tests | Résultat |
| --- | --- |
| **C9** | **KO, autrement** — le n° 4 et les suivants paraissent, mais **très brièvement** |
| **D1** | **KO** — toujours les sous-titres français (attendu : navigation inchangée) ; son entendu pas noté |
| autres | pas rapportés |

#### C9, suite — des sous-titres en éclair : l'horodatage

Le correctif du disque n° 2 a fait passer le n° 4 et les suivants ; reste leur durée. Relevé dans le clip :
chaque ensemble d'affichage arrive environ 0,67 s avant son instant — pas de retard de livraison — mais ses
segments portent **tous le même PTS** (l'instant d'affichage) et **aucun DTS**. Pour une platine, tout doit
alors être décodé à l'instant même où il faut l'afficher. Les outils de référence (tsMuxeR, BDSup2Sub)
suivent le modèle de décodeur du Blu-ray : le décodage commence avant l'affichage, le temps d'effacer le plan
graphique (64,8 ms en 1920 × 1080 à 256 Mb/s) et de transférer la fenêtre ; la palette est décodée à cet
instant, l'objet est prêt après son décodage (128 Mb/s), la composition s'affiche à l'heure prévue.

* **Correctif (disque n° 3)** : `bdmv/pgs.py` écrit ces PTS/DTS, segment par segment, avec des DTS
  strictement croissants. ffmpeg les reporte tels quels dans les PES (`tests/integration/test_pgs_mux.py`) ;
  l'outil contrôle le disque fini (« horodatés selon le modèle de décodeur », juge `bdmv/pes_check.py`).
* **C'est une hypothèse** : le DTS manquant n'explique pas, à lui seul, pourquoi le défaut commence au
  n° 4 — le premier gros objet (1 691 × 188 pixels, 72 Kio, deux segments) — ni pourquoi il touche ensuite
  les petits. Si le disque n° 3 montre encore des éclairs, les suspects suivants sont la taille de l'objet,
  son découpage et l'arrivée de ses 72 Kio d'un bloc. D'où la question posée en C9 : à quels temps chaque
  numéro paraît et disparaît, et si les n° 7 et 8 (une ligne) sont touchés aussi.
* **Limite connue** : la piste allemande (PGS **recopiée**) garde son horodatage d'origine, sans DTS ; elle
  n'a que de petits objets et passe C11.

#### D1, suite — un essai pour choisir le correctif

Pas de changement attendu sur le disque n° 2, et pas de nouvel indice : le son entendu tranchera (440 Hz,
audio refusé aussi ; 880 Hz, sous-titres seuls). Le correctif envisagé — régler les pistes dans l'objet du
titre, juste avant la lecture — suppose que la platine accepte à ce moment-là une piste qui n'est pas la
première. Le disque n° 3 le met à l'épreuve sans rien changer à `bdmvkit` : le **bonus** a désormais deux
pistes de sous-titres et démarre sur la **2** (anglais), que l'objet du titre choisit avant la lecture
(essai D3). Anglais en D3 : la voie est bonne pour D1. Français : la platine refuse aussi à cet endroit, et
il faudra une autre voie (menu contextuel pendant le film, par exemple).

### Disque n° 3 — fabriqué le 03/12/2026 à 13:51, image `bc2050c9…689e`

Dans `out\qualification-3\` ; repère « fabriqué le 03/12/2026 à 13:51 » en bas à droite du menu principal.
Tous les contrôles logiciels passent (24). Deux changements :

* **Horodatage des sous-titres rendus** (pistes FR et EN du film, pistes du bonus) : chaque composition
  porte un DTS, décodée de 1,7 à 74,7 ms avant son affichage (74,7 ms pour le FR n° 4) ; les données
  arrivent toujours environ 0,7 s avant l'heure. La piste allemande, recopiée, n'a pas changé.
* **Bonus à deux pistes de sous-titres** (1 français, 2 anglais), lancé sur la **2** : son objet exécute
  « Set Stream : sous-titres 2, affichés » puis lit la liste — essais D3 et E2 adaptés. Les menus et le
  reste de la navigation n'ont pas changé.

À faire sur ce disque : C8 à C12 (C9 jusqu'à 1:20, en notant les temps d'apparition et de disparition de
chaque numéro) ; D1 en notant le son entendu (440 ou 880 Hz) **et** la langue des sous-titres ; D3 (langue
affichée) ; D2 à D2c ; D4, D5 ; E1 à E3 ; F1. Et, si possible, le modèle et le micrologiciel de la platine.

**Premiers essais, sur logiciels** (rapportés le 03/12/2026) : VLC et VideoByte Lecteur Blu-ray lisent tout
correctement. Ils lisaient déjà sans défaut les disques n° 1 et 2 : ils ne reproduisent pas les défauts de la
platine et ne départagent donc ni C9 ni D1. L'essai sur la platine (une Panasonic assez ancienne, référence
non notée) attend de nouveaux BD-R.
