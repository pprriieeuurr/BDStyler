# 6. Les menus

Un menu est un écran du disque : un fond, et dessus des textes, des images, des formes et des boutons.
Vous le dessinez comme une diapositive : cliquer, faire glisser, taper. Ce chapitre couvre tout, sauf
les boutons, qui ont [leur propre chapitre](07-buttons.md).

## Gérer les menus

* **Nouveau menu**, dans la barre d'outils (ou le bouton **+** et la carte **Nouveau menu** des menus, dans
  le volet de gauche), ajoute un menu vide.
* Un clic droit sur un menu dans le volet de gauche permet de l'**Ouvrir**, de le **Renommer…** ou de le
  **Supprimer** (**F2** et **Suppr** renomment et suppriment le menu sélectionné).
* **Dupliquer** (depuis la 2.3.0), dans le même menu du clic droit (ou **Ctrl+D** aussitôt après un clic sur le
  menu dans le volet de gauche), en fait une copie juste après lui, avec un numéro après son nom (**Chapitres
  (2)**). La copie a tout ce qu'a le menu : fond, musique, repères, éléments et groupes, boutons, leur
  navigation et le bouton par défaut. Un bouton qui mène à son propre menu mène à la copie ; les autres liens ne
  changent pas : rien ne mène à la copie tant que vous ne la choisissez pas pour un bouton, ou pour la [fin d'un
  titre](05-videos-and-titles.md#lecture). Le menu principal reste le même, et **Ctrl+Z** retire la copie. La
  [recherche de commande](04-the-window.md#la-barre-de-titre) propose la commande sous le nom **Dupliquer le
  menu**. La copie d'une page d'un menu de chapitres est un menu ordinaire : **Mettre à jour le menu de
  chapitres** n'y touche pas.
* **Définir comme menu principal**, dans le même menu du clic droit, en fait le **menu principal** : celui
  que le disque montre à son démarrage (sauf si un titre démarre le disque :
  [Vidéos et titres](05-videos-and-titles.md#lecture)), celui que ramène la touche **Top Menu** de la
  télécommande, et celui où mène « retour au menu principal ». Le menu principal a un ★ dans le volet de
  gauche. Un disque en a toujours un : le premier menu, sauf si vous en choisissez un autre.
* **Changer l'ordre des menus** (depuis la 2.3.0) : faites glisser l'image d'un menu à une autre place dans le
  volet de gauche, ou choisissez **Monter** et **Descendre** dans son menu du clic droit (**Monter le menu** et
  **Descendre le menu** dans la [recherche de commande](04-the-window.md#la-barre-de-titre)). Aussitôt après un
  clic sur un menu dans le volet de gauche, **Ctrl+↑** ou **Ctrl+←** le rapproche d'une place du début,
  **Ctrl+↓** ou **Ctrl+→** d'une place de la fin. Rien d'autre ne change : le menu principal reste le même,
  chaque bouton mène au même endroit, et **Ctrl+Z** remet les menus à leur place. Sur le disque, le menu
  principal vient en premier, puis les autres dans cet ordre.

Un disque peut avoir autant de menus que vous voulez : un pour les chapitres, un pour les langues, un pour
les bonus… Des boutons mènent de l'un à l'autre.

Le menu que la touche **Pop-up** de la télécommande ouvre par-dessus un film n'est pas de ceux-là : il
appartient à son titre ([plus bas](#le-menu-pop-up-dun-titre)).

**Les pages d'un menu de chapitres.** Quand un titre a beaucoup de chapitres, **Générer le menu de chapitres…**
(sous les chapitres, dans l'onglet **Titre**, [Vidéos et titres](05-videos-and-titles.md#chapitres)) fabrique les pages
pour vous, depuis la 2.2.0 : chacune est un menu à part, nommé « Page 1 — *Titre* », « Page 2 — *Titre* »… (le numéro
vient en premier, pour que le volet de gauche, qui coupe un long nom à sa fin, distingue encore les pages), avec un
bouton par chapitre et, dessous, **Précédent**, **Retour** et **Suivant** (pas de **Retour** quand les pages sont le
menu du disque). Ce sont des menus comme les autres, que vous pouvez ouvrir et changer à votre guise. Ce qu'il faut
savoir d'eux (pas encore essayés sur un lecteur) :

* Ils sont ajoutés après votre dernier menu, avec l'aspect du menu principal : son fond, ses boutons et sa police,
  copiés. **La musique d'un menu n'est pas copiée**, car chaque page est un clip à part. Une
  [vidéo derrière le menu principal](#une-vidéo-derrière-un-menu) est copiée, et chaque page a alors son propre clip
  avec cette vidéo, ce qui prend de la place sur le disque (la boîte **Générer** dit combien).
* **Avec un Retour, rien ne mène à la première page** : placez un bouton d'action **Aller à un menu** vers elle dans le
  menu où vous la voulez ([Les boutons](07-buttons.md)). Des pages qui sont le menu du disque n'ont rien à placer : la
  première est le menu principal ([Vidéos et titres](05-videos-and-titles.md#chapitres)).
* Quand les chapitres changent, **Mettre à jour le menu de chapitres** remet à jour les boutons que BDStyler a faits,
  ajoute ou retire des pages à la fin, et laisse vos changements : décorations, textes, fonds, boutons que vous avez
  faits et menu vers lequel **Retour** ramène. Un bouton qui lit un chapitre du titre, ou va à la page d'avant ou
  d'après, compte comme fait par BDStyler même si vous l'avez fait vous-même, et celui dont vous avez changé le texte
  reprend le nom de son chapitre. Chaque bouton garde la place de son nom (dans le bouton, ou à part : dessous, à
  droite, à gauche ou au-dessus de l'image), et un nouveau bouton prend celle du premier bouton de chapitre. Le nombre
  de colonnes et de lignes ne peut pas changer à la mise à jour : supprimez les pages et générez-les de nouveau.
* Si vous supprimez une page à la main, **Mettre à jour le menu de chapitres** la refait, et les boutons qui menaient
  à elle sont dirigés vers les pages qui restent. Un bouton à vous qui menait à une page qu'une mise à jour retire ne
  mène ensuite à rien : dirigez-le vers une autre page.
* Si vous supprimez le titre, ses pages restent, avec des boutons qui ne mènent nulle part : supprimez-les comme
  n'importe quel menu. Les pages qui sont le menu du disque partent au contraire avec leur titre, et les pages autour
  sont raccordées (une page où vous avez ajouté un bouton qui mène ailleurs reste). Un modèle que vous faites à partir
  d'un projet garde ses pages : une fois une vidéo dans chaque emplacement, remettez-les à jour avec **Mettre à jour
  le menu de chapitres**.
* Les images de la vidéo sur les boutons sont une expérience (la boîte **Générer** a une case pour elles). Avec elles,
  sa liste **Texte des boutons** (depuis la 2.10.0) dit où va le nom de chaque chapitre : **Dans le bouton**, sous l'image, pour
  commencer, ou **Dessous**, **À droite**, **À gauche** ou **Au-dessus** de l'image, sur une plaque à part
  ([le texte séparé de l'image](07-buttons.md#le-texte-séparé-de-limage)). L'image et sa plaque remplissent la place du
  bouton : avec le nom à droite ou à gauche, l'image est plus petite et garde ses proportions, et le nom passe sur
  plusieurs lignes s'il le faut ; avec le nom dessous ou au-dessus, l'image garde la largeur du bouton et montre une
  large bande de la vidéo, comme dans le bouton. Quand une grille serrée ou une bordure épaisse des boutons ne laisse
  pas la place pour cela (l'image serait réduite à un mince filet, ou la plaque trop étroite), les noms restent dans les
  boutons, et la boîte le dit. Quand des noms sont longs, les lettres des noms de chapitres rapetissent, de la même
  façon sur toutes les pages, pour qu'ils tiennent sur les plaques (dessous et au-dessus, d'un cinquième au plus pour vos propres noms) ; un
  nom très long, ou un nom long avec 4 ou 5 colonnes, peut rester coupé, avec « … », parfois plus court sur une plaque
  que dans le bouton. Une mise à jour du menu garde ensuite cette taille. Un bouton d'une page est un bouton comme un
  autre pour la **Palette de couleurs**, qui change ses couleurs avec celles des autres menus.

## Les propriétés d'un menu

Cliquez sur une partie vide du menu (ou appuyez sur **Échap**) : l'onglet **Propriétés** du volet de droite
montre le menu lui-même, en sections : **Menu**, **Fond**, **Musique** et **Informations**.

* **Nom** : le nom du menu dans BDStyler. Le spectateur ne le voit pas.
* **Résolution** : la taille du menu, qui est **la taille du disque** : 1920 × 1080 sur un disque normal,
  1280 × 720 sur un **disque 720p** (un format expérimental, lu en partie sur un seul lecteur à 50 images par seconde seulement : voir
  [Fabriquer le disque](09-making-the-disc.md)). Elle est affichée, non choisie. Un menu d'une autre
  taille (un projet fait pour un autre disque, ou avec une ancienne version de BDStyler) le dit en rouge
  sous la taille, et ne peut pas être gravé tant qu'il n'est pas converti : cliquez sur **Convertir au
  format du disque**. Le menu prend la taille du disque, et ses éléments, leur texte, leurs bordures, les
  contours et les ombres de leurs effets, et vos repères sont déplacés et redimensionnés dans la même
  proportion, en une seule étape pour **Ctrl+Z**. Un menu de 1280 × 720 converti en 1920 × 1080 puis
  ramené en 1280 × 720 peut se retrouver à un pixel près par endroits ; **Ctrl+Z** est le retour exact.
  Changer le format vidéo du disque convertit tous ses menus d'un coup.
* **Bouton par défaut** : le bouton en surbrillance quand le menu apparaît ; **(premier bouton)** veut
  dire le premier bouton du menu.
* **À la fin de sa durée** (depuis la 2.13.0, expérimental) : ce que fait la platine quand le menu a été
  affiché pendant sa durée ([Ce qui suit un menu](#ce-qui-suit-un-menu)).
* **Durée du menu** (depuis la 2.8.0), seulement pour un menu qui a une musique ou une vidéo derrière lui, ou
  quelque chose à faire à sa fin : combien de temps dure son clip sur le disque, ou combien de temps le menu
  reste affiché ([La durée d'un menu](#la-durée-dun-menu)).
* **Fond** et **Musique** : voir ci-dessous.
* **Informations** : le nombre d'éléments et de boutons du menu, le modèle du projet, et la
  [vérification Blu-ray](04-the-window.md#le-volet-propriétés).

## Le fond

Le fond se règle dans la section **Fond** des propriétés du menu (ou cliquez sur la ligne **Fond** en bas de
la [liste des calques](#les-calques)), où **Type** propose :

* **Couleur unie** : une seule couleur pour tout le menu.
* **Image fixe** : une image (PNG, JPEG, BMP, GIF, WebP ou TIFF), avec un **Ajustement** :
  * **Remplir (rogner)** : l'image remplit le menu ; ce qui dépasse de la forme 16:9 est coupé.
  * **Contenir** : toute l'image est montrée, avec la couleur de fond autour si sa forme n'est pas 16:9.
  * **Étirer** : l'image est étirée aux dimensions du menu, déformée s'il le faut.
* **Vidéo en boucle** (depuis la 2.8.0) : une vidéo joue derrière le menu, encore et encore. Elle a aussi un
  **Ajustement**. Voir [Une vidéo derrière un menu](#une-vidéo-derrière-un-menu).

Meilleur résultat : une image de 1920 × 1080 pixels, ou plus grande, dans la forme 16:9.

### Une vidéo derrière un menu

Choisissez **Vidéo en boucle** comme **Type**, puis prenez le fichier avec le bouton **…** de la ligne **Vidéo**
(MKV, MP4, MOV, AVI, M2TS, MTS, TS, M4V, WMV ; les autres fichiers avec « Tous les fichiers »). Les boutons, les textes
et les images du menu restent par-dessus la vidéo. **Ajustement** met la vidéo aux dimensions du menu, comme pour
une image : **Remplir (rogner)**, **Contenir** (la couleur de fond se voit autour d'elle) ou **Étirer**. Un fichier
que BDStyler ne peut pas lire, ou qui ne contient aucune vidéo, est refusé, et le menu ne change pas.

> [!WARNING]
> **Une vidéo derrière un menu est expérimentale : elle n'a jamais été essayée sur un lecteur.** Essayez-la d'abord
> sur un disque réinscriptible.

* **Le son de la vidéo ne s'entend pas.** Un menu ne joue que sa [musique](#la-musique) ; sans musique, il est
  silencieux.
* La vidéo joue **en boucle** tant que le menu est affiché. Elle est répétée pour remplir la
  [durée du menu](#la-durée-dun-menu), et coupée si elle est plus longue.
* L'éditeur, les images des menus dans le volet de gauche et la [simulation](08-trying-the-disc.md) ne montrent que
  la **première image** de la vidéo.
* Quand le disque est fabriqué, chaque menu qui a une vidéo reçoit un clip à lui, fait à partir de la vidéo. Cela
  prend quelques minutes pour chaque menu, et le clip prend **de la place sur le disque** : au plus environ 450 Mo
  pour un clip de cinq minutes sur un Blu-ray. Sous les champs, BDStyler dit combien de temps dure le clip de ce
  menu et combien de place il prend au plus. Une **Durée du menu** plus courte donne un clip bien plus petit.
* Si le fichier est déplacé, renommé ou supprimé, BDStyler refuse de fabriquer le disque tant que vous ne l'avez
  pas choisi à nouveau. Tant qu'aucune vidéo n'est choisie, la couleur de fond est utilisée.
* Un projet fait avec une version plus ancienne, qui avait déjà une vidéo en boucle, la met maintenant sur le
  disque.
* Un menu pop-up n'a pas de fond : il n'a pas de vidéo.

## La musique

Un menu peut jouer une musique tant qu'il est affiché. Dans la section **Musique** des propriétés du menu,
**Choisir…** prend un fichier son (MP3, M4A, AAC, FLAC, OGG, Opus, WAV, WMA, AC-3, MKA) ; **Retirer**
l'enlève ; un menu sans musique est silencieux.

La musique joue en boucle tant que le menu est affiché. Une musique courte est répétée bout à bout pour
durer au moins cinq minutes, sauf si vous choisissez une [durée pour le menu](#la-durée-dun-menu).

Depuis la 2.8.0, **Fondu d'entrée** et **Fondu de sortie**, affichés dès qu'une musique est choisie, font monter la
musique au début du menu et la font baisser à sa fin, sur une durée de 0 à 60 secondes (0 : pas de fondu). Chacun ne
s'applique **qu'une fois pour tout le clip**, et non à chaque répétition de la musique : le fondu de sortie vient
juste avant que le lecteur relance le menu. Un fondu plus long que le clip est raccourci. Changer la musique garde
les fondus.

> [!WARNING]
> **La musique des menus est expérimentale.** Deux lecteurs l'ont jouée. Sur le premier, chaque fois que
> la musique repartait, l'écran devenait noir quelques secondes et la surbrillance revenait au premier
> bouton. La version 1.0 a changé la façon dont le disque s'en occupe : le second lecteur, avec un disque
> de la version 1.0, n'a montré ni l'un ni l'autre ; le premier n'a pas été réessayé. Essayez-la d'abord
> sur un disque réinscriptible.

## La durée d'un menu

Un menu qui a une musique, ou une vidéo derrière lui, est un petit film que le lecteur relance quand il se
termine. Il peut alors y avoir un court moment de noir. Depuis la 2.8.0, **Durée du menu**, dans la section
**Menu**, dit combien de temps dure ce film :

* **Automatique (≥ 5 min)**, la valeur de départ : au moins cinq minutes, pour que le menu recommence rarement. La
  musique est jouée en entier, autant de fois qu'il le faut ; s'il y a aussi une vidéo, le menu dure au moins aussi
  longtemps qu'elle (jusqu'à 10 minutes). Avec une vidéo et sans musique, la vidéo est jouée en entier, autant de
  fois qu'il le faut ; une vidéo de plus de 10 minutes est coupée à 10 minutes.
* Une durée de votre choix, de 5 secondes à 1 heure : la musique et la vidéo sont répétées, ou coupées, pour la
  remplir exactement.

Une durée courte donne un disque plus petit et plus vite fait, mais le menu recommence plus souvent. Un menu fixe
(sans musique ni vidéo) n'est pas un tel film : il n'a ce champ qu'une fois choisi quelque chose pour
[sa fin](#ce-qui-suit-un-menu). Un menu pop-up ne l'a jamais.

## Ce qui suit un menu

Depuis la 2.13.0, **À la fin de sa durée**, dans la section **Menu** des propriétés d'un menu, dit ce que fait la
platine quand le menu a été affiché pendant sa durée :

* **Le menu recommence** (un menu avec une musique ou une vidéo) ou **Le menu reste affiché** (un menu fixe) : la
  valeur de départ, ce que faisait un disque jusque-là ;
* **Arrêter la lecture** : plus rien n'est lu ;
* **Lire « … »** : un titre du disque, le film par exemple, qui démarre alors tout seul si personne ne choisit ;
* **Retour au menu principal**, ou **Menu « … »** : un autre menu.

**Durée du menu** dit alors au bout de combien de temps. Un menu fixe affiche ce champ une fois une fin choisie :
60 secondes au départ, de 5 secondes à 1 heure. Un menu avec une musique ou une vidéo garde sa durée ; en
**Automatique (≥ 5 min)**, la fin n'arrive qu'au bout d'au moins cinq minutes.

> [!WARNING]
> **Expérimental : jamais essayé sur une platine.** Essayez d'abord sur un disque réinscriptible.

* Le temps est compté à partir de l'affichage du menu. Passer d'un bouton à l'autre ne le relance pas : quelqu'un
  qui lit encore le menu en est sorti quand il est écoulé. Afficher de nouveau le menu le relance.
* Pour que la fin ne soit pas atteinte à la main, le disque demande à la platine de refuser le chapitre suivant,
  l'avance rapide et le saut à un instant tant qu'un tel menu est affiché. Une platine peut tout de même finir un
  menu fixe avant l'heure, par sa touche **Lecture** par exemple.
* Une fin qui lit un titre le lit seul, même après **Tout lire**. Un bouton
  [**Reprendre la lecture**](07-buttons.md#le-bouton-reprendre-expérimental) ne sait alors plus où en était le
  film. Une fin qui montre un autre menu le garde.
* La [simulation](08-trying-the-disc.md) ne compte pas le temps : appuyez sur **Fin** dans un menu pour voir ce
  qui le suit.

## Ajouter des éléments

Le groupe **Ajouter** de la barre d'outils ajoute :

| Élément | Ce que c'est | Raccourci |
|---|---|---|
| **Texte** | une ligne ou un paragraphe de texte | **T** |
| **Image** | un fichier image : un logo, une photo, un dessin avec transparence (PNG) | |
| **Forme** | une forme colorée : Rectangle, Ellipse, Triangle, Losange, Pentagone, Hexagone, Octogone, Étoile, Cœur, Flèche, Chevron, Parallélogramme, Croix, Banderole, Bulle de dialogue | |
| **Bouton** | quelque chose que le spectateur peut valider : voir [Les boutons](07-buttons.md) | **B** |

Le nouvel élément apparaît au milieu de la partie du menu que vous voyez, sélectionné : ses propriétés
sont à droite. Vous pouvez aussi faire glisser une image depuis votre gestionnaire de fichiers et la déposer
sur le menu : elle devient une image.

## Sélectionner, déplacer, redimensionner

* **Cliquez** sur un élément pour le sélectionner. **Ctrl**+clic, ou **Maj**+clic, ajoute un élément à la
  sélection, ou l'en retire. **Ctrl+A** sélectionne tout, éléments verrouillés compris ; **Échap** ne
  sélectionne plus rien.
* **Tracez un rectangle** à partir d'une partie vide du menu pour sélectionner tous les éléments qu'il
  touche ; avec **Ctrl** ou **Maj** enfoncée, ils s'ajoutent à la sélection. Le rectangle peut aussi partir
  d'un élément [verrouillé](#visible-et-verrouillé), comme une image de fond ou le cadre de certains
  modèles, et il ne prend pas les éléments verrouillés : **Suppr** les laisse donc en place. Seule
  exception : l'élément verrouillé d'un [groupe](#grouper) qui a aussi des éléments non verrouillés. Il
  vient avec son groupe quand le rectangle touche l'un de ceux-là, et aucun rectangle ne part de lui.
* **Faites glisser** un élément sélectionné pour le déplacer. Les **flèches du clavier** le déplacent d'un
  pixel, **Maj**+flèches de dix.
* **Faites glisser une poignée** (les petits carrés autour de la sélection) pour la redimensionner. Avec plusieurs
  éléments sélectionnés, voir [Redimensionner plusieurs éléments à la
  fois](#redimensionner-plusieurs-éléments-à-la-fois).
* **Suppr** supprime la sélection.
* **Double-cliquez** sur un élément pour aller à son champ principal dans l'onglet **Propriétés** (le
  texte d'un texte, le libellé d'un bouton). Sur un élément d'un [groupe](#grouper), cela le sort aussi de son groupe.

### Positions exactes

La section **Position** de l'onglet **Propriétés** donne la position (**X**, **Y** : le coin supérieur
gauche, en pixels, depuis le coin supérieur gauche du menu) et la taille (**↔** largeur, **↕** hauteur) de
l'élément. Tapez les nombres pour une mise en page exacte. Le menu mesure 1920 × 1080 pixels (1280 × 720 sur
un disque 720p : la taille du menu est celle du disque). La section au-dessus, qui porte le nom de la sorte
d'élément (**Texte**, **Image**, **Forme** ou **Bouton**), contient son **Nom**, qui n'est que pour vous.

### Redimensionner plusieurs éléments à la fois

Depuis la 2.8.0, quand au moins deux éléments non verrouillés sont sélectionnés (ou un groupe), un cadre en
pointillés avec huit poignées les entoure. Faites glisser une poignée pour les redimensionner tous ensemble : ils
gardent leurs places les uns par rapport aux autres.

* Un **coin** garde les proportions tant que **Conserver les proportions** (ci-dessous) est cochée, comme au
  départ ; **Maj** enfoncée fait le contraire. Un **côté** n'étire que dans une direction.
* Le coin ou le côté opposé ne bouge pas, et les bords
  [s'accrochent](#grille-magnétisme-et-zones-de-sécurité). Un élément qui était dans le menu y reste, et aucun côté
  de plus de 16 pixels ne devient plus court que cela.
* Une forme tournée d'un autre angle qu'un quart de tour oblige toute la sélection à garder ses proportions. Un
  élément verrouillé reste tel quel ; un élément caché d'un groupe redimensionné en entier suit son groupe.
* Un bouton vidéo dont le texte est [séparé de l'image](07-buttons.md#le-texte-séparé-de-limage) est redimensionné
  avec son texte.
* Un seul **Ctrl+Z** annule tout le redimensionnement.

Dans l'onglet **Propriétés**, avec plusieurs éléments sélectionnés, **Zone de la sélection** donne la boîte qui
les contient tous : **X**, **Y**, **↔** (largeur) et **↕** (hauteur). Tapez **X** ou **Y** pour déplacer les
éléments ensemble, **↔** ou **↕** pour les redimensionner à partir du coin supérieur gauche. Deux cases décident
comment, pour les champs comme pour les poignées :

* **Conserver les proportions**, cochée au départ : la largeur et la hauteur changent ensemble.
* **Redimensionner aussi les textes**, décochée au départ : les lettres, les bordures, les coins arrondis, les
  contours et les ombres sont eux aussi redimensionnés, du plus petit des deux facteurs. Sans elle, ils gardent
  leur taille.

BDStyler ne retient pas les deux cases une fois la fenêtre fermée.

### Le style de plusieurs éléments à la fois

Depuis la 2.10.0, quand plusieurs éléments sont sélectionnés, l'onglet **Style** les règle ensemble. Il porte les sections de
chaque sorte d'élément de la sélection : **Police** pour les textes et les boutons, **Apparence (3 états)** pour
les boutons, **Contour** pour les textes et les boutons, **Remplissage et contour** et **Dégradé** pour les
formes, **Ombre** pour les textes, les formes et les boutons, **Opacité** pour les images. Sur un bouton,
**Contour** et **Ombre** sont ceux de [son libellé](07-buttons.md#le-contour-et-lombre-du-libellé). Une section
qui ne concerne que des boutons s'appelle **Contour du texte** ou **Ombre du texte**. Quand une partie
seulement des éléments est concernée, une ligne **Appliqué à :** dit lesquels.

* Là où les éléments diffèrent, un champ affiche **(plusieurs)**, une couleur montre les leurs côte à côte et
  une case est à moitié cochée. Rien ne change tant que vous ne changez pas vous-même un champ.
* La valeur que vous donnez va à tous les éléments qui ont ce réglage, verrouillés compris ; un seul
  **Ctrl+Z** l'annule.
* Dans un champ numérique qui affiche **(plusieurs)**, les flèches augmentent ou diminuent chaque élément à
  partir de son propre nombre, et un nombre saisi est donné à tous.
* L'image choisie pour un bouton est donnée à tous les boutons sélectionnés ; **×** la retire à tous.

### Visible et verrouillé

* **Visible** : décochez-le pour cacher un élément. Un élément caché n'est pas montré dans l'éditeur et
  n'est pas gravé. Pratique pour essayer une variante sans rien supprimer. Un élément caché ne peut plus être
  sélectionné sur le menu : pour le montrer de nouveau, cliquez sur son œil dans la [liste des
  calques](#les-calques).
* **Verrouillé** : un élément verrouillé ne peut pas être déplacé ni redimensionné par erreur, une image
  de fond par exemple.

L'œil et le cadenas de la [liste des calques](#les-calques) font la même chose, sans sélectionner
l'élément.

## Organiser

### Aligner et répartir

**Aligner**, dans la barre d'outils (ou dans le menu du clic droit), ouvre la liste :

* **Aligner à gauche**, **Centrer horizontalement**, **Aligner à droite** ;
* **Aligner en haut**, **Centrer verticalement**, **Aligner en bas** ;
* **Répartir horizontalement**, **Répartir verticalement** : des espaces égaux entre trois éléments ou
  plus ; les deux éléments des extrémités ne bougent pas.

Les alignements s'appliquent à toute la sélection. Un élément seul s'aligne sur le menu : **Centrer
horizontalement** le place au milieu de l'écran.

### Empiler

Les éléments sont posés les uns sur les autres, le dernier ajouté au-dessus. Pour changer cela, utilisez les
boutons **Premier plan**, **Arrière-plan**, **Avancer** et **Reculer** de la barre d'outils, ou le menu du
clic droit :

| Commande | Raccourci |
|---|---|
| **Premier plan** | **Ctrl+Maj+]** |
| **Avancer** (d'un cran) | **Ctrl+]** |
| **Reculer** (d'un cran) | **Ctrl+[** |
| **Arrière-plan** | **Ctrl+Maj+[** |

Vous pouvez aussi faire glisser une ligne de la [liste des calques](#les-calques) à la place voulue dans la
pile.

### Grouper

Sélectionnez deux éléments ou plus et appuyez sur **Ctrl+G** (le bouton **Grouper** de la barre d'outils,
ou clic droit) pour en faire un **groupe**. Les éléments d'un groupe sont traités comme un seul :

* un clic sur l'un d'eux, ou un rectangle de sélection tracé en travers d'un élément non verrouillé,
  sélectionne tout le groupe, éléments verrouillés compris ; **Ctrl**+clic (ou **Maj**+clic) sur l'un d'eux
  ajoute tout le groupe à la sélection, ou l'en retire ;
* un glissement ou les flèches du clavier déplacent le groupe d'un bloc ;
* les commandes d'empilement (**Premier plan**…) déplacent tout le groupe et gardent ses éléments les uns
  contre les autres : un autre élément ne se glisse jamais au milieu d'un groupe ;
* **Dupliquer** et **Coller** un groupe entier font un nouveau groupe à part ; la copie d'un seul élément
  d'un groupe n'entre dans aucun groupe.

Pour travailler sur un élément d'un groupe sans le quitter, **double-cliquez** dessus : l'élément est sorti
de la sélection, et le déplacement, le redimensionnement ou les propriétés ne s'appliquent qu'à lui, jusqu'à
ce que vous sélectionniez autre chose (le groupe redevient alors un tout). Regrouper des éléments qui
appartiennent déjà à des groupes les réunit en un seul groupe.

**Ctrl+Maj+G** (**Dissocier**) défait les groupes de la sélection : les éléments restent où ils sont,
sélectionnés. Les deux commandes sont une étape d'**Annuler**.

Un élément **caché** d'un groupe suit le groupe quand le groupe est déplacé en entier, pour qu'en le
montrant de nouveau on le retrouve à sa place ; il reste où il est quand un seul élément est déplacé ou
redimensionné. Un élément **verrouillé** reste où il est quand le groupe bouge, les autres se déplacent
autour de lui : pour déplacer un groupe qui contient un élément verrouillé, saisissez un autre de ses
éléments (saisir l'élément verrouillé ne déplace rien).

Les groupes sont enregistrés dans le fichier du projet, et ne font rien sur le disque : ils ne sont pas
gravés.

### Grille, magnétisme et zones de sécurité

Avec le bouton **Affichage**, en bas de la fenêtre :

* **Grille** (**Ctrl+'**) dessine une grille sur le menu, pour aligner à l'œil. Quand vous réduisez le zoom au
  point que ses lignes seraient plus proches que 6 pixels de l'écran, elles ne sont pas dessinées, mais la
  grille fonctionne toujours.
* **Pas de la grille** est l'écart entre deux lignes de la grille, et le pas du magnétisme : **5**, **10**
  (la valeur de départ), **20** ou **40** pixels du menu. Il s'applique à chaque menu ouvert et est retenu
  pour les suivants et pour les prochaines sessions (c'est une préférence, non une partie du projet).
* **Magnétisme** : pendant que vous déplacez ou redimensionnez un élément, il est attiré par ce qui est
  sur le menu, et par la grille là où rien n'est proche (ci-dessous).
* **Zones de sécurité** : deux cadres. Certains téléviseurs coupent les bords de l'image : gardez les
  boutons dans le cadre extérieur (93 % de l'écran, la zone « action ») et les textes dans le cadre
  intérieur (90 %, la zone « titre »).

**Ce qui attire un élément.** Quand l'élément que vous déplacez arrive à moins de **6 pixels de l'écran**
d'une ligne, il saute dessus, et une **ligne rose** en travers du menu montre ce sur quoi il se trouve,
jusqu'à ce que vous relâchiez la souris. Six pixels de l'écran, non du menu : la sensation est la même à
tous les zooms (à 50 %, cela fait 12 pixels du menu, à 200 % 3). Les lignes sont :

* le **bord gauche, le centre et le bord droit** des autres éléments, et leur bord haut, leur centre et
  leur bord bas (un bord gauche va aussi bien à un bord droit qu'à un autre bord gauche) ;
* les mêmes lignes du **cadre du menu** : ses bords et ses deux lignes médianes ;
* les **zones de sécurité**, seulement quand elles sont affichées ;
* les **repères** du menu, seulement quand les [règles](#règles-et-repères) sont affichées.

Chaque direction est indépendante : un élément peut rencontrer une ligne en travers et aucune dans le
sens de la longueur. Quand plusieurs lignes sont à portée, la plus proche l'emporte. Quand il n'y en a
aucune, l'élément se pose sur la **grille**. Un élément **verrouillé** attire les autres (il est à l'écran
et sert de bonne référence) ; un élément **caché** non. L'élément que vous déplacez, ou ceux que vous
déplacez avec lui, ne s'attirent jamais eux-mêmes. Un élément reste toujours dans le cadre.

Quand vous **redimensionnez**, le bord que vous tirez est attiré de la même façon (par les lignes en
travers, ou dans le sens de la longueur, qu'il peut atteindre) et montre sa ligne rose ; les autres bords
restent où ils sont.

**Plusieurs éléments à la fois.** Une sélection, ou un groupe, se déplace comme **une seule boîte** : la
boîte qui contient tous les éléments est ce qui s'accroche (à une ligne, ou à la grille) et ce qui est
gardé dans le cadre, et chaque élément se déplace de la même distance. Quand cette boîte est plus grande
que le menu (une forme peut dépasser du menu), elle est mise contre le bord du haut ou de gauche du
menu, mais pas plus loin que ne le permettent les vérifications : un élément qu'elles acceptent quand
vous appuyez sur le bouton de la souris n'est pas refusé après le glissement. Les éléments gardent leur
disposition entre eux, même s'ils ne sont pas sur la grille. Un élément **verrouillé** de la sélection
reste où il est et ne fait pas partie de la boîte.

**Magnétisme** désactivé coupe tout : ni ligne, ni grille, l'élément va où est la souris (il ne peut
toujours pas sortir du cadre). Les flèches du clavier ne changent pas.

Rien de tout cela n'est gravé : ce sont seulement des aides dans l'éditeur.

### Règles et repères

**Affichage › Règles et repères** (**Ctrl+R**) montre une **règle** en haut et une à gauche du menu. Elles
sont graduées en pixels du menu, avec un nombre de temps en temps qui dépend du zoom (tous les 100 pixels à
50 %, tous les 50 à 100 %…), et une marque sur chacune suit la souris. La partie plus claire d'une règle
est le menu. Les règles s'appliquent à chaque menu ouvert, aussi aux menus que vous ouvrirez plus tard ;
elles ne sont pas retenues pour la session suivante (elles démarrent cachées) et elles disparaissent
pendant la **simulation**, qui joue le menu, et reviennent avec elle.

Un **repère** est une ligne en travers de tout le menu que vous posez à la main pour aligner des
éléments : il est dessiné en cyan sur le menu, et il attire les éléments que vous déplacez (voir
[ci-dessus](#grille-magnétisme-et-zones-de-sécurité)). Il y en a deux sortes, **horizontaux** et
**verticaux**, autant que vous voulez dans chaque menu.

* **Faire un repère** : appuyez sur une règle avec la souris et tirez hors d'elle. Un repère horizontal
  sort de la règle du haut, un vertical de la règle de gauche. Pendant que vous tirez, le repère suit la
  souris et sa position, en pixels du menu, est écrite à côté. Relâchez la souris sur le menu pour le
  faire. **Échap** y renonce. Un repère relâché de nouveau sur la règle, ou au-delà du menu, n'est pas
  fait.
* **Où il se pose** : sur la **grille** tant que le magnétisme est actif (au pas de la grille), sur le
  pixel sous la souris quand le magnétisme est désactivé. Deux repères d'une même direction ne sont
  jamais au même endroit.
* **Déplacer un repère** : appuyez dessus avec la souris, à moins de 3 pixels de l'écran (pareil à tous
  les zooms), et tirez ; le pointeur montre que vous le tenez. Il suit la grille de la même façon. Un
  repère passe avant les éléments qu'il traverse : appuyer dessus ne les sélectionne ni ne les déplace.
  L'exception est la **poignée de redimensionnement** d'un élément sélectionné : elle garde la souris,
  pour qu'un repère le long du bord d'un élément ne lui prenne pas ses poignées.
* **Enlever un repère** : tirez-le de nouveau sur une règle, ou hors du menu, et relâchez.
* **Effacer les repères** (**Affichage › Effacer les repères**) enlève tous les repères du menu où vous
  êtes. La commande est grisée tant que ce menu n'a pas de repère et pendant la simulation.

Chaque repère fait, déplacé, enlevé ou effacé est une étape d'**Annuler** à part. Tant que les règles sont
cachées, les repères ne sont ni dessinés ni gérés et n'attirent rien ; afficher de nouveau les règles les
rend. Un repère qui est hors du cadre du menu (après un changement de résolution) est gardé, mais n'est
pas dessiné et n'attire rien.

Les repères appartiennent à leur menu : ils sont enregistrés dans le fichier du projet, copiés avec un
menu et rendus par **Annuler**. Ils ne font rien sur le disque : ils ne sont pas gravés. L'[éditeur
Android](../../advanced-guide/11-android.md) (en anglais) les garde dans le projet, sans les montrer ni
les modifier.

## Les calques

La **liste des calques** montre les éléments du menu ouvert dans une seule liste, celui du dessus en
haut : elle se lit comme la pile des éléments du menu, de l'avant vers l'arrière. Elle est dans le volet de
gauche, sous les menus et les titres ; affichez-la ou cachez-la avec **Affichage › Volet des calques**. Elle
suit le menu affiché dans l'éditeur.

Chaque ligne a le symbole de la sorte d'élément (bouton, texte, image ou forme), son nom, un **œil** et un
**cadenas**. Un élément qui n'a pas de nom à lui s'appelle d'après ce qu'il montre : le libellé d'un
bouton, la première ligne d'un texte, le fichier d'une image, la forme d'une forme. Le bouton en entonnoir
au-dessus de la liste ne garde que les lignes dont le nom ou le genre contient ce que vous tapez (**Échap**
ferme le champ). La dernière ligne, **Fond**, ouvre les [réglages du fond](#le-fond).

* **Sélectionner** : cliquez sur une ligne pour sélectionner l'élément sur le menu ; **Ctrl**+clic ajoute
  une ligne à la sélection ou l'en retire, **Maj**+clic sélectionne les lignes entre deux clics. La
  sélection du menu se voit aussi dans la liste, les deux concordent donc, également après **Grouper**,
  **Dissocier** ou **Annuler**. La seule ligne qui peut être sélectionnée sans que le menu suive est celle
  d'un élément caché (le menu ne peut pas le sélectionner) : elle reste en surbrillance jusqu'à ce qu'il
  soit montré de nouveau, puis la surbrillance disparaît, puisque rien n'est sélectionné sur le menu.
* **Œil** : cliquez dessus pour cacher l'élément ou le montrer de nouveau. Un élément caché est atténué
  dans la liste, et la liste est le chemin pour le retrouver, puisqu'un élément caché ne peut pas être
  sélectionné sur le menu. Survoler l'œil dit ce que fera le clic.
* **Cadenas** : cliquez dessus pour verrouiller l'élément ou le déverrouiller, comme avec **Verrouillé**
  dans les propriétés.
* **Renommer** : double-cliquez sur un nom, ou sélectionnez la ligne et appuyez sur **F2** ; tapez le
  nouveau nom et appuyez sur **Entrée** (**Échap** y renonce). Laisser le nom vide rend à l'élément le nom
  qu'il montre de lui-même. Le nom n'est que pour vous : il n'est pas gravé.
* **Réordonner** : faites glisser une ligne entre deux autres ; un trait montre où elle ira. Sélectionnez
  d'abord plusieurs lignes pour les déplacer ensemble ; elles gardent leur ordre. Déposé tout en bas, un
  élément passe à l'arrière.
* **Dupliquer et supprimer** : les deux boutons de l'en-tête de la liste, avant l'entonnoir, dupliquent ou
  suppriment les éléments sélectionnés, comme **Ctrl+D** et **Suppr** sur le menu. Un clic droit sur la
  liste ouvre les commandes du menu : couper, copier, coller, dupliquer, supprimer, tout sélectionner,
  aligner, grouper, dissocier, la place dans la pile, masquer ou afficher, verrouiller ou déverrouiller.
  Un élément masqué se réaffiche aussi de cette façon : sélectionnez d'abord sa ligne.

Chaque changement fait dans la liste est une étape d'**Annuler** à part, comme le même changement fait sur
le menu.

Un [groupe](#grouper) est une ligne avec ses éléments en dessous (ouvrez-le ou fermez-le avec la flèche).
L'œil et le cadenas de la ligne d'un groupe s'appliquent à chaque élément du groupe ; quand les éléments
diffèrent, ils montrent un demi-symbole, et un clic les cache ou les verrouille alors tous. Une ligne de
groupe est sélectionnée sur le menu en entier et ne peut pas être renommée. Dans la liste, les éléments se
déplacent entre eux et les éléments d'un groupe restent dans celui-ci : déposer un élément entre les
éléments d'un groupe, ou un élément d'un groupe en dehors de lui, est refusé (le trait ne s'affiche pas).
**Grouper** et **Dissocier** sont les moyens de changer qui est dans un groupe.

La liste n'est pas disponible (elle est grisée) pendant la simulation. Les calques ne sont qu'une aide de
l'éditeur : ce qui est gravé, c'est le menu tel que la liste le donne.

## Copier, coller, dupliquer

* **Ctrl+C**, **Ctrl+X** et **Ctrl+V** copient, coupent et collent des éléments, dans un menu, d'un menu à
  l'autre, et même entre deux projets ouverts dans deux fenêtres de BDStyler.
* **Ctrl+D** duplique la sélection, légèrement décalée. Un [groupe](#grouper) dupliqué ou collé est un
  nouveau groupe, distinct de l'original.
* Tout s'annule avec **Ctrl+Z**, autant de fois que vous voulez, et se rétablit avec **Ctrl+Y**.

## Les textes

Un texte a son **Contenu** dans l'onglet **Propriétés**, et son allure dans l'onglet **Style** :

* **Contenu** : le texte lui-même ; **Entrée** commence une nouvelle ligne, et **Tab** passe au champ
  suivant au lieu d'écrire une tabulation.
* **Police**, **Taille**, **Gras**, **Italique**.
* **Couleur** : cliquez sur la pastille pour choisir une couleur, avec son opacité.
* **Alignement** : **Gauche**, **Centré** ou **Droite**, dans le cadre du texte. Le texte commence en
  haut de son cadre.
* **Contour** et **Épaisseur du contour** : un trait de la couleur choisie autour de chaque lettre, de 0 à
  50 pixels ; à 0, pas de contour. Un contour sombre garde un texte clair lisible sur n'importe quelle
  photo.
* **Ombre** : cochez-la pour poser une [ombre](#les-ombres) sous le texte.

Les polices sont celles de votre ordinateur. Le menu est dessiné en images à la fabrication du disque :
le lecteur n'a donc besoin d'aucune police ; mais un projet ouvert sur un autre ordinateur qui n'a pas la
police en montre une autre.

## Les images

**Fichier** et **Ajustement** sont dans l'onglet **Propriétés**, **Opacité** dans l'onglet **Style** :

* **Fichier** : l'image, avec le bouton **…** pour la choisir. Les images avec transparence (PNG) la gardent.
* **Ajustement** : **Remplir (rogner)**, **Contenir** ou **Étirer**, comme pour le fond.
* **Opacité** : de 0 à 100 %. À 100 %, l'image est montrée telle quelle ; en dessous, ce qui est sous elle
  se voit au travers, pour un filigrane ou une photo qui ne doit pas attirer l'œil ; à 0 %, elle n'est pas
  dessinée du tout.

## Les formes

**Type** et **Rotation** sont dans l'onglet **Propriétés**, le reste dans l'onglet **Style** :

* **Type** : l'une des quinze formes.
* **Rotation** : n'importe quel angle de 0 à 359 degrés, dans le sens des aiguilles d'une montre, pour
  pointer une flèche dans un autre sens ou pencher une étoile. Voir [Tourner une
  forme](#tourner-une-forme).
* **Remplissage** : la couleur de l'intérieur, avec son opacité : un rectangle sombre à demi transparent
  derrière un texte le rend lisible sur n'importe quelle photo.
* **Contour** et **Épaisseur** : la bordure.
* **Rayon des coins** : des coins arrondis, pour les rectangles et les bulles de dialogue.
* **Dégradé** : cochez-le pour que l'intérieur de la forme aille de la couleur de **Remplissage** à la
  **Couleur de fin**, opacité comprise (un dégradé vers une couleur transparente s'efface). **Angle du
  dégradé** donne son sens, de 0 à 359 degrés : à 0°, il va de gauche à droite, à 90° de haut en bas, à
  180° de droite à gauche. Le dégradé tourne avec la forme, et la bordure garde sa propre couleur.
* **Ombre** : cochez-la pour poser une [ombre](#les-ombres) sous la forme.

### Tourner une forme

Une forme tourne autour du centre de sa boîte, le rectangle que donnent **X**, **Y**, **Largeur** et
**Hauteur**. La boîte, elle, ne tourne pas : une forme tournée peut donc en dépasser ; ce qui dépasse du
menu est coupé sur le disque, même si l'éditeur le montre autour du menu. Le cadre et les poignées de la
sélection tournent avec la forme : faites glisser une poignée pour redimensionner la forme le long de ses
propres côtés.

Un **quart de tour** (90 ou 270 degrés) est traité par la boîte que la forme remplit alors, une boîte
large devenue haute : c'est cette boîte que **X**, **Y**, **Largeur** et **Hauteur** montrent alors, qui
reste dans le menu (contre son bord du haut ou de gauche quand elle est plus grande que lui), qui
s'accroche, et sur laquelle les commandes d'**Aligner** se règlent. À tout autre angle, tout cela se
règle sur la boîte de la forme avant qu'elle tourne, et un redimensionnement n'est pas attiré par les
lignes du menu.

À un tel angle, une forme longue ne peut pas toujours être amenée contre un bord du menu : un rectangle
long et fin tourné de 80 degrés s'arrête bien avant les bords gauche et droit, car la boîte qui reste dans
le menu est celle d'avant la rotation. Pour la même raison, quand cette boîte touche un bord du menu,
certaines poignées n'agrandissent pas la forme, même du côté opposé à ce bord : éloignez d'abord la forme
du bord. Changer l'angle ne déplace jamais une forme : si elle dépasse alors du menu, elle y est coupée,
et le disque peut toujours être fabriqué.

Les rectangles et les ellipses tournent comme les autres formes. Dans un projet fait avec une version
antérieure de BDStyler, les formes ont l'allure qu'elles avaient : celle qui était tournée d'un quart de
tour est à la même place, et un rectangle ou une ellipse, qui ne tournait pas alors, a sa rotation remise
à 0.

## Les ombres

Un texte, une forme ou le libellé d'un bouton peut porter une ombre : son propre contour, d'une seule couleur,
décalé et flouté, dessiné sous lui. Cochez **Ombre** dans ses propriétés, puis réglez :

* **Couleur de l'ombre** : la couleur de l'ombre, avec son opacité. Au départ, une ombre est noire, à
  60 %.
* **Décalage horizontal** et **Décalage vertical** : de combien l'ombre est déplacée vers la droite et
  vers le bas, de −200 à 200 pixels. Un nombre négatif la déplace vers la gauche ou vers le haut ; 0 et 0
  la laissent juste sous l'élément, où un flou en fait un halo.
* **Flou** : sur combien de pixels le bord de l'ombre s'estompe, de 0 à 50 ; à 0, le bord est net.

L'ombre d'un texte ou d'un libellé suit ses lettres, avec leur contour si elles en ont un ; l'ombre d'une
forme suit la forme telle qu'elle est tournée, bordure comprise. Une ombre se voit au travers d'un élément
qui n'est pas opaque.

L'ombre et le contour d'un texte ou d'une forme sont dessinés autour de leur élément : ils peuvent dépasser de
son cadre, et du menu, où ils sont coupés. Ils ne comptent pas quand l'élément est déplacé, accroché ou aligné,
et un clic sur eux ne le sélectionne pas. Comme le reste du menu, ils font partie de son image de fond, en
pleines couleurs. Ceux du [libellé d'un bouton](07-buttons.md#le-contour-et-lombre-du-libellé) font au
contraire partie des images du bouton : ils sont coupés à ses bords et partagent les couleurs des boutons
([Menus in depth](../../advanced-guide/04-menus-in-depth.md), en anglais).

## Le menu pop-up d'un titre

Un titre peut avoir un menu à lui, qui s'ouvre par-dessus le film : son **menu pop-up**, une fonction
expérimentale.

![Le menu pop-up du titre « Jour 1 » dans l'éditeur : une barre sombre avec une ligne pour le son, une pour les sous-titres, une pour les chapitres et une pour les autres vidéos, sur l'écran gris qui tient la place du film](../../images/fr/popup-menu.webp)

Ses commandes sont sur le titre, pas dans la liste des menus :
[Vidéos et titres](05-videos-and-titles.md#menu-pop-up) dit comment le créer, l'ouvrir et le retirer. Une fois
qu'il est ouvert dans l'éditeur, ses textes, ses images, ses formes, ses boutons, ses calques et ses repères
sont ceux de n'importe quel menu, et **Ctrl+Z** aussi. Voici ce qui est différent :

* **Le film est derrière.** L'éditeur montre à sa place un écran gris foncé, qui n'est jamais gravé. Le menu
  n'a ni fond ni musique : ses propriétés n'en proposent pas. Laissez libre la plus grande partie de l'image,
  et posez les textes et les boutons sur une forme, comme la barre sombre du menu tout prêt : ils doivent se
  lire sur une scène claire comme sur une scène sombre. La barre et les noms des lignes de ce menu sont
  [verrouillés](#visible-et-verrouillé) : déverrouillez-les pour les déplacer.
* **Il n'a pas de nom à donner.** BDStyler l'appelle **Menu pop-up de « Film »**, d'après son titre, dont la
  ligne est celle qui est sélectionnée dans le volet de gauche tant que le menu est dans l'éditeur. Il ne peut
  pas être le menu principal, et aucun bouton ne peut y mener : seule la touche de la télécommande l'ouvre.
* **Ses boutons ne peuvent pas se chevaucher.** Le format des disques l'interdit, et les vérifications
  refusent le disque tant qu'ils ne sont pas écartés l'un de l'autre. Laissez **8 pixels ou plus** entre deux
  boutons, ou rien du tout : là où ils se touchent presque, le disque ne peut pas montrer ce qui est dessiné
  entre eux (la barre, par exemple), et les vérifications vous préviennent.
* **Il partage 254 couleurs** entre ses boutons, ses textes, ses formes et ses images, alors que le fond d'un
  menu ordinaire garde toutes les siennes. Les couleurs unies et les textes n'en souffrent pas ; une photo, un
  dégradé ou une ombre large peuvent montrer des paliers.
* **Il peut contenir une centaine de boutons**, tous à l'écran en même temps. Le menu tout prêt reste dans ce
  que le format permet ; un menu à vous qui n'y reste pas est refusé au début de la compilation, avec ce qu'il
  faut faire.

## Les couleurs de tout le projet

**Palette de couleurs…**, dans l'onglet **Style** quand rien n'est sélectionné (cliquez sur une partie vide
du menu), liste chaque couleur qu'utilisent les menus, chacune avec ce qu'elle peint, et un aperçu d'un
menu. Taper « palette » dans la [recherche de commande](04-the-window.md#la-barre-de-titre) l'ouvre aussi.

![La palette de couleurs d'une série : les trois coloris de son modèle, chaque couleur des menus avec ce qu'elle peint, et le menu principal dans ces couleurs](../../images/fr/color-palette.webp)

* Cliquez sur une couleur pour la changer : elle change **partout** où elle sert, dans chaque menu,
  chaque élément gardant son opacité.
* Pour un projet fait à partir d'un modèle, les **Coloris** du modèle sont proposés aussi : un clic
  repeint tous les menus dans un autre coloris. Un élément que vous avez peint vous-même d'une autre
  couleur la garde. Un [menu pop-up](#le-menu-pop-up-dun-titre) reste sombre : seuls ses boutons
  sélectionnés suivent le coloris.
* La couleur d'un contour, d'une ombre ou de la fin d'un dégradé ne fait partie des couleurs des menus que
  tant que cet effet est actif. Désactivé (un contour de 0 pixel, **Ombre** ou **Dégradé** décoché), elle
  n'est pas listée, et ni un changement de couleur ni un coloris n'y touche.

Tout le changement s'annule d'un seul **Ctrl+Z**.

## Donner à votre projet les menus d'un modèle

Un projet déjà fait peut prendre les menus d'un modèle (de BDStyler ou à vous) sans tout recommencer : ses
vidéos restent, avec leurs noms, leurs pistes, leurs chapitres et leurs réglages.

1. Le projet étant ouvert, cliquez sur **Fichier**, puis **Nouveau**.
2. Choisissez un modèle et un de ses coloris, puis cliquez sur **Appliquer au projet ouvert** (à côté de
   **Créer le projet**).
3. Une boîte montre quelle vidéo prend quel emplacement du modèle, dans l'ordre du projet ; **Monter** et
   **Descendre** le changent. Elle dit aussi ce que fait le changement : les menus remplacés, les vidéos
   que le modèle ne peut pas placer et ce que deviennent les menus de chapitres.
4. Cliquez sur **Appliquer**. **Ctrl+Z** rend le projet d'avant.

* **Tous les menus du disque sont remplacés** par ceux du modèle, avec leurs images et leurs textes. Le nom
  du projet et les réglages du disque restent.
* Le **titre** écrit sur le menu principal et sa **musique** sont gardés, même si le modèle a les siens, sauf
  si vous décochez leurs cases. Un titre trop long pour celui du modèle est écrit en plus petits caractères,
  et la boîte le signale s'il restait coupé. Un titre qui affiche le nom d'une vidéo n'est pas repris.
* Ce que fait le **menu principal** [à sa fin](#ce-qui-suit-un-menu), et au bout de combien de temps, est gardé
  aussi. Les fins des autres menus partent avec eux, et la boîte dit lesquelles.
* Un **emplacement sans vidéo** est retiré avec ses boutons, sauf si vous décochez **Retirer les
  emplacements sans vidéo**. Une **vidéo sans emplacement** reste sur le disque, sans bouton dans les menus
  (sauf pour un bouton **Tout lire**, qui la lit aussi).
* Un [menu de chapitres généré par BDStyler](05-videos-and-titles.md#chapitres) est refait dans le style du
  modèle quand celui-ci a un menu de chapitres pour cette vidéo ; sinon il est retiré, et la boîte le dit :
  **Générer le menu de chapitres** le refait.
* Une **vidéo sans chapitres** en reçoit, répartis sur sa durée, si les menus du modèle ont des boutons de
  chapitres pour elle ; la boîte le dit.
* Les [menus pop-up](05-videos-and-titles.md#menu-pop-up) que vous avez retouchés sont gardés (un bouton
  qui affichait un menu disparu affiche le menu du même nom, sinon le menu principal) ; les menus tout
  faits sont refaits aux couleurs des nouveaux menus, avec le contour et l'ombre qu'avaient leurs boutons.
  Une vidéo qui n'en avait pas en reçoit un tout prêt si le modèle en a (**Retirer le menu pop-up** l'enlève).

## Enregistrer vos menus comme modèle

**Fichier › Enregistrer comme modèle** garde les menus du projet, avec leurs images et leurs musiques,
comme un modèle à vous. Il est ensuite proposé dans les pages **Accueil** et **Nouveau**, à côté des
modèles de BDStyler. Dans la fenêtre qui demande son nom, une case de la partie **Images et musique** garde
un fichier **lié** au lieu de le copier seulement : chaque nouveau projet lit alors ce fichier tel qu'il est
(une vignette refaite pour chaque disque, par exemple). Une [vidéo derrière un
menu](#une-vidéo-derrière-un-menu) n'est pas gardée : le menu prend à la place sa couleur de fond unie. Les menus
pop-up des titres ne font pas partie du modèle : leurs boutons sont les pistes et les chapitres de vos vidéos. Un
[diaporama de photos](05-videos-and-titles.md#les-diaporamas-de-photos-expérimental) devient un emplacement vide,
comme toute vidéo. Pour un modèle qui propose plus de titres que vous n'avez de vidéos, [ajoutez des
emplacements vides](05-videos-and-titles.md#ajouter-un-emplacement-vide). Voir
[Templates](../../advanced-guide/05-templates.md) (en anglais) pour donner un modèle à quelqu'un d'autre.

Suite : [Les boutons](07-buttons.md).
