+++
title = "Un disque fait sur un téléphone"
summary = "Huit vidéos, un modèle, une image ISO ; un ordinateur la grave."
goal = "Les vidéos de l'année, sorties du téléphone et mises sur un disque avec un menu. Le téléphone fait le disque, un ordinateur le grave."
minutes = 20
needs = [
    "Un téléphone ou une tablette sous Android 8 ou plus récent",
    "Jusqu'à huit vidéos dessus",
    "Son chargeur",
    "Pour la gravure seulement : un ordinateur avec [BDStyler](page:download), un disque vierge et un graveur Blu-ray",
]
cover = "android"
cover_alt = "Le menu du disque d'exemple : huit vidéos de l'année"
+++

Les plus belles vidéos de la famille restent souvent dans un téléphone. L'application Android de BDStyler en fait un vrai Blu-ray, menu compris. Le téléphone fait tout sauf graver : aucun téléphone n'a de graveur Blu-ray.

> [!NOTE]
> Cela a été fait sur un seul modèle de téléphone, un Galaxy S26 Ultra, avec une des premières versions de l'application. Dites-nous si le vôtre se comporte autrement.

## 1. Installez BDStyler sur le téléphone

1. Sur le téléphone, ouvrez la [page de téléchargement](page:download) de ce site et prenez le fichier pour Android.
2. Ouvrez le fichier. Android demande une fois si votre navigateur peut installer des applications : autorisez-le, puis installez.

ffmpeg, qui convertit les vidéos, est déjà dedans.

## 2. Choisissez vos vidéos

Ouvrez BDStyler. Sous **Disque de vidéos**, touchez **Choisir des vidéos**, choisissez-en jusqu'à huit, et confirmez avec **OK**.

> [!NOTE]
> Beaucoup de téléphones récents filment en HDR, que BDStyler ne convertit pas : sur le disque, les couleurs de ces vidéos sont pâles ou ternes. Quand vous filmez pour un disque, désactivez le HDR.

## 3. Choisissez un modèle

Sous **Modèle**, touchez celui que vous voulez. **Souvenirs** est fait pour des vidéos sans rapport entre elles : un bouton par vidéo, jusqu'à huit. Touchez ensuite **Préparer le disque**.

Le téléphone examine les vidéos, et vous dit combien de place le disque prendra au plus. Le travail en demande deux fois plus, pour le disque puis pour son image. Si le téléphone n'a pas cette place, il le dit maintenant, pas au bout d'une heure.

## 4. Écrivez les textes des menus

1. Remplissez **Nom du disque** : « Notre année », par exemple.
2. Regardez la liste des vidéos, juste au-dessus. Le téléphone les a mises dans l'ordre des noms de leurs fichiers, et montre laquelle est « Vidéo 1 », « Vidéo 2 »…
3. Sous **Textes des menus**, écrivez le titre, puis le nom de chaque bouton, dans cet ordre : « La neige », « Le carnaval », « Le jardin »…

## 5. Fabriquez le disque

1. Branchez le téléphone : ce travail demande beaucoup à la batterie.
2. Laissez **Mode brouillon** désactivé. Il est rapide, mais ses disques ne servent qu'aux essais, jamais à la gravure.
3. Touchez **Compiler le disque**.

Il faut au téléphone à peu près le temps que durent les vidéos, et souvent plus. Vous pouvez éteindre l'écran ou vous servir d'autres applications : une notification montre la progression. À la fin, le téléphone vérifie le disque tout seul.

## 6. Copiez l'image sur un ordinateur

Le résultat est un seul fichier, une image ISO, dans le dossier `Download/BDStyler` du téléphone. Copiez-le sur un ordinateur avec un câble USB, une carte mémoire ou votre espace en ligne. Un disque plein est un fichier qui peut atteindre 25 Go : le câble est le plus rapide.

## 7. Gravez-la

> [!NOTE]
> Jusqu'ici, BDStyler n'a gravé des disques que sous Windows. Sous macOS et Linux, vous préférerez peut-être **Outil du système**, dans la fenêtre de gravure : il confie l'image au programme de gravure de votre système.

1. Sur l'ordinateur, ouvrez BDStyler et cliquez sur **Graver une image ISO**, dans la liste de gauche. Si un projet est ouvert, cliquez d'abord sur **Fichier**.
2. Choisissez l'image qui vient du téléphone.
3. Mettez un disque vierge dans le graveur et cliquez sur le bouton bleu **Graver**.

![L'image du téléphone, prête à être gravée sur l'ordinateur](android-burn)

BDStyler relit le disque à la fin, et le compare à l'image.

## Aller plus loin sur le téléphone

La partie **Projets** de l'application ouvre des projets entiers, avec leurs menus, leurs titres et les réglages du disque. Sur une grande tablette tenue en largeur, vous avez même une fenêtre semblable à celle de l'ordinateur.

À partir de BDStyler 2.11.0, vous pouvez aussi sélectionner plusieurs éléments à la fois, les copier et les coller, essayer les menus avec une télécommande à l'écran et créer vos propres modèles.

> [!WARNING]
> Cet éditeur n'a encore jamais servi sur un vrai téléphone, et on l'a seulement vu fonctionner sur une tablette. Rien de ce qu'ajoute la version 2.11.0 n'a été essayé sur un téléphone ou une tablette. Gardez une copie d'un projet avant de l'y modifier.

## Et ensuite

- [BDStyler sur Android](guide:12-android) dans le guide de l'utilisateur.
- [Graver sans gâcher](tutorial:test-disc), pour essayer le disque avant de le graver pour de bon.
