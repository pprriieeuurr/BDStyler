# 3. Votre premier disque, pas à pas

Ce chapitre fabrique un disque complet d'une traite : un film avec un menu principal et un menu de six
chapitres, à partir du modèle **Film**. Comptez quelques minutes de travail, puis le temps dont BDStyler
a besoin pour convertir la vidéo (à peu près la durée de la vidéo, souvent plus) et pour graver le disque
(quelques minutes pour un petit disque, une heure ou plus pour un disque plein). Les chapitres suivants
détaillent chaque étape.

## Avant de commencer

* [Installez BDStyler et ffmpeg](02-installing.md), et vérifiez ffmpeg dans **Fichier › Préférences**.
* Mettez votre vidéo dans un dossier à elle, par exemple `Documents\Notre film\film.mp4`. Le projet y
  sera enregistré aussi : un projet rangé à côté de ses vidéos peut être déplacé ou copié avec elles, sur
  un autre disque ou un autre ordinateur.

## 1. Partir d'un modèle

Lancez BDStyler. Sa [vue Fichier](04-the-window.md#la-vue-fichier) s'ouvre sur la page **Accueil**, qui
montre les premiers modèles et vos projets récents.

![La page Nouveau de la vue Fichier : le projet vide et les quinze modèles, dont l'un est sélectionné avec ses trois coloris](../../images/fr/start-page.webp)

* Cliquez sur **Film** dans la page **Accueil** : le projet est créé tout de suite, dans les couleurs
  habituelles du modèle.
* Ou cliquez sur **Tous les modèles** pour ouvrir la page **Nouveau** : elle montre chaque modèle avec ce
  qu'il contient, et ses **coloris** (trois par modèle). Choisissez-en un, puis cliquez sur **Créer le
  projet**.

La fenêtre montre maintenant le projet. À gauche, le **volet des menus et des titres** montre les deux
menus du modèle (**Menu principal** et **Chapitres**) en petites images et, en dessous, son titre,
**Film**, qui n'a pas encore de vidéo : il indique **(à choisir)** et c'est un **emplacement**, qui en
attend une. Au milieu, le menu principal est ouvert dans l'éditeur.

## 2. Ajouter votre vidéo

Au choix :

* cliquez sur **Ajouter vidéos** dans la barre d'outils, puis choisissez votre fichier ;
* faites glisser le fichier vidéo depuis votre gestionnaire de fichiers et déposez-le sur la fenêtre ;
* double-cliquez sur l'emplacement **Film** dans le volet de gauche, puis choisissez le fichier.

BDStyler **analyse** la vidéo aussitôt : sa durée, son image, ses bandes-son, ses sous-titres et ses
chapitres. Le titre affiche ensuite un point de couleur dans le volet de gauche, et le résultat en mots
dans l'onglet **Titre**, à droite :

| Point | En mots | Signification |
|---|---|---|
| gris | ○ **vidéo à choisir** | un emplacement qui attend encore sa vidéo (ambre pour le prochain à remplir) |
| vert | ✓ **conforme** | la vidéo peut aller telle quelle sur le disque |
| ambre | ↻ **à convertir** | la vidéo sera convertie au format Blu-ray à la fabrication du disque (le cas courant : rien à faire) |
| ambre | ⚠ **copie forcée** | la vidéo est copiée bien qu'elle échoue aux vérifications d'une copie, parce que vous avez coché **Forcer la copie** (voir [Vidéos et titres](05-videos-and-titles.md#lecture)) |
| rouge | ✗ **aucune piste vidéo** | le fichier ne contient aucune image utilisable par BDStyler : voir [Quand quelque chose ne va pas](11-troubleshooting.md#une-vidéo-na-pas-de-piste-vidéo) |
| rouge | ✗ **copie forcée impossible** | le disque ne peut pas prendre cette vidéo telle quelle, la compilation s'arrêterait (voir [Vidéos et titres](05-videos-and-titles.md#lecture)) |
| gris | ? **non analysé** | ffprobe n'a pas pu lire le fichier, ou ffmpeg est introuvable : voir [Quand quelque chose ne va pas](11-troubleshooting.md#une-vidéo-nest-pas-analysée) |

Le menu **Chapitres** du modèle a six boutons de chapitres. Si votre vidéo n'a pas de chapitres à elle,
BDStyler en crée six, répartis régulièrement sur sa durée, pour que chaque bouton mène quelque part. Vous
les placerez mieux à l'étape 5.

## 3. Enregistrer le projet

Appuyez sur **Ctrl+S** (ou cliquez sur l'icône de disquette en haut de la fenêtre). Choisissez le dossier
de votre vidéo et un nom, comme `Notre film.bdstyler`. Désormais, **Ctrl+S** enregistre en une touche.
Sous le nom du projet, en haut, **Enregistré** ou **Modifications non enregistrées** indique si tout est
enregistré.

> [!TIP]
> Si BDStyler ou l'ordinateur s'arrête avant que vous ayez enregistré, BDStyler vous rend votre travail au
> lancement suivant : il garde une copie des modifications non enregistrées chaque minute.

## 4. Écrire vos propres textes

Le menu principal affiche **TITRE DU FILM** et **Sous-titre, année ou réalisateur**.

1. Double-cliquez sur **TITRE DU FILM** : à droite, l'onglet **Propriétés** montre le texte, son curseur
   dans le champ **Contenu**. Tapez le titre de votre film.
2. Faites de même avec la ligne en dessous, ou supprimez-la : cliquez dessus une fois, puis appuyez sur
   **Suppr**.
3. Pour déplacer un élément, faites-le glisser à la souris ; pour le redimensionner, faites glisser l'un
   des petits carrés qui l'entourent.

Tout peut être annulé : **Ctrl+Z** annule, **Ctrl+Y** rétablit (**Ctrl+Maj+Z** sous Linux et sur un Mac), autant de pas
en arrière que vous voulez.

Si vous le souhaitez, donnez au menu une photo pour fond : cliquez sur la ligne **Fond** en bas des
[calques](06-menus.md#les-calques), choisissez **Image fixe** comme **Type**, puis prenez une image (JPEG
ou PNG) avec le bouton **…**. Elle remplit le menu ; [Les menus](06-menus.md#le-fond) expliquent les
autres choix.

## 5. Placer les chapitres

Cliquez sur le titre **Film** dans le volet de gauche : le volet de droite montre l'onglet **Titre**.

![L'onglet Titre d'une vidéo : ce qui la suit, ses chapitres, et ses pistes audio et de sous-titres avec ce que chacune devient sur le disque](../../images/fr/title-panel.webp)

Sous **Chapitres**, chaque ligne est un chapitre avec son instant de début (heures, minutes, secondes et
millisecondes, comme `00:12:30.000`). Cliquez sur un instant pour le changer. Les six boutons du menu
**Chapitres** mènent aux chapitres 1 à 6, dans l'ordre.

Les noms des boutons ne viennent pas des chapitres : ouvrez le menu **Chapitres** (cliquez dessus dans le
volet de gauche), double-cliquez sur un bouton et tapez son nouveau libellé, comme « Le mariage » au lieu
de « Chapitre 2 ».

## 6. Essayer le disque

Appuyez sur **F5** (ou cliquez sur **Simulation** en haut de la fenêtre) : l'éditeur se comporte
maintenant comme un lecteur. Le clavier est la télécommande :

| Touche | Touche de la télécommande |
|---|---|
| ↑ ↓ ← → | les flèches : passer d'un bouton à l'autre |
| Entrée | OK : valider le bouton en surbrillance |
| Début (↖) | Top Menu : revenir au menu principal |
| Pg Suiv / Pg Préc | chapitre suivant / précédent, pendant un titre |
| Fin | sauter à la fin du titre |

La vidéo elle-même n'est pas montrée : l'éditeur indique quel titre et quel chapitre seraient en lecture,
et la barre d'état dit ce que chaque touche a fait. Vérifiez que **Lecture** lance le film, que
**Chapitres** affiche le menu des chapitres, que chaque bouton de chapitre lance le bon chapitre, et que
**Retour** revient. Appuyez de nouveau sur **F5** pour revenir à l'édition. [Essayer le
disque](08-trying-the-disc.md) en dit plus.

## 7. Fabriquer le disque

Cliquez sur **Compiler** dans la barre d'outils (ou appuyez sur **Ctrl+Maj+B**). La boîte **Compiler le
disque** s'ouvre :

![La boîte Compiler le disque une fois le disque écrit : les vérifications, le journal, et les boutons qui ouvrent le dossier, diagnostiquent ou gravent le disque](../../images/fr/compile-dialog.webp)

* **Dossier du disque** et **Image ISO** : BDStyler les propose à côté du projet. Laissez **Créer aussi une
  image ISO (UDF 2.50, relue et vérifiée)** coché : c'est l'image qui se grave.
* **Disque** : **BD-25** pour un disque de 25 Go, le plus courant ; **BD-50** pour 50 Go. Gardez **BD-25** ici.
  (Depuis la 2.6.0, la liste a aussi **DVD-5 AVCHD** et **DVD-9 AVCHD**, pour faire le disque sur un DVD, à
  titre d'expérience : [les disques AVCHD sur DVD](09-making-the-disc.md#disques-avchd-sur-dvd-expérimental).)
* **Vidéo** : gardez **Qualité standard (CRF 19)**.
* **Vérifications** : lisez cette liste. Une ligne marquée ✗, en rouge, bloque le disque et dit pourquoi ;
  ⚠ est un avertissement à lire, ✓ une bonne nouvelle. [Fabriquer le disque](09-making-the-disc.md#les-vérifications)
  explique chaque cas. Avec ce modèle, deux lignes ⚠ disent que les menus pop-up et les images des vidéos
  dans les boutons sont expérimentaux : c'est attendu, il n'y a rien à corriger.

Cliquez sur **Compiler**. La barre montre l'avancement, l'étape en cours, le temps écoulé et le temps
restant. Vous pouvez continuer à utiliser votre ordinateur pendant ce temps. **Annuler la compilation**
arrête tout et supprime ce qui a été écrit.

Quand la boîte indique **Terminé.**, le disque existe sur votre disque dur, et trois boutons apparaissent :

* **Diagnostiquer le disque** relit le disque avec des vérifications indépendantes de la façon dont il a
  été écrit. Servez-vous-en : cela prend une minute et attrape les problèmes avant la gravure. Cette
  boîte se ferme alors.
* **Ouvrir le dossier** montre le dossier du disque.
* **Graver le disque…** ouvre la boîte de gravure avec l'image ISO.

## 8. Graver

1. Mettez un **BD-R** vierge ou un **BD-RE** dans le graveur (voir [quel disque acheter](10-burning.md#quel-disque-acheter)).
2. Cliquez sur **Graver le disque…**. Après un diagnostic, passez plutôt par **Fichier › Graver une image
   ISO** et choisissez l'image ISO que vous venez de faire. La boîte trouve toute seule le graveur et le
   disque ; si elle ne montre rien, attendez quelques secondes ou cliquez sur **Actualiser**.
3. Gardez **Vitesse : Automatique**, **Copies : 1**, **Vérifier le disque après la gravure** et
   **Éjecter le disque à la fin**.
4. Cliquez sur **Graver**.

![La boîte Graver le disque pendant l'écriture : le graveur et son BD-R vierge, la vitesse, la vérification et l'éjection, l'avancement et le journal](../../images/fr/burn-dialog.webp)

Le premier mégaoctet peut prendre une demi-minute, le temps que le graveur règle son laser. BDStyler
écrit ensuite le disque, le ferme, le relit en entier pour le comparer à l'image, et l'éjecte. **Ne
débranchez pas le graveur et ne laissez pas l'ordinateur se mettre en veille** pendant la gravure : un
BD-R dont l'écriture a été interrompue est perdu.

Plus tard, pour graver le même disque pour des amis, réglez **Copies** sur le nombre de disques voulus
([Graver plusieurs copies](10-burning.md#graver-plusieurs-copies)) ; pour regarder de nouveau un disque
gravé auparavant, cliquez sur **Vérifier un disque** ([Vérifier un disque](10-burning.md#vérifier-un-disque)).

## 9. Le regarder

Mettez le disque dans votre lecteur Blu-ray. Le menu principal doit apparaître tout seul. Essayez chaque
bouton, les chapitres, et la touche **Top Menu** pendant le film.

Quelque chose ne marche pas comme prévu ? [Quand quelque chose ne va pas](11-troubleshooting.md) liste les
causes habituelles, et un retour aide beaucoup BDStyler : deux lecteurs seulement ont lu ses disques jusqu'ici.

Suite : [La fenêtre](04-the-window.md), pour faire le tour de tout ce que l'interface propose.
