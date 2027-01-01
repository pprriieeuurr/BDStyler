# 9. Fabriquer le disque

**Compiler** transforme le projet en un vrai disque, sur votre disque dur : les vidéos sont converties au
format Blu-ray, les menus sont dessinés, les sous-titres aussi, et les fichiers du disque sont écrits,
puis réunis dans une image ISO prête à graver. Rien n'est encore gravé.

Ouvrez la boîte **Compiler le disque** avec **Compiler** dans la barre d'outils, **Fichier › Compiler le
disque** ou **Ctrl+Maj+B**. Enregistrez d'abord votre projet : BDStyler garde une copie de vos
modifications avant de compiler, mais un projet enregistré est plus sûr.

![La boîte Compiler le disque une fois le disque écrit : les vérifications, le journal, et les boutons qui ouvrent le dossier, diagnostiquent ou gravent le disque](../../images/fr/compile-dialog.webp)

## Sortie

* **Dossier du disque** : le dossier où le disque est écrit. Il doit être vide ou ne pas exister encore ;
  BDStyler propose un nom libre à côté du projet, ou dans le dossier que vous avez choisi pour vos disques.
  Il contiendra deux dossiers, `BDMV` et `CERTIFICATE` : le disque, exactement tel qu'il sera gravé.
  L'**étoile** à côté de **Parcourir…** retient le dossier qui contient celui-ci (un dossier vide que vous
  avez choisi est retenu lui-même, et le disque va dedans) : les disques suivants y seront proposés (un
  second clic revient à côté du projet). Ce dossier se choisit aussi dans **Fichier › Préférences**, sous
  **Disques compilés**.
* **Créer aussi une image ISO (UDF 2.50, relue et vérifiée)** : le disque réuni en un seul fichier `.iso`,
  celui qui se grave. Laissez la case cochée. Une fois l'image faite, BDStyler la relit pour la vérifier. C'est aussi ce qui
  permet de vérifier plus tard un disque gravé ([Vérifier un disque](10-burning.md#vérifier-un-disque)).
  BDStyler retient votre choix pour les disques suivants.
* **Image ISO** : où va l'image, proposée à côté du dossier du disque.
* **Graver le disque à la fin de la compilation** : cochez-la pour graver sans attendre, si un disque
  vierge est déjà dans le graveur (voir [Graver](10-burning.md)).

## Encodage

Ces réglages sont enregistrés avec le projet.

* **Disque** : **BD-25 (25 Go, une couche)**, **BD-50 (50 Go, deux couches)** ou, depuis la 2.6.0, **DVD-5
  AVCHD (4,7 Go, une couche)** ou **DVD-9 AVCHD (8,5 Go, deux couches)**, pour faire le disque sur un DVD
  (expérimental, voir [les disques AVCHD sur DVD](#disques-avchd-sur-dvd-expérimental)) : le disque vierge
  que vous graverez. BDStyler vérifie que le disque peut tout contenir.
* **Vidéo** : comment les vidéos sont converties.
  * **Qualité standard (CRF 19)** : une qualité constante, très bonne, avec les réglages Blu-ray de
    x264. La taille dépend des vidéos. Presque toujours le bon choix.
  * **Haute qualité (CRF 17)** : une image encore plus fidèle, et des fichiers plus gros.
  * **Ajustée au disque** : BDStyler calcule la qualité qui remplit le disque choisi, sans plus. Utile
    quand les vidéos sont longues : trois heures de vidéo sur un BD-25, par exemple. Les vérifications
    vous préviennent si la qualité devenait trop basse pour de la haute définition.
* **Format vidéo** : **1080 (1920 × 1080)**, le format des disques Blu-ray, ou **720p (1280 × 720),
  expérimental**. **Un lecteur a lu un disque 720p en partie, à 50 images par seconde seulement** (le disque a
  démarré et le film a été lu ; rien d'autre n'a été vérifié) : le 23,976 et le 59,94 ne sont **pas encore
  essayés sur un lecteur**, gardez donc le 1080 pour un disque dont vous dépendez. Sur un disque 720p, les films et les menus sont en 1280 × 720 et progressifs,
  à 23,976, 50 ou 59,94 images par seconde ; il n'y a pas de 1080i natif (le choix **Désentrelacement** du
  titre marche toujours), et une vidéo n'est copiée sans ré-encodage que si elle est déjà en 1280 × 720,
  progressive, à la cadence du disque (expérimental aussi). Choisir le format change trois choses **en une
  seule étape** pour **Ctrl+Z** (fermez d'abord la boîte) : le format, la cadence (vers la cadence de même
  rythme dans le nouveau format : 25 devient 50, 29,97 devient 59,94, 23,976 reste, et inversement) et
  **chaque menu**, converti à la taille du disque avec ses éléments. La barre d'état dit ce qui a été fait.
* **Cadence** : le nombre d'images par seconde de tout le disque. Sur un disque 1080, **23,976** (la cadence
  du cinéma), **25** ou **29,97** ; sur un disque 720p, **23,976**, **50** ou **59,94**. La liste suit le
  format vidéo. Choisissez la cadence de la plupart de vos vidéos : une vidéo à une autre cadence est
  convertie, ce qui répète ou saute des images, et les vérifications disent combien pour chaque titre (sur
  un disque 720p, une vidéo à 25 ou 29,97 passe à 50 ou 59,94, chaque image deux fois). Une exception : une
  vidéo 1080p à 50 ou 59,94 dont vous forcez la copie sur un Blu-ray ([Vidéos et titres](05-videos-and-titles.md#lecture))
  n'est pas convertie. Sous la liste,
  BDStyler nomme la cadence qui convient à vos vidéos quand ce n'est pas celle qui est choisie (une vidéo
  à 50 ou 60 images par seconde compte comme une vidéo à 25 ou 30), avec un bouton pour l'employer.
  BDStyler ne change jamais la cadence tout seul, sauf quand vous changez le format vidéo du disque : il
  prend alors la cadence de même rythme. Un disque à 25 ou 29,97 est écrit en 1080i, **lu en partie sur un seul
  lecteur** (le disque a démarré et le film a été lu ; rien d'autre n'a été vérifié) ; gardez 23,976 pour un disque dont vous dépendez, sauf si vos vidéos sont à 25 ou 30.
  Le choix est une étape pour **Ctrl+Z** (fermez d'abord la boîte). Un projet qui contient une cadence que
  BDStyler ne peut pas écrire dans son format (24, par exemple, ou 25 sur un disque 720p) la montre comme
  **non prise en charge** et ne peut pas être compilé tant que vous n'avez pas choisi une cadence de la
  liste. Voir aussi
  [la cadence du disque](../../advanced-guide/02-video-and-audio.md#the-frame-rate-of-the-disc) et
  [les disques 720p](../../advanced-guide/02-video-and-audio.md#720p-discs-experimental) (en anglais).
* **Sous-titres** : l'aspect de tous les sous-titres dessinés à partir de texte, à droite de la boîte, avec
  un aperçu d'un exemple de deux lignes qui suit chaque choix : la **Taille** (**Petits**, **Normaux**,
  **Grands**), la **Couleur** (**Blancs**, **Jaunes**), le **Contour** (**Fin**, **Normal**, **Épais** :
  l'épaisseur du trait noir autour des lettres) et la **Marge** (**Réduite**, **Normale**, **Grande** : la
  distance au bord inférieur de l'image, et au bord supérieur pour un sous-titre placé en haut ; le pointillé
  de l'aperçu est la zone sûre des titres, que les sous-titres ne quittent pas avec la police habituelle :
  avec une police à vous, prenez une marge plus grande si ses accents ou ses lettres descendantes en
  sortent), et une case à cocher, **Fond derrière le texte (expérimental)** : un fond noir, opaque à 60 %,
  derrière chaque ligne, qui se voit dans l'aperçu (le texte monte de la largeur du fond, qui reste ainsi
  à la marge choisie, et les lignes sont plus étroites de deux fois cette largeur, si bien qu'un long
  sous-titre peut prendre une ligne de plus). La liste **Police** offre les polices installées sur votre
  ordinateur, après **Police par défaut** (la police sans empattement habituelle, celle de tous les disques
  précédents). Une police que votre ordinateur n'a pas, parce que le projet a été fait sur un autre, reste
  choisie dans la liste comme **(absente)**, et les vérifications disent que les sous-titres seront dessinés
  avec la police habituelle ; choisissez-en une autre, ou ouvrez le projet sur un ordinateur qui l'a (le
  projet garde le nom). Chaque choix est une étape pour **Ctrl+Z**. Les sous-titres copiés d'une vidéo
  Blu-ray, et les sous-titres en images convertis d'un DVD ou d'un enregistrement de télévision
  (expérimental, depuis la 1.5.0), gardent leur propre aspect. Le contour, la marge et la police n'ont pas
  encore été essayés sur un lecteur, et **le fond est expérimental** : ses images sont plus grandes et son
  noir est l'une des opacités partielles de la palette du flux, deux choses avec lesquelles aucun lecteur
  n'a été essayé (les vérifications le disent quand il est coché). Avec l'aspect habituel, **Normal** et
  sans fond, le disque est celui que toute version précédente faisait.
* **Débit AC-3** : la place que prend chaque son que BDStyler **convertit** en Dolby Digital (AC-3).
  **Automatique (192 / 448 kb/s)**, le choix par défaut, écrit ce que BDStyler a toujours écrit : 192 kb/s
  pour une piste stéréo et 448 kb/s pour une piste 5.1. Les autres entrées, de **192 kb/s** à **640 kb/s**
  (le maximum qu'un Blu-ray permet), fixent le débit de chaque piste convertie. Un débit plus élevé garde
  plus du son et prend plus de place à l'image ; un débit au-dessus de 448 kb/s ne gagne rien sur une
  piste stéréo. Seules les pistes converties le suivent, et le cœur AC-3 d'un TrueHD gardé (640 kb/s en 5.1 en
  automatique) : une piste AC-3 copiée telle quelle garde son propre débit, et la musique des menus reste à 192 kb/s. La jauge de taille suit le choix. C'est une
  étape pour **Ctrl+Z** (fermez d'abord la boîte). Pour garder le son d'origine d'une piste au lieu de le
  convertir, voir [le son d'une piste](05-videos-and-titles.md#le-son-dune-piste--converti-ou-loriginal)
  (expérimental).
* **Normaliser le volume (EBU R128, -23 LUFS)** (depuis la 1.3.0) : quand vous l'avez cochée, tout son que
  BDStyler **encode** est amené au même niveau, pour que passer d'un titre à un autre, ou d'un menu à son
  film, ne demande pas un coup de main au volume. BDStyler mesure d'abord chaque son, puis l'augmente ou le
  baisse d'une quantité fixe, jamais plus que ce qui évite à ses crêtes d'écrêter (une piste qui ne peut
  pas atteindre le niveau, ou qui ne peut pas être mesurée, le dit dans le journal de la compilation,
  parmi ses avertissements, une fois le son mesuré : les vérifications qui la précèdent ne peuvent pas le
  savoir). Elle est **décochée par défaut** : un disque fait sans elle est écrit exactement comme il l'a
  toujours été. Trois choses à savoir :
  * **Un son gardé tel quel n'est jamais touché** : une piste DTS, TrueHD ou LPCM gardée comme original, ou une
    piste Dolby Digital que vous avez choisi de garder, reste à son propre niveau, et les vérifications
    nomment chacune d'elles.
  * **Une piste Dolby Digital (AC-3) qui serait copiée est encodée à nouveau**, avec une petite perte de
    qualité, parce qu'une copie ne peut pas être réglée. Les vérifications nomment chaque piste, avec le
    débit auquel elle est encodée.
  * **La compilation est plus longue** : chaque son est relu une fois de plus pour être mesuré (environ
    25 secondes pour une heure de stéréo, 2,5 minutes pour deux heures de 5.1).

  Le niveau a été **vérifié par une mesure logicielle** (l'indicateur `ebur128` de ffmpeg, à environ 1 LU
  de la cible) et le résultat **n'a pas encore été essayé sur un lecteur** : faites d'abord un disque
  réinscriptible ou un dossier si vous en dépendez. La jauge de taille et les vérifications suivent le
  choix. C'est une étape pour **Ctrl+Z** (fermez d'abord la boîte). Voir aussi
  [le volume du disque](05-videos-and-titles.md#le-volume-du-disque).
* **Mode brouillon : encodage rapide, NON conforme (essais)** : convertit bien plus vite, mais pas selon
  les règles du Blu-ray. Utile pour vérifier rapidement un projet sur un ordinateur ; **ne gravez jamais
  un brouillon** : BDStyler ne le propose pas à la gravure.

Vous n'avez pas besoin d'ouvrir cette boîte pour voir ce que les réglages **Disque** et **Vidéo** font à
la taille, ni pour les changer : la **jauge de taille** de la barre d'outils montre, pendant que vous
éditez, la place maximale que le disque peut prendre, et son menu choisit le disque et la qualité de la
vidéo, dans les mêmes réglages du projet. Elle compte chaque vidéo à son débit le plus élevé : c'est donc
une borne supérieure, jamais une promesse, et elle passe à l'ambre au-delà de 90 % du disque
([La jauge de taille](04-the-window.md#la-jauge-de-taille)). Elle est grisée tant que cette boîte est
ouverte. La jauge compte aussi le son au débit qu'il aura sur le disque : choisissez un **Débit AC-3**
plus élevé, ou gardez le son d'origine d'une piste DTS (pas sur un DVD, où elle est convertie), et le nombre
monte. La place d'une piste DTS-HD Master Audio est estimée par le haut (voir
[le son d'une piste](05-videos-and-titles.md#le-son-dune-piste--converti-ou-loriginal)), si bien que la
jauge peut dire qu'un disque ne tient pas alors qu'il tiendrait.

## Disques AVCHD sur DVD (expérimental)

Depuis la 2.6.0, **Disque** peut être **DVD-5 AVCHD** ou **DVD-9 AVCHD** : le disque est alors un disque
**AVCHD**, en haute définition sur un DVD, avec les mêmes images et les mêmes menus qu'un Blu-ray.

> [!WARNING]
> **Aucun disque AVCHD fait par BDStyler n'a été essayé sur un lecteur.** Il faut un **lecteur Blu-ray qui
> lit les disques AVCHD** : un lecteur de DVD ne peut pas le lire. Les vérifications de la boîte **Compiler
> le disque** le disent, et le disque affiché en haut de la boîte est en ambre. Essayez un tel disque sur
> votre lecteur avant de compter dessus.

Les menus, les menus de chapitres, les menus pop-up et les sous-titres fonctionnent comme sur un Blu-ray, et
le disque peut aussi être en 720p. Les différences :

* **Débits** : la vidéo à 16 Mbit/s au plus, et le flux entier (vidéo, son et sous-titres) à 18 Mbit/s au
  plus. Une vidéo que vous avez demandé de copier sans ré-encoder n'est pas copiée mais convertie quand son
  débit moyen, ou le débit de crête qu'elle annonce, dépasse 16 Mbit/s, sauf si vous
  [forcez la copie](05-videos-and-titles.md#lecture). Une
  [vidéo derrière un menu](06-menus.md#une-vidéo-derrière-un-menu) est convertie à 8 Mbit/s au plus (10 sur un
  Blu-ray).
* **Son** : de l'AC-3 ou du LPCM, à 48 kHz. Une piste DTS que vous avez demandé de garder est convertie en
  AC-3, un TrueHD est écrit en LPCM (en AC-3 pour un 7.1 en 24 bits, que le LPCM ne porte pas), et une piste
  LPCM à 96 ou 192 kHz est écrite à 48 kHz ; les vérifications le disent.
* **Place** : 4,7 Go sur un DVD-5, 8,5 Go sur un DVD-9. Au débit le plus élevé, un DVD-5 contient environ
  35 minutes de vidéo. **Ajustée au disque** remplit le DVD.

La compilation écrit le même dossier de disque (`BDMV` et `CERTIFICATE`) et la même sorte d'image ISO
(UDF 2.50) que pour un Blu-ray, avec les fichiers marqués AVCHD ; les logiciels de lecture qui se servent de
libbluray l'ouvrent. Pour le graver, voir [Un DVD](10-burning.md#un-dvd-expérimental).

## Les vérifications

Avant que vous cliquiez sur **Compiler**, la liste **Vérifications** dit ce que BDStyler a trouvé, ligne
par ligne :

* **✗**, en rouge : une **erreur**. Le disque ne peut pas être fabriqué tant que vous ne l'avez pas
  corrigée. La ligne dit quoi et où.
* **⚠** : un **avertissement**. Le disque peut être fabriqué, mais quelque chose ne sera pas comme vous
  pourriez l'attendre : une vidéo dont la cadence est convertie, une bande-son qui perd en qualité, un
  bouton caché, un menu avec une musique ou une vidéo derrière lui, un menu pop-up, un diaporama de photos ou
  un bouton **Reprendre la lecture** (tous expérimentaux), une taille de plus de 90 % du disque choisi (aucun
  disque rempli près de sa capacité n'a encore été gravé)…
* **✓** : une bonne nouvelle, comme la taille qui tient sur le disque choisi avec de la marge.

La liste dit aussi comment les vidéos seront converties, et combien de place le disque peut prendre, par
rapport à la place libre sur votre disque dur.

Les erreurs que vous rencontrerez le plus souvent, et que faire :

| Erreur | Que faire |
|---|---|
| Un titre n'a pas de vidéo | remplissez l'emplacement (**Ajouter des vidéos…**, à droite de **Vérifications**, ferme la boîte et demande les fichiers), ou cliquez sur **Retirer les emplacements vides** au-dessus des titres |
| Un menu n'a pas de bouton | ajoutez un bouton : un menu de disque en demande au moins un |
| Un élément dépasse du cadre du menu | ramenez-le dans le cadre du menu (la taille du disque) |
| Un menu n'est pas à la taille du disque | cliquez sur une partie vide du menu, puis sur **Convertir au format du disque** dans l'onglet **Propriétés** (ou changez le format vidéo dans la boîte **Compiler le disque**, ce qui convertit tous les menus) |
| Deux boutons d'un menu pop-up se chevauchent | écartez-les : le format des disques ne le permet pas |
| La zone d'un bouton, avec son [texte séparé](07-buttons.md#le-texte-séparé-de-limage), chevauche un autre bouton | écartez-les |
| Un fichier manque (vidéo, sous-titres, musique, vidéo derrière un menu, photo d'un diaporama) | remettez-le en place, ou choisissez-le à nouveau |
| ffmpeg est introuvable | voir [Installer ffmpeg](02-installing.md#installer-ffmpeg) |

La [référence des vérifications](../../reference/checks.md) (en anglais) liste chaque message.

## Compiler

Cliquez sur **Compiler**. La partie **Progression** montre le pourcentage, l'étape en cours (la
conversion de chaque titre, le dessin des menus et des sous-titres, l'écriture du disque, la fabrication
de l'image, sa relecture), le temps écoulé et une estimation du temps restant. Le journal en dessous
note chaque étape. Sur un petit écran, la fenêtre s'ouvre sans dépasser l'écran, et si l'écran ne peut pas
tenir les réglages avec la progression, les réglages sont masqués dès que la compilation commence, pour que
la progression, le journal et les boutons restent visibles.

* La conversion des vidéos est la partie longue : comptez à peu près la durée des vidéos, plus sur un
  ordinateur modeste ou en haute qualité. Chaque menu qui a une
  [vidéo derrière lui](06-menus.md#une-vidéo-derrière-un-menu) est aussi converti, en quelques minutes : le
  journal dit *Encodage du menu à fond vidéo « … » (quelques minutes)…*.
* Un [diaporama de photos](05-videos-and-titles.md#les-diaporamas-de-photos-expérimental) (expérimental, depuis
  la 2.11.0) devient d'abord une vidéo (*Diaporama « … » : photo 3 sur 40*, puis sa musique), qui est ensuite
  convertie comme les autres. Cela prend de la place pour un fichier temporaire dans le dossier du disque.
  **Pas essayé sur une platine.**
* Vous pouvez continuer à faire autre chose. BDStyler refuse de se fermer pendant qu'il compile. Si une
  autre fenêtre est au premier plan quand la compilation se termine, BDStyler attire votre attention (sous
  Windows, son bouton clignote dans la barre des tâches), sauf si la gravure démarre d'elle-même.
* **Annuler la compilation** arrête tout de suite et supprime ce qui a été écrit. Fermer la boîte demande
  d'abord confirmation.
* Quand un bouton montre une **vignette vidéo** (expérimental, depuis la 2.2.0), la première chose faite est
  de prendre les images dans les vidéos : une petite fenêtre, **Extraction des vignettes…**, avec un
  bouton **Annuler**, montre le travail, et la boîte ne peut pas être fermée pendant ce temps. **Annuler**
  y arrête tout avant que rien ne soit fait, et la boîte est comme avant. Une image qui ne peut pas être prise
  (la vidéo a disparu, ffmpeg échoue ou ne répond pas) laisse le signe de lecture sur son bouton et est dite
  dans le journal. Ensuite, le journal dit combien ont été prises : *Vignettes vidéo : 3 extraites, 1 gardée
  avec le signe de lecture.* Les images sont prises avant les dernières vérifications de la compilation :
  une compilation refusée ensuite les a donc déjà prises. **Rien de tout cela n'a encore été essayé sur un
  lecteur** ([Les vignettes vidéo](07-buttons.md#les-vignettes-vidéo)).
* Le journal dit aussi ce que les **sous-titres** ont perdu, quand quelque chose a été perdu (et rien
  sinon). Une piste avec un **décalage** (depuis la 1.5.0) qui pousse des sous-titres avant le début de la
  vidéo, ou à sa fin ou après, ne les grave pas, et dit combien : *3 sous-titres repoussés hors de la vidéo
  par le décalage de -1500 ms : non gravés* pour une piste dessinée à partir d'un texte, *3 écrans…* pour
  une piste PGS copiée de la vidéo, *3 avant le début de la vidéo* pour une piste de DVD ou de télévision
  convertie. Les mêmes phrases sont dans les avertissements que la boîte montre à la fin. Les sous-titres
  qui n'ont pas été repoussés, et une piste sans décalage, n'ajoutent rien.

À la fin, la boîte indique **Terminé.**, et compare la taille réelle du disque au disque choisi : un
disque trop grand pour une seule couche (BD-25, DVD-5) est signalé, avec le conseil de le graver sur un
disque de deux couches (BD-50, DVD-9).

* **Ouvrir le dossier** montre le dossier du disque.
* **Diagnostiquer le disque** ferme cette boîte et vérifie le disque (ci-dessous). Pour le graver ensuite,
  passez par **Fichier › Graver une image ISO**.
* **Graver le disque…** grave l'image ISO (voir [Graver](10-burning.md)), sur autant de disques que vous
  en demandez ([Graver plusieurs copies](10-burning.md#graver-plusieurs-copies)). Sans image ISO, il grave
  le dossier du disque à la place, par une image temporaire que BDStyler écrit d'abord et efface ensuite
  ([Graver un dossier](10-burning.md#graver-un-dossier)).

Si quelque chose échoue, la boîte indique **Échec.** et pourquoi, dans le journal ; rien d'écrit à moitié
n'est gardé. Si seule l'image ISO a échoué, le dossier du disque est gardé. Après un échec ou une annulation,
**Revenir aux réglages** rouvre la boîte avec les mêmes choix ; si le dossier du disque a été gardé, elle en
propose un libre à côté de lui.

## Vérifier le disque

Le **diagnostic** relit un disque terminé avec des vérifications à lui, qui ne dépendent pas du code qui
l'a écrit, puis l'ouvre avec **libbluray**, la bibliothèque qu'utilisent de nombreux lecteurs et VLC (si
votre ffprobe l'inclut). Faites-le avant de graver : une minute maintenant peut sauver un disque.

* Après une compilation : **Diagnostiquer le disque**, qui compare le disque au projet.
* Pour n'importe quel dossier de disque ou image ISO : **Fichier › Diagnostiquer un disque**. Choisissez le
  disque avec **Dossier…** ou **Image ISO…** ; cochez **Comparer au projet ouvert** pour le vérifier par
  rapport au projet ouvert. Cliquez ensuite sur **Diagnostiquer**.

![Le diagnostic d'un disque : ce qu'il contient, les vérifications des juges indépendants, et ce qu'en fait libbluray](../../images/fr/diagnosis.webp)

Le rapport dit ce que contient le disque (titres, menus, pistes), chaque vérification faite et son
résultat, ce qu'a trouvé libbluray, et ce qu'aucune de ces vérifications ne peut prouver : seul un
lecteur peut montrer comment se comporte un lecteur. La lecture d'un disque plein prend quelques
minutes ; vous pouvez l'arrêter. Les intitulés des vérifications sont en anglais, quelle que soit la
langue de BDStyler ; chaque échec est précédé de **Vérification en échec**.

Vous pouvez aussi diagnostiquer un disque après l'avoir gravé : choisissez le lecteur du graveur (comme
`D:\`) avec **Dossier…**.

## Essayer le disque sans le graver

* **VLC** ouvre un dossier de disque ou une image ISO : un moyen rapide de regarder les vidéos, d'entendre
  le son et de voir les sous-titres. Ce n'est pas un essai des menus : VLC ne gère pas toutes les sortes
  de menus Blu-ray.
* Sous Windows, un double-clic sur une image ISO l'ouvre comme un disque dans un lecteur, pour en
  regarder les fichiers.

Suite : [Graver](10-burning.md).
