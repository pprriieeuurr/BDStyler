# 10. Graver

Graver écrit l'image ISO sur un disque vierge. BDStyler la grave lui-même, vérifie le disque en le
relisant en entier, et l'éjecte.

> [!IMPORTANT]
> La gravure de BDStyler a été essayée sous **Windows**, avec **un seul** graveur (un LG BU40N externe en
> USB) et des disques de 25 Go. Sous macOS et Linux, elle n'a jamais rencontré de vrai graveur : là, vous
> préférerez peut-être [l'outil de gravure de votre système](#avec-un-autre-logiciel). Graver plusieurs
> copies, graver un dossier et vérifier un disque après coup n'ont été essayés que sur le **graveur
> simulé des tests**, jamais sur un vrai graveur ni sur un lecteur. Il en va de même de la gravure des
> **DVD** (expérimentale, depuis la 2.6.0) : **aucun DVD n'a été gravé sur un vrai graveur**.

## Quel disque acheter

| Disque | S'écrit | Pour |
|---|---|---|
| **BD-R** 25 Go | une fois, pour de bon | le disque final : le moins cher, lu par tous les lecteurs Blu-ray |
| **BD-RE** 25 Go | encore et encore (il est d'abord effacé) | les essais : graver, regarder, corriger, regraver sur le même disque |
| BD-R ou BD-RE 50 Go (« DL », deux couches) | | les longues vidéos ; BDStyler n'en a encore gravé aucun |
| **DVD+R**, **DVD-R** 4,7 Go | une fois, pour de bon | un [disque sur DVD](09-making-the-disc.md#disques-avchd-sur-dvd-expérimental) (AVCHD, expérimental) |
| **DVD+RW**, **DVD-RW** 4,7 Go | encore et encore | les essais d'un disque sur DVD |
| **DVD+R DL** 8,5 Go (deux couches) | une fois, pour de bon | un DVD-9 (un DVD-R DL ne se grave pas) |

* **Commencez par un BD-RE** pendant que vous apprenez : une erreur ne coûte rien. Pour un disque sur DVD,
  commencez par un **DVD+RW** ou un **DVD-RW**.
* Préférez les BD-R ordinaires aux « LTH » (vendus moins cher, « Low To High ») : certains lecteurs ne
  les lisent pas.
* Les disques avec lesquels BDStyler a été essayé portent le code de support `CMCMAG-BA5` (BD-R de 25 Go)
  et son équivalent BD-RE, fabriqués par CMC Magnetics et vendus sous plusieurs marques.

## Le graveur

N'importe quel graveur Blu-ray (un « lecteur BD-RE », interne ou USB) devrait convenir ; un graveur de
DVD ne peut pas graver de Blu-ray. Pour un
[disque sur DVD](09-making-the-disc.md#disques-avchd-sur-dvd-expérimental), tout lecteur qui grave les DVD
convient, qu'il soit graveur de DVD ou graveur Blu-ray.

* Branchez un graveur USB directement sur l'ordinateur, pas à travers un concentrateur (hub), et avec sa
  propre alimentation s'il en a une.
* Sur un ordinateur portable, branchez le chargeur, et assurez-vous que l'ordinateur ne se mettra pas en
  veille pendant la gravure.

## La boîte Graver le disque

Ouvrez-la avec **Graver le disque…** à la fin d'une compilation, ou avec **Graver** dans la barre d'outils
(**Graver une image ISO…**) ou **Fichier › Graver une image ISO** pour graver une image faite auparavant.
Pour graver un dossier de disque plutôt qu'une image, voir [Graver un dossier](#graver-un-dossier).

![La boîte Graver le disque pendant l'écriture : le graveur et son BD-R vierge, la vitesse, la vérification et l'éjection, l'avancement et le journal](../../images/fr/burn-dialog.webp)

* **Image** : l'image ISO à graver, et sa taille.
* **Graveur** : les graveurs de l'ordinateur. **Actualiser** les cherche à nouveau, par exemple après
  que vous en avez branché un.
* **Disque** : ce que contient le graveur choisi, examiné toutes les deux secondes : mettez un disque, et
  la boîte le voit toute seule. Elle dit si le disque peut être gravé, et sinon pourquoi.
* **Vitesse** : **Automatique** est la vitesse la plus rapide jusqu'à 2× sur un Blu-ray et jusqu'à 4× sur un
  DVD, la plus sûre. Les autres sont celles que le graveur annonce pour ce disque, en multiples du 1× de sa
  sorte (celui d'un DVD vaut 1,385 Mo/s, moins du tiers de celui d'un Blu-ray).
* **Copies** : le nombre de disques à graver à partir de l'image, de 1 à 99 (voir [Graver plusieurs
  copies](#graver-plusieurs-copies)). Il vaut 1 chaque fois que vous ouvrez la boîte.
* **Vérifier le disque après la gravure** : le disque est relu en entier et comparé à l'image, octet par
  octet. Gardez-la : c'est la seule preuve que le disque est bon.
* **Éjecter le disque à la fin**. Avec plusieurs copies, les disques entre deux copies sont toujours
  éjectés ; cette case est le choix pour la dernière.

Sous les options, **Outil du système…** confie l'image à l'outil de gravure de votre système (voir [Avec un
autre logiciel](#avec-un-autre-logiciel)) et **Vérifier un disque** relit un disque gravé auparavant (voir
[Vérifier un disque](#vérifier-un-disque)) ; en bas, **Graver** lance la gravure.

Sur un petit écran, la boîte s'ouvre sans dépasser l'écran, et si l'écran ne peut pas tenir les réglages
avec la progression, ils sont masqués pendant la gravure ou la vérification d'un disque, pour que la
progression, le journal et les boutons restent visibles ; ils reviennent quand c'est terminé.

### Les choix mémorisés

La boîte retrouve votre **graveur**, votre **vitesse** et l'**éjection** de la dernière gravure : vous
ne les choisissez pas à chaque disque. Ils sont enregistrés quand une gravure commence, avec vos autres
[préférences](../../advanced-guide/06-files-and-settings.md#preferences-settingsjson) (en anglais), sur
cet ordinateur (jamais dans le projet).

* Si ce graveur n'est pas branché aujourd'hui, la boîte prend le premier et n'oublie pas la mémoire : elle
  n'est remplacée que quand vous gravez avec un autre graveur.
* Une vitesse que le disque ne propose pas s'affiche **Automatique**, et est redemandée dès qu'un disque
  la propose.
* **Vérifier le disque après la gravure** n'est *pas* mémorisée : elle est cochée à chaque fois. Un BD-R ou
  un DVD±R s'écrit une fois, et la relecture est la seule preuve qu'il est bon : la case ne doit donc pas
  rester décochée par accident d'un disque au suivant. La décocher ne dure que le temps de la boîte ouverte.
* La [ligne de commande](../../advanced-guide/07-command-line.md#burn-burn-an-image) (en anglais)
  n'utilise les choix mémorisés qu'avec `--saved-settings`, pour qu'un script fasse la même chose à chaque
  fois tant qu'il ne les demande pas.

Cliquez sur **Graver**. BDStyler prend le graveur (les autres programmes ne peuvent pas s'en servir
pendant ce temps), écrit l'image, ferme un BD-R ou un DVD±R, relit tout le disque, et l'éjecte.

* Le premier mégaoctet peut prendre une demi-minute : le graveur règle son laser sur le disque.
* À 2×, un BD-R de 25 Go plein prend environ 45 minutes à écrire, puis la vérification le relit. Un BD-RE
  s'écrit environ deux fois plus lentement.
* **Arrêter la gravure** l'arrête. Un disque qui ne s'écrit qu'une fois (BD-R, DVD±R) et dont l'écriture
  avait commencé est perdu ; un disque réinscriptible (BD-RE, DVD±RW) peut être regravé. Sur un DVD-R, un
  arrêt après que le graveur a réservé la place du disque, avant que rien ne soit écrit, peut le rendre
  inutilisable, et la boîte le dit.
* BDStyler refuse de se fermer pendant qu'un disque grave, ou qu'un disque est vérifié.

La boîte se termine par **Terminé.**, **Échec.** (et pourquoi, dans le journal) ou **Arrêté.**. **Graver
un autre disque** grave de nouveau la même image sur un nouveau disque.

Une gravure prend du temps, et vous êtes peut-être passé à une autre fenêtre : BDStyler attire votre
attention quand une gravure ou une vérification se termine, et quand il vous attend, pour un disque ou
pour votre accord avant d'en effacer un (sous Windows, son bouton clignote dans la barre des tâches).

### Un BD-RE

* Un BD-RE neuf est d'abord **formaté**, rapidement, puis gravé.
* Un BD-RE qui contient quelque chose n'est effacé qu'avec votre accord : BDStyler demande **Effacer le
  disque ?**, en indiquant ce que contient le disque.

### Un DVD (expérimental)

Depuis la 2.6.0, BDStyler grave aussi les DVD enregistrables, pour un
[disque sur DVD](09-making-the-disc.md#disques-avchd-sur-dvd-expérimental) : un projet dont le **Disque**
est **DVD-5 AVCHD** ou **DVD-9 AVCHD**.

> [!WARNING]
> Aucun DVD n'a été gravé avec BDStyler sur un vrai graveur : la partie DVD n'a rencontré que le graveur
> simulé des tests. Faites votre premier essai avec un **DVD+RW** ou un **DVD-RW**.

* **Les disques** : les **DVD+R**, **DVD+R DL** et **DVD-R** s'écrivent une fois et sont fermés ; les
  **DVD+RW** et **DVD-RW** peuvent être regravés. Un DVD-9 demande un **DVD+R DL** : BDStyler ne grave ni
  DVD-R DL, ni DVD-RAM, ni DVD+RW DL, ni CD (sous macOS, où il ne voit pas le
  disque, il ne peut pas les refuser).
* **DVD réinscriptibles** : un DVD+RW neuf est formaté pendant qu'il s'écrit. Un DVD+RW qui contient des
  données est réécrit par-dessus, et un DVD-RW qui en contient est d'abord effacé (un effacement rapide),
  dans les deux cas seulement avec votre accord (**Effacer le disque ?**). Un DVD-RW vierge s'écrit comme un
  DVD-R.
* Le disque est relu et comparé à l'image, comme un Blu-ray.
* **L'image d'un disque Blu-ray gravée sur un DVD n'est pas un disque AVCHD**, et la plupart des lecteurs ne
  la liront pas. La boîte demande d'abord (**Un Blu-ray sur un DVD ?**, **Graver quand même ?**), et la ligne
  de commande affiche le même avertissement et continue. Sous macOS, où BDStyler ne voit pas le disque, il
  n'avertit pas. Pour mettre un disque sur un DVD, compilez un projet dont le disque est un DVD-5 ou un
  DVD-9.
* Sous macOS, c'est `hdiutil` qui grave, comme pour les Blu-ray ; il n'a jamais été essayé avec un DVD, et
  **Automatique** y demande 2×, pour un DVD aussi.

### Pourquoi 2×

Les graveurs annoncent des vitesses de 4×, 6× ou plus. Avec le graveur et les disques avec lesquels
BDStyler a été essayé, la vitesse maximale (6×) fermait mal les disques, et trois BD-R à qui l'on a
demandé 4× ont été refusés dès leur tout premier secteur, et perdus. Depuis la version 1.0, BDStyler
grave donc à 2× au plus, sauf si vous choisissez une autre vitesse. N'en choisissez une plus élevée que si
vous savez que vos disques et votre graveur la supportent. (Sur un DVD, **Automatique** monte jusqu'à 4×,
une vitesse que BDStyler n'a jamais essayée.)

## Graver plusieurs copies

Réglez **Copies** sur le nombre de disques voulus, et cliquez sur **Graver**. BDStyler grave le premier, le
vérifie (si la case est cochée) et l'**éjecte**, puis dit **Insérez le disque suivant : copie 2 sur 3** et
attend. Sortez le disque gravé, mettez-en un vierge, refermez le tiroir : la gravure commence **toute
seule**, avec la même vitesse et les mêmes options, et ainsi de suite jusqu'à la dernière copie. Le titre
de la fenêtre dit quelle copie est en cours, et le journal note chacune d'elles. À la fin, la boîte dit
**3 copies gravées.**

Si le graveur n'a pas pu ouvrir son tiroir, la boîte dit **Retirez le disque gravé, puis insérez le
suivant** à la place : sortez le disque à la main.

Pendant l'attente, le bouton **Graver la copie 2 sur 3** est grisé et le bouton **Arrêter la série**
abandonne les copies qui restent (celles déjà gravées sont bonnes). Fermer la boîte fait la même chose,
sans aucune question, puisque rien n'est en cours d'écriture.

### Comment BDStyler sait que vous avez changé le disque

Un graveur ne dit jamais « ceci est un autre disque ». BDStyler le regarde toutes les deux secondes, et ne
prend un disque pour la copie suivante que lorsqu'il a la **preuve** que le disque a été changé depuis la
gravure du dernier :

* le graveur a été vu **vide** (tiroir ouvert, ou sans disque) à un moment depuis ; ou
* le disque est **d'une autre marque** que celui qui vient d'être gravé (son code de support est
  différent).

Ainsi, le disque qui vient d'être gravé et que vous remettez aussitôt n'est jamais regravé par erreur : un
disque fermé (BD-R, DVD±R) est refusé comme déjà gravé, et un disque réinscriptible, comme un BD-RE (qui
pourrait être effacé), est laissé tranquille, avec le texte **Le disque du graveur n'a pas été changé**.
Ouvrez le tiroir, sortez le disque, mettez le suivant.

Trois limites en découlent :

* Si vous changez le disque en moins de deux secondes pour un autre de la **même marque**, BDStyler n'a
  pas vu le tiroir ouvert et ne le sait pas : il dit **Le disque du graveur n'a pas été changé** tant
  qu'il n'a pas vu le graveur vide. Ouvrez le tiroir, attendez un instant, refermez-le sur le nouveau
  disque.
* **Un disque réinscriptible (BD-RE, DVD±RW) que vous sortez et remettez compte comme un autre disque** :
  son tiroir a été vu ouvert, et rien sur le disque ne dit qu'il contient la copie qui vient d'être gravée.
  Il est alors écrit de nouveau avec la même image, après la question habituelle **Effacer le disque ?**.
  Veillez à ne pas remettre le même.
* Un disque réinscriptible qui contient des données fait l'objet de la question, comme pour toute gravure :
  répondez **Non** et BDStyler laisse le disque tranquille et continue d'en attendre un autre ; il ne repose
  pas la question pour le même disque, seulement pour un disque qui était sorti du graveur et qui revient.

Les autres règles d'une série :

* Une copie qui **échoue** (la vérification trouve une différence, le graveur ne répond plus, le disque
  ne peut pas être fermé) met fin à la série, et la boîte dit **Copies gravées : 1 sur 3**. Le disque
  suivant n'est pas gravé tout seul : vous choisissez quoi faire. Un disque que le graveur n'a pas pu
  fermer ne compte pas comme une copie.
* **Arrêter la gravure** pendant une copie met fin à la série aussi.
* Le dossier du disque est écrit en image ISO **une seule fois**, pour la première copie, et gardé pour
  les suivantes ; il est effacé à la fin de la série, quelle que soit la fin (voir [Graver un
  dossier](#graver-un-dossier)).
* Votre graveur, votre vitesse et votre éjection sont mémorisés à partir de la **première** copie, comme
  pour une gravure seule : l'éjection qu'impose une série entre deux copies n'est pas ce qui est
  enregistré. Le nombre de copies n'est pas mémorisé.
* **Vérifier un disque** n'est pas proposé tant que la série attend son disque suivant.
* **macOS** : le système ne dit pas ce qu'est le disque, BDStyler ne peut donc pas voir qu'il a été
  changé. **Copies** y est grisé : gravez les disques un à un, avec **Graver un autre disque**.
* Cela n'a été essayé que sur le graveur simulé, non sur un vrai.

Depuis la ligne de commande,
[`bdstyler-cli burn --copies`](../../advanced-guide/07-command-line.md#--copies-several-discs-in-a-row)
(en anglais) fait la même chose, et s'arrête à la première copie qui échoue. [Le moteur de
gravure](../../advanced-guide/09-burning-engine.md#between-two-copies) (en anglais) explique pourquoi le
code de support seul ne suffit pas.

## Vérifier un disque

**Vérifier un disque** relit le disque qui est dans le graveur depuis son premier secteur et le compare à
l'image, octet par octet, comme la vérification qui termine une gravure. **Rien n'est écrit sur le
disque.** Servez-vous-en pour regarder de nouveau un disque, des jours plus tard, dans un autre graveur, ou
quand vous avez gravé sans cocher **Vérifier le disque après la gravure**.

Le bouton est disponible quand la boîte contient une **image ISO** et que le graveur contient un disque
qui a quelque chose dessus : un BD-R ou un DVD±R qui a été gravé, ou un disque réinscriptible (BD-RE,
DVD±RW) qui n'est pas vide. Sinon il est grisé, et son infobulle dit pourquoi :

| Ce que contient le graveur | Pourquoi le bouton est grisé |
|---|---|
| un disque vierge | il n'y a rien à vérifier |
| pas de disque, ou un disque pas encore prêt | mettez le disque, ou patientez : le graveur l'examine |
| un disque d'une autre sorte (un CD, un DVD-RAM, un DVD-R DL…) | BDStyler ne grave et ne vérifie que les BD-R, BD-RE, DVD±R (DVD+R DL compris) et DVD±RW |
| un dossier de disque au lieu d'une image | l'image qui a été gravée est effacée à la fin de la gravure, et une image écrite de nouveau plus tard n'est pas identique à la première (chacune porte l'heure à laquelle elle a été faite, à la seconde) : comparez un disque à l'image ISO, ou cochez **Vérifier le disque après la gravure** |
| macOS | macOS ne relit pas un disque sans le graver |
| une série qui attend son disque suivant | le bouton est caché : le disque suivant est celui à graver |

Pendant la vérification, l'avancement montre ce qui est lu, **Arrêter la vérification** l'arrête **tout de
suite**, sans question puisque rien n'est en jeu, et fermer la boîte fait la même chose. BDStyler refuse de
se fermer pendant qu'un disque est vérifié, et aucun autre examen du graveur n'a lieu entre-temps. À la
fin :

* **Disque vérifié : il est identique à l'image.** Le disque est éjecté si **Éjecter le disque à la fin**
  est cochée ; il n'est alors plus dans le graveur.
* Une **différence** est nommée avec son secteur (**Le disque gravé diffère de l'image au secteur 10 : il
  ne faut pas s'y fier.**) : le disque n'est pas éjecté, il reste là pour que vous le regardiez. Un
  disque qui ne peut pas être lu dit où.
* Un **disque réinscriptible** (BD-RE, DVD±RW) n'est comparé que sur la longueur de l'image, quoi qu'il
  contienne d'autre, et le verdict le dit : **Disque vérifié : l'image (1,80 Go) se retrouve à l'identique
  sur le disque, qui contient 23,65 Go ; le reste n'a pas été comparé.** Les mêmes mots servent pour tout
  disque qui contient plus que son image (hors le remplissage du dernier bloc) : seule l'image a été
  prouvée, non ce qui la suit.

Une vérification ne change aucun de vos choix mémorisés. C'est la même vérification que [`bdstyler-cli burn
--verify-only`](../../advanced-guide/07-command-line.md#--verify-only-check-a-disc-without-burning) (en
anglais) et, comme elle, elle n'a été essayée que sur le graveur simulé.

## Graver un dossier

Un dossier de disque, celui qui contient `BDMV` (le dossier d'une compilation, ou tout dossier de disque
fait autrement), peut être gravé sans son image ISO : **Graver** dans la barre d'outils (**Graver un dossier
de disque…**) ou **Fichier › Graver un dossier de disque** demande le dossier, et **Graver le disque…** à la
fin d'une compilation qui n'a pas fait d'image ISO grave le dossier du disque qu'elle vient d'écrire. Un
dossier qui ne contient pas `BDMV` est refusé, et la boîte le dit.

La boîte est la même, avec **Dossier :** à la place de **Image :** et la taille du dossier. Derrière,
BDStyler fait une chose de plus :

1. Il écrit l'**image ISO** du dossier, dans un répertoire temporaire (`bdstyler-image-…`) à côté du
   dossier si ce disque a la place, sinon dans le dossier temporaire du système. Le graveur n'est pas
   encore touché, et **Arrêter la gravure** arrête aussi cette partie.
2. Il grave cette image, et relit le disque, comme pour toute image.
3. Il **efface l'image**, quelle que soit la fin : terminé, échec ou arrêt. Si un fichier ne peut pas être
   effacé (un antivirus peut le retenir un instant sous Windows), la boîte le nomme pour que vous
   l'effaciez.

À savoir :

* **Place sur le disque dur et temps.** L'image est aussi grosse que ce que contient le disque, jusqu'à
  25 Go (ou 50 ; 4,7 ou 8,5 Go pour un DVD) : le disque dur a besoin de cette place le temps de la gravure,
  et pour un disque plein, écrire l'image prend des minutes avant que le graveur démarre. La boîte dit
  combien de place manque, s'il n'y en a pas assez.
* **Ce que prouve la vérification.** La relecture compare le disque à *cette image* : elle prouve la
  gravure, comme pour une image. Les images que BDStyler écrit à partir du même dossier à des moments
  différents ne sont pas identiques (chacune porte l'heure à laquelle elle a été faite, à la seconde) : le
  dossier ne peut donc pas être comparé de nouveau à un disque ensuite, et **un disque gravé depuis un
  dossier ne peut pas être vérifié plus tard** : **Vérifier un disque** est grisé pour un dossier, et
  `bdstyler-cli burn --verify-only` prend une image. Pour garder le moyen de vérifier un disque plus tard,
  compilez avec son image ISO et gardez l'image.
* **Un disque réinscriptible qui contient quelque chose.** BDStyler demande avant de l'effacer, *avant*
  d'écrire l'image. Quand l'image est prête, il regarde de nouveau le disque : si un autre disque a été mis
  entre-temps, il n'écrit rien et le dit ; recommencez.
* **Graver un autre disque** écrit l'image de nouveau pour le disque suivant : deux disques gravés ainsi
  portent les mêmes fichiers, mais ne sont pas forcément identiques octet pour octet (l'image porte
  l'heure à laquelle elle a été faite). Pour plusieurs copies d'une même image, réglez **Copies**, ou
  utilisez
  [`bdstyler-cli burn --copies`](../../advanced-guide/07-command-line.md#a-disc-folder-instead-of-an-image) :
  l'image est écrite une fois, pour la première copie, et effacée à la fin de la série.
* **Outil du système…** est désactivé pour un dossier, car les outils du système prennent une image.
  Compilez avec l'image ISO, ou lancez `bdstyler-cli burn --system-tool FOLDER`, qui écrit l'image à
  côté du dossier et la garde pour l'outil : vous l'effacez ensuite.
* BDStyler refuse de se fermer pendant que l'image est écrite, comme pendant qu'un disque grave ou est
  vérifié.
* Cela n'a été essayé que sur le graveur simulé : **aucun disque n'a encore été gravé depuis un dossier
  sur un vrai graveur**, et aucun n'a été essayé sur un lecteur.

## Avec un autre logiciel

* **Outil du système…**, dans la boîte, ouvre l'outil de gravure de votre système sur l'image : le
  **Graveur d'images disque Windows** sous Windows, **Brasero**, **K3b** ou **Xfburn** sous Linux, et sous
  macOS une fenêtre du Terminal qui grave dès qu'un disque est dans le lecteur (BDStyler demande
  d'abord). Vous suivez alors la gravure dans cet outil.
* Tout logiciel de gravure qui grave des images ISO sur des Blu-ray (ou sur des DVD, pour un disque sur
  DVD) fonctionne aussi : l'image ISO est une image standard.

## Après la gravure

* **Écrivez sur le disque** avec un feutre fait pour les disques. N'y collez pas d'étiquette en papier :
  elle peut déséquilibrer le disque dans le lecteur.
* **Essayez-le sur votre lecteur** avant de graver des copies : les menus, chaque bouton, les chapitres,
  les langues, les sous-titres, la touche **Top Menu**.
* **Dites au projet BDStyler comment cela s'est passé**, bien ou mal, avec la marque et le modèle du
  lecteur : voir [Obtenir de l'aide](11-troubleshooting.md#obtenir-de-laide). Chaque retour sur un
  nouveau lecteur aide.

Suite : [Quand quelque chose ne va pas](11-troubleshooting.md).
