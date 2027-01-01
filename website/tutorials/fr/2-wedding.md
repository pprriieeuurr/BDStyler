+++
title = "Un disque de mariage"
summary = "Quatre vidéos à regarder une par une ou à la suite, votre photo derrière le menu, vos prénoms dessus."
goal = "Toute la journée en quatre parties, à regarder une par une ou à la suite, un menu avec vos prénoms et votre photo, et des copies pour la famille."
minutes = 20
needs = [
    "BDStyler, [installé](page:download) avec ffmpeg",
    "Les vidéos de la journée",
    "Une photo de la journée",
    "Des disques vierges et un graveur Blu-ray, pour les deux dernières étapes seulement",
]
cover = "wedding"
+++

Emma et Louis se sont mariés le 13 juin 2026. Leurs quatre vidéos durent 2 heures et 40 minutes : assez pour qu'il faille surveiller un peu la taille, et ce tutoriel montre comment. Si vous n'avez jamais fait de disque, commencez par [Votre premier disque](tutorial:first-disc).

## 1. Nommez les vidéos dans l'ordre de la journée

Copiez les vidéos et la photo dans un dossier de votre ordinateur, pas sur une clé USB. Mettez ensuite un numéro devant le nom de chaque vidéo : `1 - Cérémonie`, `2 - Vin d'honneur`, `3 - Repas`, `4 - Soirée`. BDStyler ajoute les vidéos dans l'ordre de leurs noms : chacune ira ainsi toute seule à sa place.

## 2. Choisissez le modèle Mariage

Cliquez sur **Tous les modèles** (si un projet est ouvert, cliquez d'abord sur **Fichier**), choisissez **Mariage**, puis l'un de ses trois coloris. Ce tutoriel prend **Rose poudré**. Cliquez sur **Créer le projet**.

## 3. Ajoutez les quatre vidéos d'un coup

Cliquez sur **Ajouter vidéos** dans la barre d'outils, sélectionnez les quatre fichiers, et ouvrez-les.

![Les quatre vidéos ont rempli les quatre emplacements du modèle](wedding-titles)

Chacune a rempli son emplacement, et les boutons du menu y mènent déjà. Vous avez moins de quatre vidéos ? Cliquez sur **Retirer les emplacements vides**, le petit bouton marqué d'un signe moins au-dessus de la liste. Vous en avez plus ? Les autres s'ajoutent à la fin, et il leur faudra un bouton : [Une saison entière](tutorial:series) montre comment faire.

Enregistrez le projet avec **Ctrl+S**, à côté des vidéos.

## 4. Écrivez les prénoms et la date

Double-cliquez sur les prénoms du menu et, à droite, remplacez le texte de **Contenu** par les vôtres. Faites de même avec la date. Les boutons se renomment de la même façon : leur texte est leur **Libellé**.

## 5. Posez la photo derrière les textes

La photo pourrait être le fond du menu, mais elle cacherait les couleurs du modèle. Posez-la plutôt sur tout le menu, presque transparente : les couleurs se voient à travers, et les prénoms restent faciles à lire.

1. Cliquez sur **Image** dans la barre d'outils et choisissez la photo.
2. Dans l'onglet **Propriétés**, tapez sa position et sa taille : **X** 0, **Y** 0, largeur 1920, hauteur 1080.
3. Dans **Ajustement**, choisissez **Remplir (rogner)** : la photo couvre tout le menu, sans être déformée.
4. Dans l'onglet **Style**, baissez l'**Opacité** à environ 30 %.
5. Cliquez sur **Arrière-plan** dans la barre d'outils : la photo passe derrière tout le reste. Si la barre d'outils montre des icônes sans nom, arrêtez le pointeur sur l'une d'elles pour lire ce qu'elle fait.
6. Cochez **Verrouillé**, dans l'onglet **Propriétés**. Vous pouvez maintenant cliquer sur les textes sans déplacer la photo.

![La photo derrière les prénoms, à 30 % d'opacité](wedding-photo)

## 6. Voyez comment « Tout lire » enchaîne la journée

Cliquez sur **Tout lire**, sur le menu. Dans l'onglet **Propriétés**, sous **Actions à la validation**, son action est **Lire des titres à la suite**, et la liste **Titres lus à la suite** contient les quatre parties, numérotées dans l'ordre de lecture : la cérémonie, le vin d'honneur, le repas et la soirée. Le modèle l'a fait pour vous. Décochez une partie pour l'écarter, ou changez l'ordre avec les flèches.

Une partie choisie avec son propre bouton est lue seule, puis le menu revient : c'est ce que dit **À la fin**, dans l'onglet **Titre** de chaque vidéo.

![« Tout lire » et les titres qu'il lit, dans leur ordre](wedding-play-all)

Essayez : appuyez sur **F5**, puis sur **Entrée** quand **Tout lire** est sélectionné. Appuyez sur **Fin** pour sauter à la fin de chaque partie, et regardez ce qui vient après. **F5** arrête la simulation. Aucun lecteur de salon n'a encore été essayé avec cette action : vérifiez-la sur le vôtre à l'étape 8.

## 7. Faites tenir le tout sur un disque

Regardez la jauge en haut de la fenêtre. Pour 2 heures et 40 minutes, elle est rouge : elle compte le maximum de place que les vidéos pourraient prendre.

Cliquez dessus, et choisissez **Ajustée au disque**. BDStyler calcule alors la qualité qui remplit le disque sans déborder. Sur un disque de 25 Go, 2 heures et 40 minutes gardent une très bonne image.

> [!NOTE]
> La jauge passe alors à l'orange : le disque sera presque plein. Aucun disque aussi rempli n'a encore été gravé avec BDStyler, raison de plus pour n'en graver d'abord qu'un seul.

## 8. Fabriquez le disque, et gravez-en un seul

1. Cliquez sur **Compiler**, lisez les **Vérifications**, puis cliquez sur le bouton bleu **Compiler**. Comptez à peu près le temps que durent les vidéos, et souvent plus.
2. Quand c'est fini, cliquez sur **Diagnostiquer le disque**. Lisez le résultat, puis fermez cette fenêtre.
3. Cliquez sur **Graver** en haut de la fenêtre, puis sur **Graver une image ISO**, et choisissez l'image que BDStyler vient de faire, à côté de votre projet.
4. Gravez un seul disque, et essayez-le sur le lecteur du salon : chaque bouton, et **Tout lire** d'une partie à la suivante.

> [!TIP]
> Faites ce premier disque sur un BD-RE, qui s'efface. [Graver sans gâcher](tutorial:test-disc) montre comment.

## 9. Gravez les copies

Tout est comme vous le voulez ? Cliquez sur **Graver**, puis sur **Graver une image ISO**, et choisissez de nouveau la même image. Mettez dans **Copies** le nombre de disques, et cliquez sur le bouton bleu **Graver**.

![Cinq copies demandées, dans la fenêtre qui grave le disque](wedding-copies)

BDStyler vérifie chaque disque, l'éjecte et demande le suivant. Mettez un disque vierge et fermez le tiroir : la gravure suivante démarre toute seule.

> [!NOTE]
> Les copies en série n'ont été essayées que sur un graveur simulé : restez à côté pour les deux premiers disques. Sous macOS et Linux, aucune gravure n'a encore été essayée ; sous macOS, gravez les copies une par une.

Écrivez sur les disques avec un feutre fait pour cela, et n'y collez jamais d'étiquette en papier : elle peut déséquilibrer le disque dans le lecteur.

## Et ensuite

- [Des menus à votre goût](tutorial:look) : contours, ombres, formes et musique.
- [Partager un modèle](tutorial:share-a-template), pour réutiliser ce menu lors d'un autre mariage.
