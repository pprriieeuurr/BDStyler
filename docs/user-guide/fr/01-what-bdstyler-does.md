# 1. Ce que fait BDStyler

## Un disque avec des menus

Mettez un film acheté en magasin dans un lecteur Blu-ray : un **menu** apparaît, une image avec des
**boutons** comme « Lecture », « Chapitres » ou « Langues ». Les flèches de la télécommande déplacent une
surbrillance d'un bouton à l'autre, et **OK** (ou **Entrée**) fait ce que dit le bouton en surbrillance :
lancer le film, afficher un autre menu, changer de langue. Pendant le film, la touche **Top Menu** de la
télécommande ramène le menu principal.

BDStyler fabrique des disques comme celui-là à partir de vos propres vidéos. Vous :

1. **ajoutez vos vidéos** : chacune devient un **titre** du disque (depuis la 2.11.0, un titre peut aussi
   être un [diaporama de photos](05-videos-and-titles.md#les-diaporamas-de-photos-expérimental),
   expérimental) ;
2. **dessinez les menus** à la souris : un fond, des textes, des images, des formes et des boutons, comme
   sur une diapositive de présentation ;
3. **dites ce que fait chaque bouton** : lire un titre, le lire à partir d'un chapitre, afficher un autre
   menu, choisir une langue ou des sous-titres ;
4. **essayez le disque à l'écran**, le clavier tenant lieu de télécommande ;
5. laissez BDStyler **fabriquer le disque** : il convertit les vidéos au format Blu-ray, dessine les
   menus, écrit les fichiers du disque et les vérifie ;
6. **gravez-le** sur un Blu-ray vierge (ou, depuis la 2.6.0, sur un DVD, à titre d'expérience), puis
   regardez-le sur votre lecteur.

BDStyler fait tout cela sur votre ordinateur. Il n'envoie jamais rien sur le réseau : vos vidéos et vos
projets restent chez vous.

## Ce qu'il vous faut

| Quoi | Pourquoi | Remarques |
|---|---|---|
| Un ordinateur | pour faire tourner BDStyler | Windows 10 ou 11, macOS 13 ou plus récent, ou Linux (Ubuntu 22.04 ou Debian 12, ou plus récent). Voir [Installer BDStyler](02-installing.md). |
| **ffmpeg** | le logiciel libre dont BDStyler se sert pour lire et convertir les vidéos | Non fourni avec BDStyler : [l'installer](02-installing.md#installer-ffmpeg) prend quelques minutes. |
| De la place sur le disque dur | le disque est écrit sur votre disque dur avant d'être gravé | Le dossier du disque et son image ISO prennent chacun la taille du disque (jusqu'à 25 Go pour un BD-25), plus un peu de place pendant le travail. La boîte **Compiler le disque** compare ce dont le disque peut avoir besoin avec la place libre. |
| Vos vidéos | le contenu du disque | Presque tous les fichiers vidéo : MP4, MKV, MOV, AVI, M2TS, TS, WMV… Voir [Vidéos et titres](05-videos-and-titles.md). |
| Un **graveur Blu-ray** | pour écrire le disque | Un lecteur qui grave les Blu-ray ; un graveur de DVD n'en est pas capable, mais il peut graver un [disque sur DVD](09-making-the-disc.md#disques-avchd-sur-dvd-expérimental). Un graveur externe USB convient. |
| Des **disques vierges** | les disques que vous gravez | **BD-R** (gravé une fois) ou **BD-RE** (réinscriptible), ou un DVD vierge pour un disque sur DVD. Voir [quel disque acheter](10-burning.md#quel-disque-acheter). |
| Un lecteur Blu-ray | pour regarder le résultat | Un lecteur de salon, ou une console de jeux qui lit les Blu-ray. Pour un disque sur DVD, il faut en plus qu'il lise les disques AVCHD ; un lecteur de DVD ne peut pas le lire. |

Sans graveur, vous pouvez quand même concevoir le disque et fabriquer son **image ISO** (un seul fichier
qui contient tout le disque) : gravez-la plus tard, sur un autre ordinateur, ou avec un autre logiciel.

## Ce que BDStyler ne fait pas

* **Des DVD-Vidéo et des CD** : BDStyler ne fabrique pas les DVD que lisent les lecteurs de DVD, et ne grave
  pas de CD. Sur un DVD, il ne peut mettre qu'un disque en haute définition, pour un lecteur Blu-ray (AVCHD,
  expérimental, depuis la 2.6.0 : voir
  [les disques AVCHD sur DVD](09-making-the-disc.md#disques-avchd-sur-dvd-expérimental)).
* **De la 4K, du HDR ou de la 3D** : les disques sont en Full HD (1920 × 1080 pixels), le format Blu-ray
  le plus courant, que tout lecteur Blu-ray lit. Une vidéo 4K est ramenée en Full HD. À titre d'**expérience**, un disque peut être en
  720p (1280 × 720 pixels) à la place, un format que BDStyler écrit mais qui n'a été **lu qu'en partie sur un seul lecteur**, à 50 images par
  seconde : voir [Fabriquer le disque](09-making-the-disc.md#encodage).
* **Copier des disques du commerce** : BDStyler ne lit jamais un disque pour le copier.
* **Monter des vidéos** : il ne coupe, ne raccourcit ni ne retouche une vidéo. Préparez d'abord vos
  vidéos dans un logiciel de montage ; BDStyler fixe seulement où sont les **chapitres**.

## Les mots à connaître

Vous rencontrerez ces mots dans BDStyler et dans ce guide. Le [glossaire](13-glossary-and-faq.md#glossaire)
les rassemble tous.

* **Projet** : votre travail dans BDStyler : la liste des vidéos, les menus, les réglages. Il est
  enregistré dans un fichier dont le nom finit par **.bdstyler**. Le fichier du projet ne contient pas les
  vidéos : il retient où elles sont.
* **Titre** : une vidéo du disque. Un film est un titre ; chaque épisode d'une série est un titre ; chaque
  bonus est un titre. Un diaporama de photos est aussi un titre.
* **Chapitre** : un point d'un titre où le spectateur peut sauter, avec les touches **Suivant** et
  **Précédent** de la télécommande ou avec un bouton de menu (« Chapitre 3 »).
* **Menu** : un écran du disque, avec des boutons. Un disque peut avoir plusieurs menus : un **menu
  principal** (affiché au démarrage du disque et par la touche **Top Menu**), un menu des chapitres, un
  menu des langues…
* **Bouton** : une partie d'un menu que le spectateur peut mettre en surbrillance avec les flèches et
  valider avec **OK**. Un bouton a une **action** : ce qui se passe quand il est validé.
* **Piste audio** et **piste de sous-titres** : un titre peut porter plusieurs bandes-son (français,
  anglais…) et plusieurs sous-titres. Le spectateur les choisit avec la télécommande ou avec des boutons
  de menu.
* **Modèle** : un projet tout prêt : des menus déjà dessinés, avec des boutons déjà reliés à des titres
  qui attendent vos vidéos. BDStyler en propose quinze, chacun en trois coloris.
* **Compiler** : fabriquer le disque : convertir les vidéos, dessiner les menus et écrire les fichiers du
  disque sur votre disque dur. Cela prend du temps, autant que durent les vidéos, ou plus.
* **Dossier du disque** et **image ISO** : ce que produit la compilation. Le dossier du disque contient un
  dossier **BDMV** : les fichiers du Blu-ray, exactement tels qu'ils seront sur le disque. L'image ISO est
  la même chose réunie en un seul fichier, prêt à graver.
* **Graver** : écrire l'image ISO, ou le dossier du disque, sur un ou plusieurs disques vierges avec un
  graveur, et vérifier chacun d'eux.
* **BD-R**, **BD-RE**, **BD-25**, **BD-50** : les sortes de Blu-ray vierges : un BD-R s'écrit une fois, un
  BD-RE peut être effacé et réécrit ; un BD-25 contient 25 Go (une couche), un BD-50 contient 50 Go (deux
  couches).

Suite : [Installer BDStyler](02-installing.md).
