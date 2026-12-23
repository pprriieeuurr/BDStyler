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

Un BD-R se grave une fois pour toutes. Un BD-RE s'efface et se regrave, des centaines de fois. Faites donc comme les professionnels : essayez sur l'un, puis livrez sur l'autre. Ce tutoriel montre aussi les vérifications qui attrapent une erreur avant qu'elle coûte un disque.

Le disque d'exemple est un tour de l'Islande, en quatre courtes vidéos. Court est ici une bonne idée : un essai qui prend cinq minutes est un essai que l'on fait.

## 1. Lisez les vérifications

Ouvrez votre projet et cliquez sur **Compiler**. Sous **Vérifications**, chaque ligne a un signe :

- Un rond rouge avec un point d'exclamation arrête tout : une vidéo introuvable, un menu sans bouton. La ligne dit quoi faire.
- Un triangle orange est un avertissement : le disque peut être fabriqué, mais quelque chose différera de ce que vous attendez peut-être.
- Une coche verte est une bonne nouvelle, comme une taille qui tient sur le disque.
- Un « i » gris ne fait que vous informer, par exemple sur la qualité des vidéos.

![Quatre avertissements sur la cadence, et le bouton qui les corrige tous](test-disc-checks)

Ici, les quatre avertissements disent la même chose : les vidéos sont à 25 images par seconde et le disque à 23,976. La ligne bleue propose le remède. Cliquez sur **Utiliser 25 i/s**, et les quatre avertissements disparaissent. Un seul prend leur place : les disques à 25 images par seconde n'ont été essayés que sur un seul lecteur. C'est une bonne raison d'essayer d'abord le vôtre sur un BD-RE.

## 2. Fabriquez le disque, avec son image

1. Laissez cochée la case de l'image ISO. L'image est un seul fichier qui contient tout le disque : c'est elle que vous graverez, et à elle que vous comparerez les disques.
2. Laissez **Mode brouillon** décoché. Il est rapide, mais ce qu'il donne n'est bon qu'à être regardé sur l'ordinateur, jamais à être gravé.
3. Cliquez sur le bouton bleu **Compiler**.

## 3. Diagnostiquez-le

Quand vous lisez **Terminé.**, cliquez sur **Diagnostiquer le disque**. Le diagnostic démarre tout seul.

![Le diagnostic : ce que contient le disque, et le résultat de toutes les vérifications](test-disc-diagnosis)

BDStyler ouvre le disque comme s'il ne le connaissait pas : il compte les vidéos, les menus et les langues, suit les boutons, et compare le tout à votre projet. Si votre ffmpeg contient libbluray, la bibliothèque dont se sert VLC, BDStyler lui fait aussi ouvrir le disque.

Fermez cette fenêtre une fois le résultat lu.

## 4. Regardez-le sur l'ordinateur

VLC ouvre le dossier du disque ou l'image ISO. C'est un bon moyen de vérifier les vidéos, le son et les sous-titres. N'y jugez pas les menus : VLC ne montre pas toutes les sortes de menus Blu-ray. Pour eux, prenez la simulation, avec **F5**.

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
2. Les flèches vont où vous vous y attendez, et l'on peut atteindre chaque bouton.
3. Chaque bouton fait ce qu'il dit : la vidéo, le chapitre, la langue.
4. À la fin de chaque vidéo, le disque va où vous voulez qu'il aille.
5. La touche qui ramène le menu fonctionne pendant une vidéo.
6. Les textes se lisent depuis votre place, et rien n'est coupé sur les bords.

Notez ce que vous voulez changer.

Le lecteur ne lit pas du tout le disque ? Certains lecteurs ne lisent pas les BD-RE : essayez un BD-R avant de chercher une erreur.

## 7. Corrigez, et gravez encore

Changez votre projet, et refabriquez le disque. BDStyler n'écrit pas par-dessus l'image de la dernière fois : la nouvelle s'appelle `BDSTYLER_2.iso`, la suivante `BDSTYLER_3.iso`.

Remettez le même BD-RE dans le graveur, et gravez la nouvelle image. BDStyler voit que le disque n'est pas vide, et vous demande quoi faire. Sous macOS seulement, il ne peut pas voir ce que contient un disque.

![Avant d'effacer un disque, BDStyler dit ce qu'il contient et demande](test-disc-erase)

Tous les disques faits sur un ordinateur s'appellent « BDSTYLER » : assurez-vous que celui-ci est bien votre dernier essai, puis répondez **Oui**. Recommencez autant de fois qu'il le faut : ce disque est fait pour cela.

## 8. Gravez le disque définitif

Tout va bien à la télévision ? Mettez un BD-R dans le graveur, et gravez l'image de votre dernier essai, celle qui porte le plus grand numéro. À la fin, une ligne compte :

![Le résultat de la vérification : le disque est identique à l'image](test-disc-verified)

**Disque gravé et vérifié : il est identique à l'image.** Pas un octet ne diffère. Pour plusieurs disques, réglez **Copies** : chacun est vérifié de la même façon. Cela n'a été essayé jusqu'ici que sur un graveur simulé.

> [!TIP]
> Gardez l'image ISO. Dans un an, mettez un disque dans le graveur, cliquez sur **Graver**, puis sur **Graver une image ISO**, choisissez l'image et cliquez sur **Vérifier un disque** : BDStyler relit le disque et vous dit s'il est encore bon. Cela aussi n'a été essayé que sur un graveur simulé, et ne marche pas sous macOS.

## 9. Parlez-nous de votre lecteur

Deux lecteurs seulement ont lu des disques faits avec BDStyler jusqu'ici, et ces disques venaient de la version 1. Bon ou mauvais, votre essai vaut beaucoup pour la prochaine personne qui a le même lecteur. [Dites-nous](guide:11-troubleshooting#getting-help) sa marque et son modèle, et ce qui a marché.

## Et ensuite

- [Graver](guide:10-burning) dans le guide de l'utilisateur : quels disques acheter, pourquoi 2×, et tous les réglages.
- [La gravure a échoué](guide:11-troubleshooting#the-burn-failed) : ce qu'il faut essayer ensuite.
- [Ce qui a été essayé, et sur quoi](advanced:10-compatibility-and-limits#what-was-tried-on-what) : les lecteurs, le graveur, les systèmes (en anglais).
