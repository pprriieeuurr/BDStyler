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

**Rayon des coins** arrondit les coins, pour les trois états. Pour voir tous les boutons du menu dans un
état, utilisez **Affichage**, en bas de la fenêtre : **État normal**, **État sélectionné** ou **État
activé**.

> [!TIP]
> Faites ressortir nettement l'état **Sélectionné** : une autre couleur de fond, ou une bordure épaisse.
> Sur un téléviseur vu depuis le canapé, un changement discret passe inaperçu.

## Ce que fait un bouton : ses actions

La section **Actions à la validation** de l'onglet **Propriétés** liste ce qui se passe quand le spectateur
appuie sur **OK**. Le bouton **+** (**Ajouter une action**) en ajoute une ; pour chaque action, choisissez sa
sorte :

| Action | Fait | Réglages |
|---|---|---|
| **Aucune action** | rien | |
| **Lire un titre** | lit un titre depuis son début | **Titre** |
| **Aller à un menu** | affiche un menu | **Menu** ; **(menu principal)** suit le menu principal, même si vous le changez plus tard |
| **Lire à partir d'un chapitre** | lit un titre à partir de l'un de ses chapitres | **Titre**, **Chapitre** |
| **Choisir la piste audio** | change de bande-son | **Piste audio** : son numéro sur le disque |
| **Choisir les sous-titres** | affiche une piste de sous-titres, ou aucune | **Sous-titres** : son numéro, ou **Désactivés** |

Un bouton peut combiner des actions : **Choisir la piste audio 2**, puis **Choisir les sous-titres 1**,
puis **Lire un titre** : le spectateur a le film dans la deuxième langue avec les premiers sous-titres.
L'ordre de la liste ne compte pas pour les réglages, mais :

* un bouton fait **un seul saut** : seul le premier **Lire** ou **Aller à** est gardé, et les
  vérifications le disent s'il y en a d'autres ;
* les numéros des pistes sont ceux de la colonne **Sur le disque** de l'[onglet Titre](05-videos-and-titles.md#pistes-audio).

**Monter**, **Descendre** et **Supprimer l'action** réordonnent et retirent les actions. BDStyler résume
les actions d'un bouton en une phrase, comme « Choisir la piste audio 2 puis Lire le titre « Film » ».

### La langue choisie est retenue

Quand un bouton choisit une piste audio ou des sous-titres, le disque s'en souvient : **chaque titre lancé
ensuite** joue cette piste, s'il a une piste de ce numéro. Un titre qui ne l'a pas joue sa première piste
audio, et ses propres sous-titres **Au lancement**. C'est ainsi que fonctionne un menu « Langues » : le
spectateur choisit une fois, et tout le disque suit.

> [!NOTE]
> Le disque retient un **numéro**, pas une langue. Si la « piste 2 » est l'anglais dans un titre et un
> commentaire dans un autre, le spectateur aura le commentaire dans celui-là. Donnez le même ordre aux
> pistes de tous les titres.

### Dans le menu pop-up d'un titre

Les boutons d'un [menu pop-up](05-videos-and-titles.md#menu-pop-up) ont les mêmes actions, à quelques
différences près :

* **Chaque bouton referme le menu.** Un bouton sans action ne fait que cela : **Fermer le menu** est écrit là
  où les autres menus disent **Aucune action**.
* **Choisir la piste audio** et **Choisir les sous-titres** agissent tout de suite sur le film, qui continue.
  Les pistes sont celles du titre, dans une liste qui donne leurs numéros et leurs langues. Le choix est
  retenu pour les titres lancés ensuite, comme plus haut. Si le titre n'a plus cette piste, le bouton laisse
  le son ou les sous-titres comme ils sont, et les vérifications le disent.
* **Lire à partir d'un chapitre** du même titre y va sans relancer le film. Les chapitres sont eux aussi dans
  une liste, avec leurs noms et leurs instants.
* **Aller à un menu**, et **Lire un titre** ou **Lire à partir d'un chapitre** quand il s'agit d'un autre
  titre, quittent le film, comme le font les boutons de n'importe quel menu.

## Passer d'un bouton à l'autre : la navigation

Sur un lecteur, les flèches de la télécommande vont d'un bouton au suivant. Pour chaque bouton et chaque
flèche, BDStyler enregistre le bouton où elle mène.

* **Calculer la navigation du menu**, dans l'onglet **Navigation** d'un bouton (ou du menu, quand rien n'est
  sélectionné), les calcule toutes d'après la position des boutons : ↓ va au bouton le plus proche en
  dessous, et ainsi de suite. Relancez-la après avoir déplacé des boutons.
* Pour en changer une à la main, l'onglet **Navigation** d'un bouton a une liste par direction (**Haut**,
  **Bas**, **Gauche**, **Droite**) ; **(aucun)** veut dire que cette flèche ne fait rien.
* **Sélectionné à l'ouverture du menu** fait de ce bouton celui qui est en surbrillance quand le menu
  apparaît (le **Bouton par défaut** du menu).

**Affichage › Liens de navigation** dessine des flèches entre les boutons, et **Affichage › Numéros des
boutons** les numérote, pour vérifier les chemins d'un coup d'œil. La meilleure vérification reste la
[simulation](08-trying-the-disc.md) : allez partout avec les flèches.

Les vérifications de la boîte **Compiler le disque** vous préviennent d'un bouton qu'aucune flèche
n'atteint.

## Les vignettes vidéo

La section **Vignette vidéo** de l'onglet **Propriétés** peut réserver le haut d'un bouton à une image d'un
titre (**Titre source**, **Instant**). Aujourd'hui, cette zone montre un signe de lecture, dans l'éditeur et
sur le disque : prendre l'image dans la vidéo est prévu pour une version ultérieure. Pour une vraie image
dès maintenant, capturez une image de votre vidéo avec un lecteur vidéo, enregistrez-la en PNG ou en
JPEG, et ajoutez-la comme **Image** sous le bouton.

Vous pouvez déjà choisir l'**instant** sur l'image au lieu de le taper : **Choisir sur l'image…**, sous
l'instant, ouvre l'image du titre source. Parcourez-la comme pour les
[chapitres](05-videos-and-titles.md#placer-les-chapitres-sur-limage) (curseur, touches, **‹** et **›**),
ou tapez un instant, puis cliquez sur **Choisir cette image**. Le choix est une étape pour **Ctrl+Z**, et
l'instant est celui d'une image de la vidéo. Le bouton est grisé, avec la raison dans son infobulle, tant
que le bouton n'a pas de titre source dont la vidéo a été analysée.

## Les boutons cachés

Un bouton dont la case **Visible** est décochée n'est ni montré ni gravé. Les flèches des autres boutons
qui menaient à lui ne font alors plus rien : cliquez de nouveau sur **Calculer la navigation du menu**. Les
vérifications listent chaque bouton caché, au cas où l'un l'aurait été par erreur.

Suite : [Essayer le disque à l'écran](08-trying-the-disc.md).
