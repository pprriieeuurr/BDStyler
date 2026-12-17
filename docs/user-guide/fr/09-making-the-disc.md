# 9. Fabriquer le disque

**Compiler** transforme le projet en un vrai disque, sur votre disque dur : les vidéos sont converties au
format Blu-ray, les menus sont dessinés, les sous-titres aussi, et les fichiers du disque sont écrits,
puis réunis dans une image ISO prête à graver. Rien n'est encore gravé.

Ouvrez la boîte **Compiler le disque** avec **Accueil › Compiler**, **Disque › Compiler** ou
**Ctrl+Maj+B**. Enregistrez d'abord votre projet : BDStyler garde une copie de vos modifications avant de
compiler, mais un projet enregistré est plus sûr.

![La boîte Compiler le disque une fois le disque écrit : les vérifications, le journal, et les boutons qui ouvrent le dossier, diagnostiquent ou gravent le disque](../../images/compile-dialog.png)

## Sortie

* **Dossier du disque** : le dossier où le disque est écrit. Il doit être vide ou ne pas exister encore ;
  BDStyler propose un nom libre à côté du projet. Il contiendra deux dossiers, `BDMV` et `CERTIFICATE` :
  le disque, exactement tel qu'il sera gravé.
* **Créer aussi une image ISO (UDF 2.50, relue et vérifiée)** : le disque réuni en un seul fichier `.iso`,
  celui qui se grave. Laissez la case cochée. Une fois l'image faite, BDStyler la relit pour la vérifier. C'est aussi ce qui
  permet de vérifier plus tard un disque gravé ([Vérifier un disque](10-burning.md#vérifier-un-disque)).
* **Image ISO** : où va l'image, proposée à côté du projet.
* **Graver le disque à la fin de la compilation** : cochez-la pour graver sans attendre, si un disque
  vierge est déjà dans le graveur (voir [Graver](10-burning.md)).

## Encodage

Ces réglages sont enregistrés avec le projet.

* **Disque** : **BD-25 (25 Go, une couche)** ou **BD-50 (50 Go, deux couches)** : le disque vierge que
  vous graverez. BDStyler vérifie que le disque peut tout contenir.
* **Vidéo** : comment les vidéos sont converties.
  * **Qualité standard (CRF 19)** : une qualité constante, très bonne, avec les réglages Blu-ray de
    x264. La taille dépend des vidéos. Presque toujours le bon choix.
  * **Haute qualité (CRF 17)** : une image encore plus fidèle, et des fichiers plus gros.
  * **Ajustée au disque** : BDStyler calcule la qualité qui remplit le disque choisi, sans plus. Utile
    quand les vidéos sont longues : trois heures de vidéo sur un BD-25, par exemple. Les vérifications
    vous préviennent si la qualité devenait trop basse pour de la haute définition.
* **Sous-titres** : la taille (**Petits**, **Normaux**, **Grands**) et la couleur (**Blancs**, **Jaunes**)
  de tous les sous-titres dessinés à partir de texte. Les sous-titres copiés d'une vidéo Blu-ray gardent
  leur propre allure.
* **Mode brouillon : encodage rapide, NON conforme (essais)** : convertit bien plus vite, mais pas selon
  les règles du Blu-ray. Utile pour vérifier rapidement un projet sur un ordinateur ; **ne gravez jamais
  un brouillon** : BDStyler ne le propose pas à la gravure.

Vous n'avez pas besoin d'ouvrir cette boîte pour voir ce que les réglages **Disque** et **Vidéo** font à
la taille, ni pour les changer : la **jauge de taille** de la fenêtre principale montre, pendant que vous
éditez, la place maximale que le disque peut prendre, et son menu choisit le disque et la qualité de la
vidéo, dans les mêmes réglages du projet. Elle compte chaque vidéo à son débit le plus élevé : c'est donc
une borne supérieure, jamais une promesse, et elle passe à l'ambre au-delà de 90 % du disque
([La jauge de taille](04-the-window.md#la-jauge-de-taille)). Elle est grisée tant que cette boîte est
ouverte.

## Les vérifications

Avant que vous cliquiez sur **Compiler**, la liste **Vérifications** dit ce que BDStyler a trouvé, ligne
par ligne :

* **✗**, en rouge : une **erreur**. Le disque ne peut pas être fabriqué tant que vous ne l'avez pas
  corrigée. La ligne dit quoi et où.
* **⚠** : un **avertissement**. Le disque peut être fabriqué, mais quelque chose ne sera pas comme vous
  pourriez l'attendre : une vidéo dont la cadence est convertie, une bande-son qui perd en qualité, un
  bouton caché, un menu avec musique (expérimental), une taille de plus de 90 % du disque choisi (aucun disque rempli
  près de sa capacité n'a encore été gravé)…
* **✓** : une bonne nouvelle, comme la taille qui tient sur le disque choisi avec de la marge.

La liste dit aussi comment les vidéos seront converties, et combien de place le disque peut prendre, par
rapport à la place libre sur votre disque dur.

Les erreurs que vous rencontrerez le plus souvent, et que faire :

| Erreur | Que faire |
|---|---|
| Un titre n'a pas de vidéo | remplissez l'emplacement, ou **Titres › Retirer les emplacements vides** |
| Un menu n'a pas de bouton | ajoutez un bouton : un menu de disque en demande au moins un |
| Un élément dépasse du cadre du menu | ramenez-le dans le cadre de 1920 × 1080 |
| Un menu est en 1280 × 720 | réglez sa **Résolution** sur 1920 × 1080 |
| Un fichier manque (vidéo, sous-titres, musique) | remettez-le en place, ou choisissez-le à nouveau |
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
  ordinateur modeste ou en haute qualité.
* Vous pouvez continuer à faire autre chose. BDStyler refuse de se fermer pendant qu'il compile.
* **Annuler la compilation** arrête tout de suite et supprime ce qui a été écrit. Fermer la boîte demande
  d'abord confirmation.

À la fin, la boîte indique **Terminé.**, et compare la taille réelle du disque au disque choisi : un
disque trop grand pour un BD-25 est signalé, avec le conseil de le graver sur un BD-50.

* **Ouvrir le dossier** montre le dossier du disque.
* **Diagnostiquer le disque** le vérifie (ci-dessous).
* **Graver le disque…** grave l'image ISO (voir [Graver](10-burning.md)), sur autant de disques que vous
  en demandez ([Graver plusieurs copies](10-burning.md#graver-plusieurs-copies)). Sans image ISO, il grave
  le dossier du disque à la place, par une image temporaire que BDStyler écrit d'abord et efface ensuite
  ([Graver un dossier](10-burning.md#graver-un-dossier)).

Si quelque chose échoue, la boîte indique **Échec.** et pourquoi, dans le journal ; rien d'écrit à moitié
n'est gardé. Si seule l'image ISO a échoué, le dossier du disque est gardé.

## Vérifier le disque

Le **diagnostic** relit un disque terminé avec des vérifications à lui, qui ne dépendent pas du code qui
l'a écrit, puis l'ouvre avec **libbluray**, la bibliothèque qu'utilisent de nombreux lecteurs et VLC (si
votre ffprobe l'inclut). Faites-le avant de graver : une minute maintenant peut sauver un disque.

* Après une compilation : **Diagnostiquer le disque**, qui compare le disque au projet.
* Pour n'importe quel dossier de disque ou image ISO : **Disque › Diagnostiquer** (ou **Fichier ›
  Diagnostiquer un disque**). Choisissez le disque avec **Dossier…** ou **Image ISO…** ; cochez
  **Comparer au projet ouvert** pour le vérifier par rapport au projet ouvert. Cliquez ensuite sur
  **Diagnostiquer**.

![Le diagnostic d'un disque : ce qu'il contient, les vérifications des juges indépendants, et ce qu'en fait libbluray](../../images/diagnosis.png)

Le rapport dit ce que contient le disque (titres, menus, pistes), chaque vérification faite et son
résultat, ce qu'a trouvé libbluray, et ce qu'aucune de ces vérifications ne peut prouver : seul un
lecteur peut montrer comment se comporte un lecteur. La lecture d'un disque plein prend quelques
minutes ; vous pouvez l'arrêter.

Vous pouvez aussi diagnostiquer un disque après l'avoir gravé : choisissez le lecteur du graveur (comme
`D:\`) avec **Dossier…**.

## Essayer le disque sans le graver

* **VLC** ouvre un dossier de disque ou une image ISO : un moyen rapide de regarder les vidéos, d'entendre
  le son et de voir les sous-titres. Ce n'est pas un essai des menus : VLC ne gère pas toutes les sortes
  de menus Blu-ray.
* Sous Windows, un double-clic sur une image ISO l'ouvre comme un disque dans un lecteur, pour en
  regarder les fichiers.

Suite : [Graver](10-burning.md).
