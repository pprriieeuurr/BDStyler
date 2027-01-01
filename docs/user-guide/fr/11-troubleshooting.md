# 11. Quand quelque chose ne va pas

Cherchez votre problème ci-dessous. S'il n'y est pas, ou si la solution n'aide pas, voyez
[Obtenir de l'aide](#obtenir-de-laide) à la fin.

## Installer et lancer

### Windows refuse de lancer BDStyler

* « Windows a protégé votre ordinateur » : cliquez sur **Informations complémentaires**, puis sur
  **Exécuter quand même** (voir [Installer BDStyler](02-installing.md#windows)).
* Le Contrôle intelligent des applications refuse les programmes non signés sans exception : BDStyler ne
  peut alors fonctionner que depuis son code source.

### macOS dit « Apple n'a pas pu confirmer… »

Ouvrez **Réglages Système › Confidentialité et sécurité** et cliquez sur **Ouvrir quand même** à côté du
message qui concerne BDStyler, une fois.

### ffmpeg est introuvable, ou n'a pas libx264

Les vidéos affichent **? non analysé** (un point gris dans le volet de gauche) et la boîte **Compiler le
disque** dit que ffmpeg est introuvable. Installez ffmpeg, puis indiquez son dossier dans **Fichier ›
Préférences** et cliquez sur **Vérifier** : les deux lignes doivent commencer par ✓, et celle de ffmpeg doit
dire **avec libx264**. Voir [Installer ffmpeg](02-installing.md#installer-ffmpeg). Ensuite, sélectionnez
chaque titre et cliquez sur **Analyser à nouveau** dans l'onglet **Titre**.

Avant la version 2.1.3 (et, sur les lignes précédentes, avant les versions 2.0.5, 1.6.6, 1.5.7 et 1.4.11),
BDStyler ne peut pas se servir du ffmpeg de la plupart des systèmes Linux récents,
même installé (**✗ ffmpeg : a échoué**, avec le code 1 ou 127).

### L'interface n'est pas dans la bonne langue

**Fichier › Préférences › Langue de l'interface**, puis relancez BDStyler.

### Un volet a disparu

Cliquez sur **Affichage**, en bas de la fenêtre, et cochez **Volet des menus et des titres**, **Volet des
calques** ou **Volet des propriétés**.

## Vidéos et projets

### Une vidéo n'est pas analysée

Le titre affiche **? non analysé** (un point gris) : ffprobe n'a pas pu lire le fichier, ou bien ffmpeg est
introuvable ou ne démarre pas. La barre d'état a dit pourquoi quand la vidéo a été ajoutée. Si aucune de vos
vidéos n'est analysée, la cause est le plus souvent ffmpeg : voir [plus
haut](#ffmpeg-est-introuvable-ou-na-pas-libx264). Si les autres vidéos sont bien analysées, vérifiez que ce
fichier s'ouvre dans un lecteur vidéo comme VLC. Si oui, réenregistrez-le avec un convertisseur vidéo (du
MP4 avec une vidéo H.264 est le plus sûr), puis choisissez le fichier converti avec **Remplacer la vidéo…**
(dans l'onglet **Titre**, ou d'un clic droit sur le titre). Si non, le fichier est abîmé.

### Une vidéo n'a pas de piste vidéo

Le titre affiche **✗ aucune piste vidéo** (un point rouge) : le fichier ne contient que du son, ou aucune
image que BDStyler puisse utiliser. Choisissez un autre fichier avec **Remplacer la vidéo…**.

### Une vidéo est marquée ↻ (à convertir)

C'est normal (un point ambre dans le volet de gauche) : la vidéo sera convertie au format Blu-ray à la
fabrication du disque. Rien à faire.

### Des fichiers manquent à l'ouverture d'un projet

Un projet retient où sont ses vidéos, ses images, ses sous-titres et ses musiques. Si vous les avez
déplacés ou renommés, ou ouvert le projet sur un autre ordinateur, BDStyler liste les **Fichiers
introuvables** et propose **Chercher dans un dossier…** : choisissez le dossier où ils sont maintenant,
et BDStyler les retrouve par leur nom. Gardez vos fichiers dans le dossier du projet (ou dans des
dossiers à l'intérieur) pour tout déplacer ensemble.

### Les mouvements sont saccadés sur le disque

Une vidéo filmée à 25, 30, 50 ou 60 images par seconde est convertie à la cadence du disque (23,976 sauf
si vous en avez choisi une autre), ce qui répète ou saute des images. Les vérifications de la boîte
**Compiler le disque** le disent pour chaque titre, avec le nombre d'images perdues. Sur un disque à
23,976, une vidéo à 25 images par seconde perd une image par seconde et une vidéo à 30 en perd six ; une
vidéo à 59,94 ou 60 sur un disque à 25 perd des images de façon irrégulière, ce qui se voit comme une
saccade dans un panoramique. Une vidéo à 24 sur un disque à 23,976, ou à 30 sur un disque à 29,97, perd
une image toutes les 40 secondes environ, ce que personne ne voit. Si la plupart de vos vidéos sont à 25
ou 30 images par seconde, ouvrez cette boîte et choisissez **Cadence** 25 ou 29,97 (la boîte propose la
cadence qui convient à vos vidéos) : elles sont alors lues comme elles ont été filmées. Voir
[Fabriquer le disque](09-making-the-disc.md#encodage) et
[Vidéos et titres](05-videos-and-titles.md#bon-à-savoir).

## Fabriquer le disque

### Le bouton Compiler reste grisé

Une ligne marquée ✗ dans les **Vérifications** bloque le disque : lisez-la et corrigez ce qu'elle dit.
Les plus fréquentes sont listées dans [Fabriquer le disque](09-making-the-disc.md#les-vérifications).

### Le disque est trop grand

Les vérifications, ou la fin de la compilation, disent que le disque prend plus que ce que contient le
disque choisi.

* Choisissez **BD-50** dans **Disque**, si vous avez des disques de 50 Go (pour un disque sur DVD,
  **DVD-9 AVCHD**, si vous avez des DVD+R DL).
* Ou choisissez **Vidéo : Ajustée au disque** : la qualité s'adapte pour remplir le disque, sans plus.
* Ou retirez un titre, ou répartissez les titres sur deux disques (deux projets).
* Les menus qui ont une musique ou une [vidéo derrière eux](06-menus.md#une-vidéo-derrière-un-menu) prennent aussi
  de la place : choisissez une [**Durée du menu**](06-menus.md#la-durée-dun-menu) plus courte, ou un fond fixe au
  lieu d'une vidéo.

### Il n'y a pas assez de place libre

Le dossier du disque et l'image ISO prennent chacun la taille du disque, plus de la place pendant que
BDStyler travaille. Libérez de la place sur votre disque dur, ou choisissez un **Dossier du disque** et
une **Image ISO** sur un autre disque.

### La compilation a échoué

Le journal de la boîte dit ce qui a échoué. Les causes habituelles : le disque dur est plein, un fichier
vidéo a été déplacé ou se trouve sur un disque qui a été débranché, ou ffmpeg s'est arrêté sur un fichier
abîmé. Corrigez la cause et compilez de nouveau. Sinon, gardez le journal et
[demandez de l'aide](#obtenir-de-laide).

## Graver

### Le graveur est introuvable

* Vérifiez qu'il est branché et allumé (certains graveurs USB ont besoin de leur alimentation), puis
  cliquez sur **Actualiser**.
* Fermez les autres programmes qui pourraient s'en servir (un lecteur, un autre logiciel de gravure).
* Sous Windows, vérifiez que le graveur apparaît dans l'Explorateur de fichiers.

### Le graveur refuse le disque

La ligne **Disque** de la boîte **Graver le disque** dit pourquoi :

* **Le disque du graveur est déjà gravé : il faut un disque vierge ou réinscriptible.**, ou **Le BD-R du
  graveur a déjà été gravé : il faut un disque vierge ou réinscriptible.** (la sorte de disque peut être une
  autre) : mettez un disque vierge, ou un disque réinscriptible (BD-RE, DVD±RW), que BDStyler efface après
  vous l'avoir demandé.
* **Le disque du graveur est un DVD-R DL, que BDStyler ne grave pas : prenez un DVD+R DL.**
* **Le disque du graveur est un CD-R : BDStyler grave les BD-R, les BD-RE, les DVD±R et les DVD±RW.** (ou une
  autre sorte de disque) : mettez l'un de ceux-là.
* **Le disque du graveur n'est ni un BD ni un DVD enregistrable.**
* **Ce graveur ne grave pas les disques Blu-ray : il lui faut un DVD vierge ou réinscriptible.** Un graveur
  de DVD ne grave qu'un [disque sur DVD](09-making-the-disc.md#disques-avchd-sur-dvd-expérimental). Prenez un
  graveur Blu-ray pour un disque Blu-ray.
* **Ce lecteur ne grave ni les disques Blu-ray ni les DVD.** Prenez un autre lecteur.
* **L'image (…) ne tient pas sur le disque (…).** Mettez un disque plus grand (l'image d'un DVD-9 demande un
  DVD+R DL), ou faites-en une plus petite.

### La gravure a échoué

* Essayez un autre disque, idéalement d'une autre marque. Notez le message du journal.
* Gardez la vitesse **Automatique** (2× au plus sur un Blu-ray, 4× sur un DVD).
* Branchez le graveur directement sur l'ordinateur, avec son alimentation.
* Un disque qui ne s'écrit qu'une fois (BD-R, DVD±R) et dont l'écriture avait commencé est perdu ; un disque
  réinscriptible (BD-RE, DVD±RW) peut être regravé. Le message dit ce qu'il en est : **Le disque peut être
  gravé à nouveau.**, **Le disque est inutilisable.** ou **Le disque n'a pas été touché.** ; sur un DVD-R,
  **La piste était réservée : le disque est peut-être inutilisable.** est possible aussi.
* Essayez **Outil du système…**, ou un autre logiciel de gravure, avec la même image ISO : s'il échoue
  aussi, la cause est le disque ou le graveur.

### « Le disque est gravé, mais … il n'a pas été vérifié »

Le graveur n'a pas relu le disque après la gravure. Sortez le disque, remettez-le, et cliquez sur
**Vérifier un disque** dans la boîte **Graver le disque** (avec l'image ISO qui a été gravée) : cela dit
si le disque est bon ([Vérifier un disque](10-burning.md#vérifier-un-disque)).

### « Le disque du graveur n'a pas été changé »

Quand il grave plusieurs copies, BDStyler attend un disque qui n'est pas celui qu'il vient de graver
([Comment BDStyler sait que vous avez changé le disque](10-burning.md#comment-bdstyler-sait-que-vous-avez-changé-le-disque)).
Ouvrez le tiroir, sortez le disque gravé, mettez le suivant, et refermez le tiroir.

## Lire le disque

### Le lecteur ne lit pas du tout le disque

* Vérifiez le disque : **Fichier › Diagnostiquer un disque**, en choisissant le lecteur du graveur avec
  **Dossier…**.
* Essayez le disque dans un autre lecteur, ou dans un ordinateur.
* Certains lecteurs ne lisent pas les BD-R « LTH », ou les BD-RE : essayez un BD-R ordinaire.
* Un [disque sur DVD](09-making-the-disc.md#disques-avchd-sur-dvd-expérimental) demande un lecteur Blu-ray qui
  lit les disques AVCHD ; un lecteur de DVD ne peut pas le lire, et aucun lecteur n'a encore été essayé avec
  un tel disque. L'image d'un disque Blu-ray gravée sur un DVD n'est pas un disque AVCHD : compilez un projet
  dont le disque est un DVD-5 ou un DVD-9.
* Nettoyez le disque, et vérifiez que le lecteur est à jour (son fabricant propose des mises à jour).

### Le menu apparaît sans boutons

Les disques faits par BDStyler avant la version 0.11.0 ne dessinaient pas de boutons sur certains
lecteurs : compilez de nouveau le projet avec une version actuelle. Si un disque fait par BDStyler 1.0 ou
une version plus récente fait cela, merci de le signaler.

### Ce n'est pas la bonne langue ou les bons sous-titres

Un bouton de menu choisit une piste par son **numéro**, sauf s'il est réglé pour la choisir [par la
langue](07-buttons.md#choisir-par-la-langue). Avec un numéro, vérifiez dans l'onglet **Titre** de chaque titre
que les pistes sont partout dans le même ordre ([en savoir plus](07-buttons.md#la-langue-choisie-est-retenue)).
Avec une langue, chaque titre joue sa première piste dans cette langue : vérifiez la langue et l'ordre de ses
pistes.

### La touche Pop-up ne fait rien

Les menus pop-up sont expérimentaux. Ce qu'il faut vérifier est dans les
[questions](13-glossary-and-faq.md#la-touche-pop-up-ne-fait-rien-sur-mon-lecteur).

### L'écran devient noir quand la musique d'un menu repart

La musique des menus est expérimentale (voir [Les menus](06-menus.md#la-musique)). Retirez la musique du
menu si votre lecteur fait cela, et signalez-le. Un menu avec une musique, ou avec une vidéo derrière lui,
repart quand son clip se termine : une [**Durée du menu**](06-menus.md#la-durée-dun-menu) plus longue, comme
**Automatique (≥ 5 min)**, fait que cela arrive moins souvent.

## Quand BDStyler s'arrête

### BDStyler s'est fermé brusquement, ou l'ordinateur s'est arrêté

Relancez BDStyler. Si un projet avait des modifications non enregistrées, BDStyler propose la copie qu'il
avait mise de côté (**Récupération de projets**) :

* **Récupérer** rouvre le projet tel qu'il était, marqué comme modifié, sans toucher à son fichier :
  enregistrez-le pour le garder.
* **Supprimer la copie** y renonce.
* **Plus tard** redemande au lancement suivant.

### « Erreur inattendue »

Une boîte vous dit que quelque chose s'est mal passé à l'intérieur de BDStyler. Vous pouvez en général
continuer à travailler ; enregistrez votre projet sous un nouveau nom par prudence. **Copier les
détails** met les détails techniques dans le presse-papiers, pour un signalement ; **Signaler le
problème…** ouvre la page où l'on signale les problèmes ; **Ouvrir le dossier du journal** montre le
journal.

## Obtenir de l'aide

**Fichier › Aide** affiche la version de BDStyler et rassemble :

* **Documentation en ligne** (**F1**, ou **Cmd+?** sur un Mac) : ce guide sur le
  [site web de BDStyler](https://pprriieeuurr.github.io/BDStyler/fr/docs/), avec une recherche, dans la langue
  de l'interface. Jusqu'à la version 2.1.1, c'est la page de BDStyler sur GitHub qui s'ouvre ; elle mène
  aussi à ce guide.
* **Dernière version en ligne** : la page de la version la plus récente. Comparez-la avec votre version :
  votre problème est peut-être déjà corrigé.
* **Signaler un problème…** : la page où l'on signale les problèmes, avec un formulaire à remplir. Il faut
  un compte GitHub (gratuit).
* **Ouvrir le dossier du journal** : le dossier du journal, `bdstyler.log` (ce qu'a fait BDStyler : les
  projets ouverts et enregistrés, les étapes de chaque compilation, chaque erreur inattendue) et
  `crash.log` (ce qui a pu être dit quand BDStyler s'est arrêté pour de bon).

Un signalement utile dit :

1. ce que vous avez fait, ce que vous attendiez, et ce qui s'est passé à la place ;
2. la version de BDStyler (**Fichier › Aide**) et votre système ;
3. pour un disque qu'un lecteur refuse : la marque et le modèle du lecteur, et ce que dit
   **Fichier › Diagnostiquer un disque** du disque ;
4. le journal, s'il aide.

Les signalements s'écrivent en anglais, mais un signalement en français vaut mieux que pas de
signalement.

> [!NOTE]
> Le journal reste sur votre ordinateur : BDStyler n'envoie jamais rien. Il contient les noms de vos
> fichiers et de vos dossiers : relisez-le avant de le joindre à un signalement.

Suite : [BDStyler sur Android](12-android.md).
