+++
title = "Graver sans gâcher"
summary = "D'abord un disque réinscriptible, puis le disque définitif, relu et comparé."
goal = "Un disque essayé sur votre propre lecteur avant d'être gravé pour de bon, et des copies que vous pouvez vérifier une par une."
minutes = 20
needs = [
    "Un projet prêt : voyez [Votre premier disque](tutorial:first-disc)",
    "Un graveur Blu-ray",
    "Un BD-RE de 25 Go, qui s'efface, et un BD-R pour le disque définitif",
    "Votre lecteur Blu-ray",
]
cover = "test-disc"
cover_alt = "Le menu du disque d'exemple : le tour de l'Islande en quatre vidéos"
+++

Un BD-R se grave une fois pour toutes. Un BD-RE s'efface et se regrave, des centaines de fois. Faites donc comme les professionnels : essayez sur un BD-RE, puis livrez sur un BD-R. Ce tutoriel montre aussi les vérifications qui repèrent une erreur avant qu'elle ne coûte un disque.

Le disque d'exemple est un tour de l'Islande, en quatre courtes vidéos. Faire court est ici une bonne idée : un essai qui prend cinq minutes, on le fait vraiment.

## 1. Lisez les vérifications

Ouvrez votre projet et cliquez sur **Compiler**. Sous **Vérifications**, chaque ligne a un signe :

- Un rond rouge avec un point d'exclamation arrête tout : une vidéo introuvable, un menu sans bouton. La ligne dit quoi faire.
- Un triangle orange est un avertissement : le disque peut être fabriqué, mais quelque chose ne sera peut-être pas comme vous l'attendez.
- Une coche verte est une bonne nouvelle, comme une taille qui tient sur le disque.
- Un « i » gris ne fait que vous informer, par exemple sur la qualité des vidéos.

![Quatre avertissements sur la cadence, et le bouton qui les corrige tous](test-disc-checks)

Ici, les quatre avertissements disent la même chose : les vidéos sont à 25 images par seconde et le disque à 23,976. La ligne bleue propose le remède. Cliquez sur **Utiliser 25 i/s**, et les quatre avertissements disparaissent. Un seul prend leur place : les disques à 25 images par seconde n'ont été essayés que sur un seul lecteur. C'est une bonne raison d'essayer d'abord le vôtre sur un BD-RE.

## 2. Fabriquez le disque, avec son image

1. Laissez cochée la case de l'image ISO. L'image est un seul fichier qui contient tout le disque : c'est elle que vous graverez, et à elle que vous comparerez les disques.
2. Laissez **Mode brouillon** décoché. Il est rapide, mais ce qu'il donne n'est bon qu'à être regardé sur l'ordinateur, jamais à être gravé.
3. Cliquez sur le bouton bleu **Compiler**.

## 3. Diagnostiquez-le

Attendez de lire **Terminé.** Cliquez alors sur **Diagnostiquer le disque** : le diagnostic démarre tout seul.

![Le diagnostic : ce que contient le disque, et le résultat de toutes les vérifications](test-disc-diagnosis)

BDStyler ouvre le disque comme s'il ne le connaissait pas : il compte les vidéos, les menus et les langues, suit les boutons, et compare le tout à votre projet. Si votre ffmpeg contient libbluray, la bibliothèque dont se sert VLC, BDStyler lui fait aussi ouvrir le disque.

Fermez cette fenêtre une fois le résultat lu.

## 4. Regardez-le sur l'ordinateur

VLC ouvre le dossier du disque ou l'image ISO. C'est un bon moyen de vérifier les vidéos, le son et les sous-titres. En revanche, n'y jugez pas vos menus : VLC ne montre pas toutes les sortes de menus Blu-ray. Pour eux, servez-vous de la simulation, avec **F5**.

## 5. Gravez le BD-RE

> [!NOTE]
> Jusqu'ici, cela n'a été fait que sous Windows, avec un seul modèle de graveur. Sous macOS et Linux, aucune gravure n'a encore été essayée : dans la fenêtre de gravure, vous préférerez peut-être **Outil du système**. Il confie l'image au programme de gravure de votre système.

1. Mettez le BD-RE dans le graveur. Cliquez sur **Graver** en haut de la fenêtre, puis sur **Graver une image ISO**.
2. Choisissez l'image que vous venez de faire. Elle est à côté de votre projet, et elle s'appelle `BDSTYLER.iso`.
3. Laissez **Vitesse** sur **Automatique**, et **Vérifier le disque après la gravure** coché.
4. Cliquez sur le bouton bleu **Graver**.

Un BD-RE neuf est d'abord formaté, ce qui est rapide. Il s'écrit ensuite environ deux fois plus lentement qu'un BD-R. La vérification qui suit relit tout ce qui a été écrit.

## 6. Essayez-le sur le lecteur

C'est le seul essai qui compte. Installez-vous sur le canapé, télécommande en main, et suivez cette liste :

1. Le menu apparaît tout seul, et le bon bouton est en surbrillance.
2. Les flèches vont là où vous l'attendez, et l'on peut atteindre chaque bouton.
3. Chaque bouton fait ce qu'il dit : la vidéo, le chapitre, la langue.
4. À la fin de chaque vidéo, la suite est bien celle que vous vouliez.
5. La touche qui ramène le menu fonctionne pendant une vidéo.
6. Les textes se lisent depuis votre place, et rien n'est coupé sur les bords.

Notez ce que vous voulez changer.

Le lecteur ne lit pas du tout le disque ? Certains lecteurs ne lisent pas les BD-RE : essayez un BD-R avant de chercher une erreur.

## 7. Corrigez, et gravez de nouveau

Modifiez votre projet, et fabriquez de nouveau le disque. BDStyler n'écrit pas par-dessus l'image de la dernière fois : la nouvelle s'appelle `BDSTYLER_2.iso`, la suivante `BDSTYLER_3.iso`.

Remettez le même BD-RE dans le graveur, et gravez la nouvelle image. BDStyler voit que le disque n'est pas vide, et vous demande confirmation avant de l'effacer. Sous macOS seulement, il ne peut pas voir ce que contient un disque.

![Avant d'effacer un disque, BDStyler dit ce qu'il contient et vous demande de confirmer](test-disc-erase)

Tous les disques que BDStyler fait sur un ordinateur s'appellent « BDSTYLER » : assurez-vous que celui-ci est bien votre dernier essai, puis répondez **Oui**. Recommencez autant de fois qu'il le faut : ce disque est fait pour cela.

## 8. Gravez le disque définitif

Tout va bien sur le téléviseur ? Mettez un BD-R dans le graveur, et gravez l'image de votre dernier essai, celle qui porte le plus grand numéro. À la fin, une seule ligne compte :

![Le résultat de la vérification : le disque est identique à l'image](test-disc-verified)

**Disque gravé et vérifié : il est identique à l'image.** Pas un octet ne diffère. Pour plusieurs disques, indiquez leur nombre dans **Copies** : chacun est vérifié de la même façon. Les copies en série n'ont été essayées jusqu'ici que sur un graveur simulé.

> [!TIP]
> Gardez l'image ISO. Dans un an, mettez un disque dans le graveur, cliquez sur **Graver**, puis sur **Graver une image ISO**, choisissez l'image et cliquez sur **Vérifier un disque** : BDStyler relit le disque et vous dit s'il est encore bon. Là encore, l'essai n'a été fait que sur un graveur simulé, et cela ne marche pas sous macOS.

## 9. Parlez-nous de votre lecteur

Deux lecteurs seulement ont lu des disques faits avec BDStyler jusqu'ici, et presque tous ces disques venaient de la version 1. Réussi ou non, votre essai sera précieux pour la prochaine personne qui aura le même lecteur. [Dites-nous](guide:11-troubleshooting#getting-help) la marque et le modèle du vôtre, et ce qui a marché.

## Et ensuite

- [Graver](guide:10-burning) dans le guide de l'utilisateur : quels disques acheter, pourquoi 2×, et tous les réglages.
- [La gravure a échoué](guide:11-troubleshooting#the-burn-failed) : ce qu'il faut essayer ensuite.
- [Ce qui a été essayé, et sur quoi](advanced:10-compatibility-and-limits#what-was-tried-on-what) : les lecteurs, le graveur, les systèmes (en anglais).
