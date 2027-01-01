# 12. BDStyler sur Android

BDStyler fonctionne aussi sur les téléphones et tablettes Android (Android 8 ou plus récent, processeur
Arm 64 bits, ce qu'a presque tout téléphone récent). Il fabrique le disque sur le téléphone ; vous gravez
ensuite son image ISO sur un ordinateur, car les téléphones n'ont pas de graveur Blu-ray.

> [!WARNING]
> Le disque rapide a été essayé sur un téléphone. L'**éditeur de projets** n'a encore jamais servi sur un
> téléphone, et sur une tablette on l'a seulement vu s'ouvrir, dans la troisième bêta de la 2.0 : gardez une
> copie d'un projet avant de l'enregistrer par-dessus sur le téléphone, et signalez ce qui ne va pas, s'il vous
> plaît.

## Installer

1. Sur le téléphone, ouvrez la [dernière version](https://github.com/pprriieeuurr/BDStyler/releases/latest)
   et téléchargez `BDStyler-<version>-android-arm64.apk`.
2. Ouvrez le fichier téléchargé. Android demande, une fois, d'autoriser votre navigateur (ou votre
   gestionnaire de fichiers) à installer des applications inconnues : autorisez-le, puis installez.

BDStyler ne vient pas de Google Play, mais il est signé avec la clé du projet : chaque nouvelle version
s'installe par-dessus la précédente et garde vos données.

## Un disque de vos vidéos, vite

La partie **Disque de vidéos** de l'application fait un disque en quelques touchers :

1. **Choisir des vidéos** : jusqu'à huit vidéos du téléphone, puis **OK**.
2. **Modèle** : l'allure du menu, comme sur un ordinateur.
3. **Préparer le disque** : le téléphone analyse les vidéos, puis montre la cadence du disque et sa
   taille maximale. S'il manque de place, il le dit.
4. Changez le **Nom du disque** et les **Textes des menus** (chaque bouton et chaque texte).
5. **Compiler le disque**. Le **Mode brouillon** fait un disque rapide, non conforme, seulement pour
   essayer ; laissez-le désactivé pour un disque à graver.

La compilation continue écran éteint et pendant que vous utilisez d'autres applications ; une
notification montre son avancement. Elle dure à peu près autant que les vidéos, souvent plus : gardez le
téléphone branché. À la fin, le téléphone vérifie le disque avec les mêmes vérifications que
**Diagnostiquer un disque** sur un ordinateur, et l'image ISO se trouve dans le dossier
`Download/BDStyler` du téléphone (« Téléchargements » dans certaines applications).

Pour la graver : copiez l'image sur un ordinateur (avec un câble USB, une carte mémoire ou un dossier en
ligne), puis, dans BDStyler sur l'ordinateur, **Fichier › Graver une image ISO** (voir
[Graver](10-burning.md)).

## Modifier un projet

La partie **Projets** ouvre les mêmes projets `.bdstyler` que l'ordinateur, ou en crée de nouveaux :

* **Ouvrir un projet…** ouvre un projet copié sur le téléphone ; **Nouveau projet…** en crée un à partir
  d'un modèle, [des vôtres](#vos-propres-modèles) ou de BDStyler ; **Reprendre** ramène des modifications qui
  n'avaient pas été enregistrées.
* Trois onglets : **Menus**, **Titres** et **Disque**.
  * **Menus** : touchez un élément pour le sélectionner (appuyez longuement pour en
    [sélectionner plusieurs](#sélectionner-plusieurs-éléments-copier-et-coller)), faites glisser la sélection
    pour la déplacer, faites glisser le coin d'un élément seul pour le redimensionner. Ajoutez des textes, des
    images, des formes et des boutons ;
    réglez leurs couleurs, les actions des boutons et leur navigation ; le fond et la musique du menu ;
    ajoutez, dupliquez ou supprimez des menus, et choisissez le menu principal. Depuis la 2.11.0, les actions
    comptent **Lire des titres à la suite** ([comment](07-buttons.md#lire-des-titres-à-la-suite)), **Reprendre la
    lecture** ([expérimental](07-buttons.md#le-bouton-reprendre-expérimental)) et le choix d'un son ou de
    sous-titres **par leur langue** ([comment](07-buttons.md#choisir-par-la-langue)).
    Depuis la 2.8.0, une vidéo peut jouer derrière un menu (expérimental, jamais essayé sur un lecteur) :
    **Vidéo en boucle** dans **Fond**, puis **Vidéo** pour choisir un fichier du téléphone, et **Ajustement**.
    Le téléphone mesure la vidéo et refuse un fichier qu'il ne peut pas lire ([Une vidéo derrière un
    menu](06-menus.md#une-vidéo-derrière-un-menu)). Un menu avec une musique ou une vidéo a **Durée du menu (s,
    0 = automatique)**, et sa musique a **Fondu d’entrée (s)** et **Fondu de sortie (s)**, en secondes entières
    ([La durée d'un menu](06-menus.md#la-durée-dun-menu)). Depuis la 2.13.0, **À la fin de sa durée** dit ce qui suit un menu (expérimental : [Ce qui suit un menu](06-menus.md#ce-qui-suit-un-menu)). Un bouton qui montre une vidéo a un choix
    **Libellé** : **Dans le bouton**, **Sous l'image**, **À droite de l'image**, **À gauche de l'image** ou
    **Au-dessus de l'image** ([le texte séparé de l'image](07-buttons.md#le-texte-séparé-de-limage)). Faire
    glisser la plaque déplace tout le bouton ; le texte seul ne peut pas être déplacé sur le téléphone, et
    **Placé à la main** dit qu'un ordinateur l'a posé sur l'image.
    Un bouton peut montrer une image ([Les boutons](07-buttons.md#les-images-sur-un-bouton)) : dans son
    **Apparence**, **Image des trois états** avec son **Ajustement**, et **Image de cet état** pour l'état
    choisi au-dessus ; **Choisir…** prend une image du téléphone et **Retirer** l'enlève. Une image qui
    manque est dite sous son nom, et **Donner cette apparence aux boutons du menu** emporte les images avec
    les couleurs. Une image qui manque ou qui ne peut pas être lue laisse la simple boîte pour ce bouton,
    dans l'éditeur et sur le disque, comme sur un ordinateur ; un disque dont l'image est là mais que
    l'application ne peut pas dessiner parce que ffmpeg manque n'est pas fabriqué, comme pour toute autre
    image d'un menu.
    Les effets d'un texte, d'une image et d'une forme se règlent ici aussi, avec les mêmes champs et les
    mêmes limites que sur un ordinateur : **Contour**, **Ombre**, **Opacité**, **Rotation** et **Dégradé** (voir
    [Les menus](06-menus.md#les-textes)), tout comme le **Contour** et l'**Ombre** du
    [libellé d'un bouton](07-buttons.md#le-contour-et-lombre-du-libellé), sous sa police. Le menu est dessiné
    avec eux. Les boutons **−** et **+** d'un
    angle font le tour : de 345 à 0, et de 0 à 345. Les deux décalages d'une ombre peuvent être
    négatifs : leurs champs ouvrent donc le clavier des lettres, où le signe moins se trouve parmi les
    symboles (le clavier des chiffres de certains téléphones n'en a pas) ; le bouton **−** descend lui
    aussi sous zéro. **X** et **Y** ouvrent aussi le clavier des lettres tant que l'élément commence avant
    le menu, ce qu'une forme tournée d'un quart de tour peut faire. Les champs de **Position et taille**
    acceptent ce qu'ils affichent, même au-delà du menu : un élément qui commence au-dessus du menu, ou
    qui est plus haut que lui, garde son nombre, et **+** et **−** le font varier à partir de là : après
    un pas de l'un des deux, l'autre le ramène, sauf si ce pas a été écourté à une extrémité (à 0, à 1
    pour une taille, ou au bord droit ou inférieur du menu) : l'autre bouton fait alors un pas entier, et
    le nombre n'est plus celui d'avant. Un bouton peut ne rien donner, ou moins qu'un pas, quand l'élément
    atteint le bord droit ou le bord inférieur du menu, s'arrête quelques pixels avant ce bord, le dépasse
    ou est plus long que le menu, et après que l'élément a été modifié autrement que par ce champ, par
    exemple en le faisant glisser. Si vous touchez le nombre ou annulez une modification, ces limites sont
    reprises à partir de l'endroit où se trouve alors l'élément.
  * **Titres** : ajoutez des vidéos ou [un emplacement vide](05-videos-and-titles.md#ajouter-un-emplacement-vide)
    qui en attend une (**Ajouter un emplacement vide**) ; choisissez la vidéo d'un titre ou relisez-la
    (**Analyser à nouveau** : vos pistes et leurs réglages sont gardés, alors que choisir une vidéo les refait ;
    absent de l'application jusqu'à la version 2.10.5), réglez ses chapitres (aussi des chapitres
    automatiques, ceux de la vidéo, ou ceux d'un [fichier de chapitres](05-videos-and-titles.md#fichiers-de-chapitres)),
    les pages de son menu de chapitres (**Générer le menu de chapitres**,
    puis **Mettre à jour le menu de chapitres** quand les chapitres changent : des pages de 3 colonnes sur 2
    lignes, **Retour** au menu principal, l'aspect du menu principal, pas d'image de la vidéo ; voir [Les
    menus](06-menus.md#gérer-les-menus), les pages n'ont pas encore été essayées sur un lecteur, et rien ne mène
    à la première avant que vous ajoutiez un bouton **Aller à un menu** vers elle), ses pistes audio et ses
    sous-titres, et ce qui se passe à sa fin. Son menu pop-up est [plus bas](#le-menu-pop-up-dun-titre).
    Sous chaque piste de sous-titres dessinée à partir d'un texte (un fichier de sous-titres, une
    piste texte de la vidéo), **Couleur des lettres** et **Taille des lettres** lui donnent un aspect à
    elle au lieu de celui du disque (depuis la 1.5.0) ; une piste en images copiée garde les images
    qu'elle a, et une note le dit. **Décalage (ms)** déplace toute la piste dans le temps, pour toute piste
    qui va sur le disque, une piste copiée aussi : un nombre positif la retarde, un nombre négatif
    l'avance. Le champ ouvre le clavier des lettres, où le signe moins se trouve parmi les symboles, et les
    boutons **−** et **+** le changent de 100 ms (un nombre négatif saisi sur l'ordinateur est montré et gardé).
    **Sous-titres forcés (expérimental)** marque la piste comme forcée, pour une piste que BDStyler dessine
    ou convertit (une piste PGS copiée garde ses propres indicateurs, et l'interrupteur est désactivé
    pour elle) ; aucune platine n'a été essayée avec lui, et ce qu'une platine fait d'une piste forcée
    quand les sous-titres sont coupés n'est pas connu. **Garder les styles du fichier (expérimental)**
    vaut pour une piste venue d'un fichier ou d'un flux ASS ou SSA : elle est dessinée avec les couleurs
    et aux endroits que dit son script, au lieu de l'aspect du disque (l'interrupteur est désactivé pour
    toute autre piste) ; aucune platine n'a été essayée avec lui (voir
    [Vidéos et titres](05-videos-and-titles.md#sous-titres)). Sous chaque piste audio,
    **Son sur le disque** choisit, comme sur l'ordinateur, entre
    **Convertie en AC-3 si besoin** et **Son d'origine (expérimental)**, et dit ce que la piste devient sur
    le disque (voir
    [Vidéos et titres](05-videos-and-titles.md#le-son-dune-piste--converti-ou-loriginal)).
    Un [diaporama de photos](05-videos-and-titles.md#les-diaporamas-de-photos-expérimental) (expérimental) fait
    sur un ordinateur montre son nombre de photos : vous pouvez renommer ses chapitres, ou mettre une vidéo à sa
    place avec **Remplacer par une vidéo…**, mais ni en faire un, ni changer ses photos, leurs durées ou sa
    musique.
  * **Disque** : le nom du projet, le **Nom du volume** (le nom du disque), le type de disque (depuis la
    2.6.0, DVD-5 et DVD-9 aussi : [les disques AVCHD sur
    DVD](09-making-the-disc.md#disques-avchd-sur-dvd-expérimental), expérimental), la qualité
    vidéo, le **Format vidéo** (1080, ou 720p, expérimental : lu en partie sur un seul lecteur, à 50 images par seconde seulement ; le
    choisir convertit les menus et déplace la cadence, comme sur l'ordinateur), la cadence (la liste est
    celle du format), la taille, la couleur, le contour et la marge des sous-titres, et le fond derrière
    eux (depuis la 1.5.0, les trois derniers ; le fond est expérimental et a sa note sous sa ligne ; il n'y
    a pas d'aperçu sur le téléphone), le **Débit AC-3** (le débit du son converti
    en AC-3 : [Fabriquer le disque](09-making-the-disc.md#encodage)), **Normaliser le volume** (depuis la
    1.3.0 : tout son encodé est amené à -23 LUFS, décoché par défaut, avec une note sous les réglages qui
    dit ce qu'il fait), **Au démarrage du disque**, les couleurs du projet, et **Vérifier**, qui liste les
    problèmes. La police des sous-titres choisie sur un ordinateur est gardée et enregistrée, et une note
    la montre, mais elle ne peut pas être changée ici : le téléphone dessine les sous-titres avec Liberation
    Sans, et **Vérifier** le dit quand le projet nomme une autre police.
* **Annuler** et **Rétablir**, **Enregistrer** et **Enregistrer sous…**.

Quand vous compilez un projet sur le téléphone, il est compilé avec les réglages qu'il contient, y compris
**Normaliser le volume** : le téléphone mesure alors chaque son avec son propre ffmpeg, et une piste AC-3
qui serait copiée est encodée à nouveau, ce que **Son sur le disque** dit. Le niveau a été vérifié par une
mesure logicielle sur un ordinateur (voir [Fabriquer le disque](09-making-the-disc.md#encodage)) ; **la
mesure n'a pas encore été essayée sur un téléphone**, et la compilation est plus longue avec elle.

Un projet enregistré sur le téléphone garde les chemins qu'utilise l'ordinateur. Si une vidéo ou une
image du projet n'est pas sur le téléphone, l'application liste les **Fichiers introuvables** : copiez-les
sur le téléphone, puis **Les retrouver sur ce téléphone** ; ils sont retrouvés par leur nom.

Ce que le téléphone ne fait pas : grouper ou dissocier des éléments (un groupe fait sur un ordinateur se
sélectionne et se déplace d'un seul tenant), faire ou modifier un diaporama, importer un projet DVDStyler, et
graver. Une forme tournée d'un autre angle qu'un quart de tour est dessinée tournée, mais le cadre autour
d'elle, celui que vous faites glisser et que vous redimensionnez, est celui de sa boîte avant qu'elle tourne.

### Sélectionner plusieurs éléments, copier et coller

Depuis la 2.11.0.

* **Touchez** un élément pour le sélectionner ; un groupe fait sur un ordinateur se sélectionne en entier, et
  un second toucher ne garde que cet élément. **Appuyez longuement** pour ajouter un élément à la sélection, ou
  l'en retirer. Touchez un endroit vide pour ne rien sélectionner. Dans la liste des éléments sous le menu (sur
  une tablette, dans les calques du panneau latéral), un toucher sélectionne un élément seul, et un appui long
  l'ajoute à la sélection ou l'en retire.
* Faites glisser la sélection pour la déplacer d'un bloc ; les éléments verrouillés restent où ils sont.
* Au-dessus du menu, des boutons agissent sur la sélection : **Dupliquer**, **Supprimer**, **Disposition**,
  **Aligner**, **Répartir** (à partir de trois éléments), **Copier** et **Couper** ; une fois quelque chose
  copié, **Coller**. Plusieurs éléments s'alignent sur la boîte qui les contient tous, un élément seul sur le
  menu. Sur une tablette, copier, couper, coller, aligner, répartir et l'ordre sont dans la barre d'outils, et un
  clavier marche aussi : **Ctrl+C**, **Ctrl+X**, **Ctrl+V**, **Ctrl+A** (tout sélectionner), **Ctrl+D**
  (dupliquer), **Suppr**, **Échap**, et les flèches pour déplacer la sélection (de 10 pixels à la fois avec
  **Maj**).
* Ce que vous copiez peut être collé dans un autre menu, ou un autre projet, tant que l'application reste
  ouverte. C'est le presse-papiers de BDStyler, pas celui du téléphone : il est perdu quand Android ferme
  l'application, et rien ne passe du téléphone à l'ordinateur. Ce qui est collé garde sa place, ou se décale un
  peu quand il couvrirait exactement un élément. Des boutons collés ensemble gardent les flèches entre eux.

### Essayer le disque à l'écran

Depuis la 2.11.0, **▶ Simuler** (au-dessus du menu ; sur une tablette, **Simuler** dans la barre d'outils, ou
**F5** au clavier) joue le disque à l'écran, comme [sur un ordinateur](08-trying-the-disc.md). Rien ne peut
être modifié pendant ce temps ; **Revenir à l’édition**, ou le geste Retour, ramène à l'éditeur, sur le dernier
menu vu.

* La simulation part du menu affiché (d'un menu pop-up, son film en lecture, le menu ouvert). Elle ne joue pas
  ce que le disque joue d'abord.
* Touchez un bouton du menu pour l'actionner, ou servez-vous de la télécommande dessinée à l'écran : **Top
  Menu**, **Menu pop-up**, les flèches et **OK**, **Chapitre précédent**, **Chapitre suivant** et **Fin du
  titre** (dans un menu qui a une fin, **Fin de la durée du menu**). Un clavier marche aussi (les flèches, **Entrée**, **Début** pour Top Menu, **Pg Préc**, **Pg Suiv**,
  **Fin** et **P**), de même que les flèches et **OK** d'une télécommande.
* Les vidéos ne sont pas montrées : un écran sombre donne le titre, le chapitre et les pistes, au-dessus d'une
  barre des chapitres.
* Si le disque ne peut pas encore être fait, un message dit pourquoi, et seuls les menus s'essaient : les
  flèches et les boutons qui mènent à un menu fonctionnent, les vidéos ne démarrent pas.

### Vos propres modèles

Depuis la 2.11.0, le téléphone fait et garde des modèles à vous, comme l'ordinateur.

* Dans l'éditeur, **⋮ › Enregistrer comme modèle…** (sur une tablette, **Fichier › Enregistrer comme
  modèle…**) : donnez-lui un **Nom** (et, si vous voulez, une **Description**), puis **Enregistrer le modèle**.
  Les menus sont gardés, avec leurs images et leur musique ; les vidéos, les sous-titres, les chapitres et les
  menus pop-up ne le sont pas : chaque titre devient un emplacement à remplir.
* **Nouveau projet…** les liste sous **Mes modèles**. Le **⋮** de l'un d'eux propose **Exporter…** (un fichier
  `.bdtemplate`, le même que sur un ordinateur), **Renommer…** et **Supprimer**. **Importer un modèle…** en
  ajoute un qu'on vous a donné, ou que vous avez exporté de votre ordinateur. La partie **Disque de vidéos** ne
  propose que les modèles de BDStyler.
* Les modèles sont gardés dans l'application : la désinstaller, ou effacer ses données, les supprime. Exportez
  ceux que vous voulez garder. Un projet fait à partir d'un de vos modèles reçoit une copie de ses fichiers,
  dans `Download/BDStyler/Media/Templates`.

> [!WARNING]
> La sélection de plusieurs éléments, le copier-coller, la simulation et vos propres modèles n'ont pas encore été
> essayés sur un téléphone ni sur une tablette. Gardez une copie d'un projet avant de le modifier.

### Le menu pop-up d'un titre

Un titre peut avoir un **menu pop-up** (depuis la 2.4.0, expérimental) : le menu que la touche **Pop-up** de
la télécommande ouvre par-dessus le film pendant sa lecture
([Vidéos et titres](05-videos-and-titles.md#menu-pop-up)). Le téléphone fait le même que l'ordinateur.

* Dans l'onglet **Titres**, sous les sous-titres du titre, **Créer le menu pop-up** fait un menu tout prêt à
  partir des pistes et des chapitres du titre et des autres vidéos, et l'ouvre dans l'onglet **Menus**. **Modifier le menu
  pop-up** ouvre celui que le titre a déjà.
* **Refaire le menu pop-up** en met un nouveau, tout prêt, à sa place. Il sert rarement : tant que vous
  n'avez changé que les couleurs du menu, et le contour et l'ombre de ses libellés, il suit le titre de
  lui-même, comme sur l'ordinateur. Tout ce que vous y avez changé, couleurs, contour et ombre compris, est
  perdu quand vous le refaites. **Retirer le menu pop-up** l'enlève. Aucun des deux ne demande de
  confirmation : **Annuler** fait revenir le menu.
* Dans l'onglet **Menus**, la liste des menus le donne après les autres, sous le nom de **Menu pop-up de
  « Film »**. Il se modifie comme eux, par-dessus une image du film, ou un gris foncé quand le téléphone n'en
  a pas à montrer ; cela n'est jamais gravé. Il n'a pas de nom à donner, ni fond ni musique. Il ne peut être
  ni dupliqué ni choisi comme menu principal, et aucun bouton ne peut y mener.
* **Chaque bouton le referme.** Un bouton sans action ne fait que cela, et dit **Fermer le menu**. **Ajouter
  une action** commence par un chapitre du même titre. Vous tapez le numéro d'une piste ou d'un chapitre,
  comme pour tout bouton sur le téléphone : les listes que l'ordinateur a pour ce menu n'y sont pas.
* Pour voir le menu s'ouvrir par-dessus le film avant de graver, appuyez sur
  [**▶ Simuler**](#essayer-le-disque-à-lécran) depuis ce menu : le film est montré comme un écran sombre avec
  son nom.

> [!WARNING]
> Rien de tout cela n'a encore été essayé sur un téléphone ni sur une tablette, et un seul lecteur a montré un
> menu pop-up, fait sur un ordinateur. Et un projet enregistré par cette version de BDStyler, avec ou sans
> menu pop-up, ne peut plus être ouvert par la version 2.10 ni par les précédentes, sur un téléphone comme sur
> un ordinateur : mettez BDStyler à jour sur chacun.

## Sur une tablette

Sur un grand écran, l'éditeur affiche **la fenêtre de la version 2.0**, celle de l'ordinateur : les
mêmes projets, les mêmes modifications, les mêmes disques. Ce qui décide, c'est la taille de la fenêtre,
pas l'appareil : au moins **840 dp de large et 480 dp de haut**. Une tablette tenue à l'horizontale les
a. Un téléphone à l'horizontale fait en général moins de 480 dp de haut, et une tablette tenue à la
verticale ou en écran partagé moins de 840 dp de large : ils gardent les trois onglets ci-dessus, et
l'écran change quand la fenêtre est redimensionnée, avec le projet tel qu'il était. Sur une tablette,
toute l'application (la liste des projets, celle des vidéos, les licences) prend les couleurs de la
fenêtre.

* **En haut** : le nom du projet et s'il est enregistré, le menu **Fichier** (enregistrer, enregistrer
  sous, enregistrer comme modèle, compiler, fermer), annuler, rétablir, enregistrer, et la **recherche de
  commandes** (au clavier : Alt+Q), qui trouve les principales commandes de la fenêtre par leur nom (Fichier,
  Édition, Ajouter, Organiser, Menu et Affichage, qui contient le zoom et les modes). À droite de la barre, deux
  boutons montrent ou masquent le panneau latéral et l'inspecteur.
* **Barre d'outils** : ajouter un texte, une image, une forme ou un bouton ; ajouter des vidéos ou un
  menu ; copier, couper et coller ; aligner, répartir et ordonner la sélection ; **Simuler**. À droite, la
  **jauge du disque** dit jusqu'où le disque peut grossir par rapport à la place de son type, en bleu, ambre ou
  rouge ; elle ouvre **Compiler**, qui contient les réglages, les couleurs, les problèmes et la
  compilation.
* **À gauche** : les **menus**, en petites images (touchez-en un pour l'ouvrir, touchez longuement pour le
  dupliquer, le supprimer, en faire le menu principal ou régler sa navigation automatique), les **titres
  et vidéos**, et les **calques** du menu : celui de devant en premier, avec un œil (afficher ou masquer)
  et un cadenas (verrouiller) sur chacun, et un filtre par type.
* **Au milieu** : le menu. Pincez pour zoomer, faites glisser un doigt sur le fond gris pour le déplacer ;
  la barre du bas a le zoom (de 5 % à 800 %), 100 % et **Ajuster à la fenêtre**.
* **À droite** : l'**inspecteur** : **Propriétés**, **Titre**, **Navigation** et **Style** de ce qui est
  sélectionné (l'élément, sinon le menu, ou le titre choisi dans le panneau latéral). Les effets d'un
  élément ([Les menus](06-menus.md#les-textes)) sont dans son onglet **Style** : **Contour** et **Ombre**
  d'un texte ou du libellé d'un bouton, **Opacité** d'une image, **Dégradé** et **Ombre** d'une forme ; la **Rotation** d'une forme
  est dans la section **Forme** de l'onglet **Propriétés**. Quand plusieurs éléments sont sélectionnés, il dit
  combien, avec des boutons pour les dupliquer ou les supprimer ; **Navigation** et **Style** ne valent que
  pour un seul élément.
* **Le menu pop-up d'un titre** ([plus haut](#le-menu-pop-up-dun-titre)) : les commandes qui le créent,
  l'ouvrent, le refont et le retirent sont dans l'onglet **Titre** de l'inspecteur ; celles du menu affiché
  sont aussi dans son onglet **Propriétés**. La barre d'état dit alors **Menu pop-up de « Film »**, et la
  ligne de ce titre est marquée dans le panneau latéral, dont les petites images sont celles des autres menus.
* **Sombre ou clair** : **Affichage**, dans la barre d'état, propose **Selon le système** (par défaut),
  **Sombre** ou **Clair**.

La fenêtre fait les mêmes modifications que l'éditeur du téléphone. Pas encore là, par rapport à
l'ordinateur, entre autres : la grille et les zones de sécurité, les règles et les repères, le groupement des
éléments, la gravure, et une couleur principale autre que le bleu. Les vidéos que
vous choisissez pour un menu ou un titre ouvrent toujours la liste du téléphone, en plein écran.

Comme sur le téléphone, une forme tournée d'un autre angle qu'un quart de tour est dessinée tournée,
mais le cadre autour d'elle, celui que vous faites glisser et que vous redimensionnez, est celui de sa
boîte avant qu'elle tourne.

> [!WARNING]
> Une tablette a affiché cette fenêtre une fois, dans la troisième bêta de la 2.0 (elle s'est ouverte sur un
> nouveau projet), mais aucun projet entier n'a été rapporté comme modifié sur l'une d'elles, et cette version
> a seulement été compilée et vérifiée. Gardez une copie d'un projet avant de l'enregistrer par-dessus, et
> signalez ce qui s'affiche ou fonctionne mal.

## Le disque d'essai

**Compiler un disque d’essai** fabrique un film de 4 secondes avec des sous-titres et un menu, le compile
et le vérifie : un moyen rapide de vérifier que BDStyler fonctionne sur votre téléphone.

## Licences

L'écran **Licences** montre la licence de chaque composant que contient l'application, ffmpeg compris.

Suite : [Glossaire et questions](13-glossary-and-faq.md).
