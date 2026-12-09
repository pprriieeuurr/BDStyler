# 6. Les menus

Un menu est un écran du disque : un fond, et dessus des textes, des images, des formes et des boutons.
Vous le dessinez comme une diapositive : cliquer, faire glisser, taper. Ce chapitre couvre tout, sauf
les boutons, qui ont [leur propre chapitre](07-buttons.md).

## Gérer les menus

* **Accueil › Nouveau menu** ajoute un menu vide.
* **Accueil › Renommer** et **Accueil › Supprimer** agissent sur le menu affiché dans l'éditeur (aussi
  dans **Création › Menu**, et d'un clic droit sur un menu dans le volet de gauche).
* **Accueil › Menu principal** fait du menu affiché le **menu principal** : celui que le disque montre
  à son démarrage, celui que ramène la touche **Top Menu** de la télécommande, et celui où mène « retour
  au menu principal ». Le menu principal a un ★ dans le volet de gauche. Un disque en a toujours un : le
  premier menu, sauf si vous en choisissez un autre.

Un disque peut avoir autant de menus que vous voulez : un pour les chapitres, un pour les langues, un pour
les bonus… Des boutons mènent de l'un à l'autre.

## Les propriétés d'un menu

Cliquez sur une partie vide du menu (ou appuyez sur **Échap**) : le volet **Propriétés** montre le menu
lui-même.

* **Nom** : le nom du menu dans BDStyler. Le spectateur ne le voit pas.
* **Résolution** : **1920 × 1080**, la taille de tout menu Blu-ray que grave BDStyler. Un projet fait
  avec une ancienne version de BDStyler peut avoir des menus en 1280 × 720 : ils s'ouvrent, mais ne
  peuvent pas être gravés. Choisissez 1920 × 1080 pour eux, puis réarrangez leurs éléments.
* **Bouton par défaut** : le bouton en surbrillance quand le menu apparaît ; **(premier bouton)** veut
  dire le premier bouton du menu.
* **Fond** et **Musique** : voir ci-dessous.

## Le fond

**Création › Couleur de fond** et **Création › Image de fond**, ou le groupe **Fond** des propriétés du
menu, où **Type** propose :

* **Couleur unie** : une seule couleur pour tout le menu.
* **Image fixe** : une image (PNG, JPEG, BMP, GIF, WebP ou TIFF), avec un **Ajustement** :
  * **Remplir (rogner)** : l'image remplit le menu ; ce qui dépasse de la forme 16:9 est coupé.
  * **Contenir** : toute l'image est montrée, avec la couleur de fond autour si sa forme n'est pas 16:9.
  * **Étirer** : l'image est étirée aux dimensions du menu, déformée s'il le faut.
* **Vidéo en boucle** : proposée, mais **pas encore gravée** : le disque utilise la couleur de fond à la
  place, et les vérifications le disent.

Meilleur résultat : une image de 1920 × 1080 pixels, ou plus grande, dans la forme 16:9.

## La musique

Un menu peut jouer une musique tant qu'il est affiché. Dans le groupe **Musique** des propriétés du menu,
**Choisir…** prend un fichier son (MP3, M4A, AAC, FLAC, OGG, Opus, WAV, WMA, AC-3, MKA) ; **Retirer**
l'enlève ; un menu sans musique est silencieux.

La musique joue en boucle tant que le menu est affiché. Une musique courte est répétée bout à bout pour
durer au moins cinq minutes.

> [!WARNING]
> **La musique des menus est expérimentale.** Sur le seul lecteur qui l'a jouée, chaque fois que la
> musique repartait, l'écran devenait noir quelques secondes et la surbrillance revenait au premier
> bouton. La version 1.0 change la façon dont le disque s'en occupe, mais aucun lecteur ne l'a jouée
> depuis. Essayez-la d'abord sur un disque réinscriptible.

## Ajouter des éléments

L'onglet **Insertion** (ou le groupe **Insérer** de l'onglet **Accueil**) ajoute :

| Élément | Ce que c'est | Raccourci |
|---|---|---|
| **Texte** | une ligne ou un paragraphe de texte | **T** |
| **Image** | un fichier image : un logo, une photo, un dessin avec transparence (PNG) | |
| **Forme** | une forme colorée : Rectangle, Ellipse, Triangle, Losange, Pentagone, Hexagone, Octogone, Étoile, Cœur, Flèche, Chevron, Parallélogramme, Croix, Banderole, Bulle de dialogue | |
| **Bouton** | quelque chose que le spectateur peut valider : voir [Les boutons](07-buttons.md) | **B** |

Le nouvel élément apparaît au milieu de la partie du menu que vous voyez, sélectionné : ses propriétés
sont à droite.

## Sélectionner, déplacer, redimensionner

* **Cliquez** sur un élément pour le sélectionner. **Ctrl**+clic ajoute un élément à la sélection, ou l'en
  retire. Faites glisser sur une partie vide du menu pour sélectionner tous les éléments d'un rectangle.
  **Ctrl+A** sélectionne tout ; **Échap** ne sélectionne plus rien.
* **Faites glisser** un élément sélectionné pour le déplacer. Les **flèches du clavier** le déplacent d'un
  pixel, **Maj**+flèches de dix.
* **Faites glisser une poignée** (les petits carrés autour de la sélection) pour la redimensionner.
* **Suppr** supprime la sélection.
* **Double-cliquez** sur un élément pour aller à son champ principal dans le volet **Propriétés** (le
  texte d'un texte, le libellé d'un bouton).

### Positions exactes

Le groupe **Géométrie** des propriétés donne la position (**X**, **Y** : le coin supérieur gauche, en
pixels, depuis le coin supérieur gauche du menu) et la taille (**Largeur**, **Hauteur**) de l'élément.
Tapez les nombres pour une mise en page exacte. Le menu mesure 1920 × 1080 pixels.

### Visible et verrouillé

* **Visible** : décochez-le pour cacher un élément. Un élément caché n'est pas montré dans l'éditeur et
  n'est pas gravé. Pratique pour essayer une variante sans rien supprimer.
* **Verrouillé** : un élément verrouillé ne peut pas être déplacé ni redimensionné par erreur, une image
  de fond par exemple.

## Organiser

### Aligner et répartir

**Accueil › Aligner** ouvre la liste :

* **Aligner à gauche**, **Centrer horizontalement**, **Aligner à droite** ;
* **Aligner en haut**, **Centrer verticalement**, **Aligner en bas** ;
* **Répartir horizontalement**, **Répartir verticalement** : des espaces égaux entre trois éléments ou
  plus ; les deux éléments des extrémités ne bougent pas.

Les alignements s'appliquent à toute la sélection. Un élément seul s'aligne sur le menu : **Centrer
horizontalement** le place au milieu de l'écran.

### Empiler

Les éléments sont posés les uns sur les autres, le dernier ajouté au-dessus. Pour changer cela :

| Commande | Raccourci |
|---|---|
| **Premier plan** | **Ctrl+Maj+]** |
| **Avancer** (d'un cran) | **Ctrl+]** |
| **Reculer** (d'un cran) | **Ctrl+[** |
| **Arrière-plan** | **Ctrl+Maj+[** |

### Grille, magnétisme et zones de sécurité

Dans l'onglet **Affichage** :

* **Grille** (**Ctrl+'**) dessine une grille sur le menu, pour aligner à l'œil.
* **Magnétisme** : les éléments déplacés et redimensionnés se posent par pas de dix pixels.
* **Zones de sécurité** : deux cadres. Certains téléviseurs coupent les bords de l'image : gardez les
  boutons dans le cadre extérieur (93 % de l'écran, la zone « action ») et les textes dans le cadre
  intérieur (90 %, la zone « titre »).

Rien de tout cela n'est gravé : ce sont seulement des aides dans l'éditeur.

## Copier, coller, dupliquer

* **Ctrl+C**, **Ctrl+X** et **Ctrl+V** copient, coupent et collent des éléments, dans un menu, d'un menu à
  l'autre, et même entre deux projets ouverts dans deux fenêtres de BDStyler.
* **Ctrl+D** duplique la sélection, légèrement décalée.
* Tout s'annule avec **Ctrl+Z**, autant de fois que vous voulez, et se rétablit avec **Ctrl+Y**.

## Les textes

Les propriétés d'un texte :

* **Contenu** : le texte lui-même ; **Entrée** commence une nouvelle ligne.
* **Police**, **Taille**, **Gras**, **Italique**.
* **Couleur** : cliquez sur la pastille pour choisir une couleur, avec son opacité.
* **Alignement** : **Gauche**, **Centré** ou **Droite**, dans le cadre du texte. Le texte commence en
  haut de son cadre.

Les polices sont celles de votre ordinateur. Le menu est dessiné en images à la fabrication du disque :
le lecteur n'a donc besoin d'aucune police ; mais un projet ouvert sur un autre ordinateur qui n'a pas la
police en montre une autre.

## Les images

* **Fichier** : l'image, avec **Parcourir**. Les images avec transparence (PNG) la gardent.
* **Ajustement** : **Remplir (rogner)**, **Contenir** ou **Étirer**, comme pour le fond.

## Les formes

* **Forme** : l'une des quinze formes.
* **Remplissage** : la couleur de l'intérieur, avec son opacité : un rectangle sombre à demi transparent
  derrière un texte le rend lisible sur n'importe quelle photo.
* **Contour** et **Épaisseur** : la bordure.
* **Rayon des coins** : des coins arrondis, pour les rectangles et les bulles de dialogue.
* **Rotation** : 0, 90, 180 ou 270 degrés, pour pointer une flèche ou un chevron dans un autre sens.

## Les couleurs de tout le projet

**Création › Palette de couleurs** liste chaque couleur qu'utilisent les menus, chacune avec ce qu'elle
peint, et un aperçu d'un menu.

![La palette de couleurs d'une série : les trois coloris de son modèle, chaque couleur des menus avec ce qu'elle peint, et le menu principal dans ces couleurs](../../images/color-palette.png)

* Cliquez sur une couleur pour la changer : elle change **partout** où elle sert, dans chaque menu,
  chaque élément gardant son opacité.
* Pour un projet fait à partir d'un modèle, les **Coloris** du modèle sont proposés aussi : un clic
  repeint tous les menus dans un autre coloris. Un élément que vous avez peint vous-même d'une autre
  couleur la garde.

Tout le changement s'annule d'un seul **Ctrl+Z**.

## Enregistrer vos menus comme modèle

**Fichier › Enregistrer comme modèle** garde les menus du projet, avec leurs images et leurs musiques,
comme un modèle à vous. Il est ensuite proposé dans les pages **Accueil** et **Nouveau**, à côté des
modèles de BDStyler. Voir [Templates](../../advanced-guide/05-templates.md) (en anglais) pour donner un
modèle à quelqu'un d'autre.

Suite : [Les boutons](07-buttons.md).
