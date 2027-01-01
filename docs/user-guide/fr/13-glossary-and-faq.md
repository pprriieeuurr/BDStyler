# 13. Glossaire et questions

## Glossaire

* **16:9** : la forme d'une image large, 16 unités de largeur pour 9 de hauteur. Les menus et les vidéos
  Blu-ray sont en 16:9 (1920 × 1080 pixels).
* **720p** : une image de 1280 × 720 pixels, montrée en entier (non en demi-images). BDStyler peut faire un
  disque dans ce format, à titre d'expérience : un disque 720p a été **lu en partie sur un seul lecteur**, à 50
  images par seconde seulement. Voir [Fabriquer le disque](09-making-the-disc.md#encodage).
* **AC-3** (Dolby Digital) : le format de son que BDStyler donne aux bandes-son qu'il convertit, lu par
  tous les lecteurs Blu-ray, en stéréo ou en 5.1.
* **Action** : ce que fait un bouton quand le spectateur le valide : lire un titre, afficher un menu,
  choisir une bande-son…
* **Activé** : l'allure d'un bouton à l'instant où **OK** est pressé.
* **Analyse** : ce que BDStyler apprend d'une vidéo quand elle est ajoutée : durée, image, son,
  sous-titres, chapitres. Indiquée par un point de couleur dans le volet de gauche, et par ✓, ↻, ⚠, ✗, ? ou ○
  dans l'onglet **Titre**.
* **ASS**, **SSA** (SubStation Alpha) : un format de fichier de sous-titres avec des styles, des couleurs et des
  positions ; BDStyler garde le texte, l'italique, le gras, le souligné et la place, en haut, au milieu ou
  en bas, d'une ligne.
* **AVCHD** : un format de disques en haute définition qui tient sur un DVD, avec les images et les menus d'un
  Blu-ray. BDStyler le fait quand le disque est un DVD-5 ou un DVD-9 (depuis la 2.6.0, expérimental). Il faut
  un lecteur Blu-ray qui lit les disques AVCHD ; un lecteur de DVD ne peut pas le lire. Voir
  [les disques AVCHD sur DVD](09-making-the-disc.md#disques-avchd-sur-dvd-expérimental).
* **BD-25**, **BD-50** : des Blu-ray vierges de 25 Go (une couche) et de 50 Go (deux couches).
* **BD-R** : un Blu-ray qui s'écrit une fois. **BD-RE** : un Blu-ray qui peut être effacé et réécrit.
* **BDMV** : le dossier qui contient un disque Blu-ray (ou un disque AVCHD) : ses vidéos, ses menus et ses
  listes de lecture.
* **Bouton** : un élément d'un menu que le spectateur peut mettre en surbrillance et valider.
* **Bouton par défaut** : le bouton en surbrillance quand un menu apparaît.
* **Cadence** : le nombre d'images par seconde d'une vidéo. Un disque BDStyler a une seule cadence,
  23,976 sauf si vous choisissez 25 ou 29,97 dans la boîte **Compiler le disque** ; une vidéo à une autre
  cadence est convertie, sauf la copie forcée d'un 1080p à 50 ou 59,94 sur un Blu-ray, hors de la norme
  ([Vidéos et titres](05-videos-and-titles.md#lecture)). Voir [Fabriquer le disque](09-making-the-disc.md#encodage).
* **Chapitre** : un point d'un titre où le spectateur peut sauter.
* **Coloris** : l'un des trois jeux de couleurs d'un modèle.
* **Compiler** : fabriquer le disque sur le disque dur : convertir les vidéos, dessiner les menus et les
  sous-titres, écrire le dossier du disque et l'image ISO.
* **Copies** : le nombre de disques gravés à la suite à partir d'une même image, dans la boîte **Graver le
  disque** (voir [Graver plusieurs copies](10-burning.md#graver-plusieurs-copies)).
* **CRF** : le réglage de la qualité vidéo : 19 pour la **Qualité standard**, 17 pour la **Haute
  qualité**. Plus bas, c'est plus fin et plus gros.
* **Débit AC-3** : la place que prend une bande-son convertie sur le disque, en kilobits par seconde
  (kb/s). **Automatique** vaut 192 kb/s en stéréo et 448 kb/s en 5.1 ; vous pouvez choisir de 192 à
  640 kb/s dans la boîte **Compiler le disque**. Voir
  [Fabriquer le disque](09-making-the-disc.md#encodage).
* **Décalage (d'une piste de sous-titres)** : un déplacement dans le temps de toute la piste, en
  millisecondes, depuis la 1.5.0 : un nombre positif montre les sous-titres plus tard, un nombre négatif
  plus tôt. Il vaut pour toute sorte de piste de sous-titres. Ce qu'il pousse hors de la vidéo n'est pas
  gravé, et le journal dit combien. Pas encore essayé sur un lecteur. Voir [Vidéos et
  titres](05-videos-and-titles.md#sous-titres).
* **Diagnostic** : la vérification d'un disque terminé, par des vérifications qui ne dépendent pas de la
  façon dont il a été écrit.
* **Diaporama** : un titre qui montre des photos l'une après l'autre, avec de la musique si vous le souhaitez
  (expérimental). Voir [Vidéos et titres](05-videos-and-titles.md#les-diaporamas-de-photos-expérimental).
* **Dossier du disque** : le dossier où la compilation écrit le disque (`BDMV` et `CERTIFICATE`).
* **DTS** : un format de son des cinémas et des disques Blu-ray, souvent présent en 5.1 dans les fichiers
  vidéo. BDStyler le convertit en AC-3, sauf si vous lui demandez de le copier
  ([Vidéos et titres](05-videos-and-titles.md#le-son-dune-piste--converti-ou-loriginal), expérimental).
  Le **DTS-HD High Resolution** et le **DTS-HD Master Audio** en sont des formes plus riches, la seconde
  sans perte.
* **Durée du menu** : combien de temps dure le clip d'un menu qui a une musique ou une vidéo avant que le
  lecteur le relance (depuis la 2.8.0). Voir [La durée d'un menu](06-menus.md#la-durée-dun-menu).
* **DVD-5**, **DVD-9** : les deux tailles de DVD pour lesquelles BDStyler fait des disques AVCHD, 4,7 Go (une
  couche) et 8,5 Go (deux couches). Les DVD enregistrables s'écrivent une fois (**DVD+R**, **DVD-R**,
  **DVD+R DL**) ou peuvent être effacés et réécrits (**DVD+RW**, **DVD-RW**).
* **DVDStyler** : un autre logiciel libre, qui fait des DVD. BDStyler peut commencer un disque à partir d'un
  de ses projets, un fichier `.dvds` (expérimental) : voir [Importer un projet
  DVDStyler](04-the-window.md#importer-un-projet-dvdstyler-expérimental).
* **Emplacement** : un titre d'un modèle qui attend sa vidéo.
* **Entrelacé** : une ancienne façon de filmer, par demi-images, utilisée par les anciens caméscopes et
  par la télévision. Les bords en mouvement montrent de fines rayures (un « peigne ») quand les
  demi-images sont montrées comme des images entières. BDStyler **désentrelace** une telle vidéo quand il
  la convertit : voir [Vidéos et titres](05-videos-and-titles.md#lecture). Un choix expérimental écrit à
  la place du vrai 1080i, fait de demi-images (gardées de la vidéo, ou fabriquées à partir d'une vidéo
  progressive à deux fois la cadence du disque ; lu en partie sur un seul lecteur pour les premières, pas encore essayé sur un lecteur pour les secondes).
* **ffmpeg**, **ffprobe** : les logiciels libres dont BDStyler se sert pour lire et convertir les vidéos.
* **Format vidéo** : la taille des images du disque, de ses films et de ses menus : 1080 (Full HD, le
  choix par défaut) ou 720p (expérimental). Il se choisit dans la boîte **Compiler le disque**, et il est
  gardé dans le projet.
* **Full HD** : une image de 1920 × 1080 pixels.
* **Garder les styles** : pour une piste de sous-titres ASS ou SSA (expérimental), la dessiner avec les
  couleurs et aux endroits que dit son script au lieu de l'aspect du disque. Le contour reste noir, les
  lettres sont opaques, et le texte n'est jamais plus près d'un bord que les marges du disque. Voir
  [Vidéos et titres](05-videos-and-titles.md#sous-titres).
* **Graver** : écrire une image ISO sur un disque vierge. **Graveur** : le lecteur qui le fait.
* **H.264** : le format vidéo des disques que fait BDStyler, converti par x264.
* **Image ISO** : un seul fichier qui contient tout un disque, prêt à graver.
* **Jauge de taille** : le texte et la barre, dans la barre d'outils, qui disent jusqu'où le disque peut se
  remplir. Voir [La jauge de taille](04-the-window.md#la-jauge-de-taille).
* **libbluray** : une bibliothèque libre qui lit les disques Blu-ray, utilisée par VLC et par le
  diagnostic de BDStyler.
* **LPCM** : le son non compressé du Blu-ray. BDStyler peut écrire un son sans perte en LPCM quand vous
  gardez le son d'origine d'une piste (expérimental). Une piste LPCM 5.1 à 48 kHz et en 24 bits prend
  environ 7 Mbit/s.
* **LUFS** : l'unité de sonie : la force avec laquelle un son semble sonner, telle que l'oreille
  l'entend, ce que la hauteur de ses crêtes ne dit pas. La case **Normaliser le volume** de la boîte
  **Compiler le disque** amène tout son que BDStyler encode à -23 LUFS (le niveau que l'EBU R128
  recommande pour un programme). Voir [Fabriquer le disque](09-making-the-disc.md#encodage).
* **Menu** : un écran du disque avec des boutons.
* **Menu pop-up** : un menu que la touche **Pop-up** de la télécommande ouvre par-dessus un titre pendant sa
  lecture, pour changer la langue, les sous-titres, le chapitre ou la vidéo (expérimental). Voir
  [Vidéos et titres](05-videos-and-titles.md#menu-pop-up).
* **Menu principal** : le menu affiché au démarrage du disque (sauf si un titre le démarre) et quand le
  spectateur appuie sur **Top Menu**.
* **Mode brouillon** : une compilation rapide qui ne suit pas les règles du Blu-ray, pour les essais
  seulement.
* **Modèle** : un projet tout prêt : des menus déjà dessinés, des boutons déjà reliés à des emplacements.
* **Navigation** : le bouton où mène chaque flèche de la télécommande.
* **Nom du volume** : le nom du disque, qu'un ordinateur affiche quand le disque est inséré.
* **Normaliser le volume** : amener tout son que BDStyler encode au même niveau (-23 LUFS), pour que le
  volume ne saute pas d'un titre ou d'un menu au suivant. Décoché par défaut, depuis la 1.3.0. Voir
  [le volume du disque](05-videos-and-titles.md#le-volume-du-disque).
* **PGS** : le format en images des sous-titres Blu-ray. BDStyler dessine les sous-titres en texte en
  PGS, et y convertit les sous-titres en images des DVD et des enregistrements de télévision
  (expérimental).
* **Piste audio** : l'une des bandes-son d'un titre (une langue, un commentaire).
* **Piste de sous-titres** : l'un des jeux de sous-titres d'un titre.
* **Projet** : votre travail dans BDStyler, enregistré dans un fichier `.bdstyler`.
* **Repère** : une ligne en travers d'un menu que vous tirez d'une règle, pour aligner des éléments : ils
  s'y accrochent. C'est seulement une aide de l'éditeur, elle n'est pas gravée. Voir [Règles et
  repères](06-menus.md#règles-et-repères).
* **Reprendre la lecture** : une action de bouton qui reprend la vidéo que le spectateur a quittée pour aller
  dans les menus (expérimental). Voir [Les boutons](07-buttons.md#le-bouton-reprendre-expérimental).
* **Sans perte** : un son qui garde tous les détails de l'enregistrement, par opposition à un son **avec
  perte** comme l'AC-3 ou l'AAC, qui abandonne ce que l'oreille remarque à peine pour prendre moins de
  place. Le TrueHD, le FLAC et le DTS-HD Master Audio sont sans perte. Un son sans perte prend beaucoup
  plus de place.
* **Sélectionné** : l'allure du bouton que les flèches ont mis en surbrillance.
* **Simulation** : le mode de l'éditeur qui se comporte comme un lecteur, le clavier tenant lieu de
  télécommande.
* **Sous-titre forcé** : un sous-titre fait pour être montré même quand le spectateur a coupé les
  sous-titres (les répliques en langue étrangère d'un film, par exemple). BDStyler peut marquer une piste
  comme forcée (expérimental) : chacune de ses images porte l'indicateur Blu-ray qui le dit. Qu'une platine
  la montre quand les sous-titres sont coupés n'est pas connu.
* **SRT** : le format de fichier de sous-titres le plus courant, un fichier texte avec des instants.
* **Suite de titres** : plusieurs titres qu'un bouton lit l'un après l'autre. Voir
  [Les boutons](07-buttons.md#lire-des-titres-à-la-suite).
* **Titre** : une vidéo du disque.
* **Top Menu** : la touche de la télécommande qui ramène le menu principal.
* **UDF** : le système de fichiers des disques Blu-ray et AVCHD (version 2.50), celui que contient l'image
  ISO.
* **Vérifier un disque** : relire un disque gravé auparavant et le comparer à son image, sans rien écrire
  (voir [Vérifier un disque](10-burning.md#vérifier-un-disque)).
* **WebVTT** : le format de fichier de sous-titres de la vidéo sur le web, un fichier texte avec des instants ;
  BDStyler garde le texte, l'italique, le gras et le souligné.
* **Zones de sécurité** : les parties de l'image que tout téléviseur montre ; leurs bords peuvent être
  coupés.

## Questions

### BDStyler peut-il faire un DVD ?

Pas un DVD que lit un lecteur de DVD : BDStyler ne fabrique pas le format DVD-Vidéo. Depuis la 2.6.0, il
peut mettre un disque en haute définition sur un DVD, au format **AVCHD** (expérimental) : choisissez
**DVD-5 AVCHD** ou **DVD-9 AVCHD** dans **Disque**, puis gravez l'image sur un DVD. Un tel disque demande un
lecteur Blu-ray qui lit les disques AVCHD, et aucun n'a encore été essayé. Voir
[les disques AVCHD sur DVD](09-making-the-disc.md#disques-avchd-sur-dvd-expérimental).

### Puis-je reprendre mon projet DVDStyler ?

Oui, depuis la 2.11.0, à titre d'expérience : **Fichier › Ouvrir › Importer un projet DVDStyler…** fait un
projet BDStyler à partir d'un fichier `.dvds`, et liste ce qu'il n'a pas pu convertir tel quel. Cela n'a jamais
été essayé avec un projet fait par DVDStyler lui-même : vérifiez donc tout avant de graver. Voir [Importer un
projet DVDStyler](04-the-window.md#importer-un-projet-dvdstyler-expérimental).

### BDStyler est-il gratuit ?

Oui. C'est un logiciel libre, sous licence publique générale GNU (version 3 ou ultérieure) : vous pouvez
l'utiliser, le partager et le modifier. Il n'affiche jamais de publicité et n'envoie jamais rien sur le
réseau.

### Mon disque sera-t-il lu par tous les lecteurs Blu-ray ?

C'est le but, mais on ne peut pas encore le promettre : deux lecteurs seulement (un LG BD350 et un
Panasonic DP-UB150) ont lu les disques de BDStyler jusqu'ici. Les disques suivent les règles du Blu-ray et sont vérifiés par des logiciels
indépendants. Essayez un disque sur votre lecteur avant d'en graver beaucoup, et dites ce que vous voyez.
Un disque AVCHD sur un DVD n'a été essayé sur aucun lecteur.

### Combien d'heures de vidéo tiennent sur un disque ?

Cela dépend des vidéos. En **Qualité standard**, BDStyler estime la taille avant de compiler et la mesure
à la fin ; la **jauge de taille** montre l'estimation pendant que vous travaillez. Avec **Ajustée au
disque**, la qualité s'adapte pour que tout tienne, et les vérifications vous préviennent quand l'image
en souffrirait. Un DVD en contient bien moins : au débit le plus élevé d'un disque AVCHD, environ 35
minutes de vidéo tiennent sur un DVD-5. Un menu qui a une
[vidéo derrière lui](06-menus.md#une-vidéo-derrière-un-menu) prend aussi de la place.

### Pourquoi la jauge de taille est-elle hachurée, ambre, ou sans taille ?

* **Hachurée** (et « ≤ ») : la taille est le maximum que le disque peut prendre, car BDStyler ne peut pas
  savoir avant la conversion la place que prend une vidéo en qualité constante. Il compte chaque film au
  débit le plus élevé que permet le Blu-ray (16 Mbit/s sur un DVD) : le vrai disque est donc le plus souvent
  bien plus petit. Avec **Ajustée au disque**, la barre est pleine : les vidéos sont converties au débit
  calculé pour remplir le disque.
* **Ambre** : la taille dépasse 90 % du disque choisi, ou est supérieure à ce que contient le disque
  choisi mais inférieure à ce qu'un disque de deux couches de la même sorte (BD-50, DVD-9) contiendrait.
  Aucun disque rempli près de sa capacité n'a encore été gravé : gardez donc de la marge. Une vidéo ajustée
  à un disque qu'elle remplit en prend environ 97 %, et se lit donc en ambre : c'est normal.
* **Rouge** : même un disque de deux couches pourrait ne pas le contenir.
* **— à la place de la taille** : une vidéo n'a pas été analysée, la musique d'un menu n'a pas de durée
  connue, ou le projet ne peut pas encore être compilé. Survolez la jauge : son infobulle dit lequel.

[La jauge de taille](04-the-window.md#la-jauge-de-taille) en dit plus.

### Puis-je graver plusieurs copies du même disque ?

Oui : réglez **Copies** dans la boîte **Graver le disque**. BDStyler grave un disque, l'éjecte, attend que
vous mettiez le disque vierge suivant, et le grave tout seul, jusqu'au nombre demandé. Il ne regrave pas
par erreur le disque qu'il vient de graver (un disque réinscriptible, comme un BD-RE, que vous sortez et
remettez compte comme un autre disque : ne remettez pas le même). Voir
[Graver plusieurs copies](10-burning.md#graver-plusieurs-copies).

### Comment vérifier un disque gravé il y a un moment ?

Ouvrez la boîte **Graver le disque** avec la même image ISO (**Fichier › Graver une image ISO**), mettez
le disque dans le graveur et cliquez sur **Vérifier un disque** : le disque est relu et comparé à l'image,
et rien n'est écrit. Un disque gravé depuis un dossier de disque, sans image ISO, ne peut pas être vérifié
plus tard. Voir [Vérifier un disque](10-burning.md#vérifier-un-disque).

### Puis-je mettre plusieurs films sur un disque ?

Oui : chaque film est un titre. Faites un menu avec un bouton pour chacun, ou partez du modèle **Film et
bonus**.

### Un seul bouton peut-il lire tous les épisodes à la suite ?

Oui, depuis la 2.11.0 : donnez-lui l'action [**Lire des titres à la suite**](07-buttons.md#lire-des-titres-à-la-suite).
Les modèles **Série**, **Mariage**, **Voyage** et **Bébé** ont un tel bouton. Cela n'a pas encore été essayé
sur une platine.

### Puis-je faire un disque de photos ?

Oui, depuis la 2.11.0 : un [diaporama](05-videos-and-titles.md#les-diaporamas-de-photos-expérimental) est un
titre qui montre vos photos l'une après l'autre, avec de la musique si vous le souhaitez. C'est expérimental :
jamais essayé sur une platine.

### Puis-je faire un disque qui lance le film tout de suite, sans menu ?

Oui : partez du modèle **Lecture directe**, ou cochez **Lire au démarrage du disque** sur le film de
n'importe quel projet ([Vidéos et titres](05-videos-and-titles.md#lecture)). Le film démarre dès que le
disque est inséré, et la touche **Top Menu** montre le menu principal.

### Puis-je faire un disque qui joue d'abord une introduction, puis montre le menu ?

Oui : ajoutez l'introduction comme un titre, sélectionnez-la et cochez **Lire au démarrage du disque**
dans son onglet **Titre**. Le disque joue l'introduction dès qu'il est inséré, puis montre le menu
principal, ce que dit **À la fin** de l'introduction par défaut. Un seul titre démarre le disque ;
décocher la case rend le départ au menu principal. La télécommande n'est pas verrouillée pendant
l'introduction : selon le lecteur, le spectateur pourra peut-être la passer. Aucun disque qui démarre par
un titre n'a encore été essayé sur un lecteur.

### Puis-je choisir le nom du disque ?

Sur un ordinateur, le disque s'appelle `BDSTYLER` (**Fichier › Informations** le montre) et la fenêtre n'a
pas encore de réglage pour cela. L'éditeur Android en a un (**Nom du volume**), et le
[guide avancé](../../advanced-guide/06-files-and-settings.md#settings-the-interface-does-not-show-yet)
(en anglais) explique comment le changer dans le fichier du projet.

### Un menu peut-il montrer une vidéo en fond ?

Oui, depuis la 2.8.0 : choisissez **Vidéo en boucle** comme fond du menu. C'est **expérimental, et cela n'a jamais
été essayé sur un lecteur**. Le son de la vidéo n'est pas utilisé : le menu ne joue que sa musique. Un tel menu
prend de la place sur le disque, et sa fabrication demande quelques minutes. Voir
[Une vidéo derrière un menu](06-menus.md#une-vidéo-derrière-un-menu).

### La touche Pop-up ne fait rien sur mon lecteur

* La touche n'agit que **pendant la lecture d'un titre**, et seulement d'un titre qui a un
  [menu pop-up](05-videos-and-titles.md#menu-pop-up) : le volet de gauche écrit **menu pop-up** sur sa ligne.
  Il faut au menu un bouton visible, et le disque doit avoir été compilé après la création du menu.
* Essayez les autres touches. Beaucoup de télécommandes ont une touche **Pop-up Menu** ; d'autres ont une
  seule touche pour les deux menus, **TOP MENU / POP-UP MENU**, qui ouvre le menu pop-up pendant la lecture
  du titre.
* Relisez les vérifications de la boîte **Compiler le disque** : elles disent quand le menu n'a aucun bouton
  visible, et quand une vidéo est copiée dans une autre taille que celle du menu (un lecteur peut alors ne
  pas montrer le menu).
* **Les menus pop-up sont expérimentaux** : des logiciels les relisent sur les disques de BDStyler, et ils
  ont été **essayés sur très peu de lecteurs**. Si le vôtre ne montre rien, ou montre mal le menu, merci de
  le signaler avec la marque et le modèle du lecteur (**Signaler un problème…**, dans **Fichier › Aide**). Si
  cela marche, dites-le aussi.

### Puis-je regarder le disque sur un ordinateur ?

VLC lit les vidéos d'un dossier de disque, d'une image ISO ou d'un disque gravé, avec leurs bandes-son et
leurs sous-titres ; il ne gère pas toutes les sortes de menus Blu-ray. Les logiciels de lecture Blu-ray
du commerce montrent les menus.

### Puis-je déplacer mon projet sur un autre ordinateur ?

Oui. Copiez le dossier du projet avec ses vidéos (gardez les vidéos dans le dossier du projet, ou dans
des dossiers à l'intérieur). Sur l'autre ordinateur, ouvrez le projet : si un fichier est introuvable,
BDStyler propose de le chercher dans un dossier.

### Dois-je choisir 1080 ou 720p pour le format vidéo ?

1080, sauf raison contraire. C'est le format de presque tous les disques qui ont été essayés, et tout lecteur Blu-ray le
lit. **Le 720p est expérimental** : BDStyler écrit un tel disque et les vérifications le relisent, mais
**un disque 720p a été lu sur un lecteur, en partie, à 50 images par seconde seulement** (il a démarré et le film a été lu ; rien d'autre n'a été vérifié), et personne ne peut donc dire que le vôtre
sera lu. Choisissez-le pour expérimenter, ou si une source ou un lecteur le demande, et essayez le disque
sur votre lecteur avant d'en graver beaucoup. Changer le format dans la boîte **Compiler le disque**
convertit les menus et déplace la cadence vers la cadence de même rythme (25 devient 50, 29,97 devient
59,94) en une seule étape que **Ctrl+Z** annule. Voir
[Fabriquer le disque](09-making-the-disc.md#encodage).

### Pourquoi mon son DTS (ou TrueHD, ou FLAC) est-il converti en Dolby Digital ?

Parce que c'est ce que BDStyler a toujours fait, et que tout lecteur Blu-ray lit le Dolby Digital (AC-3).
Une piste DTS ou sans perte est convertie en AC-3, en 5.1 à partir de six canaux, en stéréo en dessous,
au **Débit AC-3** du disque (192 kb/s en stéréo et 448 kb/s en 5.1, sauf si vous en choisissez un autre).
Une partie de la qualité d'un son sans perte est perdue dans la conversion.

Pour garder le son, sélectionnez la piste dans le tableau **Pistes audio** du titre et choisissez **Son
d'origine (expérimental)** dans **Son de la piste sélectionnée**. Une piste DTS ou TrueHD est alors
copiée (un TrueHD avec un cœur AC-3 que BDStyler lui ajoute), et une autre piste sans perte est écrite en
LPCM. C'est **expérimental : un seul lecteur a lu un disque ainsi fait** (un
Panasonic DP-UB150, avec une piste DTS 5.1 et une piste LPCM 5.1, le son envoyé à un téléviseur), et le
DTS-HD Master Audio n'a même pas pu être essayé là où BDStyler est construit ; la copie d'un TrueHD n'a
été essayée sur aucune platine. Ces sons
prennent beaucoup de place, ce qui manque alors à l'image, et la jauge de taille peut dire **ne tient pas**
parce que la place d'une piste DTS-HD Master Audio ou TrueHD est estimée par le haut. Si le format Blu-ray ne peut
pas porter un son tel quel (mono, 44,1 kHz, E-AC-3…), il est converti malgré tout et la piste dit
pourquoi. Sur un disque sur DVD (AVCHD), une piste DTS est toujours convertie en AC-3, et une piste sans
perte est écrite en LPCM à 48 kHz au plus (un TrueHD 7.1 en 24 bits, que le LPCM ne porte pas,
devient de l'AC-3). Voir
[Vidéos et titres](05-videos-and-titles.md#le-son-dune-piste--converti-ou-loriginal).

### Pourquoi mon son Dolby Digital est-il encodé à nouveau quand je normalise le volume ?

Parce qu'un son **copié** ne peut pas être réglé : ses échantillons sont écrits sur le disque exactement
comme le fichier les a. Avec **Normaliser le volume** cochée dans la boîte **Compiler le disque** (depuis
la 1.3.0), une piste Dolby Digital (AC-3) qui suit les règles, et que BDStyler copierait, est décodée,
amenée à -23 LUFS et encodée à nouveau en AC-3, avec une **petite perte de qualité**. Les vérifications
nomment chacune de ces pistes, et le débit auquel chacune est encodée. Décochez la case et la piste est
de nouveau copiée, comme elle l'a toujours été.

Un son que vous **gardez tel quel** (le son d'origine d'une piste : DTS, TrueHD, LPCM, ou une piste Dolby Digital
que vous avez choisi de garder) n'est jamais touché, et les vérifications disent que le disque n'est pas
uniforme pour lui. Le niveau a été vérifié par une mesure logicielle, à environ 1 LU près ; il n'a pas
encore été essayé sur un lecteur. Voir [le volume du disque](05-videos-and-titles.md#le-volume-du-disque).

### BDStyler a-t-il besoin d'une connexion à Internet ?

Non. Les commandes de la page **Aide** ouvrent des pages dans votre navigateur, et c'est tout.

### Mes vidéos sont en 4K ou à 60 images par seconde : puis-je les utiliser ?

Oui : elles sont converties en Full HD à la cadence du disque, 23,976 images par seconde sauf si vous en
choisissez une autre. L'image reste nette ; les mouvements rapides peuvent paraître un peu moins fluides
que dans l'original. Pour des vidéos à 30 ou 60 images par seconde (ou 25 ou 50), choisissez **Cadence**
29,97 (ou 25) dans la boîte **Compiler le disque**, qui propose la cadence qui convient à vos vidéos :
une vidéo à 60 garde alors une image sur deux sur un disque à 29,97, régulièrement, là où elle n'en garde
que deux sur cinq, irrégulièrement, sur un disque à 23,976. Un disque à 25 ou 29,97 est écrit en 1080i,
un format lu en partie sur un seul lecteur (le disque a démarré et le film a été lu ; rien d'autre n'a été vérifié) ; le choix expérimental **1080i natif** d'un titre peut
y garder tout le mouvement d'une vidéo à 50 ou 60 images par seconde (voir
[Vidéos et titres](05-videos-and-titles.md#lecture)).

Retour au [sommaire](README.md).
