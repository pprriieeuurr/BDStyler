# 8. Essayer le disque à l'écran

Avant de passer une heure à convertir des vidéos et d'y laisser un disque vierge, essayez le disque dans
BDStyler. La **simulation** fait marcher les menus comme le fera un lecteur : le bouton qu'il met d'abord
en surbrillance, où mène chaque flèche, ce que fait chaque bouton, ce qui suit la fin de chaque titre, et
ce que fait la touche **Top Menu**.

## Lancer et arrêter

Appuyez sur **F5**, ou cliquez sur **Simulation** en haut de la fenêtre.
L'éditeur cesse d'éditer : le menu affiché devient un écran de téléviseur, son bouton par défaut en
surbrillance. Appuyez sur **Début** pour partir du menu principal, comme le fait la touche **Top Menu**.
Si l'éditeur montre le [menu pop-up d'un titre](06-menus.md#le-menu-pop-up-dun-titre), ce titre est lu depuis
son début, son menu ouvert. Appuyez de nouveau sur **F5**, ou cliquez sur **Édition**, pour revenir à
l'édition.

## Les touches

| Touche | Touche de la télécommande | Effet |
|---|---|---|
| ↑ ↓ ← → | flèches | déplace la surbrillance d'un bouton à l'autre, comme le dit la navigation |
| **Entrée**, **Espace** | OK | valide le bouton en surbrillance : son allure **Activé** clignote, puis ses actions ont lieu |
| **Début** (↖) | Top Menu | revient au menu principal, de n'importe où |
| **Pg Suiv** | Suivant | chapitre suivant du titre en lecture |
| **Pg Préc** | Précédent | chapitre précédent du titre en lecture |
| **Fin** | | dans un menu qui a [quelque chose à faire à sa fin](06-menus.md#ce-qui-suit-un-menu), le fait ; pendant un titre, saute à sa fin, pour voir ce qui le suit (dans une [suite de titres](07-buttons.md#lire-des-titres-à-la-suite), le suivant) |
| **P** | Pop-up | ouvre le menu pop-up du titre en lecture, par-dessus lui, ou le referme |

![La simulation : le premier titre lancé depuis le menu et arrêté à son deuxième chapitre, avec ses chapitres, les pistes choisies et les touches de la télécommande](../../images/fr/simulation.webp)

## Ce que vous voyez

* **Dans un menu** : le menu tel qu'il sera gravé, avec le bouton en surbrillance dans son allure
  **Sélectionné**.
* **Pendant la lecture d'un titre** : son nom, le chapitre en cours, et les pistes audio et de sous-titres
  qu'utiliserait le lecteur, au-dessus d'une barre de ses chapitres. Dans une suite de titres, la ligne du
  chapitre dit aussi lequel est en lecture (« à la suite : titre 2 sur 6 »). La vidéo elle-même n'est pas
  montrée (ni les photos d'un diaporama), et le temps ne s'écoule pas : servez-vous de **Pg Suiv**,
  **Pg Préc** et **Fin** pour avancer dans le titre.
* **Quand son menu pop-up est ouvert** : le menu, par-dessus ce même écran. Les flèches, **Entrée** et la
  souris agissent sur ses boutons, et chacun d'eux le referme. Pendant un titre qui n'a pas de menu pop-up,
  **P** ne fait rien, et la barre d'état le dit.
* **La barre d'état** dit ce qu'a fait chaque touche, par exemple où mène la fin d'un titre.

La simulation suit le disque tel que BDStyler l'écrira : la langue choisie par un bouton est gardée pour
les titres suivants, une suite de titres passe de l'un au suivant, **Reprendre la lecture** reprend la vidéo
quittée, la fin d'un titre mène là où le dit son réglage **À la fin**, et la touche **Top Menu** fonctionne
partout.

Si le projet ne peut pas encore devenir un disque (un emplacement sans vidéo, par exemple), la simulation
fait quand même marcher les menus, et la barre d'état dit ce qui bloque le reste.

## Ce qu'il faut vérifier

Un bon essai, avant chaque disque :

1. Chaque bouton de chaque menu s'atteint avec les flèches, dans un ordre qui paraît naturel.
2. Le bouton en surbrillance à l'ouverture de chaque menu est celui que vous attendez.
3. Chaque bouton fait ce que dit son libellé : le bon titre, le bon chapitre, la bonne langue.
4. La fin de chaque titre mène quelque part de sensé (en général, retour à un menu).
5. **Début** (Top Menu) ramène le menu principal depuis un titre et depuis chaque menu.
6. Les textes sont lisibles et restent dans les zones de sécurité (**Affichage › Zones de sécurité**, dans
   la barre d'état).
7. Pendant chaque titre qui a un menu pop-up, **P** l'ouvre, ses boutons font ce qu'ils disent, et l'un
   d'eux ramène au menu principal.

La simulation ne joue ni les vidéos (une [vidéo derrière un menu](06-menus.md#une-vidéo-derrière-un-menu)
montre sa première image), ni la musique des menus, ni les sous-titres, et elle ne peut pas dire comment se
comportera tel ou tel lecteur. Elle part du menu ouvert : elle ne joue donc pas non plus le titre qui démarre
le disque ([Vidéos et titres](05-videos-and-titles.md#lecture)). Regarder le disque gravé sur votre lecteur
reste l'essai final.

Suite : [Fabriquer le disque](09-making-the-disc.md).
