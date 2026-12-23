+++
title = "Un menu à partir de rien"
summary = "Une page vide, une image, des boutons à trois états, les flèches de la télécommande."
goal = "Un menu dessiné par vous du premier au dernier pixel, avec quatre boutons parfaitement alignés."
minutes = 30
needs = [
    "BDStyler, [installé](page:download) avec ffmpeg",
    "Une image d'au moins 1920 × 1080 pixels",
    "Quatre vidéos",
]
cover = "menu-from-scratch"
+++

Les modèles font gagner du temps, mais on apprend davantage en partant d'une page vide. À la fin de ce tutoriel, les menus n'auront plus de secrets pour vous.

## 1. Ouvrez un projet vide

1. Cliquez sur **Tous les modèles** (si un projet est ouvert, cliquez d'abord sur **Fichier**), choisissez **Projet vide**, puis cliquez sur **Créer le projet**.
2. Cliquez sur **Ajouter vidéos** et choisissez les quatre films. Ils s'ajoutent dans l'ordre de leurs noms : `1 - Printemps`, `2 - Été`, `3 - Automne`, `4 - Hiver`.
3. Enregistrez avec **Ctrl+S**.

Le disque a un menu, et ce menu ne contient rien.

## 2. Affichez les zones de sécurité

Certains téléviseurs coupent les bords de l'image. Cliquez sur **Affichage** en bas de la fenêtre, puis sur **Zones de sécurité** : deux cadres apparaissent. Gardez les boutons dans le plus grand, et les textes dans le plus petit. Ces cadres ne sont là que pour vous aider : ils ne vont pas sur le disque.

## 3. Choisissez le fond

Cliquez sur **Fond**, la dernière ligne des calques à gauche. Dans **Type**, choisissez **Image fixe**, puis cliquez sur le bouton **…** et ouvrez votre image.

Si elle n'a pas la forme d'un écran de télévision, c'est **Ajustement** qui décide : **Remplir (rogner)** remplit l'écran et coupe ce qui dépasse.

## 4. Écrivez le titre

1. Appuyez sur **T** : un texte apparaît au milieu du menu, déjà sélectionné.
2. Tapez le titre dans **Contenu**, puis sa position : **X** 160, **Y** 300, largeur 1600, hauteur 160.
3. Dans l'onglet **Style**, choisissez une **Taille** de 120, **Centré** comme **Alignement**, et cochez **Ombre**.

![Le titre sur l'image, avec sa taille, son alignement et son ombre](menu-from-scratch-title)

Le menu mesure 1920 × 1080 pixels, et **X** et **Y** se comptent depuis son coin en haut à gauche. Ici, il reste 160 pixels de chaque côté : le titre est au milieu.

## 5. Posez une bande sombre derrière les boutons

Des boutons se lisent mieux sur un fond uni.

1. Cliquez sur **Forme** dans la barre d'outils, puis sur **Rectangle** dans la liste : un rectangle apparaît.
2. Dans l'onglet **Propriétés**, donnez-lui toute la largeur : **X** 0, **Y** 760, largeur 1920, hauteur 200.
3. Dans l'onglet **Style**, choisissez un **Remplissage** très sombre, et baissez l'opacité de la couleur à environ 70 %, pour que l'image se voie encore à travers. Si la fenêtre des couleurs a un « Canal alpha » au lieu d'une opacité, tapez-y 180. Mettez **Rayon des coins** à 0.
4. De retour dans l'onglet **Propriétés**, cochez **Verrouillé** : la souris ne peut plus déplacer la bande par erreur.

## 6. Faites le premier bouton

1. Appuyez sur **B** : un bouton apparaît.
2. Tapez « Printemps » dans **Libellé**, puis sa position : **X** 140, **Y** 810, largeur 370, hauteur 100.
3. Dans l'onglet **Style**, **Apparence (3 états)** contient les trois allures du bouton. **Normal** est le bouton au repos, **Sélectionné** est celui où se trouve le spectateur, et **Activé** est le bouton au moment où l'on appuie dessus.

![Le premier bouton sur sa bande, avec les couleurs de ses trois états](menu-from-scratch-button)

Prenez votre temps ici : les autres boutons seront des copies de celui-ci.

## 7. Copiez-le, et alignez le tout

1. Appuyez sur **Ctrl+D** : une copie apparaît, un peu décalée. Double-cliquez dessus et tapez son libellé, « Été ». Recommencez pour « Automne » et « Hiver ».
2. « Hiver » est encore sélectionné : donnez-lui un **X** de 1410. Il reste ainsi 140 pixels à droite, autant qu'à gauche de « Printemps ». Les autres peuvent rester où ils sont.
3. Sélectionnez les quatre boutons dans les calques à gauche : cliquez sur le premier, puis gardez **Maj** enfoncée et cliquez sur le quatrième.
4. Cliquez sur **Aligner** dans la barre d'outils, puis sur **Aligner en haut**.
5. Cliquez encore sur **Aligner**, puis sur **Répartir horizontalement** : les quatre boutons sont maintenant à égale distance.

![La liste du bouton Aligner, avec les quatre boutons sélectionnés](menu-from-scratch-align)

Le premier et le dernier bouton ne bougent pas sur les côtés : ce sont eux qui décident où la ligne commence et où elle finit.

## 8. Dites ce que fait chaque bouton

Cliquez sur « Printemps ». Dans l'onglet **Propriétés**, sous **Actions à la validation**, cliquez sur **+** et choisissez **Lire un titre**, puis « 1 - Printemps ». Faites de même avec les trois autres.

À la fin de chaque film, le disque revient à ce menu. Cela se règle avec **À la fin**, dans l'onglet **Titre** de chaque vidéo.

## 9. Tracez le chemin des flèches

1. Ouvrez l'onglet **Navigation** et cliquez sur **Calculer la navigation du menu**.
2. Cliquez sur « Printemps » : **Sélectionné à l'ouverture du menu** est déjà coché, parce que c'est le premier bouton du menu. Pour commencer sur un autre bouton, cliquez sur celui-là et cochez la même case.
3. Cliquez sur **Affichage** en bas de la fenêtre, puis sur **Liens de navigation**, pour voir le chemin d'un bouton au suivant.

![Les liens entre les quatre boutons](menu-from-scratch-arrows)

**(aucun)** signifie qu'une flèche ne mène nulle part. C'est normal ici : « Printemps » n'a de bouton ni au-dessus, ni en dessous, ni à sa gauche.

## 10. Essayez votre menu

Appuyez sur **F5**. « Printemps » est en surbrillance, les flèches vont d'une saison à la suivante, **Entrée** lance un film, et **Fin** vous ramène au menu. Tout fonctionne.

## Et ensuite

- [Plusieurs langues](tutorial:languages) ajoute un menu, et un bouton qui y mène.
- [Graver sans gâcher](tutorial:test-disc), pour voir votre menu sur votre téléviseur.
- [Les menus](guide:06-menus) dans le guide de l'utilisateur : grille, repères, groupes, calques.
