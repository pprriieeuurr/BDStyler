# 13. Glossaire et questions

## Glossaire

* **16:9** : la forme d'une image large, 16 unités de largeur pour 9 de hauteur. Les menus et les vidéos
  Blu-ray sont en 16:9 (1920 × 1080 pixels).
* **AC-3** (Dolby Digital) : le format de son que BDStyler donne aux bandes-son qu'il convertit, lu par
  tous les lecteurs Blu-ray, en stéréo ou en 5.1.
* **Action** : ce que fait un bouton quand le spectateur le valide : lire un titre, afficher un menu,
  choisir une bande-son…
* **Activé** : l'allure d'un bouton à l'instant où **OK** est pressé.
* **Analyse** : ce que BDStyler apprend d'une vidéo quand elle est ajoutée : durée, image, son,
  sous-titres, chapitres. Indiquée par ✓, ↻, ✗, ? ou ○.
* **BD-25**, **BD-50** : des Blu-ray vierges de 25 Go (une couche) et de 50 Go (deux couches).
* **BD-R** : un Blu-ray qui s'écrit une fois. **BD-RE** : un Blu-ray qui peut être effacé et réécrit.
* **BDMV** : le dossier qui contient un disque Blu-ray : ses vidéos, ses menus et ses listes de lecture.
* **Bouton** : un élément d'un menu que le spectateur peut mettre en surbrillance et valider.
* **Bouton par défaut** : le bouton en surbrillance quand un menu apparaît.
* **Cadence** : le nombre d'images par seconde d'une vidéo. Un disque BDStyler se lit à 23,976.
* **Chapitre** : un point d'un titre où le spectateur peut sauter.
* **Coloris** : l'un des trois jeux de couleurs d'un modèle.
* **Compiler** : fabriquer le disque sur le disque dur : convertir les vidéos, dessiner les menus et les
  sous-titres, écrire le dossier du disque et l'image ISO.
* **Copies** : le nombre de disques gravés à la suite à partir d'une même image, dans la boîte **Graver le
  disque** (voir [Graver plusieurs copies](10-burning.md#graver-plusieurs-copies)).
* **CRF** : le réglage de la qualité vidéo : 19 pour la **Qualité standard**, 17 pour la **Haute
  qualité**. Plus bas, c'est plus fin et plus gros.
* **Diagnostic** : la vérification d'un disque terminé, par des vérifications qui ne dépendent pas de la
  façon dont il a été écrit.
* **Dossier du disque** : le dossier où la compilation écrit le disque (`BDMV` et `CERTIFICATE`).
* **Emplacement** : un titre d'un modèle qui attend sa vidéo.
* **Entrelacé** : une ancienne façon de filmer, par demi-images, utilisée par les anciens caméscopes et
  par la télévision.
* **ffmpeg**, **ffprobe** : les logiciels libres dont BDStyler se sert pour lire et convertir les vidéos.
* **Full HD** : une image de 1920 × 1080 pixels.
* **Graver** : écrire une image ISO sur un disque vierge. **Graveur** : le lecteur qui le fait.
* **H.264** : le format vidéo des disques que fait BDStyler, converti par x264.
* **Image ISO** : un seul fichier qui contient tout un disque, prêt à graver.
* **Jauge de taille** : le texte et la barre, dans la barre d'état et au-dessus des titres, qui disent
  jusqu'où le disque peut se remplir. Voir [La jauge de taille](04-the-window.md#la-jauge-de-taille).
* **libbluray** : une bibliothèque libre qui lit les disques Blu-ray, utilisée par VLC et par le
  diagnostic de BDStyler.
* **Menu** : un écran du disque avec des boutons.
* **Menu principal** : le menu affiché au démarrage du disque et quand le spectateur appuie sur **Top
  Menu**.
* **Mode brouillon** : une compilation rapide qui ne suit pas les règles du Blu-ray, pour les essais
  seulement.
* **Modèle** : un projet tout prêt : des menus déjà dessinés, des boutons déjà reliés à des emplacements.
* **Navigation** : le bouton où mène chaque flèche de la télécommande.
* **Nom du volume** : le nom du disque, qu'un ordinateur affiche quand le disque est inséré.
* **PGS** : le format en images des sous-titres Blu-ray. BDStyler dessine les sous-titres en texte en
  PGS.
* **Piste audio** : l'une des bandes-son d'un titre (une langue, un commentaire).
* **Piste de sous-titres** : l'un des jeux de sous-titres d'un titre.
* **Projet** : votre travail dans BDStyler, enregistré dans un fichier `.bdstyler`.
* **Repère** : une ligne en travers d'un menu que vous tirez d'une règle, pour aligner des éléments : ils
  s'y accrochent. C'est seulement une aide de l'éditeur, elle n'est pas gravée. Voir [Règles et
  repères](06-menus.md#règles-et-repères).
* **Sélectionné** : l'allure du bouton que les flèches ont mis en surbrillance.
* **Simulation** : le mode de l'éditeur qui se comporte comme un lecteur, le clavier tenant lieu de
  télécommande.
* **SRT** : le format de fichier de sous-titres le plus courant, un fichier texte avec des instants.
* **Titre** : une vidéo du disque.
* **Top Menu** : la touche de la télécommande qui ramène le menu principal.
* **UDF** : le système de fichiers des disques Blu-ray (version 2.50), celui que contient l'image ISO.
* **Vérifier un disque** : relire un disque gravé auparavant et le comparer à son image, sans rien écrire
  (voir [Vérifier un disque](10-burning.md#vérifier-un-disque)).
* **Zones de sécurité** : les parties de l'image que tout téléviseur montre ; leurs bords peuvent être
  coupés.

## Questions

### BDStyler peut-il faire un DVD ?

Non : seulement des Blu-ray. Un lecteur DVD ne peut pas lire un Blu-ray.

### BDStyler est-il gratuit ?

Oui. C'est un logiciel libre, sous licence publique générale GNU (version 3 ou ultérieure) : vous pouvez
l'utiliser, le partager et le modifier. Il n'affiche jamais de publicité et n'envoie jamais rien sur le
réseau.

### Mon disque sera-t-il lu par tous les lecteurs Blu-ray ?

C'est le but, mais on ne peut pas encore le promettre : deux lecteurs seulement (un LG BD350 et un
Panasonic DP-UB150) ont lu les disques de BDStyler jusqu'ici. Les disques suivent les règles du Blu-ray et sont vérifiés par des logiciels
indépendants. Essayez un disque sur votre lecteur avant d'en graver beaucoup, et dites ce que vous voyez.

### Combien de vidéo tient sur un disque ?

Cela dépend des vidéos. En **Qualité standard**, BDStyler estime la taille avant de compiler et la mesure
à la fin ; la **jauge de taille** montre l'estimation pendant que vous travaillez. Avec **Ajustée au
disque**, la qualité s'adapte pour que tout tienne, et les vérifications vous préviennent quand l'image
en souffrirait.

### Pourquoi la jauge de taille est-elle hachurée, ambre, ou « Taille inconnue » ?

* **Hachurée** (et « ≤ ») : la taille est le maximum que le disque peut prendre, car BDStyler ne peut pas
  savoir avant la conversion la place que prend une vidéo en qualité constante. Il compte chaque film au
  débit le plus élevé que permet le Blu-ray : le vrai disque est donc le plus souvent bien plus petit.
  Avec **Ajustée au disque**, la barre est pleine : les vidéos sont converties au débit calculé pour
  remplir le disque.
* **Ambre** : la taille dépasse 90 % du disque choisi, ou est supérieure à ce que contient le disque
  choisi mais inférieure à ce qu'un BD-50 contiendrait. Aucun disque rempli près de sa capacité n'a encore
  été gravé : gardez donc de la marge. Une vidéo ajustée à un disque qu'elle remplit en prend environ
  97 %, et se lit donc en ambre : c'est normal.
* **Rouge** : même un BD-50 pourrait ne pas le contenir.
* **Taille inconnue** : une vidéo n'a pas été analysée, la musique d'un menu n'a pas de durée connue, ou
  le projet ne peut pas encore être compilé. Survolez la jauge : son infobulle dit lequel.

[La jauge de taille](04-the-window.md#la-jauge-de-taille) en dit plus.

### Puis-je graver plusieurs copies du même disque ?

Oui : réglez **Copies** dans la boîte **Graver le disque**. BDStyler grave un disque, l'éjecte, attend que
vous mettiez le disque vierge suivant, et le grave tout seul, jusqu'au nombre demandé. Il ne regrave pas
par erreur le disque qu'il vient de graver (un BD-RE que vous sortez et remettez compte comme un autre
disque : ne remettez pas le même). Voir [Graver plusieurs copies](10-burning.md#graver-plusieurs-copies).

### Comment vérifier un disque gravé il y a un moment ?

Ouvrez la boîte **Graver le disque** avec la même image ISO (**Fichier › Graver une image ISO…**), mettez
le disque dans le graveur et cliquez sur **Vérifier un disque** : le disque est relu et comparé à l'image,
et rien n'est écrit. Un disque gravé depuis un dossier de disque, sans image ISO, ne peut pas être vérifié
plus tard. Voir [Vérifier un disque](10-burning.md#vérifier-un-disque).

### Puis-je mettre plusieurs films sur un disque ?

Oui : chaque film est un titre. Faites un menu avec un bouton pour chacun, ou partez du modèle **Film et
bonus**.

### Puis-je faire un disque qui lance le film tout de suite, sans menu ?

Oui : partez du modèle **Lecture directe**. Le film démarre dès que le disque est inséré, et la touche
**Top Menu** montre son menu.

### Puis-je choisir le nom du disque ?

Dans BDStyler 1.0 sur un ordinateur, le disque s'appelle `BDSTYLER` et l'interface n'a pas encore de
réglage pour cela. L'éditeur Android en a un (**Nom du volume**), et le
[guide avancé](../../advanced-guide/06-files-and-settings.md#settings-the-interface-does-not-show-yet)
(en anglais) explique comment le changer dans le fichier du projet.

### Un menu peut-il montrer une vidéo en fond ?

Pas encore : un menu a un fond fixe (une couleur ou une image), et peut jouer une musique.

### Puis-je regarder le disque sur un ordinateur ?

VLC lit les vidéos d'un dossier de disque, d'une image ISO ou d'un disque gravé, avec leurs bandes-son et
leurs sous-titres ; il ne gère pas toutes les sortes de menus Blu-ray. Les logiciels de lecture Blu-ray
du commerce montrent les menus.

### Puis-je déplacer mon projet sur un autre ordinateur ?

Oui. Copiez le dossier du projet avec ses vidéos (gardez les vidéos dans le dossier du projet, ou dans
des dossiers à l'intérieur). Sur l'autre ordinateur, ouvrez le projet : si un fichier est introuvable,
BDStyler propose de le chercher dans un dossier.

### BDStyler a-t-il besoin d'une connexion à Internet ?

Non. Les commandes de l'onglet **Aide** ouvrent des pages dans votre navigateur, et c'est tout.

### Mes vidéos sont en 4K ou à 60 images par seconde : puis-je les utiliser ?

Oui : elles sont converties en Full HD à 23,976 images par seconde. L'image reste nette ; les
mouvements rapides peuvent paraître un peu moins fluides que dans l'original.

Retour au [sommaire](README.md).
