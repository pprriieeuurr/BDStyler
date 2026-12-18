# 4. La fenêtre

![La fenêtre de BDStyler : le ruban en haut, les menus et les titres à gauche, un menu en cours d'édition au milieu, et les propriétés du bouton sélectionné à droite](../../images/main-window.png)

De haut en bas et de gauche à droite, la fenêtre contient :

1. l'**en-tête**, dans la couleur principale : enregistrer, annuler et rétablir, le nom du projet et s'il
   est enregistré, et la zone de **recherche de commande** ;
2. le **ruban** : des onglets de commandes, regroupées par tâche ;
3. le **volet des menus et des titres**, à gauche, avec la **jauge de taille** au-dessus des titres, et
   en dessous la **liste des calques** : les éléments du menu ouvert, celui du dessus en haut ;
4. l'**éditeur**, au milieu : le menu sur lequel vous travaillez, tel que le téléviseur le montrera ;
5. le volet **Propriétés** ou **Titre**, à droite ;
6. la **barre d'état**, en bas : des messages, la **jauge de taille**, les boutons d'édition et de
   simulation, et le zoom.

## L'en-tête

* **Enregistrer** (l'icône de disquette, **Ctrl+S**), **Annuler** (**Ctrl+Z**) et **Rétablir** (**Ctrl+Y** ;
  **Ctrl+Maj+Z** sous Linux).
* Le nom du projet, suivi de l'indication de modifications non enregistrées.
* **Rechercher une commande** (**Alt+Q**) : tapez quelques lettres de ce que vous voulez faire
  (« graver », « palette », « grille ») et appuyez sur **Entrée**. Chaque commande du ruban se trouve
  ainsi.

## Le ruban

Le ruban a huit onglets. Quand la fenêtre est étroite, un groupe se replie en un seul bouton qui l'ouvre.
**Ctrl+F1** cache le ruban pour laisser plus de place au menu ; appuyez de nouveau pour le faire revenir.
Le changement d'onglet est animé, sauf si votre système désactive les animations.

### Fichier

**Fichier** ouvre la **vue Fichier**, qui occupe toute la fenêtre (appuyez sur **Échap**, ou cliquez sur
**Revenir au projet**, pour revenir). Ses pages :

* **Accueil** : les modèles, pour commencer un projet en un clic, et vos projets récents.
* **Nouveau** : tous les modèles, avec ce qu'ils contiennent et leurs coloris ; **Créer le projet** le
  crée. **Importer un modèle…** ajoute un modèle que quelqu'un vous a donné (un fichier `.bdtemplate`).
* **Ouvrir** : vos projets récents (dix au plus) et **Ouvrir un projet…**.
* **Informations** : le projet d'un coup d'œil : son **Emplacement**, son **État**, son **Type de
  disque**, son **Nom du volume**, ce que le disque joue d'abord (**Au démarrage du disque** : le menu
  principal, ou un titre), son nombre de **Menus** et de **Titres**, et **Ouvrir le dossier du projet**.
* **Aide** : les liens d'aide, comme dans l'onglet **Aide**.

À gauche, sous les pages, se trouvent les commandes **Enregistrer**, **Enregistrer sous**, **Enregistrer
comme modèle**, **Compiler le disque**, **Graver une image ISO**, **Graver un dossier de disque**, **Diagnostiquer un
disque**, **Préférences** et **Quitter**.

### Accueil

Les commandes de tous les jours :

| Groupe | Commandes |
|---|---|
| **Presse-papiers** | **Coller**, **Couper**, **Copier**, **Dupliquer** |
| **Menus** | **Nouveau menu**, **Renommer**, **Supprimer**, **Menu principal** (fait du menu ouvert le menu principal) |
| **Insérer** | **Texte**, **Image**, **Forme** (avec la liste des formes), **Bouton** |
| **Organiser** | **Aligner** (une liste d'alignements), **Premier plan**, **Arrière-plan**, **Avancer**, **Reculer**, **Grouper**, **Dissocier** |
| **Édition** | **Tout sélectionner**, **Supprimer** |
| **Vidéos** | **Ajouter des vidéos** |
| **Disque** | **Compiler** |

### Insertion

**Éléments** (**Texte**, **Image**, **Forme**, **Bouton**), **Menus** (**Nouveau menu**) et **Vidéos**
(**Ajouter des vidéos**) : tout ce qui ajoute quelque chose au projet.

### Création

| Groupe | Commandes |
|---|---|
| **Fond** | **Couleur de fond**, **Image de fond** |
| **Couleurs** | **Palette de couleurs** : changer une couleur partout, ou passer à un autre coloris du modèle |
| **Navigation** | **Navigation automatique** : calcule vers quel bouton vont les flèches de la télécommande |
| **Menu** | **Renommer**, **Supprimer**, **Menu principal** |

### Titres

| Groupe | Commandes |
|---|---|
| **Vidéos** | **Ajouter des vidéos**, **Retirer les emplacements vides** (les titres encore sans vidéo, et les boutons qui y mènent) |
| **Titre sélectionné** | **Choisir la vidéo**, **Analyser à nouveau**, **Rapport d'analyse**, **Renommer**, **Supprimer**, **Lire au démarrage du disque** (enfoncé pour le titre qui démarre le disque) |

### Disque

| Groupe | Commandes |
|---|---|
| **Fabrication** | **Compiler** (**Ctrl+Maj+B**), **Graver une image**, **Graver un dossier** |
| **Vérification** | **Diagnostiquer** |
| **Réglages** | **Préférences** |

### Affichage

| Groupe | Commandes |
|---|---|
| **Modes** | **Édition**, **Simulation** (**F5**) |
| **Afficher** | **Grille** (**Ctrl+'**), **Magnétisme**, **Zones de sécurité**, **Liens de navigation**, **Numéros des boutons**, **Règles et repères** (**Ctrl+R**) |
| **Repères et grille** | **Effacer les repères**, **Pas de la grille** : 5, 10, 20 ou 40 pixels |
| **État des boutons** | **Normal**, **Sélectionné**, **Activé** : montre tous les boutons du menu dans cet état |
| **Zoom** | **Ajuster** (**Ctrl+0**), **Zoom avant**, **Zoom arrière**, **100 %** (**Ctrl+1**) |
| **Volets** | **Menus et titres**, **Calques**, **Propriétés**, **Réduire le ruban** (**Ctrl+F1**) |
| **Interface** | **Couleur principale**, **Interface classique (legacy)** |

### Aide

**Documentation** (**F1** sous Windows et Linux), **Dernière version**, **Signaler un problème**,
**Dossier du journal**, **À propos de BDStyler** et **À propos de Qt**. Voir [Quand quelque chose ne va
pas](11-troubleshooting.md#obtenir-de-laide).

## Le volet des menus et des titres

À gauche viennent d'abord les **menus**, en images numérotées : cliquez sur l'un d'eux pour l'ouvrir dans
l'éditeur. Le menu principal a un ★ devant son nom. En dessous, les **titres** : chacun avec son symbole
(✓, ↻, ⚠, ✗, ? ou ○, expliqués dans [Vidéos et titres](05-videos-and-titles.md#lanalyse-dune-vidéo)), sa durée
et son nombre de chapitres ; le titre qui démarre le disque dit aussi **démarre le disque**
([Lecture](05-videos-and-titles.md#lecture)). Cliquez sur un titre pour voir le volet **Titre** à droite ;
double-cliquez sur un emplacement (un titre sans vidéo) pour choisir sa vidéo.

Au-dessus des titres, la **jauge de taille** dit jusqu'où le disque peut se remplir
([plus bas](#la-jauge-de-taille)).

Sous les titres, la **liste des calques** a une ligne par élément du menu ouvert, celui du dessus en haut,
avec un œil pour le cacher et un cadenas pour le protéger. Cliquez sur une ligne pour sélectionner
l'élément dans l'éditeur, double-cliquez sur son nom pour le renommer, faites-la glisser pour changer sa
place dans la pile. La [section Calques des menus](06-menus.md#les-calques) dit tout à ce sujet.
**Affichage › Volets › Calques** l'affiche ou la cache ; les séparateurs entre les trois parties du volet
se font glisser.

## L'éditeur

Le menu est montré à la taille d'un menu Blu-ray, 1920 × 1080 pixels (1280 × 720 sur un disque 720p, un
format expérimental), réduit ou agrandi pour tenir dans la fenêtre : le zoom change la vue, jamais le
menu. Cliquez sur un élément pour le sélectionner ;
**Ctrl**+clic en sélectionne plusieurs ; faites glisser sur une partie vide du menu pour sélectionner tout
ce qui est dans un rectangle. Un clic droit ouvre les commandes qui s'appliquent à ce qui est sous la
souris. [Les menus](06-menus.md) expliquent tout ce que vous pouvez faire ici.

## Le volet de droite

* **Propriétés**, quand l'éditeur a la main : les propriétés de l'élément sélectionné (un texte, une
  image, une forme, un bouton), ou du menu lui-même quand rien n'est sélectionné.
* **Titre**, quand un titre est sélectionné dans le volet de gauche.

## La barre d'état

À gauche, des messages : ce qu'une commande vient de faire, ce que fait la simulation. À droite : la **jauge
de taille**, les boutons **Édition** et **Simulation**, puis le zoom : **−**, un curseur, **+** et le
bouton qui ajuste le menu à la fenêtre.

## La jauge de taille

La jauge de taille vous dit, pendant que vous travaillez, jusqu'où le disque peut se remplir, sans ouvrir
la boîte **Compiler le disque**. Vous la trouvez deux fois, toujours avec le même contenu : dans la barre
d'état, et au-dessus de la liste des titres (dans l'interface classique, au-dessus de l'arbre du projet).
Elle se lit, par exemple, **≤ 18,4 Go / BD-25** : le disque peut prendre *jusqu'à* 18,4 Go, sur un BD-25.
Elle suit ce que vous faites un instant après votre dernière modification : ajouter ou supprimer un
titre, analyser une vidéo, choisir une musique pour un menu, changer le disque ou la vidéo.

* **La taille est une borne supérieure, jamais une promesse.** Tant que les vidéos ne sont pas
  converties, BDStyler ne peut pas savoir la place qu'elles prendront. En **Qualité standard** et en
  **Haute qualité**, il compte chaque film au débit le plus élevé que permet le Blu-ray (40 Mbit/s) ; le
  vrai disque est le plus souvent bien plus petit. Le prix de cette prudence : environ 75 minutes de
  vidéo se lisent déjà comme plus que ce qu'un BD-25 *peut* contenir. C'est pourquoi le texte dit **≤** et
  la barre est **hachurée**. Avec **Ajustée au disque**, les vidéos sont converties au débit moyen calculé
  pour remplir le disque : la taille affichée est celle du disque ainsi calculé, et la barre est pleine.
* **La couleur** dit quelle part du disque cela fait. **Vert** : jusqu'à 90 % de sa place. **Ambre** :
  au-dessus de 90 % — aucun disque rempli près de sa capacité n'a encore été gravé (voir
  [Compatibilité et limites](../../advanced-guide/10-compatibility-and-limits.md#burning), en anglais),
  gardez donc de la marge —, ou plus que ne contient le disque choisi mais moins qu'un BD-50. **Rouge** : même un
  BD-50 pourrait ne pas le contenir. Une vidéo ajustée à un disque qu'elle remplit en prend environ 97 %,
  et se lit donc en ambre.
* **Taille inconnue**, avec une barre vide : BDStyler n'a pas encore de chiffre. Survolez la jauge pour
  voir pourquoi : un titre n'est pas analysé (**Analyser à nouveau**), la durée de la musique d'un menu
  n'est pas connue, ou le projet ne peut pas encore être compilé (un titre sans vidéo, un menu sans
  bouton…) : l'infobulle donne le premier problème.
* **L'infobulle** dit tout cela en mots : la taille, comment les vidéos seront converties, ce que
  donnerait **Ajustée au disque** quand la taille risque d'être trop grande (son débit moyen), un
  avertissement quand ce débit est trop bas pour la haute définition, et la mise en garde sur un disque
  presque plein. Les premières lignes sont celles des **Vérifications** de la boîte **Compiler le
  disque** ([Fabriquer le disque](09-making-the-disc.md#les-vérifications)).

**Cliquez sur la jauge** pour choisir le **Type de disque** (**BD-25** ou **BD-50**) et la **Qualité de
la vidéo** (**Qualité standard**, **Haute qualité** ou **Ajustée au disque**) sans ouvrir la boîte : le
chiffre change aussitôt. Chaque choix est une étape que **Annuler** reprend. La jauge est grisée, avec la
raison dans son infobulle, tant que la boîte **Compiler le disque** est ouverte : fermez la boîte pour
changer le disque.

Dans une fenêtre étroite, ou dans une langue aux mots longs, la barre d'état n'a pas la place de la jauge
à côté des boutons de vue et du zoom : elle quitte la barre plutôt que de les écraser, et revient quand
vous élargissez la fenêtre. Celle qui est au-dessus des titres dit la même chose entre-temps. Elle
s'efface aussi tant que la barre d'état montre un message qu'elle couperait, comme les touches de la
simulation, et revient quand le message disparaît.

La jauge compte un disque tel qu'il sera vraiment écrit, pas un disque en **Mode brouillon**.

## L'interface classique

![L'interface classique sur le même projet : une barre de menus, des barres d'outils, l'arbre du projet à gauche, le menu dans un onglet et les propriétés à droite](../../images/legacy-window.png)

BDStyler propose aussi la fenêtre de ses versions précédentes : une barre de menus, des barres d'outils, et
des panneaux latéraux (l'arbre du projet, les calques, les propriétés, le titre). La [jauge de taille](#la-jauge-de-taille)
est au-dessus de l'arbre du projet et dans la barre d'état. Choisissez-la avec **Affichage › Interface
classique (legacy)**, ou dans **Fichier › Préférences** ; revenez avec **Affichage › Interface
moderne**. Le changement a lieu tout de suite : le projet reste ouvert avec ses modifications non
enregistrées et son historique d'annulation.

Chaque commande existe dans les deux interfaces. Dans la classique :

| Menu | Contient |
|---|---|
| **Fichier** | **Nouveau projet…**, **Ouvrir…**, **Projets récents**, **Enregistrer**, **Enregistrer sous…**, **Enregistrer comme modèle…**, **Compiler le disque…**, **Diagnostiquer un disque…**, **Graver une image ISO…**, **Graver un dossier de disque…**, **Quitter** |
| **Édition** | **Annuler**, **Rétablir**, **Couper**, **Copier**, **Coller**, **Dupliquer**, **Supprimer**, **Tout sélectionner**, **Aligner**, **Grouper**, **Dissocier**, les quatre commandes d'empilement, **Préférences…** |
| **Menu** | **Nouveau menu**, **Renommer le menu…**, **Supprimer le menu**, **Définir comme menu principal**, **Ajouter** (texte, image, forme, bouton), **Arrière-plan** (couleur, image), **Palette de couleurs…**, **Navigation automatique des boutons** |
| **Titres** | **Ajouter des vidéos…**, **Retirer les emplacements vides** |
| **Affichage** | le zoom, **Grille**, **Magnétisme**, **Zones de sécurité**, **Liens de navigation**, **Numéros des boutons**, **Règles et repères**, **Effacer les repères**, **Pas de la grille**, les trois états des boutons, **Mode simulation (télécommande)**, les panneaux, **Interface moderne** |
| **Aide** | **Documentation en ligne**, **Dernière version en ligne**, **Signaler un problème…**, **Ouvrir le dossier du journal**, **À propos de BDStyler**, **À propos de Qt** |

Les commandes d'un titre (choisir sa vidéo, l'analyser à nouveau, le renommer, le supprimer, le lire au
démarrage du disque) sont dans le menu qui s'ouvre d'un clic droit sur le titre dans l'arbre du projet.

La [référence des commandes](../../reference/commands.md) (en anglais) liste chaque commande avec sa place
dans les deux interfaces et son raccourci.

Suite : [Vidéos et titres](05-videos-and-titles.md).
