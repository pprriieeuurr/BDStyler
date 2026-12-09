# 10. Graver

Graver écrit l'image ISO sur un disque vierge. BDStyler la grave lui-même, vérifie le disque en le
relisant en entier, et l'éjecte.

> [!IMPORTANT]
> La gravure de BDStyler a été essayée sous **Windows**, avec **un seul** graveur (un LG BU40N externe en
> USB) et des disques de 25 Go. Sous macOS et Linux, elle n'a jamais rencontré de vrai graveur : là, vous
> préférerez peut-être [l'outil de gravure de votre système](#avec-un-autre-logiciel).

## Quel disque acheter

| Disque | S'écrit | Pour |
|---|---|---|
| **BD-R** 25 Go | une fois, pour de bon | le disque final : le moins cher, lu par tous les lecteurs Blu-ray |
| **BD-RE** 25 Go | encore et encore (il est d'abord effacé) | les essais : graver, regarder, corriger, regraver sur le même disque |
| BD-R ou BD-RE 50 Go (« DL », deux couches) | | les longues vidéos ; BDStyler n'en a encore gravé aucun |

* **Commencez par un BD-RE** pendant que vous apprenez : une erreur ne coûte rien.
* Préférez les BD-R ordinaires aux « LTH » (vendus moins cher, « Low To High ») : certains lecteurs ne
  les lisent pas.
* Les disques avec lesquels BDStyler a été essayé portent le code de support `CMCMAG-BA5` (BD-R de 25 Go)
  et son équivalent BD-RE, fabriqués par CMC Magnetics et vendus sous plusieurs marques.

## Le graveur

N'importe quel graveur Blu-ray (un « lecteur BD-RE », interne ou USB) devrait convenir ; un graveur de
DVD ne peut pas graver de Blu-ray.

* Branchez un graveur USB directement sur l'ordinateur, pas à travers un concentrateur (hub), et avec sa
  propre alimentation s'il en a une.
* Sur un ordinateur portable, branchez le chargeur, et assurez-vous que l'ordinateur ne se mettra pas en
  veille pendant la gravure.

## La boîte Graver le disque

Ouvrez-la avec **Graver le disque…** à la fin d'une compilation, avec **Disque › Graver**, ou avec
**Fichier › Graver une image ISO** pour graver une image faite auparavant.

![La boîte Graver le disque pendant l'écriture : le graveur et son BD-R vierge, la vitesse, la vérification et l'éjection, l'avancement et le journal](../../images/burn-dialog.png)

* **Image** : l'image ISO à graver, et sa taille.
* **Graveur** : les graveurs de l'ordinateur. **Actualiser** les cherche à nouveau, par exemple après
  que vous en avez branché un.
* **Disque** : ce que contient le graveur choisi, examiné toutes les deux secondes : mettez un disque, et
  la boîte le voit toute seule. Elle dit si le disque peut être gravé, et sinon pourquoi.
* **Vitesse** : **Automatique** est la vitesse la plus rapide jusqu'à 2×, la plus sûre. Les autres sont
  celles que le graveur annonce pour ce disque.
* **Vérifier le disque après la gravure** : le disque est relu en entier et comparé à l'image, octet par
  octet. Gardez-la : c'est la seule preuve que le disque est bon.
* **Éjecter le disque à la fin**.

Cliquez sur **Graver**. BDStyler prend le graveur (les autres programmes ne peuvent pas s'en servir
pendant ce temps), écrit l'image, ferme un BD-R, relit tout le disque, et l'éjecte.

* Le premier mégaoctet peut prendre une demi-minute : le graveur règle son laser sur le disque.
* À 2×, un BD-R de 25 Go plein prend environ 45 minutes à écrire, puis la vérification le relit. Un BD-RE
  s'écrit environ deux fois plus lentement.
* **Arrêter la gravure** l'arrête. Un BD-R dont l'écriture avait commencé est perdu ; un BD-RE peut être
  regravé.
* BDStyler refuse de se fermer pendant qu'un disque grave.

La boîte se termine par **Terminé.**, **Échec.** (et pourquoi, dans le journal) ou **Arrêté.**. **Graver
un autre disque** grave de nouveau la même image sur un nouveau disque.

### Un BD-RE

* Un BD-RE neuf est d'abord **formaté**, rapidement, puis gravé.
* Un BD-RE qui contient quelque chose n'est effacé qu'avec votre accord : BDStyler demande **Effacer le
  disque ?**, en indiquant ce que contient le disque.

### Pourquoi 2×

Les graveurs annoncent des vitesses de 4×, 6× ou plus. Avec le graveur et les disques avec lesquels
BDStyler a été essayé, la vitesse maximale (6×) fermait mal les disques, et trois BD-R à qui l'on a
demandé 4× ont été refusés dès leur tout premier secteur, et perdus. Depuis la version 1.0, BDStyler
grave donc à 2× au plus, sauf si vous choisissez une autre vitesse. N'en choisissez une plus élevée que si
vous savez que vos disques et votre graveur la supportent.

## Avec un autre logiciel

* **Outil du système…**, dans la boîte, ouvre l'outil de gravure de votre système sur l'image : le
  **Graveur d'images disque Windows** sous Windows, **Brasero**, **K3b** ou **Xfburn** sous Linux, et sous
  macOS une fenêtre du Terminal qui grave dès qu'un disque est dans le lecteur (BDStyler demande
  d'abord). Vous suivez alors la gravure dans cet outil.
* Tout logiciel de gravure qui grave des images ISO sur des Blu-ray fonctionne aussi : l'image ISO est
  une image standard.

## Après la gravure

* **Écrivez sur le disque** avec un feutre fait pour les disques. N'y collez pas d'étiquette en papier :
  elle peut déséquilibrer le disque dans le lecteur.
* **Essayez-le sur votre lecteur** avant de graver des copies : les menus, chaque bouton, les chapitres,
  les langues, les sous-titres, la touche **Top Menu**.
* **Dites au projet BDStyler comment cela s'est passé**, bien ou mal, avec la marque et le modèle du
  lecteur : voir [Obtenir de l'aide](11-troubleshooting.md#obtenir-de-laide). Chaque retour sur un
  nouveau lecteur aide.

Suite : [Quand quelque chose ne va pas](11-troubleshooting.md).
