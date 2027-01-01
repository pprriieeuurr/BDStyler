+++
title = "Une saison entière"
summary = "Six épisodes, et un bouton qui les lit tous."
goal = "Un menu avec six épisodes, « Tout lire », et un bouton de plus pour le making of : plus de deux heures et demie sur un seul disque."
minutes = 20
needs = [
    "BDStyler, [installé](page:download) avec ffmpeg",
    "Vos épisodes, et une vidéo de plus",
    "Avoir suivi [Votre premier disque](tutorial:first-disc), ou connaître un peu la fenêtre",
]
cover = "series"
+++

Une série, une formation, les matchs d'une saison : quand des vidéos du même genre se suivent, le modèle **Série** a déjà fait presque tout le travail. Ce tutoriel ajoute ce qu'il n'a pas : un bouton pour une septième vidéo.

## 1. Nommez les épisodes

`Episode 1`, `Episode 2`, et ainsi de suite. Inutile de mettre un zéro devant : BDStyler range bien `Episode 2` avant `Episode 10`. La vidéo en plus s'appelle `Making of`, pour qu'elle vienne en dernier.

> [!TIP]
> Écrivez bien `Episode` sans accent dans le nom des fichiers. Jusqu'à la version 2.1.2 incluse, BDStyler range les lettres accentuées après toutes les autres : avec `Épisode`, le making of passerait devant.

## 2. Créez le projet et ajoutez tout

1. Cliquez sur **Tous les modèles** (si un projet est ouvert, cliquez d'abord sur **Fichier**), choisissez **Série**, puis son coloris **Violet**, et cliquez sur **Créer le projet**.
2. Cliquez sur **Ajouter vidéos**, sélectionnez les sept fichiers, et ouvrez-les.
3. Enregistrez avec **Ctrl+S**.

![Les six épisodes à leur place, et le making of ajouté à la fin](series-titles)

Les six premières vidéos ont rempli les six emplacements. La septième est devenue un nouveau *titre*, à la fin de la liste : c'est le mot de BDStyler pour une vidéo du disque. Aucun bouton n'y mène encore.

## 3. Écrivez les textes

Double-cliquez sur le titre de la série et, à droite, remplacez le texte de **Contenu** par le vôtre. Double-cliquez ensuite sur le bouton de chaque épisode, et tapez son nom dans **Libellé** : « 1. La lettre », « 2. La clé »…

## 4. Donnez son bouton à la septième vidéo

Le plus rapide est de copier un bouton qui a déjà la bonne allure.

1. Cliquez sur **Tout lire**, puis appuyez sur **Ctrl+D** : une copie apparaît, un peu décalée.
2. Dans l'onglet **Propriétés**, tapez sa position : **X** 640, et **Y** 290, comme le premier. Les deux boutons sont maintenant alignés.
3. Dans **Libellé**, tapez « Making of ».
4. Sous **Actions à la validation**, la copie lit encore les épisodes à la suite, comme « Tout lire ». Juste en dessous, mettez **Action** sur **Lire un titre**, puis, dans **Titre**, choisissez « Making of ».

![Le nouveau bouton, avec sa position, son libellé et le titre qu'il lit](series-button)

## 5. Dites aux flèches où aller

Sur une télécommande, chaque flèche doit mener d'un bouton à un autre. Le nouveau bouton ne fait pas encore partie de ce plan.

1. Ouvrez l'onglet **Navigation** et cliquez sur **Calculer la navigation du menu**. BDStyler déduit chaque flèche de la position des boutons.
2. Pour voir le résultat, cliquez sur **Affichage** en bas de la fenêtre, puis sur **Liens de navigation**.

![Les flèches de la télécommande, dessinées entre les boutons](series-arrows)

Les numéros sur les boutons, comme ces flèches, ne sont là que pour vous aider : ils ne vont jamais sur le disque.

## 6. Gardez un œil sur la taille

Six épisodes de 25 minutes et un making of font 2 heures et 45 minutes de vidéo. La jauge en haut de la fenêtre est rouge : dans le pire des cas, cela ne tiendrait pas.

![La jauge est rouge, et sa liste propose un autre disque ou une autre qualité](series-size)

Cliquez sur la jauge et choisissez **Ajustée au disque** : BDStyler calculera la qualité qui remplit le disque sans déborder. Si vous avez des disques de 50 Go, choisissez aussi **BD-50 (50 Go, deux couches)** : les vidéos ont alors deux fois plus de place.

> [!NOTE]
> Sur un disque de 25 Go, la jauge passe alors à l'orange : le disque sera presque plein. Aucun disque aussi rempli, ni aucun disque de 50 Go, n'a encore été gravé avec BDStyler.

## 7. Essayez la saison

Appuyez sur **F5**, allez sur **Tout lire** et appuyez sur **Entrée**. Le premier épisode démarre. Appuyez sur **Fin** pour sauter à sa fin : le deuxième suit, puis le troisième, jusqu'au sixième, qui ramène au menu.

Essayez ensuite un épisode du milieu. Il démarre aussitôt et, à sa fin, le menu revient : seul « Tout lire » enchaîne les épisodes. Cliquez sur **Tout lire** pour voir lesquels, dans **Titres lus à la suite** : cochez-y « Making of » si vous voulez qu'il suive le sixième épisode. Aucun lecteur de salon n'a encore été essayé avec cette action : vérifiez-la sur le vôtre une fois le disque gravé.

Enfin, allez jusqu'au bouton « Making of » avec les flèches, et appuyez sur **Entrée**.

## 8. Fabriquez le disque

Cliquez sur **Compiler**, lisez les **Vérifications**, et continuez comme pour [votre premier disque](tutorial:first-disc#9-make-the-disc).

## Et ensuite

- [Plusieurs langues](tutorial:languages), si vos épisodes ont deux bandes-son.
- [Graver sans gâcher](tutorial:test-disc), avant de graver la saison pour de bon.
