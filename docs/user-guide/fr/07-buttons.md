# 7. Les boutons

C'est le bouton qui rend un menu interactif : le spectateur le met en surbrillance avec les flèches de la
télécommande et le valide avec **OK**. Chaque bouton a une **allure** (en trois états), une ou plusieurs
**actions**, et des **voisins** (le bouton où mène chaque flèche).

Ajoutez-en un avec **Bouton**, dans la barre d'outils (ou **B**). Ses propriétés remplissent le volet de
droite : son libellé et ses actions dans l'onglet **Propriétés**, son allure dans l'onglet **Style**, les
flèches dans l'onglet **Navigation**.

## Le libellé et la police

* **Libellé** (onglet **Propriétés**) : le texte écrit sur le bouton, comme « Lecture » ou « Chapitre 3 ».
* **Police**, **Taille**, **Gras**, **Italique** (onglet **Style**) : comme pour un texte.

### Le contour et l'ombre du libellé

Les sections **Contour du texte** et **Ombre du texte** de l'onglet **Style**, sous la police, gardent un
libellé lisible sur une photo ou une vidéo derrière le menu. Elles se règlent comme celles d'un texte
([Les textes](06-menus.md#les-textes), [Les ombres](06-menus.md#les-ombres)) et valent pour les trois états.
Les lettres gardent leur taille, leur place et leurs lignes.

* Le contour et l'ombre font partie des trois images du bouton : ce qui dépasserait du bouton (sa boîte, avec
  la plaque d'un [texte séparé de l'image](#le-texte-séparé-de-limage)) est coupé. Laissez de la place au
  bouton autour de ses lettres pour un contour large ou une ombre éloignée.
* Leurs couleurs comptent parmi les 254 que partagent les boutons d'un menu : une ombre douce ajoute des
  nuances.
* Les boutons neufs, les modèles et les menus pop-up tout prêts n'en ont pas tant que vous ne les activez pas ;
  un menu de chapitres généré reprend ceux du bouton dont il prend l'allure. Un menu pop-up que BDStyler refait
  de lui-même garde les vôtres ; **Refaire le menu pop-up** repart sans eux.
* L'application **Android** les règle aussi. **Non essayé sur une platine de salon.**

## L'allure, en trois états

Un bouton est dessiné trois fois, car le spectateur doit voir où est la surbrillance :

* **Normal** : le bouton quand il n'est pas en surbrillance ;
* **Sélectionné** : le bouton mis en surbrillance par les flèches ;
* **Activé** : le bouton à l'instant où **OK** est pressé, avant que son action ait lieu.

La section **Apparence (3 états)** de l'onglet **Style** a un onglet par état, avec :

* **Fond** : la couleur de l'intérieur du bouton (entièrement transparente pour un bouton fait de texte
  seul) ;
* **Bordure** et **Épaisseur** : le cadre autour ;
* **Texte** : la couleur du libellé.

**Rayon des coins** arrondit les coins d'un rectangle ou d'une bulle de dialogue, pour les trois états
(voir [La forme d'un bouton](#la-forme-dun-bouton)). Pour voir tous les boutons du menu dans un état,
utilisez **Affichage**, en bas de la fenêtre : **État normal**, **État sélectionné** ou **État activé**.

Pour donner à plusieurs boutons la même police et la même allure d'un coup, sélectionnez-les tous
([le style de plusieurs éléments](06-menus.md#le-style-de-plusieurs-éléments-à-la-fois)).

> [!TIP]
> Faites ressortir nettement l'état **Sélectionné** : une autre couleur de fond, ou une bordure épaisse.
> Sur un téléviseur vu depuis le canapé, un changement discret passe inaperçu.

## La forme d'un bouton

**Forme** (depuis la 2.3.0), en haut de la section **Apparence (3 états)** de l'onglet **Style**, donne à un
bouton l'une des quinze [formes des décorations](06-menus.md#les-formes) : rectangle (par défaut, comme avant),
ellipse, triangle, losange, étoile, cœur, flèche, bulle de dialogue et les autres. Un bouton a **une seule forme
pour ses trois états** : d'un état à l'autre changent les couleurs, la bordure et l'image. Chaque choix est une
étape pour **Ctrl+Z**.

* Le **fond**, la **bordure** et une [image](#les-images-sur-un-bouton) suivent le contour, et l'image est
  coupée à ce contour. Une [vignette vidéo](#les-vignettes-vidéo) se place à l'intérieur de la forme, où
  elle peut être bien plus petite que dans un rectangle, surtout dans une forme étroite comme un triangle ou
  une croix : agrandissez le bouton pour la voir.
* Le **libellé** garde la largeur qu'il a dans un rectangle et se place là où la forme laisse le plus de
  place. Dans une forme qui se resserre, comme un triangle, un losange ou une étoile, un libellé long
  dépasse du contour, sur le menu : agrandissez le bouton, ou réduisez les lettres.
* **Rayon des coins** n'arrondit que les coins d'un **rectangle** et d'une **bulle de dialogue** ; il est
  grisé pour les autres formes.
* Pour le disque, un bouton reste sa **boîte** entière, le rectangle qui le contient : gardez les boîtes de
  deux boutons séparées, même quand leurs formes ne se touchent pas. Quand son
  [texte est séparé de l'image](#le-texte-séparé-de-limage), cette boîte contient les deux.
* L'application **Android** montre une forme choisie sur l'ordinateur et la conserve, mais ne permet pas
  d'en choisir une.

Les formes des boutons ne sont **pas encore essayées sur un lecteur**.

## Les images sur un bouton

Au lieu d'une couleur unie, un bouton peut montrer une image : une illustration, une photo,
une icône. Elle se choisit dans la section **Apparence (3 états)** de l'onglet **Style**, avec les mêmes
types de fichier qu'une image fixe du menu (PNG, JPEG, BMP, GIF, WebP ou TIFF). Un bouton sans image montre
sa couleur unie, comme avant.

* **Image des trois états** (au-dessus des onglets des états) : une image pour le bouton, dans ses trois
  états. **…** choisit le fichier, **×** l'enlève, et le champ accepte aussi un chemin tapé ou collé.
  Dessous, **Ajustement** dit comment l'image remplit le bouton : **Remplir (rogner)** (le choix par
  défaut) le couvre et coupe ce qui dépasse, **Contenir** montre toute l'image et laisse le fond autour
  d'elle, et **Étirer** lui donne la forme du bouton.
* **Image**, au bas de chaque onglet des états (**Normal**, **Sélectionné**, **Activé**) : une image pour
  cet état seul, que cet état montre **à la place** de celle des trois états. Laissée vide, l'état montre
  l'image des trois états, ou aucune s'il n'y en a pas.

Chaque choix, changement ou retrait est une étape pour **Ctrl+Z**. L'image se montre aussitôt dans
l'éditeur, dans l'état choisi avec **Affichage**, en bas de la fenêtre.

Voici comment elle est dessinée, de l'arrière vers l'avant : la couleur de **Fond** de l'état, l'image, la
**Bordure**, puis le **libellé**. Donc :

* l'image remplit tout le bouton, bordure comprise, et elle est coupée au contour du bouton (ses coins
  arrondis, pour un rectangle) ;
* le **Fond** est la plaque derrière l'image : il se voit là où l'image est transparente, et au travers
  là où elle est translucide. Pour une image qui doit se suffire, rendez le fond entièrement transparent ;
* le **libellé** reste par-dessus l'image. Laissez-le vide pour une illustration qui porte son propre
  texte, ou choisissez une couleur de **Texte** qui se lit sur l'image ;
* avec une seule image pour les trois états, ce qui distingue les états, c'est ce qui est dessiné par-dessus :
  un **Fond** translucide, une **Bordure** épaisse d'une couleur nette en **Sélectionné**, la couleur du
  texte. Ou donnez à l'état **Sélectionné** une image à lui.

> [!WARNING]
> Une image qui n'est plus là quand le disque est fabriqué (déplacée, supprimée) ou qui ne peut pas être
> lue laisse la simple boîte dans cet état : le fond, la bordure et le libellé, sans image. La boîte
> **Compiler le disque** vous en avertit, en nommant le menu, le bouton et le fichier, avant que rien ne soit
> encodé, et le disque est tout de même fabriqué. Dans l'éditeur, la simple boîte se montre aussitôt.

> [!NOTE]
> Les boutons d'un menu se partagent **254 couleurs** en tout. Une image faite de quelques aplats les
> garde ; une photo est réduite aux couleurs qui restent, et peut donc montrer des **bandes** là où elle
> se fond ; beaucoup de boutons avec beaucoup de photos rendent la réduction plus grossière pour tous.
> Une image est aussi réduite à la taille du bouton : une très grande photo ne pèse donc pas plus sur le
> disque qu'une petite. Les images sur les boutons ne sont **pas encore essayées sur un lecteur** :
> faites d'abord un disque réinscriptible ou un dossier ([Fabriquer le disque](09-making-the-disc.md)), et
> essayez-le sur votre lecteur.

[Comment l'image est dessinée et écrite sur le disque](../../advanced-guide/04-menus-in-depth.md#the-picture-of-a-button) (en anglais).

## Ce que fait un bouton : ses actions

La section **Actions à la validation** de l'onglet **Propriétés** liste ce qui se passe quand le spectateur
appuie sur **OK**. Le bouton **+** (**Ajouter une action**) en ajoute une ; pour chaque action, choisissez sa
sorte :

| Action | Fait | Réglages |
|---|---|---|
| **Aucune action** | rien | |
| **Lire un titre** | lit un titre depuis son début | **Titre** |
| **Lire des titres à la suite** | lit plusieurs titres, l'un après l'autre ([ci-dessous](#lire-des-titres-à-la-suite)) | **Titres lus à la suite** |
| **Aller à un menu** | affiche un menu | **Menu** ; **(menu principal)** suit le menu principal, même si vous le changez plus tard |
| **Lire à partir d'un chapitre** | lit un titre à partir de l'un de ses chapitres | **Titre**, **Chapitre** |
| **Reprendre la lecture** (expérimental) | revient à la vidéo quittée, là où elle en était ([ci-dessous](#le-bouton-reprendre-expérimental)) | aucun |
| **Choisir la piste audio** | change de bande-son | **Choisir par** : son numéro sur le disque, ou sa [langue](#choisir-par-la-langue) |
| **Choisir les sous-titres** | affiche une piste de sous-titres, ou aucune | **Choisir par** : son numéro (ou **Désactivés**), ou sa [langue](#choisir-par-la-langue) |

Un bouton peut combiner des actions : **Choisir la piste audio 2**, puis **Choisir les sous-titres 1**,
puis **Lire un titre** : le spectateur a le film dans la deuxième langue avec les premiers sous-titres.
L'ordre de la liste ne compte pas pour les réglages, mais :

* un bouton fait **un seul saut** : seul le premier **Lire**, **Aller à** ou **Reprendre la lecture** est
  gardé, et les vérifications le disent s'il y en a d'autres ;
* les numéros des pistes sont ceux de la colonne **Disque** de l'[onglet Titre](05-videos-and-titles.md#pistes-audio).

**Monter**, **Descendre** et **Supprimer l'action** réordonnent et retirent les actions. BDStyler résume
les actions d'un bouton en une phrase, comme « Choisir la piste audio 2 puis Lire le titre « Film » ».

### Lire des titres à la suite

Nouveau dans la 2.11.0. Un bouton peut lire plusieurs titres l'un après l'autre, sans revenir au menu entre
eux : les épisodes d'une soirée, ou les moments d'un mariage.

1. Sélectionnez le bouton. Dans **Actions à la validation**, cliquez sur **+**, et choisissez **Lire des
   titres à la suite** dans **Action**.
2. La liste **Titres lus à la suite** montre chaque titre du projet, avec une case à cocher. Une nouvelle
   action les a tous cochés, dans l'ordre du projet ; les titres cochés sont numérotés dans l'ordre où ils
   seront lus.
3. Décochez les titres dont vous ne voulez pas. Pour changer l'ordre, utilisez les flèches **Monter le titre**
   et **Descendre le titre**.

Sur le disque :

* le premier titre de la suite démarre tout de suite, et chaque titre est suivi du suivant ;
* après le dernier, le disque fait ce que ce titre dit dans **À la fin** (en général, le retour au menu). Le
  réglage **À la fin** des titres qui le précèdent n'est pas suivi pendant la suite ;
* un titre lancé par son propre bouton suit toujours son réglage **À la fin** : choisissez-y le menu si
  « l'épisode 3 » seul ne doit pas enchaîner sur l'épisode 4 ;
* les choix de son et de sous-titres du même bouton valent pour tous les titres de la suite ;
* dans le [menu pop-up](05-videos-and-titles.md#menu-pop-up), un bouton qui reste dans le titre en lecture (un
  chapitre, ou son début) laisse la suite continuer ; un bouton qui lance une autre vidéo y met fin.

Seul un bouton peut lancer une suite (ni la fin d'un titre, ni le démarrage du disque). Une suite compte au
moins un titre, et chaque titre une seule fois. **Pas essayé sur une platine.**

Les modèles **Série**, **Mariage**, **Voyage** et **Bébé** s'en servent : chaque titre revient au menu à sa
fin, et un bouton **Tout lire** (**Tout le voyage** dans Voyage) les enchaîne. Un projet fait avec l'un de ces
modèles avant la 2.11.0 garde ses titres enchaînés l'un à l'autre par **À la fin** : pour le changer,
choisissez le menu dans chaque **À la fin** et donnez au bouton cette action.

### La langue choisie est retenue

Quand un bouton choisit une piste audio ou des sous-titres, le disque s'en souvient : **chaque titre lancé
ensuite** joue cette piste, s'il en a une (de ce numéro, ou dans cette langue). Un titre qui ne l'a pas joue
sa première piste audio, et ses propres sous-titres **Au lancement**. C'est ainsi que fonctionne un menu
« Langues » : le spectateur choisit une fois, et tout le disque suit.

> [!NOTE]
> Avec **Numéro de piste**, le disque retient un **numéro**, pas une langue. Si la « piste 2 » est l'anglais
> dans un titre et un commentaire dans un autre, le spectateur aura le commentaire dans celui-là. Donnez le
> même ordre aux pistes de tous les titres, ou [choisissez par la langue](#choisir-par-la-langue).

### Choisir par la langue

Nouveau dans la 2.11.0. Sur un bouton d'un menu du disque, **Choisir la piste audio** et **Choisir les
sous-titres** ont un réglage **Choisir par** :

* **Numéro de piste** (par défaut) : la piste de ce numéro dans la colonne **Disque**, comme ci-dessus ;
* **Langue** : la liste **Langue** propose les langues des pistes audio, ou des sous-titres, que vos titres
  mettent sur le disque, chacune écrite dans sa propre langue (« Français », « English », « Deutsch » ; une
  langue écrite dans un autre alphabet est nommée dans la langue de la fenêtre). **Choisir par** est grisé
  quand aucune piste n'a de langue connue.

Chaque titre joue alors sa **première** piste dans cette langue, quelle que soit sa place : quand un titre en a
plusieurs, comme une bande-son et un commentaire, vérifiez leur ordre. Un titre qui n'a pas de piste dans cette
langue joue sa première piste audio, ou garde ses propres sous-titres **Au lancement**. Les vérifications de la
boîte **Compiler le disque** nomment ces titres (sauf les diaporamas, et les titres sans aucun son ou sans
aucun sous-titre) et ceux qui ont plusieurs pistes dans la langue ; si la première de plusieurs pistes de
sous-titres est forcée et qu'une complète la suit, elles disent de monter la complète au-dessus d'elle, avec
les flèches de la section **Sous-titres** de l'onglet **Titre**. Le choix dure jusqu'à ce qu'un autre bouton
choisisse un numéro, **Désactivés** ou une autre langue. **Pas essayé sur une platine.**

### Le bouton Reprendre (expérimental)

Nouveau dans la 2.11.0, **expérimental : jamais essayé sur une platine**. **Reprendre la lecture** ramène le
spectateur à la vidéo qu'il a quittée pour aller dans les menus : mettez cette action sur un bouton du menu
principal, par exemple.

* Une vidéo est « quittée » quand le spectateur appuie sur **Top Menu** pendant qu'elle joue, ou sur un bouton
  de son menu pop-up qui mène à un menu. Parcourir les menus, ou appuyer de nouveau sur **Top Menu**, n'y
  change rien.
* Le bouton reprend la vidéo là où elle en était (un lecteur peut repartir d'une image voisine), avec le son et
  les sous-titres qu'elle avait. Si elle faisait partie d'une suite de titres, la suite continue.
* Seule la dernière vidéo quittée est retenue : en lancer une autre la remplace. Sans vidéo à reprendre (quand
  le disque vient de démarrer, ou après la fin de la vidéo), le bouton ne fait rien.
* Un son ou des sous-titres que le spectateur choisit entre-temps dans les menus valent pour les vidéos lancées
  ensuite : la vidéo reprise garde les siens.
* Seuls les boutons des menus du disque ont cette action : pas ceux d'un menu pop-up. N'en faites pas le
  bouton par défaut du premier menu, puisqu'il n'y a rien à reprendre quand le disque démarre.

### Dans le menu pop-up d'un titre

Les boutons d'un [menu pop-up](05-videos-and-titles.md#menu-pop-up) ont les mêmes actions, à quelques
différences près :

* **Chaque bouton referme le menu.** Un bouton sans action ne fait que cela : **Fermer le menu** est écrit là
  où les autres menus disent **Aucune action**.
* **Choisir la piste audio** et **Choisir les sous-titres** agissent tout de suite sur le film, qui continue.
  Les pistes sont celles du titre, dans une liste qui donne leurs numéros et leurs langues (il n'y a pas ici de
  choix par la langue). Le choix est retenu pour les titres lancés ensuite, comme plus haut. Si le titre n'a
  plus cette piste, le bouton laisse le son ou les sous-titres comme ils sont, et les vérifications le disent.
* **Lire à partir d'un chapitre** du même titre y va sans relancer le film. Les chapitres sont eux aussi dans
  une liste, avec leurs noms et leurs instants. **Lire un titre** du même titre revient à son début, sans
  quitter le film non plus (**Depuis le début** dans le menu tout prêt).
* **Aller à un menu**, et **Lire un titre** ou **Lire à partir d'un chapitre** quand il s'agit d'un autre
  titre, quittent le film, comme le font les boutons de n'importe quel menu. **Lire des titres à la suite**
  commence sa suite par son premier titre.
* **Reprendre la lecture** n'est pas proposé : le film joue encore sous le menu.
* **Pas d'image d'une vidéo.** Une [vignette vidéo](#les-vignettes-vidéo) est gravée dans le fond d'un menu,
  et un menu pop-up n'a pas de fond : ses boutons n'ont pas de section **Vignette vidéo**. Un bouton qui a
  déjà une vignette (copié d'un autre menu, par exemple) montre le signe de lecture, sur le disque aussi, et
  les vérifications le disent ; choisissez **(aucune — texte seul)** dans **Titre source** pour la retirer.
  Une [image](#les-images-sur-un-bouton) et une [forme](#la-forme-dun-bouton) y sont comme sur tout bouton.

## Passer d'un bouton à l'autre : la navigation

Sur un lecteur, les flèches de la télécommande vont d'un bouton au suivant. Pour chaque bouton et chaque
flèche, BDStyler enregistre le bouton où elle mène.

* **Calculer la navigation du menu**, dans l'onglet **Navigation** d'un bouton (ou du menu, quand rien n'est
  sélectionné), les calcule toutes d'après la position des boutons : ↓ va au bouton le plus proche en
  dessous, et ainsi de suite. Relancez-la après avoir déplacé des boutons. Dans une grille de boutons,
  comme une page de chapitres, ← et → passent aussi de la fin d'une ligne au début de la suivante, et du
  dernier bouton au premier ; ← depuis le premier chapitre d'une page mène à **Précédent**, →
  depuis le dernier à **Suivant**.
* Pour en changer une à la main, l'onglet **Navigation** d'un bouton a une liste par direction (**Haut**,
  **Bas**, **Gauche**, **Droite**) ; **(aucun)** veut dire que cette flèche ne fait rien.
* **Sélectionné à l'ouverture du menu** fait de ce bouton celui qui est en surbrillance quand le menu
  apparaît (le **Bouton par défaut** du menu).

**Affichage › Liens de navigation** dessine des flèches entre les boutons, et **Affichage › Numéros des
boutons** les numérote, pour vérifier les chemins d'un coup d'œil. Un bouton affiché trop petit pour porter
son numéro n'en a pas tant que vous ne zoomez pas. La meilleure vérification reste la
[simulation](08-trying-the-disc.md) : allez partout avec les flèches.

Les vérifications de la boîte **Compiler le disque** vous préviennent d'un bouton qu'aucune flèche
n'atteint.

## Les vignettes vidéo

*Expérimental, depuis la 2.2.0 : l'image est gravée dans le menu, et **aucun lecteur ne l'a encore
montrée**.*

La section **Vignette vidéo** de l'onglet **Propriétés** réserve le haut d'un bouton à une image d'une
vidéo : choisissez un **Titre source** et un **Instant**. Le bouton montre alors cette image à la place du
signe de lecture, dès que BDStyler l'a prise dans la vidéo (un instant, en arrière-plan ; le signe se montre
entre-temps), dans le menu que vous modifiez et dans les images des menus du volet latéral. Un bouton qui ne
montre aucune vidéo est dessiné comme avant.

* **Où elle va.** L'image prend les 62 % du haut de l'intérieur du bouton, et le libellé reste dessous (sauf si
  le [texte est séparé de l'image](#le-texte-séparé-de-limage)). Elle **remplit** sa zone et ce qui dépasse est
  coupé : un bouton large et bas montre donc une bande de la vidéo, et il faut le rendre plus haut pour en voir
  plus. Elle suit le contour du bouton (ses coins arrondis, pour un rectangle).
* **Le libellé** a ce qu'il reste sous l'image. Quand une ligne de ses lettres est plus haute que cela, elles
  sont dessinées plus petites, aussi grandes que cette place le permet, pour qu'un libellé d'une ligne ne soit
  pas coupé : les lettres de 40 pixels d'un nouveau bouton, qui fait 90 pixels de haut, sont dessinées à 22. La
  **Taille** du bouton reste celle que vous avez choisie, et les lettres sont de nouveau dessinées à cette
  taille quand le bouton est assez haut ou ne montre pas de vidéo. Quand la place sous l'image est inférieure à
  environ une ligne et demie de ces lettres, comme dans un nouveau bouton, un libellé trop long pour une ligne
  ne montre que la première : raccourcissez-le, ou élargissez le bouton. Un bouton d'une autre
  [forme](#la-forme-dun-bouton) a les lettres d'un rectangle de sa taille, et son image leur fait de la place.
* **L'instant** est celui d'une **image de la vidéo**, comme pour un chapitre : 20 secondes dans une vidéo de
  23,976 images par seconde, c'est l'image qui se montre à 20,020 s. Après la fin de la vidéo, la dernière
  image est prise (les vérifications le disent).
* **Sur les cartes des modèles**, l'image est choisie quand leur titre reçoit sa vidéo (au dixième de
  la durée, ou une seconde après le début de leur chapitre), et suit leur chapitre si vous le déplacez,
  ou prend l'image de ce que la carte lit quand vous lui donnez un autre chapitre ou une autre vidéo, sauf
  si vous avez choisi l'image vous-même.
* **Choisir sur l'image…**, sous l'instant, ouvre l'image du titre source. Parcourez-la comme pour les
  [chapitres](05-videos-and-titles.md#placer-les-chapitres-sur-limage) (curseur, touches, **‹** et **›**),
  ou tapez un instant, puis cliquez sur **Choisir cette image**. Le choix est une étape pour **Ctrl+Z**. Le
  bouton est grisé, avec la raison dans son infobulle, tant que le bouton n'a pas de titre source dont la
  vidéo a été analysée.
* **Quand elle est prise dans la vidéo.** Pour l'éditeur, dès que le menu est montré ou que le bouton change
  (quand vous redimensionnez un bouton, BDStyler attend un instant après que vous avez lâché). Pour le disque,
  quand vous cliquez sur **Compiler** ([Fabriquer le disque](09-making-the-disc.md#compiler)), avant que les
  menus soient dessinés.
* **Quand il n'y a pas d'image.** Une vidéo absente, pas encore analysée ou que ffmpeg ne peut pas lire, ou un
  bouton trop petit pour contenir une image, garde le **signe de lecture**, dans l'éditeur et sur le disque,
  et les vérifications et le journal disent pourquoi. Un titre qui est un emplacement vide n'a pas d'image
  non plus.
* **Sur le disque**, l'image fait partie du **fond** du menu, et la zone du bouton est découpée dans les
  trois images du bouton pour que le fond apparaisse au travers : l'image est **compressée** avec le menu et
  ses **couleurs sont légèrement faussées**, davantage avec une vidéo qui ne porte pas d'indications de
  couleur. Par-dessus une [vidéo derrière le menu](06-menus.md#une-vidéo-derrière-un-menu), c'est une image fixe
  posée sur la vidéo en mouvement. L'application **Android** montre le signe dans son éditeur et prend les images
  quand elle compile.
  [Les limites](../../advanced-guide/10-compatibility-and-limits.md) sont listées dans le guide avancé (en
  anglais).

Une image à vous reste possible : ajoutez-la comme **Image** sous le bouton.

### Le texte séparé de l'image

Depuis la 2.8.0, le nom d'un bouton qui montre une vidéo peut se tenir **à part de son image**, sur une plaque à
lui, et l'image prend tout le bouton. Dans la section **Vignette vidéo** de l'onglet **Propriétés**, cochez
**Texte séparé de l'image** (la case n'est montrée que pour un bouton qui montre une vidéo), puis choisissez où va
la plaque : **Dessous**, **À droite**, **À gauche** ou **Au-dessus**. La plaque se loge à l'intérieur du bouton
quand la place suffit ; sinon, elle va à côté de l'image, en dehors du bouton.

* **Déplacer ou redimensionner le texte seul.** Cliquez sur le bouton, puis sur sa plaque : le cadre et les
  poignées entourent alors le texte. Faites-le glisser, tirez une poignée ou utilisez les flèches du clavier.
  **Échap** revient au bouton, et **Suppr** ne retire pas le texte seul. Sous **Zone du texte**, **X**, **Y**,
  **↔** et **↕** donnent sa place et sa taille. Tant que le texte n'est pas sélectionné, faire glisser la plaque
  déplace le bouton entier.
* **Plusieurs boutons.** Sélectionnez-les : sous **Texte des boutons vidéo**, les quatre places et **Dans le
  bouton** s'appliquent à tous.
* **Remettre le texte dedans.** Décochez la case (avec plusieurs boutons, cliquez sur **Dans le bouton**) : le
  bouton retrouve la taille qu'il avait avant que vous placiez le texte, si vous n'avez depuis ni redimensionné le
  bouton, ni déplacé son texte, ni rouvert le projet. Sinon, il prend la place que couvrent son image et son texte ;
  si vous avez déplacé le texte loin de l'image, c'est l'image qui garde sa boîte.
* **L'allure.** La plaque a le **Fond**, la **Bordure** et les coins arrondis de chacun des trois états, mais ni leur
  image ni la forme du bouton ; ses coins ne sont jamais arrondis de plus de 16 pixels, sinon le texte en sortirait.
  Le texte est centré, sur plusieurs lignes s'il le faut ; les lettres rétrécissent pour tenir, jusqu'à une petite
  taille, puis sont coupées. Un bouton dont le libellé est vide n'a pas de plaque.
* **Sur le disque**, la zone du bouton couvre **à la fois** son image et son texte. BDStyler refuse de fabriquer le
  disque si cette zone chevauche un autre bouton : écartez-les.

**Générer le menu de chapitres…** peut faire ses boutons ainsi : avec des images de la vidéo sur les boutons,
choisissez **Dessous**, **À droite**, **À gauche** ou **Au-dessus** dans sa liste **Texte des boutons**
([chapitres](05-videos-and-titles.md#chapitres)).

## Les boutons cachés

Un bouton dont la case **Visible** est décochée n'est ni montré ni gravé. Les flèches des autres boutons
qui menaient à lui ne font alors plus rien : cliquez de nouveau sur **Calculer la navigation du menu**. Les
vérifications listent chaque bouton caché, au cas où l'un l'aurait été par erreur.

Suite : [Essayer le disque à l'écran](08-trying-the-disc.md).
