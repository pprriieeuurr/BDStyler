# 12. BDStyler sur Android

BDStyler fonctionne aussi sur les téléphones et tablettes Android (Android 8 ou plus récent, processeur
Arm 64 bits, ce qu'a presque tout téléphone récent). Il fabrique le disque sur le téléphone ; vous gravez
ensuite son image ISO sur un ordinateur, car les téléphones n'ont pas de graveur Blu-ray.

> [!WARNING]
> Le disque rapide a été essayé sur un téléphone. L'**éditeur de projets** n'a encore jamais servi sur un
> téléphone : gardez une copie d'un projet avant de l'enregistrer par-dessus sur le téléphone, et
> signalez ce qui ne va pas, s'il vous plaît.

## Installer

1. Sur le téléphone, ouvrez la [dernière version](https://github.com/pprriieeuurr/BDStyler/releases/latest)
   et téléchargez `BDStyler-<version>-android-arm64.apk`.
2. Ouvrez le fichier téléchargé. Android demande, une fois, d'autoriser votre navigateur (ou votre
   gestionnaire de fichiers) à installer des applications inconnues : autorisez-le, puis installez.

BDStyler ne vient pas de Google Play, mais il est signé avec la clé du projet : chaque nouvelle version
s'installe par-dessus la précédente et garde vos données.

## Un disque de vos vidéos, vite

La partie **Disque de vidéos** de l'application fait un disque en quelques touchers :

1. **Choisir des vidéos** : jusqu'à huit vidéos du téléphone, puis **OK**.
2. **Modèle** : l'allure du menu, comme sur un ordinateur.
3. **Préparer le disque** : le téléphone analyse les vidéos, puis montre la cadence du disque et sa
   taille maximale. S'il manque de place, il le dit.
4. Changez le **Nom du disque** et les **Textes des menus** (chaque bouton et chaque texte).
5. **Compiler le disque**. Le **Mode brouillon** fait un disque rapide, non conforme, seulement pour
   essayer ; laissez-le désactivé pour un disque à graver.

La compilation continue écran éteint et pendant que vous utilisez d'autres applications ; une
notification montre son avancement. Elle dure à peu près autant que les vidéos, souvent plus : gardez le
téléphone branché. À la fin, le téléphone vérifie le disque avec les mêmes vérifications que
**Diagnostiquer un disque** sur un ordinateur, et l'image ISO se trouve dans le dossier
`Download/BDStyler` du téléphone (« Téléchargements » dans certaines applications).

Pour la graver : copiez l'image sur un ordinateur (avec un câble USB, une carte mémoire ou un dossier en
ligne), puis, dans BDStyler sur l'ordinateur, **Fichier › Graver une image ISO** (voir
[Graver](10-burning.md)).

## Modifier un projet

La partie **Projets** ouvre les mêmes projets `.bdstyler` que l'ordinateur, ou en crée de nouveaux :

* **Ouvrir un projet…** ouvre un projet copié sur le téléphone ; **Nouveau projet…** en crée un à partir
  d'un modèle ; **Reprendre** ramène des modifications qui n'avaient pas été enregistrées.
* Trois onglets : **Menus**, **Titres** et **Disque**.
  * **Menus** : touchez un élément pour le sélectionner, faites-le glisser pour le déplacer, faites
    glisser son coin pour le redimensionner. Ajoutez des textes, des images, des formes et des boutons ;
    réglez leurs couleurs, les actions des boutons et leur navigation ; le fond et la musique du menu ;
    ajoutez, dupliquez ou supprimez des menus, et choisissez le menu principal. Les effets d'un texte,
    d'une image et d'une forme se règlent ici aussi, avec les mêmes champs et les mêmes limites que sur
    un ordinateur : **Contour**, **Ombre**, **Opacité**, **Rotation** et **Dégradé** (voir
    [Les menus](06-menus.md#les-textes)). Le menu est dessiné avec eux. Les boutons **−** et **+** d'un
    angle font le tour : de 345 à 0, et de 0 à 345. Les deux décalages d'une ombre peuvent être
    négatifs : leurs champs ouvrent donc le clavier des lettres, où le signe moins se trouve parmi les
    symboles (le clavier des chiffres de certains téléphones n'en a pas) ; le bouton **−** descend lui
    aussi sous zéro. **X** et **Y** ouvrent aussi le clavier des lettres tant que l'élément commence avant
    le menu, ce qu'une forme tournée d'un quart de tour peut faire. Les champs de **Position et taille**
    acceptent ce qu'ils affichent, même au-delà du menu : un élément qui commence au-dessus du menu, ou
    qui est plus haut que lui, garde son nombre, et **+** et **−** le font varier à partir de là : après
    un pas de l'un des deux, l'autre le ramène, sauf si ce pas a été écourté à une extrémité (à 0, à 1
    pour une taille, ou au bord droit ou inférieur du menu) : l'autre bouton fait alors un pas entier, et
    le nombre n'est plus celui d'avant. Un bouton peut ne rien donner, ou moins qu'un pas, quand l'élément
    atteint le bord droit ou le bord inférieur du menu, s'arrête quelques pixels avant ce bord, le dépasse
    ou est plus long que le menu, et après que l'élément a été modifié autrement que par ce champ, par
    exemple en le faisant glisser. Si vous touchez le nombre ou annulez une modification, ces limites sont
    reprises à partir de l'endroit où se trouve alors l'élément.
  * **Titres** : ajoutez des vidéos, choisissez la vidéo d'un titre, réglez ses chapitres (aussi des
    chapitres automatiques, ou ceux du fichier), ses pistes audio et ses sous-titres, et ce qui se passe à
    sa fin. Sous chaque piste audio, **Son sur le disque** choisit, comme sur l'ordinateur, entre
    **Convertie en AC-3 si besoin** et **Son d'origine (expérimental)**, et dit ce que la piste devient sur
    le disque (voir
    [Vidéos et titres](05-videos-and-titles.md#le-son-dune-piste--converti-ou-loriginal)).
  * **Disque** : le nom du projet, le **Nom du volume** (le nom du disque), le type de disque, la qualité
    vidéo, le **Format vidéo** (1080, ou 720p, expérimental : lu en partie sur un seul lecteur, à 50 images par seconde seulement ; le
    choisir convertit les menus et déplace la cadence, comme sur l'ordinateur), la cadence (la liste est
    celle du format), la taille et la couleur des sous-titres, le **Débit AC-3** (le débit du son converti
    en AC-3 : [Fabriquer le disque](09-making-the-disc.md#encodage)), **Normaliser le volume** (depuis la
    1.3.0 : tout son encodé est amené à -23 LUFS, décoché par défaut, avec une note sous les réglages qui
    dit ce qu'il fait), **Au démarrage du disque**, les couleurs du projet, et **Vérifier**, qui liste les
    problèmes.
* **Annuler** et **Rétablir**, **Enregistrer** et **Enregistrer sous…**.

Quand vous compilez un projet sur le téléphone, il est compilé avec les réglages qu'il contient, y compris
**Normaliser le volume** : le téléphone mesure alors chaque son avec son propre ffmpeg, et une piste AC-3
qui serait copiée est encodée à nouveau, ce que **Son sur le disque** dit. Le niveau a été vérifié par une
mesure logicielle sur un ordinateur (voir [Fabriquer le disque](09-making-the-disc.md#encodage)) ; **la
mesure n'a pas encore été essayée sur un téléphone**, et la compilation est plus longue avec elle.

Un projet enregistré sur le téléphone garde les chemins qu'utilise l'ordinateur. Si une vidéo ou une
image du projet n'est pas sur le téléphone, l'application liste les **Fichiers introuvables** : copiez-les
sur le téléphone, puis **Les retrouver sur ce téléphone** ; ils sont retrouvés par leur nom.

Ce que le téléphone ne fait pas : sélectionner plusieurs éléments à la fois, copier et coller d'un menu à
l'autre, la simulation, vos propres modèles, et la gravure. Une forme tournée d'un autre angle qu'un quart
de tour est dessinée tournée, mais le cadre autour d'elle, celui que vous faites glisser et que vous
redimensionnez, est celui de sa boîte avant qu'elle tourne.

## Le disque d'essai

**Compiler un disque d’essai** fabrique un film de 4 secondes avec des sous-titres et un menu, le compile
et le vérifie : un moyen rapide de vérifier que BDStyler fonctionne sur votre téléphone.

## Licences

L'écran **Licences** montre la licence de chaque composant que contient l'application, ffmpeg compris.

Suite : [Glossaire et questions](13-glossary-and-faq.md).
