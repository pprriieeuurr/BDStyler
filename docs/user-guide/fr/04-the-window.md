# 4. La fenêtre

![La fenêtre de BDStyler : la barre de titre et la barre d'outils en haut, les menus, les titres et les calques à gauche, un menu en cours d'édition au milieu, et les propriétés du bouton sélectionné à droite](../../images/fr/main-window.webp)

BDStyler a une seule fenêtre, la même sous Windows, Linux et macOS (nouveauté de la version 2.0, qui
remplace les deux interfaces de la version 1). De haut en bas et de gauche à droite, elle contient :

1. la **barre de titre** : le nom du projet et s'il est enregistré, le bouton **Fichier**, enregistrer,
   annuler et rétablir, le choix **Édition** / **Simulation** et la zone de **recherche de commande** ;
2. la **barre d'outils** : ajouter des éléments, des vidéos et des menus, organiser la sélection, voir
   jusqu'où le disque peut se remplir, compiler et graver ;
3. le **volet des menus et des titres**, à gauche : les menus en images, les titres, et la **liste des
   calques** du menu ouvert ;
4. l'**éditeur**, au milieu : le menu sur lequel vous travaillez, tel que le téléviseur le montrera ;
5. le **volet Propriétés**, à droite, avec ses quatre onglets : **Propriétés**, **Titre**, **Navigation**
   et **Style** ;
6. la **barre d'état**, en bas : quoi faire ensuite, le bouton **Affichage** et le zoom.

Les projets, les modèles et les disques ont aussi une vue à eux, qui occupe toute la fenêtre : la
[vue Fichier](#la-vue-fichier).

## La barre de titre

* Le nom du projet, avec en dessous **Enregistré**, **Modifications non enregistrées** ou **Pas encore
  enregistré**. Une fenêtre étroite n'a pas la place de cette ligne : une marque **Modifié** reste tant
  que des changements ne sont pas enregistrés.
* **Fichier** ouvre la [vue Fichier](#la-vue-fichier).
* **Enregistrer** (l'icône de disquette, **Ctrl+S**), **Annuler** (**Ctrl+Z**) et **Rétablir** (**Ctrl+Y** ;
  **Ctrl+Maj+Z** sous Linux et sur un Mac).
* **Édition** et **Simulation** : essayer le disque à l'écran, puis revenir à l'édition (**F5** ; voir
  [Essayer le disque à l'écran](08-trying-the-disc.md)).
* **Rechercher une commande** (**Alt+Q**, **⌥Q** sur un Mac) : tapez quelques lettres de ce que vous voulez
  faire (« graver », « palette », « grille ») et appuyez sur **Entrée**. Presque toutes les commandes de
  BDStyler se trouvent ainsi, et la liste montre les raccourcis clavier.

Sous Windows, BDStyler dessine cette barre lui-même, avec les boutons qui réduisent, agrandissent et
ferment la fenêtre : déplacez la fenêtre en faisant glisser une partie vide de la barre. Si vous préférez
la barre de titre de Windows, cochez **Utiliser la barre de titre du système** dans **Fichier ›
Préférences**, puis relancez BDStyler. Sous Linux et macOS, la barre de titre du système est au-dessus de
celle-ci. Là où le système dessine sa barre de titre (sous Linux et macOS, ou sous Windows avec cette
case cochée), elle montre le nom du projet (et l'icône, sauf sur un Mac) : la barre de BDStyler ne les
répète pas. Sur un
Mac, les commandes sont aussi dans la barre des menus, en haut de l'écran.

## La barre d'outils

| Groupe | Commandes |
|---|---|
| **Ajouter** | **Texte**, **Image**, **Forme** (à choisir dans la liste), **Bouton** |
| **Médias & menus** | **Ajouter vidéos**, **Nouveau menu** |
| **Organiser** | **Aligner** (une liste d'alignements et de répartitions), **Premier plan**, **Arrière-plan**, **Avancer**, **Reculer** (l'[empilement](06-menus.md#empiler) des éléments), **Grouper**, **Dissocier** |

À droite se trouvent la [jauge de taille](#la-jauge-de-taille), **Compiler** (**Ctrl+Maj+B**) et **Graver**,
qui propose de graver une image ISO ou un dossier de disque ([Graver](10-burning.md)). Survolez un bouton
pour lire son nom et son raccourci clavier. Dans une fenêtre étroite, les boutons ne gardent que leur
icône et les commandes **Organiser** se rassemblent en un seul bouton ; la jauge reste.

## Le volet des menus et des titres

Le volet de gauche a trois parties, l'une sous l'autre ; faites glisser la séparation entre deux d'entre
elles pour donner plus de place à l'une.

* **Menus** : chaque menu en petite image numérotée, le menu principal avec un ★ dans le coin de son image. Cliquez
  sur l'un d'eux pour l'ouvrir dans l'éditeur ; le bouton **+**, ou la carte **Nouveau menu**, en ajoute
  un. Faites-en glisser un à une autre place pour [changer l'ordre des menus](06-menus.md#gérer-les-menus).
  Un clic droit sur un menu permet de l'ouvrir, de le renommer, de le dupliquer, de le déplacer, de le
  supprimer ou d'en faire le menu principal.
* **Titres & vidéos** : une ligne par titre, avec un point de couleur (expliqué dans
  [Vidéos et titres](05-videos-and-titles.md#lanalyse-dune-vidéo)), quelques mots quand sa vidéo est à
  convertir, en copie forcée ou inutilisable, sa durée et son nombre de chapitres ; le titre qui démarre
  le disque dit aussi **démarre le disque** ([Lecture](05-videos-and-titles.md#lecture)), et celui qui a un
  [menu pop-up](05-videos-and-titles.md#menu-pop-up) dit **menu pop-up**, avec un petit signe de menu en
  fin de ligne ; un emplacement sans vidéo indique **(à choisir)**, et un titre qui montre des photos dit
  **diaporama**. Une ligne trop étroite pour tous ses mots
  laisse de côté ceux que disent déjà les signes de sa fin ou la forme de son point. Cliquez sur un titre pour voir l'onglet **Titre** à droite ;
  double-cliquez sur un emplacement pour choisir sa vidéo ; un clic droit sur un titre ouvre ses commandes
  (choisir sa vidéo, ou des photos pour un emplacement, l'analyser à nouveau, le renommer, le supprimer, le
  lire au démarrage du disque, créer, modifier ou retirer son menu pop-up). Au-dessus de la liste, un bouton
  ajoute des vidéos et un autre [un emplacement vide](05-videos-and-titles.md#ajouter-un-emplacement-vide) ; un
  clic droit sur l'en-tête de la liste ajoute un
  [diaporama de photos](05-videos-and-titles.md#les-diaporamas-de-photos-expérimental) (expérimental).
* **Calques** : une ligne par élément du menu ouvert, celui du dessus en haut, avec un œil pour le cacher
  et un cadenas pour le protéger, puis une ligne pour le **Fond** du menu. Le bouton en entonnoir filtre
  les lignes. La [section Calques des menus](06-menus.md#les-calques) dit tout à ce sujet.

Le bouton **Affichage** de la barre d'état montre ou cache tout le volet (**Volet des menus et des
titres**) ou seulement les calques (**Volet des calques**).

## L'éditeur

Le menu est montré à la taille d'un menu Blu-ray, 1920 × 1080 pixels (1280 × 720 sur un disque 720p, un
format expérimental), réduit ou agrandi pour tenir dans la fenêtre : le zoom change la vue, jamais le
menu. Cliquez sur un élément pour le sélectionner ; **Ctrl**+clic ou **Maj**+clic en sélectionne plusieurs ;
faites glisser à partir d'une partie vide du menu, ou d'un élément verrouillé, pour sélectionner les éléments
d'un rectangle. Un clic droit ouvre les commandes qui s'appliquent à ce qui est sous la souris.
[Les menus](06-menus.md) expliquent tout ce que vous pouvez faire ici. Vous pouvez aussi faire glisser des
fichiers de votre gestionnaire de fichiers sur la fenêtre : les vidéos deviennent des titres, et une image
déposée sur le menu devient une image du menu.

## Le volet Propriétés

Le volet de droite montre ce sur quoi vous travaillez, en quatre onglets :

* **Propriétés** : l'élément sélectionné (son texte ou son libellé, sa position et sa taille, ce que fait un
  bouton) ; quand plusieurs éléments sont sélectionnés, la [position et la taille de la
  sélection](06-menus.md#redimensionner-plusieurs-éléments-à-la-fois) ; quand rien n'est sélectionné, le menu
  lui-même : son nom, son fond et sa musique, et une courte section **Informations**.
* **Titre** : le titre sélectionné dans le volet de gauche
  ([Vidéos et titres](05-videos-and-titles.md#longlet-titre)).
* **Navigation** : où mènent les flèches de la télécommande depuis le bouton sélectionné
  ([Les boutons](07-buttons.md#passer-dun-bouton-à-lautre--la-navigation)).
* **Style** : les polices, les couleurs et les contours, et l'allure d'un bouton ; quand plusieurs éléments
  sont sélectionnés, [ceux de tous à la fois](06-menus.md#le-style-de-plusieurs-éléments-à-la-fois) ; quand rien
  n'est sélectionné, les couleurs du projet.

Chaque onglet est fait de sections : cliquez sur le titre d'une section pour la replier, et de nouveau pour
l'ouvrir. Cliquer sur un titre dans le volet de gauche ouvre l'onglet **Titre** ; sélectionner un élément
sur le menu ramène ses **Propriétés**.

La molette fait défiler un onglet et ne touche pas aux listes, aux champs numériques ni aux curseurs
qu'elle survole. Pour changer une valeur à la molette, cliquez d'abord sur son réglage.

La section **Informations** d'un menu dit aussi si le disque peut être fabriqué : **Vérification Blu-ray :
prêt** ou **Vérification Blu-ray : à corriger**, et **Détails ›** liste ce qu'il faut corriger et les
avertissements. Tant que le projet n'a aucun titre, elle dit seulement **Vérification Blu-ray : aucun titre
pour l'instant**.

## La barre d'état

À gauche, ce que le disque attend encore (par exemple **1 emplacement vidéo à remplir • Glissez-déposez vos
vidéos**, et plus rien quand chaque vidéo est en place), remplacé un instant par des messages : ce qu'une
commande vient de faire, ou ce qu'a fait une touche dans la simulation. Plus à droite, quel menu est ouvert
quand il y en a plusieurs (**Menu 1 sur 2**, ou **Menu pop-up de « Film »**), combien d'éléments sont
sélectionnés et où est la souris sur le menu. Puis le
bouton **Affichage** et le zoom (**−**, un curseur, **+**, le pourcentage et le bouton qui ajuste le menu à la
fenêtre, **Ctrl+0**).

**Affichage** ouvre les options de l'éditeur :

* **Grille** (**Ctrl+'**), **Magnétisme**, **Zones de sécurité**, **Liens de navigation**, **Numéros des
  boutons**, **Règles et repères** (**Ctrl+R**), **Effacer les repères** et **Pas de la grille** : des aides
  pour placer les choses, jamais gravées ([Les menus](06-menus.md#grille-magnétisme-et-zones-de-sécurité)) ;
* **État normal**, **État sélectionné**, **État activé** : montrer tous les boutons du menu dans cet état ;
* **100 %** (**Ctrl+1**) : le menu en taille réelle ;
* **Volet des menus et des titres**, **Volet des calques**, **Volet des propriétés** : les montrer ou les
  cacher ;
* **Couleur principale** : la couleur des fenêtres de BDStyler (jamais de votre disque) ;
* **Apparence** : sombre, clair ou celle du système.

## La jauge de taille

La **jauge de taille**, dans la barre d'outils, vous dit, pendant que vous travaillez, jusqu'où le disque
peut se remplir, sans ouvrir la boîte **Compiler le disque**. Elle se lit, par exemple, **Disque : BD-25
(1080p)** et, à droite, **≤ 18,4 Go / 25,0 Go**, au-dessus d'une barre : sur un BD-25, avec une vidéo en
1080p (ou un autre format du disque), le disque peut prendre *jusqu'à* 18,4 Go de ses 25 Go. Elle suit ce
que vous faites un instant après votre dernière modification : ajouter ou supprimer un titre, analyser une
vidéo, choisir une musique ou une vidéo pour un menu, changer sa [durée](06-menus.md#la-durée-dun-menu), le
disque ou la qualité de la vidéo.

* **La taille est une borne supérieure, jamais une promesse.** Tant que les vidéos ne sont pas
  converties, BDStyler ne peut pas savoir la place qu'elles prendront. En **Qualité standard** et en
  **Haute qualité**, il compte chaque film au débit le plus élevé que permet le Blu-ray (40 Mbit/s ;
  16 Mbit/s pour un [disque sur DVD](09-making-the-disc.md#disques-avchd-sur-dvd-expérimental)) ; le vrai
  disque est le plus souvent bien plus petit. Le prix de cette prudence : environ 75 minutes de vidéo se
  lisent déjà comme plus que ce qu'un BD-25 *peut* contenir (environ 35 minutes comme plus que ce qu'un
  DVD-5 peut contenir). C'est pourquoi le texte dit **≤** et la barre est **hachurée**. Un menu qui a une
  [vidéo derrière lui](06-menus.md#une-vidéo-derrière-un-menu) est compté pour le maximum que son clip peut
  prendre. Avec **Ajustée au disque**, les vidéos sont converties au débit moyen calculé pour remplir le
  disque : la taille affichée est celle du disque ainsi calculé, et la barre est pleine.
* **La couleur** de la barre dit quelle part du disque cela fait. La **couleur principale** de BDStyler
  (bleu, sauf si vous en avez choisi une autre) : jusqu'à 90 % de sa place. **Ambre** : au-dessus de
  90 % — aucun disque rempli près de sa capacité n'a encore été gravé (voir
  [Compatibilité et limites](../../advanced-guide/10-compatibility-and-limits.md#burning), en anglais),
  gardez donc de la marge —, ou plus que ne contient le disque choisi mais moins qu'un disque de deux
  couches de la même sorte (BD-50, DVD-9). **Rouge** : même ce disque de deux couches pourrait ne pas le
  contenir. Une vidéo ajustée à un disque qu'elle remplit en prend environ 97 %, et se lit donc en ambre.
* **—** à la place de la taille, avec une barre vide : BDStyler n'a pas encore de chiffre. Survolez la
  jauge pour voir pourquoi : un titre n'est pas analysé (**Analyser à nouveau**), la durée de la musique
  d'un menu n'est pas connue, ou le projet ne peut pas encore être compilé (un titre sans vidéo, un menu
  sans bouton…) : l'infobulle donne le premier problème.
* **L'infobulle** dit tout cela en mots : la taille, comment les vidéos seront converties, ce que
  donnerait **Ajustée au disque** quand la taille risque d'être trop grande (son débit moyen), un
  avertissement quand ce débit est trop bas pour la haute définition, et la mise en garde sur un disque
  presque plein. Les premières lignes sont celles des **Vérifications** de la boîte **Compiler le
  disque** ([Fabriquer le disque](09-making-the-disc.md#les-vérifications)).

**Cliquez sur la jauge** pour choisir le **Type de disque** (**BD-25**, **BD-50** ou, depuis la 2.6.0,
**DVD-5 AVCHD** et **DVD-9 AVCHD**, des
[disques sur DVD expérimentaux](09-making-the-disc.md#disques-avchd-sur-dvd-expérimental)) et la **Qualité de
la vidéo** (**Qualité standard**, **Haute qualité** ou **Ajustée au disque**) sans ouvrir la boîte : le
chiffre change aussitôt. Chaque choix est une étape que **Annuler** reprend. La jauge est grisée, avec la
raison dans son infobulle, tant que la boîte **Compiler le disque** est ouverte : fermez la boîte pour
changer le disque.

La jauge compte un disque tel qu'il sera vraiment écrit, pas un disque en **Mode brouillon**.

## La vue Fichier

**Fichier**, dans la barre de titre, ouvre la **vue Fichier**, qui occupe toute la fenêtre ; la flèche en
haut à gauche, ou **Échap**, ramène au projet. BDStyler s'ouvre sur sa page **Accueil** quand il démarre
sans projet à ouvrir. La liste de gauche contient :

* **Accueil** : les premiers modèles, pour commencer un projet en un clic, et vos projets récents.
* **Nouveau** (**Ctrl+N**) : tous les modèles, avec ce qu'ils contiennent et leurs coloris ; choisissez-en
  un, puis cliquez sur **Créer le projet**. Le champ en haut cherche parmi les modèles. Quand le projet
  ouvert a des vidéos (ou des emplacements à remplir), **Appliquer au projet ouvert** lui donne plutôt les
  menus du modèle choisi ([comment](06-menus.md#donner-à-votre-projet-les-menus-dun-modèle)). **Importer un
  modèle…** ajoute un modèle que quelqu'un vous a donné (un fichier `.bdtemplate`) ; vos propres modèles
  peuvent être exportés, renommés et supprimés ici.
* **Ouvrir** : **Ouvrir un projet…**, **Importer un projet DVDStyler…** (expérimental,
  [plus bas](#importer-un-projet-dvdstyler-expérimental)) et vos projets récents (dix au plus).
* sous **Projet & disque** : **Informations** (le projet ouvert et le disque qu'il donnera : emplacement,
  état, type de disque, nom du volume, ce que le disque joue d'abord (**Au démarrage du disque** : le menu
  principal, ou un titre), menus, titres…, et **Ouvrir le dossier du projet**), **Enregistrer**,
  **Enregistrer sous** et **Enregistrer comme modèle** ;
* sous **Disque** : **Compiler le disque**, **Graver une image ISO**, **Graver un dossier de disque** et
  **Diagnostiquer un disque**.
* en bas : **Préférences**, **Aide** (la version de BDStyler et les liens d'aide : voir
  [Obtenir de l'aide](11-troubleshooting.md#obtenir-de-laide)) et **Quitter**.

La [référence des commandes](../../reference/commands.md) (en anglais) liste chaque commande avec sa place
et son raccourci.

## Importer un projet DVDStyler (expérimental)

Si vous avez fait un DVD avec **DVDStyler**, BDStyler peut commencer un disque Blu-ray à partir de son projet,
un fichier `.dvds` (nouveau dans la 2.11.0, sur ordinateur seulement). C'est **expérimental : jamais essayé
avec un projet fait par DVDStyler lui-même**, et aucun disque fait ainsi n'a été essayé sur une platine.

1. Cliquez sur **Fichier**, puis **Ouvrir**, puis **Importer un projet DVDStyler…** (aussi dans la recherche
   de commande et, sur un Mac, dans le menu **Fichier**). BDStyler demande d'abord quoi faire des
   modifications du projet ouvert.
2. Choisissez le fichier `.dvds`. BDStyler cherche chaque fichier là où le projet le dit, puis à côté du
   fichier `.dvds` ; pour ceux qu'il ne trouve pas, il propose **Chercher dans un dossier…** ou **Ouvrir sans
   eux**.
3. Il analyse les vidéos, puis ouvre le résultat comme un nouveau projet. **Enregistrez-le** : le fichier
   `.dvds` n'est jamais modifié.
4. Une fenêtre liste ce qui n'a pas pu être converti tel quel. Lisez-la, puis vérifiez les menus, les boutons
   et les [flèches entre eux](07-buttons.md#passer-dun-bouton-à-lautre--la-navigation) avant de graver.

Les vidéos et leurs chapitres, les fichiers de sous-titres (SRT, ASS, SSA, WebVTT), les menus avec leur fond,
leur musique, leurs textes, formes, images et boutons, et ce que font les boutons sont convertis. Parmi ce qui
ne l'est pas : les diaporamas, les coupes et les fondus des vidéos, les scripts et les réglages d'encodage du
DVD. Détails (en anglais) :
[fichiers et réglages](../../advanced-guide/06-files-and-settings.md#importing-a-dvdstyler-project-experimental).

Suite : [Vidéos et titres](05-videos-and-titles.md).
