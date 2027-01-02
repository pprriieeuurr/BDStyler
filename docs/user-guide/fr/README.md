# Guide de l'utilisateur de BDStyler

Ce guide s'adresse à tout le monde et ne suppose rien : vous avez des vidéos (un film, un mariage, des
vacances, un concert…) et vous voudriez un **disque Blu-ray** qu'un lecteur de salon lit, avec un menu
que vous avez dessiné (depuis la 2.6.0, un tel disque peut aussi être fait sur un DVD, à titre
d'expérience : [les disques AVCHD sur DVD](09-making-the-disc.md#disques-avchd-sur-dvd-expérimental)).
Inutile de savoir comment un Blu-ray fonctionne de l'intérieur : le guide explique chaque mot la première
fois qu'il apparaît, et le [glossaire](13-glossary-and-faq.md#glossaire) les rassemble tous.

Le guide suit **BDStyler 2.14**, dont la fenêtre, nouvelle dans la 2.0, est la même sous Windows, Linux et
macOS ([la fenêtre](04-the-window.md) en montre les parties). La version 2.1 fait les mêmes disques que
la version 1.6, aux effets des menus près (contours, ombres, dégradés, formes tournées, images translucides)
([comment l'obtenir](02-installing.md#télécharger-bdstyler)). Le
[menu pop-up d'un titre](05-videos-and-titles.md#menu-pop-up) est nouveau dans la 2.4.0 (expérimental).

Nouveau dans la 2.14.0 : avec **Son d'origine**, un
[TrueHD est copié](05-videos-and-titles.md#le-son-dune-piste--converti-ou-loriginal) tel quel, Dolby Atmos
compris, avec un cœur AC-3 que BDStyler lui ajoute (expérimental, essayé sur aucune platine).

Nouveau dans la 2.13.0 : le libellé d'un bouton peut avoir un [contour et une ombre](07-buttons.md#le-contour-et-lombre-du-libellé),
un modèle peut être [appliqué au projet ouvert](06-menus.md#donner-à-votre-projet-les-menus-dun-modèle), les
chapitres peuvent être [lus dans un fichier](05-videos-and-titles.md#fichiers-de-chapitres) et un menu peut
[faire quelque chose après une durée choisie](06-menus.md#ce-qui-suit-un-menu) (expérimental) ; **Gauche** et
**Droite** passent aussi d'une rangée d'une grille de boutons à la suivante. Rien de neuf dans la 2.13.0 n'a
été essayé sur une platine.

Nouveau dans la 2.12.0 : [**Ajouter un emplacement vide**](05-videos-and-titles.md#ajouter-un-emplacement-vide)
donne à un projet plus d'emplacements vidéo qu'il n'a de vidéos, pour un modèle à vous (essayé par les
seuls tests automatiques).

Nouveau dans la 2.11.0 : un bouton peut [lire des titres à la suite](07-buttons.md#lire-des-titres-à-la-suite)
et [choisir le son et les sous-titres par leur langue](07-buttons.md#choisir-par-la-langue). Le
[bouton Reprendre](07-buttons.md#le-bouton-reprendre-expérimental), les
[diaporamas de photos](05-videos-and-titles.md#les-diaporamas-de-photos-expérimental) et
l'[import d'un projet DVDStyler](04-the-window.md#importer-un-projet-dvdstyler-expérimental) sont nouveaux et
expérimentaux. Rien de ce qui est nouveau dans la 2.11.0 n'a été essayé sur une platine. L'[éditeur
Android](12-android.md) gagne la sélection de plusieurs éléments, le copier-coller, la simulation et vos
propres modèles, rien de cela n'ayant encore été essayé sur un téléphone ni sur une tablette.

Cette traduction suit la [version anglaise](../en/README.md), qui fait référence. Les captures d'écran
montrent l'interface en anglais ; les noms des boutons et des menus sont donnés ici tels que BDStyler les
affiche en français.

> [!IMPORTANT]
> BDStyler est jeune. Ses disques sont vérifiés par des logiciels indépendants, mais **deux lecteurs
> de salon seulement les ont lus jusqu'ici** (un LG BD350 et un Panasonic DP-UB150). Avant de graver un disque qui compte, lisez
> [ce qui a été essayé](../../advanced-guide/10-compatibility-and-limits.md) (en anglais), et essayez
> d'abord un [disque réinscriptible](10-burning.md#quel-disque-acheter) si vous le pouvez.

## Sommaire

1. [Ce que fait BDStyler](01-what-bdstyler-does.md) : un disque avec des menus, ce qu'il vous faut, les
   mots à connaître.
2. [Installer BDStyler](02-installing.md) : Windows, macOS, Linux, et ffmpeg, dont BDStyler a besoin.
3. [Votre premier disque, pas à pas](03-first-disc.md) : de vos vidéos à un disque gravé, d'une traite.
4. [La fenêtre](04-the-window.md) : la barre d'outils, les volets, la vue Fichier, chaque bouton, et
   l'import d'un projet DVDStyler.
5. [Vidéos et titres](05-videos-and-titles.md) : ajouter des vidéos, le menu pop-up d'un titre, chapitres,
   pistes audio, sous-titres, diaporamas de photos.
6. [Les menus](06-menus.md) : fonds, textes, images, formes, musique, couleurs, mise en page.
7. [Les boutons](07-buttons.md) : ce que fait un bouton, son allure, et comment la télécommande passe de
   l'un à l'autre.
8. [Essayer le disque à l'écran](08-trying-the-disc.md) : la simulation de la télécommande.
9. [Fabriquer le disque](09-making-the-disc.md) : compiler, et vérifier ce qui a été fabriqué.
10. [Graver](10-burning.md) : les disques à acheter, le graveur, comment graver sans risque, plusieurs
    copies, et la vérification d'un disque après coup.
11. [Quand quelque chose ne va pas](11-troubleshooting.md) : les problèmes courants et leurs solutions.
12. [BDStyler sur Android](12-android.md) : un disque des vidéos du téléphone, et l'éditeur de projets.
13. [Glossaire et questions](13-glossary-and-faq.md).

## Autres documents

* Le [guide avancé](../../advanced-guide/README.md) (en anglais) s'adresse à ceux qui veulent savoir
  exactement ce qui va sur le disque, piloter BDStyler en ligne de commande, ou régler ce que l'interface
  ne montre pas.
* La [référence](../../reference/README.md) (en anglais) liste chaque commande, raccourci clavier et
  message des vérifications.
* L'[accueil de la documentation](../../README.md) liste tout le reste, documents pour les développeurs
  compris.

## Conventions

* Les mots en **gras** sont ce que vous voyez à l'écran : un bouton, un onglet, un menu, un champ.
* **Fichier › Préférences** veut dire : cliquez sur **Fichier**, en haut de la fenêtre, puis sur
  **Préférences** dans la liste à gauche de la [vue Fichier](04-the-window.md#la-vue-fichier).
  **Affichage › Grille** veut dire : cliquez sur **Affichage**, en bas de la fenêtre, puis sur **Grille**.
* Les raccourcis clavier sont écrits pour Windows et Linux (**Ctrl+S**). Sur un Mac, utilisez **Cmd** là
  où il est écrit **Ctrl**.
