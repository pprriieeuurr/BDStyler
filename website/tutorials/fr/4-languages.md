+++
title = "Plusieurs langues"
summary = "Deux bandes-son, des sous-titres dans deux langues, et un menu pour choisir."
goal = "Un film en français et en anglais, avec ou sans sous-titres, et un menu où le spectateur choisit une fois pour tout le disque."
minutes = 20
needs = [
    "BDStyler, [installé](page:download) avec ffmpeg",
    "Un fichier vidéo qui contient deux bandes-son",
    "Deux fichiers de sous-titres, `.srt` par exemple",
    "Savoir ajouter une vidéo : voyez [Votre premier disque](tutorial:first-disc)",
]
cover = "languages"
+++

Sur un Blu-ray, le spectateur peut changer le son et les sous-titres avec la télécommande, mais seulement à tâtons. Un menu qui dit « Français », « Anglais » et « Anglais sous-titré » est bien plus aimable. Voici comment en faire un.

> [!NOTE]
> BDStyler prend les bandes-son qui sont dans le fichier vidéo. Si votre deuxième langue est dans un fichier à part, réunissez d'abord les deux dans un seul fichier vidéo, avec un logiciel comme MKVToolNix.

## 1. Créez le projet

1. Cliquez sur **Tous les modèles** (si un projet est ouvert, cliquez d'abord sur **Fichier**), choisissez **Film** et son coloris **Bleu nuit**, puis cliquez sur **Créer le projet**.
2. Double-cliquez sur **Film** dans la liste de gauche, et choisissez votre film.
3. Enregistrez à côté du film avec **Ctrl+S**.

Sur les images de ce tutoriel, le menu a déjà ses textes et une photo : [Votre premier disque](tutorial:first-disc#5-write-your-texts) montre comment les mettre.

## 2. Vérifiez les bandes-son

Cliquez sur **Film** dans la liste de gauche, et descendez dans l'onglet **Titre** jusqu'à **Pistes audio** : chaque ligne est une bande-son du fichier. Regardez deux colonnes :

- **Langue** est un code de trois lettres : `fre` pour le français, `eng` pour l'anglais. Si une ligne indique `und`, double-cliquez dessus et corrigez-la : les lecteurs affichent cette langue.
- **Disque** est le numéro de la piste sur le disque. Notez ces numéros : les boutons en auront besoin, sauf s'ils choisissent par langue (étape 8).

La première piste est celle que l'on entend quand rien n'est choisi. Les flèches sous le tableau changent l'ordre.

## 3. Ajoutez les sous-titres

Juste en dessous, dans **Sous-titres**, cliquez sur **Ajouter** et choisissez vos deux fichiers. BDStyler lit la langue dans leur nom : `La traversée.fr.srt` est en français, `La traversée.en.srt` en anglais.

![Deux bandes-son et deux pistes de sous-titres, chacune avec sa langue et son numéro sur le disque](languages-tracks)

Laissez **Au lancement** tel quel : le film démarre sans sous-titres, sauf si un bouton les demande.

## 4. Faites un menu à partir d'un autre

Le menu des chapitres a déjà l'allure voulue. Copiez-le.

1. Cliquez sur le menu **Chapitres** à gauche, puis sur une partie vide du menu lui-même : les touches qui copient n'agissent que là. Appuyez sur **Ctrl+A** pour tout sélectionner, puis sur **Ctrl+C**.
2. Cliquez sur **Nouveau menu** dans la barre d'outils, puis appuyez sur **Ctrl+V**. Tout est là, à la même place.
3. Il ne manque que le fond. Cliquez sur **Fond**, la dernière ligne des calques, et donnez-lui l'image des autres menus. S'ils n'ont qu'une couleur, tapez son code : ici, `#08101F`.
4. Double-cliquez sur le titre du menu. À droite, remplacez le texte de **Contenu** par « LANGUES ».
5. Cliquez sur un bouton de la deuxième rangée, gardez **Ctrl** enfoncé et cliquez sur les deux autres, puis appuyez sur **Suppr**.
6. Donnez un nouveau **Libellé** aux trois qui restent : « Français », « Anglais », « Anglais sous-titré ».

Faites un clic droit sur le nouveau menu à gauche, choisissez **Renommer**, et appelez-le « Langues ». Ce nom n'est que pour vous.

## 5. Dites ce que fait chaque bouton

Ces boutons lancent encore un chapitre. Cliquez sur le premier. Dans l'onglet **Propriétés**, sous **Actions à la validation**, changez son action et ajoutez-en deux avec le bouton **+** :

1. **Choisir la piste audio**, avec le numéro 1.
2. **Choisir les sous-titres**, sur **Désactivés**.
3. **Aller à un menu**, sur **(menu principal)**.

Les deux autres boutons ont les trois mêmes actions, avec d'autres numéros :

| Bouton | Piste audio | Sous-titres |
|---|---|---|
| Français | 1 | Désactivés |
| Anglais | 2 | Désactivés |
| Anglais sous-titré | 2 | 1 |

![Le troisième bouton choisit la deuxième bande-son et les premiers sous-titres, puis revient au menu principal](languages-button)

> [!TIP]
> Un bouton ne fait qu'un saut, et ce saut vient en dernier : d'abord les choix, ensuite le menu ou le film.

> [!NOTE]
> À partir de BDStyler 2.11.0, vous pouvez aussi choisir une piste par sa langue : mettez **Choisir par** sur **Langue**, puis choisissez la **Langue**. L'étape 8 dit quand cela aide.

## 6. Ajoutez un bouton vers ce menu

1. Revenez au menu principal. Cliquez sur le bouton **Chapitres** et appuyez sur **Ctrl+D** pour le copier.
2. Faites glisser la copie sous les deux autres, et tapez « Langues » dans **Libellé**.
3. Son action est déjà **Aller à un menu** : choisissez « Langues » dans la liste.
4. Dans l'onglet **Navigation**, cliquez sur **Calculer la navigation du menu**. Faites-le aussi dans le nouveau menu.

![Le troisième bouton du menu principal mène aux langues](languages-main)

## 7. Essayez les choix

Ouvrez le menu « Langues » et appuyez sur **F5**. Choisissez « Anglais sous-titré » avec les flèches, et appuyez sur **Entrée** : vous voilà de retour au menu principal. Appuyez sur **Entrée** quand **Lecture** est sélectionné.

![La simulation dit avec quelle bande-son et quels sous-titres le film est lu](languages-simulation)

La simulation montre les pistes avec lesquelles le film serait lu : la deuxième bande-son et les premiers sous-titres. Essayez les deux autres boutons de la même façon.

## 8. Attention à l'ordre des pistes

Le disque retient le choix pour toutes les vidéos qui suivent. Avec un numéro de piste, il retient un *numéro*, pas une langue. Si l'anglais est la deuxième piste du film et la première d'un bonus, le bonus parlera français.

Donnez donc le même ordre aux pistes de toutes les vidéos du disque, avec les flèches sous les tableaux. Ou choisissez par langue : dans **Choisir la piste audio** et **Choisir les sous-titres**, mettez **Choisir par** sur **Langue**. Chaque vidéo prend alors sa première piste dans cette langue, quel que soit son ordre. Une vidéo sans cette langue lit sa première bande-son et garde ses propres sous-titres, et les **Vérifications** vous le signalent. Pour désactiver les sous-titres, gardez **Numéro de piste** avec **Désactivés**. Le choix par langue est nouveau dans BDStyler 2.11.0 et n'a encore été essayé sur aucun lecteur de salon.

## Et ensuite

- [Des menus à votre goût](tutorial:look), pour rendre ce menu moins sage.
- [Les pistes audio](guide:05-videos-and-titles#audio-tracks) et [les sous-titres](guide:05-videos-and-titles#subtitles) dans le guide de l'utilisateur : la taille et la couleur des sous-titres, leur décalage, le son gardé tel quel.
